import argparse
import re
import sys
from pathlib import Path

# NOTE: this name must match the file name of your connection module
# (your file is called DataCo_SupplyChain_SQLServerConnection.py)
from DataCo_SupplyChain_SQLServerConnection import get_sql_connection

# SQL Server doesn't understand the word "GO" via Python/ODBC.
# This pattern finds "GO" so we can split the file into parts SQL can handle.
GO_PATTERN = re.compile(r"^\s*GO(?:\s+\d+)?\s*(?:--.*)?$", re.IGNORECASE)

# Scripts that create / drop the database itself
CREATE_DB_PATTERN = re.compile(r"\bCREATE\s+DATABASE\b", re.IGNORECASE)
DROP_DB_PATTERN = re.compile(r"\bDROP\s+DATABASE\b", re.IGNORECASE)

# Folder that holds the .sql files (a folder named "SQL" next to this script)
DEFAULT_SQL_FOLDER =  Path(__file__).parent.parent / "SQL"


def read_sql(path):
    # utf-8-sig removes the invisible BOM character that SSMS/VS Code add to files.
    # Without it, the first batch fails with a syntax error.
    return Path(path).read_text(encoding="utf-8-sig")


def split_sql_batches(sql_text):
    """Splits a SQL script into individual batches based on the 'GO' keyword."""
    batches = []
    current = []

    for line in sql_text.splitlines():
        if GO_PATTERN.match(line):
            batch = "\n".join(current).strip()
            if batch:
                batches.append(batch)
            current = []
        else:
            current.append(line)

    batch = "\n".join(current).strip()
    if batch:
        batches.append(batch)
    return batches


def execute_sql_file(file_path, database=None, autocommit=True):
    """Reads a .sql file and executes it batch by batch. Returns True on success."""
    path = Path(file_path)
    if not path.exists():
        print(f"Error: SQL file not found at {path}")
        return False

    print(f"Reading script: {path.name}...")
    sql_text = read_sql(path)
    batches = split_sql_batches(sql_text)

    # The script that creates the database can't connect to a database that
    # doesn't exist yet, so it has to connect to 'master'.
    if database is None and CREATE_DB_PATTERN.search(sql_text):
        database = "master"

    try:
        with get_sql_connection(database=database, autocommit=autocommit) as conn:
            cursor = conn.cursor()
            for i, batch in enumerate(batches, 1):
                print(f"  Executing batch {i}/{len(batches)}...")
                cursor.execute(batch)
                # Clear any results before moving to the next batch
                while cursor.nextset():
                    pass
        print(f"Successfully executed {len(batches)} batches from {path.name}")
        return True
    except Exception as e:
        print(f"FAILED while running {path.name}: {e}")
        return False


def run_all(folder, reset=False):
    """Runs every .sql file in the folder, in name order (00, 00b, 01, 02 ...)."""
    files = sorted(Path(folder).glob("*.sql"))
    if not files:
        print(f"No .sql files found in {folder}")
        return False

    for f in files:
        if not reset and DROP_DB_PATTERN.search(read_sql(f)):
            print(f"Skipping {f.name}: it DROPS the whole database. Use --reset to include it.")
            continue
        if not execute_sql_file(f):
            print("Stopping: fix the error above, then run again.")
            return False

    print("All scripts finished successfully.")
    return True


def main():
    parser = argparse.ArgumentParser(description="Run SQL Server scripts (supports 'GO').")
    parser.add_argument("script", nargs="?", help="Path to one .sql file")
    parser.add_argument("--all", action="store_true",
                        help="Run all .sql files in the SQL folder, in order")
    parser.add_argument("--folder", default=str(DEFAULT_SQL_FOLDER),
                        help="Folder used with --all (default: ./SQL)")
    parser.add_argument("--reset", action="store_true",
                        help="With --all: ALSO run the script that drops and recreates the database")
    parser.add_argument("--db", default=None, help="Optional: Database name override")
    args = parser.parse_args()

    if args.all:
        ok = run_all(args.folder, reset=args.reset)
    elif args.script:
        ok = execute_sql_file(args.script, database=args.db)
    else:
        parser.error("give a .sql file path, or use --all")

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
