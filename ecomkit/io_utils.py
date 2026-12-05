"""Lectura/escritura de CSV y utilidades de formato compartidas por todos los módulos.

Pensado para los CSV que salen de verdad de una tienda: exportaciones de Shopify
(coma), hojas de Excel en español (punto y coma, coma decimal) y archivos con BOM.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

_CANDIDATE_DELIMITERS = (",", ";", "\t")


def parse_number(value, default=None):
    """Convierte texto numérico a float aceptando formatos europeos y anglosajones.

    Ejemplos: "19,90" -> 19.9 | "1.234,50" -> 1234.5 | "1,234.50" -> 1234.5 |
    "21%" -> 21.0 | "29,95 €" -> 29.95 | "" -> default

    Nota: si solo aparece una coma ("1,234") se interpreta como decimal (1.234),
    que es lo habitual en hojas de cálculo en español.
    """
    if value is None:
        return default
    s = str(value).strip()
    for token in ("€", "$", "£", "%", " ", " "):
        s = s.replace(token, "")
    if s == "":
        return default
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")  # 1.234,50
        else:
            s = s.replace(",", "")  # 1,234.50
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f"no es un número válido: {value!r}") from None


def _detect_delimiter(header_line: str) -> str:
    """Elige el delimitador que más aparece en la cabecera (más fiable que csv.Sniffer
    con descripciones HTML llenas de comas)."""
    counts = {d: header_line.count(d) for d in _CANDIDATE_DELIMITERS}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        # Excel en Windows suele exportar en cp1252/latin-1
        return path.read_text(encoding="latin-1")


def read_csv(path) -> tuple[list[str], list[dict]]:
    """Lee un CSV y devuelve (columnas, filas). Las cabeceras se limpian de espacios;
    los valores se dejan tal cual para que cada módulo decida cómo tratarlos."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"No se encuentra el archivo: {p}")
    text = _read_text(p)
    if not text.strip():
        raise ValueError(f"El archivo está vacío: {p}")
    delimiter = _detect_delimiter(text.splitlines()[0])
    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
    fieldnames = [(f or "").strip() for f in (reader.fieldnames or [])]
    rows = []
    for raw in reader:
        rows.append({(k or "").strip(): ("" if v is None else v) for k, v in raw.items()})
    return fieldnames, rows


def write_csv(path, rows: list[dict], fieldnames: list[str]) -> None:
    """Escribe un CSV UTF-8 con coma (formato que acepta el importador de Shopify)."""
    p = Path(path)
    if p.parent and not p.parent.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def require_columns(fieldnames: list[str], required, hint: str = "") -> None:
    missing = [c for c in required if c not in fieldnames]
    if missing:
        msg = f"Faltan columnas obligatorias: {', '.join(missing)}."
        if hint:
            msg += f" {hint}"
        raise ValueError(msg)


def safe_div(a, b):
    """División que devuelve None en lugar de romper con ceros o datos ausentes."""
    if a is None or b in (None, 0):
        return None
    return a / b


def fmt_num(value, decimals: int = 2, suffix: str = "") -> str:
    if value is None:
        return "-"
    return f"{value:,.{decimals}f}{suffix}"


def print_table(rows: list[dict], columns: list[tuple[str, str]]) -> None:
    """Imprime una tabla de texto alineada. columns = [(clave, cabecera), ...]."""
    if not rows:
        print("(sin filas)")
        return
    headers = [h for _, h in columns]
    body = [[str(r.get(k, "")) for k, _ in columns] for r in rows]
    widths = [max(len(h), *(len(line[i]) for line in body)) for i, h in enumerate(headers)]
    print("  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("  ".join("-" * w for w in widths))
    for line in body:
        print("  ".join(c.ljust(w) for c, w in zip(line, widths)))


def read_json(path):
    """Lee un JSON con mensajes de error comprensibles."""
    import json

    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"No se encuentra el archivo: {p}")
    try:
        return json.loads(_read_text(p))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido en {p} (línea {exc.lineno}): {exc.msg}") from None


def median(values):
    """Mediana de los valores no nulos (None si no hay ninguno)."""
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def num_field(row: dict, key: str, line, default=0.0):
    """parse_number con el número de fila en el mensaje de error."""
    try:
        return parse_number(row.get(key), default)
    except ValueError as exc:
        raise ValueError(f"Fila {line}, columna '{key}': {exc}") from None
