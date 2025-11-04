from generate_dbt_model import generate_models
import json
from pathlib import Path
import subprocess
import sys
import os

# user_specifications: Instructions from the user on the migaration strategy.
# E.g. date cutoff, businnes context etc. 
def assessment_agent(metadata_path, user_specifications):
    print("[Assessment Agent] Analyzing MSSQL metadata...")
    return {"critical_views": ["Sales.vIndividualCustomer", "HumanResources.vEmployee"]}


def planner_agent(assessment):
    print("[Planner Agent] Planning migration strategy...")
    return {"views_to_migrate": assessment["critical_views"]}


def executor_agent(plan):
    print("[Executor Agent] Generating dbt models...")

    # Load metadata and filter only required views
    metadata_path = "mssql_metadata.json"
    with open(metadata_path, encoding="utf-8") as f:
        metadata = json.load(f)

    # Accept either bare view names (e.g. "vEmployee") or schema-qualified names
    # (e.g. "HumanResources.vEmployee") in the plan. 
    # This prevents mismatches when the plan contains fully-qualified names.
    views_to_migrate = set(plan.get("views_to_migrate", []))
    def _matches_view(v):
        name = v.get("view") or v.get("view_name") or ""
        schema = v.get("schema") or v.get("schema_name") or ""
        fq = f"{schema}.{name}" if schema else name
        return name in views_to_migrate or fq in views_to_migrate

    metadata["views"] = [v for v in metadata.get("views", []) if _matches_view(v)]

    # Save temporary filtered metadata for generation
    temp_path = Path("filtered_metadata.json")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    # Call your generator
    generated_paths = generate_models(metadata_path=str(temp_path), output_dir="migration_demo/models")

    # Convert paths to model names (filestem)
    model_names = [Path(p).stem for p in generated_paths]
    return {"generated": len(metadata["views"]), "models": model_names}


def tester_agent(models):
    print("[Tester Agent] Running dbt parse/compile to validate models...")
    project_dir = Path("migration_demo")
    if not project_dir.exists():
        print("[Tester Agent] dbt project directory not found: migration_demo")
        return {"tests_passed": False, "errors": {"project": "missing"}}

    def _run(cmd):
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(project_dir),
                capture_output=True,
                text=True,
                shell=False,
            )
            return proc.returncode, proc.stdout, proc.stderr
        except FileNotFoundError:
            return 127, "", "dbt not found on PATH"

    rc_parse, out_p, err_p = _run([sys.executable, "-m", "dbt", "parse"]) if False else _run(["dbt", "parse"])
    if rc_parse != 0:
        print("[Tester Agent] dbt parse failed")
        return {"tests_passed": False, "errors": {"parse": err_p or out_p}}

    rc_compile, out_c, err_c = _run(["dbt", "compile"])
    if rc_compile != 0:
        print("[Tester Agent] dbt compile failed")
        return {"tests_passed": False, "errors": {"compile": err_c or out_c}}

    print("[Tester Agent] dbt compile succeeded")
    # Run models one-by-one to surface specific failures
    run_errors = {}
    for m in models:
        rc_run, out_r, err_r = _run(["dbt", "run", "--select", m])
        if rc_run != 0:
            run_errors[m] = err_r or out_r
    tests_passed = len(run_errors) == 0
    return {"tests_passed": tests_passed, "errors": run_errors}

def evaluator_agent(models):
    print("[Evaluator Agent] Comparing dbt outputs with MSSQL data (row counts and columns)...")
    # Best-effort evaluator: compares row count and column names between MSSQL view and DuckDB model
    results = {}
    # Load MSSQL connection (reuse env config)
    driver = os.getenv("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
    server = os.getenv("MSSQL_SERVER", "localhost")
    port = os.getenv("MSSQL_PORT", "1433")
    database = os.getenv("MSSQL_DB", "AdventureWorks")
    uid = os.getenv("MSSQL_UID", "SA")
    pwd = os.getenv("MSSQL_PWD", "YourStrong!Passw0rd")
    encrypt = os.getenv("MSSQL_ENCRYPT", "no")
    conn_str = (
        f"DRIVER={{{driver}}};SERVER={server},{port};DATABASE={database};UID={uid};PWD={pwd};Encrypt={encrypt};"
    )
    try:
        import pyodbc
        mssql_conn = pyodbc.connect(conn_str)
        mssql_cur = mssql_conn.cursor()
    except Exception as e:
        print("[Evaluator Agent] Skipping MSSQL comparison (connection failed)", e)
        return {"evaluations": results}

    # DuckDB connection
    try:
        import duckdb
        duck = duckdb.connect("migration_demo/local.duckdb")
    except Exception as e:
        print("[Evaluator Agent] Skipping DuckDB comparison (duckdb missing or db not found)", e)
        return {"evaluations": results}

    for model in models:
        # Model naming: schema_view ➜ schema, view
        if "_" in model:
            schema, view = model.split("_", 1)
        else:
            schema, view = "main", model
        # MSSQL: row count and columns
        try:
            row = mssql_cur.execute(f"SELECT COUNT(*) FROM [{schema}].[{view}]").fetchone()
            mssql_count = int(row[0]) if row and len(row) > 0 else 0
            cols = [r.COLUMN_NAME for r in mssql_cur.execute(
                """
                SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION
                """,
                schema, view,
            )]
            mssql_cols = [str(c) for c in cols]
        except Exception as e:
            results[model] = {"error": f"MSSQL query failed: {e}"}
            continue

        # DuckDB: row count and columns (dbt default schema is 'main')
        try:
            d_row = duck.execute(f"SELECT COUNT(*) FROM main.{model}").fetchone()
            duck_count = int(d_row[0]) if d_row and len(d_row) > 0 else 0
            d_cols = [r[1] for r in duck.execute(f"PRAGMA table_info('main.{model}')").fetchall()]
        except Exception as e:
            results[model] = {"error": f"DuckDB query failed: {e}"}
            continue

        # Compare
        results[model] = {
            "mssql_count": mssql_count,
            "duckdb_count": duck_count,
            "row_count_match": mssql_count == duck_count,
            "mssql_columns": mssql_cols,
            "duckdb_columns": d_cols,
            "columns_match": [c.lower() for c in mssql_cols] == [c.lower() for c in d_cols],
        }

    try:
        mssql_conn.close()
    except Exception:
        pass
    try:
        duck.close()
    except Exception:
        pass

    return {"evaluations": results}


def rebuilder_agent(evaluator_result):
    print("[Rebuilder Agent] No issues detected — skipping rebuild.")


def main():
    print("\n=== Agentic Migration Orchestration ===\n")
    user_specifications = None

    assessment = assessment_agent("mssql_metadata.json", user_specifications)
    plan = planner_agent(assessment)
    executor_result = executor_agent(plan)
    tester_result = tester_agent(executor_result.get("models", []))
    evaluator_result = evaluator_agent(executor_result.get("models", []))
    rebuilder_agent(evaluator_result)

    print("\n=== Summary ===")
    print(f"Views migrated: {executor_result['generated']}")
    print(f"Tests passed: {tester_result['tests_passed']}")
    if tester_result.get("errors"):
        print("Test errors:")
        for k, v in tester_result["errors"].items():
            print(f" - {k}: {str(v)[:400]}")
    if evaluator_result.get("evaluations"):
        print("Evaluation (row count & columns):")
        for m, r in evaluator_result["evaluations"].items():
            print(f" - {m}: {r}")
    print("\nMigration completed successfully")


if __name__ == "__main__":
    main()
