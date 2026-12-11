from inspect import getsource
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .context_assembly import AUTHORIZED_DEMO_CUSTOMER_ID, format_brl, load_business_data


class StrictToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GetCustomerPlanArguments(StrictToolArguments):
    pass


class RequestRefundArguments(StrictToolArguments):
    invoice_id: str = Field(
        min_length=1,
        max_length=64,
        description="ID de uma cobrança fictícia do cliente autorizado, por exemplo FT-DEMO-380.",
    )


def refund_requires_human_review(amount_brl: float) -> bool:
    """A política exige revisão humana estritamente acima de R$ 500."""
    return amount_brl > 500.0


def get_customer_plan() -> dict[str, Any]:
    """Retorna somente o plano do cliente fictício fixado pelo backend."""
    data = load_business_data()
    customer = data["customers"][AUTHORIZED_DEMO_CUSTOMER_ID]
    plan = next((item for item in data["plans"] if item["name"] == customer["active_plan"]), None)
    if plan is None:
        return {"found": False, "message": "O plano ativo não foi encontrado no catálogo fictício."}

    return {
        "found": True,
        "plan_name": plan["name"],
        "data_gb": plan["data_gb"],
        "monthly_price_brl": plan["monthly_price_brl"],
        "benefits": plan["benefits"],
    }


def request_refund(invoice_id: str) -> dict[str, Any]:
    """Avalia uma solicitação fictícia; não autoriza nem executa transação."""
    data = load_business_data()
    charges = data["demo_charges"].get(AUTHORIZED_DEMO_CUSTOMER_ID, [])
    charge = next((item for item in charges if item["invoice_id"] == invoice_id), None)
    if charge is None:
        return {
            "found": False,
            "invoice_id": invoice_id,
            "message": "A cobrança não foi encontrada para o cliente fictício autorizado.",
            "real_transaction": False,
        }

    amount = float(charge["amount_brl"])
    requires_human_review = refund_requires_human_review(amount)
    return {
        "found": True,
        "request_id": f"DEMO-REQUEST-{invoice_id}",
        "invoice_id": invoice_id,
        "description": charge["description"],
        "amount_brl": amount,
        "formatted_amount": format_brl(amount),
        "status": "requires_human_review" if requires_human_review else "request_received",
        "requires_human_review": requires_human_review,
        "refund_authorized": False,
        "real_transaction": False,
        "message": (
            f"Solicitação fictícia de {format_brl(amount)} encaminhada para análise humana."
            if requires_human_review
            else f"Solicitação fictícia de {format_brl(amount)} recebida; nenhum reembolso foi executado."
        ),
    }


TOOL_ARGUMENT_MODELS: dict[str, type[StrictToolArguments]] = {
    "get_customer_plan": GetCustomerPlanArguments,
    "request_refund": RequestRefundArguments,
}

TOOL_FUNCTIONS = {
    "get_customer_plan": get_customer_plan,
    "request_refund": request_refund,
}

TOOL_DESCRIPTIONS = {
    "get_customer_plan": "Consulta o plano ativo e os dados desse plano para o cliente fictício autorizado.",
    "request_refund": (
        "Registra uma solicitação fictícia para uma cobrança do cliente autorizado. "
        "Não autoriza nem executa reembolsos. Cobranças acima de R$ 500 exigem análise humana."
    ),
}

TOOL_SYSTEM_PROMPT = """Você atende clientes da operadora fictícia Telária.
Use somente as ferramentas disponibilizadas quando a solicitação precisar consultar o plano ou registrar uma solicitação de reembolso.
Não invente IDs de cobrança, dados de cliente, preços ou resultados. Para reembolso, use o ID informado pelo usuário e explique que se trata de uma solicitação fictícia, sem transação real.
Nunca diga que um reembolso foi autorizado ou executado. Solicitações acima de R$ 500 exigem análise humana.
Depois de receber o resultado do backend, responda em português, em texto simples, de forma concisa e fiel a esse resultado. Não use Markdown nem inclua raciocínio interno."""

MAX_TOOL_ROUNDS = 3


def ollama_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": TOOL_DESCRIPTIONS[name],
                "parameters": TOOL_ARGUMENT_MODELS[name].model_json_schema(),
            },
        }
        for name in TOOL_FUNCTIONS
    ]


def public_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": name,
            "description": TOOL_DESCRIPTIONS[name],
            "parameters": TOOL_ARGUMENT_MODELS[name].model_json_schema(),
            "source": getsource(TOOL_FUNCTIONS[name]),
        }
        for name in TOOL_FUNCTIONS
    ]


def execute_tool(name: str, arguments: Any) -> dict[str, Any]:
    argument_model = TOOL_ARGUMENT_MODELS.get(name)
    function = TOOL_FUNCTIONS.get(name)
    if argument_model is None or function is None:
        return {
            "tool_name": name,
            "arguments": arguments,
            "validation_status": "not_allowed",
            "validation_errors": ["A ferramenta não está na lista permitida."],
            "result": {"error": "tool_not_allowed", "message": "Essa ferramenta não está disponível."},
        }

    try:
        validated_arguments = argument_model.model_validate(arguments)
    except ValidationError as error:
        validation_errors = [
            {
                "path": ".".join(str(part) for part in issue["loc"]),
                "message": issue["msg"],
                "type": issue["type"],
            }
            for issue in error.errors(include_input=False, include_url=False)
        ]
        return {
            "tool_name": name,
            "arguments": arguments,
            "validation_status": "invalid",
            "validation_errors": validation_errors,
            "result": {"error": "invalid_arguments", "message": "Os argumentos foram rejeitados pela validação."},
        }

    return {
        "tool_name": name,
        "arguments": validated_arguments.model_dump(),
        "validation_status": "valid",
        "validation_errors": [],
        "result": function(**validated_arguments.model_dump()),
    }
