"""
Main entry point: iterates over all 50 input JSON files,
runs the multi-agent pipeline via Coordinator, writes output files
and appends to trace.jsonl.
"""

import json
import os
import sys

# Allow imports from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.db_helper import OlistDatabase
from src.agents import coordinator

# ── Paths ────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
INPUT_DIR = os.path.join(BASE_DIR, "input")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
TRACE_PATH = os.path.join(BASE_DIR, "logging", "trace.jsonl")


def main():
    # ── Load database once ────────────────────────────────────────────────────
    db = OlistDatabase(DATA_DIR)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(TRACE_PATH), exist_ok=True)

    # Collect input files EC_001.json ... EC_050.json in sorted order
    input_files = sorted(
        f for f in os.listdir(INPUT_DIR) if f.endswith(".json")
    )

    if not input_files:
        print("No input files found in the 'input/' directory. Exiting.")
        sys.exit(1)

    print(f"Found {len(input_files)} input files. Starting pipeline...\n")

    START_INDEX = 19  # Set to 1 to run from start, or >1 to resume (e.g. 19)

    mode = "w" if START_INDEX == 1 else "a"
    with open(TRACE_PATH, mode, encoding="utf-8") as trace_file:
        for idx, filename in enumerate(input_files, start=1):
            if idx < START_INDEX:
                continue

            input_path = os.path.join(INPUT_DIR, filename)
            output_path = os.path.join(OUTPUT_DIR, filename)

            with open(input_path, "r", encoding="utf-8") as f:
                case = json.load(f)

            case_id = case.get("case_id", filename.replace(".json", ""))
            print(f"[{idx:02d}/{len(input_files)}] Processing {case_id}...", end=" ", flush=True)

            try:
                output, trace_entry = coordinator.run(case, db)
                status_icon = "✓" if trace_entry.get("status") == "OK" else "✗"
            except Exception as e:
                print(f"ERROR: {e}")
                output = {"case_id": case_id, "error": str(e)}
                trace_entry = {"case_id": case_id, "status": "ERROR", "error": str(e)}
                status_icon = "✗"

            # Write output JSON
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output, f, ensure_ascii=False, indent=2)

            # Append trace entry
            trace_file.write(json.dumps(trace_entry, ensure_ascii=False) + "\n")
            trace_file.flush()

            primary = output.get("assessment", {}).get("primary_issue", "N/A")
            refund = output.get("financial_resolution", {}).get("recommended_refund_brl", 0)
            print(f"{status_icon}  [{primary}]  refund={refund:.2f} BRL")

    print(f"\nDone! {len(input_files)} cases processed.")
    print(f"Outputs → {OUTPUT_DIR}")
    print(f"Trace   → {TRACE_PATH}")


if __name__ == "__main__":
    main()
