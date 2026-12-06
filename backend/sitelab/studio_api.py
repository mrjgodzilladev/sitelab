"""Project workspace routes registered behind SiteLab's local API gate."""

from functools import partial
from urllib.parse import urlsplit

from fastapi import HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, ValidationError

from .analyzers import ISSUE, REVIEW
from .planning import Plan, TaskInput, TaskUpdate, action_markdown, plan_markdown
from .projects import ClientInput, Clients, ProjectInput
from .reports import compare, finding_key
from .workspace_export import export_workspace


class CrawlInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    authorized: bool


def register(app, engine, bounded_json):
    def project(project_id):
        entry = engine().storage.projects.get(project_id)
        if entry is None:
            raise HTTPException(404, "Projeto não encontrado.")
        return entry

    def plan():
        return Plan(engine().storage.db)

    async def options(request, model):
        data = await bounded_json(request, 16_384)
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise HTTPException(400, exc.errors()[0]["msg"]) from None

    def clients():
        return Clients(engine().storage.db)

    def client_entry(client_id):
        entry = clients().get(client_id)
        if entry is None:
            raise HTTPException(404, "Cliente não encontrado.")
        return entry

    @app.get("/api/clients")
    async def list_clients(offset: int = Query(default=0, ge=0, le=100_000)):
        return clients().list(offset)

    @app.get("/api/clients/{client_id}/projects")
    async def client_projects(
        client_id: str, offset: int = Query(default=0, ge=0, le=100_000)
    ):
        client_entry(client_id)
        return engine().storage.projects.list(offset, client_id)

    @app.post("/api/clients", status_code=201)
    async def create_client(req: Request):
        return clients().save(await options(req, ClientInput))

    @app.put("/api/clients/{client_id}")
    async def update_client(client_id: str, req: Request):
        data = await options(req, ClientInput)
        client_entry(client_id)
        return clients().save(data, client_id)

    @app.delete("/api/clients/{client_id}", status_code=204)
    async def delete_client(client_id: str):
        client_entry(client_id)
        clients().delete(client_id)

    @app.get("/api/projects")
    async def list_projects(offset: int = Query(default=0, ge=0, le=100_000)):
        return engine().storage.projects.list(offset)

    @app.post("/api/projects", status_code=201)
    async def create_project(req: Request):
        data = await options(req, ProjectInput)
        if data.client_id:
            client_entry(data.client_id)
        return engine().storage.projects.save(data)

    @app.put("/api/projects/{project_id}")
    async def update_project(project_id: str, req: Request):
        project(project_id)
        data = await options(req, ProjectInput)
        if data.client_id:
            client_entry(data.client_id)
        return engine().storage.projects.save(data, project_id)

    @app.get("/api/projects/{project_id}/audits")
    async def project_audits(
        project_id: str, offset: int = Query(default=0, ge=0, le=100_000)
    ):
        project(project_id)
        return engine().storage.list(project_id, offset)

    @app.post("/api/projects/{project_id}/audits", status_code=202)
    async def project_audit(project_id: str, req: Request):
        data = await options(req, CrawlInput)
        entry = project(project_id)
        runner = engine()
        if not data.authorized or entry["archived"]:
            raise HTTPException(
                400, "Use um projeto ativo e confirme a autorização do escopo."
            )
        if runner.busy():
            raise HTTPException(409, "Há uma auditoria ativa.")
        if not runner.storage.within_budget():
            raise HTTPException(
                409,
                "O histórico atingiu seu orçamento. Exporte e exclua sessões antigas.",
            )
        url = entry["url"]
        parts = urlsplit(url)
        audit = runner.storage.create(
            url,
            f"{parts.scheme}://{parts.netloc}",
            False,
            {key: entry[key] for key in ("id", "url", "max_pages", "max_depth")},
        )
        runner.start(audit, url, False, False)
        return audit

    @app.get("/api/projects/{project_id}/tasks")
    async def list_tasks(
        project_id: str, offset: int = Query(default=0, ge=0, le=100_000)
    ):
        project(project_id)
        return plan().list(project_id, offset)

    @app.get("/api/projects/{project_id}/plan")
    async def export_plan(project_id: str):
        project(project_id)
        service = plan()
        tasks = (
            item
            for offset in range(0, 1000, 100)
            for item in service.list(project_id, offset)
        )
        return Response(
            plan_markdown(tasks),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="sitelab-plan.md"'},
        )

    @app.post("/api/projects/{project_id}/tasks", status_code=201)
    async def create_task(project_id: str, req: Request):
        project(project_id)
        data = await options(req, TaskInput)
        audit = engine().storage.get(data.audit_id)
        if not audit or audit["project_id"] != project_id or not audit["result"]:
            raise HTTPException(404, "Auditoria do projeto não encontrada.")
        pages = audit["result"]["pages"]
        if data.page >= len(pages) or not pages[data.page]["result"]:
            raise HTTPException(404, "Página sem observações.")
        page = pages[data.page]
        findings = page["result"]["findings"]
        if data.finding >= len(findings) or findings[data.finding]["state"] not in {
            ISSUE,
            REVIEW,
        }:
            raise HTTPException(400, "Selecione um problema ou aviso observado.")
        if len(plan().list(project_id, offset=900)) == 100:
            raise HTTPException(409, "O projeto atingiu o limite de tarefas.")
        return plan().create(project_id, audit, findings[data.finding], page["url"])

    def get_task(project_id, task_id):
        task = plan().get(project_id, task_id)
        if not task:
            raise HTTPException(404, "Tarefa não encontrada.")
        return task

    @app.put("/api/projects/{project_id}/tasks/{task_id}")
    async def update_task(project_id: str, task_id: str, req: Request):
        data = await options(req, TaskUpdate)
        return plan().update(get_task(project_id, task_id), data)

    @app.get("/api/projects/{project_id}/tasks/{task_id}/action")
    async def export_action(project_id: str, task_id: str):
        return Response(
            action_markdown(get_task(project_id, task_id)),
            media_type="text/markdown",
            headers={"Content-Disposition": 'attachment; filename="sitelab-task.md"'},
        )

    def check_verification(project_id, task_id, after):
        task = get_task(project_id, task_id)
        store = engine().storage
        first, last = store.get(task["audit_id"]), store.get(after)
        if not first or not last or not first["result"] or not last["result"]:
            raise HTTPException(409, "As duas sessões precisam estar disponíveis.")
        if (
            last["project_id"] != project_id
            or last["created"] <= first["created"]
            or first["url"] != last["url"]
        ):
            raise HTTPException(400, "Escolha uma sessão posterior do mesmo escopo.")
        key = finding_key(task["finding"], task["page"])
        verified = any(
            finding_key(item, item["page"]) == key
            and item["url"] == task["finding"]["url"]
            for item in compare(first, last)["resolved"]
        )
        return task, {"verified": verified, "audit_id": after}

    @app.get("/api/projects/{project_id}/tasks/{task_id}/verification")
    async def verification(project_id: str, task_id: str, after: str):
        _, result = check_verification(project_id, task_id, after)
        return result

    @app.post("/api/projects/{project_id}/tasks/{task_id}/verification")
    async def record_verification(project_id: str, task_id: str, after: str):
        task, result = check_verification(project_id, task_id, after)
        return plan().save({**task, "verification": result})

    @app.get("/api/projects/{project_id}/export")
    async def export_project(project_id: str):
        project(project_id)
        snapshot = await run_in_threadpool(
            export_workspace, engine().storage.path, project_id
        )
        return FileResponse(
            snapshot,
            media_type="application/json",
            filename="sitelab-project.json",
            background=BackgroundTask(partial(snapshot.unlink, missing_ok=True)),
        )
