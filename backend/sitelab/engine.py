"""Coordinate bounded acquisition and static parsing independently of the API."""

import asyncio
import json
import logging
import sys
from pathlib import Path
from urllib.parse import urljoin

from .analyzers import APPROVED, ISSUE, REVIEW, UNCHECKED
from .demo import URL, sample
from .fetcher import fetch, request
from .security import normalize
from .storage import ACTIVE


async def parse(doc):
    root = Path(__file__).resolve().parents[1]
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "sitelab.worker",
        cwd=root,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    metadata = {key: value for key, value in vars(doc).items() if key != "body"}
    try:
        async with asyncio.timeout(7):
            output, _ = await proc.communicate(
                json.dumps(metadata).encode() + b"\n" + doc.body
            )
            if proc.returncode:
                raise ValueError(
                    "A análise estática excedeu os limites ou não pôde ser concluída."
                )
        return json.loads(output)
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()


async def verify_references(doc, result, transport):
    links = [
        item
        for item in result["resources"]
        if item["same_origin"] and item["kind"] == "Link" and not item["has_query"]
    ]
    checks = links[:3]
    for path, kind in (("/robots.txt", "Robots"), ("/sitemap.xml", "Sitemap")):
        item = {
            "url": urljoin(doc.url, path),
            "kind": kind,
            "same_origin": True,
            "state": UNCHECKED,
        }
        result["resources"].append(item)
        checks.append(item)
    for item in checks:
        try:
            async with asyncio.timeout(3):
                found = await fetch(item["url"], transport, allowed_origin=doc.url)
            item["http_status"] = found.status
            item["state"] = (
                APPROVED
                if 200 <= found.status < 300
                else ISSUE
                if found.status in {404, 410} and item["kind"] == "Link"
                else REVIEW
            )
        except (TimeoutError, ValueError, OSError):
            item["state"] = UNCHECKED
            result["partial"] = True


class Engine:
    def __init__(self, storage, transport=request):
        self.storage = storage
        self.transport = transport
        self.task = None
        self.active_id = None

    def start(self, audit, url, links, improved):
        self.active_id = audit["id"]
        self.task = asyncio.create_task(
            self.run(audit["id"], url, audit["demo"], links, improved)
        )

    async def run(self, audit_id, url, demo, links, improved):
        try:
            self.storage.update(audit_id, ACTIVE[1])
            target = normalize(url)
            self.storage.update(audit_id, ACTIVE[2])
            doc = (
                await sample(URL, improved)
                if demo
                else await fetch(target, self.transport)
            )
            self.storage.update(audit_id, ACTIVE[3])
            result = await parse(doc)
            if links and not demo:
                await verify_references(doc, result, self.transport)
            result["metadata"]["has_query"] = "?" in url or "?" in doc.url
            if demo:
                result["metadata"]["elapsed_ms"] = None
            result["configuration"] = {
                "static_version": 1,
                "verify_links": links and not demo,
            }
            self.storage.update(
                audit_id,
                "Concluído parcialmente" if result.pop("partial") else "Concluído",
                result,
            )
        except asyncio.CancelledError:
            self.storage.update(audit_id, "Cancelado")
            raise
        except TimeoutError:
            self.storage.update(
                audit_id, "Falhou", error="O tempo limite da auditoria foi atingido."
            )
        except (ValueError, OSError):
            self.storage.update(
                audit_id,
                "Falhou",
                error="Não foi possível coletar ou interpretar a resposta dentro da política do SiteLab.",
            )
        except Exception:
            self.storage.update(
                audit_id, "Falhou", error="Falha inesperada durante a auditoria."
            )
            logging.getLogger(__name__).error(
                "Falha inesperada no processamento da auditoria."
            )

    def busy(self):
        return self.task is not None and not self.task.done()

    async def cancel(self):
        if self.busy():
            task = self.task
            audit_id = self.active_id
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            if self.storage.get(audit_id)["status"] in ACTIVE:
                self.storage.update(audit_id, "Cancelado")
