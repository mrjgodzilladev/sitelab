import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sitelab.analyzers import analyze
from sitelab.fetcher import Document
from sitelab.main import create_app
from sitelab.projects import in_scope
from sitelab.reports import compare
from sitelab.storage import Storage

from test_application import BASE, session

SITE = "https://atelier.example"


def document(url, html, status=200):
    return Document(
        url, status, [("content-type", "text/html")], html.encode(), len(html)
    )


def test_element_evolution_handles_reordering_and_missing_evidence():
    def capture(inner):
        html = f"<html lang=en><title>Fixture</title><main>{inner}</main></html>"
        return {"result": analyze(document(SITE + "/", html))}

    before = capture('<img src="/a"><img src="/b"><img src="/c" alt=""><img><img>')
    after = capture('<img src="/c"><img src="/a" alt="A"><img src="/new"><img><img>')
    result = compare(before, after)
    assert (
        len([item for item in result["resolved"] if item["rule"] == "a11y.alt.element"])
        == 1
    )
    assert (
        len([item for item in result["new"] if item["rule"] == "a11y.alt.element"]) == 1
    )
    assert any(
        "ausente" in item.get("comparison_reason", "") for item in result["missing"]
    )
    assert any(
        "ambígua" in item.get("comparison_reason", "") for item in result["missing"]
    )


@pytest.mark.parametrize(
    "address",
    [
        SITE + "/workroom",
        SITE + "/work/%2e%2e/other",
        SITE + "/work/a?key=1",
        SITE + "/work//outside",
        "https://another.example/work/a",
    ],
)
def test_scope_is_exact(address):
    assert not in_scope(address, SITE + "/work")


def test_migration_keeps_v1_audits(tmp_path):
    path = tmp_path / "history.sqlite3"
    with sqlite3.connect(path) as db:
        db.executescript("""
            PRAGMA user_version = 1;
            CREATE TABLE audits (id TEXT PRIMARY KEY, url TEXT NOT NULL, website TEXT NOT NULL,
                created TEXT NOT NULL, status TEXT NOT NULL, demo INTEGER NOT NULL, result TEXT, error TEXT);
            INSERT INTO audits VALUES ('legacy','https://atelier.example/','https://atelier.example',
                '2026-01-01','Concluído',1,'{"legacy":true}',NULL);
            INSERT INTO audits VALUES ('active','https://atelier.example/','https://atelier.example',
                '2026-01-02','Analisando',1,NULL,NULL);
        """)
    store = Storage(path)
    try:
        assert store.db.execute("PRAGMA user_version").fetchone()[0] == 5
        assert store.get("legacy")["result"] == {"legacy": True}
        assert store.get("legacy")["project_id"] is None
        assert store.get("active")["status"] == "Interrompido"
    finally:
        store.db.close()


def test_project_cycle_and_restart(tmp_path):
    import time

    path = tmp_path / "data.sqlite3"
    revised = False
    visited = []

    async def transport(url):
        visited.append(url)
        if url == SITE + "/robots.txt":
            return Document(
                url, 200, [], b"User-agent: *\nDisallow: /work/secret\n", 39
            )
        if url == SITE + "/work":
            language = "" if revised else " lang=pt"
            return document(
                url,
                f"<html{language}><title>Ateliê</title>"
                '<a href="/work/about">Sobre</a><a href="/work/secret">Protegida</a>'
                '<a href="/outside">Fora</a><a href="/work/gone">Antiga</a>'
                '<a href="/work/redirect">Redirecionamento</a></html>',
            )
        if url == SITE + "/work/about":
            alt = ' alt="Fachada"' if revised else ""
            return document(
                url,
                f'<html lang=pt><title>Sobre</title><img src="/photo"{alt}><img></html>',
            )
        if url == SITE + "/work/gone":
            return document(url, "<title>Arquivo</title>", status=404)
        if url == SITE + "/work/redirect":
            return Document(url, 302, [("location", "/outside")], b"", 0)
        pytest.fail(f"Unexpected destination {url}")

    with TestClient(create_app(path, transport=transport), base_url=BASE) as client:
        headers = session(client)

        def start():
            response = client.post(
                f"{prefix}/audits", headers=headers, json={"authorized": True}
            )
            assert response.status_code == 202
            deadline = time.monotonic() + 18
            while time.monotonic() < deadline:
                audit = client.get(
                    "/api/audits/" + response.json()["id"], headers=headers
                ).json()
                if audit.get("result") or audit["status"] in {"Falhou", "Cancelado"}:
                    return audit
                time.sleep(0.05)
            pytest.fail("A sessão de projeto não terminou.")

        created = client.post(
            "/api/projects",
            headers=headers,
            json={
                "name": "Ateliê",
                "url": SITE + "/work",
                "max_pages": 10,
                "max_depth": 2,
            },
        )
        assert created.status_code == 201
        prefix = "/api/projects/" + created.json()["id"]
        first = start()
        assert first["status"] == "Concluído parcialmente"
        pages = first["result"]["pages"]
        assert len(pages) == 5
        assert SITE + "/outside" not in visited and SITE + "/work/secret" not in visited
        assert any(
            item["rule"] == "links.broken" for item in pages[0]["result"]["findings"]
        )
        index = next(
            i
            for i, item in enumerate(pages[1]["result"]["findings"])
            if item["rule"] == "a11y.alt.element" and item["identity"]
        )
        response = client.post(
            f"{prefix}/tasks",
            headers=headers,
            json={"audit_id": first["id"], "page": 1, "finding": index},
        )
        assert response.status_code == 201
        task_path = f"{prefix}/tasks/{response.json()['id']}"
        assert (
            "Instruções para Codex"
            in client.get(f"{task_path}/action", headers=headers).text
        )
        updated_task = client.put(
            task_path,
            headers=headers,
            json={
                "priority": "Alta",
                "notes": "<b>Nota local</b>",
                "checklist": {"source": True, "implementation": False, "tests": False},
            },
        )
        assert updated_task.json()["checklist"]["source"]
        plan = client.get(f"{prefix}/plan", headers=headers)
        assert plan.status_code == 200
        assert "[x] Localize" in plan.text
        assert "\n    <b>Nota local</b>" in plan.text
        revised = True
        second = start()
        params = {"before": first["id"], "after": second["id"]}
        change = client.get("/api/comparison", headers=headers, params=params).json()
        assert any(item["rule"] == "a11y.alt.element" for item in change["resolved"])
        assert any(item["rule"] == "a11y.lang" for item in change["new"])
        assert any(
            "ambígua" in item.get("comparison_reason", "") for item in change["missing"]
        )
        assert client.get(
            f"{task_path}/verification", headers=headers, params={"after": second["id"]}
        ).json()["verified"]
        recorded = client.post(
            f"{task_path}/verification", headers=headers, params={"after": second["id"]}
        )
        assert recorded.json()["verification"] == {
            "verified": True,
            "audit_id": second["id"],
        }
        report = client.get(
            f"/api/audits/{second['id']}/report",
            headers=headers,
            params={"before": first["id"], "mode": "evolucao", "format": "html"},
        )
        assert report.status_code == 200
        assert "Cobertura do rastreamento" in report.text
        assert "Inconclusivos" in report.text

    with TestClient(
        create_app(Path(path), transport=transport), base_url=BASE
    ) as client:
        headers = session(client)
        assert len(client.get(f"{prefix}/audits", headers=headers).json()) == 2
        tasks = client.get(f"{prefix}/tasks", headers=headers).json()
        assert len(tasks) == 1
        assert tasks[0]["verification"] == {"verified": True, "audit_id": second["id"]}


def test_client_isolation_archive_edit_restart_and_delete(tmp_path):
    path = tmp_path / "clients.sqlite3"
    app = create_app(path)
    with TestClient(app, base_url=BASE) as client:
        headers = session(client)
        alice, bob = [
            client.post("/api/clients", headers=headers, json={"name": name}).json()
            for name in ("Ateliê Áurea", "Oficina Beta")
        ]
        api = "/api/clients/" + alice["id"]
        created = client.post(
            "/api/projects",
            headers=headers,
            json={
                "name": "Acervo",
                "url": SITE + "/",
                "client_id": alice["id"],
            },
        )
        assert created.status_code == 201
        project = created.json()
        assert (
            client.get(api + "/projects", headers=headers).json()[0]["id"]
            == project["id"]
        )
        assert (
            client.get(
                "/api/clients/" + bob["id"] + "/projects", headers=headers
            ).json()
            == []
        )
        updated = client.put(
            api,
            headers=headers,
            json={
                "name": "Ateliê Áurea",
                "archived": True,
                "notes": "Revisão",
                "next_action": "Validar página",
            },
        )
        assert updated.status_code == 200
        assert updated.json()["archived"]
    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        values = client.get("/api/clients", headers=headers).json()
        found = next(item for item in values if item["id"] == alice["id"])
        assert (found["archived"], found["notes"], found["next_action"]) == (
            True,
            "Revisão",
            "Validar página",
        )
        assert client.delete(api, headers=headers).status_code == 204
        assert client.get(api + "/projects", headers=headers).status_code == 404
        assert (
            client.get("/api/projects", headers=headers).json()[0]["client_id"] is None
        )


def test_report_draft_round_trip_and_escaped_exports(tmp_path):
    from test_application import finished

    db = tmp_path / "reports.sqlite3"
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = session(client)
        status = client.post("/api/audits", headers=headers, json={"demo": True})
        audit = finished(client, status.json(), headers)
        audit_path = "/api/audits/" + audit["id"]
        draft = {
            "identity": "Agência & Café",
            "notes": "<script>externo</script>",
            "sections": ["findings"],
            "format": "html",
        }
        saved = client.put(
            audit_path + "/report-draft",
            headers=headers,
            params={"mode": "dev"},
            json=draft,
        )
        assert saved.status_code == 200
    with TestClient(create_app(db), base_url=BASE) as client:
        headers = session(client)
        loaded = client.get(
            audit_path + "/report-draft", headers=headers, params={"mode": "dev"}
        ).json()
        assert loaded == {**draft, "before": None}
        assert (
            client.get(
                audit_path + "/report-draft",
                headers=headers,
                params={"mode": "cliente"},
            ).json()
            is None
        )
        params = {
            "mode": "dev",
            "notes": loaded["notes"],
            "identity": loaded["identity"],
            "sections": "findings",
        }
        html = client.get(
            audit_path + "/report", headers=headers, params={**params, "format": "html"}
        ).text
        assert (
            "Agência &amp; Café" in html
            and "<script>" not in html
            and "@media print" in html
        )
        md = client.get(
            audit_path + "/report", headers=headers, params={**params, "format": "md"}
        ).text
        assert "\n    <script>externo</script>" in md
        payload = client.get(
            audit_path + "/report", headers=headers, params={**params, "format": "json"}
        ).json()
        assert payload["notes"] == draft["notes"]
        assert "metadata" not in payload["audit"]["result"]
        assert client.delete(audit_path, headers=headers).status_code == 204
    with sqlite3.connect(db) as connection:
        assert (
            connection.execute("SELECT count(*) FROM report_drafts").fetchone()[0] == 0
        )


@pytest.mark.parametrize("kind", ["duplicate", "url", "missing", "partial", "version"])
def test_evolution_inconclusive_for_non_equivalent_evidence(kind):
    start, end = SITE + "/catalog", SITE + "/archive"
    issue = analyze(document(start, '<img id="photo">'))
    approved = analyze(document(start, '<img id="photo" alt="Fachada">'))
    if kind == "duplicate":
        approved = analyze(
            document(start, '<img id="photo" alt="Fachada"><img id="photo" alt="">')
        )
    elif kind == "url":
        approved = analyze(document(end, '<img id="photo" alt="Fachada">'))
    elif kind == "partial":
        approved = analyze(document(start, '<img id="photo" alt="Falha">', status=503))
    elif kind == "version":
        approved["element_checks"][0]["version"] = 2
    pages = [] if kind == "missing" else [{"url": start, "result": approved}]
    change = compare(
        {"result": {"pages": [{"url": start, "result": issue}]}},
        {"result": {"pages": pages}},
    )
    assert not any(item["rule"] == "a11y.alt.element" for item in change["resolved"])
    assert any(item["rule"] == "a11y.alt.element" for item in change["missing"])


def test_workspace_paginates_and_exports_complete_isolated_history(tmp_path):
    from sitelab.projects import ProjectInput

    path = tmp_path / "workspace.sqlite3"
    store = Storage(path)
    try:
        project = store.projects.save(ProjectInput(name="Acervo", url=SITE))
        unrelated = store.projects.save(
            ProjectInput(name="Outro", url="https://other.example/")
        )
        ids = []
        for index in range(103):
            audit = store.create(SITE + "/", SITE, False, project)
            store.update(audit["id"], "Concluído", {"sample": index})
            ids.append(audit["id"])
        external = store.create(unrelated["url"], unrelated["url"], False, unrelated)
        store.save_report_draft(ids[-1], "dev", '{"identity":"Acervo"}')
        revision = store.archive_report(
            ids[-1], "dev", "html", "Acervo", b"<p>Versao</p>"
        )
    finally:
        store.db.close()

    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        base = "/api/projects/" + project["id"]
        history = [
            record
            for offset in (0, 50, 100)
            for record in client.get(
                base + "/audits", headers=headers, params={"offset": offset}
            ).json()
        ]
        assert [record["id"] for record in history] == ids[::-1]
        response = client.get(base + "/export", headers=headers)
        assert response.status_code == 200
        exported = response.json()
        assert [record["result"]["sample"] for record in exported["audits"]] == list(
            range(102, -1, -1)
        )
        assert external["id"] not in response.text
        assert exported["report_drafts"][0]["draft"]["identity"] == "Acervo"
        assert exported["report_versions"][0]["content"] == "<p>Versao</p>"
        assert exported["report_versions"][0]["id"] == revision


def test_saved_report_is_immutable_and_owned_by_its_audit(tmp_path):
    from test_application import finished

    path = tmp_path / "reports.sqlite3"
    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)

        def create():
            return finished(
                client,
                client.post("/api/audits", headers=headers, json={"demo": True}).json(),
                headers,
            )

        audit = create()
        other = create()
        root = "/api/audits/" + audit["id"]
        draft = {
            "identity": "Agência original",
            "notes": "<img src=x>",
            "sections": ["findings"],
            "format": "html",
        }
        version = client.post(
            root + "/report-versions?mode=dev", headers=headers, json=draft
        )
        assert version.status_code == 201
        version_id = version.json()["id"]
        before = client.get(root + "/report-versions/" + version_id, headers=headers)
        assert before.status_code == 200
        assert "&lt;img src=x&gt;" in before.text
        assert (
            client.put(
                root + "/report-draft?mode=dev",
                headers=headers,
                json={**draft, "identity": "Revisão"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/audits/" + other["id"] + "/report-versions/" + version_id,
                headers=headers,
            ).status_code
            == 404
        )
    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        assert (
            client.get(root + "/report-versions", headers=headers).json()[0]["identity"]
            == draft["identity"]
        )
        assert (
            client.get(root + "/report-versions/" + version_id, headers=headers).content
            == before.content
        )
        assert (
            client.delete(
                root + "/report-versions/" + version_id, headers=headers
            ).status_code
            == 204
        )
        assert client.get(root + "/report-versions", headers=headers).json() == []


def test_structural_excerpt_omits_values_and_external_markup():
    page = document(
        SITE + "/",
        '<main><img id="private-id" src="/photo?token=private-token" onerror="alert(1)"></main>',
    )
    finding = next(
        item for item in analyze(page)["findings"] if item["rule"] == "a11y.alt.element"
    )
    assert finding["excerpt"] == '<main> <img id="[presente]" src="[presente]">'
    assert "private-id" not in str(finding)
    assert "private-token" not in str(finding)
    assert finding["evidence_kind"] == "observação"


def test_cancel_parser_waits_for_child_exit(monkeypatch):
    import asyncio

    from sitelab.engine import parse

    async def exercise():
        started = asyncio.Event()
        real_spawn = asyncio.create_subprocess_exec
        process = None

        async def capture(*args, **kwargs):
            nonlocal process
            process = await real_spawn(*args, **kwargs)
            communicate = process.communicate

            async def observe(data):
                started.set()
                return await communicate(data)

            process.communicate = observe
            return process

        monkeypatch.setattr(asyncio, "create_subprocess_exec", capture)
        doc = document(SITE + "/", "<main>" + "<p>Fixture</p>" * 75_000 + "</main>")
        task = asyncio.create_task(parse(doc))
        await asyncio.wait_for(started.wait(), 3)
        assert process is not None and process.returncode is None
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 3)
        assert process.returncode is not None

    asyncio.run(exercise())


def test_project_session_budget_refuses_new_work_and_preserves_history(tmp_path):
    from sitelab.projects import ProjectInput

    path = tmp_path / "budget.sqlite3"
    store = Storage(path)
    try:
        project = store.projects.save(ProjectInput(name="Acervo", url=SITE))
        first = store.create(SITE + "/", SITE, False, project)
        for _ in range(249):
            store.create(SITE + "/", SITE, False, project)
    finally:
        store.db.close()

    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        base = "/api/projects/" + project["id"] + "/audits"
        assert (
            client.post(base, headers=headers, json={"authorized": True}).status_code
            == 409
        )
        old = client.get("/api/audits/" + first["id"], headers=headers).json()
        assert old["status"] == "Interrompido"
        assert (
            len(client.get(base, headers=headers, params={"offset": 200}).json()) == 50
        )


def test_rendered_audits_are_unavailable_through_api(tmp_path, monkeypatch):
    calls = []

    async def transport(url):
        calls.append(url)
        raise AssertionError(
            "Requests for rendered audits must be rejected before collecting"
        )

    monkeypatch.setenv("SITELAB_BROWSER_LAB", "1")
    monkeypatch.setenv("SITELAB_LIGHTHOUSE", "1")
    with TestClient(
        create_app(tmp_path / "blocked.sqlite3", transport=transport), base_url=BASE
    ) as client:
        headers = session(client)
        for path in (
            "/api/browser-lab",
            "/api/lighthouse/run",
            "/api/audits/browser",
            "/api/audits/lighthouse/run",
        ):
            assert client.post(path, headers=headers, json={}).status_code in {404, 405}
        for option in ("rendered", "browser", "lighthouse"):
            response = client.post(
                "/api/audits",
                headers=headers,
                json={
                    "url": SITE,
                    "authorized": True,
                    option: True,
                },
            )
            assert response.status_code == 400
        assert client.get("/api/audits", headers=headers).json() == []
    assert calls == []


def test_project_result_byte_budget_rejects_new_work(tmp_path):
    from sitelab.projects import ProjectInput

    path = tmp_path / "byte-budget.sqlite3"
    store = Storage(path)
    try:
        project = store.projects.save(ProjectInput(name="Acervo", url=SITE))
        audit = store.create(SITE + "/", SITE, False, project)
        # A synthetic BLOB exercises the aggregate byte gate without building
        # or parsing a giant audit response in the test process.
        with store.db:
            store.db.execute(
                "UPDATE audits SET status = 'Concluído', result = zeroblob(?) WHERE id = ?",
                (100 * 1024**2, audit["id"]),
            )
        assert not store.within_budget()
    finally:
        store.db.close()

    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        base = "/api/projects/" + project["id"] + "/audits"
        response = client.post(base, headers=headers, json={"authorized": True})
        assert response.status_code == 409
        assert "orçamento" in response.json()["detail"]
        assert [entry["id"] for entry in client.get(base, headers=headers).json()] == [
            audit["id"]
        ]


def test_project_result_commit_enforces_remaining_budget(tmp_path, monkeypatch):
    from sitelab.projects import ProjectInput

    monkeypatch.setenv("SITELAB_PROJECT_RESULT_BUDGET_BYTES", "39")
    store = Storage(tmp_path / "commit-budget.sqlite3")
    try:
        project = store.projects.save(ProjectInput(name="Acervo", url=SITE))
        first = store.create(SITE + "/", SITE, False, project)
        second = store.create(SITE + "/", SITE, False, project)
        result = {"title": "Página"}
        assert store.save_project_result(first["id"], "Concluído", result)
        assert store.within_budget()
        assert not store.save_project_result(second["id"], "Concluído", result)
        assert store.get(first["id"])["result"] == result
        assert store.get(second["id"])["result"] is None
        assert not store.save_project_result(first["id"], "Concluído", {"large": "A" * 40})
        assert store.get(first["id"])["result"] == result
    finally:
        store.db.close()


def test_method_change_cannot_be_reported_as_fix():
    html = '<html><title>Fixture</title><main><img src="/a"></main></html>'
    after_html = html.replace('src="/a"', 'src="/a" alt="A"')
    before = analyze(document(SITE + "/", html)) | {"configuration": {"static_version": 1}}
    after = analyze(document(SITE + "/", after_html)) | {"configuration": {"static_version": 2}}
    result = compare({"result": before}, {"result": after})
    assert not result["resolved"]
    assert any(
        finding["comparison_reason"] == "Metodologia estática mudou."
        for finding in result["missing"]
    )


def test_canonical_evidence_drops_credentials_and_query():
    import json

    result = analyze(document(SITE + "/", """
        <html><main><link rel="canonical"
        href="https://user:private-secret@atelier.example/portfolio?token=private-token">
        </main></html>
    """))
    assert result["metadata"]["canonical"] == SITE + "/portfolio"
    assert "private-secret" not in json.dumps(result)
    assert "private-token" not in json.dumps(result)


def test_crawler_does_not_fetch_already_collected_redirect_target(monkeypatch):
    import asyncio

    from sitelab import crawler

    calls = []
    real_sleep = asyncio.sleep

    async def no_wait(_delay):
        await real_sleep(0)

    async def transport(url):
        calls.append(url)
        if url.endswith("/robots.txt"):
            return Document(url, 404, [], b"", 0)
        if url.endswith("/alias"):
            return Document(url, 302, [("location", "/final")], b"", 0)
        html = (
            '<a href="/alias">Alias</a><a href="/final">Final</a>'
            if url == SITE + "/"
            else "<title>Final</title>"
        )
        return document(url, html)

    async def parse(doc):
        return analyze(doc)

    monkeypatch.setattr(crawler.asyncio, "sleep", no_wait)
    pages, limits, _ = asyncio.run(crawler.crawl(
        {"url": SITE + "/", "max_pages": 3, "max_depth": 1},
        transport, parse, lambda *_: None,
    ))
    assert not limits
    assert calls.count(SITE + "/final") == 1
    assert [page["url"] for page in pages] == [SITE + "/", SITE + "/alias"]
    assert all(link["http_status"] == 200 for link in pages[0]["result"]["resources"])


@pytest.mark.parametrize("mode", ["dev", "cliente", "evolucao"])
def test_json_report_excludes_deselected_finding_evidence(mode):
    import json

    from sitelab.reports import CHANGE_LABELS, report

    secret = "fixture-evidence-to-omit"
    result = {
        "metadata": {"final_url": SITE},
        "findings": [{"state": "Problema observado", "evidence": secret}],
        "element_checks": [{"evidence": secret}],
    }
    audit = {"url": SITE, "result": result}
    comparison = {key: [] for key in CHANGE_LABELS}
    comparison["missing"] = [{"evidence": secret}]
    comparison["metrics"] = [{"value": 123}]
    content, _ = report(audit, mode, "json", comparison, sections_selected=["coverage"])
    assert secret not in content
    assert json.loads(content)["comparison"]["metrics"] == []


def test_database_budget_counts_auxiliary_files(tmp_path, monkeypatch):
    monkeypatch.setenv("SITELAB_DATABASE_BUDGET_BYTES", str(1024**2))
    path = tmp_path / "physical.sqlite3"
    store = Storage(path)
    try:
        page_size = store.db.execute("PRAGMA page_size").fetchone()[0]
        page_cap = store.db.execute("PRAGMA max_page_count").fetchone()[0]
        assert page_cap * page_size == 1024**2
        assert store.within_budget()
        auxiliary = tmp_path / "physical.sqlite3-wal"
        auxiliary.write_bytes(b"\0" * 1024**2)
        assert store.database_footprint() == path.stat().st_size + 1024**2
        assert not store.within_budget()
        auxiliary.unlink()
    finally:
        store.db.close()
