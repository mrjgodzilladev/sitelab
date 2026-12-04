# Validação local da V2 · 04/12/2026

| Verificação | Resultado |
| --- | --- |
| Ruff | Aprovado. |
| TypeScript | Aprovado após estreitar a data opcional de análise em `Studio.vue`. |
| Vitest | 3 aprovados. |
| Build Vite | Aprovado. Gzip inicial de 38,37 kB de JS, 3,91 kB de CSS e 0,31 kB de HTML. Studio 6,17 kB e Clientes 1,56 kB sob demanda. |
| Playwright | 3 aprovados em 14,8 s. Chromium 158 com sandbox habilitado, API temporária e fixtures. |
| Pytest | 49 aprovados em 8,93 s. Um aviso de depreciação do TestClient. |
| TLS isolado | Aprovado após corrigir o fechamento da fixture. Handshake real sobre par de sockets Unix, sem porta aberta. Conferiu SNI, Host, certificado válido e rejeição por nome divergente antes de HTTP. DNS e conexão IP permanecem cobertos por fixtures separadas. |
| Migração, comparação e recuperação | Aprovadas no Pytest, incluindo dados V1 preservados no schema 3 e tarefa verificada recuperada após reiniciar. |
| pip-audit | Sem vulnerabilidades conhecidas reportadas para dependências de produção exportadas do lockfile. |
| npm audit | Zero vulnerabilidades reportadas pelo registro na execução. |
| Tipos Python | Não executado. O projeto não possui verificador de tipos Python instalado ou configurado. Ruff não substitui essa verificação. |
| CI remota | Não executada. |
| Browser Lab externo | Bloqueado até aprovação e prova de isolamento. |

A falha de Evolução no checkpoint era do locator do teste. O DOM registrado já continha “Resolvidos 2” e “Novos 1”. O teste atualizado verifica o número, o item corrigido, o item novo e o download do relatório. A falha de TypeScript era do template ao reavaliar uma cadeia opcional.

As cinco capturas do Explorer usaram viewports de 1920×1080, 1440×900, 1280×720, 768×1024 e 375×812. Houve inspeção visual desktop e móvel e checagem automatizada da largura. O teste legado verifica tema escuro e foco do link de salto. Avaliação com leitor de tela, contraste sistemático e interação completa em tema escuro ainda faltam.

O benchmark `.venv/bin/python scripts/measure.py` executou uma inspeção fictícia avulsa. A amostra registrou 57.296 KiB de RSS ocioso do servidor, pico amostrado de 58.368 KiB do servidor e de 31.848 KiB do parser, e duração de 117,3 ms incluindo polling. Os picos independentes não representam pico agregado. Repetição, métricas de navegador e Lighthouse, crescimento do SQLite e carga de crawler não foram medidos.

## Consolidação · 0.2.0-dev.0

Ruff, mypy (15 arquivos), checagem TypeScript e build aprovados. Passaram 57 testes Pytest em 9,62 s, 3 Vitest e 4 Playwright em 15,8 s, sem casos ignorados nessas execuções. O aviso de depreciação do TestClient permanece. `uv lock --check --offline` passou. `pip-audit` e `npm audit` não reportaram vulnerabilidades conhecidas nas dependências consultadas. Build com aproximadamente 42,85 kB gzip iniciais e chunks de 6,17 kB para Studio e 2,17 kB para Clientes.

A rodada verifica a jornada completa, navegação durante a coleta em uma fixture de três páginas, teclado, foco após cadastro, arquivamento em viewport móvel escuro com movimento reduzido, restauração de rascunho, relatório de evolução e impressão em PDF no Chromium em sandbox. Os testes de API cobrem reinício, desvinculação, separação entre clientes, escaping e migração. As cinco capturas do Explorer tiveram verificação de largura e inspeção visual. O Orca foi localizado, mas não foi executado. Contraste sistemático, testes de zoom e conformidade integral de acessibilidade não foram validados.

A série de 3, 25 e 100 páginas está em [benchmarks](benchmarks-v2.md). A [revisão de segurança](../SECURITY.md) delimita a evidência de SL-02. A CI remota, a fronteira IP real integrada, a coleta renderizada externa e a carga prolongada não foram validadas nesta rodada.

## Conclusão funcional

O usuário confirmou de forma independente os 57 Pytest, 3 Vitest e 4 Playwright da rodada anterior, tipagem e auditorias de dependências. Registrou 42,84 kB gzip iniciais e 51,18 kB gzip somando a listagem de arquivos compilados. As auditorias de dependências foram reaproveitadas porque os manifests e lockfiles não mudaram nesta rodada.

Na validação desta rodada passaram 62 Pytest em 10,13 s, Ruff, mypy, TypeScript, 3 Vitest, build e 5 Playwright. O build exibiu 43,51 kB gzip iniciais e 53,64 kB somando os arquivos listados. O Chromium validou filtro HTTP, checklist e exportação do plano, download de versão arquivada, impressão em PDF, contraste do texto primário e reflow com zoom CSS de 200% no índice. Cinco capturas reais foram atualizadas. O teste de ampliação CSS não substitui a inspeção de todas as páginas com zoom do navegador. Leitor de tela e contraste de todos os estados continuam pendentes.

O aviso do TestClient é emitido pela Starlette quando ela importa o fallback `httpx` em vez de `httpx2`. A versão corrente dos testes passou com o aviso. A CI remota não foi executada e as Actions ainda usam tags: checkout v5, setup-uv v7 e setup-node v5. A pinagem por SHA pede resolução das referências upstream. A política atual audita versões Python de produção do lockfile e aplica o limiar alto no npm. Nenhuma dependência foi trocada para silenciar o aviso.

## Feature freeze

64 Pytest em 10,33 s, 3 Vitest e 6 Playwright em 16,8 s, todos aprovados após as alterações, sem falhas finais nem casos pulados nessas execuções. Ruff, mypy, Vue/TypeScript e build aprovados. O check independente de namespace também passou. Novo resultado Vite inicial de aproximadamente 43,53 kB gzip. As consultas de `pip-audit` e `npm audit` foram repetidas e não reportaram vulnerabilidades nas dependências consultadas.

No Chromium, os testes cobriram texto primário nos dois temas, bordas e foco de campo em pelo menos 3:1, contraste de texto do campo, botão primário e erro representativo em pelo menos 4,5:1, nomes via rótulo, Tab, navegação e mensagens de erro anunciáveis. Movimento reduzido zerou a transição observada. Reflow foi exercitado a 320 px e zoom CSS de 200% no índice de projetos. Orca 51.2 está instalado, mas a fala e a navegação com leitor de tela não foram exercitadas em sessão gráfica isolada. O teste de zoom não cobre todos os formulários nem todos os níveis de zoom do navegador. A análise não estabelece conformidade integral com WCAG.

CI hospedada não executada. Consulte o [parecer](release-readiness.md) para decisões de congelamento e referências oficiais das Actions.
