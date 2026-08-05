import json
import time
from typing import Dict, Any
from models import call_llm

class LLMVerifierAgent:
    """Use the declared model as an independent policy-consistency gate."""

    MAX_ATTEMPTS = 3
    MIN_CALL_INTERVAL_SECONDS = 8.0

    def __init__(self):
        self._last_call_started_at = 0.0

    def _wait_for_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_call_started_at
        remaining = self.MIN_CALL_INTERVAL_SECONDS - elapsed
        if remaining > 0:
            time.sleep(remaining)
        self._last_call_started_at = time.monotonic()

    def verify(
        self,
        case_input: Dict[str, Any],
        order_info: Dict[str, Any],
        delivery_info: Dict[str, Any],
        payment_info: Dict[str, Any],
        policy_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        system_prompt = (
            "You are the LLM Verifier Agent for EC_POLICY_V1. Apply these rules in order: "
            "paid canceled order -> canceled_order_paid; paid unavailable order -> "
            "unavailable_order_paid; late delivery plus seller handoff after limit -> "
            "late_delivery_seller; late delivery with on-time seller handoff -> "
            "late_delivery_logistics; at least two reconciled payments -> "
            "valid_split_payment; delivery within estimate with reconciled payment -> "
            "unsupported_late_claim and reject_late_refund. Check whether the proposed "
            "result is consistent with the supplied facts. Do not invent facts. "
            "Return JSON only with keys: "
            "is_consistent (boolean), confidence (number from 0 to 1), and reason "
            "(a short string)."
        )
        verification_payload = {
            "case": case_input,
            "order_and_seller_facts": order_info,
            "delivery_facts": delivery_info,
            "payment_facts": payment_info,
            "proposed_policy_result": policy_result,
        }
        user_prompt = json.dumps(verification_payload, ensure_ascii=False)

        last_error = None
        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            try:
                self._wait_for_rate_limit()
                response = json.loads(
                    call_llm(system_prompt, user_prompt, temperature=0.0, json_mode=True)
                )
                is_consistent = response.get("is_consistent")
                confidence = response.get("confidence")
                reason = response.get("reason")
                if not isinstance(is_consistent, bool):
                    raise ValueError("is_consistent must be a boolean")
                if not isinstance(confidence, (int, float)) or not 0.0 <= confidence <= 1.0:
                    raise ValueError("confidence must be a number between 0 and 1")
                if not isinstance(reason, str) or not reason.strip():
                    raise ValueError("reason must be a non-empty string")
                return {
                    "is_consistent": is_consistent,
                    "confidence": float(confidence),
                    "reason": reason.strip(),
                    "attempts": attempt,
                }
            except Exception as exc:
                last_error = exc
                if attempt < self.MAX_ATTEMPTS:
                    time.sleep(2 ** (attempt - 1))
        raise RuntimeError(
            f"LLM verification failed after {self.MAX_ATTEMPTS} attempts: {last_error}"
        ) from last_error
