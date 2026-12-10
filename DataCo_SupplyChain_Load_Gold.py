import sys
import time
import uuid
from pathlib import Path

# These names must match the file names of your own modules
from DataCo_SupplyChain_SQLServerConnection import get_sql_connection
from DataCo_SupplyChain_RunSQLScript import execute_sql_file

# ==========================================================
# CONFIGURATION
# ==========================================================
PIPELINE_NAME = "Gold_Deploy"
TASK_NAME = "gold.views"

# Folder with the .sql files (D:\NTI\Graduation_Project\SQL, next to the Python folder)
SQL_FOLDER = Path(__file__).parent.parent / "SQL"
GOLD_SQL_PATTERN = "04_*GoldLayer*.sql"

EXPECTED_VIEWS = [
    "dim_date", "dim_customer", "dim_product", "dim_order_location",
    "dim_shipping", "dim_order_info", "fact_order_items",
]

# (foreign key in the fact, dimension view, key column in the dimension)
RELATIONSHIPS = [
    ("customer_key",       "dim_customer",       "customer_key"),
    ("product_key",        "dim_product",        "product_key"),
    ("order_location_key", "dim_order_location", "order_location_key"),
    ("shipping_key",       "dim_shipping",       "shipping_key"),
    ("order_info_key",     "dim_order_info",     "order_info_key"),
    ("order_date_key",     "dim_date",           "date_key"),
    ("shipping_date_key",  "dim_date",           "date_key"),
]


# ==========================================================
# HELPERS
# ==========================================================
def find_gold_sql():
    files = sorted(SQL_FOLDER.glob(GOLD_SQL_PATTERN))
    if not files:
        raise FileNotFoundError(f"No file matching '{GOLD_SQL_PATTERN}' in {SQL_FOLDER}")
    return files[0]


def log_dq(cursor, job_id, table_name, test_name, failed_count, status, details=None):
    cursor.execute(
        "INSERT INTO ops.data_quality_results "
        "(job_run_id, table_name, test_name, status, failed_row_count, details) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        job_id, table_name, test_name, status, failed_count, details,
    )
    print(f"  [{status:<4}] {test_name}: {failed_count:,}")
    return status == "Pass"


def validate_gold(cursor, job_id):
    """Checks the deployed star schema. Returns (fact_rows, silver_items, number_of_failed_checks)."""
    failed = 0

    # 1. All 7 views exist
    cursor.execute(
        "SELECT v.name FROM sys.views v JOIN sys.schemas s ON s.schema_id = v.schema_id "
        "WHERE s.name = 'gold'"
    )
    existing = {row[0] for row in cursor.fetchall()}
    missing = [v for v in EXPECTED_VIEWS if v not in existing]
    ok = log_dq(cursor, job_id, "gold", "Check_Views_Exist", len(missing),
                "Pass" if not missing else "Fail",
                f"missing: {missing}" if missing else None)
    failed += not ok
    if missing:
        return 0, 0, failed

    # 2. Row counts of every view
    print("  Row counts:")
    counts = {}
    for view in EXPECTED_VIEWS:
        cursor.execute(f"SELECT COUNT(*) FROM gold.{view}")
        counts[view] = cursor.fetchone()[0]
        print(f"    gold.{view:<20} {counts[view]:>10,}")
    fact_rows = counts["fact_order_items"]

    # 3. Fact must contain exactly one row per order item in Silver
    cursor.execute("SELECT COUNT(DISTINCT order_item_id) FROM silver.supply_chain")
    silver_items = cursor.fetchone()[0]
    diff = abs(fact_rows - silver_items)
    ok = log_dq(cursor, job_id, "gold.fact_order_items", "Check_Fact_Rows_Match_Silver", diff,
                "Pass" if diff == 0 else "Fail",
                f"fact={fact_rows}, silver distinct order items={silver_items}" if diff else None)
    failed += not ok

    # 4. Dimension keys must be unique
    for view in EXPECTED_VIEWS[:-1]:
        key = "date_key" if view == "dim_date" else f"{view[4:]}_key"
        cursor.execute(f"SELECT COUNT(*) - COUNT(DISTINCT [{key}]) FROM gold.{view}")
        dups = cursor.fetchone()[0]
        ok = log_dq(cursor, job_id, f"gold.{view}", f"Check_Unique_{key}", dups,
                    "Pass" if dups == 0 else "Fail")
        failed += not ok

    # 5. Every fact key must find its dimension row (no orphans)
    for fk, dim, pk in RELATIONSHIPS:
        cursor.execute(
            f"SELECT COUNT(*) FROM gold.fact_order_items f "
            f"LEFT JOIN gold.{dim} d ON f.[{fk}] = d.[{pk}] WHERE d.[{pk}] IS NULL"
        )
        orphans = cursor.fetchone()[0]
        ok = log_dq(cursor, job_id, "gold.fact_order_items", f"Check_Orphan_{fk}", orphans,
                    "Pass" if orphans == 0 else "Fail")
        failed += not ok

    return fact_rows, silver_items, failed


# ==========================================================
# MAIN EXECUTION
# ==========================================================
def run_gold_load():
    """Deploys the Gold views (04 script) and validates the star schema. Returns True/False."""
    started = time.perf_counter()
    job_id = str(uuid.uuid4())
    print("=" * 70)
    print(f"  GOLD VIEW LAYER DEPLOYMENT | Job: {job_id}")
    print("=" * 70)

    with get_sql_connection() as conn:
        cursor = conn.cursor()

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
            # 1. Deploy the views
            sql_path = find_gold_sql()
            print(f"\n[1/2] Deploying views from: {sql_path.name}")
            if not execute_sql_file(sql_path):
                raise RuntimeError("The Gold SQL script failed. See the error above.")

            # 2. Validate the star schema
            print("\n[2/2] Validating the star schema...")
            fact_rows, silver_items, failed = validate_gold(cursor, job_id)
            conn.commit()

            if fact_rows == 0:
                print("  Warning: gold.fact_order_items is empty. Has the Silver layer been loaded?")

            elapsed = round(time.perf_counter() - started, 4)
            note = f"{failed} validation check(s) failed" if failed else None
            cursor.execute(
                "UPDATE ops.task_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, rows_read = ?, rows_inserted = ?, message = ? WHERE task_run_id = ?",
                elapsed, silver_items, fact_rows, note, task_id,
            )
            cursor.execute(
                "UPDATE ops.job_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, message = ? WHERE job_run_id = ?",
                elapsed, note, job_id,
            )
            conn.commit()

            print("\n" + "=" * 70)
            if failed:
                print(f"  GOLD DEPLOYED, BUT {failed} VALIDATION CHECK(S) FAILED "
                      f"(see ops.data_quality_results)")
            else:
                print("  GOLD VIEW LAYER DEPLOYMENT SUCCESSFUL - all checks passed")
            print(f"  Time: {elapsed} sec")
            print("=" * 70)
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
            print(f"\n!!! GOLD DEPLOYMENT FAILED: {type(e).__name__}: {e}")
            return False


if __name__ == "__main__":
    sys.exit(0 if run_gold_load() else 1)
