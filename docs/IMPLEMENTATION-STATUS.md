# SiteLab V2 · Estado atual

A linha continua em desenvolvimento. Branch `feature/sitelab-v2`, com alterações no working tree e baseline V1 em `352202de1b0ab258d903ad458ad70da377b1698d`. Versões `0.2.0.dev0` no Python e `0.2.0-dev.0` no npm. O schema 5 acrescenta versões imutáveis de relatórios. Histórico de desenvolvimento em [validação](validacao-v2.md) e [baseline V1](baseline-v1.md).

## Matriz dos módulos

| Módulo | Estado | Contrato verificado e limite restante |
| --- | --- | --- |
| SiteLab Workspace | Completo no contrato local | Criação, escopo, arquivo JSON de projeto que inclui sessões com resultados completos, tarefas, rascunhos e versões. Teste verificou 103 sessões em três páginas e separação entre projetos. A busca informa que opera sobre lotes carregados. |
| Website Explorer | Parcial | Tabela, mapa, filtros e paginação sobre páginas da sessão. A UI separa páginas com evidência de páginas registradas e lista motivos de cobertura parcial. Robots fora do subconjunto suportado interrompe coleta conservadoramente. |
| Audit Engine 2.0 | Parcial | Regras estáticas, versão, procedência e qualificação de evidência. O catálogo e os limites metodológicos continuam em revisão. |
| Evidence Inspector | Parcial | Contexto estrutural reconstruído para elementos sinalizados, sem valores de atributos e sem HTML executável. Metadados e observações antigas ainda podem exigir revisão antes de compartilhar. |
| Browser Lab | Bloqueado | Execução renderizada externa requer isolamento verificável e aprovação. |
| Lighthouse Lab | Parcial | Importação preservada. Execução local permanece bloqueada. |
| Accessibility Lab | Parcial | Verificações estáticas e evidências por página. Contraste testado para o texto primário em ambos os temas. Falta revisão ampliada com tecnologia assistiva. |
| Evolution Engine | Completo no contrato estático | Equivalência estabelecida por regra, versão, página, destino e identidade. Ausência e ambiguidade permanecem inconclusivas. |
| Improvement Planner | Completo no ciclo principal | Busca, filtros, agrupamento, checklist, edição e exportação do plano. A comprovação técnica continua vinculada a sessão posterior, independente do checklist. |
| Code Action Center | Parcial | Recomendação e checklist contextuais, ação Markdown e botão de cópia. O fluxo de cópia depende do navegador e ainda carece de cobertura específica. |
| Report Studio | Completo no contrato de versões locais | Três finalidades, rascunho editável, versões imutáveis, impressão e exportação. Excluir a auditoria também remove seus relatórios armazenados. Arquivo local limitado a 100 versões, 4 MiB por versão e 24 MiB no total. |
| Client Workspace | Completo no contrato local | Cadastro, edição, arquivo, histórico, separação dos vínculos, exclusão controlada e persistência exercitados. |
| Audit Sessions | Parcial | Recuperação, teto de 250 sessões, repetição de 25/100 páginas, cancelamento de transporte e término do parser comprovados. Falta ensaio prolongado com páginas maiores e saturação por volume. |

## Critérios pendentes

- A coleta HTTP passou por DNS, conexão, TLS, Host, SNI e revalidação no redirecionamento dentro de namespace Linux privado. Componentes ainda cobrem certificado incompatível, descompressão e cancelamento. Consulte [segurança](../SECURITY.md).
- As séries repetidas mantiveram o teto de 100. O benchmark usa transporte determinístico, sem extrapolação para 500 ou para rede externa. Consulte [benchmark](benchmarks-v2.md).
- O workflow usa SHAs verificados. A validação no runner hospedado continua pendente. O aviso do TestClient corresponde ao fallback da Starlette para `httpx`.
- Futuros, após os critérios aplicáveis: avaliação de agendamento local, navegador renderizado externo, execução local do Lighthouse e capacidade acima de 100 páginas. Nenhum desses recursos é requisito para reaproveitar os resultados estáticos.

## Congelamento para a primeira entrega

Expansão funcional congelada. A proporção permanece em cinco contratos locais completos, sete parciais e um bloqueado. A classificação das lacunas e o backlog posterior estão no [parecer de publicação](release-readiness.md). A fixação por SHAs substituiu as tags no workflow. A CI hospedada depende de autorização para push. A verificação local cobre também a ausência de execução renderizada pela API. Não houve mudança de schema ou de lockfile no congelamento.

A série prolongada concluiu 10 auditorias de 25 páginas e 5 de 100, com recuperação após os cancelamentos intercalados. O pico do motor foi 63.340 KiB RSS na série total. Nenhum processo filho ficou ativo entre sessões. A validação final somou 64 Pytest, 3 Vitest e 6 Playwright, com auditorias de dependências repetidas. O ZIP foi reconstruído localmente e as instalações pelos lockfiles e o build foram reproduzidos a partir da extração limpa. A versão segue de desenvolvimento até decisão de publicação e validação da CI hospedada.
