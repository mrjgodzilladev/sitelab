"""Same-origin crawl over the existing bounded HTTP transport."""

import asyncio
from collections import defaultdict, deque
from typing import TypedDict
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from .analyzers import ISSUE, display_url
from .fetcher import fetch
from .projects import in_scope


class Page(TypedDict):
    url: str
    depth: int
    parent: str | None
    result: dict | None
    error: str | None


async def crawl(scope, transport, parse, progress):
    seed = scope["url"]
    origin = urljoin(seed, "/")
    pages: list[Page] = []
    limits: set[str] = set()
    queue: deque[tuple[str, int, str | None]] = deque([(seed, 0, None)])
    scheduled = {seed}
    visited = set()
    duplicate: dict[str, list[str]] = defaultdict(list)
    clock = asyncio.get_running_loop()
    deadline = clock.time() + 150
    next_request = clock.time()
    robot_delay = 1
    disallowed = []

    async def paced(url):
        nonlocal next_request
        await asyncio.sleep(max(0, next_request - clock.time()))
        try:
            return await transport(url)
        finally:
            next_request = clock.time() + robot_delay

    robots = RobotFileParser()
    try:
        policy = await fetch(
            urljoin(origin, "robots.txt"), paced, allowed_origin=origin
        )
        if policy.status in {404, 410}:
            robots.parse([])
        elif policy.status == 200:
            lines = policy.body.decode("utf-8-sig").splitlines()
            # Python 3.13 robotparser cannot safely interpret wildcard and end anchors.
            if any(
                any(
                    symbol in line.split("#", 1)[0].partition(":")[2] for symbol in "*$"
                )
                for line in lines
                if line.partition(":")[0].strip().lower() in {"allow", "disallow"}
            ):
                raise ValueError(
                    "Política robots indisponível para interpretação segura."
                )
            # Applying every disallow conservatively also covers repeated groups
            # and rules whose Allow precedence differs across parser versions.
            for line in lines:
                field, _, value = line.split("#", 1)[0].partition(":")
                if field.strip().lower() == "disallow" and value.strip():
                    disallowed.append(value.strip())
                if field.strip().lower() in {"crawl-delay", "request-rate"}:
                    raise ValueError("Política de frequência requer revisão.")
            robots.parse(lines)
        else:
            raise ValueError("Política robots indisponível.")
    except (ValueError, OSError, TimeoutError):
        return pages, ["robots.txt indisponível ou fora da política suportada"], []

    def permitted(url):
        return (
            in_scope(url, seed)
            and robots.can_fetch("SiteLab", url)
            and not any(urlsplit(url).path.startswith(path) for path in disallowed)
        )

    while queue and len(pages) < scope["max_pages"]:
        if clock.time() >= deadline:
            limits.add("Orçamento de tempo atingido")
            break
        url, depth, parent = queue.popleft()
        if url in visited:
            continue
        page: Page = {
            "url": url,
            "depth": depth,
            "parent": parent,
            "result": None,
            "error": None,
        }
        pages.append(page)
        if not permitted(url):
            page["error"] = "Bloqueada pela política robots ou pelo escopo."
            progress(len(pages), len(queue))
            limits.add("Páginas excluídas pela política de coleta")
            continue
        try:
            async with asyncio.timeout(min(12, max(0, deadline - clock.time()))):
                doc = await fetch(url, paced, allowed_origin=origin, permit=permitted)
                if doc.status in {429, 503} or doc.header("retry-after"):
                    page["error"] = (
                        f"Coleta suspensa pelo servidor (HTTP {doc.status})."
                    )
                    limits.add("Coleta suspensa pelo servidor")
                    break
                result = await parse(doc)
                visited.add(doc.url)
        except (ValueError, OSError, TimeoutError):
            page["error"] = "Coleta ou análise indisponível."
            progress(len(pages), len(queue))
            limits.add("Páginas sem evidência suficiente")
            continue
        page["result"] = result
        progress(len(pages), len(queue))
        if result.pop("partial") and (parent is None or doc.status not in {404, 410}):
            limits.add("Páginas com análise parcial")
        if not 200 <= doc.status < 300:
            continue
        if fingerprint := result["metadata"].pop("content_fingerprint", None):
            if doc.url not in duplicate[fingerprint]:
                duplicate[fingerprint].append(doc.url)
        for link in result["resources"]:
            if (
                link["kind"] != "Link"
                or link["has_query"]
                or not in_scope(link["url"], seed)
            ):
                continue
            target = link["url"]
            if target in scheduled or target in visited:
                continue
            if depth >= scope["max_depth"] or len(scheduled) >= scope["max_pages"]:
                limits.add("Limite de profundidade ou páginas atingido")
            else:
                scheduled.add(target)
                queue.append((target, depth + 1, url))
        if result["metadata"].get("resources_truncated"):
            limits.add("Inventário de referências truncado")

    statuses = {
        address: page["result"]["metadata"]["status"]
        for page in pages
        if page["result"]
        for address in (page["url"], page["result"]["metadata"]["final_url"])
    }
    for page in pages:
        if not page["result"]:
            continue
        for link in page["result"]["resources"]:
            status = statuses.get(link["url"])
            if link["kind"] == "Link" and not link["has_query"] and status is not None:
                link["http_status"] = status
                if 200 <= status < 300:
                    link["state"] = "Aprovado"
                if status in {404, 410}:
                    link["state"] = ISSUE
                    page["result"]["findings"].append(
                        {
                            "rule": "links.broken",
                            "version": 1,
                            "category": "Links",
                            "state": ISSUE,
                            "title": "Link interno indisponível",
                            "severity": "média",
                            "url": page["result"]["metadata"]["final_url"],
                            "resource": link["url"],
                            "evidence": f"{display_url(link['url'])} · HTTP {status}",
                            "source": "HTTP",
                            "confidence": "alta",
                            "recommendation": "Atualize o destino ou remova o link.",
                            "client": "A resposta observada indica que o destino não está disponível.",
                            "limitation": "Status observado nesta sessão de coleta.",
                        }
                    )
    return pages, sorted(limits), [urls for urls in duplicate.values() if len(urls) > 1]
