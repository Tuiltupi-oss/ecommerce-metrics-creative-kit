"""Generación de informes en Markdown (para guardar, compartir con el equipo o pegar en Notion)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .io_utils import fmt_num


def _pct(v, d=2):
    return fmt_num(None if v is None else v * 100, d, "%")


def _md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def creatives_markdown(result: dict, title: str = "Auditoría de creativos") -> str:
    refs = result["references"]
    lines = [
        f"# {title}",
        f"_Generado el {date.today().isoformat()} con ecommerce-metrics-creative-kit._",
        "",
        "## Referencias usadas",
        f"- Hook rate mediano: {_pct(refs['hook_rate'])} · Hold rate mediano: {_pct(refs['hold_rate'])}",
        f"- CTR mediano: {_pct(refs['ctr'])} · CVR mediana: {_pct(refs['cvr'])}",
        f"- ROAS de referencia ({result['roas_reference']}): {fmt_num(refs['roas'])}",
        "",
        "## Ranking y decisión",
        _md_table(
            ["Decisión", "ID", "Creativo", "Total", "Rend.", "Rúbrica", "ROAS", "CPA", "CTR", "Hook"],
            [[r["decision"], r["id"], r["name"], fmt_num(r["total_score"], 0),
              fmt_num(r["performance_score"], 0), fmt_num(r["rubric_score"], 0),
              fmt_num(r["metrics"]["roas"]), fmt_num(r["metrics"]["cpa"]),
              _pct(r["metrics"]["ctr"]), _pct(r["metrics"]["hook_rate"], 1)]
             for r in result["creatives"]],
        ),
        "",
        "## Acciones por creativo",
    ]
    for r in result["creatives"]:
        lines.append(f"\n### {r['decision']} · {r['id']} — {r['name']}")
        lines.append(f"- Motivo: {r['reason']}")
        if r["angle"]:
            lines.append(f"- Ángulo: {r['angle']}")
        for a in r["actions"]:
            lines.append(f"- {a}")
    if result["errors"]:
        lines += ["", "## Creativos omitidos por errores"] + [f"- {e}" for e in result["errors"]]
    lines += ["", "---", "Puntuaciones relativas a esta cuenta (50 = referencia). "
              "Metodología: docs/metodologia.md · Rúbrica: docs/rubrica-creativos.md"]
    return "\n".join(lines) + "\n"


def campaigns_markdown(result: dict) -> str:
    lines = [
        "# Rentabilidad por campaña",
        f"_Generado el {date.today().isoformat()} · ROAS de equilibrio: {result['break_even_roas']}_",
        "",
        "## Campañas",
        _md_table(
            ["Decisión", "Campaña", "Canal", "Gasto", "Ingresos", "ROAS", "POAS", "Beneficio", "Motivo"],
            [[c["decision"], c["campaign"], c["channel"], fmt_num(c["spend"]), fmt_num(c["revenue"]),
              fmt_num(c["roas"]), fmt_num(c["poas"]), fmt_num(c["profit"]), c["reason"]]
             for c in result["campaigns"]],
        ),
        "",
        "## Canales",
        _md_table(
            ["Canal", "Gasto", "Ingresos", "ROAS", "POAS", "Beneficio"],
            [[c["channel"], fmt_num(c["spend"]), fmt_num(c["revenue"]), fmt_num(c["roas"]),
              fmt_num(c["poas"]), fmt_num(c["profit"])] for c in result["channels"]],
        ),
    ]
    return "\n".join(lines) + "\n"


def write_markdown(path, text: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
