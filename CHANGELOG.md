# 0.3.0-dev.0 · Audit Reliability

- CI separada por backend e frontend, matriz Node 24/26 independente e diagnósticos de falha do Playwright.
- Transporte HTTP rejeita cabeçalhos ambíguos. URLs de evidência descartam credenciais embutidas.
- Crawler reaproveita a observação de um destino já coletado por redirecionamento.
- Evolução informa incompatibilidade de metodologia estática. Relatórios respeitam a seleção de achados no JSON.
- SQLite aplica orçamento de resultados no momento da gravação e contabiliza arquivos auxiliares para admissão de sessões.

# Desenvolvimento da V2

## Congelamento da primeira entrega

- Fixação por SHA das Actions de CI e checkout sem persistência de credenciais.
- Verificações ampliadas de teclado, contraste, reflow e bloqueio da auditoria renderizada por API.
- Validação e empacotamento de distribuição local, sem publicação.

- Workspace, crawler limitado, evidências por página, evolução por identidade, plano, ação, clientes e sessões.
- Migrações aditivas para preservar o histórico V1. Relatórios nomeados e verificação registrada com a sessão de origem.
- Navegação renderizada externa continua condicionada à aprovação e comprovação de isolamento.

# Changelog

## 0.1.0

- Coleta HTTP limitada, validação de destinos e inspeção estática com evidências.
- Histórico SQLite, comparação, cancelamento e demonstração local.
- Importação Lighthouse e relatórios JSON, Markdown e HTML para impressão.
- Interface Vue em português brasileiro com temas claro, escuro e automático.
