import asyncio
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from sitelab.analyzers import ISSUE, REVIEW, analyze
from sitelab.demo import URL
from sitelab.fetcher import Document
from sitelab.lighthouse import import_report
from sitelab.main import create_app
from sitelab.reports import report
from sitelab.storage import Storage

BASE = "http://127.0.0.1:8765"


def session(client):
    return {
        "X-SiteLab-Token": client.get("/api/session").json()["token"],
        "Origin": BASE,
    }


def finished(client, audit, headers):
    for _ in range(100):
        response = client.get("/api/audits/" + audit["id"], headers=headers).json()
        if response.get("result") or response["status"] in {"Falhou", "Cancelado"}:
            return response
        time.sleep(0.02)
    pytest.fail("Audit did not finish")


def lighthouse_example(url=URL):
    return {
        "lighthouseVersion": "13.0.0",
        "requestedUrl": url,
        "finalDisplayedUrl": url,
        "configSettings": {"formFactor": "mobile", "throttlingMethod": "simulate"},
        "environment": {"networkUserAgent": "Fixture Chromium"},
        "categories": {"performance": {"score": 0.9}, "seo": {"score": None}},
        "audits": {
            "largest-contentful-paint": {"numericValue": 1234},
            "example": {
                "title": "Oportunidade",
                "details": {"type": "opportunity", "overallSavingsMs": 20},
            },
        },
    }


def test_local_api_gate(tmp_path):
    with TestClient(create_app(tmp_path / "history.sqlite3"), base_url=BASE) as client:
        headers = session(client)
        assert client.get("/api/audits").status_code == 403
        assert (
            client.get(
                "/api/session", headers={"Host": "other.example:8765"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/session", headers={"Origin": "https://other.example"}
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/session", headers={"Sec-Fetch-Site": "same-site"}
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/audits",
                headers={"X-SiteLab-Token": headers["X-SiteLab-Token"]},
                json={"demo": True},
            ).status_code
            == 403
        )
        assert (
            client.post("/api/audits", headers=headers, json={"url": URL}).status_code
            == 400
        )


def test_history_lighthouse_comparison_export(tmp_path):
    path = tmp_path / "history.sqlite3"
    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        before = finished(
            client,
            client.post("/api/audits", json={"demo": True}, headers=headers).json(),
            headers,
        )
        after = finished(
            client,
            client.post(
                "/api/audits", json={"demo": True, "improved": True}, headers=headers
            ).json(),
            headers,
        )
        assert before["status"] == after["status"] == "Concluído"
        assert before["result"]["metadata"]["elapsed_ms"] is None
        for audit in (before, after):
            response = client.put(
                f"/api/audits/{audit['id']}/lighthouse",
                headers=headers,
                json=lighthouse_example(),
            )
            assert response.status_code == 200
        response = client.get(
            "/api/comparison",
            params={"before": before["id"], "after": after["id"]},
            headers=headers,
        )
        data = response.json()
        assert response.status_code == 200
        assert data["resolved"][0]["rule"] == "a11y.alt"
        assert data["compatible"]
        assert all(item["delta"] == 0 for item in data["metrics"])
        response = client.get(
            f"/api/audits/{after['id']}/report?mode=cliente&format=json&before={before['id']}",
            headers=headers,
        )
        assert response.json()["schema_version"] == 1
        assert response.json()["comparison"]["resolved"]
    with TestClient(create_app(path), base_url=BASE) as client:
        headers = session(client)
        assert len(client.get("/api/audits", headers=headers).json()) == 2
        assert client.delete("/api/audits", headers=headers).status_code == 204
        assert client.get("/api/audits", headers=headers).json() == []


def test_cancellation_and_concurrency(tmp_path):
    async def slow(_url):
        await asyncio.sleep(100)

    with TestClient(
        create_app(tmp_path / "history.sqlite3", transport=slow), base_url=BASE
    ) as client:
        headers = session(client)
        first = client.post(
            "/api/audits", json={"url": URL, "authorized": True}, headers=headers
        )
        assert first.status_code == 202
        assert (
            client.post("/api/audits", json={"demo": True}, headers=headers).status_code
            == 409
        )
        audit_id = first.json()["id"]
        assert (
            client.post(f"/api/audits/{audit_id}/cancel", headers=headers).json()[
                "status"
            ]
            == "Cancelado"
        )


def test_analysis_and_safe_export():
    body = b'<html><title>&lt;script&gt;x&lt;/script&gt;</title><h1>One</h1><h3>Three</h3><img alt=""><img src="photo.png"><input><button></button></html>'
    doc = Document(
        URL,
        200,
        [
            ("content-type", "text/html"),
            ("set-cookie", "session=private-value; Secure; HttpOnly"),
        ],
        body,
        len(body),
    )
    result = analyze(doc)
    states = {f["rule"]: f["state"] for f in result["findings"]}
    assert states["a11y.alt"] == ISSUE
    assert states["a11y.fields"] == REVIEW
    assert states["a11y.headings"] == REVIEW
    assert states["http.cookies"] == REVIEW
    assert "private-value" not in json.dumps(result)
    audit = {
        "result": result,
        "created": "2026-12-02",
        "url": URL,
        "status": "Concluído",
    }
    html, _ = report(audit, "dev", "html")
    assert "&lt;script&gt;x&lt;/script&gt;" in html
    assert "<script>" not in html
    assert "default-src 'none'" in html


def test_lighthouse_validation():
    report_data = lighthouse_example()
    report_data["audits"]["total-blocking-time"] = {"numericValue": 0}
    parsed = import_report(report_data, URL)
    assert parsed["metrics"]["TBT"]["value"] == 0
    assert "INP" not in parsed["metrics"] and "seo" not in parsed["metrics"]
    with pytest.raises(ValueError):
        import_report(report_data, "https://other.example/")


def test_reject_incompatible_migration(tmp_path):
    path = tmp_path / "incompatible.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA user_version = 99")
    with pytest.raises(RuntimeError, match="incompatível"):
        Storage(path)


def test_history_has_single_writer(tmp_path):
    path = tmp_path / "history.sqlite3"
    with TestClient(create_app(path), base_url=BASE):
        with pytest.raises(RuntimeError, match="em uso"):
            with TestClient(create_app(path), base_url=BASE):
                pass


def test_import_rejects_invalid_unicode(tmp_path):
    with TestClient(create_app(tmp_path / "history.sqlite3"), base_url=BASE) as client:
        headers = {**session(client), "Content-Type": "application/json"}
        response = client.put(
            "/api/audits/unused/lighthouse",
            headers=headers,
            content=b'{"lighthouseVersion":"\\ud800"}',
        )
        assert response.status_code == 400
