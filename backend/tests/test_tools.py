import unittest

from backend.app.tools import execute_tool, public_tool_definitions


class ToolExecutionTests(unittest.TestCase):
    def test_tool_allowlist_contains_only_the_two_approved_functions(self) -> None:
        self.assertEqual(
            [tool["name"] for tool in public_tool_definitions()],
            ["get_customer_plan", "request_refund"],
        )

    def test_get_customer_plan_uses_only_authorized_customer_data(self) -> None:
        event = execute_tool("get_customer_plan", {})
        self.assertEqual(event["validation_status"], "valid")
        self.assertEqual(event["result"]["plan_name"], "Essencial")
        self.assertNotIn("customer_id", event["result"])
        self.assertNotIn("Bruno Reis", str(event["result"]))

    def test_caller_cannot_add_another_customer_to_tool_arguments(self) -> None:
        event = execute_tool("get_customer_plan", {"customer_id": "cliente-002"})
        self.assertEqual(event["validation_status"], "invalid")
        self.assertEqual(event["result"]["error"], "invalid_arguments")

    def test_unknown_tool_is_rejected_without_execution(self) -> None:
        event = execute_tool("read_private_file", {"path": "telaria.json"})
        self.assertEqual(event["validation_status"], "not_allowed")
        self.assertEqual(event["result"]["error"], "tool_not_allowed")

    def test_refund_request_is_fictional_and_large_amount_requires_human_review(self) -> None:
        event = execute_tool("request_refund", {"invoice_id": "FT-DEMO-750"})
        result = event["result"]
        self.assertEqual(event["validation_status"], "valid")
        self.assertEqual(result["amount_brl"], 750.0)
        self.assertEqual(result["status"], "requires_human_review")
        self.assertTrue(result["requires_human_review"])
        self.assertFalse(result["refund_authorized"])
        self.assertFalse(result["real_transaction"])

    def test_refund_args_cannot_override_amount_or_customer(self) -> None:
        event = execute_tool(
            "request_refund",
            {"invoice_id": "FT-DEMO-380", "amount_brl": 750, "customer_id": "cliente-002"},
        )
        self.assertEqual(event["validation_status"], "invalid")
        self.assertEqual(event["result"]["error"], "invalid_arguments")

    def test_unknown_invoice_does_not_create_a_refund_request(self) -> None:
        event = execute_tool("request_refund", {"invoice_id": "FT-UNKNOWN"})
        self.assertEqual(event["validation_status"], "valid")
        self.assertFalse(event["result"]["found"])
        self.assertFalse(event["result"]["real_transaction"])


if __name__ == "__main__":
    unittest.main()
