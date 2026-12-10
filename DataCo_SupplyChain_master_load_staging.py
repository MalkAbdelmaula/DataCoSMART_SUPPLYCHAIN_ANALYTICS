import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

# This name must match the file name of your connection module
from DataCo_SupplyChain_SQLServerConnection import get_sql_connection

# ==========================================================
# CONFIGURATION
# ==========================================================
# Folder that holds the CSV (D:\NTI\Graduation_Project\RowData, next to the Python folder)
DATA_FOLDER = Path(__file__).parent.parent / "RowData"
SOURCE_FILE = "DataCoSupplyChainDataset.csv"

TARGET_TABLE = "staging.supply_chain"
SOURCE_TABLE_NAME = "supply_chain"        # name written in ops.source_file_audit
PIPELINE_NAME = "Staging_Load"            # name written in ops.job_runs
CHUNK_SIZE = 20000                        # rows sent to SQL Server per batch

# Columns of the staging table that WE fill ourselves (the rest have defaults)
LOADER_COLS = ["batch_id", "source_file"]
DEFAULT_COLS = {"loaded_at"}


# ==========================================================
# HELPERS
# ==========================================================
def find_source_file():
    """Returns the CSV path. Falls back to the only .csv in the folder."""
    path = DATA_FOLDER / SOURCE_FILE
    if path.exists():
        return path

    csv_files = list(DATA_FOLDER.glob("*.csv"))
    if len(csv_files) == 1:
        print(f"  '{SOURCE_FILE}' not found, using the only CSV in the folder: {csv_files[0].name}")
        return csv_files[0]

    raise FileNotFoundError(
        f"Could not find '{SOURCE_FILE}' in {DATA_FOLDER} "
        f"(CSV files found: {[f.name for f in csv_files]})"
    )


def read_source_csv(path):
    """
    Reads the CSV with every value as text (matches the VARCHAR staging table).
    The DataCo file is usually Latin-1 encoded, so we try UTF-8 first and fall back.
    Empty cells become NULL (None), not empty strings.
    """
    df = None
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=encoding)
            print(f"  Read file using encoding: {encoding}")
            break
        except UnicodeDecodeError:
            continue

    df.columns = [c.strip() for c in df.columns]
    df = df.astype(object).where(df.ne(""), None)
    return df


def get_staging_columns(cursor):
    """Reads the staging table's source-data columns (in table order) from SQL Server."""
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = 'staging' AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """,
        SOURCE_TABLE_NAME,
    )
    skip = set(LOADER_COLS) | DEFAULT_COLS
    return [row[0] for row in cursor.fetchall() if row[0] not in skip]


def align_columns(df, staging_cols):
    """Matches CSV headers to staging columns (ignoring case/spaces) and orders them."""
    csv_lookup = {c.strip().lower(): c for c in df.columns}

    missing = [c for c in staging_cols if c.lower() not in csv_lookup]
    if missing:
        raise ValueError(f"These staging columns are missing in the CSV: {missing}")

    extra = [c for c in df.columns if c.strip().lower() not in {s.lower() for s in staging_cols}]
    if extra:
        print(f"  Warning: CSV columns not in staging (ignored): {extra}")

    return df[[csv_lookup[c.lower()] for c in staging_cols]]


# ==========================================================
# MAIN EXECUTION
# ==========================================================
def run_staging_load():
    """Loads the CSV into staging.supply_chain and logs the run in ops.*. Returns True/False."""
    started = time.perf_counter()
    job_id = str(uuid.uuid4())
    print(f"--- Starting Staging Load | Job: {job_id} ---")

    with get_sql_connection() as conn:
        cursor = conn.cursor()

        # Register the job + task first (committed, so a failure is still recorded)
        cursor.execute(
            "INSERT INTO ops.job_runs (job_run_id, pipeline_name, status) VALUES (?, ?, 'Running')",
            job_id, PIPELINE_NAME,
        )
        cursor.execute(
            "INSERT INTO ops.task_runs (job_run_id, task_name, status) "
            "OUTPUT INSERTED.task_run_id VALUES (?, ?, 'Running')",
            job_id, TARGET_TABLE,
        )
        task_id = cursor.fetchone()[0]
        conn.commit()

        try:
            path = find_source_file()
            print(f"Processing file: {path.name}")

            df = read_source_csv(path)
            rows_read = len(df)
            print(f"  Rows read from CSV: {rows_read:,}")

            staging_cols = get_staging_columns(cursor)
            df = align_columns(df, staging_cols)

            # Staging is a landing area: wipe it, then load fresh (same transaction)
            cursor.execute(f"TRUNCATE TABLE {TARGET_TABLE}")

            insert_cols = staging_cols + LOADER_COLS
            cols_sql = ", ".join(f"[{c}]" for c in insert_cols)
            placeholders = ", ".join(["?"] * len(insert_cols))
            insert_sql = f"INSERT INTO {TARGET_TABLE} ({cols_sql}) VALUES ({placeholders})"

            cursor.fast_executemany = True
            rows = df.values.tolist()
            for start in range(0, rows_read, CHUNK_SIZE):
                chunk = [r + [job_id, path.name] for r in rows[start:start + CHUNK_SIZE]]
                cursor.executemany(insert_sql, chunk)
                print(f"  Inserted {min(start + CHUNK_SIZE, rows_read):,} / {rows_read:,}")

            # Safety check: what we inserted must equal what we read
            cursor.execute(f"SELECT COUNT(*) FROM {TARGET_TABLE} WHERE batch_id = ?", job_id)
            rows_inserted = cursor.fetchone()[0]
            if rows_inserted != rows_read:
                raise RuntimeError(f"Row count mismatch: read {rows_read}, inserted {rows_inserted}")

            conn.commit()

            # Audit + close the task and the job
            stat = path.stat()
            modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).replace(tzinfo=None)
            elapsed = round(time.perf_counter() - started, 4)

            cursor.execute(
                "INSERT INTO ops.source_file_audit "
                "(job_run_id, source_table, file_name, file_size_bytes, row_count, file_modified_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                job_id, SOURCE_TABLE_NAME, path.name, stat.st_size, rows_read, modified,
            )
            cursor.execute(
                "UPDATE ops.task_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, rows_read = ?, rows_inserted = ?, rows_rejected = 0 "
                "WHERE task_run_id = ?",
                elapsed, rows_read, rows_inserted, task_id,
            )
            cursor.execute(
                "UPDATE ops.job_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ? WHERE job_run_id = ?",
                elapsed, job_id,
            )
            conn.commit()

            print(f"--- Staging Load Complete: {rows_inserted:,} rows in {elapsed} sec ---")
            return True

        except Exception as e:
            conn.rollback()   # undo the TRUNCATE + partial inserts
            message = str(e)[:4000]
            elapsed = round(time.perf_counter() - started, 4)
            cursor.execute(
                "UPDATE ops.task_runs SET status = 'Failed', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, message = ? WHERE task_run_id = ?",
                elapsed, message, task_id,
            )
            cursor.execute(
                "UPDATE ops.job_runs SET status = 'Failed', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, message = ? WHERE job_run_id = ?",
                elapsed, message, job_id,
            )
            conn.commit()
            print(f"!!! Error Occurred: {e}")
            return False


if __name__ == "__main__":
    sys.exit(0 if run_staging_load() else 1)
