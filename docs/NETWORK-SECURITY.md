# Segurança de rede da V3

| Caminho | Fronteira |
| --- | --- |
| Inspeção HTTP, referências opcionais e crawler | HTTP(S) em 80/443, URL normalizada na entrada e antes do transporte, resolução de todos os A/AAAA, rejeição de endereços especiais, inclusive IPv4 mapeado em IPv6, e conexão numérica com IP aprovado. |
| Redirecionamentos | Cada salto normaliza e resolve o destino, com teto de requisições e prazo total. Em projetos, cada salto também passa pela origem, caminho e robots. Dois cabeçalhos Location tornam a resposta inconclusiva. |
| TLS e credenciais | Host original e validação TLS com SNI. O socket direto ignora proxies do ambiente. A lista fixa de cabeçalhos não inclui autorização, cookies ou referer. |
| Corpo HTTP | Limites de cabeçalho, bytes recebidos e gzip expandido, mais prazo. Mais de um valor de Content-Encoding é rejeitado. |
| Inventário de imagens, folhas de estilo e scripts | Inspeção das referências no HTML. Sem execução ou coleta desses sub-recursos. |
| Browser Lab e Lighthouse executável | Bloqueados pela API. Lighthouse importado é leitura de JSON limitada e não abre conexões. |

O teste com `scripts/verify_http_namespace.py` passou no CachyOS com fixture, certificado descartável e DNS em namespace privado. Verificou conexão real, Host, SNI e recusa de resolução posterior. O Pytest cobre DNS misto, IPs especiais, verificação do certificado, descompressão e fechamento no cancelamento. A prova integrada é IPv4 e o restante da cobertura de classificação de IP usa fixtures.

Chromium dos E2E roda com sandbox habilitado contra a aplicação local fictícia. Isso verifica a interface. Para auditoria dinâmica, ainda falta provar contenção de rede e arquivos para o processo externo, perfis descartáveis, limites de recursos, limpeza e bloqueio de origens internas, inclusive via WebSockets e sub-recursos. Um namespace privado suporta a prova de HTTP. Para navegação externa, seria preciso acesso exclusivamente por uma saída controlada com política equivalente para cada conexão. Interceptação Playwright por si só não oferece essa fronteira.

A política confia no DNS, nas rotas e na lista de certificados do sistema. Serviços internos publicados em IPs públicos exigem controle da infraestrutura de execução. O [modelo de ameaças](../SECURITY.md) cobre a API local e os riscos de compartilhamento de dados.
