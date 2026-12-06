# Capacidade observada do crawler

Ambiente CachyOS, Linux, Python 3.13.18, 16 CPUs lógicas disponíveis. Execute `.venv/bin/python scripts/measure_crawl.py` da raiz. O script usa SQLite temporário, transporte determinístico em memória, cadência de produção de um segundo, o parser real em subprocesso e amostragem a cada 25 ms. O processo principal executa o motor diretamente. As medições de RSS dele excluem o servidor ASGI e o navegador. A fixture inclui um link duplicado na entrada. Uma execução por tamanho, com repetição posterior de três páginas no mesmo processo e banco.

| Fixture | Páginas | Tempo (s) | Tempo/página (s) | CPU motor/parser (s) | RSS motor antes/pico/depois (KiB) | RSS parser pico (KiB) | SQLite antes/depois (bytes) |
| --- | ---: | ---: | ---: | --- | --- | ---: | --- |
| 3 | 3 | 3,126 | 1,042 | 0,045 / 0,348 | 45.768 / 46.208 / 46.208 | 31.772 | 53.248 / 110.592 |
| 25 | 25 | 25,175 | 1,007 | 0,334 / 2,792 | 46.444 / 49.132 / 49.132 | 31.540 | 110.592 / 516.096 |
| 100 | 100 | 100,282 | 1,003 | 1,335 / 12,785 | 49.616 / 58.488 / 58.488 | 32.036 | 516.096 / 2.064.384 |
| 3, repetição | 3 | 3,203 | 1,068 | 0,043 / 0,566 | 60.160 / 60.160 / 60.160 | 31.788 | 2.064.384 / 2.125.824 |
| 25, limite 3 | 3 | 3,202 | 1,067 | 0,043 / 0,574 | 60.160 / 60.160 / 60.160 | 31.692 | 2.125.824 / 2.199.552 |
| Resposta lenta, cancelamento | 0 | 1,246 | — | 0,015 / 0 | 60.160 / 60.160 / 60.160 | 0 | 2.199.552 / 2.199.552 |

O arquivo WAL permaneceu ausente, com 0 bytes, no modo de journal atual. O RSS dos filhos foi 0 antes e depois de cada execução. A coleta limitada foi registrada como parcial, e a resposta lenta foi cancelada enquanto ainda aguardava a página. Os testes de integração também cobrem HTTP 404, redirecionamento fora do escopo e bloqueio robots.

A amostra não cobre rede externa, páginas grandes, cancelamento durante carga pesada do parser ou séries repetidas de 25 e 100 páginas. Os picos independentes de RSS não representam pico simultâneo. A cobertura disponível sustenta manter o teto de 100, com margem operacional condicionada à latência e ao orçamento de tempo. A capacidade de 500 páginas segue indisponível.

## Medição independente e série repetida

Baseline independente informado pelo usuário no CachyOS: 100 páginas em 100,291 s, pico de RSS do servidor de 57,45 MiB e processos filhos encerrados. A rodada abaixo foi executada com `.venv/bin/python scripts/measure_crawl.py 25 100 25 100`. O RSS é do processo do motor, sem ASGI. O preparo começou com schema 5 em um banco temporário e a mesma cadência conservadora.

| Execução | Páginas | Tempo / por página (s) | CPU motor / parser (s) | RSS motor antes / pico / depois (KiB) | RSS filho pico (KiB) | SQLite antes / depois (bytes) |
| --- | ---: | --- | --- | --- | ---: | --- |
| 25 inicial | 25 | 25,227 / 1,009 | 0,352 / 4,907 | 46.048 / 49.144 / 49.144 | 31.872 | 61.440 / 458.752 |
| 100 inicial | 100 | 100,285 / 1,003 | 1,368 / 19,319 | 49.736 / 58.724 / 58.724 | 32.100 | 458.752 / 2.007.040 |
| 25 repetição | 25 | 25,224 / 1,009 | 0,335 / 4,840 | 60.240 / 60.304 / 60.304 | 31.836 | 2.007.040 / 2.437.120 |
| 100 repetição | 100 | 100,303 / 1,003 | 1,344 / 19,398 | 60.304 / 61.348 / 61.348 | 31.952 | 2.437.120 / 4.112.384 |

WAL 0 bytes e RSS de filhos zero antes e depois de cada execução. O RSS do motor terminou acima do inicial da série. Quatro execuções não permitem inferir tendência indefinida. O cenário limitado ficou parcial, e o cenário lento cancelou em 1,247 s. A suíte adicional cancelou o subprocesso real durante `communicate()` e confirmou seu término.

## Série prolongada de congelamento

```sh
uv run --locked python scripts/measure_crawl.py --interleave \
  25 25 100 25 25 100 25 25 100 25 25 100 25 25 100
```

Execução no CachyOS, Python 3.13.18. Dez sessões de 25 páginas, cinco de 100, três cancelamentos intercalados, uma sessão parcial e uma sessão lenta final cancelada, no mesmo processo e banco temporário. A coleta preservou a cadência de produção. RSS, filhos e arquivos foram amostrados a cada 25 ms, e PSS via `smaps_rollup` a cada 250 ms, além de antes e depois de cada sessão. O processo principal executa o motor diretamente, sem ASGI. Os máximos de RSS e PSS são amostras independentes e não equivalem a memória simultânea agregada.

| # | Fixture | Páginas | Estado | Tempo s | CPU motor / parser s | RSS motor antes / pico / depois KiB | PSS motor antes / pico / depois KiB | RSS / PSS filhos pico KiB | SQLite depois bytes |
| ---: | ---: | ---: | --- | ---: | --- | --- | --- | --- | ---: |
| 1 | 25 | 25 | Concluído | 25.245 | 0.453 / 5.075 | 46236 / 49228 / 49228 | 38352 / 41244 / 41244 | 31844 / 21226 | 503808 |
| 2 | 25 | 25 | Concluído | 25.231 | 0.449 / 5.031 | 49996 / 50496 / 50496 | 42012 / 42512 / 42512 | 31968 / 21277 | 933888 |
| 3 | 100 | 100 | Concluído | 100.301 | 1.820 / 20.357 | 51004 / 60336 / 60336 | 43020 / 52352 / 52352 | 32044 / 21401 | 2609152 |
| 4 | 100 | 0 | Cancelado | 1.229 | 0.021 / 0.000 | 62112 / 62112 / 54128 | 54128 / 54128 / 46144 | 0 / 0 | 2617344 |
| 5 | 25 | 25 | Concluído | 25.233 | 0.466 / 4.990 | 55636 / 56208 / 56208 | 47652 / 48224 / 48224 | 31972 / 21276 | 3047424 |
| 6 | 25 | 25 | Concluído | 25.233 | 0.472 / 4.968 | 56996 / 56996 / 56996 | 49012 / 49012 / 49012 | 31828 / 21241 | 3477504 |
| 7 | 100 | 100 | Concluído | 100.299 | 1.782 / 19.912 | 56996 / 61480 / 61480 | 49012 / 53496 / 53496 | 32000 / 21371 | 5156864 |
| 8 | 25 | 25 | Concluído | 25.224 | 0.454 / 4.903 | 63164 / 63164 / 56308 | 55180 / 55180 / 48324 | 31808 / 21393 | 5586944 |
| 9 | 25 | 0 | Cancelado | 1.229 | 0.021 / 0.000 | 57520 / 57520 / 57520 | 49536 / 49536 / 49536 | 0 / 0 | 5586944 |
| 10 | 25 | 25 | Concluído | 25.235 | 0.444 / 4.919 | 57520 / 57520 / 57520 | 49536 / 49536 / 49536 | 31972 / 21421 | 6021120 |
| 11 | 100 | 100 | Concluído | 100.300 | 1.794 / 19.941 | 57520 / 61564 / 61564 | 49536 / 53580 / 53580 | 32000 / 21391 | 7696384 |
| 12 | 25 | 25 | Concluído | 25.223 | 0.443 / 4.924 | 63256 / 63256 / 56400 | 55272 / 55272 / 48416 | 31816 / 21399 | 8126464 |
| 13 | 25 | 25 | Concluído | 25.232 | 0.441 / 4.910 | 57612 / 57612 / 57612 | 49628 / 49628 / 49628 | 31908 / 21405 | 8560640 |
| 14 | 25 | 0 | Cancelado | 1.226 | 0.020 / 0.000 | 57612 / 57612 / 57612 | 49628 / 49628 / 49628 | 0 / 0 | 8560640 |
| 15 | 100 | 100 | Concluído | 100.307 | 1.799 / 19.881 | 57612 / 61664 / 61664 | 49628 / 53680 / 53680 | 31992 / 21404 | 10235904 |
| 16 | 25 | 25 | Concluído | 25.230 | 0.444 / 4.996 | 63288 / 63288 / 56432 | 55304 / 55304 / 48448 | 31836 / 21260 | 10670080 |
| 17 | 25 | 25 | Concluído | 25.252 | 0.446 / 5.002 | 57644 / 57644 / 57644 | 49660 / 49660 / 49660 | 31888 / 21271 | 11100160 |
| 18 | 100 | 100 | Concluído | 100.294 | 1.733 / 19.467 | 57644 / 61688 / 61688 | 49660 / 53704 / 53704 | 31976 / 21269 | 12775424 |
| 19 | 25 | 3 | Concluído parcialmente | 3.198 | 0.052 / 0.566 | 63340 / 63340 / 55360 | 55356 / 55356 / 47376 | 31700 / 14440 | 12853248 |
| 20 | 3 | 0 | Cancelado | 1.233 | 0.020 / 0.000 | 56864 / 56864 / 56864 | 48880 / 48880 / 48880 | 0 / 0 | 12853248 |

As sessões completas de 25 páginas duraram entre 25,223 e 25,252 s. As de 100 ficaram entre 100,294 e 100,307 s, sem aumento sistemático do tempo por página. O maior pico do motor foi 63.340 KiB RSS e 55.356 KiB PSS, ambos observados imediatamente antes de uma sessão parcial. Antes da primeira sessão o RSS/PSS era 46.236/38.352 KiB. Depois da última, 56.864/48.880 KiB. O RSS diminuiu de 63.340 para 55.360 KiB após uma das sessões. A diferença entre o início e o fim mostra retenção nesta série, sem evidência para atribuí-la a um vazamento.

O SQLite cresceu de 73.728 para 12.853.248 bytes, com WAL ausente. O orçamento aceitou novas sessões em toda a série. Os testes sintéticos de saturação verificam que a API recusa nova coleta no teto de 250 sessões e ao atingir o limiar de 100 MiB em resultados de projetos, preservando o histórico. O limiar é de admissão e não um limite absoluto do tamanho do arquivo SQLite. Cada cancelamento intercalado foi seguido por uma sessão completa. Houve no máximo um subprocesso amostrado durante as sessões e zero após todas elas. O teste separado durante `communicate()` confirma encerramento quando a análise do parser é cancelada.

O cenário usa HTML pequeno e ficcional. Ele valida estabilidade no perfil e cadência testados. Latência externa, documentos grandes, o custo do servidor ASGI sob carga e capacidade superior a 100 páginas ficaram fora da medição.
