# Metodologia de auditoria

O motor estático avalia a resposta HTTP recebida e o HTML antes da execução de JavaScript. Resultados incluem ID e versão da regra, estado, categoria, gravidade, origem, evidência, confiança quando disponível, recomendação e limitação. Para inspeções antigas com campos opcionais ausentes, a interface exibe apenas os dados disponíveis.

- **Problema observado** indica que uma condição da regra foi encontrada no material recebido.
- **Requer revisão** identifica contexto ou inferência que exige confirmação adicional.
- **Aprovado** indica evidência positiva para aquela regra, naquela cobertura.
- **Não verificado** e **Não aplicável** informam limites de execução ou de escopo.
- **Inconclusivo** na evolução inclui observações ausentes, duplicadas, ambíguas ou de metodologia incompatível.

O crawler informa os limites atingidos, a URL e o status das páginas observadas. As comparações exigem correspondência por regra, versão, página, destino e identidade de elemento quando aplicável. A V3 sinaliza versões explícitas de metodologia estática diferentes como inconclusivas. Auditorias históricas sem esse campo continuam usando a comparação por versão da regra e identidade. Um resultado diferente após correção é uma confirmação na sessão observada. A durabilidade depende de verificações posteriores.

SiteLab não calcula pontuação agregada própria de SEO, segurança ou conformidade WCAG. Pontuações Lighthouse são categorias de laboratório importadas, de 0 a 100 a partir do valor original de 0 a 1. Os deltas exigem configuração, ambiente, versão, URLs e unidade compatíveis. Contraste real, foco, navegação, estados dinâmicos e tecnologia assistiva exigem avaliação complementar. As regras HTTP são verificações estáticas de configuração.

A interface exibe evidência e HTML estrutural como texto. URLs de evidência descartam query, fragmento e credenciais embutidas. Títulos, caminhos, notas e outros textos observados podem conter informações publicadas pela origem e requerem revisão ao compartilhar. Versões já arquivadas são imutáveis.
