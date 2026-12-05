"""Auditoría y puntuación estructurada de creativos de anuncios.

Combina dos fuentes:

1. RENDIMIENTO (datos de la plataforma), por etapa del embudo del anuncio:
       hook rate  = reproducciones de 3 s / impresiones        (solo vídeo: ¿para el scroll?)
       hold rate  = thruplays / reproducciones de 3 s          (solo vídeo: ¿retiene?)
       CTR        = clics / impresiones                        (¿genera interés por la oferta?)
       CVR        = compras / clics                            (¿la promesa encaja con la web?)
       ROAS       = ingresos / gasto                           (¿es rentable?)

   Cada métrica se puntúa 0-100 en RELATIVO: 50 = igual que la referencia, 100 = el doble o más.
       referencia de hook/hold/CTR/CVR = mediana de los creativos analizados con datos suficientes
       referencia del ROAS             = ROAS de equilibrio (de `unit-economics`), o la mediana si no se da
   No se usan "benchmarks del sector": cada cuenta se compara consigo misma.

2. RÚBRICA CUALITATIVA (revisión humana, 1-5; ver docs/rubrica-creativos.md):
       hook, value_prop, social_proof, cta, format_fit

   Puntuación total = peso_rendimiento * rendimiento + peso_rúbrica * rúbrica (por defecto 70/30).

DECISIÓN (umbrales configurables en examples/scoring_config.json):
    TESTEAR MÁS  pocos datos (impresiones o compras bajo el mínimo) y aún no ha gastado de más
    PAUSAR       ROAS < 80 % del equilibrio con datos suficientes, o 0 compras habiendo gastado
                 `kill_spend_multiplier` × CPA objetivo
    ITERAR       ROAS entre 80 % y 120 % del equilibrio: se indica el cuello de botella a mejorar
    REFRESCAR    rentable pero con fatiga (frecuencia alta o CTR cayendo): nueva versión del mismo ángulo
    ESCALAR      ROAS ≥ 120 % del equilibrio y sin fatiga
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields

from .io_utils import median, safe_div

RUBRIC_ITEMS = ("hook", "value_prop", "social_proof", "cta", "format_fit")

RUBRIC_ADVICE = {
    "hook": "Refuerza los 2-3 primeros segundos: problema visible, movimiento o texto en pantalla que pare el scroll.",
    "value_prop": "Deja claro qué es, para quién y por qué es mejor en una frase; muestra el producto en uso.",
    "social_proof": "Añade prueba: reseñas reales, UGC, número de valoraciones verificable o demostración.",
    "cta": "Cierra con una llamada a la acción explícita y un motivo para actuar ahora (oferta, envío, stock).",
    "format_fit": "Adapta al formato: vertical 9:16, subtítulos, zonas seguras y estética nativa de la plataforma.",
}

STAGE_ADVICE = {
    "hook_rate": "Pocos paran el scroll: prueba otro arranque (gancho, primer plano, texto) manteniendo el resto.",
    "hold_rate": "Paran pero no se quedan: acorta, sube el ritmo y muestra el beneficio antes.",
    "ctr": "Lo ven pero no hacen clic: revisa la oferta, el CTA y si queda claro qué se vende.",
    "cvr": "Hacen clic pero no compran: revisa coherencia anuncio-landing, precio, envío y confianza en la web.",
}

METRIC_LABELS = {"hook_rate": "Hook", "hold_rate": "Hold", "ctr": "CTR", "cvr": "CVR", "roas": "ROAS"}


@dataclass
class ScoringConfig:
    break_even_roas: float | None = None   # de `unit-economics`; recomendado
    target_cpa: float | None = None        # para la regla de corte por gasto sin ventas
    weights: dict = field(default_factory=lambda: {
        "hook_rate": 15, "hold_rate": 10, "ctr": 20, "cvr": 20, "roas": 35})
    performance_weight: float = 0.7        # el resto es la rúbrica cualitativa
    min_impressions: int = 1000            # para fiarse de hook/hold/CTR
    min_clicks: int = 100                  # para fiarse de la CVR
    min_purchases: int = 3                 # para fiarse del ROAS
    kill_spend_multiplier: float = 2.0     # 0 compras tras gastar 2 × CPA objetivo -> pausar
    scale_ratio: float = 1.2               # ROAS / equilibrio para escalar
    pause_ratio: float = 0.8               # ROAS / equilibrio por debajo del cual se pausa
    fatigue_frequency: float = 3.5         # frecuencia a partir de la cual se considera fatiga
    fatigue_ctr_drop_pct: float = 25.0     # caída de CTR entre periodos que indica fatiga
    weak_stage_score: float = 40.0         # etapa con < 40 (≈ 80 % de la mediana) = cuello de botella
    weak_rubric_value: int = 2             # ítem de rúbrica ≤ 2 = punto a mejorar

    @classmethod
    def from_dict(cls, data: dict | None) -> "ScoringConfig":
        """Crea la configuración ignorando claves desconocidas (p. ej. comentarios '_nota')."""
        data = data or {}
        valid = {f.name for f in fields(cls)}
        unknown = [k for k in data if k not in valid and not k.startswith("_")]
        if unknown:
            raise ValueError(f"Claves desconocidas en la configuración: {', '.join(unknown)}")
        cfg = cls(**{k: v for k, v in data.items() if k in valid})
        if not 0 <= cfg.performance_weight <= 1:
            raise ValueError("performance_weight debe estar entre 0 y 1")
        return cfg


def _num(metrics: dict, key: str, cid: str):
    v = metrics.get(key)
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"Creativo {cid}: '{key}' debe ser numérico (recibido {v!r})")
    if v < 0:
        raise ValueError(f"Creativo {cid}: '{key}' no puede ser negativo")
    return float(v)


def derive_metrics(creative: dict) -> dict:
    cid = str(creative.get("id") or creative.get("name") or "?")
    m = creative.get("metrics") or {}
    if not isinstance(m, dict):
        raise ValueError(f"Creativo {cid}: 'metrics' debe ser un objeto")
    spend = _num(m, "spend", cid) or 0.0
    impressions = _num(m, "impressions", cid) or 0.0
    clicks = _num(m, "clicks", cid)
    purchases = _num(m, "purchases", cid) or 0.0
    revenue = _num(m, "revenue", cid) or 0.0
    views_3s = _num(m, "video_3s_views", cid)
    thruplays = _num(m, "thruplays", cid)
    is_video = (creative.get("format") or "").lower() == "video"
    ctr_prev = _num(m, "ctr_first_period", cid)
    ctr_last = _num(m, "ctr_last_period", cid)

    return {
        "spend": spend, "impressions": impressions, "clicks": clicks, "purchases": purchases,
        "revenue": revenue, "frequency": _num(m, "frequency", cid),
        "hook_rate": safe_div(views_3s, impressions) if is_video else None,
        "hold_rate": safe_div(thruplays, views_3s) if is_video else None,
        "ctr": safe_div(clicks, impressions),
        "cvr": safe_div(purchases, clicks),
        "roas": safe_div(revenue, spend),
        "cpa": safe_div(spend, purchases),
        "ctr_drop_pct": (1 - ctr_last / ctr_prev) * 100 if ctr_prev and ctr_last is not None else None,
    }


def _rubric(creative: dict, cid: str) -> dict:
    raw = creative.get("rubric") or {}
    out = {}
    for item in RUBRIC_ITEMS:
        v = raw.get(item)
        if v is None:
            continue
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not 1 <= v <= 5:
            raise ValueError(f"Creativo {cid}: rúbrica '{item}' debe ser un número de 1 a 5")
        out[item] = v
    return out


def _relative_score(value, reference, inverse=False):
    """50 = igual que la referencia, 100 = el doble (o la mitad si inverse). Recortado a 0-100."""
    if value is None or not reference:
        return None
    ratio = (reference / value if value else 0) if inverse else value / reference
    return max(0.0, min(100.0, 50 * ratio))


def score_all(data: dict, config: ScoringConfig | None = None) -> dict:
    """Puntúa todos los creativos. `data` = {"creatives": [...]} (formato de examples/creatives.json)."""
    cfg = config or ScoringConfig()
    items = data.get("creatives") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError("El JSON debe tener una lista no vacía en 'creatives'")

    parsed, errors, ids = [], [], set()
    for idx, c in enumerate(items, start=1):
        cid = str(c.get("id") or f"#{idx}") if isinstance(c, dict) else f"#{idx}"
        try:
            if not isinstance(c, dict):
                raise ValueError(f"Creativo {cid}: debe ser un objeto JSON")
            if cid in ids:
                raise ValueError(f"Creativo {cid}: id duplicado")
            ids.add(cid)
            parsed.append({"id": cid, "name": c.get("name", ""), "format": c.get("format", ""),
                           "angle": c.get("angle", ""), "days_running": c.get("days_running"),
                           "m": derive_metrics(c), "rubric": _rubric(c, cid)})
        except ValueError as exc:
            errors.append(str(exc))

    # Referencias: medianas de creativos con datos suficientes (o de todos si ninguno llega)
    enough = [p for p in parsed if p["m"]["impressions"] >= cfg.min_impressions] or parsed
    refs = {k: median(p["m"][k] for p in enough) for k in ("hook_rate", "hold_rate", "ctr", "cvr")}
    with_sales = [p for p in parsed if p["m"]["purchases"] >= cfg.min_purchases] or parsed
    refs["roas"] = cfg.break_even_roas or median(p["m"]["roas"] for p in with_sales)
    roas_ref_is_break_even = cfg.break_even_roas is not None

    results = []
    for p in parsed:
        m = p["m"]
        scores = {k: _relative_score(m[k], refs[k]) for k in ("hook_rate", "hold_rate", "ctr", "cvr", "roas")}
        if m["purchases"] < cfg.min_purchases:
            scores["roas"] = None  # sin compras suficientes el ROAS es ruido
        if m["impressions"] < cfg.min_impressions:
            for k in ("hook_rate", "hold_rate", "ctr"):
                scores[k] = None
        if (m["clicks"] or 0) < cfg.min_clicks:
            scores["cvr"] = None  # con pocos clics la tasa de conversión no es fiable

        available = {k: v for k, v in scores.items() if v is not None}
        w_total = sum(cfg.weights.get(k, 0) for k in available)
        performance = (sum(v * cfg.weights.get(k, 0) for k, v in available.items()) / w_total
                       if w_total else None)
        rubric_score = ((sum(p["rubric"].values()) / len(p["rubric"]) - 1) / 4 * 100
                        if p["rubric"] else None)

        if performance is not None and rubric_score is not None:
            total = cfg.performance_weight * performance + (1 - cfg.performance_weight) * rubric_score
        else:
            total = performance if performance is not None else rubric_score

        fatigue_reasons = []
        if m["frequency"] is not None and m["frequency"] >= cfg.fatigue_frequency:
            fatigue_reasons.append(f"frecuencia {m['frequency']:.1f}")
        if m["ctr_drop_pct"] is not None and m["ctr_drop_pct"] >= cfg.fatigue_ctr_drop_pct:
            fatigue_reasons.append(f"CTR cae {m['ctr_drop_pct']:.0f}%")

        decision, reason = _decide(m, scores, fatigue_reasons, refs["roas"], roas_ref_is_break_even, cfg)
        actions = _actions(scores, p["rubric"], decision, cfg)

        results.append({
            "id": p["id"], "name": p["name"], "format": p["format"], "angle": p["angle"],
            "days_running": p["days_running"], "metrics": m, "scores": scores,
            "performance_score": None if performance is None else round(performance, 1),
            "rubric_score": None if rubric_score is None else round(rubric_score, 1),
            "total_score": None if total is None else round(total, 1),
            "fatigue": fatigue_reasons, "decision": decision, "reason": reason, "actions": actions,
        })

    order = {"ESCALAR": 0, "REFRESCAR": 1, "ITERAR": 2, "TESTEAR MÁS": 3, "PAUSAR": 4}
    results.sort(key=lambda r: (order[r["decision"]], -(r["total_score"] or 0)))
    return {"creatives": results, "references": refs,
            "roas_reference": "equilibrio" if roas_ref_is_break_even else "mediana de la cuenta",
            "errors": errors}


def _decide(m, scores, fatigue, roas_ref, ref_is_be, cfg):
    has_sales_data = m["purchases"] >= cfg.min_purchases
    if not has_sales_data:
        if cfg.target_cpa and m["purchases"] == 0 and m["spend"] >= cfg.kill_spend_multiplier * cfg.target_cpa:
            return "PAUSAR", f"0 compras tras gastar {m['spend']:.0f} (≥ {cfg.kill_spend_multiplier:g} × CPA objetivo)"
        return "TESTEAR MÁS", f"{m['purchases']:.0f} compras (< {cfg.min_purchases}); deja que acumule datos"
    if not roas_ref:
        return "TESTEAR MÁS", "sin ROAS de referencia: indica --break-even-roas"
    ratio = (m["roas"] or 0) / roas_ref
    ref_name = "equilibrio" if ref_is_be else "mediana"
    if ratio < cfg.pause_ratio:
        return "PAUSAR", f"ROAS {m['roas']:.2f} < {cfg.pause_ratio:.0%} del {ref_name} ({roas_ref:.2f})"
    if ratio >= 1 and fatigue:
        return "REFRESCAR", f"rentable pero con fatiga ({', '.join(fatigue)}): crea variantes del mismo ángulo"
    if ratio >= cfg.scale_ratio:
        return "ESCALAR", f"ROAS {m['roas']:.2f} ≥ {cfg.scale_ratio:g} × {ref_name}; sube presupuesto de forma gradual"
    return "ITERAR", f"ROAS {m['roas']:.2f} cerca del {ref_name} ({roas_ref:.2f}): mejora el cuello de botella"


def _actions(scores, rubric, decision, cfg) -> list[str]:
    """Recomendaciones concretas: etapa más débil del embudo + ítems flojos de la rúbrica."""
    actions = []
    stages = {k: v for k, v in scores.items() if k in STAGE_ADVICE and v is not None}
    if stages:
        weakest = min(stages, key=stages.get)
        if stages[weakest] < cfg.weak_stage_score:
            actions.append(f"[{METRIC_LABELS[weakest]}] {STAGE_ADVICE[weakest]}")
    for item, value in sorted(rubric.items(), key=lambda kv: kv[1]):
        if value <= cfg.weak_rubric_value:
            actions.append(f"[Rúbrica: {item}] {RUBRIC_ADVICE[item]}")
    if decision == "PAUSAR" and scores.get("hook_rate") is not None and scores["hook_rate"] >= 60:
        actions.append("[Reutilizar] El hook funciona: aprovéchalo en un creativo nuevo con otra oferta o cuerpo.")
    if decision == "REFRESCAR":
        actions.append("[Refrescar] Mantén el ángulo y cambia hook, escena inicial o persona; lanza 2-3 variantes y baja la frecuencia.")
    if decision == "ESCALAR":
        actions.append("[Escalar] Duplica el ángulo en 2-3 variantes para tener relevo cuando aparezca fatiga.")
    return actions
