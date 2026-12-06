# SiteLab V2 · Parecer de congelamento

**Aprovado localmente com limitações documentadas.** A primeira entrega é um aplicativo local de auditoria estática. A validação no GitHub Actions depende de autorização de push. O pacote permanece em `0.2.0-dev.0` no npm e `0.2.0.dev0` no Python. Uma eventual promoção usa npm `0.2.0-rc.1` e Python `0.2.0rc1`, após confirmação da CI hospedada.

## Pendências dos sete módulos parciais

| Módulo | Obrigatório para a primeira entrega | Limitação aceitável | Depois da entrega ou condicionado |
| --- | --- | --- | --- |
| Website Explorer | Preservar escopo, paginação e indicar lacunas por sessão | Robots fora do subconjunto suportado interrompe a coleta | Cobertura de sintaxes adicionais com fixtures |
| Audit Engine 2.0 | Preservar versões, origem e ausência de evidência | Catálogo estático limitado | Novas regras conforme validação |
| Evidence Inspector | Manter conteúdo externo escapado e atributos sensíveis fora dos fragmentos | Metadados públicos podem exigir revisão profissional antes de exportar | Revisão incremental de minimização |
| Lighthouse Lab | Validar importação pelo endereço final e identificar métricas como laboratório | Análise depende de relatório fornecido | Execução local condicionada a isolamento |
| Accessibility Lab | Manter a avaliação identificada como estática e validar interface essencial | A ferramenta não certifica acessibilidade do site analisado | Validação com leitor de tela e análises renderizadas com contenção |
| Code Action Center | Garantir exportação legível e ação manual | A área de transferência depende do contexto do navegador | Cobertura específica de cópia |
| Audit Sessions | Recuperar, cancelar, limitar orçamento e encerrar subprocessos | Execução única, limite de 100 páginas e latência dependente da origem | Estresse de arquivos maiores e análise de retenção prolongada |

Os critérios obrigatórios estão cobertos pelas evidências atuais para o ciclo local. As classificações individuais permanecem na [matriz dos treze módulos](IMPLEMENTATION-STATUS.md). Browser Lab permanece bloqueado.

## CI

Único workflow em `.github/workflows/ci.yml`, com `contents: read` e checkout sem persistência da credencial. Matriz Node 24/26, Python 3.13 e instalações pelos lockfiles. As referências foram obtidas seguindo o link do commit em cada release oficial:

| Action | Versão | SHA verificado |
| --- | --- | --- |
| [Checkout](https://github.com/actions/checkout/releases/tag/v5.0.0) | v5.0.0 | `08c6903cd8c0fde910a37f88322edcfb5dd907a8` |
| [Setup Node](https://github.com/actions/setup-node/releases/tag/v5.0.0) | v5.0.0 | `a0853c24544627f65ddf259abe73b1d18a591444` |
| [Setup uv](https://github.com/astral-sh/setup-uv/releases/tag/v7.1.0) | v7.1.0 | `3259c6206f993105e3a61b142c2d97bf4b9ef83d` |

`httpx` permanece no ambiente de testes. A Starlette avisa que usa o fallback para esse pacote. O aviso não afeta a suíte e nenhuma dependência foi substituída para silenciá-lo.

## Backlog pós-release

1. Avaliação com leitor de tela, contraste de componentes restantes e teste ampliado dos fluxos de cópia.
2. Validação de sintaxes adicionais do robots e revisão de metadados antes de compartilhamento.
3. Série de carga com documentos densos e orçamento de dados próximo da saturação.
4. Browser Lab e Lighthouse executável somente após avaliação específica da fronteira de isolamento.

## Conselho SiteLab

| Perspectiva | Decisão para a primeira entrega |
| --- | --- |
| Cliente | Evidência, limitação e ação são legíveis e consultáveis por projeto. |
| Comerciante | O relatório executivo informa prioridades sem promessas comerciais. |
| Desenvolvedor | Preservar regras versionadas, origem e distinção entre checklist e verificação técnica. |
| Agência | Projeto exportável e versões arquivadas sustentam entrega e rastreabilidade. |
| Segurança | Aprovar coleta estática no escopo testado. Sustentar o bloqueio do browser externo. |
| Engenharia | Conservar a arquitetura local e migrar sem alteração destrutiva. |
| Performance | Manter teto de 100 páginas e interpretar RSS junto com PSS após cada sessão. |
| Web Design | Ajustar limites visuais de controles e foco, mantendo a identidade existente. |
| Product Design | Preservar o caminho inspeção → evidência → tarefa → evolução → relatório. |
| SEO | Separar cobertura parcial da interpretação das observações disponíveis. |
| Acessibilidade | Registrar os critérios exercitados e o limite da avaliação assistiva. |
| Qualidade | Usar testes consolidados e separar validação local de resultados hosted. |
| Vendas | Descrever o resultado como evidência observada, sem estimativas comerciais inventadas. |
| SaaS | Distribuir um aplicativo local com orçamento e escopo previsíveis. |
| Open source | Manter licença MIT, lockfiles, SHAs verificáveis e distribuição limpa de fontes. |

As perspectivas são uma revisão interna do trabalho. Nenhuma representa aprovação de usuários reais.

**Sugestão de commit** — `feat: prepare SiteLab V2 for local prerelease`

## Distribuição e trilha de arquivos

O ZIP inclui fontes e demonstrações fictícias por lista de inclusão, com carimbos e modos de arquivos normalizados. A inspeção local comparou o inventário com os arquivos rastreados e não ignorados destinados ao Git, inspecionou nomes e padrões comuns de credenciais e verificou as capturas quanto a texto, EXIF e data embutidos. O histórico local tem um commit. A inspeção não equivale a validação de artefatos ou configurações da conta remota. Nenhuma ferramenta dedicada de secret scanning estava instalada.

O ZIP extraído foi reconstruído em diretório temporário com `uv sync --locked`, `npm --prefix frontend ci` e `npm --prefix frontend run build`, sem reutilizar a venv nem o node_modules do projeto. O primeiro ensaio offline encontrou um wheel ausente do cache e a repetição com acesso autorizado aos registros completou a instalação e o build. A licença MIT e os lockfiles do candidato foram mantidos.

### Arquivos desta etapa

- Atualizados: `.github/workflows/ci.yml`, `CHANGELOG.md`, `README.md`, `SECURITY.md`, `backend/tests/test_studio.py`, `frontend/src/styles.css`, `frontend/tests/workspace.e2e.ts`, `scripts/measure_crawl.py` e `scripts/package.py`.
- Atualizados: `docs/IMPLEMENTATION-STATUS.md`, `docs/baseline-v1.md`, `docs/benchmarks-v2.md`, `docs/validacao-v2.md`, `docs/v1-v2.md` e as capturas PNG em `docs/screenshots`.
- Novo: `docs/release-readiness.md`.
- Artefato local: `sitelab-v0.2.0-dev.0.zip`, ignorado pelo Git conforme a configuração existente.

Para a lista cumulativa da V2 sobre o baseline, rode `git status --short --branch`. O inventário do pacote pode ser conferido com `uv run --locked python -m zipfile -l sitelab-v0.2.0-dev.0.zip`.
