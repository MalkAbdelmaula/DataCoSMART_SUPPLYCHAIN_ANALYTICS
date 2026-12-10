import argparse
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent

# The exact order of the pipeline: (short name, script, what it does)
STEPS = [
    ("staging", "DataCo_SupplyChain_master_load_staging.py", "CSV -> Staging"),
    ("bronze",  "DataCo_SupplyChain_Load_Bronze.py",         "Staging -> Bronze (raw history)"),
    ("silver",  "DataCo_SupplyChain_Load_Silver.py",         "Bronze -> Silver (clean + convert types)"),
    ("gold",    "DataCo_SupplyChain_Load_Gold.py",           "Deploy Gold views + validate star schema"),
]

# Builds the database structure (runs every .sql file in the SQL folder)
SETUP_SCRIPT = "DataCo_SupplyChain_RunSQLScript.py"


def run_script(script_name, extra_args=None):
    """Runs a script with the same Python that runs this file. Returns its exit code."""
    script_path = BASE_DIR / script_name
    if not script_path.exists():
        print(f"\n ERROR: Script '{script_name}' not found at {script_path.resolve()}")
        return 1

    # cwd=BASE_DIR makes sure the scripts can import each other
    result = subprocess.run([sys.executable, str(script_path), *(extra_args or [])], cwd=BASE_DIR)
    return result.returncode


def print_summary(results):
    print("\n" + "-" * 60)
    print(f"{'STEP':<28}{'STATUS':<10}{'TIME (sec)':>12}")
    print("-" * 60)
    for label, status, seconds in results:
        print(f"{label:<28}{status:<10}{seconds:>12.1f}")
    print("-" * 60)


def main():
    parser = argparse.ArgumentParser(description="DataCo Supply Chain data pipeline")
    parser.add_argument("--setup", action="store_true",
                        help="First build/refresh the database structure from the SQL folder")
    parser.add_argument("--reset", action="store_true",
                        help="With --setup: ALSO drop and recreate the whole database (deletes ALL data)")
    parser.add_argument("--start-from", choices=[s[0] for s in STEPS], default=STEPS[0][0],
                        help="Resume the pipeline from this step (useful after a failure)")
    args = parser.parse_args()

    if args.reset and not args.setup:
        parser.error("--reset only works together with --setup")

    if args.reset:
        answer = input("--reset will DROP the database and delete ALL its data. Type YES to continue: ")
        if answer.strip() != "YES":
            print("Cancelled.")
            sys.exit(0)

    print("=========================================")
    print("STARTING DATACO SUPPLY CHAIN DATA PIPELINE")
    print("=========================================")

    # Build the plan
    plan = []
    if args.setup:
        setup_args = ["--all"] + (["--reset"] if args.reset else [])
        plan.append(("Setup (SQL scripts)", SETUP_SCRIPT, setup_args))

    start_index = [s[0] for s in STEPS].index(args.start_from)
    for short, script, description in STEPS[start_index:]:
        plan.append((f"{short}: {description}", script, []))

    results = []
    pipeline_started = time.perf_counter()

    for label, script, extra in plan:
        print(f"\n [STARTING] {label}")
        step_started = time.perf_counter()
        code = run_script(script, extra)
        seconds = time.perf_counter() - step_started

        if code == 0:
            print(f" [SUCCESS] {script}")
            results.append((label.split(":")[0], "OK", seconds))
        else:
            print(f" [FAILED] '{script}' exited with error code {code}.")
            print(" Stopping the pipeline to prevent corrupt data flow.")
            results.append((label.split(":")[0], "FAILED", seconds))
            print_summary(results)
            step_name = next((s[0] for s in STEPS if s[1] == script), None)
            if step_name:
                print(f"\n Fix the error, then resume with:\n"
                      f"   python {Path(__file__).name} --start-from {step_name}")
            print(" Details of every run: SELECT * FROM ops.job_runs ORDER BY started_at DESC")
            sys.exit(code)

    print_summary(results)
    print(f" Total time: {time.perf_counter() - pipeline_started:.1f} sec")
    print("\n=========================================")
    print(" PIPELINE COMPLETED SUCCESSFULLY!")
    print("=========================================")


if __name__ == "__main__":
    main()
