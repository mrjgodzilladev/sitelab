"""Compare equivalent observations and export portable reports."""

import json
from collections import defaultdict
from html import escape

from .analyzers import APPROVED, ISSUE, REVIEW


def compare(before, after):
    a, b = before["result"], after["result"]

    changes = evolution(a, b)
    la, lb = a.get("lighthouse", {}), b.get("lighthouse", {})
    keys = ("version", "conditions", "environment", "requested_url", "final_url")
    lighthouse_configuration = [
        {"field": key, "before": la.get(key), "after": lb.get(key)}
        for key in keys
        if la.get(key) != lb.get(key)
    ]
    changes["compatible"] = bool(
        la
        and lb
        and la.get("conditions")
        and la.get("environment")
        and not lighthouse_configuration
    )
    changes["configuration"] += lighthouse_configuration
    ma, mb = la.get("metrics", {}), lb.get("metrics", {})
    for name in sorted(ma.keys() | mb.keys()):
        v0, v1 = ma.get(name), mb.get(name)
        changes["metrics"].append(
            {
                "name": name,
                "before": v0,
                "after": v1,
                "delta": round(v1["value"] - v0["value"], 4)
                if changes["compatible"] and v0 and v1 and v0.get("unit") == v1.get("unit")
                else None,
            }
        )
    return changes


CHANGE_LABELS = {
    "resolved": "Resolvidos",
    "new": "Novos",
    "persistent": "Persistentes",
    "regressed": "Regredidos",
    "changed": "Alterados",
    "missing": "Inconclusivos",
}


def finding_key(item, page):
    rule = item["rule"]
    return (
        page,
        rule,
        item["category"],
        item.get("identity")
        if rule.endswith(".element")
        else item.get("resource", "documento"),
    )


def evolution(a, b):
    def observations(result):
        index = defaultdict(list)
        ambiguous = []
        pages = result.get("pages")
        results = (
            [(p["url"], p["result"]) for p in pages if p["result"]]
            if pages is not None
            else [(result["metadata"]["final_url"], result)]
        )
        for page, data in results:
            findings = data["findings"]
            present = {finding_key(item, page) for item in findings}
            checked_links = [
                {
                    "rule": "links.broken",
                    "category": "Links",
                    "version": 1,
                    "resource": link["url"],
                    "state": APPROVED,
                    "evidence": f"HTTP {link['http_status']}",
                }
                for link in data.get("resources", [])
                if link.get("kind") == "Link"
                and link.get("same_origin")
                and not link.get("has_query")
                and 200 <= (link.get("http_status") or 0) < 300
            ]
            for item in (
                findings
                + checked_links
                + [
                    check
                    for check in data.get("element_checks", [])
                    if finding_key(check, page) not in present
                ]
            ):
                address = item.get("url", data["metadata"]["final_url"])
                key = finding_key(item, page) + (address,)
                item = {**item, "url": address, "page": page}
                if (
                    data["metadata"].get("status") is not None
                    and not 200 <= data["metadata"]["status"] < 300
                    and not item["rule"].startswith("http.")
                ):
                    continue
                if key[-2] is None:
                    ambiguous.append(
                        {**item, "comparison_reason": "Identidade do elemento ambígua."}
                    )
                else:
                    index[key].append(item)
        return index, ambiguous

    old, ambiguous_before = observations(a)
    new, ambiguous_after = observations(b)
    changes: dict[str, list[dict]] = {key: [] for key in CHANGE_LABELS}
    configuration: list[dict] = []
    method_before = a.get("configuration", {}).get("static_version")
    method_after = b.get("configuration", {}).get("static_version")
    method_changed = (
        method_before is not None
        and method_after is not None
        and method_before != method_after
    )
    if method_changed:
        configuration.append(
            {"field": "static_version", "before": method_before, "after": method_after}
        )
    changes["missing"].extend(ambiguous_before + ambiguous_after)
    attention = {ISSUE, REVIEW}
    for key in sorted(old.keys() | new.keys()):
        previous, current = old.get(key, []), new.get(key, [])
        candidates = [item for item in previous + current if item["state"] in attention]
        if not candidates:
            continue
        if method_changed:
            changes["missing"].append(
                {**candidates[-1], "comparison_reason": "Metodologia estática mudou."}
            )
            continue
        if len(previous) != 1 or len(current) != 1:
            changes["missing"].append(
                {
                    **candidates[-1],
                    "comparison_reason": "Evidência correspondente ausente ou duplicada.",
                }
            )
            continue
        first, last = previous[0], current[0]
        if first.get("version", 1) != last.get("version", 1):
            changes["missing"].append(
                {**candidates[-1], "comparison_reason": "Versão da regra mudou."}
            )
            configuration.append(
                {
                    "field": last["rule"],
                    "before": first.get("version", 1),
                    "after": last.get("version", 1),
                }
            )
        elif first["state"] in attention and last["state"] == APPROVED:
            changes["resolved"].append(
                {
                    **first,
                    **last,
                    "previous_evidence": first.get("evidence"),
                    "evidence": last.get(
                        "evidence",
                        "O mesmo elemento aprovou a regra na sessão posterior.",
                    ),
                }
            )
        elif first["state"] == APPROVED and last["state"] in attention:
            changes["new"].append(last)
        elif first["state"] in attention and last["state"] in attention:
            group = (
                "regressed"
                if first["state"] == REVIEW and last["state"] == ISSUE
                else (
                    "changed"
                    if (first["state"], first["evidence"])
                    != (last["state"], last["evidence"])
                    else "persistent"
                )
            )
            changes[group].append(last)
        else:
            changes["missing"].append(
                {
                    **candidates[-1],
                    "comparison_reason": "Estados sem cobertura equivalente.",
                }
            )
    return {
        **changes,
        "metrics": [],
        "configuration": configuration,
        "compatible": False,
    }


def report(
    audit,
    mode,
    format_,
    comparison=None,
    *,
    identity="",
    notes="",
    sections_selected=None,
):
    result = audit["result"]
    payload = {
        "schema_version": 1,
        "mode": mode,
        "audit": audit,
        "comparison": comparison,
        "identity": identity,
        "notes": notes,
    }
    findings = (
        result["findings"]
        if "pages" not in result
        else [
            finding
            for page in result["pages"]
            if page["result"]
            for finding in page["result"]["findings"]
        ]
    )
    all_findings = findings
    if mode == "cliente":
        findings = sorted(
            (f for f in findings if f["state"] in {ISSUE, REVIEW}),
            key=lambda f: f["state"] != ISSUE,
        )[:12]
    include = (
        {"findings", "coverage", "metrics"}
        if sections_selected is None
        else set(sections_selected)
    )
    if format_ == "json":
        visible = dict(result)
        if comparison:
            payload["comparison"] = dict(comparison)
        if "findings" not in include:
            visible.pop("findings", None)
            visible.pop("element_checks", None)
            if comparison:
                payload["comparison"].update({key: [] for key in CHANGE_LABELS})
            if "pages" in visible:
                visible["pages"] = [
                    {
                        **page,
                        "result": {
                            key: value
                            for key, value in page["result"].items()
                            if key not in {"findings", "element_checks"}
                        }
                        if page["result"]
                        else None,
                    }
                    for page in visible["pages"]
                ]
        if "coverage" not in include:
            for key in ("metadata", "pages", "limits", "duplicate_groups", "resources"):
                visible.pop(key, None)
        if "metrics" not in include:
            visible.pop("lighthouse", None)
            if comparison:
                payload["comparison"]["metrics"] = []
        payload["audit"] = {**audit, "result": visible}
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
                if "findings" in include
            ]
            if comparison and "findings" in include:
                payload["comparison"] = {
                    **payload["comparison"],
                    **{
                        key: [
                            {"title": finding["title"], "state": finding["state"]}
                            for finding in comparison[key]
                        ]
                        for key in CHANGE_LABELS
                    },
                }
        return json.dumps(payload, ensure_ascii=False, indent=2), "application/json"
    title = {
        "dev": "Relatório técnico",
        "cliente": "Relatório executivo",
        "evolucao": "Relatório de evolução",
    }[mode]
    sections = [
        (
            "Página inspecionada",
            f"{audit['url']} · {audit['created']} · {audit['status']}",
        ),
        (
            "Resumo",
            f"{sum(f['state'] == ISSUE for f in all_findings)} problemas observados e "
            f"{sum(f['state'] == REVIEW for f in all_findings)} verificações para revisão.",
        ),
        (
            "Metodologia",
            "Regras versionadas aplicadas à resposta HTTP e ao HTML recebido. "
            "A cobertura registra páginas observadas e limites atingidos. "
            "A comparação exige evidência equivalente. Lacunas ficam inconclusivas.",
        ),
    ]
    if mode == "cliente" and "findings" in include:
        sections.append(
            (
                "Prioridades",
                f"{len(findings)} observações selecionadas para revisão, com problemas observados primeiro.",
            )
        )
    if identity:
        sections.insert(0, ("Identidade", identity))
    if notes:
        sections.append(("Observações", notes))
    if "pages" in result and "coverage" in include:
        sections.append(
            (
                "Cobertura do rastreamento",
                "\n".join(
                    [
                        f"{page['url']} · {page['error'] or page['result']['metadata']['status']}"
                        for page in result["pages"]
                    ]
                    + result["limits"]
                ),
            )
        )
    for finding in findings if "findings" in include else []:
        body = f"{finding['state']} · {finding['client']} {finding['recommendation']}"
        if mode == "dev":
            provenance = f"{finding.get('source', 'Coleta estática')} · regra v{finding.get('version', 1)}"
            body += f"\n{provenance}"
            body += f"\n{finding.get('url', audit['url'])} · {finding['rule']} · {finding['resource']}\n{finding['evidence']}\n{finding['limitation']}"
        sections.append((finding["title"], body))
    if mode != "cliente" and "coverage" in include:
        sections.append(
            (
                "Coleta HTTP",
                json.dumps(result["metadata"], ensure_ascii=False, indent=2),
            )
        )
    if "metrics" in include and result.get("lighthouse"):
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
                    for key, label in CHANGE_LABELS.items()
                ),
            )
        )
        if "findings" in include and mode != "cliente":
            for group, label in CHANGE_LABELS.items():
                if comparison[group]:
                    sections.append(
                        (
                            label,
                            "\n".join(
                                f"{item.get('url', audit['url'])} · {item['rule']} · {item['title']} · "
                                f"{item.get('comparison_reason', item['evidence'])}"
                                for item in comparison[group]
                            ),
                        )
                    )
        if "metrics" in include:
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
        if mode != "cliente" and comparison["configuration"]:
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

        return f"# SiteLab · {title}\n\n" + "\n\n".join(
            f"## Resultado\n\n{literal(label)}\n\n{literal(body)}"
            for label, body in sections
        ) + "\n", "text/markdown"
    content = "".join(
        f"<section><h2>{escape(label)}</h2><p>{escape(body)}</p></section>"
        for label, body in sections
    )
    return (
        """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Relatório SiteLab</title><style>
body{font:16px/1.55 system-ui;margin:40px auto;padding:0 24px;max-width:850px;color:#002336}
h1{border-bottom:4px solid #F06F1B;padding-bottom:16px}h2{font-size:18px}p{white-space:pre-wrap;overflow-wrap:anywhere}
section{border-bottom:1px solid #ccdce1;padding:6px 0;break-inside:avoid}@media print{body{margin:0;padding:0}}
</style>"""
        + f"<main><h1>{escape(title)} · SiteLab</h1>"
        + content
        + "</main>"
        + "</html>",
        "text/html",
    )
