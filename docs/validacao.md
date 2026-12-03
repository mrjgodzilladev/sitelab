# Validação local da versão 0.1.0

Ambiente CachyOS, Python de sistema 3.14.10, Python isolado 3.13.18, uv 0.13.12, Node 26.13.1, npm 12.2.3, Chromium 158.0.8127.107 e Git 2.56.1. Os lockfiles resolvem FastAPI 0.165.0, Beautiful Soup 4.15.0, Vite 8.4.1 e Vitest 5.1.2. A matriz CI inclui Node 24 e 26. A execução local usou Node 26.

| Verificação | Resultado |
| --- | --- |
| Lockfile Python | `uv lock --check --offline` passou. |
| Pytest | 40 testes aprovados. Starlette registrou a depreciação de httpx no TestClient. |
| Ruff | Sem apontamentos. |
| Vue e TypeScript | Checagem sem erros. |
| Vitest | 3 testes aprovados. |
| Playwright | 2 testes aprovados com Chromium do sistema, sandbox ativo e fixtures locais. Inclui quatro capturas e verificação de largura da página. |
| Auditorias de dependências | npm audit sem vulnerabilidades reportadas e pip-audit sem vulnerabilidades conhecidas nas dependências Python de produção exportadas do lockfile. |
| Build frontend | 36,04 kB gzip de JavaScript, 3,42 kB de CSS e 0,30 kB de HTML, total aproximado de 39,76 kB. |

O sandbox do agente bloqueou o bind localhost. A validação com Chromium e servidor local ocorreu após autorização para executá-los fora desse sandbox, preservando o sandbox do Chromium. Os testes não dependeram de websites externos. A preservação de TLS e SNI foi verificada na configuração do transporte usando um conector de teste. Nenhum handshake externo foi usado como teste.

## Medição local

`uv run --locked python scripts/measure.py` amostra RSS em Linux para uma inspeção do documento fictício, com servidor e parser em processos distintos.

| Medida | RSS observado |
| --- | ---: |
| Servidor em repouso | 60.952 KiB |
| Pico amostrado do servidor durante a auditoria | 61.792 KiB |
| Pico amostrado do parser | 36.476 KiB |

A execução medida durou 129,1 ms, incluindo o polling local. É uma amostra da fixture pequena, sem DNS público, TLS externo ou métricas de navegador. Cenários reais variam conforme o ambiente e a resposta do destino.

## Escopo validado

O fluxo cobre análise estática, importação de Lighthouse, comparação da página fictícia, relatório, histórico após recarregar, cancelamento, tema e navegação por teclado. A avaliação de acessibilidade é heurística e o escopo de navegação automatizada se limita à aplicação e às fixtures locais. O workflow está no projeto para uso quando o SiteLab estiver na raiz de um repositório próprio. A execução do GitHub Actions não fez parte desta validação.
