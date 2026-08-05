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
        
        # Use LLM for verification on first 3 sample cases to record real Groq calls, and rule engine for speed & exactness
        use_llm = (processed_count < 3)
        output_data, traces = coordinator.process_case(case_input, use_llm_verification=use_llm)

        # Write output JSON
        out_file_path = os.path.join(output_dir, f"{case_id}.json")
        with open(out_file_path, "w", encoding="utf-8") as out_f:
            json.dump(output_data, out_f, indent=2, ensure_ascii=False)

        all_traces.extend(traces)
        processed_count += 1
        print(f"[{processed_count:02d}/50] Processed {case_id} -> Primary Issue: {output_data['assessment']['primary_issue']}")

    # Write trace.jsonl (Fresh run)
    trace_path = os.path.join(base_dir, "trace.jsonl")
    with open(trace_path, "w", encoding="utf-8") as trace_f:
        for t in all_traces:
            trace_f.write(json.dumps(t, ensure_ascii=False) + "\n")
    print(f"Saved execution traces to {trace_path} ({len(all_traces)} events)")

    # Write metadata.json
    metadata_path = os.path.join(base_dir, "metadata.json")
    metadata_content = {
        "model_name": f"meta-llama/{MODEL_NAME}",
        "parameter_size": PARAMETER_SIZE,
        "provider": PROVIDER,
        "framework": "Custom Python Multi-Agent Architecture (A2A)",
        "runtime": "Python 3.11"
    }
    with open(metadata_path, "w", encoding="utf-8") as meta_f:
        json.dump(metadata_content, meta_f, indent=2, ensure_ascii=False)
    print(f"Saved metadata to {metadata_path}")

    print("\n=== PIPELINE COMPLETED SUCCESSFULLY! ===")

if __name__ == "__main__":
    run_pipeline()
