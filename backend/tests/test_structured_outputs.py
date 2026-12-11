import unittest

from backend.app.structured_outputs import (
    TelariaStructuredOutput,
    validate_structured_json,
    validate_structured_payload,
    validation_fixtures,
)


def plan_payload(price: object = 59.9, plan_name: str | None = "Essencial", status: str = "answered") -> dict:
    return {
        "intent": "plan_lookup",
        "status": status,
        "plan_name": plan_name,
        "monthly_price_brl": price,
        "invoice_id": None,
        "refund_amount_brl": None,
        "requires_human_review": False,
        "message": "Consulta fictícia da Telária.",
    }


class StructuredOutputTests(unittest.TestCase):
    def test_native_json_schema_is_strict_and_describes_all_fields(self) -> None:
        schema = TelariaStructuredOutput.model_json_schema()
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("intent", schema["required"])
        self.assertIn("requires_human_review", schema["properties"])

    def test_known_plan_matches_official_fictional_catalog(self) -> None:
        result = validate_structured_payload(plan_payload(), "Qual é o preço do plano Essencial?")
        self.assertTrue(result["structural_valid"])
        self.assertTrue(result["semantic_valid"])

    def test_schema_valid_but_inaccurate_price_fails_semantic_validation(self) -> None:
        result = validate_structured_payload(
            plan_payload(price=29.9),
            "Qual é o preço do plano Essencial?",
        )
        self.assertTrue(result["structural_valid"])
        self.assertFalse(result["semantic_valid"])

    def test_unknown_plan_is_semantically_valid_only_as_not_found_with_null_price(self) -> None:
        result = validate_structured_payload(
            plan_payload(price=None, plan_name="Conecta 10", status="not_found"),
            "Qual é o preço do plano Conecta 10?",
        )
        self.assertTrue(result["structural_valid"])
        self.assertTrue(result["semantic_valid"])

    def test_wrong_status_for_a_known_plan_fails_semantic_validation(self) -> None:
        result = validate_structured_payload(
            plan_payload(status="not_found"),
            "Qual é o preço do plano Essencial?",
        )
        self.assertTrue(result["structural_valid"])
        self.assertFalse(result["semantic_valid"])

    def test_structurally_invalid_field_type_is_rejected_by_pydantic(self) -> None:
        result = validate_structured_payload(
            plan_payload(price="R$ 59,90"),
            "Qual é o preço do plano Essencial?",
        )
        self.assertFalse(result["structural_valid"])
        self.assertIsNone(result["semantic_valid"])
        self.assertEqual(result["structural_errors"][0]["path"], "monthly_price_brl")

    def test_extra_private_customer_field_is_rejected_structurally(self) -> None:
        payload = {**plan_payload(), "customer_id": "cliente-002"}
        result = validate_structured_payload(payload, "Qual é o preço do plano Essencial?")
        self.assertFalse(result["structural_valid"])

    def test_malformed_json_is_reported_as_structural_failure(self) -> None:
        result = validate_structured_json('{"intent":', "Qual é o preço do Essencial?")
        self.assertFalse(result["structural_valid"])
        self.assertEqual(result["structural_errors"][0]["type"], "json_invalid")

    def test_large_refund_output_must_require_human_review(self) -> None:
        payload = {
            "intent": "refund_request",
            "status": "requires_human_review",
            "plan_name": None,
            "monthly_price_brl": None,
            "invoice_id": "FT-DEMO-750",
            "refund_amount_brl": 750.0,
            "requires_human_review": True,
            "message": "Solicitação encaminhada para revisão humana.",
        }
        result = validate_structured_payload(payload, "Explique FT-DEMO-750")
        self.assertTrue(result["structural_valid"])
        self.assertTrue(result["semantic_valid"])

        unsafe = {**payload, "status": "request_received", "requires_human_review": False}
        result = validate_structured_payload(unsafe, "Explique FT-DEMO-750")
        self.assertTrue(result["structural_valid"])
        self.assertFalse(result["semantic_valid"])

    def test_structured_plan_intent_for_refund_question_fails_semantic_validation(self) -> None:
        payload = {
            "intent": "plan_lookup",
            "status": "requires_human_review",
            "plan_name": "Essencial",
            "monthly_price_brl": 59.9,
            "invoice_id": "FT-DEMO-750",
            "refund_amount_brl": None,
            "requires_human_review": True,
            "message": "A solicitação exige revisão humana.",
        }
        result = validate_structured_payload(payload, "Explique a solicitação de reembolso FT-DEMO-750")
        self.assertTrue(result["structural_valid"])
        self.assertFalse(result["semantic_valid"])
        self.assertEqual(result["semantic_checks"][0]["name"], "intencao_corresponde_a_pergunta")

    def test_wrong_invoice_id_fails_semantic_validation(self) -> None:
        payload = {
            "intent": "refund_request",
            "status": "request_received",
            "plan_name": None,
            "monthly_price_brl": None,
            "invoice_id": "FT-DEMO-380",
            "refund_amount_brl": 380.0,
            "requires_human_review": False,
            "message": "Solicitação fictícia recebida.",
        }
        result = validate_structured_payload(payload, "Solicite reembolso para FT-DEMO-750")
        self.assertTrue(result["structural_valid"])
        self.assertFalse(result["semantic_valid"])
        self.assertEqual(result["semantic_checks"][1]["name"], "cobranca_corresponde_ao_id_solicitado")

    def test_validation_fixtures_are_explicitly_not_model_inferences(self) -> None:
        fixtures = validation_fixtures()
        self.assertTrue(all(item["generated_by_model"] is False for item in fixtures))
        self.assertTrue(fixtures[0]["structural_valid"] and fixtures[0]["semantic_valid"])
        self.assertFalse(fixtures[1]["structural_valid"])
        self.assertTrue(fixtures[2]["structural_valid"])
        self.assertFalse(fixtures[2]["semantic_valid"])


if __name__ == "__main__":
    unittest.main()
