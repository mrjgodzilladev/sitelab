"""Measure the production crawl and parser on deterministic in-process HTTP fixtures."""

import argparse
import asyncio
import json
import os
import resource
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from measure import children, rss

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sitelab.engine import Engine  # noqa: E402
from sitelab.fetcher import Document  # noqa: E402
from sitelab.projects import ProjectInput  # noqa: E402
from sitelab.storage import Storage  # noqa: E402

ORIGIN = "https://crawl.example"


def fixture(size, slow=False):
    async def transport(url):
        if url == ORIGIN + "/robots.txt":
            return Document(url, 404, [], b"", 0)
        if slow:
            await asyncio.sleep(20)
        path = url.removeprefix(ORIGIN)
        links = (
            "".join(f'<a href="/p/{i}">Página {i}</a>' for i in range(1, size))
            + '<a href="/p/1">Referência repetida</a>'
            if path == "/"
            else ""
        )
        body = f"<html lang=pt><title>{path}</title><main><h1>{path}</h1>{links}</main></html>".encode()
        return Document(url, 200, [("content-type", "text/html")], body, len(body))

    return transport


def cpu(who):
    usage = resource.getrusage(who)
    return usage.ru_utime + usage.ru_stime


def pss(pid):
    try:
        for line in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except OSError:
        pass
    return None


async def sample(store, path, size, *, slow=False, cap=None):
    project = store.projects.save(
        ProjectInput(name="Fixture", url=ORIGIN, max_pages=cap or size)
    )
    engine = Engine(store, fixture(size, slow))
    audit = store.create(ORIGIN + "/", ORIGIN, False, project)
    pid = os.getpid()
    wal = path.with_name(path.name + "-wal")

    def snapshot(measure_pss=True):
        subprocesses = children(pid)
        child_pss = [pss(child) for child in subprocesses] if measure_pss else []
        return {
            "rss_kib": rss(pid),
            "children_rss_kib": sum(rss(child) for child in subprocesses),
            "children": len(subprocesses),
            "pss_kib": pss(pid) if measure_pss else None,
            "children_pss_kib": sum(child_pss)
            if measure_pss and all(value is not None for value in child_pss)
            else None,
            "db_bytes": path.stat().st_size,
            "wal_bytes": wal.stat().st_size if wal.exists() else 0,
        }

    before = snapshot()
    peak = dict(before)
    parent_cpu = cpu(resource.RUSAGE_SELF)
    child_cpu = cpu(resource.RUSAGE_CHILDREN)
    start = time.monotonic()

    def record(snapshot):
        for key, value in snapshot.items():
            if value is not None:
                peak[key] = max(peak[key], value) if peak[key] is not None else value

    engine.start(audit, ORIGIN + "/", False, False)
    next_pss = start
    while engine.busy():
        now = time.monotonic()
        record(snapshot(now >= next_pss))
        if now >= next_pss:
            next_pss = now + 0.25
        if slow and time.monotonic() - start >= 1.2:
            await engine.cancel()
        await asyncio.sleep(0.025)
    elapsed = time.monotonic() - start
    after = snapshot()
    record(after)
    result = store.get(audit["id"])
    pages = sum(
        page["result"] is not None for page in (result["result"] or {}).get("pages", [])
    )
    print(
        json.dumps(
            {
                "fixture_pages": size,
                "cap": cap or size,
                "slow": slow,
                "processed": pages,
                "status": result["status"],
                "wall_s": round(elapsed, 3),
                "wall_s_per_page": round(elapsed / pages, 3) if pages else None,
                "server_cpu_s": round(cpu(resource.RUSAGE_SELF) - parent_cpu, 3),
                "parser_cpu_s": round(cpu(resource.RUSAGE_CHILDREN) - child_cpu, 3),
                "before": before,
                "peak": peak,
                "after": after,
                "budget_accepts_next": store.within_budget(),
            }
        ),
        flush=True,
    )


async def main(series: list[int], interleave: bool):
    with TemporaryDirectory(prefix="sitelab-crawl-") as temp:
        path = Path(temp) / "history.sqlite3"
        store = Storage(path)
        try:
            for index, size in enumerate(series, 1):
                await sample(store, path, size)
                if interleave and index in {3, 7, 11}:
                    await sample(store, path, size, slow=True)
            await sample(store, path, 25, cap=3)
            await sample(store, path, 3, slow=True)
        finally:
            store.db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", nargs="*", type=int, choices=[3, 25, 100])
    parser.add_argument("--interleave", action="store_true")
    options = parser.parse_args()
    asyncio.run(main(options.pages or [3, 25, 100, 3], options.interleave))
