# Flujo de trabajo semanal reproducible

Un flujo de unos 30 minutos para revisar la tienda siempre con el mismo criterio. Guarda los CSV y los informes de cada semana en una carpeta fechada (por ejemplo `data/2026-W49/`; la carpeta `data/` está excluida de git).

## 1. Actualiza los unit economics (cuando cambien costes o precios)

```bash
python -m ecomkit unit-economics data/products.csv --payment-pct 1.5 --payment-fixed 0.25 -o data/2026-W49/unit.csv
```

Anota el `--margin-pct` y el `--break-even-roas` que da al final.

## 2. Revisa campañas y canales

Exporta del gestor de anuncios (últimos 7 días): campaña, canal, gasto, impresiones, clics, compras y valor de compras.

```bash
python -m ecomkit campaigns data/2026-W49/campaigns.csv --margin-pct 29.9 --md data/2026-W49/campanas.md
```

Aplica las decisiones con prudencia: subidas de presupuesto graduales y sin tocar lo que está en fase de aprendizaje.

## 3. Audita los creativos

1. Puntúa la rúbrica de los creativos nuevos (docs/rubrica-creativos.md) **antes** de mirar sus resultados.
2. Copia sus métricas en el JSON (o exporta a nivel de anuncio y conviértelo).
3. Ejecuta:

```bash
python -m ecomkit creatives data/2026-W49/creatives.json --config data/scoring_config.json --md data/2026-W49/creativos.md
```

4. Convierte las acciones en tareas: qué variantes grabar, qué pausar y qué ángulo duplicar.

## 4. Una vez al mes: LTV y cohortes

Exporta los pedidos con un ID de cliente **anonimizado** (nada de emails ni nombres).

```bash
python -m ecomkit ltv data/orders.csv --margin-pct 29.9 --ad-spend 1800 --cac-from 2026-11-01 --cac-to 2026-11-30
```

Si LTV:CAC < 1 y las cohortes apenas crecen después de M0, la tienda depende de la primera compra: prioriza el margen por pedido (precio, packs, upsells) antes que escalar.

## 5. Registra la decisión

Añade 3-5 líneas al informe de la semana: qué decidiste y por qué. Con el tiempo ese registro vale más que cualquier métrica suelta.
