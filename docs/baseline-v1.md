# Baseline da V1

Raiz canônica do workspace local, branch `feature/sitelab-v2`, árvore inicialmente limpa, commit `352202de1b0ab258d903ad458ad70da377b1698d`.

Python isolado 3.13.18, Python do sistema 3.14.10, uv 0.13.12, Node 26.13.1, npm 12.2.3, Chromium 158.0.8127.107 e Git 2.56.1.

A API serve a SPA Vue pelo mesmo origin e protege o acesso por Host, Origin e token. O coletor usa h11, DNS e conexão a endereço numérico, TLS com nome do destino e limites de transferência e descompressão. O subprocesso de análise recebe o HTML pelo stdin. O SQLite v1 armazena auditorias e resultados no mesmo registro. O histórico limita-se a 60 registros. O frontend oferece inspeção avulsa, histórico, comparação, importação Lighthouse e exportação.

SL-01 ocorre porque o índice dos elementos sinalizados é usado como identidade. SL-02 e SL-03 identificam trabalho de validação pendente. A política HTTP e os controles locais continuam sendo empregados no fluxo de projetos. A navegação renderizada externa permanece condicionada à aprovação e à comprovação de isolamento.

Scripts existentes de referência: `scripts/e2e_server.py`, `scripts/measure.py` e `scripts/package.py`.
