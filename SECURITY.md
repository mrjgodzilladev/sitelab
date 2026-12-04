# Segurança e modelo de ameaças

O SiteLab é um aplicativo local de usuário único. Use o servidor integrado em 127.0.0.1 e execute com seu usuário sem privilégios. Reverse proxies, publicação em rede e hospedagem pública ficam fora do modelo atual.

| Fronteira | Controle |
| --- | --- |
| Sites maliciosos contra a API local | Host e Origin exatos, token aleatório por inicialização em cabeçalho personalizado, validação de origem em mutações, Fetch Metadata e CORS ausente. |
| DNS, destino e redirecionamento | Somente HTTP(S) em portas 80 e 443. Cada destino é resolvido novamente por salto e todo o conjunto de IPs deve ser público. A conexão usa o IP numérico validado e mantém o host HTTP, o SNI DNS e a cadeia de confiança TLS. |
| Conteúdo recebido | HTTP/1.1 direto, sem proxies de ambiente, credenciais ou cookies enviados. Limites de redirecionamento, tempo, cabeçalhos e corpo comprimido e expandido. O parser em processo filho tem limites de CPU, memória virtual e tempo. |
| Dados locais | SQLite com transações, até 60 inspeções avulsas e até 250 sessões de projeto. Queries de URLs, HTML completo, valores de cookies e cabeçalhos sensíveis brutos ficam fora do histórico. Textos observados podem conter dados que a página expôs. |
| UI e exportação | Vue interpola dados como texto. HTML exportado escapa valores e inclui CSP que bloqueia scripts e cargas remotas. Markdown mantém valores externos em blocos literais. |

O sistema operacional, seu DNS, suas rotas e suas autoridades certificadoras fazem parte da base de confiança. A classificação por IP não detecta redirecionamento de tráfego pelo sistema ou serviços internos expostos em endereços públicos. Processos locais com acesso à sua conta podem consultar o token e o arquivo SQLite. Exclusão no aplicativo remove registros do histórico ativo e não é apagamento forense de backups ou do disco.

O Lighthouse é importado localmente. O aplicativo não inicia um navegador para visitar URLs auditadas. O Playwright visita a interface e fixtures locais em testes.

Para relatar um problema, use um canal privado do mantenedor ou o formulário privado de segurança quando disponível no repositório de publicação. Inclua versão, ambiente e condições observadas. Remova URLs privadas, tokens e conteúdo pessoal.

- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

## Fronteiras do workspace V2

Projetos acrescentam uma autorização explícita por origem e prefixo de caminho. Cada salto da coleta do projeto passa pela política de escopo e, para páginas, pela política robots. A consulta de robots ocorre na origem. O crawler pausa a sessão diante de limitação do servidor. A API continua restrita ao loopback e protegida por Host, Origin e token.

O SQLite local conserva o escopo da sessão e um subconjunto dos dados observados. Metadados, caminhos e notas podem conter informação sensível de origem. Exporte e compartilhe apenas após revisão. Relatórios HTML escapam os valores e têm política de conteúdo restritiva. Evidências nas instruções de ação são inseridas como texto literal e identificadas como externas.

O Browser Lab externo e a execução local de Lighthouse seguem condicionados à prova de contenção e à aprovação específica. A validação de interface usa apenas a API temporária e documentos fictícios. As evidências de SL-02 estão delimitadas abaixo. As medições operacionais de SL-03 estão no [benchmark](docs/benchmarks-v2.md).

### Consolidação da fronteira HTTP

O teste de cancelamento passa pela função de resolução real do aplicativo com DNS controlado. A primeira resolução fornece um IP aceito e uma eventual segunda forneceria um endereço reservado. O conector recebe apenas o IP aprovado com `AI_NUMERICHOST`, não há nova consulta e o writer fecha quando a leitura é cancelada. O teste TLS sobre sockets Unix preserva Host e SNI e rejeita a divergência do certificado. A suíte cobre redirecionamento, endereços mistos, limites de transferência e gzip. Esse teste exercita cancelamento com conector controlado e complementa a prova integrada.

### Prova integrada de DNS, TCP e TLS

`.venv/bin/python scripts/verify_http_namespace.py` passou com `unshare` de usuário, montagem e rede. A fixture usa apenas loopback do namespace, com configuração do resolver montada privadamente e certificado descartável. A primeira consulta DNS autorizou o endereço da fixture. O aplicativo chegou ao IP por TCP/TLS com o Host e o SNI esperados. O salto posterior resolveu para endereço reservado e não abriu uma nova conexão com a fixture. O teste de certificado incompatível segue separado no Pytest. Nenhuma configuração de produção permite desabilitar as proteções.

A exportação completa é um snapshot lido em uma transação SQLite e serializado em arquivo temporário com permissões restritivas. O arquivo é removido após a resposta normal. Versões arquivadas guardam a saída já gerada e herdam a política de exclusão da auditoria.

### Escopo do parecer de congelamento

- O teste integrado roda em CachyOS, num namespace Linux descartável de usuário, montagem e rede. A única interface é loopback. DNS e NSS ficam restritos a montagens privadas, e a CA de fixture é aceita apenas no processo de teste. A primeira resposta DNS permitiu o IP numérico escolhido, com TLS real, Host e SNI corretos. A nova resolução após redirecionamento retornou um endereço reservado e foi recusada.
- O teste integrado cobre esse fluxo IPv4 com um resolvedor fictício e uma rota direta. A rejeição de certificado divergente, endereços mistos/IPv6, descompressão e fechamento após cancelamento são testes separados. Os resultados não se estendem a DNS públicos, interferência do sistema operacional, interceptação de rota, autoridades comprometidas, topologias arbitrárias nem isolamento de um navegador.
- O servidor expõe somente a coleta estática e a importação de JSON Lighthouse. O teste de API verifica que rotas de execução estão ausentes e que campos de auditoria renderizada são rejeitados antes de invocar o transporte, mesmo com variáveis de ambiente fictícias de ativação. Nenhum runner de navegação externa faz parte do caminho de produção.
- O usuário precisa revisar relatórios antes de distribuí-los. Conteúdo público coletado pode conter nomes, endereços ou valores publicados pelo próprio site. O ZIP de fontes não inclui o SQLite, relatórios pessoais, dados de runtime ou perfis de navegador.
