"""Test entry point using canned documents and a cancellable fixture transport."""

import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sitelab.demo import sample  # noqa: E402
from sitelab.main import create_app  # noqa: E402


async def transport(url):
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
