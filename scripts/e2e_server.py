"""Test entry point using canned documents and a cancellable fixture transport."""

import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sitelab.demo import sample  # noqa: E402
from sitelab.fetcher import Document  # noqa: E402
from sitelab.main import create_app  # noqa: E402


fixture_revision = 0


async def transport(url):
    global fixture_revision
    if url.startswith("https://studio.example/"):
        path = url.removeprefix("https://studio.example")
        if path == "/robots.txt":
            return Document(url, 404, [], b"", 0)
        if path == "/":
            fixture_revision += 1
            lang = " lang=pt" if fixture_revision == 1 else ""
            body = f'<html{lang}><title>Ateliê Horizonte</title><main><h1>Ateliê Horizonte</h1><a href="/portfolio">Portfólio</a><a href="/arquivo">Arquivo</a></main></html>'
        elif path == "/portfolio":
            alt = ' alt="Fachada"' if fixture_revision > 1 else ""
            body = f'<html lang=pt><title>Portfólio</title><main><h1>Portfólio</h1><img src="/fachada.webp"{alt}></main></html>'
        elif path == "/arquivo":
            return Document(url, 404, [], b"", 0)
        else:
            raise ValueError("Destino ausente nas fixtures locais.")
        return Document(
            url, 200, [("content-type", "text/html")], body.encode(), len(body)
        )

    if url == "https://cancel.example/":
        await asyncio.sleep(60)
    if url != "https://fixture.example/":
        raise ValueError("Destino ausente nas fixtures locais.")
    return await sample(url)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="sitelab-e2e-") as tmp:
        uvicorn.run(
            create_app(Path(tmp) / "history.sqlite3", port=8766, transport=transport),
            host="127.0.0.1",
            port=8766,
            proxy_headers=False,
            access_log=False,
        )
