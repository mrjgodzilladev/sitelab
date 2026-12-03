"""Compare equivalent observations and export portable reports."""

import json
from html import escape

from .analyzers import APPROVED, ISSUE, REVIEW


def compare(before, after):
    a, b = before["result"], after["result"]

    def index(result):
        return {
            (f["rule"], f["category"], f["resource"]): f for f in result["findings"]
        }

    old, new = index(a), index(b)
    changes = {
        "resolved": [],
        "new": [],
        "persistent": [],
        "missing": [],
        "metrics": [],
        "configuration": [],
        "compatible": False,
    }
    attention = {ISSUE, REVIEW}
    for key in sorted(old.keys() | new.keys()):
        previous, current = old.get(key), new.get(key)
        if previous is None or current is None:
            changes["missing"].append(current or previous)
            continue
        if previous["state"] in attention and current["state"] == APPROVED:
            changes["resolved"].append(current)
        if current["state"] in attention:
            if previous["state"] in attention:
                changes["persistent"].append(current)
            elif previous["state"] == APPROVED:
                changes["new"].append(current)
            else:
                changes["missing"].append(current)
        elif previous["state"] in attention and current["state"] != APPROVED:
            changes["missing"].append(previous)
    la, lb = a.get("lighthouse", {}), b.get("lighthouse", {})
    keys = ("version", "conditions", "environment", "final_url")
    changes["configuration"] = [
        {"field": key, "before": la.get(key), "after": lb.get(key)}
        for key in keys
        if la.get(key) != lb.get(key)
    ]
    changes["compatible"] = bool(
        la
        and lb
        and la.get("conditions")
        and la.get("environment")
        and not changes["configuration"]
    )
    ma, mb = la.get("metrics", {}), lb.get("metrics", {})
    for name in sorted(ma.keys() | mb.keys()):
        v0, v1 = ma.get(name), mb.get(name)
        changes["metrics"].append(
            {
                "name": name,
                "before": v0,
                "after": v1,
                "delta": round(v1["value"] - v0["value"], 4)
                if changes["compatible"] and v0 and v1
                else None,
            }
        )
    return changes


def report(audit, mode, format_, comparison=None):
    result = audit["result"]
    payload = {
        "schema_version": 1,
        "mode": mode,
        "audit": audit,
        "comparison": comparison,
    }
    findings = result["findings"]
    if mode == "cliente":
        findings = sorted(
            (f for f in findings if f["state"] in {ISSUE, REVIEW}),
            key=lambda f: f["state"] != ISSUE,
        )[:12]
    if format_ == "json":
        if mode == "cliente":
            payload["audit"] = {
                key: audit[key]
                for key in ("id", "url", "created", "status", "demo")
                if key in audit
            }
            payload["audit"]["priorities"] = [
                {
                    "title": f["title"],
                    "state": f["state"],
                    "impact": f["client"],
                    "action": f["recommendation"],
                }
                for f in findings
            ]
            if comparison:
                payload["comparison"] = {
                    **comparison,
                    **{
                        key: [
                            {"title": finding["title"], "state": finding["state"]}
                            for finding in comparison[key]
                        ]
                        for key in ("resolved", "new", "persistent", "missing")
                    },
                }
        return json.dumps(payload, ensure_ascii=False, indent=2), "application/json"
    sections = [
        (
            "Página inspecionada",
            f"{audit['url']} · {audit['created']} · {audit['status']}",
        ),
        (
            "Resumo",
            f"{sum(f['state'] == ISSUE for f in result['findings'])} problemas observados e "
            f"{sum(f['state'] == REVIEW for f in result['findings'])} verificações para revisão.",
        ),
    ]
    for finding in findings:
        body = f"{finding['state']} · {finding['client']} {finding['recommendation']}"
        if mode == "dev":
            body += f"\n{finding['rule']} · {finding['resource']}\n{finding['evidence']}\n{finding['limitation']}"
        sections.append((finding["title"], body))
    if mode == "dev":
        sections.append(
            (
                "Coleta HTTP",
                json.dumps(result["metadata"], ensure_ascii=False, indent=2),
            )
        )
    if result.get("lighthouse"):
        lighthouse = result["lighthouse"]
        if mode == "dev":
            sections.append(
                (
                    "Execução do Lighthouse",
                    json.dumps(
                        {
                            key: lighthouse[key]
                            for key in (
                                "version",
                                "conditions",
                                "environment",
                                "opportunities",
                            )
                        },
                        ensure_ascii=False,
                        indent=2,
                    ),
                )
            )
        metric_lines = [
            f"{label} · {metric['value']} {metric['unit']}"
            for label, metric in result["lighthouse"]["metrics"].items()
        ]
        sections.append(
            (
                "Métricas Lighthouse de laboratório",
                "\n".join(metric_lines) or "Sem métricas importáveis.",
            )
        )
    if comparison:

        def display_metric(metric):
            return (
                f"{metric['value']} {metric['unit']}".strip() if metric else "ausente"
            )

        sections.append(
            (
                "Comparação",
                "\n".join(
                    f"{label} · {len(comparison[key])}"
                    for key, label in (
                        ("resolved", "Resolvidos"),
                        ("new", "Novos"),
                        ("persistent", "Persistentes"),
                        ("missing", "Ausentes"),
                    )
                ),
            )
        )
        sections.append(
            (
                "Antes e depois",
                "\n".join(
                    f"{m['name']} · {display_metric(m['before'])} → {display_metric(m['after'])}"
                    for m in comparison["metrics"]
                )
                or "Sem métricas de laboratório para comparar.",
            )
        )
        if not comparison["compatible"]:
            sections.append(
                (
                    "Comparabilidade",
                    "As condições disponíveis não sustentam deltas de laboratório.",
                )
            )
        if mode == "dev" and comparison["configuration"]:
            sections.append(
                (
                    "Configurações diferentes",
                    json.dumps(
                        comparison["configuration"], ensure_ascii=False, indent=2
                    ),
                )
            )
    sections.append(
        (
            "Limitações e referências",
            "A análise estática examina a resposta HTTP e o HTML recebido. "
            "As métricas Lighthouse descrevem uma execução de laboratório. Verifique contexto, navegação "
            "e acessibilidade com revisão humana. Referências: https://developer.chrome.com/docs/lighthouse/ "
            "e https://www.w3.org/WAI/standards-guidelines/wcag/",
        )
    )
    if format_ == "md":
        # Indented code blocks keep every external value literal, including HTML and Markdown links.
        def literal(value):
            return "\n".join("    " + line for line in value.splitlines())

        return "# Relatório SiteLab\n\n" + "\n\n".join(
            f"## Resultado\n\n{literal(title)}\n\n{literal(body)}"
            for title, body in sections
        ) + "\n", "text/markdown"
    content = "".join(
        f"<section><h2>{escape(title)}</h2><p>{escape(body)}</p></section>"
        for title, body in sections
    )
    return (
        """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Relatório SiteLab</title><style>
body{font:16px/1.55 system-ui;margin:40px auto;padding:0 24px;max-width:850px;color:#002336}
h1{border-bottom:4px solid #F06F1B;padding-bottom:16px}h2{font-size:18px}p{white-space:pre-wrap;overflow-wrap:anywhere}
section{border-bottom:1px solid #ccdce1;padding:6px 0;break-inside:avoid}@media print{body{margin:0;padding:0}}
</style><h1>Relatório SiteLab</h1>"""
        + content
        + "</html>",
        "text/html",
    )
