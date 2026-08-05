import json
import zipfile
from pathlib import Path
from config import INPUT_DIR, OUTPUT_DIR, TRACE_FILE_PATH, BASE_DIR
from src.models import CaseInput
from src.agents.coordinator_agent import CoordinatorAgent

def run_batch_pipeline():
    print("=" * 60)
    print("K3 Day 09 - Multi-Agent Dispute Resolution Pipeline")
    print("=" * 60)

    # Clear trace file for clean run
    if TRACE_FILE_PATH.exists():
        TRACE_FILE_PATH.unlink()

    coordinator = CoordinatorAgent()

    # Find all input JSON files
    input_files = sorted(list(INPUT_DIR.glob("EC_*.json")))

    if not input_files:
        print(f"[!] Thu muc '{INPUT_DIR}' hien chua co file input (EC_*.json).")
        print("-> Vui long chep 50 file EC_001.json -> EC_050.json vao thu muc input/ roi chay lai main.py.")
        return

    print(f"[+] Phat hien {len(input_files)} file input. Bat dau xu ly...")

    processed_count = 0
    for file_path in input_files:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            case_input = CaseInput(**data)
            case_output = coordinator.process_case(case_input)

            # Write output JSON
            output_file_path = OUTPUT_DIR / f"{case_input.case_id}.json"
            with open(output_file_path, "w", encoding="utf-8") as f:
                f.write(json.dumps(case_output.model_dump(), indent=2, ensure_ascii=False))

            processed_count += 1
            print(f"  [OK] Processed {case_input.case_id} -> {case_output.assessment.primary_issue} ({case_output.assessment.case_status})")

        except Exception as e:
            print(f"  [ERROR] Loi khi xu ly file {file_path.name}: {e}")

    print(f"\n[SUCCESS] Hoan thanh xu ly {processed_count}/{len(input_files)} cases.")

    # Create submission zip file if output files exist
    output_files = sorted(list(OUTPUT_DIR.glob("EC_*.json")))
    if len(output_files) == 50:
        zip_path = BASE_DIR / "output_submission.zip"
        create_submission_zip(zip_path, output_files)
        print(f"[ZIP] Da dong goi thanh cong file nop bai: {zip_path.name} (chua 50 file JSON).")

def create_submission_zip(zip_path: Path, files):
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for f in files:
            zipf.write(f, arcname=f"output/{f.name}")


if __name__ == "__main__":
    run_batch_pipeline()
