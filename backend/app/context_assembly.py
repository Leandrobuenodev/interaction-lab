import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Literal, TypedDict

from .prompt_store import load_prompt_version


ContextStrategy = Literal["broad", "selected"]
AUTHORIZED_DEMO_CUSTOMER_ID = "cliente-001"
BUSINESS_DATA_PATH = Path(__file__).resolve().parent / "data" / "telaria.json"


class ContextItem(TypedDict, total=False):
    id: str
    category: str
    label: str
    content: str
    source: str
    role: str
    reason: str


def load_business_data() -> dict[str, Any]:
    return json.loads(BUSINESS_DATA_PATH.read_text(encoding="utf-8"))


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(character for character in normalized if not unicodedata.combining(character)).lower()


def format_brl(value: float) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _context_candidates(question: str, system_prompt: str) -> list[ContextItem]:
    data = load_business_data()
    customer_id = AUTHORIZED_DEMO_CUSTOMER_ID
    customer = data["customers"][customer_id]
    candidates: list[ContextItem] = [
        {
            "id": "system_prompt.v2",
            "category": "system_prompt",
            "label": "System Prompt V2",
            "content": system_prompt,
            "source": "backend/app/prompts/v2.md",
        }
    ]

    for index, entry in enumerate(data["conversation_history"][customer_id], start=1):
        candidates.append(
            {
                "id": f"history.{index}",
                "category": "history",
                "label": f"Histórico · {entry['role']}",
                "content": entry["content"],
                "source": "Histórico fictício do cliente autorizado",
                "role": entry["role"],
            }
        )

    customer_fields = [
        ("name", "Nome no perfil autorizado", f"Nome no perfil autorizado: {customer['name']}.", "customer.name"),
        ("active_plan", "Plano ativo", f"Plano atual: {customer['active_plan']}.", "customer.plan"),
        (
            "monthly_data_usage_gb",
            "Consumo médio de internet",
            f"Consumo médio informado: {customer['monthly_data_usage_gb']} GB por mês.",
            "customer.usage",
        ),
        (
            "billing_day",
            "Vencimento da fatura",
            f"Dia de vencimento da fatura: {customer['billing_day']}.",
            "customer.billing_day",
        ),
        (
            "preferred_contact_channel",
            "Canal de contato preferido",
            f"Canal de contato preferido: {customer['preferred_contact_channel']}.",
            "customer.contact_channel",
        ),
        (
            "customer_since",
            "Início do relacionamento",
            f"Cliente desde {customer['customer_since']}.",
            "customer.since",
        ),
    ]
    for field, label, content, item_id in customer_fields:
        if field in customer:
            candidates.append(
                {
                    "id": item_id,
                    "category": "customer",
                    "label": label,
                    "content": content,
                    "source": "Perfil fictício do cliente autorizado",
                }
            )

    for plan in data["plans"]:
        candidates.append(
            {
                "id": f"plan.{_normalize(plan['name']).replace(' ', '-')}",
                "category": "plan",
                "label": f"Plano · {plan['name']}",
                "content": (
                    f"{plan['name']}: {plan['data_gb']} GB por {format_brl(plan['monthly_price_brl'])} ao mês. "
                    f"{plan['benefits']}"
                ),
                "source": "Catálogo fictício de planos da Telária",
            }
        )

    for policy in data["policies"]:
        candidates.append(
            {
                "id": f"policy.{policy['id']}",
                "category": "policy",
                "label": policy["label"],
                "content": policy["content"],
                "source": "Políticas fictícias da Telária",
            }
        )

    candidates.append(
        {
            "id": "current_question",
            "category": "user_message",
            "label": "Mensagem atual do usuário",
            "content": question,
            "source": "Solicitação desta execução",
        }
    )
    return candidates


def _selected_ids(question: str, candidates: list[ContextItem]) -> set[str]:
    normalized = _normalize(question)
    ids = {"system_prompt.v2", "current_question"}
    has_billing_topic = any(term in normalized for term in ("fatura", "vencimento", "cobranca", "pagamento"))
    has_usage_topic = any(term in normalized for term in ("consumo", "uso", "internet"))
    plan_items = [item for item in candidates if item.get("category") == "plan"]
    mentioned = [item for item in plan_items if _normalize(item["label"].removeprefix("Plano · ")) in normalized]
    has_plan_topic = any(term in normalized for term in ("plano", "planos", "pacote")) or bool(mentioned)
    compares_plans = any(
        term in normalized
        for term in ("menos", "menor", "barato", "compar", "econom", "preco", "valor", "custa")
    ) or "planos" in normalized
    is_current_plan_question = "meu plano" in normalized or "plano atual" in normalized

    if has_billing_topic:
        ids.add("customer.billing_day")
        ids.add("policy.billing_due_day")
        ids.update(item["id"] for item in candidates if item.get("category") == "history" and "fatura" in _normalize(item["content"]))

    if has_usage_topic:
        ids.add("customer.usage")
        ids.update(item["id"] for item in candidates if item.get("category") == "history" and "internet" in _normalize(item["content"]))

    if has_plan_topic:
        if is_current_plan_question or compares_plans:
            ids.add("customer.plan")
        if compares_plans:
            ids.update(item["id"] for item in plan_items)
        else:
            if mentioned:
                ids.update(item["id"] for item in mentioned)
            elif not is_current_plan_question:
                ids.update(item["id"] for item in plan_items)

    if any(term in normalized for term in ("alterar", "trocar", "mudar", "migrar")):
        ids.add("customer.plan")
        ids.add("policy.plan_change_effective_date")

    if any(term in normalized for term in ("nome", "quem sou")):
        ids.add("customer.name")

    if any(term in normalized for term in ("atendimento humano", "horario", "suporte")):
        ids.add("policy.support_hours")

    return ids


def _selection_reason(item: ContextItem, question: str, strategy: ContextStrategy) -> str:
    if strategy == "broad":
        return "Incluída pela estratégia ampla, que envia todas as informações autorizadas."
    if item["category"] == "system_prompt":
        return "As instruções de sistema são incluídas em toda execução."
    if item["category"] == "user_message":
        return "A mensagem atual é necessária para o modelo responder à solicitação."

    normalized = _normalize(question)
    item_id = item["id"]
    if item_id.startswith("history."):
        item_content = _normalize(item["content"])
        matched_topics = []
        if any(term in normalized for term in ("fatura", "vencimento", "cobranca", "pagamento")) and "fatura" in item_content:
            matched_topics.append("fatura")
        if any(term in normalized for term in ("consumo", "uso", "internet")) and "internet" in item_content:
            matched_topics.append("consumo de internet")
        return f"Histórico relacionado ao tema: {' e '.join(matched_topics)}."
    if item_id == "customer.billing_day" or item_id == "policy.billing_due_day":
        return "A pergunta contém termos relacionados a fatura, vencimento, cobrança ou pagamento."
    if item_id == "customer.usage":
        return "A pergunta contém termos relacionados a consumo, uso ou internet."
    if item_id == "customer.plan":
        if any(term in normalized for term in ("alterar", "trocar", "mudar", "migrar")):
            return "A pergunta indica uma troca de plano e requer o plano atual do cliente."
        return "A pergunta compara planos ou pergunta pelo plano atual do cliente."
    if item_id.startswith("plan."):
        mentioned_plan = item["label"].removeprefix("Plano · ")
        if _normalize(mentioned_plan) in normalized:
            return "O nome deste plano aparece na pergunta."
        compares_plans = any(
            term in normalized
            for term in ("menos", "menor", "barato", "compar", "econom", "preco", "valor", "custa")
        ) or "planos" in normalized
        if compares_plans:
            return "A pergunta compara preços ou opções e a regra inclui o catálogo de planos."
        return "A pergunta trata de planos sem identificar um plano específico; o catálogo é incluído."
    if item_id == "policy.plan_change_effective_date":
        return "A pergunta contém um termo de troca ou alteração de plano."
    if item_id == "customer.name":
        return "A pergunta solicita o nome ou a identificação do cliente autorizado."
    if item_id == "policy.support_hours":
        return "A pergunta contém termos relacionados a atendimento, horário ou suporte."
    return "A informação corresponde a uma regra determinística acionada pela pergunta."


def _build_final_messages(selected: list[ContextItem], question: str) -> list[dict[str, str]]:
    system_item = next(item for item in selected if item["category"] == "system_prompt")
    messages = [{"role": "system", "content": system_item["content"]}]
    history = [item for item in selected if item["category"] == "history"]
    messages.extend({"role": item["role"], "content": item["content"]} for item in history)

    references = [
        item
        for item in selected
        if item["category"] not in {"system_prompt", "history", "user_message"}
    ]
    parts = []
    if references:
        parts.append(
            "Informações fictícias autorizadas para esta solicitação:\n"
            + "\n".join(f"{item['label']}: {item['content']}" for item in references)
        )
    parts.append(f"Mensagem atual do usuário: {question}")
    messages.append({"role": "user", "content": "\n\n".join(parts)})
    return messages


def assemble_context(strategy: ContextStrategy, question: str) -> dict[str, Any]:
    system_prompt = load_prompt_version("v2").content
    candidates = _context_candidates(question, system_prompt)
    selected_ids = (
        {item["id"] for item in candidates}
        if strategy == "broad"
        else _selected_ids(question, candidates)
    )

    selected = [
        {**item, "selection_reason": _selection_reason(item, question, strategy)}
        for item in candidates
        if item["id"] in selected_ids
    ]
    discarded = [
        {**item, "reason": "Nenhuma regra determinística de seleção vinculou esta informação à pergunta."}
        for item in candidates
        if item["id"] not in selected_ids
    ]
    messages = _build_final_messages(selected, question)
    return {
        "strategy": strategy,
        "system_prompt_version": "v2",
        "available_information": candidates,
        "selected_information": selected,
        "discarded_information": discarded,
        "final_messages": messages,
    }
