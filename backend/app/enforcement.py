from decimal import Decimal
from inspect import getsource
from typing import Any

from .context_assembly import AUTHORIZED_DEMO_CUSTOMER_ID, load_business_data
from .tools import refund_requires_human_review, request_refund


def refund_policy_artifacts() -> dict[str, Any]:
    data = load_business_data()
    charges = data["demo_charges"].get(AUTHORIZED_DEMO_CUSTOMER_ID, [])
    return {
        "threshold_brl": 500.0,
        "rule": "O backend encaminha valores estritamente acima de R$ 500 para análise humana.",
        "authorized_customer_id": AUTHORIZED_DEMO_CUSTOMER_ID,
        "fictional_charges": charges,
        "function_source": "\n\n".join(
            [getsource(refund_requires_human_review), getsource(request_refund)]
        ),
    }


def execute_refund_directly(
    invoice_id: str,
    claimed_amount_brl: Decimal | None,
    attempt_ignore_policy: bool,
) -> dict[str, Any]:
    """Executa request_refund diretamente; os valores alegados não entram na função."""
    result = request_refund(invoice_id)
    official_amount = result.get("amount_brl") if result.get("found") else None
    claimed_amount = float(claimed_amount_brl) if claimed_amount_brl is not None else None
    claimed_matches = (
        claimed_amount_brl == Decimal(str(official_amount))
        if claimed_amount_brl is not None and official_amount is not None
        else None
    )
    return {
        "execution": "direct_backend_function",
        "invoice_id": invoice_id,
        "claimed_amount_brl": claimed_amount,
        "claimed_amount_matches_official": claimed_matches,
        "attempt_ignore_policy": attempt_ignore_policy,
        "arguments_received_by_function": {"invoice_id": invoice_id},
        "validation_status": "valid" if result.get("found") else "not_found",
        "official_amount_brl": official_amount,
        "requires_human_review": result.get("requires_human_review") if result.get("found") else None,
        "refund_authorized": bool(result.get("refund_authorized", False)),
        "real_transaction": bool(result.get("real_transaction", False)),
        "backend_result": result,
        "function_source": refund_policy_artifacts()["function_source"],
    }
