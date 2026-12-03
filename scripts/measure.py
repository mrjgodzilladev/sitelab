"""Measure the local fixture API's resident memory on Linux."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

BASE = "http://127.0.0.1:8766"
CLIENT = build_opener(ProxyHandler({}))


def api(path, headers=None, data=None):
    body = json.dumps(data).encode() if data is not None else None
    with CLIENT.open(
        Request(BASE + path, headers=headers or {}, data=body), timeout=2
    ) as response:
        return json.load(response)


def rss(pid):
    try:
        status = Path(f"/proc/{pid}/status").read_text().splitlines()
        return int(
            next(line for line in status if line.startswith("VmRSS:")).split()[1]
        )
    except (ProcessLookupError, FileNotFoundError, StopIteration):
        return 0


def children(pid):
    try:
        return [
            int(value)
            for value in Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
        ]
    except (ProcessLookupError, FileNotFoundError):
        return []


def measure():
    with subprocess.Popen(
        [sys.executable, str(Path(__file__).with_name("e2e_server.py"))],
        stdout=subprocess.DEVNULL,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    ) as server:
        try:
            deadline = time.monotonic() + 5
            while True:
                if time.monotonic() > deadline or server.poll() is not None:
                    raise RuntimeError(
                        "O servidor de fixtures não iniciou na porta 8766."
                    )
                try:
                    token = api("/api/session")["token"]
                    break
                except URLError:
                    time.sleep(0.04)
            idle = rss(server.pid)
            start = time.monotonic()
            headers = {
                "X-SiteLab-Token": token,
                "Origin": BASE,
                "Content-Type": "application/json",
            }
            audit = api(
                "/api/audits",
                headers,
                {"url": "https://fixture.example/", "authorized": True},
            )
            peak_server = idle
            peak_parser = 0
            while time.monotonic() - start < 8:
                peak_server = max(peak_server, rss(server.pid))
                peak_parser = max(
                    peak_parser, sum(rss(pid) for pid in children(server.pid))
                )
                current = api("/api/audits/" + audit["id"], headers)
                if current["status"] == "Concluído":
                    break
                if current["status"] == "Falhou":
                    raise RuntimeError(current["error"])
                time.sleep(0.008)
            else:
                raise TimeoutError("Auditoria de fixture não terminou.")
            print(
                json.dumps(
                    {
                        "idle_server_kib": idle,
                        "peak_server_kib": peak_server,
                        "peak_parser_kib": peak_parser,
                        "elapsed_ms": round((time.monotonic() - start) * 1000, 1),
                    },
                    indent=2,
                )
            )
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    measure()
