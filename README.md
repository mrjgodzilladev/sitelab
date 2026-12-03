# SiteLab

O SiteLab é uma bancada local de inspeção técnica de websites. Digite o endereço de uma página autorizada, acompanhe a coleta e abra as evidências das verificações de SEO, acessibilidade e configuração HTTP. O histórico permite revisar duas inspeções da mesma página e gerar relatórios para desenvolvedores ou clientes.

A demonstração inspeciona o HTML de um ateliê fictício sem acessar a rede. A versão revisada da demonstração inclui texto alternativo na imagem e permite conferir a alteração na comparação.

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

Se precisar dos pacotes Python e uv, `sudo pacman -Syu --needed python uv` atualiza o sistema e instala os pacotes em falta. Execute esse comando apenas se quiser fazer a atualização. Se o Python 3.13 não estiver disponível ao uv, `uv python install 3.13` instala uma cópia isolada no espaço do usuário. O SiteLab usa Python 3.13 em uma `.venv` de projeto e Node 24 ou 26.

Execute estes comandos na raiz do **SiteLab**, onde estão os dois lockfiles.

```fish
uv sync --locked
npm --prefix frontend ci
npm --prefix frontend run build
env PYTHONPATH=backend uv run --locked python -m sitelab.main
```

Abra [127.0.0.1:8765](http://127.0.0.1:8765). Para alterar a porta, acrescente `SITELAB_PORT=8767` ao comando `env` e acesse a mesma porta pelo navegador. A API e o frontend usam a mesma origem. Encerre com Ctrl+C.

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
npm --prefix frontend run check
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend audit --audit-level=high
uv export --locked --no-dev --no-hashes --no-emit-project -o /tmp/sitelab-requirements.txt
uv run --locked pip-audit --disable-pip --no-deps -r /tmp/sitelab-requirements.txt
env CHROMIUM_BIN=/usr/bin/chromium E2E_SCREENSHOTS=1 npm --prefix frontend run e2e
```

Os testes E2E usam uma API local separada em 127.0.0.1:8766, armazenamento temporário e transporte de fixtures. `CHROMIUM_BIN` permite selecionar o Chromium do CachyOS. Quando omitido, o Playwright usa o navegador instalado por `npm --prefix frontend exec -- playwright install chromium`. `E2E_SCREENSHOTS=1` gera capturas fictícias em `docs/screenshots`. O navegador precisa permitir seu sandbox e o ambiente precisa permitir conexões locais.

O histórico usa `$XDG_DATA_HOME/sitelab/history.sqlite3`, com padrão em `~/.local/share/sitelab/`. Use **Histórico** para excluir registros. O MVP é uma aplicação local de usuário único. Veja [Contribuição](CONTRIBUTING.md) e [Licença MIT](LICENSE).

## Demonstração

As imagens mostram a interface real com a página fictícia `atelier.example`.

| Desktop | Tablet e celular |
| --- | --- |
| [1920×1080](docs/screenshots/sitelab-1920x1080.png) | [768×1024](docs/screenshots/sitelab-768x1024.png) |
| [1440×900](docs/screenshots/sitelab-1440x900.png) | [375×812](docs/screenshots/sitelab-375x812.png) |

![Bancada SiteLab com uma inspeção fictícia, dados HTTP e descobertas filtráveis](docs/screenshots/sitelab-1440x900.png)

O [relatório de validação](docs/validacao.md) registra os testes, o tamanho do build e a medição local de memória. Para recriar o ZIP de fontes, execute `uv run --locked python scripts/package.py`.
