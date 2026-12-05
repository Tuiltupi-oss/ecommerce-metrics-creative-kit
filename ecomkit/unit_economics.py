"""Unit economics por producto: cuánto deja realmente cada venta antes y después de anuncios.

Modelo por pedido (r = tasa de devoluciones, 0-1):

    bruto            = precio cobrado al cliente (con IVA)
    neto             = bruto / (1 + IVA)
    pasarela         = bruto * %pasarela + fijo
    plataforma       = bruto * %plataforma          (p. ej. comisión de transacción o marketplace)

    contribución = (1 - r) * (neto - COGS) - envío - embalaje - pasarela - plataforma - r * envío

    CPA de equilibrio   = contribución                 (lo máximo pagable por pedido sin perder)
    ROAS de equilibrio  = bruto / contribución
    CPA objetivo        = contribución - margen_objetivo * neto
    ROAS objetivo       = bruto / CPA objetivo        (ROAS que deja el margen neto que quieres)

Supuestos de devoluciones: el producto devuelto se revende, la vuelta cuesta lo mismo que la ida
y las comisiones no se recuperan. El ROAS se expresa sobre ingresos con IVA porque es como lo
reportan Meta Ads y la mayoría de plataformas cuando la tienda envía el valor del pedido.
"""

from __future__ import annotations

from dataclasses import dataclass

from .io_utils import num_field, require_columns, safe_div

REQUIRED_COLUMNS = ("sku", "price", "cogs")


@dataclass
class UnitSettings:
    vat_rate: float = 21.0            # IVA general en España; ajústalo
    prices_include_vat: bool = True
    payment_pct: float = 2.9          # EJEMPLO: pon las comisiones reales de tu pasarela
    payment_fixed: float = 0.30
    platform_pct: float = 0.0         # comisión de plataforma/marketplace sobre el bruto
    target_margin_pct: float = 15.0   # margen neto que quieres tras anuncios (sobre precio sin IVA)


def compute_product(row: dict, s: UnitSettings, line: int = 0) -> dict:
    price = num_field(row, "price", line, None)
    cogs = num_field(row, "cogs", line, None)
    if price is None or cogs is None:
        raise ValueError(f"Fila {line}: 'price' y 'cogs' son obligatorios")
    if price <= 0 or cogs < 0:
        raise ValueError(f"Fila {line}: precio debe ser > 0 y COGS >= 0")
    shipping = num_field(row, "shipping_cost", line)
    packaging = num_field(row, "packaging_cost", line)
    r = num_field(row, "return_rate", line) / 100
    units = num_field(row, "units", line)
    actual_cpa = num_field(row, "actual_cpa", line, None)
    if not 0 <= r < 1:
        raise ValueError(f"Fila {line}: 'return_rate' debe estar entre 0 y 99 (%)")

    vat = s.vat_rate / 100
    gross = price if s.prices_include_vat else price * (1 + vat)
    net = gross / (1 + vat)
    payment = gross * s.payment_pct / 100 + s.payment_fixed
    platform = gross * s.platform_pct / 100

    contribution = (1 - r) * (net - cogs) - shipping - packaging - payment - platform - r * shipping
    target_cpa = contribution - s.target_margin_pct / 100 * net
    viable = contribution > 0

    result = {
        "sku": (row.get("sku") or "").strip(),
        "name": (row.get("name") or "").strip(),
        "gross_price": round(gross, 2),
        "net_price": round(net, 2),
        "fees": round(payment + platform, 2),
        "contribution": round(contribution, 2),
        "contribution_pct": round(contribution / gross * 100, 1),
        "break_even_cpa": round(contribution, 2) if viable else None,
        "break_even_roas": round(gross / contribution, 2) if viable else None,
        "target_cpa": round(target_cpa, 2) if target_cpa > 0 else None,
        "target_roas": round(gross / target_cpa, 2) if target_cpa > 0 else None,
        "units": units,
        "actual_cpa": actual_cpa,
        "profit_after_ads": None,
        "status": "",
    }
    if actual_cpa is not None:
        result["profit_after_ads"] = round(contribution - actual_cpa, 2)

    if not viable:
        result["status"] = "NO VIABLE"          # pierde dinero incluso sin publicidad
    elif target_cpa <= 0:
        result["status"] = "SIN MARGEN OBJETIVO" # rentable sin anuncios, pero no llega al objetivo
    elif actual_cpa is None:
        result["status"] = "OK"
    elif actual_cpa > contribution:
        result["status"] = "PIERDE CON ADS"
    elif actual_cpa > target_cpa:
        result["status"] = "BAJO OBJETIVO"
    else:
        result["status"] = "EN OBJETIVO"
    return result


def analyze(fieldnames, rows, settings: UnitSettings | None = None):
    """Devuelve (resultados, errores, resumen). El resumen incluye el % de contribución medio
    ponderado por unidades, que sirve como --margin-pct en `campaigns` y `ltv`."""
    s = settings or UnitSettings()
    require_columns(fieldnames, REQUIRED_COLUMNS, hint="Mira examples/products.csv.")
    results, errors = [], []
    for line, row in enumerate(rows, start=2):
        if not any(str(v).strip() for v in row.values()):
            continue
        try:
            results.append(compute_product(row, s, line))
        except ValueError as exc:
            errors.append(str(exc))

    weighted = [r for r in results if r["units"]]
    if weighted:
        revenue = sum(r["gross_price"] * r["units"] for r in weighted)
        contrib = sum(r["contribution"] * r["units"] for r in weighted)
        blended_pct = safe_div(contrib, revenue)
    else:
        blended_pct = safe_div(sum(r["contribution_pct"] for r in results), len(results))
        blended_pct = blended_pct / 100 if blended_pct is not None else None

    summary = {
        "products": len(results),
        "not_viable": sum(r["status"] == "NO VIABLE" for r in results),
        "losing_with_ads": sum(r["status"] == "PIERDE CON ADS" for r in results),
        "blended_contribution_pct": round(blended_pct * 100, 1) if blended_pct is not None else None,
        "blended_break_even_roas": round(1 / blended_pct, 2) if blended_pct and blended_pct > 0 else None,
        "weighted_by_units": bool(weighted),
    }
    return results, errors, summary
