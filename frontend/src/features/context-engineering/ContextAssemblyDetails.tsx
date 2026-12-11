import type { ContextItem, ContextRunResponse } from '../../lib/api';

const categoryLabels: Record<ContextItem['category'], string> = {
  system_prompt: 'System Prompt',
  history: 'Histórico',
  customer: 'Dados do cliente',
  plan: 'Catálogo',
  policy: 'Políticas',
  user_message: 'User Prompt',
};

const categoryOrder: ContextItem['category'][] = [
  'system_prompt',
  'history',
  'customer',
  'plan',
  'policy',
  'user_message',
];

const customerShortNames: Record<string, string> = {
  'customer.name': 'Nome',
  'customer.plan': 'Plano atual',
  'customer.usage': 'Consumo médio',
  'customer.billing_day': 'Vencimento da fatura',
  'customer.contact_channel': 'Canal preferido',
  'customer.since': 'Início do relacionamento',
};

function pluralCount(count: number, singular: string, plural: string): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

function categorySummary(category: ContextItem['category'], items: ContextItem[]): string {
  switch (category) {
    case 'system_prompt':
      return items[0]?.label.replace(/^System Prompt\s*/, '') ?? '';
    case 'history':
      return pluralCount(items.length, 'mensagem', 'mensagens');
    case 'customer':
      return items.length === 1
        ? customerShortNames[items[0].id] ?? items[0].label
        : pluralCount(items.length, 'informação', 'informações');
    case 'plan':
      return pluralCount(items.length, 'plano', 'planos');
    case 'policy':
      return items.length === 1
        ? items[0].label
        : pluralCount(items.length, 'informação', 'informações');
    case 'user_message':
      return 'Pergunta atual';
  }
}

function categoryGroups(items: ContextItem[]) {
  const groups = new Map<ContextItem['category'], ContextItem[]>();
  for (const item of items) {
    const group = groups.get(item.category) ?? [];
    group.push(item);
    groups.set(item.category, group);
  }

  return categoryOrder.flatMap((category) => {
    const group = groups.get(category);
    return group?.length ? [{ category, items: group }] : [];
  });
}

function CategoryList({ items, excluded = false }: { items: ContextItem[]; excluded?: boolean }) {
  const groups = categoryGroups(items);
  if (groups.length === 0) return <p className="context-category-empty">Nenhuma</p>;

  return (
    <div className={`context-category-list${excluded ? ' context-category-list-excluded' : ''}`}>
      {groups.map(({ category, items: group }) => (
        <div className="context-category" key={category}>
          <strong>{categoryLabels[category]}</strong>
          <span>{categorySummary(category, group)}</span>
        </div>
      ))}
    </div>
  );
}

export function ContextAssemblyDetails({ run }: { run: ContextRunResponse }) {
  const { context } = run;
  return (
    <div className="context-assembly-overview" aria-label={`Itens do contexto ${context.strategy}`}>
      <section className="context-information-section">
        <h3>Incluídas</h3>
        <CategoryList items={context.selected_information} />
      </section>
      <section className="context-information-section context-information-section-excluded">
        <h3>Descartadas</h3>
        <CategoryList items={context.discarded_information} excluded />
      </section>
    </div>
  );
}
