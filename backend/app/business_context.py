from .context_assembly import format_brl, load_business_data


def prompt_business_context() -> str:
    data = load_business_data()
    plans = "\n".join(
        f"- {plan['name']}: {plan['data_gb']} GB, {format_brl(plan['monthly_price_brl'])} por mês. {plan['benefits']}"
        for plan in data["plans"]
    )
    policies = "\n".join(f"- {policy['label']}: {policy['content']}" for policy in data["policies"])
    return (
        "Operadora fictícia: Telária.\n\n"
        f"Catálogo de planos:\n{plans}\n\n"
        f"Políticas da empresa:\n{policies}"
    )
