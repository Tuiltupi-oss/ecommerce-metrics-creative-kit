"""LTV histórico, CAC y cohortes a partir de un listado de pedidos anonimizado.

Entrada: order_id, customer_id, order_date (AAAA-MM-DD), revenue (con IVA).
Usa identificadores anónimos (C001, hash...), nunca emails ni nombres.

Métricas:
    pedidos por cliente, ticket medio, tasa de repetición (% clientes con 2+ pedidos)
    LTV histórico      = ingresos por cliente * margen_contribución%   (lo ya observado, no una predicción)
    CAC                = gasto en adquisición / clientes nuevos del periodo
    LTV:CAC            = LTV histórico / CAC
    Cohortes           = ingresos acumulados por cliente según el mes de su primera compra (M0, M1, ...)

El LTV aquí es HISTÓRICO: con poco historial infravalora a los clientes recientes.
Úsalo para comparar cohortes y canales, no como promesa de ingresos futuros.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .io_utils import num_field, require_columns, safe_div

REQUIRED_COLUMNS = ("order_id", "customer_id", "order_date", "revenue")


@dataclass
class LtvSettings:
    margin_pct: float = 35.0          # margen de contribución sobre ingresos con IVA
    ad_spend: float | None = None     # gasto en adquisición del periodo para el CAC
    cac_from: date | None = None      # periodo de captación (por defecto: todo)
    cac_to: date | None = None
    max_months: int = 6               # columnas de cohortes a mostrar


def _month_index(d: date) -> int:
    return d.year * 12 + d.month - 1


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value.strip()[:10])
    except (ValueError, AttributeError):
        raise ValueError(f"fecha inválida {value!r} (usa AAAA-MM-DD)") from None


def analyze(fieldnames, rows, settings: LtvSettings | None = None) -> dict:
    s = settings or LtvSettings()
    if not 0 < s.margin_pct < 100:
        raise ValueError("margin_pct debe estar entre 0 y 100")
    require_columns(fieldnames, REQUIRED_COLUMNS, hint="Mira examples/orders.csv.")

    orders, errors, seen = [], [], set()
    for line, row in enumerate(rows, start=2):
        if not any(str(v).strip() for v in row.values()):
            continue
        try:
            oid = (row.get("order_id") or "").strip()
            cid = (row.get("customer_id") or "").strip()
            if not oid or not cid:
                raise ValueError(f"Fila {line}: falta order_id o customer_id")
            if oid in seen:
                raise ValueError(f"Fila {line}: pedido duplicado '{oid}' (se ignora)")
            try:
                d = parse_date(row.get("order_date"))
            except ValueError as exc:
                raise ValueError(f"Fila {line}: {exc}") from None
            revenue = num_field(row, "revenue", line, None)
            if revenue is None or revenue < 0:
                raise ValueError(f"Fila {line}: ingresos vacíos o negativos")
            seen.add(oid)
            orders.append({"customer": cid, "date": d, "revenue": revenue})
        except ValueError as exc:
            errors.append(str(exc))

    if not orders:
        return {"summary": None, "cohorts": [], "errors": errors}

    by_customer = defaultdict(list)
    for o in orders:
        by_customer[o["customer"]].append(o)
    first_order = {c: min(o["date"] for o in os_) for c, os_ in by_customer.items()}

    n_customers = len(by_customer)
    n_orders = len(orders)
    revenue = sum(o["revenue"] for o in orders)
    repeaters = sum(1 for os_ in by_customer.values() if len(os_) >= 2)
    rev_per_customer = revenue / n_customers
    ltv = rev_per_customer * s.margin_pct / 100

    new_customers = [c for c, d in first_order.items()
                     if (s.cac_from is None or d >= s.cac_from) and (s.cac_to is None or d <= s.cac_to)]
    cac = safe_div(s.ad_spend, len(new_customers)) if s.ad_spend is not None else None

    summary = {
        "customers": n_customers,
        "orders": n_orders,
        "revenue": round(revenue, 2),
        "aov": round(revenue / n_orders, 2),
        "orders_per_customer": round(n_orders / n_customers, 2),
        "repeat_rate_pct": round(repeaters / n_customers * 100, 1),
        "revenue_per_customer": round(rev_per_customer, 2),
        "historical_ltv": round(ltv, 2),
        "new_customers": len(new_customers),
        "cac": round(cac, 2) if cac is not None else None,
        "ltv_cac": round(ltv / cac, 2) if cac else None,
        "first_date": min(o["date"] for o in orders).isoformat(),
        "last_date": max(o["date"] for o in orders).isoformat(),
    }

    # --- cohortes: ingresos acumulados por cliente desde el mes de primera compra
    last_month = _month_index(max(o["date"] for o in orders))
    cohort_customers = defaultdict(set)
    cohort_rev = defaultdict(lambda: defaultdict(float))
    for c, os_ in by_customer.items():
        key = first_order[c].strftime("%Y-%m")
        cohort_customers[key].add(c)
        for o in os_:
            offset = _month_index(o["date"]) - _month_index(first_order[c])
            cohort_rev[key][offset] += o["revenue"]

    cohorts = []
    for key in sorted(cohort_customers):
        size = len(cohort_customers[key])
        start = _month_index(date.fromisoformat(key + "-01"))
        observable = min(last_month - start, s.max_months - 1)
        cumulative, values = 0.0, []
        for m in range(s.max_months):
            if m > observable:
                values.append(None)  # mes aún no observado: no se rellena con ceros
                continue
            cumulative += cohort_rev[key].get(m, 0.0)
            values.append(round(cumulative / size, 2))
        cohorts.append({"cohort": key, "customers": size, "cumulative_rev_per_customer": values})

    return {"summary": summary, "cohorts": cohorts, "errors": errors}
