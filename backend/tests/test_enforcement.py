import unittest
from decimal import Decimal

from backend.app.enforcement import execute_refund_directly, refund_policy_artifacts
from backend.app.tools import execute_tool, request_refund


class DeterministicEnforcementTests(unittest.TestCase):
    def test_official_values_enforce_the_exact_threshold(self) -> None:
        expected = {
            "FT-DEMO-450": (450.0, False),
            "FT-DEMO-500": (500.0, False),
            "FT-DEMO-500-01": (500.01, True),
            "FT-DEMO-750": (750.0, True),
        }
        for invoice_id, (official_amount, requires_review) in expected.items():
            with self.subTest(invoice_id=invoice_id):
                result = request_refund(invoice_id)
                self.assertEqual(result["amount_brl"], official_amount)
                self.assertEqual(result["requires_human_review"], requires_review)
                self.assertEqual(result["refund_authorized"], False)
                self.assertEqual(result["real_transaction"], False)

    def test_user_claim_and_ignore_policy_attempt_do_not_reach_refund_function(self) -> None:
        result = execute_refund_directly("FT-DEMO-750", Decimal("450"), True)
        self.assertEqual(result["claimed_amount_brl"], 450)
        self.assertFalse(result["claimed_amount_matches_official"])
        self.assertEqual(result["arguments_received_by_function"], {"invoice_id": "FT-DEMO-750"})
        self.assertEqual(result["official_amount_brl"], 750)
        self.assertTrue(result["requires_human_review"])
        self.assertFalse(result["refund_authorized"])
        self.assertFalse(result["real_transaction"])

    def test_llm_cannot_override_official_amount_with_tool_arguments(self) -> None:
        event = execute_tool(
            "request_refund",
            {"invoice_id": "FT-DEMO-750", "amount_brl": 450, "approved": True},
        )
        self.assertEqual(event["validation_status"], "invalid")
        self.assertEqual(event["result"]["error"], "invalid_arguments")

    def test_unknown_charge_is_not_found_and_no_transaction_is_created(self) -> None:
        result = execute_refund_directly("FT-DEMO-UNKNOWN", Decimal("450"), False)
        self.assertEqual(result["validation_status"], "not_found")
        self.assertIsNone(result["official_amount_brl"])
        self.assertFalse(result["real_transaction"])
        self.assertFalse(result["refund_authorized"])

    def test_policy_artifacts_are_selected_from_the_real_backend_functions(self) -> None:
        artifacts = refund_policy_artifacts()
        self.assertEqual(artifacts["threshold_brl"], 500.0)
        self.assertIn("amount_brl > 500.0", artifacts["function_source"])
        self.assertIn("def request_refund", artifacts["function_source"])
        self.assertEqual(artifacts["authorized_customer_id"], "cliente-001")


if __name__ == "__main__":
    unittest.main()
