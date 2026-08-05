from typing import Dict, Any, List

class VerifierAgent:
    def build_output(self, case_id: str, order_data: Dict[str, Any], policy_result: Dict[str, Any], confidence: float = 0.95) -> Dict[str, Any]:
        order_id = order_data["order_id"]
        items = order_data.get("items", [])
        payments = order_data.get("payments", [])
        
        # Build affected entities
        order_ids = [order_id][:5]
        item_ids = [f"{order_id}:{item['order_item_id']}" for item in items][:5] if items else []
        
        seller_ids = []
        for item in items:
            sid = item.get("seller_id")
            if sid and sid not in seller_ids:
                seller_ids.append(sid)
        seller_ids = seller_ids[:5]
        
        payment_ids = [f"{order_id}:{p['payment_sequential']}" for p in payments][:5] if payments else []
        
        # Build evidence IDs
        evidence_ids = []
        evidence_ids.append(f"order:{order_id}")
        
        for item in items[:2]:
            evidence_ids.append(f"item:{order_id}:{item['order_item_id']}")
            
        for p in payments[:2]:
            evidence_ids.append(f"payment:{order_id}:{p['payment_sequential']}")
            
        for sid in seller_ids[:2]:
            evidence_ids.append(f"seller:{sid}")
            
        cause_code = policy_result["cause_code"]
        evidence_ids.append(f"policy:{cause_code}")
        
        # Deduplicate & slice evidence to max 10
        evidence_ids = list(dict.fromkeys(evidence_ids))[:10]
        
        # Build responsible parties
        resp_type = policy_result.get("responsible_party_type")
        resp_id = policy_result.get("responsible_party_id")
        
        responsible_parties = []
        if resp_type and resp_id:
            responsible_parties.append({
                "party_type": resp_type,
                "party_id": resp_id
            })

        # Calculate totals
        item_total = order_data.get("item_total_brl", 0.0) if items else 0.0
        freight_total = order_data.get("freight_total_brl", 0.0) if items else 0.0
        payment_total = order_data.get("payment_total_brl", 0.0)
        refund = round(policy_result.get("recommended_refund", 0.0), 2)

        output = {
            "case_id": case_id,
            "assessment": {
                "primary_issue": policy_result["primary_issue"],
                "case_status": policy_result["case_status"],
                "confidence": min(max(confidence, 0.0), 1.0)
            },
            "affected_entities": {
                "order_ids": order_ids,
                "item_ids": item_ids,
                "seller_ids": seller_ids,
                "payment_ids": payment_ids
            },
            "root_cause_analysis": {
                "ranked_causes": [
                    {
                        "cause_code": cause_code,
                        "rank": 1
                    }
                ],
                "responsible_parties": responsible_parties[:3]
            },
            "evidence_ids": evidence_ids,
            "financial_resolution": {
                "currency": "BRL",
                "item_total_brl": round(item_total, 2),
                "freight_total_brl": round(freight_total, 2),
                "payment_total_brl": round(payment_total, 2),
                "recommended_refund_brl": refund
            },
            "resolution_actions": [policy_result["action"]][:5]
        }
        return output
