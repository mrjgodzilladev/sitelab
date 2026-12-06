"""Coordinate bounded acquisition and static parsing independently of the API."""

import asyncio
import json
import logging
import sys
from pathlib import Path
from urllib.parse import urljoin

from .analyzers import APPROVED, ISSUE, REVIEW, UNCHECKED
from .crawler import crawl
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
            self.run(audit["id"], url, audit["demo"], links, improved, audit["scope"])
        )

    async def run(self, audit_id, url, demo, links, improved, scope):
        try:
            self.storage.update(audit_id, ACTIVE[1])
            target = normalize(url)
            self.storage.update(audit_id, ACTIVE[2])
            if scope:
                await self.run_project(audit_id, scope)
                return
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

    async def run_project(self, audit_id, scope):
        def progress(pages, queued):
            self.storage.progress(audit_id, pages=pages, queued=queued)

        async def inspect(doc):
            self.storage.update(audit_id, ACTIVE[3])
            result = await parse(doc)
            self.storage.update(audit_id, ACTIVE[2])
            return result

        progress(0, 1)
        pages, limits, duplicates = await crawl(
            scope, self.transport, inspect, progress
        )
        progress(len(pages), 0)
        self.storage.update(audit_id, ACTIVE[4])
        root = pages[0]["result"] if pages else None
        result = {
            "metadata": root["metadata"]
            if root
            else {
                "final_url": scope["url"],
                "status": None,
                "content_type": "",
                "wire_bytes": None,
                "body_bytes": None,
                "elapsed_ms": None,
                "redirects": [],
            },
            "findings": root["findings"] if root else [],
            "resources": root["resources"] if root else [],
            "pages": pages,
            "limits": limits,
            "duplicate_groups": duplicates,
            "configuration": {
                "static_version": 2,
                "scope": scope["url"],
                "max_pages": scope["max_pages"],
                "max_depth": scope["max_depth"],
            },
        }
        # Keep serialization, API responses and history bounded even with dense pages.
        while len(json.dumps(result, ensure_ascii=False).encode()) > 4 * 1024**2:
            result["pages"].pop()
            if "Orçamento de armazenamento da sessão atingido" not in limits:
                limits.append("Orçamento de armazenamento da sessão atingido")
        if not self.storage.save_project_result(
            audit_id, "Concluído parcialmente" if limits else "Concluído", result
        ):
            self.storage.update(
                audit_id, "Falhou", error="O resultado excedeu o orçamento de armazenamento."
            )

    def busy(self):
        return self.task is not None and not self.task.done()

    async def cancel(self):
        task = self.task
        if task is not None and not task.done():
            audit_id = self.active_id
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            if self.storage.get(audit_id)["status"] in ACTIVE:
                self.storage.update(audit_id, "Cancelado")
