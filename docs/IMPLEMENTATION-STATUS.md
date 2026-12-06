# SiteLab V3 · Checkpoint

Branch `feature/sitelab-v3` sobre `ee2fe352d1762d255a53a9c8098d50363644e042`. Candidata Python `0.3.0.dev0` e npm `0.3.0-dev.0`. A baseline real já tem schema SQLite 5, preservado nesta revisão.

| Onda | Estado |
| --- | --- |
| CI | Causa confirmada nos dois logs. Workflow corrigido em código. Confirmação hospedada após push do mantenedor. |
| Rede | Política estática preservada e reforçada. Prova local DNS/TCP/TLS aprovada. Browser Lab e Lighthouse executável bloqueados. |
| Confiabilidade | Comparação de metodologia, deduplicação de destino já coletado, redução de credenciais nas URLs e regressões. O catálogo continua com cobertura estática limitada. |
| Fluxo funcional | Fluxo principal preservado. Evidência com procedência na inspeção avulsa e seletor de relatório JSON com omissão de achados quando desmarcado. |
| Persistência | Schema 5, orçamento lógico configurável conferido na gravação, contagem de arquivos auxiliares e limite de páginas do SQLite. |
| Validação | Consulte o relatório de auditoria e o comparativo. Acessibilidade assistiva e confirmação da CI hospedada permanecem pendentes. |

## Matriz dos módulos

| Módulo | Estado | Contrato verificado e limite restante |
| --- | --- | --- |
| SiteLab Workspace | Completo no contrato local | Criação, escopo, arquivo JSON de projeto que inclui sessões com resultados completos, tarefas, rascunhos e versões. Teste verificou 103 sessões em três páginas e separação entre projetos. A busca opera sobre lotes carregados. |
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

## Continuação

- Confirmar o runner hospedado e os dois runtimes após o push autorizado do mantenedor. Consulte a [CI](CI-V3.md).
- Verificar com leitor de tela e revisar manualmente o contraste mobile escuro que o axe-core marcou como inconclusivo. Preservar os testes de teclado, foco e reflow.
- Demonstrar contenção de rede, arquivos e recursos antes de habilitar execução renderizada. Consulte a [política de rede](NETWORK-SECURITY.md).
- Investigar os achados SL-04 a SL-08 quando houver catálogo original ou evidências vinculadas a esses IDs. O repositório identifica SL-01 a SL-03.
