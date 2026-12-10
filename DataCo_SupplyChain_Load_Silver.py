import sys
import time
import uuid

# This name must match the file name of your connection module
from DataCo_SupplyChain_SQLServerConnection import get_sql_connection

# ==========================================================
# CONFIGURATION
# ==========================================================
PIPELINE_NAME = "Silver_Load"
TASK_NAME = "silver.supply_chain"

# One line per Silver column:  (silver column, bronze column, type, size)
#   'str' : size = max length (None = no limit)      'int' : whole number
#   'dec' : size = (precision, scale)                'dt'  : date + time
#   'bit' : 1 / 0
COLUMNS = [
    # Order & transaction
    ("order_id",                    "Order Id",                       "int", None),
    ("order_item_id",               "Order Item Id",                  "int", None),
    ("order_date",                  "order date (DateOrders)",        "dt",  None),
    ("order_status",                "Order Status",                   "str", 50),
    ("transaction_type",            "Type",                           "str", 50),
    # Shipping & delivery
    ("shipping_date",               "shipping date (DateOrders)",     "dt",  None),
    ("shipping_mode",               "Shipping Mode",                  "str", 50),
    ("delivery_status",             "Delivery Status",                "str", 50),
    ("days_for_shipping_real",      "Days for shipping (real)",       "int", None),
    ("days_for_shipment_scheduled", "Days for shipment (scheduled)",  "int", None),
    ("late_delivery_risk",          "Late_delivery_risk",             "bit", None),
    # Customer
    ("customer_id",                 "Customer Id",                    "int", None),
    ("customer_fname",              "Customer Fname",                 "str", 100),
    ("customer_lname",              "Customer Lname",                 "str", 100),
    ("customer_email",              "Customer Email",                 "str", 150),
    ("customer_segment",            "Customer Segment",               "str", 50),
    ("customer_street",             "Customer Street",                "str", 255),
    ("customer_city",               "Customer City",                  "str", 100),
    ("customer_state",              "Customer State",                 "str", 100),
    ("customer_country",            "Customer Country",               "str", 100),
    ("customer_zipcode",            "Customer Zipcode",               "str", 20),
    # Product, category, department
    ("product_card_id",             "Product Card Id",                "int", None),
    ("product_name",                "Product Name",                   "str", 255),
    ("product_price",               "Product Price",                  "dec", (18, 2)),
    ("product_status",              "Product Status",                 "int", None),
    ("product_description",         "Product Description",            "str", None),
    ("product_image",               "Product Image",                  "str", 1000),
    ("category_id",                 "Category Id",                    "int", None),
    ("category_name",               "Category Name",                  "str", 100),
    ("department_id",               "Department Id",                  "int", None),
    ("department_name",             "Department Name",                "str", 100),
    # Order geography
    ("market",                      "Market",                         "str", 50),
    ("order_region",                "Order Region",                   "str", 100),
    ("order_country",               "Order Country",                  "str", 100),
    ("order_state",                 "Order State",                    "str", 100),
    ("order_city",                  "Order City",                     "str", 100),
    ("order_zipcode",               "Order Zipcode",                  "str", 20),
    ("latitude",                    "Latitude",                       "dec", (10, 6)),
    ("longitude",                   "Longitude",                      "dec", (10, 6)),
    # Financial measures
    ("order_item_quantity",         "Order Item Quantity",            "int", None),
    ("order_item_product_price",    "Order Item Product Price",       "dec", (18, 2)),
    ("order_item_discount",         "Order Item Discount",            "dec", (18, 2)),
    ("order_item_discount_rate",    "Order Item Discount Rate",       "dec", (8, 4)),
    ("sales",                       "Sales",                          "dec", (18, 2)),
    ("order_item_total",            "Order Item Total",               "dec", (18, 2)),
    ("sales_per_customer",          "Sales per customer",             "dec", (18, 2)),
    ("benefit_per_order",           "Benefit per order",              "dec", (18, 2)),
    ("order_profit_per_order",      "Order Profit Per Order",         "dec", (18, 2)),
    ("order_item_profit_ratio",     "Order Item Profit Ratio",        "dec", (8, 4)),
]

# These Silver columns are NOT NULL, so a row without them is rejected
KEY_COLS = ["order_id", "order_item_id", "customer_id", "product_card_id"]

SILVER_METADATA = {"silver_record_id", "silver_batch_id", "silver_loaded_at"}

VALID_SQL = " AND ".join(f"[{c}] IS NOT NULL" for c in KEY_COLS)


# ==========================================================
# SQL BUILDERS (the cleaning rules live here)
# ==========================================================
def clean(bronze_col):
    """Trim spaces; empty text becomes NULL."""
    return f"NULLIF(LTRIM(RTRIM([{bronze_col}])), '')"


def parse_expr(bronze_col, kind, size):
    """T-SQL expression that converts one Bronze text column to its Silver type."""
    c = clean(bronze_col)
    if kind == "str":
        return f"LEFT({c}, {size})" if size else c
    if kind == "int":
        # via DECIMAL so values like '4.0' also work
        return f"TRY_CAST(TRY_CAST({c} AS DECIMAL(18,2)) AS INT)"
    if kind == "dec":
        p, s = size
        return f"TRY_CAST({c} AS DECIMAL({p},{s}))"
    if kind == "dt":
        # 101 = US format mm/dd/yyyy hh:mi (the DataCo format), 120 = ISO yyyy-mm-dd
        return (f"COALESCE(TRY_CONVERT(DATETIME2(0), {c}, 101), "
                f"TRY_CONVERT(DATETIME2(0), {c}, 120))")
    if kind == "bit":
        return (f"CASE WHEN {c} IN ('1','TRUE','Y','YES') THEN CAST(1 AS BIT) "
                f"WHEN {c} IN ('0','FALSE','N','NO') THEN CAST(0 AS BIT) END")
    raise ValueError(f"Unknown column type: {kind}")


def build_parse_sql():
    """
    SELECT ... INTO #parsed: every Bronze row converted to Silver types, plus a
    bad_<col> flag = 1 when the Bronze value was NOT empty but could not be converted.
    """
    parts = ["[bronze_record_id]", "[loaded_at]"]
    for silver, bronze, kind, size in COLUMNS:
        parts.append(f"{parse_expr(bronze, kind, size)} AS [{silver}]")
    for silver, bronze, kind, size in COLUMNS:
        if kind != "str":
            parts.append(
                f"CASE WHEN {clean(bronze)} IS NOT NULL AND "
                f"{parse_expr(bronze, kind, size)} IS NULL THEN 1 ELSE 0 END AS [bad_{silver}]"
            )
    return "SELECT " + ",\n       ".join(parts) + "\nINTO #parsed\nFROM bronze.supply_chain"


def build_insert_sql():
    silver_cols = [c[0] for c in COLUMNS]
    cols_sql = ", ".join(["silver_batch_id"] + [f"[{c}]" for c in silver_cols])
    select_sql = ", ".join(f"[{c}]" for c in silver_cols)
    return (
        f"INSERT INTO silver.supply_chain ({cols_sql})\n"
        f"SELECT CAST(? AS UNIQUEIDENTIFIER), {select_sql}\n"
        f"FROM (\n"
        f"    SELECT *, ROW_NUMBER() OVER (\n"
        f"               PARTITION BY order_item_id\n"
        f"               ORDER BY loaded_at DESC, bronze_record_id DESC) AS rn\n"
        f"    FROM #parsed\n"
        f"    WHERE {VALID_SQL}\n"
        f") x\n"
        f"WHERE rn = 1"
    )


def build_stats_sql():
    """One pass over #parsed: total rows, valid rows, rows with bad values, bad count per column."""
    bad_cols = [f"bad_{c[0]}" for c in COLUMNS if c[2] != "str"]
    any_bad = " + ".join(f"[{b}]" for b in bad_cols)
    per_col = ", ".join(
        f"SUM(CASE WHEN {VALID_SQL} THEN [{b}] ELSE 0 END)" for b in bad_cols
    )
    return (
        f"SELECT COUNT(*), "
        f"SUM(CASE WHEN {VALID_SQL} THEN 1 ELSE 0 END), "
        f"SUM(CASE WHEN {VALID_SQL} AND ({any_bad}) > 0 THEN 1 ELSE 0 END), "
        f"{per_col} FROM #parsed"
    ), bad_cols


# ==========================================================
# HELPERS
# ==========================================================
def get_columns(cursor, schema, table):
    cursor.execute(
        "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
        schema, table,
    )
    return [row[0] for row in cursor.fetchall()]


def check_table_definitions(cursor):
    """Stops early if COLUMNS does not match the real Silver / Bronze tables."""
    silver_actual = {c for c in get_columns(cursor, "silver", "supply_chain")} - SILVER_METADATA
    silver_expected = {c[0] for c in COLUMNS}
    if silver_actual != silver_expected:
        raise ValueError(
            f"COLUMNS does not match silver.supply_chain. "
            f"Missing in script: {sorted(silver_actual - silver_expected)} | "
            f"Not in table: {sorted(silver_expected - silver_actual)}"
        )

    bronze_actual = set(get_columns(cursor, "bronze", "supply_chain"))
    missing = [c[1] for c in COLUMNS if c[1] not in bronze_actual]
    if missing:
        raise ValueError(f"These columns are not in bronze.supply_chain: {missing}")


def log_dq(cursor, job_id, test_name, failed_count, status, details=None):
    cursor.execute(
        "INSERT INTO ops.data_quality_results "
        "(job_run_id, table_name, test_name, status, failed_row_count, details) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        job_id, TASK_NAME, test_name, status, failed_count, details,
    )
    print(f"  DQ [{status:<4}] {test_name}: {failed_count:,}" + (f"  ({details})" if details else ""))


# ==========================================================
# MAIN EXECUTION
# ==========================================================
def run_silver_load():
    """Bronze -> Silver (clean, convert types, deduplicate). Returns True/False."""
    started = time.perf_counter()
    job_id = str(uuid.uuid4())
    print(f"--- Starting Silver Layer Load (Bronze -> Silver) | Job: {job_id} ---")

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
            check_table_definitions(cursor)

            # 1. Convert every Bronze row to Silver types into a temp table
            print("  Converting Bronze rows to Silver types...")
            cursor.execute("DROP TABLE IF EXISTS #parsed")
            cursor.execute(build_parse_sql())

            # 2. Statistics: what was good, what was rejected, what could not be converted
            stats_sql, bad_cols = build_stats_sql()
            cursor.execute(stats_sql)
            stats = cursor.fetchone()
            rows_read, valid_rows, rows_with_bad = stats[0], stats[1] or 0, stats[2] or 0
            per_col_bad = dict(zip(bad_cols, stats[3:]))
            rejected = rows_read - valid_rows
            if rows_read == 0:
                raise RuntimeError("bronze.supply_chain is empty. Run the Bronze load first.")
            print(f"  Bronze rows: {rows_read:,} | valid: {valid_rows:,} | rejected: {rejected:,}")

            # 3. Full refresh of Silver, keeping the newest row per order_item_id
            cursor.execute("TRUNCATE TABLE silver.supply_chain")
            cursor.execute(build_insert_sql(), job_id)

            cursor.execute("SELECT COUNT(*) FROM silver.supply_chain WHERE silver_batch_id = ?", job_id)
            rows_inserted = cursor.fetchone()[0]
            duplicates = valid_rows - rows_inserted
            print(f"  Inserted into silver.supply_chain: {rows_inserted:,} rows")

            # 4. Data quality results
            print("  Data quality checks:")
            log_dq(cursor, job_id, "Check_Null_Keys", rejected,
                   "Pass" if rejected == 0 else "Fail",
                   "order_id / order_item_id / customer_id / product_card_id missing or invalid"
                   if rejected else None)

            log_dq(cursor, job_id, "Check_Duplicate_Order_Item_Id", duplicates,
                   "Pass" if duplicates == 0 else "Warn",
                   "older copies of the same order_item_id were dropped" if duplicates else None)

            bad_detail = ", ".join(
                f"{col[4:]}={n}" for col, n in per_col_bad.items() if n
            ) or None
            log_dq(cursor, job_id, "Check_Unconvertible_Values", rows_with_bad,
                   "Pass" if rows_with_bad == 0 else "Fail", bad_detail)

            cursor.execute("SELECT COUNT(*) FROM silver.supply_chain WHERE order_item_quantity <= 0")
            n = cursor.fetchone()[0]
            log_dq(cursor, job_id, "Check_Quantity_Not_Positive", n, "Pass" if n == 0 else "Warn")

            cursor.execute("SELECT COUNT(*) FROM silver.supply_chain WHERE shipping_date < order_date")
            n = cursor.fetchone()[0]
            log_dq(cursor, job_id, "Check_Shipped_Before_Ordered", n, "Pass" if n == 0 else "Warn")

            conn.commit()

            # 5. Close the task and the job
            elapsed = round(time.perf_counter() - started, 4)
            note = f"Duplicates removed: {duplicates}" if duplicates else None
            cursor.execute(
                "UPDATE ops.task_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, rows_read = ?, rows_inserted = ?, rows_rejected = ?, message = ? "
                "WHERE task_run_id = ?",
                elapsed, rows_read, rows_inserted, rejected, note, task_id,
            )
            cursor.execute(
                "UPDATE ops.job_runs SET status = 'Success', ended_at = SYSUTCDATETIME(), "
                "duration_sec = ?, message = ? WHERE job_run_id = ?",
                elapsed, note, job_id,
            )
            conn.commit()

            print(f"--- Silver Layer Load Complete: {rows_inserted:,} rows in {elapsed} sec ---")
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
            print(f"!!! Error during Silver Load: {e}")
            return False


if __name__ == "__main__":
    sys.exit(0 if run_silver_load() else 1)
