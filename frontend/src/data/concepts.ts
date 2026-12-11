export type Concept = {
  slug: string;
  title: string;
  description: string;
  definition: string;
  color: string;
  icon: number;
};

export const concepts: Concept[] = [
  {
    slug: 'prompt-engineering',
    title: 'Prompt Engineering',
    description:
      'System Prompt, regras de negócio, few-shot prompting e refinamento de instruções.',
    definition:
      'Construção, teste e otimização das instruções fornecidas ao LLM, considerando o comportamento esperado, os objetivos da aplicação e suas regras de negócio.',
    color: '#eac3af',
    icon: 0,
  },
  {
    slug: 'context-engineering',
    title: 'Context Engineering',
    description:
      'Histórico, documentos, dados do cliente, ferramentas e Context Assembly.',
    definition:
      'Seleção, organização e gerenciamento das informações relevantes que serão disponibilizadas ao LLM para executar uma tarefa.',
    color: '#b0c8d3',
    icon: 1,
  },
  {
    slug: 'function-tool-calling',
    title: 'Function & Tool Calling',
    description: 'Integração do LLM com funções e sistemas externos.',
    definition:
      'Mecanismo que permite ao LLM solicitar a execução de ferramentas. A aplicação valida a solicitação, executa a função e fornece o resultado ao modelo.',
    color: '#ead4a6',
    icon: 2,
  },
  {
    slug: 'structured-outputs',
    title: 'Structured Outputs',
    description: 'JSON Schema, validação estrutural e semântica.',
    definition:
      'Geração de respostas que seguem uma estrutura previamente definida, permitindo que o backend valide e consuma os dados de forma previsível.',
    color: '#cbd6bd',
    icon: 3,
  },
  {
    slug: 'guardrails',
    title: 'Guardrails',
    description: 'Prompt Injection, isolamento de contexto e autorização.',
    definition:
      'Camadas de proteção que reduzem riscos de manipulação do modelo, exposição de dados e acesso indevido a ferramentas.',
    color: '#d8c4d8',
    icon: 4,
  },
  {
    slug: 'deterministic-enforcement',
    title: 'Deterministic Enforcement',
    description: 'Regras de negócio garantidas pelo backend.',
    definition:
      'Controles implementados no código para garantir o cumprimento de regras de negócio, independentemente das decisões ou respostas do LLM.',
    color: '#eac3af',
    icon: 5,
  },
];

export const navigationItems = [
  { title: 'Início', path: '/' },
  ...concepts.map(({ title, slug }) => ({ title, path: `/${slug}` })),
];
