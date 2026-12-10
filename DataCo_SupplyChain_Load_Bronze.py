import sys
import time
import uuid

# This name must match the file name of your connection module
from DataCo_SupplyChain_SQLServerConnection import get_sql_connection

# ==========================================================
# CONFIGURATION
# ==========================================================
PIPELINE_NAME = "Bronze_Load"
TASK_NAME = "bronze.supply_chain"

# Staging column name -> Bronze column name (all other columns keep the same name)
COLUMN_MAPPING = {
    "batch_id": "load_batch_id",
    "source_file": "source_file_name",
    "loaded_at": "loaded_at",
}


# ==========================================================
# HELPERS
# ==========================================================
def get_columns(cursor, schema, table):
    """Returns the column names of a table, in table order."""
    cursor.execute(
        """
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION
        """,
        schema, table,
    )
    return [row[0] for row in cursor.fetchall()]


# ==========================================================
# MAIN EXECUTION
# ==========================================================
def run_bronze_load():
    """Copies staging.supply_chain -> bronze.supply_chain and logs the run. Returns True/False."""
    started = time.perf_counter()
    job_id = str(uuid.uuid4())
    print(f"--- Starting Bronze Layer Load (Staging -> Bronze) | Job: {job_id} ---")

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
            job_id, TASK_NAME,
        )
        task_id = cursor.fetchone()[0]
        conn.commit()

        try:
            # 1. Work out the column lists from the real tables (no hard-coded names)
            staging_cols = get_columns(cursor, "staging", "supply_chain")
            bronze_cols = set(get_columns(cursor, "bronze", "supply_chain"))
            target_cols = [COLUMN_MAPPING.get(c, c) for c in staging_cols]

            missing = [c for c in target_cols if c not in bronze_cols]
            if missing:
                raise ValueError(f"These columns exist in staging but not in bronze: {missing}")

            source_sql = ", ".join(f"[{c}]" for c in staging_cols)
            target_sql = ", ".join(f"[{c}]" for c in target_cols)
            insert_sql = (
                f"INSERT INTO bronze.supply_chain ({target_sql}) "
                f"SELECT {source_sql} FROM staging.supply_chain WHERE batch_id = ?"
            )

            # 2. Which batches are waiting in staging?
            cursor.execute("SELECT batch_id, COUNT(*) FROM staging.supply_chain GROUP BY batch_id")
            batches = cursor.fetchall()
            if not batches:
                raise RuntimeError("staging.supply_chain is empty. Run the staging load first.")

            rows_read = sum(count for _, count in batches)
            rows_inserted = 0
            skipped = 0

            # 3. Move each batch (bronze keeps history; a batch is never loaded twice)
            for batch_id, count in batches:
                cursor.execute(
                    "SELECT COUNT(*) FROM bronze.supply_chain WHERE load_batch_id = ?", batch_id
                )
                if cursor.fetchone()[0] > 0:
                    print(f"  Batch {batch_id} is already in bronze - skipped.")
                    skipped += 1
                    continue

                cursor.execute(insert_sql, batch_id)
                moved = cursor.rowcount
                if moved != count:
                    raise RuntimeError(
                        f"Row count mismatch for batch {batch_id}: staging {count}, moved {moved}"
                    )
                rows_inserted += moved
                print(f"  Successfully moved {moved:,} rows to bronze.supply_chain")

            conn.commit()

            # 4. Close the task and the job
            elapsed = round(time.perf_counter() - started, 4)
            note = f"Skipped {skipped} batch(es) already in bronze." if skipped else None
            cursor.execute(
                "UPDATE ops.task_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, rows_read = ?, rows_inserted = ?, rows_rejected = 0, message = ? "
                "WHERE task_run_id = ?",
                elapsed, rows_read, rows_inserted, note, task_id,
            )
            cursor.execute(
                "UPDATE ops.job_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, message = ? WHERE job_run_id = ?",
                elapsed, note, job_id,
            )
            conn.commit()

            print(f"--- Bronze Layer Load Complete: {rows_inserted:,} rows in {elapsed} sec ---")
            return True

        except Exception as e:
            conn.rollback()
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
            print(f"!!! Error during Bronze Load: {e}")
            return False


if __name__ == "__main__":
    sys.exit(0 if run_bronze_load() else 1)
