import os
import json
import glob
from data_loader import DataLoader

def validate_all():
    base_dir = os.path.dirname(__file__)
    input_dir = os.path.join(base_dir, "input")
    output_dir = os.path.join(base_dir, "output")

    data_loader = DataLoader(os.path.join(base_dir, "data"))
    data_loader.load_data()

    VALID_PRIMARY_ISSUES = {
        "canceled_order_paid",
        "unavailable_order_paid",
        "late_delivery_seller",
        "late_delivery_logistics",
        "valid_split_payment",
        "unsupported_late_claim"
    }

    VALID_CASE_STATUSES = {"action_required", "no_action"}

    VALID_CAUSE_CODES = {
        "SELLER_HANDOFF_AFTER_LIMIT",
        "CARRIER_DELIVERED_AFTER_ESTIMATE",
        "ORDER_CANCELED_AFTER_PAYMENT",
        "ORDER_UNAVAILABLE_AFTER_PAYMENT",
        "MULTIPLE_PAYMENTS_RECONCILED",
        "DELIVERY_WITHIN_ESTIMATE"
    }

    passed_count = 0
    errors = []

    for i in range(1, 51):
        case_id = f"EC_{i:03d}"
        in_file = os.path.join(input_dir, f"{case_id}.json")
        out_file = os.path.join(output_dir, f"{case_id}.json")

        if not os.path.exists(out_file):
            errors.append(f"[{case_id}] Missing output file: {out_file}")
            continue

        with open(in_file, "r", encoding="utf-8") as f:
            in_data = json.load(f)

        with open(out_file, "r", encoding="utf-8") as f:
            out_data = json.load(f)

        # 1. Check Top-level Keys
        required_keys = [
            "case_id", "assessment", "affected_entities",
            "root_cause_analysis", "evidence_ids",
            "financial_resolution", "resolution_actions"
        ]
        for k in required_keys:
            if k not in out_data:
                errors.append(f"[{case_id}] Missing key: {k}")

        # 2. Check Assessment
        assessment = out_data.get("assessment", {})
        primary_issue = assessment.get("primary_issue")
        case_status = assessment.get("case_status")
        confidence = assessment.get("confidence")

        if primary_issue not in VALID_PRIMARY_ISSUES:
            errors.append(f"[{case_id}] Invalid primary_issue: {primary_issue}")
        if case_status not in VALID_CASE_STATUSES:
            errors.append(f"[{case_id}] Invalid case_status: {case_status}")
        if not (isinstance(confidence, (int, float)) and 0.0 <= confidence <= 1.0):
            errors.append(f"[{case_id}] Invalid confidence score: {confidence}")

        # 3. Check Affected Entities Limits
        entities = out_data.get("affected_entities", {})
        for ent_key in ["order_ids", "item_ids", "seller_ids", "payment_ids"]:
            ent_list = entities.get(ent_key, [])
            if not isinstance(ent_list, list):
                errors.append(f"[{case_id}] {ent_key} must be a list")
            elif len(ent_list) > 5:
                errors.append(f"[{case_id}] {ent_key} exceeds limit of 5 (got {len(ent_list)})")

        # 4. Check Root Cause Limits
        rca = out_data.get("root_cause_analysis", {})
        ranked_causes = rca.get("ranked_causes", [])
        resp_parties = rca.get("responsible_parties", [])
        if len(ranked_causes) > 3:
            errors.append(f"[{case_id}] ranked_causes exceeds limit of 3")
        if len(resp_parties) > 3:
            errors.append(f"[{case_id}] responsible_parties exceeds limit of 3")

        # 5. Check Evidence IDs Limits & Format
        evidence_ids = out_data.get("evidence_ids", [])
        if len(evidence_ids) > 10:
            errors.append(f"[{case_id}] evidence_ids exceeds limit of 10")
        
        for ev in evidence_ids:
            if not any(ev.startswith(prefix) for prefix in ["order:", "item:", "payment:", "seller:", "policy:"]):
                errors.append(f"[{case_id}] Invalid evidence_id prefix: {ev}")

        # 6. Check Financial Resolution
        fin = out_data.get("financial_resolution", {})
        if fin.get("currency") != "BRL":
            errors.append(f"[{case_id}] Currency must be BRL")

        # 7. Check Resolution Actions Limits
        actions = out_data.get("resolution_actions", [])
        if len(actions) > 5:
            errors.append(f"[{case_id}] resolution_actions exceeds limit of 5")

        # 8. Check Business Policy Match
        claimed_order_id = in_data["customer_request"]["claimed_order_id"]
        order_info = data_loader.get_order_details(claimed_order_id)
        
        item_total = order_info.get("item_total_brl", 0.0) if order_info.get("items") else 0.0
        freight_total = order_info.get("freight_total_brl", 0.0) if order_info.get("items") else 0.0
        payment_total = order_info.get("payment_total_brl", 0.0)

        if fin.get("item_total_brl") != round(item_total, 2):
            errors.append(f"[{case_id}] Mismatch item_total_brl: got {fin.get('item_total_brl')} vs expected {round(item_total, 2)}")
        if fin.get("freight_total_brl") != round(freight_total, 2):
            errors.append(f"[{case_id}] Mismatch freight_total_brl: got {fin.get('freight_total_brl')} vs expected {round(freight_total, 2)}")
        if fin.get("payment_total_brl") != round(payment_total, 2):
            errors.append(f"[{case_id}] Mismatch payment_total_brl: got {fin.get('payment_total_brl')} vs expected {round(payment_total, 2)}")

        passed_count += 1

    print("=== VALIDATION RESULTS ===")
    print(f"Total Cases Checked: 50")
    print(f"Passed: {passed_count} / 50")
    print(f"Errors Found: {len(errors)}")

    if errors:
        print("\n--- ERROR DETAILS ---")
        for err in errors:
            print(err)
    else:
        print("\nSUCCESS: ALL 50 CASES PASSED 100% VALIDATION ACCORDING TO EC_POLICY_V1 & SCHEMAS!")

if __name__ == "__main__":
    import sys
    if sys.stdout.encoding.lower() != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')
    validate_all()

