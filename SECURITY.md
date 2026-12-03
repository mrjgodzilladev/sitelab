# Segurança e modelo de ameaças

O SiteLab v0.1.0 é um aplicativo local de usuário único. Use o servidor integrado em 127.0.0.1 e execute com seu usuário sem privilégios. Reverse proxies, publicação em rede e hospedagem pública ficam fora do modelo atual.

| Fronteira | Controle |
| --- | --- |
| Sites maliciosos contra a API local | Host e Origin exatos, token aleatório por inicialização em cabeçalho personalizado, validação de origem em mutações, Fetch Metadata e CORS ausente. |
| DNS, destino e redirecionamento | Somente HTTP(S) em portas 80 e 443. Cada destino é resolvido novamente por salto e todo o conjunto de IPs deve ser público. A conexão usa o IP numérico validado e mantém o host HTTP, o SNI DNS e a cadeia de confiança TLS. |
| Conteúdo recebido | HTTP/1.1 direto, sem proxies de ambiente, credenciais ou cookies enviados. Limites de redirecionamento, tempo, cabeçalhos e corpo comprimido e expandido. O parser em processo filho tem limites de CPU, memória virtual e tempo. |
| Dados locais | SQLite com transações e até 60 auditorias. Queries de URLs, HTML completo, valores de cookies e cabeçalhos sensíveis brutos ficam fora do histórico. Textos observados podem conter dados que a página expôs. |
| UI e exportação | Vue interpola dados como texto. HTML exportado escapa valores e inclui CSP que bloqueia scripts e cargas remotas. Markdown mantém valores externos em blocos literais. |

O sistema operacional, seu DNS, suas rotas e suas autoridades certificadoras fazem parte da base de confiança. A classificação por IP não detecta redirecionamento de tráfego pelo sistema ou serviços internos expostos em endereços públicos. Processos locais com acesso à sua conta podem consultar o token e o arquivo SQLite. Exclusão no aplicativo remove registros do histórico ativo e não é apagamento forense de backups ou do disco.

O Lighthouse é importado localmente. O aplicativo não inicia um navegador para visitar URLs auditadas. O Playwright visita a interface e fixtures locais em testes.

Para relatar um problema, use um canal privado do mantenedor ou o formulário privado de segurança quando disponível no repositório de publicação. Inclua versão, ambiente e condições observadas. Remova URLs privadas, tokens e conteúdo pessoal.

- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
