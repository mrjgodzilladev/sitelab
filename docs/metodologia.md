# Metodologia das inspeções

A auditoria registra etapas de trabalho reais. Uma execução ocupa a bancada e solicitações concorrentes recebem conflito. A coleta principal segue até cinco redirecionamentos em até 15 segundos, com até 1 MB de corpo transferido e 2 MB de conteúdo expandido. O tamanho transferido se refere à representação HTTP do documento, excluindo cabeçalhos e enquadramento de transporte. A interpretação roda em processo filho Linux com até 256 MiB de memória virtual, quatro segundos de CPU antes do sinal brando e sete segundos de tempo decorrido.

## Regras

| Família | Evidência e estado |
| --- | --- |
| `http.status` e `http.https` | Status observado e esquema efetivo após redirecionamentos. Erros HTTP podem impedir a inspeção da página esperada. |
| `http.content-security-policy`, `http.strict-transport-security`, `http.x-content-type-options`, `http.referrer-policy`, `http.permissions-policy` | Presença dos cabeçalhos. Ausência pede revisão de contexto. HSTS é aplicável a HTTPS. |
| `http.framing`, `http.cookies` | Diretivas de framing identificáveis e contagem dos atributos Secure, HttpOnly e SameSite. A eficácia e o propósito dependem do contexto. |
| `seo.title`, `seo.description`, `seo.canonical`, `seo.robots`, `seo.x-robots-tag`, `seo.viewport`, `seo.opengraph` | Título, declaração e metadados observados. A ferramenta não usa limites de caracteres como fatores obrigatórios de ranqueamento. |
| `seo.jsonld` | Sintaxe JSON dos primeiros 50 blocos. Vocabulário e elegibilidade em serviços de busca requerem revisão própria. |
| `a11y.lang`, `a11y.headings` | Idioma declarado e sequência de níveis. Saltos de título pedem revisão de estrutura. |
| `a11y.alt`, `a11y.fields`, `a11y.controls` | Atributo alt ausente, rótulos e sinais de nome acessível. Alt vazio é uma declaração distinta. São heurísticas do HTML e não calculam a árvore de acessibilidade do navegador. |
| `resources.inventory` | Até 200 URLs HTTP(S) únicas por tipo. Links, imagens, scripts, folhas de estilo, fontes declaradas e outras referências HTML. CSS, srcset e JavaScript ficam fora do inventário. |
| `html.unavailable` | Resultado parcial quando o documento não é HTML ou está vazio. As verificações de HTML ficam sem evidência. |

Os estados são **Aprovado**, **Problema observado**, **Requer revisão**, **Não verificado** e **Não aplicável**. Aprovado descreve o critério estreito da regra. Revisão indica dependência de contexto. Um problema observado corresponde a uma condição diretamente registrada. Execuções com HTML ausente, resposta fora da faixa de sucesso ou falhas em verificações opcionais ficam parciais.

A opção de referências segue somente a origem final, em sequência, com até três segundos por verificação. Respostas 404/410 de links indicam ausência observada naquela coleta. 403, 429 e demais respostas fora de sucesso pedem revisão. A verificação de robots e sitemap consulta os caminhos convencionais e registra o status HTTP. Não interpreta regras ou valida o XML.

A comparação usa regra, categoria e recurso. Elementos sem ID usam índices dos elementos sinalizados, que podem mudar quando a estrutura da página muda. Descobertas sem correspondência ficam entre verificações ausentes. Parâmetros de consulta são removidos dos registros e desabilitam comparação e vínculo de Lighthouse para evitar associação ambígua.

O Lighthouse é uma fonte de laboratório. Os escores e números são os importados. Deltas dependem da versão, ambiente e condições reconhecidas, e descrevem a diferença observada entre execuções. Para dados de campo e uma avaliação humana de acessibilidade, consulte as fontes e revise fluxos reais.

- [Lighthouse](https://developer.chrome.com/docs/lighthouse/)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
