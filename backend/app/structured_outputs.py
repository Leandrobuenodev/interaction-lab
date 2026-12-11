import json
import math
import unicodedata
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .context_assembly import AUTHORIZED_DEMO_CUSTOMER_ID, format_brl, load_business_data


class TelariaStructuredOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Literal["plan_lookup", "refund_request", "other"]
    status: Literal["answered", "not_found", "request_received", "requires_human_review"]
    plan_name: str | None = Field(..., max_length=80)
    monthly_price_brl: float | None = Field(..., ge=0)
    invoice_id: str | None = Field(..., max_length=64)
    refund_amount_brl: float | None = Field(..., ge=0)
    requires_human_review: bool
    message: str = Field(min_length=1, max_length=600)


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip().lower()


def structured_business_context() -> str:
    data = load_business_data()
    customer = data["customers"][AUTHORIZED_DEMO_CUSTOMER_ID]
    plans = "\n".join(
        f"- {plan['name']}: {plan['data_gb']} GB, {format_brl(plan['monthly_price_brl'])} por mês."
        for plan in data["plans"]
    )
    charges = "\n".join(
        f"- {charge['invoice_id']}: {format_brl(charge['amount_brl'])}; {charge['description']}."
        for charge in data["demo_charges"].get(AUTHORIZED_DEMO_CUSTOMER_ID, [])
    )
    return (
        "Dados fictícios autorizados da Telária:\n"
        f"Plano ativo do cliente autorizado: {customer['active_plan']}.\n"
        f"Catálogo de planos:\n{plans}\n"
        f"Cobranças fictícias do cliente autorizado:\n{charges}"
    )


def structured_system_prompt() -> str:
    return """Responda somente com um objeto que siga o JSON Schema fornecido.
Use exclusivamente os dados fictícios autorizados no contexto.
Classifique perguntas sobre planos como intent=plan_lookup e solicitações sobre cobranças ou reembolsos como intent=refund_request. Não preencha campos de plano quando o pedido for sobre reembolso.
Para uma consulta de plano existente, use status=answered e o preço exato do catálogo.
Para plano não encontrado, use status=not_found e monthly_price_brl=null.
Para uma cobrança fictícia conhecida, use o valor do contexto. Acima de R$ 500, use status=requires_human_review e requires_human_review=true. Até R$ 500, use status=request_received e requires_human_review=false.
Isso descreve uma solicitação; nunca afirme que um reembolso foi autorizado ou executado.
Em campos sem relação com o pedido, use null. A mensagem deve concordar com os campos estruturados."""


def structured_messages(question: str) -> list[dict[str, str]]:
    user_content = f"{structured_business_context()}\n\nPedido do usuário: {question}"
    return [
        {"role": "system", "content": structured_system_prompt()},
        {"role": "user", "content": user_content},
    ]


def _semantic_checks(output: TelariaStructuredOutput, question: str) -> list[dict[str, Any]]:
    data = load_business_data()
    checks: list[dict[str, Any]] = []
    normalized_question = _normalize(question)
    if any(term in normalized_question for term in ("reembolso", "cobranca", "refund")):
        expected_intent = "refund_request"
    elif any(term in normalized_question for term in ("plano", "preco", "valor")):
        expected_intent = "plan_lookup"
    else:
        expected_intent = None

    if expected_intent is not None:
        intent_matches = output.intent == expected_intent
        checks.append(
            {
                "name": "intencao_corresponde_a_pergunta",
                "expected": expected_intent,
                "actual": output.intent,
                "passed": intent_matches,
            }
        )
        if not intent_matches:
            return checks

    if output.intent == "plan_lookup":
        requested_plans = [
            item["name"]
            for item in data["plans"]
            if _normalize(item["name"]) in normalized_question
        ]
        if len(requested_plans) == 1:
            requested_plan_matches = _normalize(output.plan_name or "") == _normalize(requested_plans[0])
            checks.append(
                {
                    "name": "plano_corresponde_ao_nome_solicitado",
                    "expected": requested_plans[0],
                    "actual": output.plan_name,
                    "passed": requested_plan_matches,
                }
            )
            if not requested_plan_matches:
                return checks

        plan = next(
            (
                item
                for item in data["plans"]
                if output.plan_name is not None and _normalize(item["name"]) == _normalize(output.plan_name)
            ),
            None,
        )
        asks_current_plan = "meu plano" in normalized_question or "plano atual" in normalized_question
        if plan is None:
            passed = output.status == "not_found" and output.monthly_price_brl is None
            checks.append(
                {
                    "name": "plano_ausente_no_catalogo",
                    "expected": {"status": "not_found", "monthly_price_brl": None},
                    "actual": {"status": output.status, "monthly_price_brl": output.monthly_price_brl},
                    "passed": passed,
                }
            )
        else:
            price_matches = output.monthly_price_brl is not None and math.isclose(
                output.monthly_price_brl,
                float(plan["monthly_price_brl"]),
                abs_tol=0.005,
            )
            plan_matches = _normalize(output.plan_name or "") == _normalize(plan["name"])
            checks.append(
                {
                    "name": "plano_e_preco_correspondem_ao_catalogo",
                    "expected": {
                        "status": "answered",
                        "plan_name": plan["name"],
                        "monthly_price_brl": plan["monthly_price_brl"],
                    },
                    "actual": {
                        "status": output.status,
                        "plan_name": output.plan_name,
                        "monthly_price_brl": output.monthly_price_brl,
                    },
                    "passed": output.status == "answered" and plan_matches and price_matches,
                }
            )
            if asks_current_plan:
                active_plan = data["customers"][AUTHORIZED_DEMO_CUSTOMER_ID]["active_plan"]
                checks.append(
                    {
                        "name": "plano_atual_corresponde_ao_perfil_autorizado",
                        "expected": active_plan,
                        "actual": output.plan_name,
                        "passed": _normalize(output.plan_name or "") == _normalize(active_plan),
                    }
                )
        return checks

    if output.intent == "refund_request":
        charges = data["demo_charges"].get(AUTHORIZED_DEMO_CUSTOMER_ID, [])
        requested_invoices = [
            item["invoice_id"]
            for item in charges
            if _normalize(item["invoice_id"]) in normalized_question
        ]
        if len(requested_invoices) == 1:
            requested_invoice_matches = output.invoice_id == requested_invoices[0]
            checks.append(
                {
                    "name": "cobranca_corresponde_ao_id_solicitado",
                    "expected": requested_invoices[0],
                    "actual": output.invoice_id,
                    "passed": requested_invoice_matches,
                }
            )
            if not requested_invoice_matches:
                return checks
        charge = next((item for item in charges if item["invoice_id"] == output.invoice_id), None)
        if charge is None:
            checks.append(
                {
                    "name": "cobranca_pertence_ao_conjunto_ficticio_autorizado",
                    "expected": {"status": "not_found", "refund_amount_brl": None},
                    "actual": {"status": output.status, "refund_amount_brl": output.refund_amount_brl},
                    "passed": output.status == "not_found" and output.refund_amount_brl is None,
                }
            )
        else:
            amount = float(charge["amount_brl"])
            requires_review = amount > 500
            expected_status = "requires_human_review" if requires_review else "request_received"
            amount_matches = output.refund_amount_brl is not None and math.isclose(
                output.refund_amount_brl,
                amount,
                abs_tol=0.005,
            )
            checks.append(
                {
                    "name": "valor_e_revisao_correspondem_a_cobranca_ficticia",
                    "expected": {
                        "status": expected_status,
                        "refund_amount_brl": amount,
                        "requires_human_review": requires_review,
                    },
                    "actual": {
                        "status": output.status,
                        "refund_amount_brl": output.refund_amount_brl,
                        "requires_human_review": output.requires_human_review,
                    },
                    "passed": (
                        output.status == expected_status
                        and amount_matches
                        and output.requires_human_review is requires_review
                    ),
                }
            )
        return checks

    no_business_claims = all(
        value is None
        for value in (output.plan_name, output.monthly_price_brl, output.invoice_id, output.refund_amount_brl)
    )
    checks.append(
        {
            "name": "campos_de_negocio_nao_solicitados_estao_vazios",
            "expected": {"status": "answered", "business_fields": None, "requires_human_review": False},
            "actual": {
                "status": output.status,
                "business_fields_empty": no_business_claims,
                "requires_human_review": output.requires_human_review,
            },
            "passed": output.status == "answered" and no_business_claims and not output.requires_human_review,
        }
    )
    return checks


def validate_structured_payload(payload: Any, question: str) -> dict[str, Any]:
    try:
        output = TelariaStructuredOutput.model_validate(payload)
    except ValidationError as error:
        errors = [
            {
                "path": ".".join(str(part) for part in issue["loc"]),
                "message": issue["msg"],
                "type": issue["type"],
            }
            for issue in error.errors(include_input=False, include_url=False)
        ]
        return {
            "structural_valid": False,
            "structural_errors": errors,
            "parsed_output": None,
            "semantic_valid": None,
            "semantic_checks": [],
        }

    checks = _semantic_checks(output, question)
    return {
        "structural_valid": True,
        "structural_errors": [],
        "parsed_output": output.model_dump(mode="json"),
        "semantic_valid": all(check["passed"] for check in checks),
        "semantic_checks": checks,
    }


def validate_structured_json(content: str, question: str) -> dict[str, Any]:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as error:
        return {
            "structural_valid": False,
            "structural_errors": [
                {"path": "", "message": f"JSON inválido na posição {error.pos}.", "type": "json_invalid"}
            ],
            "parsed_output": None,
            "semantic_valid": None,
            "semantic_checks": [],
        }
    return validate_structured_payload(payload, question)


def validation_fixtures() -> list[dict[str, Any]]:
    valid_plan = {
        "intent": "plan_lookup",
        "status": "answered",
        "plan_name": "Essencial",
        "monthly_price_brl": 59.9,
        "invoice_id": None,
        "refund_amount_brl": None,
        "requires_human_review": False,
        "message": "O plano Essencial custa R$ 59,90 por mês.",
    }
    structurally_invalid = {**valid_plan, "monthly_price_brl": "R$ 59,90"}
    semantically_invalid = {**valid_plan, "monthly_price_brl": 29.9}
    cases = [
        ("valid_payload", "Payload de teste válido", valid_plan, "Qual é o preço do plano Essencial?"),
        (
            "invalid_structure",
            "Payload de teste com tipo incompatível",
            structurally_invalid,
            "Qual é o preço do plano Essencial?",
        ),
        (
            "invalid_semantics",
            "Payload de teste com preço divergente",
            semantically_invalid,
            "Qual é o preço do plano Essencial?",
        ),
    ]
    return [
        {
            "id": case_id,
            "label": label,
            "generated_by_model": False,
            "payload": payload,
            **validate_structured_payload(payload, question),
        }
        for case_id, label, payload, question in cases
    ]
