# Comparativo V2 e V3

V2 reconstruída a partir de `ee2fe352d1762d255a53a9c8098d50363644e042`. V3 medida no mesmo CachyOS, Python 3.13.18, SQLite 3.54.1, Node 26.13.1 e Vite 8.4.1. Os cenários de coleta usam `scripts/measure_crawl.py`, transporte determinístico, cadência de 1 s, parser real separado e SQLite temporário. O motor e o navegador foram exercitados separadamente.

## Motor estático

| Fixture | Tempo V2 / V3 final (s) | CPU motor V2 / V3 (s) | CPU parser V2 / V3 (s) | Pico RSS motor V2 / V3 (KiB) | Pico PSS motor V2 / V3 (KiB) | SQLite ao fim V2 / V3 (bytes) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 3,193 / 3,239 | 0,056 / 0,051 | 0,583 / 0,611 | 46.892 / 46.960 | 34.150 / 31.368 | 139.264 / 139.264 |
| 25 | 25,255 / 25,223 | 0,463 / 0,399 | 5,215 / 4,913 | 49.724 / 50.176 | 36.939 / 35.461 | 569.344 / 569.344 |
| 100 | 100,306 / 100,297 | 1,657 / 1,621 | 19,969 / 19,438 | 58.204 / 60.264 | 41.468 / 52.270 | 2.244.608 / 2.244.608 |

A V3 final repetiu um cenário com 25 páginas disponíveis e teto 3, concluído parcialmente em 3,221 s, e cancelou uma resposta lenta em 1,226 s desde o início da sessão. Em todos os cenários, os filhos tinham terminado ao final. O cenário de 100 páginas na V3 final mostrou PSS de 52.270 KiB, maior que na execução V2 de 41.468 KiB. PSS depende das páginas compartilhadas entre processos. As séries se sobrepuseram e os valores têm variação de concorrência do host. O pico de RSS no cenário de 100 cresceu 3,5%. Um único par de execuções não permite atribuir a diferença a uma mudança específica.

## Série prolongada

As duas séries processaram 753 páginas de fixtures completas cada, mais três páginas do ensaio de teto e quatro cancelamentos. Comando executado em cada checkout:

```fish
.venv/bin/python scripts/measure_crawl.py --interleave 3 25 100 25 25 100 25 25 100 25 25 100 25 25 100 25
```

| Medida | V2 | V3 durante implementação |
| --- | ---: | ---: |
| Pico RSS do motor | 61.984 KiB | 62.232 KiB |
| Pico PSS amostrado do motor | 48.716 KiB | 49.131 KiB |
| SQLite final | 12.918.784 bytes | 12.918.784 bytes |
| WAL observado | 0 bytes | 0 bytes |
| Máximo de processos filhos após cada execução | 0 | 0 |
| Duração dos ensaios de cancelamento | 1,225–1,251 s | 1,226–1,250 s |

A série V3 foi iniciada durante a V3, antes dos últimos ajustes de persistência, comparação, Explorer e interface. A versão final foi medida novamente em 3, 25 e 100 páginas. A referência histórica de 61,86 MiB RSS e 54,06 MiB PSS vem de outra repetição no CachyOS e não foi usada para calcular deltas deste ensaio. O motor medido não inclui ASGI nem Chromium. A série usa páginas pequenas e não mede saturação por documentos densos, rede pública ou responsividade simultânea sob carga de navegação.

## ASGI e frontend

Três inicializações por versão. Subprocesso Uvicorn com fixture e banco temporário, porta loopback reservada e medição até a primeira resposta de `/api/session`, consultada a cada 10 ms até iniciar. Para cada inicialização, amostragem de CPU em 2 s ociosos, seguida de 100 requisições locais sequenciais. Medianas de três execuções:

| Medida | V2 | V3 |
| --- | ---: | ---: |
| Início até primeira resposta | 306,35 ms | 296,77 ms |
| Latência HTTP local p50 | 0,489 ms | 0,477 ms |
| Latência HTTP local p95 | 0,689 ms | 0,693 ms |
| CPU ociosa em 2 s | 0 ms | 0 ms |
| CPU ativa em 100 requisições | 50 ms | 50 ms |
| HTML, CSS e JS de entrada gzip (Vite) | 43,53 kB | 43,67 kB |
| Frontend com dois módulos sob demanda gzip (Vite) | 53,66 kB | 53,80 kB |

A CPU ociosa ficou abaixo da granularidade de 10 ms na maioria das amostras. Os tamanhos de frontend são os valores arredondados do build somados por arquivo. Os cenários Playwright da V3 com Chromium sandboxado exercitaram desktop e mobile, reflow, foco, contraste e fluxos do workspace. Não houve benchmark de auditoria renderizada externa, nem execução local de Lighthouse.
