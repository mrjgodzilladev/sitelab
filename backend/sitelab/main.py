"""Single-origin desktop-local SiteLab application."""

import asyncio
import fcntl
import json
import os
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .analyzers import display_url
from .demo import URL
from .engine import Engine
from .fetcher import request as http_request
from .lighthouse import import_report
from .reports import compare, report
from .security import normalize
from .storage import Storage
from .studio_api import register

ROOT = Path(__file__).resolve().parents[2]
CSP = "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"


class AuditInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str = Field(default="", max_length=2048)
    authorized: bool = False
    demo: bool = False
    improved: bool = False
    verify_links: bool = False


ReportMode = Literal["dev", "cliente", "evolucao"]


class ReportDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    identity: str = Field(default="", max_length=120)
    notes: str = Field(default="", max_length=1000)
    sections: list[Literal["findings", "coverage", "metrics"]] = Field(max_length=3)
    format: Literal["json", "md", "html"] = "html"
    before: str | None = Field(default=None, max_length=40)


async def bounded_json(request, limit):
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip()
        != "application/json"
    ):
        raise HTTPException(415, "Envie conteúdo JSON.")
    data = bytearray()
    try:
        async with asyncio.timeout(12):
            async for chunk in request.stream():
                if len(data) + len(chunk) > limit:
                    raise HTTPException(413, "Arquivo ou solicitação acima do limite.")
                data.extend(chunk)
    except TimeoutError:
        raise HTTPException(408, "Tempo limite ao receber a solicitação.") from None
    try:
        parsed = json.loads(data)
        json.dumps(parsed, ensure_ascii=False, allow_nan=False).encode()
        return parsed
    except (ValueError, RecursionError):
        raise HTTPException(400, "JSON inválido.") from None


def create_app(path=None, port=8765, transport=http_request):
    host = f"127.0.0.1:{port}"
    origin = f"http://{host}"
    token = secrets.token_urlsafe(32)
    db_path = (
        path
        or Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "sitelab"
        / "history.sqlite3"
    )

    @asynccontextmanager
    async def lifespan(app):
        db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        lock_path = db_path.with_suffix(".lock")
        lock_path.touch(mode=0o600, exist_ok=True)
        with lock_path.open("rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError(
                    "O histórico já está em uso por outra instância do SiteLab."
                ) from None
            try:
                store = Storage(db_path)
            except sqlite3.Error:
                raise RuntimeError(
                    "Não foi possível abrir ou migrar o histórico SQLite. Preserve o arquivo para diagnóstico."
                ) from None
            app.state.engine = Engine(store, transport)
            try:
                yield
            finally:
                try:
                    await app.state.engine.cancel()
                finally:
                    store.db.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(_request, _exc):
        return Response(
            '{"detail":"Falha de acesso ao histórico SQLite."}',
            status_code=503,
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    @app.middleware("http")
    async def protect(request: Request, call_next):
        headers = request.headers
        if headers.getlist("host") != [host] or headers.get("origin") not in {
            None,
            origin,
        }:
            return Response("Origem recusada.", status_code=403)
        if headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
            return Response("Origem recusada.", status_code=403)
        if request.url.path.startswith("/api/") and request.url.path != "/api/session":
            supplied = headers.get("x-sitelab-token", "")
            if not secrets.compare_digest(supplied.encode(), token.encode()):
                return Response("Sessão local inválida.", status_code=403)
            if (
                request.method not in {"GET", "HEAD"}
                and headers.get("origin") != origin
            ):
                return Response("Origem recusada.", status_code=403)
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    def engine():
        return app.state.engine

    def get(audit_id, result=False):
        audit = engine().storage.get(audit_id)
        if not audit:
            raise HTTPException(404, "Auditoria não encontrada.")
        if result and not audit["result"]:
            raise HTTPException(409, "Auditoria sem resultados.")
        return audit

    def comparison(before, after):
        a, b = get(before, True), get(after, True)
        if (
            a["website"] != b["website"]
            or a["demo"] != b["demo"]
            or before == after
            or a["project_id"] != b["project_id"]
        ):
            raise HTTPException(400, "Selecione duas auditorias do mesmo website.")
        if a["url"] != b["url"]:
            raise HTTPException(400, "Selecione duas auditorias da mesma página.")
        if (
            not a["project_id"]
            and a["result"]["metadata"]["final_url"]
            != b["result"]["metadata"]["final_url"]
        ):
            raise HTTPException(
                400,
                "Os endereços finais diferem e não permitem comparar as verificações.",
            )
        if any(item["result"]["metadata"].get("has_query") for item in (a, b)):
            raise HTTPException(
                400, "A comparação requer URLs sem parâmetros de consulta."
            )
        outcome = compare(a, b)
        ca, cb = a["result"].get("configuration"), b["result"].get("configuration")
        if ca != cb:
            outcome["configuration"].append(
                {"field": "Coleta estática", "before": ca, "after": cb}
            )
        return outcome

    register(app, engine, bounded_json)

    @app.get("/api/session")
    async def session():
        return {"token": token}

    @app.get("/api/audits")
    async def list_audits(offset: int = Query(default=0, ge=0, le=100_000)):
        return engine().storage.list(offset=offset)

    @app.post("/api/audits", status_code=202)
    async def start(req: Request):
        if engine().busy():
            raise HTTPException(
                409, "Há uma auditoria ativa. Aguarde ou cancele a execução."
            )
        data = await bounded_json(req, 8192)
        try:
            options = AuditInput.model_validate(data)
            if not options.demo and not options.authorized:
                raise ValueError(
                    "Confirme que você tem autorização para auditar a página."
                )
            url = URL if options.demo else normalize(options.url.strip())
        except ValidationError:
            raise HTTPException(400, "Opções da auditoria inválidas.") from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        if engine().busy():
            raise HTTPException(409, "Há uma auditoria ativa.")
        parts = urlsplit(url)
        audit = engine().storage.create(
            display_url(url), f"{parts.scheme}://{parts.netloc}", options.demo
        )
        engine().start(audit, url, options.verify_links, options.improved)
        return audit

    @app.get("/api/audits/{audit_id}")
    async def get_audit(audit_id: str):
        return get(audit_id)

    @app.post("/api/audits/{audit_id}/cancel")
    async def cancel(audit_id: str):
        get(audit_id)
        if engine().active_id != audit_id or not engine().busy():
            raise HTTPException(409, "Esta auditoria não está ativa.")
        await engine().cancel()
        return get(audit_id)

    @app.delete("/api/audits/{audit_id}", status_code=204)
    async def delete(audit_id: str):
        get(audit_id)
        if engine().busy() and engine().active_id == audit_id:
            raise HTTPException(409, "Cancele a auditoria antes de excluí-la.")
        engine().storage.delete(audit_id)

    @app.delete("/api/audits", status_code=204)
    async def clear():
        if engine().busy():
            raise HTTPException(409, "Há uma auditoria ativa.")
        engine().storage.clear()

    @app.put("/api/audits/{audit_id}/lighthouse")
    async def lighthouse(audit_id: str, req: Request):
        data = await bounded_json(req, 5_000_000)
        audit = get(audit_id, True)
        try:
            if not audit["result"]["metadata"].get("status") or audit["result"][
                "metadata"
            ].get("has_query"):
                raise ValueError(
                    "Importação vinculada somente a auditorias sem parâmetros de consulta."
                )
            audit["result"]["lighthouse"] = import_report(
                data, audit["result"]["metadata"]["final_url"]
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        store = engine().storage
        if audit["project_id"] is None:
            store.update(audit_id, audit["status"], audit["result"])
        elif not store.save_project_result(audit_id, audit["status"], audit["result"]):
            raise HTTPException(409, "O resultado excedeu o orçamento de armazenamento.")
        return get(audit_id)

    @app.get("/api/comparison")
    async def compare_audits(before: str, after: str):
        return comparison(before, after)

    @app.get("/api/audits/{audit_id}/report-draft")
    async def get_report_draft(audit_id: str, mode: ReportMode):
        get(audit_id, True)
        return engine().storage.report_draft(audit_id, mode)

    @app.put("/api/audits/{audit_id}/report-draft")
    async def save_report_draft(audit_id: str, mode: ReportMode, req: Request):
        try:
            draft = ReportDraft.model_validate(await bounded_json(req, 8192))
        except ValidationError:
            raise HTTPException(400, "Configuração de relatório inválida.") from None
        get(audit_id, True)
        if draft.before:
            comparison(draft.before, audit_id)
        engine().storage.save_report_draft(audit_id, mode, draft.model_dump_json())
        return draft

    @app.get("/api/audits/{audit_id}/report-versions")
    async def report_versions(
        audit_id: str, offset: int = Query(default=0, ge=0, le=100)
    ):
        get(audit_id)
        return engine().storage.list_report_versions(audit_id, offset)

    @app.post("/api/audits/{audit_id}/report-versions", status_code=201)
    async def archive_report(audit_id: str, mode: ReportMode, req: Request):
        try:
            draft = ReportDraft.model_validate(await bounded_json(req, 8192))
        except ValidationError:
            raise HTTPException(400, "Configuração de relatório inválida.") from None
        content, _ = render_report(
            audit_id,
            mode,
            draft.format,
            draft.before,
            draft.identity,
            draft.notes,
            draft.sections,
        )
        try:
            version_id = engine().storage.archive_report(
                audit_id, mode, draft.format, draft.identity, content.encode("utf-8")
            )
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        return {"id": version_id}

    @app.get("/api/audits/{audit_id}/report-versions/{version_id}")
    async def download_report_version(audit_id: str, version_id: str):
        row = engine().storage.report_version(audit_id, version_id)
        if not row:
            raise HTTPException(404, "Versão de relatório não encontrada.")
        mime = {"json": "application/json", "md": "text/markdown", "html": "text/html"}
        return Response(
            row["content"],
            media_type=mime[row["format"]],
            headers={
                "Content-Disposition": f'attachment; filename="sitelab-{row["mode"]}-{version_id}.{row["format"]}"'
            },
        )

    @app.delete("/api/audits/{audit_id}/report-versions/{version_id}", status_code=204)
    async def delete_report_version(audit_id: str, version_id: str):
        if not engine().storage.delete_report_version(audit_id, version_id):
            raise HTTPException(404, "Versão de relatório não encontrada.")

    def render_report(audit_id, mode, format_, before, identity, notes, sections):
        if mode == "evolucao" and not before:
            raise HTTPException(
                400, "Selecione a sessão anterior para o relatório de evolução."
            )
        return report(
            get(audit_id, True),
            mode,
            format_,
            comparison(before, audit_id) if before else None,
            identity=identity,
            notes=notes,
            sections_selected=sections,
        )

    @app.get("/api/audits/{audit_id}/report")
    async def export(
        audit_id: str,
        mode: str = "dev",
        format: str = "html",
        before: str | None = None,
        identity: str = Query(default="", max_length=120),
        notes: str = Query(default="", max_length=1000),
        sections: str = Query(default="findings,coverage,metrics", max_length=80),
    ):
        if mode not in {"dev", "cliente", "evolucao"} or format not in {
            "json",
            "md",
            "html",
        }:
            raise HTTPException(400, "Formato ou modo inválido.")
        content, mime = render_report(
            audit_id,
            mode,
            format,
            before,
            identity,
            notes,
            sections.split(",") if sections else [],
        )
        return Response(
            content,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="sitelab-{mode}.{format}"',
            },
        )

    ui = ROOT / "frontend/dist"
    if (ui / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=ui / "assets"), name="assets")

    @app.get("/")
    async def index():
        if not (ui / "index.html").is_file():
            return Response(
                "Compile o frontend com npm --prefix frontend run build.",
                status_code=503,
            )
        return FileResponse(ui / "index.html")

    return app


def main():
    port = int(os.environ.get("SITELAB_PORT", "8765"))
    uvicorn.run(
        create_app(port=port),
        host="127.0.0.1",
        port=port,
        proxy_headers=False,
        access_log=False,
        limit_concurrency=24,
        timeout_graceful_shutdown=5,
    )


if __name__ == "__main__":
    main()
