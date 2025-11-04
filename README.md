# Agentic Migration POC (MSSQL ➜ dbt + DuckDB)

This POC demonstrates an agentic flow to migrate MSSQL logic (views) into a dbt project and validate them iteratively.

## What’s included
- Metadata extraction from MSSQL to `mssql_metadata.json`
- Agentic orchestrator with roles: assessment → planner → executor → tester → evaluator → rebuilder
- Model generation with minimal T‑SQL → DuckDB SQL transformations
- Real `dbt parse` / `dbt compile` during testing (graceful fallback if dbt is not installed)
- A ready-to-use dbt project in `migration_demo/` configured for DuckDB (`~/.dbt/profiles.yml` provided in attachments)

## Quickstart

1. Create a virtual environment and install deps (PowerShell):
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt
```

2. Configure MSSQL connection: copy `.env.example` to `.env` and adjust values.

3. Extract metadata from MSSQL:
```powershell
python .\extract_metadata.py
```

4. Run the agentic orchestrator:
```powershell
python .\agentic_orchestrator.py
```

- The executor filters views and generates dbt models under `migration_demo/models/`.
- The tester runs `dbt parse` and `dbt compile` in `migration_demo`.

## Notes
- SQL translation here is intentionally light-weight and focused on common T‑SQL constructs:
  - `[Alias] = expr` ➜ `expr AS Alias`
  - `[identifier]` ➜ `"identifier"`
  - `ISNULL(x,y)` ➜ `COALESCE(x,y)`
  - `GETDATE()` ➜ `CURRENT_TIMESTAMP`
  - `TOP n` ➜ `LIMIT n` (best-effort)
- For a production path, prefer a parser (e.g., `sqlglot`) and generate `source()`/`ref()` plus `schema.yml` tests.

## Troubleshooting
- If `dbt` is not installed, the tester will report an error. Install `dbt-core` (and `dbt-duckdb` if you want to run models) in this environment.
- On Windows, ensure the ODBC Driver 18 for SQL Server is installed.

