# SiteLab V3 · Audit Reliability

Aplicação local de auditoria estática de websites, organização de evidências, planejamento de melhorias e comparação entre sessões. Candidata Python `0.3.0.dev0` e npm `0.3.0-dev.0`. Branch `feature/sitelab-v3`, baseline `ee2fe352d1762d255a53a9c8098d50363644e042`.

## Evidências da entrega

| Verificação | Resultado |
| --- | --- |
| Instalação limpa | ZIP extraído em diretório temporário. `uv sync --locked --python 3.13.18` e `npm --prefix frontend ci` concluídos. O cache inicial não continha todos os wheels e a validação foi concluída com autorização de rede. |
| Backend | 75 Pytest, Ruff e mypy aprovados. Um aviso de depreciação do fallback httpx em Starlette. |
| Frontend | 3 Vitest, TypeScript, build Vite e 6 Playwright aprovados com Node 24.22.3 e 26.13.1. Chromium do sistema com sandbox. |
| Dependências | `pip-audit` sobre dependências Python de produção exportadas e `npm audit --audit-level=high` sem avisos identificados nos resultados. |
| Rede | Teste de namespace DNS/TCP/TLS aprovado, além dos testes negativos da suíte. |
| SQLite | Migração V1 coberta na suíte. Em fixture separada, backup pela API SQLite, restauração em arquivo novo, migração de 4 para 5, histórico e rascunho preservados, `quick_check` e integridade referencial verificados. |
| Teclado e layout | E2E cobre navegação por teclado, foco, contraste de controles e texto, erro legível e reflow. Capturas do workspace em 1440 e 375 px inspecionadas. Axe-core 4.14.1 sem violações detectadas em quatro combinações de telas e temas. Contraste no mobile escuro ficou inconclusivo para o axe-core. Leitores de tela ficaram sem execução. |
| CI hospedada | Causa confirmada nas duas execuções existentes. A confirmação da correção depende do push do mantenedor e do resultado dos dois jobs da matriz. |

Ambiente observado no CachyOS: Fish 4.9.3 disponível, shell de execução Bash, Python do sistema 3.14.10, Python do projeto 3.13.18, uv 0.13.12, Node 26.13.1, npm 12.2.3, Chromium 158.0.8127.107, SQLite Python 3.54.1, FastAPI 0.165.0, Vue 3.5.46, TypeScript 5.9.3 e Playwright 1.65.2.

## Achados

| ID | Estado | Evidência e limite |
| --- | --- | --- |
| SL-01 | Corrigido no contrato estático | Identidades estáveis, reordenação, identidades ambíguas, mudança de regra e metodologia com testes. Ausência de observação permanece inconclusiva. |
| SL-02 | Verificado para o transporte estático | Fronteira de IP, DNS, redirecionamento e TLS com prova local. A parte dinâmica permanece bloqueada por falta de prova de contenção. |
| SL-03 | Verificado na fixture controlada | Deduplicação, teto, escopo, cancelamento e carga acumulada observados. A fixture usa cadência de produção e HTML pequeno. |
| SL-04 a SL-08 | Sem definição rastreável | O material do repositório não vincula esses identificadores a achados específicos. Sem evidência para atribuir correção ou gravidade. |

## Persistência e recuperação

O esquema continua na versão 5 e usa o modo de journal do SQLite já adotado pelo produto. O orçamento agregado padrão de resultados de projetos é 100 MiB, configurável por `SITELAB_PROJECT_RESULT_BUDGET_BYTES`. Ele é conferido ao admitir uma sessão e ao persistir um resultado ou uma importação Lighthouse. Uma importação acima do limite preserva o resultado anterior. O histórico de projeto é preservado. Inspeções avulsas mantêm a retenção preexistente de 60 registros.

O orçamento padrão do SQLite é 256 MiB, ajustável via `SITELAB_DATABASE_BUDGET_BYTES`. Ele acomoda os 100 MiB de resultados, os 24 MiB de versões de relatórios, páginas livres e os demais registros, com margem sobre a medição da fixture. SiteLab limita o crescimento do banco principal via `max_page_count` e verifica banco, WAL, SHM e journal ao admitir sessões de projeto. O consumo pode ultrapassar o orçamento durante uma transação por arquivos auxiliares e em bases preexistentes acima do limite. A exclusão de registros pode liberar páginas para reuso sem encolher o arquivo. O aplicativo preserva o acesso ao histórico já existente sujeito à abertura do banco e à recuperação normais do SQLite.

Para backup, use a API SQLite ou o comando `.backup` do CLI e armazene a cópia com acesso restrito. Para validar a restauração, restaure para um arquivo separado e verifique `PRAGMA quick_check`, `PRAGMA foreign_key_check` e a abertura pelo SiteLab antes de substituir o arquivo ativo com o aplicativo encerrado. A exclusão no app não limpa backups existentes. Relatórios arquivados permanecem imutáveis até exclusão explícita ou exclusão da auditoria que os contém. [SQLite Backup API](https://www.sqlite.org/backup.html) · [SQLite max_page_count](https://www.sqlite.org/pragma.html#pragma_max_page_count)

## Perspectivas consideradas

- Engenharia, backend, DevOps, qualidade e manutenção open-source priorizaram compatibilidade histórica, CI independente, lockfiles e validação da cópia extraída.
- Redes e segurança verificaram pinagem de IP, TLS, escopo por salto e bloqueio da execução dinâmica.
- Performance e análise de dados compararam a V2 e a V3 com a mesma fixture e registraram o alcance da medição.
- SEO e acessibilidade mantiveram a distinção entre inspeção estática, condições observadas e revisão manual.
- Frontend, UX, agência e operador iniciante examinaram o fluxo de projeto a relatório, evidência legível, limites explícitos e reflow. A revisão representa perspectivas simuladas.

## Comandos para CachyOS

O ambiente observado já dispõe das ferramentas necessárias. Para preparar outra máquina com os pacotes do sistema disponíveis no CachyOS, um administrador pode usar `pacman -S --needed git github-cli uv nodejs npm chromium fish sqlite openssl iproute2 unzip`. Para manter a versão Python do projeto isolada, rode `uv python install 3.13`, `uv sync --locked` e `npm --prefix frontend ci`. Para E2E, use `env CHROMIUM_BIN=/usr/bin/chromium E2E_SCREENSHOTS=1 npm --prefix frontend run e2e`. Consulte o [README](../README.md) para iniciar a aplicação.

[Checkpoint e matriz dos 13 módulos](IMPLEMENTATION-STATUS.md) · [CI](CI-V3.md) · [Rede](NETWORK-SECURITY.md) · [Metodologia](AUDIT-METHODOLOGY.md) · [Comparativo](COMPARATIVO-V2-V3.md) · [Backlog V4](BACKLOG-V4.md)

Commit sugerido: `feat: consolidate SiteLab V3 audit reliability`.
