import os
import pyodbc
from dotenv import load_dotenv
from contextlib import contextmanager

# Load environment variables from a .env file (same folder as this script / project root)
load_dotenv()

# Drivers we try, newest first. The first one installed on your PC is used.
PREFERRED_DRIVERS = [
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
]


def _pick_driver():
    """
    Returns the ODBC driver name.
    Priority: SQL_DRIVER from .env  ->  first installed driver from PREFERRED_DRIVERS.
    """
    from_env = os.getenv("SQL_DRIVER")
    if from_env:
        return from_env

    installed = pyodbc.drivers()
    for name in PREFERRED_DRIVERS:
        if name in installed:
            return name

    raise RuntimeError(
        "No suitable SQL Server ODBC driver found.\n"
        f"Installed drivers: {installed}\n"
        "Install 'ODBC Driver 18 for SQL Server' from Microsoft, "
        "or set SQL_DRIVER in your .env file."
    )


def build_connection_string(database=None):
    """
    Constructs the ODBC connection string for the DataCo Supply Chain Data Warehouse.
    - Pass database='master' when you need to run the CREATE DATABASE script.
    - Uses Windows Authentication unless SQL_USER and SQL_PASSWORD are set in .env.
    """
    driver = _pick_driver()
    server = os.getenv("SQL_SERVER", r"EMBER\SQLEXPRESS")
    db_name = database or os.getenv("SQL_DATABASE", "DataCo_SupplyChain_DWH")
    user = os.getenv("SQL_USER")
    password = os.getenv("SQL_PASSWORD")

    encrypt = os.getenv("SQL_ENCRYPT", "no")
    trust_cert = os.getenv("SQL_TRUST_CERT", "yes")

    if user and password:
        auth_string = f"UID={user};PWD={password};"
    else:
        auth_string = "Trusted_Connection=yes;"

    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={db_name};"
        f"{auth_string}"
        f"Encrypt={encrypt};"
        f"TrustServerCertificate={trust_cert};"
        "Connection Timeout=30;"
    )


@contextmanager
def get_sql_connection(database=None, autocommit=False):
    """
    Context manager to handle the SQL Server connection lifecycle.

    Usage:
        with get_sql_connection() as conn:                                  # DataCo DWH
            ...
        with get_sql_connection(database="master", autocommit=True) as conn:  # to create the DB
            ...
    """
    connection_string = build_connection_string(database=database)
    conn = pyodbc.connect(connection_string, autocommit=autocommit)
    try:
        yield conn
    finally:
        conn.close()


# --- Quick connection test: run `python SQLServerConnection.py` ---
if __name__ == "__main__":
    try:
        with get_sql_connection() as conn:
            row = conn.cursor().execute(
                "SELECT @@SERVERNAME, DB_NAME(), SUSER_SNAME()"
            ).fetchone()
            print("Success! Connected.")
            print(f"  Server   : {row[0]}")
            print(f"  Database : {row[1]}")
            print(f"  Login    : {row[2]}")
    except Exception as e:
        print(f"Connection failed: {e}")
        print("\nTips:")
        print("  - 'Cannot open database' -> run 00_creat_DataCo_SupplyChain_DWH.sql first.")
        print("  - 'Data source name not found' -> install ODBC Driver 18, or check SQL_SERVER in .env.")
