import os
import json
import glob
import time
from data_loader import DataLoader
from agents import CoordinatorAgent
from models import MODEL_NAME, PARAMETER_SIZE, PROVIDER

def run_pipeline():
    base_dir = os.path.dirname(__file__)
    input_dir = os.path.join(base_dir, "input")
    output_dir = os.path.join(base_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    print("=== STARTING MULTI-AGENT E-COMMERCE DISPUTE RESOLUTION ===")
    print(f"Model: {MODEL_NAME} ({PARAMETER_SIZE}) via {PROVIDER}")

    data_loader = DataLoader(os.path.join(base_dir, "data"))
    data_loader.load_data()

    coordinator = CoordinatorAgent(data_loader)

    input_files = sorted(glob.glob(os.path.join(input_dir, "EC_*.json")))
    print(f"Found {len(input_files)} input cases in {input_dir}")

    all_traces = []
    processed_count = 0

    for file_path in input_files:
        with open(file_path, "r", encoding="utf-8") as f:
            case_input = json.load(f)

        case_id = case_input["case_id"]
        
        # Every case is independently checked by the declared LLM verifier.
        output_data, traces = coordinator.process_case(case_input)

        # Write output JSON
        out_file_path = os.path.join(output_dir, f"{case_id}.json")
        with open(out_file_path, "w", encoding="utf-8") as out_f:
            json.dump(output_data, out_f, indent=2, ensure_ascii=False)

        all_traces.extend(traces)
        processed_count += 1
        print(f"[{processed_count:02d}/50] Processed {case_id} -> Primary Issue: {output_data['assessment']['primary_issue']}")

    # Write trace.jsonl (Fresh run) - Saved at both root and logging/ folder for compatibility
    logging_dir = os.path.join(base_dir, "logging")
    os.makedirs(logging_dir, exist_ok=True)

    trace_paths = [
        os.path.join(base_dir, "trace.jsonl"),
        os.path.join(logging_dir, "trace.jsonl")
    ]
    for tp in trace_paths:
        with open(tp, "w", encoding="utf-8") as trace_f:
            for t in all_traces:
                trace_f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"Saved execution traces ({len(all_traces)} events) to root and logging/ folder")

    # Write metadata.json
    metadata_content = {
        "model_name": f"meta-llama/{MODEL_NAME}",
        "parameter_size": PARAMETER_SIZE,
        "provider": PROVIDER,
        "framework": "Custom Python Multi-Agent Architecture (A2A)",
        "runtime": "Python 3.11"
    }

    metadata_paths = [
        os.path.join(base_dir, "metadata.json"),
        os.path.join(logging_dir, "metadata.json")
    ]
    for mp in metadata_paths:
        with open(mp, "w", encoding="utf-8") as meta_f:
            json.dump(metadata_content, meta_f, indent=2, ensure_ascii=False)
    print(f"Saved metadata to root and logging/ folder")

    print("\n=== PIPELINE COMPLETED SUCCESSFULLY! ===")

if __name__ == "__main__":
    run_pipeline()
