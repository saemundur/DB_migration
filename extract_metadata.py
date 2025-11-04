import pyodbc
import json
import os
try:
    import importlib
    _dotenv = importlib.import_module("dotenv")
    load_dotenv = getattr(_dotenv, "load_dotenv", lambda *a, **k: False)
except Exception:  # optional dependency; continue without .env loading
    def load_dotenv(*args, **kwargs):
        return False

# --- Connection string (configurable via environment) ---
load_dotenv()  # Load variables from .env if present
driver = os.getenv("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
server = os.getenv("MSSQL_SERVER", "localhost")
port = os.getenv("MSSQL_PORT", "1433")
database = os.getenv("MSSQL_DB", "AdventureWorks")
uid = os.getenv("MSSQL_UID", "SA")
pwd = os.getenv("MSSQL_PWD", "YourStrong!Passw0rd")
encrypt = os.getenv("MSSQL_ENCRYPT", "no")

conn_str = (
    f"DRIVER={{{driver.strip()}}};"  # braces for ODBC driver name
    f"SERVER={server},{port};"
    f"DATABASE={database};"
    f"UID={uid};"
    f"PWD={pwd};"
    f"Encrypt={encrypt};"
)

print("Connecting to MSSQL...")
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

metadata = {"tables": [], "views": [], "procedures": []}

# --- Tables and columns ---
print("Extracting tables...")
tables_query = """
SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
ORDER BY TABLE_SCHEMA, TABLE_NAME;
"""
for row in cursor.execute(tables_query):
    metadata["tables"].append(
        {
            "schema": row.TABLE_SCHEMA,
            "table": row.TABLE_NAME,
            "column": row.COLUMN_NAME,
            "type": row.DATA_TYPE,
        }
    )

# --- Views ---
print("Extracting views...")
views_query = """
SELECT s.name AS schema_name, v.name AS view_name, m.definition
FROM sys.views v
JOIN sys.schemas s ON v.schema_id = s.schema_id
JOIN sys.sql_modules m ON v.object_id = m.object_id;
"""
for row in cursor.execute(views_query):
    metadata["views"].append(
        {"schema": row.schema_name, "view": row.view_name, "definition": row.definition}
    )

# --- Stored procedures ---
print("Extracting stored procedures...")
procedures_query = """
SELECT s.name AS schema_name, p.name AS proc_name, m.definition
FROM sys.procedures p
JOIN sys.schemas s ON p.schema_id = s.schema_id
JOIN sys.sql_modules m ON p.object_id = m.object_id;
"""
for row in cursor.execute(procedures_query):
    metadata["procedures"].append(
        {
            "schema": row.schema_name,
            "procedure": row.proc_name,
            "definition": row.definition,
        }
    )

# --- Save to JSON ---
with open("mssql_metadata.json", "w", encoding="utf-8") as f:
    json.dump(metadata, f, indent=2, ensure_ascii=False)

print("✅ Metadata extraction complete. Saved to mssql_metadata.json")
