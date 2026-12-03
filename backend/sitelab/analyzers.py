"""Static checks on the received document. No browser or subresource execution."""

import json
from dataclasses import asdict, dataclass
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .fetcher import Document
from .security import normalize

APPROVED = "Aprovado"
ISSUE = "Problema observado"
REVIEW = "Requer revisão"
UNCHECKED = "Não verificado"
NA = "Não aplicável"


@dataclass
class Finding:
    rule: str
    category: str
    state: str
    title: str
    evidence: str
    recommendation: str
    client: str
    resource: str = "documento"
    limitation: str = "Verificação estática do documento HTTP recebido."

    def to_dict(self):
        return {
            **asdict(self),
            "severity": "média"
            if self.state == ISSUE
            else "baixa"
            if self.state == REVIEW
            else "informativa",
            "explanation": self.client,
        }


def display_url(url):
    """Remove queries and fragments from collected evidence."""
    return url.split("?", 1)[0].split("#", 1)[0]


def analyze(doc: Document) -> dict:
    findings = []

    def add(
        rule,
        category,
        state,
        title,
        evidence,
        recommendation,
        client,
        resource="documento",
        limitation="Verificação estática do documento HTTP recebido.",
    ):
        findings.append(
            Finding(
                rule,
                category,
                state,
                title,
                str(evidence)[:600],
                recommendation,
                client,
                resource,
                limitation,
            ).to_dict()
        )

    add(
        "http.status",
        "HTTP",
        APPROVED if 200 <= doc.status < 300 else REVIEW,
        "Resposta HTTP",
        str(doc.status),
        "Confira o status e o conteúdo devolvido para esta página.",
        "O código da resposta indica como o servidor atendeu à solicitação.",
    )
    secure = urlsplit(doc.url).scheme == "https"
    add(
        "http.https",
        "Segurança",
        APPROVED if secure else ISSUE,
        "Transporte HTTPS",
        urlsplit(doc.url).scheme.upper(),
        "Sirva a página em HTTPS.",
        "HTTPS protege os dados em trânsito.",
    )
    headers = {
        "content-security-policy": (
            "Política de conteúdo",
            "Revise uma política CSP adequada à página.",
        ),
        "strict-transport-security": (
            "HSTS",
            "Considere HSTS após verificar que o domínio funciona em HTTPS.",
        ),
        "x-content-type-options": (
            "Tipo de conteúdo",
            "Considere X-Content-Type-Options: nosniff.",
        ),
        "referrer-policy": (
            "Política de referência",
            "Revise a divulgação de URLs por meio do Referer.",
        ),
        "permissions-policy": (
            "Política de permissões",
            "Restrinja as capacidades de navegador desnecessárias.",
        ),
    }
    for key, (title, recommendation) in headers.items():
        found = bool(doc.header(key).strip())
        add(
            f"http.{key}",
            "Segurança",
            NA
            if key == "strict-transport-security" and not secure
            else APPROVED
            if found
            else REVIEW,
            title,
            f"{key} {'presente' if found else 'ausente'}",
            recommendation,
            "A configuração depende dos recursos e do contexto da página.",
            limitation="Presença do cabeçalho. A eficácia da política requer revisão.",
        )
    frame = bool(doc.header("x-frame-options")) or any(
        directive.strip().split()[:1] == ["frame-ancestors"]
        and len(directive.split()) > 1
        for directive in doc.header("content-security-policy").lower().split(";")
    )
    add(
        "http.framing",
        "Segurança",
        APPROVED if frame else REVIEW,
        "Incorporação em frames",
        "Diretiva identificada" if frame else "Diretiva não identificada",
        "Revise frame-ancestors ou X-Frame-Options.",
        "A política controla onde a página pode ser incorporada.",
    )
    cookies = [value for key, value in doc.headers if key == "set-cookie"]
    if cookies:
        attributes = [
            {part.strip().split("=", 1)[0].lower() for part in value.split(";")[1:]}
            for value in cookies
        ]
        summary = ", ".join(
            f"{attr} em {sum(attr.lower() in item for item in attributes)}/{len(cookies)}"
            for attr in ("Secure", "HttpOnly", "SameSite")
        )
        add(
            "http.cookies",
            "Segurança",
            REVIEW,
            "Atributos de cookies",
            summary,
            "Revise cada atributo de acordo com a finalidade do cookie.",
            "A configuração depende do uso de cada cookie.",
        )

    content_type = doc.header("content-type").split(";", 1)[0].strip().lower()
    metadata = {
        "final_url": display_url(doc.url),
        "status": doc.status,
        "content_type": content_type[:120],
        "wire_bytes": doc.wire_bytes,
        "body_bytes": len(doc.body),
        "elapsed_ms": doc.elapsed_ms,
        "redirects": [[status, display_url(url)] for status, url in doc.redirects],
    }
    resources = []
    if content_type not in {"text/html", "application/xhtml+xml"} or not doc.body:
        for category in ("SEO", "Acessibilidade", "Recursos"):
            add(
                "html.unavailable",
                category,
                UNCHECKED,
                "Documento HTML indisponível",
                content_type or "Content-Type ausente",
                "Confira a resposta da URL.",
                "Esta resposta não ofereceu HTML para as verificações estáticas.",
            )
        return {
            "metadata": metadata,
            "findings": findings,
            "resources": resources,
            "partial": True,
        }

    soup = BeautifulSoup(doc.body, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    lang = str(soup.html.get("lang", "")).strip() if soup.html else ""
    add(
        "seo.title",
        "SEO",
        APPROVED if title else ISSUE,
        "Título da página",
        title or "Título vazio ou ausente",
        "Escreva um título que descreva a página.",
        "O título identifica a página nas abas e nas buscas.",
    )
    add(
        "a11y.lang",
        "Acessibilidade",
        APPROVED if lang else ISSUE,
        "Idioma declarado",
        lang or "html[lang] ausente",
        "Declare o idioma principal no atributo lang.",
        "A declaração orienta a pronúncia de leitores de tela.",
    )
    meta = {
        str(tag.get("name", tag.get("property", ""))).lower(): str(
            tag.get("content", "")
        )
        for tag in soup.find_all("meta")
    }
    canonical = soup.find("link", rel="canonical")
    for key, label, value in (
        ("description", "Descrição", meta.get("description", "")),
        (
            "canonical",
            "URL canônica",
            str(canonical.get("href", "")) if canonical else "",
        ),
        ("robots", "Diretivas de indexação", meta.get("robots", "")),
        ("viewport", "Viewport", meta.get("viewport", "")),
        (
            "opengraph",
            "Open Graph",
            ", ".join(sorted(k for k in meta if k.startswith("og:"))[:20]),
        ),
        ("x-robots-tag", "Diretivas HTTP de indexação", doc.header("x-robots-tag")),
    ):
        add(
            f"seo.{key}",
            "SEO",
            REVIEW if value or key in {"description", "viewport"} else NA,
            label,
            display_url(value) if key == "canonical" else value or "Não encontrado",
            "Confirme a configuração conforme a finalidade da página.",
            "Este dado ajuda a interpretar como a página se apresenta ou é interpretada.",
        )
    headings = [
        int(tag.name[1]) for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])
    ]
    skip = any(level > prior + 1 for prior, level in zip([0, *headings], headings))
    add(
        "a11y.headings",
        "Acessibilidade",
        REVIEW if skip or not headings else APPROVED,
        "Hierarquia de títulos",
        " → ".join(f"H{n}" for n in headings[:30]) or "Sem títulos",
        "Revise a ordem dos títulos conforme a estrutura do conteúdo.",
        "Títulos bem organizados facilitam a navegação pelo conteúdo.",
    )
    blocks = soup.find_all("script", type="application/ld+json")
    errors = 0
    for item in blocks[:50]:
        try:
            json.loads(
                item.get_text(),
                parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
            )
        except (ValueError, RecursionError):
            errors += 1
    add(
        "seo.jsonld",
        "SEO",
        ISSUE
        if errors
        else (REVIEW if len(blocks) > 50 else APPROVED)
        if blocks
        else NA,
        "Sintaxe JSON-LD",
        f"{len(blocks)} blocos encontrados, {errors} erros nos primeiros 50",
        "Valide a sintaxe JSON e revise o vocabulário e contexto.",
        "Dados estruturados descrevem partes da página para serviços que os interpretam.",
    )
    for rule, tag, issues, recommendation, client in (
        (
            "alt",
            "img",
            [t for t in soup.find_all("img") if not t.has_attr("alt")],
            "Inclua alt descritivo em imagens informativas e alt vazio nas decorativas.",
            "Uma descrição textual ajuda quem não enxerga a imagem.",
        ),
        (
            "fields",
            "campo",
            [
                t
                for t in soup.find_all(["input", "textarea", "select"])
                if str(t.get("type", "")).lower()
                not in {"hidden", "submit", "button", "reset", "image"}
                and not named(t, soup, labels=True)
            ],
            "Associe um rótulo persistente a cada campo.",
            "Rótulos indicam o que deve ser preenchido.",
        ),
        (
            "controls",
            "controle",
            [
                t
                for t in soup.find_all(["a", "button"])
                if (t.name != "a" or t.has_attr("href")) and not named(t, soup)
            ],
            "Dê um nome perceptível ao link ou botão.",
            "Nomes ajudam a entender para onde um link leva ou o que um botão faz.",
        ),
    ):
        add(
            f"a11y.{rule}",
            "Acessibilidade",
            REVIEW if issues and rule != "alt" else ISSUE if issues else APPROVED,
            {
                "alt": "Texto alternativo",
                "fields": "Rótulos de campos",
                "controls": "Nomes de links e botões",
            }[rule],
            f"{len(issues)} elemento(s) sinalizado(s)",
            recommendation,
            client,
        )
        for index, item in enumerate(issues[:12], 1):
            locator = (
                f"{item.name}#{item['id']}"
                if item.get("id")
                else f"{item.name}[{index}]"
            )
            add(
                f"a11y.{rule}.element",
                "Acessibilidade",
                ISSUE if rule == "alt" else REVIEW,
                f"Revisar {tag}",
                locator,
                recommendation,
                client,
                locator[:150],
            )

    base_tag = soup.find("base", href=True)
    base = doc.url
    if base_tag:
        try:
            base = normalize(urljoin(doc.url, base_tag["href"]))
        except ValueError:
            # An invalid base leaves the document URL as the reference point.
            pass
    origin = urlsplit(doc.url)[:2]
    seen = set()
    for tag in soup.find_all(
        ["a", "img", "script", "link", "source", "iframe", "video", "audio"]
    ):
        attr = "href" if tag.name in {"a", "link"} else "src"
        value = str(tag.get(attr, "")).strip()
        if not value or value.startswith("#"):
            continue
        try:
            actual = normalize(urljoin(base, value))
        except ValueError:
            continue
        rel = tag.get("rel", [])
        kind = (
            "Link"
            if tag.name == "a"
            else "Imagem"
            if tag.name == "img"
            else "Script"
            if tag.name == "script"
            else "Estilo"
            if "stylesheet" in rel
            else "Fonte"
            if tag.get("as") == "font"
            else "Sitemap"
            if "sitemap" in rel
            else "Referência"
        )
        safe = display_url(actual)
        key = (kind, safe)
        if key not in seen:
            seen.add(key)
            resources.append(
                {
                    "url": safe,
                    "kind": kind,
                    "same_origin": urlsplit(actual)[:2] == origin,
                    "has_query": bool(urlsplit(actual).query),
                    "state": UNCHECKED,
                }
            )
        if len(resources) >= 200:
            break
    add(
        "resources.inventory",
        "Recursos",
        UNCHECKED,
        "Inventário de referências",
        f"{len(resources)} até o limite de 200",
        "Verifique os destinos relevantes em uma revisão de navegação.",
        "A lista identifica referências no documento. O status dos destinos requer verificação.",
    )
    return {
        "metadata": metadata,
        "findings": findings,
        "resources": resources,
        "partial": not 200 <= doc.status < 300,
    }


def named(tag, soup, labels=False):
    if str(tag.get("aria-label", "")).strip():
        return True
    for reference in str(tag.get("aria-labelledby", "")).split():
        node = soup.find(id=reference)
        if node and node.get_text(" ", strip=True):
            return True
    if labels:
        parent = tag.find_parent("label")
        label = soup.find("label", attrs={"for": tag["id"]}) if tag.get("id") else None
        return bool(
            (parent and parent.get_text(" ", strip=True))
            or (label and label.get_text(" ", strip=True))
        )
    return bool(
        tag.get_text(" ", strip=True)
        or str(tag.get("title", "")).strip()
        or any(str(image.get("alt", "")).strip() for image in tag.find_all("img"))
    )
