import json
import unittest

from backend.app.context_assembly import assemble_context


class ContextAssemblyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.question = "Qual é meu plano atual e quais planos custam menos?"
        self.broad = assemble_context("broad", self.question)
        self.selected = assemble_context("selected", self.question)

    def test_broad_includes_all_authorized_information(self) -> None:
        available = {item["id"]: item for item in self.broad["available_information"]}
        selected = {item["id"]: item for item in self.broad["selected_information"]}
        self.assertEqual(set(selected), set(available))
        self.assertTrue(all(item["content"] == available[item_id]["content"] for item_id, item in selected.items()))
        self.assertTrue(all(item["selection_reason"] for item in selected.values()))
        self.assertEqual(self.broad["discarded_information"], [])
        self.assertIn("policy.support_hours", {item["id"] for item in self.broad["selected_information"]})

    def test_selected_context_keeps_comparison_inputs_and_discards_unrelated_data(self) -> None:
        selected_ids = {item["id"] for item in self.selected["selected_information"]}
        discarded_ids = {item["id"] for item in self.selected["discarded_information"]}
        self.assertTrue({"customer.plan", "plan.flex-20", "plan.essencial", "plan.familia-120-gb"} <= selected_ids)
        self.assertIn("policy.support_hours", discarded_ids)
        self.assertTrue(all(item["reason"] for item in self.selected["discarded_information"]))
        selected_reasons = {item["id"]: item["selection_reason"] for item in self.selected["selected_information"]}
        self.assertIn("compara", selected_reasons["customer.plan"])
        self.assertIn("instruções de sistema", selected_reasons["system_prompt.v2"])

    def test_billing_question_selects_billing_fields_and_history(self) -> None:
        result = assemble_context("selected", "Qual é a data de vencimento da minha fatura?")
        selected_ids = {item["id"] for item in result["selected_information"]}
        self.assertIn("customer.billing_day", selected_ids)
        self.assertIn("policy.billing_due_day", selected_ids)
        self.assertIn("history.3", selected_ids)
        self.assertNotIn("plan.flex-20", selected_ids)
        reasons = {item["id"]: item["selection_reason"] for item in result["selected_information"]}
        self.assertIn("fatura", reasons["customer.billing_day"])

    def test_usage_question_does_not_select_catalog_or_billing_data(self) -> None:
        result = assemble_context("selected", "Quanto de internet costumo usar por mês?")
        selected_ids = {item["id"] for item in result["selected_information"]}
        self.assertIn("customer.usage", selected_ids)
        self.assertIn("history.1", selected_ids)
        self.assertNotIn("customer.plan", selected_ids)
        self.assertNotIn("plan.flex-20", selected_ids)
        self.assertNotIn("customer.billing_day", selected_ids)

    def test_specific_plan_question_selects_that_catalog_entry_only(self) -> None:
        result = assemble_context("selected", "O que está incluído no plano Família 120 GB?")
        selected_ids = {item["id"] for item in result["selected_information"]}
        self.assertIn("plan.familia-120-gb", selected_ids)
        self.assertNotIn("plan.flex-20", selected_ids)
        self.assertNotIn("customer.plan", selected_ids)
        self.assertNotIn("customer.usage", selected_ids)

    def test_payload_uses_the_selected_system_prompt_and_current_question(self) -> None:
        messages = self.selected["final_messages"]
        system_prompt = next(
            item["content"]
            for item in self.selected["selected_information"]
            if item["category"] == "system_prompt"
        )
        self.assertEqual(messages[0], {"role": "system", "content": system_prompt})
        self.assertIn(self.question, messages[-1]["content"])
        self.assertTrue(all(item["content"] in json.dumps(messages, ensure_ascii=False) for item in self.selected["selected_information"] if item["category"] in {"customer", "plan", "policy"}))

    def test_other_customer_records_never_enter_the_assembly_artifacts(self) -> None:
        serialized = json.dumps([self.broad, self.selected], ensure_ascii=False)
        self.assertNotIn("cliente-002", serialized)
        self.assertNotIn("Bruno Reis", serialized)
        self.assertNotIn("Registro fictício de outro cliente", serialized)


if __name__ == "__main__":
    unittest.main()
