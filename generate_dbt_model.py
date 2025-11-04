import json
from pathlib import Path
import re
from collections import defaultdict


def tsql_to_duckdb(sql: str) -> str:
    """Best-effort transformations to make common T-SQL patterns compile on DuckDB.

    This is intentionally minimal to keep the POC tight. For a robust solution,
    prefer a parser like sqlglot (dialect="tsql" -> "duckdb").
    """
    transformed = sql

    # 1) Convert old-style alias assignment: [Alias] = expr -> expr AS Alias
    # Handles commas/newlines; avoids swallowing trailing commas
    transformed = re.sub(
        r"\[(?P<alias>[^\]]+)\]\s*=\s*(?P<expr>(?:[^,\n]|\n(?!\s*\n))+?)\s*(?=,|\n|$)",
        lambda m: f"{m.group('expr').strip()} AS {m.group('alias')}",
        transformed,
        flags=re.IGNORECASE,
    )

    # 2) Replace bracket-quoted identifiers [col] -> "col"
    transformed = re.sub(r"\[([^\]]+)\]", r'"\\1"', transformed)

    # 3) ISNULL(x,y) -> COALESCE(x,y)
    transformed = re.sub(r"\bISNULL\s*\(", "COALESCE(", transformed, flags=re.IGNORECASE)

    # 4) GETDATE() -> CURRENT_TIMESTAMP
    transformed = re.sub(r"\bGETDATE\s*\(\s*\)", "CURRENT_TIMESTAMP", transformed, flags=re.IGNORECASE)

    # 5) SELECT TOP n -> SELECT ... LIMIT n (append at end if not already limited)
    top_n = None
    had_top = False
    def _top_sub(match):
        nonlocal had_top
        nonlocal top_n
        had_top = True
        top_n = match.group(1)
        rest = match.group(2)
        return f"SELECT {rest} /* TOP {top_n} */"  # annotate; we'll add LIMIT later

    transformed = re.sub(r"(?is)^\s*SELECT\s+TOP\s+(\d+)\s+(.*)$", _top_sub, transformed)
    if had_top:
        # naive: append LIMIT at end if not present
        if re.search(r"\bLIMIT\b", transformed, flags=re.IGNORECASE) is None:
            transformed = transformed.rstrip().rstrip(";") + f"\nLIMIT {top_n};"

    # 6) Remove trailing semicolon just to be safe (dbt often doesn't mind either way)
    transformed = transformed.rstrip()

    return transformed

def generate_models(metadata_path="mssql_metadata.json", output_dir="../migration_demo/models"):
    """Generate dbt models from extracted MSSQL metadata."""
    with open(metadata_path, encoding="utf-8") as f:
        metadata = json.load(f)

    model_dir = Path(output_dir)
    model_dir.mkdir(parents=True, exist_ok=True)

    # Track sources discovered across models
    sources_map: dict[str, set[str]] = defaultdict(set)

    def replace_sources(sql: str):
        """Replace FROM/JOIN <schema>.<table> with {{ source('schema','table') }} and collect sources.

        Naive regex approach sufficient for POC; preserves aliases when present.
        """
        pattern = re.compile(
            r"\b(?P<kw>FROM|JOIN)\s+\"?(?P<schema>[A-Za-z0-9_]+)\"?\.\"?(?P<table>[A-Za-z0-9_]+)\"?(?P<alias>\s+(?:AS\s+)?[A-Za-z_][A-Za-z0-9_]*)?\b",
            flags=re.IGNORECASE,
        )

        def _sub(m):
            schema = m.group("schema")
            table = m.group("table")
            alias = m.group("alias") or ""
            kw = m.group("kw")
            # record source
            sources_map[schema].add(table)
            return f"{kw} {{ {{ source('{schema}', '{table}') }} }}{alias}"

        # Use a placeholder for Jinja braces to avoid f-string confusion
        sql = pattern.sub(lambda m: _sub(m).replace("{ {", "{{").replace("} }", "}}"), sql)
        return sql

    generated = []
    for view in metadata.get("views", []):
        schema = view["schema"]
        view_name = view["view"]
        definition = view["definition"]

        # Remove everything before the AS keyword (definition from sys.sql_modules)
        clean_sql = re.sub(r"(?is)^.*?\bAS\b", "", definition).strip()
        # Apply minimal T-SQL -> DuckDB transformations
        clean_sql = tsql_to_duckdb(clean_sql)

        # Replace table references with dbt source() macros
        clean_sql = replace_sources(clean_sql)

        model_path = model_dir / f"{schema}_{view_name}.sql"
        with open(model_path, "w", encoding="utf-8") as f:
            f.write(f"-- Auto-generated from MSSQL view [{schema}].[{view_name}]\n\n")
            f.write(clean_sql)
        generated.append(str(model_path))

        # Emit a minimal schema.yml for the model (placeholder tests)
        schema_yaml_path = model_dir / f"{schema}_{view_name}.yml"
        yaml = [
            "version: 2",
            "models:",
            f"  - name: {schema}_{view_name}",
            "    description: Auto-generated from MSSQL view",
            "    tests: []",
        ]
        with open(schema_yaml_path, "w", encoding="utf-8") as yf:
            yf.write("\n".join(yaml) + "\n")

    # Write sources.yml combining all discovered sources
    if sources_map:
        sources_lines = ["version: 2", "sources:"]
        for src_schema, tables in sorted(sources_map.items()):
            sources_lines.append(f"  - name: {src_schema}")
            sources_lines.append("    tables:")
            for tbl in sorted(tables):
                sources_lines.append(f"      - name: {tbl}")
        with open(model_dir / "sources.yml", "w", encoding="utf-8") as sf:
            sf.write("\n".join(sources_lines) + "\n")

    print(f"✅ Generated {len(generated)} dbt models:")
    for path in generated[:10]:
        print(" -", path)
    if len(generated) > 10:
        print(f" ... and {len(generated) - 10} more.")
    return generated


if __name__ == "__main__":
    generate_models()
