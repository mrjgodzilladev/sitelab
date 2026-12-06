# SiteLab 2 · Web Intelligence Studio

O SiteLab organiza a evolução técnica de websites autorizados em um workspace local. Crie um projeto, rastreie páginas, consulte evidências, planeje correções no seu repositório, repita a auditoria e exporte o relatório de evolução. A inspeção avulsa e a demonstração fictícia continuam disponíveis.

Consulte o [estado da implementação](docs/IMPLEMENTATION-STATUS.md), a [comparação com a V1](docs/v1-v2.md) e a [revisão de segurança](SECURITY.md).

## Limites da primeira entrega

O aplicativo oferece auditoria HTTP estática, com até 100 páginas por projeto e cobertura explícita. Ele importa JSON do Lighthouse, e a execução renderizada local ou externa exige isolamento adicional. Consulte o [parecer da primeira entrega](docs/release-readiness.md) para a matriz, as verificações e as limitações.

## Instalação no CachyOS

Verifique as ferramentas do seu ambiente.

```fish
python --version
python3 --version
uv --version
node --version
npm --version
chromium --version
git --version
```

Use Python 3.13 em uma `.venv` de projeto e Node 24 ou 26. `uv python install 3.13` instala o interpretador na área do usuário quando necessário.

Execute estes comandos na raiz do **SiteLab**, onde estão os dois lockfiles.

```fish
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
env PYTHONPATH=backend uv run --locked python -m sitelab.main
```

Abra [127.0.0.1:8765](http://127.0.0.1:8765). Para alterar a porta, acrescente `SITELAB_PORT=8767` ao comando `env` e acesse a mesma porta pelo navegador. A API e o frontend usam a mesma origem. Encerre com Ctrl+C.

## Ciclo de um projeto

1. Em **Projetos → Novo projeto**, informe o endereço autorizado e revise os limites. O caminho inicial restringe o rastreamento àquela parte da origem.
2. Confirme a autorização e inicie a sessão. Use **Website Explorer** para ver o mapa de descoberta e **Evidências** para examinar uma página.
3. Envie uma observação ao **Plano** e exporte o Markdown ou copie o prompt. Faça a correção no ambiente autorizado.
4. Execute outra sessão no mesmo escopo. No Plano, verifique a tarefa contra a sessão posterior. Na aba **Evolução**, compare as duas sessões e prepare o relatório.
5. Exporte em HTML, Markdown ou JSON. Abra o HTML e use a impressão do navegador para salvar em PDF.

## Auditorias e relatórios

1. Informe uma URL HTTP ou HTTPS e marque a autorização. Opcionalmente, habilite até três verificações de links da mesma origem e consulte `/robots.txt` e `/sitemap.xml`.
2. Abra as descobertas para ver o dado observado, a recomendação e a limitação de cada regra. Use filtros de categoria e estado.
3. Para adicionar métricas de laboratório, abra a página no Chrome, entre em **DevTools → Lighthouse → Analyze page load** e aguarde. No menu do relatório, use **Save as JSON**. Na inspeção correspondente no SiteLab, escolha **Importar JSON**. O arquivo pode ter até 5 MB e a URL final deve coincidir. [Documentação do Lighthouse](https://developer.chrome.com/docs/lighthouse/overview#share-reports-as-json)
4. Selecione as inspeções em **Comparação**. Os deltas do Lighthouse requerem informações compatíveis de versão, configuração, ambiente e página.
5. Em **Relatórios**, escolha o público e exporte em JSON, Markdown ou HTML. Abra o HTML e use a função de impressão do navegador para salvar em PDF.

As verificações analisam a resposta HTTP recebida. Links e imagens podem mudar após a execução de JavaScript no navegador. A medição HTTP inclui DNS, conexão, resposta e redirecionamentos, enquanto as métricas do Lighthouse descrevem uma execução de laboratório. Consulte a [metodologia](docs/metodologia.md) e o [modelo de ameaças](SECURITY.md).

## Desenvolvimento

```fish
uv run --locked pytest
uv run --locked ruff check .
uv run --locked mypy
npm --prefix frontend run check
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
uv export --locked --no-dev --no-hashes --no-emit-project -o /tmp/sitelab-requirements.txt
uv run --locked pip-audit --disable-pip --no-deps -r /tmp/sitelab-requirements.txt
env CHROMIUM_BIN=/usr/bin/chromium E2E_SCREENSHOTS=1 npm --prefix frontend run e2e
```

Os testes E2E usam uma API local separada em 127.0.0.1:8766, armazenamento temporário e transporte de fixtures. `CHROMIUM_BIN` permite selecionar o Chromium do CachyOS. Quando omitido, o Playwright usa o navegador instalado por `npm --prefix frontend exec -- playwright install chromium`. `E2E_SCREENSHOTS=1` gera capturas fictícias em `docs/screenshots`. O navegador precisa permitir seu sandbox e o ambiente precisa permitir conexões locais.

O histórico usa `$XDG_DATA_HOME/sitelab/history.sqlite3`, com padrão em `~/.local/share/sitelab/`. Use **Histórico** para excluir registros. O SiteLab é uma aplicação local de usuário único. Veja [Contribuição](CONTRIBUTING.md) e [Licença MIT](LICENSE).

Os orçamentos da V3 são configuráveis por `SITELAB_PROJECT_RESULT_BUDGET_BYTES` (100 MiB por padrão para o conjunto de resultados de projetos) e `SITELAB_DATABASE_BUDGET_BYTES` (256 MiB para o SQLite). Veja os limites, os testes e a recuperação no [relatório da V3](docs/AUDIT-V3.md).

## Demonstração

As imagens mostram a interface real com a página fictícia `atelier.example`.

| Desktop | Tablet e celular |
| --- | --- |
| [1920×1080](docs/screenshots/sitelab-1920x1080.png) | [768×1024](docs/screenshots/sitelab-768x1024.png) |
| [1440×900](docs/screenshots/sitelab-1440x900.png) | [375×812](docs/screenshots/sitelab-375x812.png) |

![Bancada SiteLab com uma inspeção fictícia, dados HTTP e descobertas filtráveis](docs/screenshots/sitelab-1440x900.png)

O [relatório de validação](docs/validacao-v2.md) registra os testes, o tamanho do build e a medição local de memória. Para recriar o ZIP de fontes, execute `uv run --locked python scripts/package.py`.

## Desenvolvimento da V2

O pacote atual usa `0.3.0.dev0` no Python e `0.3.0-dev.0` no npm e na interface. Em **Clientes**, abra um negócio para consultar projetos vinculados e as respectivas auditorias. O arquivamento retira o cliente da lista padrão. A exclusão exige confirmação e desvincula os projetos, preservando suas sessões. Em **Relatórios**, salve e carregue um rascunho por auditoria e finalidade.

Para reproduzir o [benchmark do crawler](docs/benchmarks-v2.md), use `uv run --locked python scripts/measure_crawl.py`. Para criar o ZIP local por lista de inclusão, use `uv run --locked python scripts/package.py`.

O botão **Exportar projeto** baixa um snapshot JSON do projeto, sessões com evidências, plano e relatórios salvos. Em **Relatórios**, **Arquivar versão** guarda o documento gerado enquanto o rascunho continua editável. No plano, o checklist acompanha o trabalho manual. A verificação técnica continua exigindo uma sessão posterior com evidência compatível.
