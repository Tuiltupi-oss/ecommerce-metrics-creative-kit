"""Rentabilidad real por campaña y canal.

El ROAS bruto dice cuánto se factura por euro invertido, no cuánto se gana. Aquí cada campaña
se evalúa con el margen de contribución de la tienda (sale de `unit-economics`):

    contribución  = ingresos * margen_contribución%        (antes de anuncios)
    beneficio     = contribución - gasto
    POAS          = contribución / gasto                   (>1 = gana dinero; 1 = equilibrio)
    ROAS equil.   = 1 / margen_contribución%

Decisión por campaña (umbrales configurables):
    DATOS INSUFICIENTES  menos de `min_purchases` compras y sin gasto excesivo
    PAUSAR               ROAS < 80 % del equilibrio, o ha gastado lo de `min_purchases` ventas sin lograrlas
    OPTIMIZAR            ROAS entre 80 % y 100 % del equilibrio
    MANTENER             ROAS entre equilibrio y equilibrio * (1 + margen de escalado)
    ESCALAR              ROAS por encima de equilibrio * (1 + margen de escalado)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .io_utils import num_field, require_columns, safe_div

REQUIRED_COLUMNS = ("campaign", "spend", "purchases", "revenue")
SUM_FIELDS = ("spend", "impressions", "clicks", "purchases", "revenue")


@dataclass
class CampaignSettings:
    margin_pct: float = 35.0       # margen de contribución sobre ingresos con IVA (de unit-economics)
    min_purchases: int = 5         # compras mínimas para juzgar una campaña
    scale_buffer_pct: float = 20.0 # colchón sobre el equilibrio para recomendar escalar
    pause_ratio: float = 0.8       # por debajo de este % del equilibrio -> pausar


def _metrics(d: dict, s: CampaignSettings) -> dict:
    m = s.margin_pct / 100
    contribution = d["revenue"] * m
    return {
        "ctr": safe_div(d.get("clicks"), d.get("impressions")),
        "cpc": safe_div(d["spend"], d.get("clicks")),
        "cpm": None if not d.get("impressions") else d["spend"] / d["impressions"] * 1000,
        "cvr": safe_div(d["purchases"], d.get("clicks")),
        "cpa": safe_div(d["spend"], d["purchases"]),
        "aov": safe_div(d["revenue"], d["purchases"]),
        "roas": safe_div(d["revenue"], d["spend"]),
        "contribution": contribution,
        "profit": contribution - d["spend"],
        "poas": safe_div(contribution, d["spend"]),
    }


def _decide(d: dict, metrics: dict, s: CampaignSettings, account_aov) -> tuple[str, str]:
    be_roas = 100 / s.margin_pct
    roas = metrics["roas"] or 0.0
    if d["purchases"] < s.min_purchases:
        # ¿Ya ha gastado lo que costarían `min_purchases` ventas en equilibrio?
        if account_aov:
            be_cpa = account_aov * s.margin_pct / 100
            if d["spend"] >= be_cpa * s.min_purchases and roas < be_roas:
                return "PAUSAR", f"gastó {d['spend']:.0f} (≈{s.min_purchases} CPA de equilibrio) sin rentabilizar"
        return "DATOS INSUFICIENTES", f"{d['purchases']:.0f} compras (< {s.min_purchases})"
    ratio = roas / be_roas
    if ratio < s.pause_ratio:
        return "PAUSAR", f"ROAS {roas:.2f} muy por debajo del equilibrio {be_roas:.2f}"
    if ratio < 1:
        return "OPTIMIZAR", "cerca del equilibrio: revisa creativos, segmentación u oferta"
    if ratio < 1 + s.scale_buffer_pct / 100:
        return "MANTENER", "rentable pero con poco colchón para escalar"
    return "ESCALAR", f"ROAS {roas:.2f} ≥ {be_roas * (1 + s.scale_buffer_pct / 100):.2f}; sube presupuesto gradualmente"


def analyze(fieldnames, rows, settings: CampaignSettings | None = None) -> dict:
    s = settings or CampaignSettings()
    if not 0 < s.margin_pct < 100:
        raise ValueError("margin_pct debe estar entre 0 y 100 (calcúlalo con `unit-economics`)")
    require_columns(fieldnames, REQUIRED_COLUMNS, hint="Mira examples/campaigns.csv.")

    parsed, errors = [], []
    for line, row in enumerate(rows, start=2):
        if not any(str(v).strip() for v in row.values()):
            continue
        try:
            d = {"campaign": (row.get("campaign") or "").strip() or f"fila {line}",
                 "channel": (row.get("channel") or "").strip() or "sin canal"}
            for f in SUM_FIELDS:
                d[f] = num_field(row, f, line, 0.0) if f in fieldnames else None
                if d[f] is not None and d[f] < 0:
                    raise ValueError(f"Fila {line}, columna '{f}': valor negativo")
            parsed.append(d)
        except ValueError as exc:
            errors.append(str(exc))

    total_rev = sum(d["revenue"] for d in parsed)
    total_pur = sum(d["purchases"] for d in parsed)
    account_aov = safe_div(total_rev, total_pur)

    campaigns = []
    for d in parsed:
        m = _metrics(d, s)
        decision, reason = _decide(d, m, s, account_aov)
        campaigns.append({**d, **m, "decision": decision, "reason": reason})
    campaigns.sort(key=lambda c: c["profit"], reverse=True)

    channels_raw = defaultdict(lambda: {f: 0.0 for f in SUM_FIELDS})
    for d in parsed:
        for f in SUM_FIELDS:
            if d[f] is not None:
                channels_raw[d["channel"]][f] += d[f]
    channels = [{"channel": ch, **v, **_metrics(v, s)} for ch, v in channels_raw.items()]
    channels.sort(key=lambda c: c["profit"], reverse=True)

    totals = None
    if parsed:
        t = {f: sum(d[f] or 0 for d in parsed) for f in SUM_FIELDS}
        totals = {"campaign": "TOTAL", "channel": "", **t, **_metrics(t, s)}

    return {
        "campaigns": campaigns,
        "channels": channels,
        "totals": totals,
        "break_even_roas": round(100 / s.margin_pct, 2),
        "errors": errors,
    }
