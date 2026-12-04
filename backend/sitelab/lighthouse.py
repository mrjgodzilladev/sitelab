"""Import a bounded subset of a Lighthouse Result, preserving provenance."""

import math
from urllib.parse import urlsplit

from .analyzers import display_url
from .security import normalize

METRICS = {
    "first-contentful-paint": ("FCP", "ms"),
    "largest-contentful-paint": ("LCP", "ms"),
    "cumulative-layout-shift": ("CLS", ""),
    "total-blocking-time": ("TBT", "ms"),
    "speed-index": ("Speed Index", "ms"),
}


def number(value, minimum=0, maximum=1e12):
    return (
        type(value) in (int, float)
        and minimum <= value <= maximum
        and math.isfinite(value)
    )


def mapping(value):
    return value if isinstance(value, dict) else {}


def import_report(data, target):
    data = mapping(data)
    version = data.get("lighthouseVersion")
    if not isinstance(version, str) or not version[:1].isdigit() or len(version) > 40:
        raise ValueError("Versão Lighthouse inválida.")
    final = (
        data.get("finalDisplayedUrl")
        or data.get("finalUrl")
        or data.get("mainDocumentUrl")
    )
    requested = data.get("requestedUrl")
    if not isinstance(final, str) or not isinstance(requested, str):
        raise ValueError("O relatório precisa informar as URLs solicitada e final.")
    if normalize(final) != normalize(target):
        raise ValueError("A URL final do Lighthouse difere da página auditada.")
    requested = normalize(requested)
    if not isinstance(data.get("categories"), dict) or not isinstance(
        data.get("audits"), dict
    ):
        raise ValueError("As categorias e auditorias do Lighthouse são obrigatórias.")
    metrics = {}
    for key in ("performance", "accessibility", "best-practices", "seo"):
        score = mapping(data["categories"].get(key)).get("score")
        if number(score, 0, 1):
            metrics[key] = {"value": round(score * 100, 2), "unit": "pontos"}
    opportunities: list[dict] = []
    for key, raw in data["audits"].items():
        audit = mapping(raw)
        if key in METRICS:
            value = audit.get("numericValue")
            label, unit = METRICS[key]
            if number(value):
                metrics[label] = {"value": value, "unit": unit}
        detail = mapping(audit.get("details"))
        if len(opportunities) < 30 and detail.get("type") == "opportunity":
            opportunities.append(
                {
                    "id": key[:120],
                    "title": str(audit.get("title", key))[:200],
                    "evidence": str(audit.get("displayValue") or "")[:250],
                    "estimated_ms": detail.get("overallSavingsMs")
                    if number(detail.get("overallSavingsMs"))
                    else None,
                }
            )
    settings = mapping(data.get("configSettings"))
    conditions = {}
    for key in ("formFactor", "throttlingMethod", "locale"):
        if isinstance(settings.get(key), str):
            conditions[key] = settings[key][:80]
    for key in ("screenEmulation", "throttling"):
        conditions.update(
            {
                f"{key}.{k}": v
                for k, v in list(mapping(settings.get(key)).items())[:30]
                if type(v) is bool or number(v)
            }
        )
    return {
        "version": version,
        "requested_url": display_url(requested),
        "final_url": display_url(final),
        "conditions": conditions,
        "metrics": metrics,
        "opportunities": opportunities,
        "environment": {
            key: data["environment"][key][:240]
            for key in ("hostUserAgent", "networkUserAgent")
            if isinstance(mapping(data.get("environment")).get(key), str)
        },
        "source": "Lighthouse importado · laboratório",
        "origin": urlsplit(final).netloc,
    }
