# Contribuição

Use Python 3.13, uv e Node 24 ou 26. Instale a partir dos lockfiles e rode as verificações descritas no README. Preserve a execução independente do motor estático e use fixtures sintéticas em testes de coleta e exportação.

Ao alterar uma regra, documente a evidência, as limitações e o efeito na comparação. Use a mesma identidade de regra para a mesma observação. Atualize a metodologia se mudar o significado de um estado.

Ao adicionar dependências, atualize o lockfile correspondente e rode as auditorias. Use apenas dados fictícios em documentação, capturas e testes.

A verificação estática do backend usa `uv run --locked mypy` com Python 3.13 e `check_untyped_defs`. A checagem percorre todo `backend/sitelab`, incluindo corpos de funções legadas ainda sem assinatura anotada. O TypeScript usa o modo estrito configurado no frontend.
