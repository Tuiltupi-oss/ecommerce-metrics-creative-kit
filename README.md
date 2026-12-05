# ecommerce-metrics-creative-kit

Herramientas en Python (sin dependencias) y frameworks documentados para tomar decisiones en una tienda online con **rentabilidad real**, no con métricas de vanidad:

| Comando | Para qué sirve |
|---|---|
| `unit-economics` | Margen de contribución real por producto (IVA, COGS, pasarela, plataforma, envío, devoluciones) y **CPA/ROAS de equilibrio y objetivo**. |
| `campaigns` | Beneficio real, POAS y decisión (**escalar / mantener / optimizar / pausar**) por campaña y canal. |
| `ltv` | LTV histórico, CAC, ratio **LTV:CAC** y **cohortes** por mes de primera compra. |
| `creatives` | Auditoría estructurada de creativos: puntuación por etapa del embudo + rúbrica cualitativa → **ESCALAR / REFRESCAR / ITERAR / TESTEAR MÁS / PAUSAR** con acciones concretas. |

> Estado: versión inicial (0.1.0), en desarrollo activo. Todos los datos de `examples/` son **ficticios**.

## El problema

**1. Un ROAS "bueno" puede estar perdiendo dinero.** Un ROAS de 2,5 parece sano, pero si tras IVA, coste de producto, envío, comisiones y devoluciones te queda un 30 % del precio, tu equilibrio está en ROAS 3,3: cada venta te cuesta dinero. Muchas tiendas pequeñas nunca calculan ese número y escalan campañas que no son rentables.

**2. Los creativos se juzgan a ojo.** "Este me gusta más" o "este tiene más likes" no dice *en qué etapa* falla un anuncio. Un creativo con buen hook pero mala conversión necesita otra landing u oferta, no otro vídeo. Uno rentable pero con frecuencia alta necesita variantes, no que lo pausen.

Este kit convierte esas decisiones en un proceso **repetible y transparente**: fórmulas documentadas, umbrales configurables, datos que ya tienes en CSV/JSON y todo ejecutado **en local**, sin subir datos a ningún servicio.

## Requisitos

- Python 3.10 o superior. Nada más: solo librería estándar.

## Instalación

```bash
git clone https://github.com/Tuiltupi-oss/ecommerce-metrics-creative-kit.git
cd ecommerce-metrics-creative-kit

# Ejecutar sin instalar
python -m ecomkit --help

# O instalar el comando `ecomkit` en un entorno virtual
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
ecomkit --help
```

## Flujo recomendado en 4 pasos

### 1. Unit economics: ¿cuánto deja cada venta?

```bash
python -m ecomkit unit-economics examples/products.csv --payment-pct 2.9 --payment-fixed 0.30 --target-margin 15
```

```
SKU      PVP    Comisiones  Contrib.  % Contrib.  CPA equil.  ROAS equil.  ROAS obj. (15%)  CPA real  Benef. tras ads  Estado
-------  -----  ----------  --------  ----------  ----------  -----------  ---------------  --------  ---------------  --------------
BATA-01  39.95  1.46        13.68     34.2%       13.68       2.92         4.58             9.40      4.28             BAJO OBJETIVO
LAMP-02  34.90  1.31        5.09      14.6%       5.09        6.85         45.62            12.00     -6.91            PIERDE CON ADS
TAZA-03  19.90  0.88        5.02      25.2%       5.02        3.96         7.79             6.10      -1.08            PIERDE CON ADS
LLAV-04  14.95  0.73        6.47      43.3%       6.47        2.31         3.24             3.20      3.27             EN OBJETIVO
CALC-05  12.99  0.68        -0.94     -7.3%       -           -            -                -         -                NO VIABLE

Productos: 5 | No viables: 1 | Pierden con ads: 2
Margen de contribución de la tienda (ponderado por unidades): 29.9% -> ROAS de equilibrio global: 3.34
Úsalo en los otros comandos: --margin-pct 29.9 / --break-even-roas 3.34
```

Columnas: `sku`, `price`, `cogs` (obligatorias) y `name`, `shipping_cost`, `packaging_cost`, `return_rate` (%), `units`, `actual_cpa` (opcionales). Acepta `,` o `;` como separador y `19,90` o `19.90` como número.

### 2. Campañas: ¿qué campaña gana dinero de verdad?

```bash
python -m ecomkit campaigns examples/campaigns.csv --margin-pct 29.9 --md informe_campanas.md
```

```
ROAS de equilibrio con margen de contribución 29.9%: 3.34

Decisión             Campaña                  Canal   Gasto     Ingresos   Compras  CPA     ROAS  POAS  Beneficio
-------------------  -----------------------  ------  --------  ---------  -------  ------  ----  ----  ---------
ESCALAR              Prospecting - Batas UGC  Meta    1,240.00  5,332.00   133      9.32    4.30  1.29  354.27
ESCALAR              Retargeting 7d           Meta    310.00    1,612.00   40       7.75    5.20  1.55  171.99
MANTENER             Shopping - Marca         Google  180.00    648.00     17       10.59   3.60  1.08  13.75
DATOS INSUFICIENTES  Test - Calcetines        TikTok  40.00     25.98      2        20.00   0.65  0.19  -32.23
OPTIMIZAR            Performance Max          Google  540.00    1,566.00   42       12.86   2.90  0.87  -71.77
PAUSAR               Spark Ads - Llaveros     TikTok  420.00    44.85      3        140.00  0.11  0.03  -406.59
PAUSAR               Prospecting - Lámpara    Meta    860.00    1,376.00   39       22.05   1.60  0.48  -448.58
                     TOTAL                            3,590.00  10,604.83  276      13.01   2.95  0.88  -419.16
```

Fíjate en el total: **ROAS 2,95, que a primera vista parece bueno, pero la cuenta pierde 419 €**, porque el equilibrio está en 3,34. También muestra el resumen por canal.

Columnas: `campaign`, `spend`, `purchases`, `revenue` (obligatorias) y `channel`, `impressions`, `clicks` (opcionales).

### 3. Creativos: ¿qué escalar, qué iterar y qué pausar?

```bash
python -m ecomkit creatives examples/creatives.json --config examples/scoring_config.json --md informe_creativos.md
```

```
Decisión     ID     Formato   Total  Rend.  Rúbrica  ROAS  CPA    CTR    Hook   Frec.
-----------  -----  --------  -----  -----  -------  ----  -----  -----  -----  -----
ESCALAR      CR-01  video     68     63     80       4.49  8.89   2.10%  35.0%  1.9
REFRESCAR    CR-02  video     59     52     75       3.60  11.11  1.71%  30.0%  4.1
ITERAR       CR-03  video     49     48     50       3.02  11.56  1.59%  37.0%  1.6
TESTEAR MÁS  CR-06  video     53     50     60       0.41  48.00  1.61%  35.9%  1.1
PAUSAR       CR-04  static    44     41     50       2.36  14.78  1.09%  -      1.8
PAUSAR       CR-05  carousel  38     36     45       1.49  10.00  1.64%  -      1.4
PAUSAR       CR-07  static    13     10     20       0.00  -      0.67%  -      2.2

REFRESCAR · CR-02 — Bata - antes/después sofá
  rentable pero con fatiga (frecuencia 4.1, CTR cae 36%): crea variantes del mismo ángulo
  -> [Refrescar] Mantén el ángulo y cambia hook, escena inicial o persona; lanza 2-3 variantes y baja la frecuencia.

PAUSAR · CR-04 — Lámpara - foto de producto con precio
  ROAS 2.36 < 80% del equilibrio (3.34)
  -> [CTR] Lo ven pero no hacen clic: revisa la oferta, el CTA y si queda claro qué se vende.
  -> [Rúbrica: hook] Refuerza los 2-3 primeros segundos: problema visible, movimiento o texto en pantalla que pare el scroll.
...
```

Cómo funciona, en resumen:

- **Rendimiento (70 %)**: hook rate, hold rate, CTR, CVR y ROAS, puntuados de 0 a 100 **en relativo a tu propia cuenta** (50 = la mediana de tus creativos; el ROAS se compara con tu equilibrio). No usa benchmarks del sector inventados.
- **Rúbrica (30 %)**: revisión humana de 1 a 5 en hook, propuesta de valor, prueba social, CTA y adaptación al formato. Los criterios están en [docs/rubrica-creativos.md](docs/rubrica-creativos.md).
- **La decisión depende de la rentabilidad y de que haya datos suficientes**, no de la puntuación: un creativo bonito que no vende nunca se recomienda escalar.
- **Diagnóstico**: señala la etapa del embudo que falla y los puntos flojos de la rúbrica, con una acción concreta para cada uno.

El informe Markdown (`--md`) se puede pegar en Notion o compartir con quien graba los vídeos.

### 4. LTV y cohortes: ¿vuelven los clientes?

```bash
python -m ecomkit ltv examples/orders.csv --margin-pct 29.9 --ad-spend 300 --cac-from 2026-11-01 --cac-to 2026-11-30
```

```
Periodo: 2026-06-04 -> 2026-11-30
Clientes: 140 | Pedidos: 197 | Ingresos: 7,745.75
Ticket medio: 39.32 | Pedidos/cliente: 1.41 | Repiten: 32.1%
Ingresos por cliente: 55.33 | LTV histórico (contribución 29.9%): 16.54
Clientes nuevos en el periodo de captación: 19 | CAC: 15.79 | LTV:CAC: 1.05

Cohortes: ingresos acumulados por cliente desde su primera compra
Cohorte  Clientes  M0     M1     M2     M3     M4     M5
-------  --------  -----  -----  -----  -----  -----  -----
2026-06  19        35.43  45.41  53.28  57.49  58.28  61.16
2026-07  30        37.57  47.88  56.20  61.02  61.02  -
2026-08  25        31.91  36.69  46.47  49.47  -      -
...
```

Columnas: `order_id`, `customer_id` (anonimizado), `order_date` (AAAA-MM-DD) y `revenue`. El LTV es **histórico**: describe lo ya observado y no es una predicción.

Las fórmulas y criterios están en [docs/metodologia.md](docs/metodologia.md), y la rutina de revisión semanal en [docs/flujo-semanal.md](docs/flujo-semanal.md).

## Estructura del proyecto

```
ecommerce-metrics-creative-kit/
├── ecomkit/
│   ├── cli.py              # comandos y salida por consola
│   ├── io_utils.py         # lectura de CSV/JSON (separador, BOM, coma decimal), tablas, mediana
│   ├── unit_economics.py   # contribución, CPA/ROAS de equilibrio y objetivo
│   ├── campaigns.py        # beneficio, POAS y decisión por campaña/canal
│   ├── ltv.py              # LTV histórico, CAC, cohortes
│   ├── creatives.py        # scoring de creativos, fatiga, decisión y diagnóstico
│   └── report.py           # informes en Markdown
├── examples/               # datos FICTICIOS + scoring_config.json editable
├── docs/
│   ├── metodologia.md      # todas las fórmulas y supuestos
│   ├── rubrica-creativos.md# criterios 1-5 y plantilla JSON
│   └── flujo-semanal.md    # rutina de revisión reproducible
├── tests/                  # 21 tests (unittest, sin dependencias)
├── .github/                # CI (Python 3.10–3.13) y plantillas de issues
├── pyproject.toml · CHANGELOG.md · CONTRIBUTING.md · LICENSE · .gitignore
```

Los módulos de cálculo no imprimen nada y devuelven diccionarios, así que se pueden usar desde un script o un notebook:

```python
from ecomkit.creatives import ScoringConfig, score_all
from ecomkit.io_utils import read_json

res = score_all(read_json("mis_creativos.json"), ScoringConfig(break_even_roas=3.1, target_cpa=12))
for c in res["creatives"]:
    print(c["decision"], c["id"], c["total_score"])
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Roadmap

- [ ] Importadores directos de exportaciones CSV de Meta Ads, Google Ads y TikTok Ads (mapeo de columnas).
- [ ] `creatives`: histórico semanal por creativo para detectar la fatiga con la tendencia real y no solo con dos periodos.
- [ ] `campaigns`: margen de contribución por campaña cuando se vende un producto concreto.
- [ ] `unit-economics`: IVA y costes de envío por producto/zona.
- [ ] `ltv`: LTV por canal de adquisición y curva de recompra.
- [ ] Informe HTML único que combine los cuatro análisis.

¿Tienes un caso real que no encaja? Abre un issue.

## Contribuir

Lee [CONTRIBUTING.md](CONTRIBUTING.md). Regla principal: **nunca subas datos reales de clientes, pedidos, cuentas publicitarias ni claves**. Usa siempre datos ficticios.

## Aviso

Las recomendaciones son reglas configurables para ayudarte a decidir, no garantías. Revisa siempre el contexto (fase de aprendizaje, estacionalidad, atribución) antes de tocar presupuestos.

## Licencia

[MIT](LICENSE)
