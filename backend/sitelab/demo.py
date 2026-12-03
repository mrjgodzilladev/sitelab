"""Local fictional sample served only by the explicit demonstration action."""

from .fetcher import Document

URL = "https://atelier.example/"


async def sample(url: str, improved=False):
    alt = ' alt="Fachada do ateliê"' if improved else ""
    body = f"""<!doctype html><html lang="pt-BR"><head>
    <title>Ateliê Horizonte</title><meta name="description" content="Ateliê fictício de arquitetura">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <link rel="canonical" href="/"><link rel="stylesheet" href="/atelier.css">
    </head><body><main><h1>Ateliê Horizonte</h1><img src="/fachada.webp"{alt}>
    <h3>Projetos</h3><a href="/projetos">Projetos recentes</a><a href="https://example.org/">Referências</a>
    <button aria-label="Abrir contato"></button></main></body></html>""".encode()
    return Document(
        url,
        200,
        [
            ("content-type", "text/html; charset=utf-8"),
            ("x-content-type-options", "nosniff"),
            ("referrer-policy", "strict-origin-when-cross-origin"),
        ],
        body,
        len(body),
    )
