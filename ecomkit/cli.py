"""Interfaz de línea de comandos.

    ecomkit unit-economics  examples/products.csv
    ecomkit campaigns       examples/campaigns.csv --margin-pct 34.6
    ecomkit ltv             examples/orders.csv --margin-pct 34.6 --ad-spend 1500
    ecomkit creatives       examples/creatives.json --break-even-roas 2.9 --md informe.md
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from . import __version__, campaigns, creatives, ltv, report, unit_economics
from .io_utils import fmt_num, print_table, read_csv, read_json, write_csv


def _pct(v, d=2):
    return fmt_num(None if v is None else v * 100, d, "%")


def _print_errors(errors):
    if errors:
        print(f"\nOmitidos por errores ({len(errors)}):", file=sys.stderr)
        for e in errors:
            print(f"  x {e}", file=sys.stderr)


# ----------------------------------------------------------------- unit-economics
def cmd_unit(args) -> int:
    s = unit_economics.UnitSettings(
        vat_rate=args.vat, prices_include_vat=not args.prices_exclude_vat,
        payment_pct=args.payment_pct, payment_fixed=args.payment_fixed,
        platform_pct=args.platform_pct, target_margin_pct=args.target_margin,
    )
    fields, rows = read_csv(args.file)
    results, errors, summary = unit_economics.analyze(fields, rows, s)
    print_table([{
        "sku": r["sku"], "pvp": fmt_num(r["gross_price"]), "fees": fmt_num(r["fees"]),
        "contrib": fmt_num(r["contribution"]), "contrib_pct": fmt_num(r["contribution_pct"], 1, "%"),
        "be_cpa": fmt_num(r["break_even_cpa"]), "be_roas": fmt_num(r["break_even_roas"]),
        "t_roas": fmt_num(r["target_roas"]), "cpa": fmt_num(r["actual_cpa"]),
        "profit": fmt_num(r["profit_after_ads"]), "status": r["status"],
    } for r in results], [
        ("sku", "SKU"), ("pvp", "PVP"), ("fees", "Comisiones"), ("contrib", "Contrib."),
        ("contrib_pct", "% Contrib."), ("be_cpa", "CPA equil."), ("be_roas", "ROAS equil."),
        ("t_roas", f"ROAS obj. ({args.target_margin:g}%)"), ("cpa", "CPA real"),
        ("profit", "Benef. tras ads"), ("status", "Estado"),
    ])
    base = "ponderado por unidades" if summary["weighted_by_units"] else "media simple"
    print(f"\nProductos: {summary['products']} | No viables: {summary['not_viable']} | "
          f"Pierden con ads: {summary['losing_with_ads']}")
    print(f"Margen de contribución de la tienda ({base}): {fmt_num(summary['blended_contribution_pct'], 1, '%')} "
          f"-> ROAS de equilibrio global: {fmt_num(summary['blended_break_even_roas'])}")
    if summary["blended_contribution_pct"]:
        print(f"Úsalo en los otros comandos: --margin-pct {summary['blended_contribution_pct']} "
              f"/ --break-even-roas {summary['blended_break_even_roas']}")
    _print_errors(errors)
    if args.output and results:
        write_csv(args.output, results, list(results[0].keys()))
        print(f"\nGuardado en {args.output}")
    return 0


# ----------------------------------------------------------------- campaigns
def cmd_campaigns(args) -> int:
    s = campaigns.CampaignSettings(margin_pct=args.margin_pct, min_purchases=args.min_purchases,
                                   scale_buffer_pct=args.scale_buffer)
    fields, rows = read_csv(args.file)
    res = campaigns.analyze(fields, rows, s)

    def row(c):
        return {"decision": c.get("decision", ""), "campaign": c.get("campaign", ""), "channel": c["channel"],
                "spend": fmt_num(c["spend"]), "revenue": fmt_num(c["revenue"]),
                "purchases": fmt_num(c["purchases"], 0), "cpa": fmt_num(c["cpa"]),
                "roas": fmt_num(c["roas"]), "poas": fmt_num(c["poas"]), "profit": fmt_num(c["profit"])}

    cols = [("decision", "Decisión"), ("campaign", "Campaña"), ("channel", "Canal"), ("spend", "Gasto"),
            ("revenue", "Ingresos"), ("purchases", "Compras"), ("cpa", "CPA"), ("roas", "ROAS"),
            ("poas", "POAS"), ("profit", "Beneficio")]
    print(f"ROAS de equilibrio con margen de contribución {args.margin_pct:g}%: {res['break_even_roas']}\n")
    print_table([row(c) for c in res["campaigns"]] + ([row(res["totals"])] if res["totals"] else []), cols)
    print("\nPor canal:")
    print_table([row(c) for c in res["channels"]], cols[2:])
    print("\nMotivos:")
    for c in res["campaigns"]:
        print(f"  - {c['campaign']}: {c['decision']} ({c['reason']})")
    _print_errors(res["errors"])
    if args.md:
        report.write_markdown(args.md, report.campaigns_markdown(res))
        print(f"\nInforme Markdown guardado en {args.md}")
    if args.output and res["campaigns"]:
        write_csv(args.output, res["campaigns"], list(res["campaigns"][0].keys()))
        print(f"Guardado en {args.output}")
    return 0


# ----------------------------------------------------------------- ltv
def cmd_ltv(args) -> int:
    s = ltv.LtvSettings(
        margin_pct=args.margin_pct, ad_spend=args.ad_spend, max_months=args.months,
        cac_from=ltv.parse_date(args.cac_from) if args.cac_from else None,
        cac_to=ltv.parse_date(args.cac_to) if args.cac_to else None,
    )
    fields, rows = read_csv(args.file)
    res = ltv.analyze(fields, rows, s)
    sm = res["summary"]
    if not sm:
        print("No hay pedidos válidos.")
        _print_errors(res["errors"])
        return 1
    print(f"Periodo: {sm['first_date']} -> {sm['last_date']}")
    print(f"Clientes: {sm['customers']} | Pedidos: {sm['orders']} | Ingresos: {fmt_num(sm['revenue'])}")
    print(f"Ticket medio: {fmt_num(sm['aov'])} | Pedidos/cliente: {sm['orders_per_customer']} | "
          f"Repiten: {sm['repeat_rate_pct']}%")
    print(f"Ingresos por cliente: {fmt_num(sm['revenue_per_customer'])} | "
          f"LTV histórico (contribución {args.margin_pct:g}%): {fmt_num(sm['historical_ltv'])}")
    if sm["cac"] is not None:
        print(f"Clientes nuevos en el periodo de captación: {sm['new_customers']} | CAC: {fmt_num(sm['cac'])} | "
              f"LTV:CAC: {fmt_num(sm['ltv_cac'])}")
        if sm["ltv_cac"] is not None and sm["ltv_cac"] < 1:
            print("  ! Cada cliente nuevo cuesta más de lo que ha dejado hasta ahora.")
    else:
        print("(Indica --ad-spend para calcular CAC y LTV:CAC)")

    print("\nCohortes: ingresos acumulados por cliente desde su primera compra")
    month_cols = [(f"m{i}", f"M{i}") for i in range(args.months)]
    print_table([{"cohort": c["cohort"], "customers": c["customers"],
                  **{f"m{i}": fmt_num(v) for i, v in enumerate(c["cumulative_rev_per_customer"])}}
                 for c in res["cohorts"]],
                [("cohort", "Cohorte"), ("customers", "Clientes")] + month_cols)
    print("('-' = mes todavía no observado)")
    _print_errors(res["errors"])
    return 0


# ----------------------------------------------------------------- creatives
def cmd_creatives(args) -> int:
    cfg_data = read_json(args.config) if args.config else {}
    if args.break_even_roas is not None:
        cfg_data["break_even_roas"] = args.break_even_roas
    if args.target_cpa is not None:
        cfg_data["target_cpa"] = args.target_cpa
    cfg = creatives.ScoringConfig.from_dict(cfg_data)
    res = creatives.score_all(read_json(args.file), cfg)

    print_table([{
        "decision": r["decision"], "id": r["id"], "format": r["format"],
        "total": fmt_num(r["total_score"], 0), "perf": fmt_num(r["performance_score"], 0),
        "rubric": fmt_num(r["rubric_score"], 0), "roas": fmt_num(r["metrics"]["roas"]),
        "cpa": fmt_num(r["metrics"]["cpa"]), "ctr": _pct(r["metrics"]["ctr"]),
        "hook": _pct(r["metrics"]["hook_rate"], 1), "freq": fmt_num(r["metrics"]["frequency"], 1),
    } for r in res["creatives"]], [
        ("decision", "Decisión"), ("id", "ID"), ("format", "Formato"), ("total", "Total"),
        ("perf", "Rend."), ("rubric", "Rúbrica"), ("roas", "ROAS"), ("cpa", "CPA"),
        ("ctr", "CTR"), ("hook", "Hook"), ("freq", "Frec."),
    ])
    print(f"\nROAS de referencia ({res['roas_reference']}): {fmt_num(res['references']['roas'])}")
    for r in res["creatives"]:
        print(f"\n{r['decision']} · {r['id']} — {r['name']}\n  {r['reason']}")
        for a in r["actions"]:
            print(f"  -> {a}")
    _print_errors(res["errors"])
    if args.md:
        report.write_markdown(args.md, report.creatives_markdown(res))
        print(f"\nInforme Markdown guardado en {args.md}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=2, default=str)
        print(f"Resultado JSON guardado en {args.json}")
    return 0


# ----------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecomkit",
        description="Métricas de rentabilidad real y auditoría de creativos para tiendas online.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("unit-economics", help="Contribución, CPA/ROAS de equilibrio y objetivo por producto")
    p.add_argument("file")
    p.add_argument("--vat", type=float, default=21.0, help="IVA %% (defecto 21)")
    p.add_argument("--prices-exclude-vat", action="store_true", help="La columna price no incluye IVA")
    p.add_argument("--payment-pct", type=float, default=2.9, help="Comisión %% pasarela (ejemplo: 2.9)")
    p.add_argument("--payment-fixed", type=float, default=0.30, help="Comisión fija pasarela (ejemplo: 0.30)")
    p.add_argument("--platform-pct", type=float, default=0.0, help="Comisión %% plataforma/marketplace")
    p.add_argument("--target-margin", type=float, default=15.0, help="Margen neto objetivo tras ads %% (defecto 15)")
    p.add_argument("-o", "--output", help="Guardar resultados en CSV")
    p.set_defaults(func=cmd_unit)

    p = sub.add_parser("campaigns", help="Rentabilidad real y decisión por campaña y canal")
    p.add_argument("file")
    p.add_argument("--margin-pct", type=float, required=True,
                   help="Margen de contribución %% sobre ingresos con IVA (lo da unit-economics)")
    p.add_argument("--min-purchases", type=int, default=5, help="Compras mínimas para decidir (defecto 5)")
    p.add_argument("--scale-buffer", type=float, default=20.0,
                   help="%% sobre el ROAS de equilibrio para recomendar escalar (defecto 20)")
    p.add_argument("--md", help="Guardar informe en Markdown")
    p.add_argument("-o", "--output", help="Guardar resultados en CSV")
    p.set_defaults(func=cmd_campaigns)

    p = sub.add_parser("ltv", help="LTV histórico, CAC, LTV:CAC y cohortes")
    p.add_argument("file")
    p.add_argument("--margin-pct", type=float, required=True, help="Margen de contribución %%")
    p.add_argument("--ad-spend", type=float, help="Gasto en adquisición del periodo (para CAC)")
    p.add_argument("--cac-from", help="Inicio del periodo de captación AAAA-MM-DD")
    p.add_argument("--cac-to", help="Fin del periodo de captación AAAA-MM-DD")
    p.add_argument("--months", type=int, default=6, help="Meses de cohorte a mostrar (defecto 6)")
    p.set_defaults(func=cmd_ltv)

    p = sub.add_parser("creatives", help="Puntuación y decisión por creativo (JSON)")
    p.add_argument("file")
    p.add_argument("--break-even-roas", type=float, help="ROAS de equilibrio (recomendado)")
    p.add_argument("--target-cpa", type=float, help="CPA objetivo para cortar creativos sin ventas")
    p.add_argument("--config", help="JSON con pesos y umbrales (ver examples/scoring_config.json)")
    p.add_argument("--md", help="Guardar informe en Markdown")
    p.add_argument("--json", help="Guardar resultado completo en JSON")
    p.set_defaults(func=cmd_creatives)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
