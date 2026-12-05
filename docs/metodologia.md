# Metodología y fórmulas

Todas las fórmulas están también en el docstring de cada módulo. Si cambias un criterio, actualiza este documento.

## 1. Unit economics (`unit-economics`)

| Concepto | Fórmula |
|---|---|
| Precio neto | `bruto / (1 + IVA)` |
| Comisiones | `bruto · %pasarela + fijo + bruto · %plataforma` |
| Contribución por pedido | `(1 − r)·(neto − COGS) − envío − embalaje − comisiones − r·envío` |
| CPA de equilibrio | `contribución` |
| ROAS de equilibrio | `bruto / contribución` |
| CPA objetivo | `contribución − margen_objetivo · neto` |
| ROAS objetivo | `bruto / CPA objetivo` |
| % contribución tienda | `Σ(contribución·uds) / Σ(bruto·uds)` (media simple si no hay unidades) |

`r` es la tasa de devoluciones. Supuestos: el producto devuelto se revende, la devolución cuesta lo mismo que el envío y las comisiones no se recuperan. Si en tu negocio el producto devuelto se tira (p. ej. personalizados), súmalo al COGS o sube `return_rate`.

**Por qué el ROAS con IVA:** Meta, Google y TikTok suelen recibir el valor del pedido con impuestos, así que el ROAS que ves en la plataforma ya lo incluye. Si tu tienda envía el valor sin IVA, usa `--prices-exclude-vat` y compara siempre en la misma base.

## 2. Campañas (`campaigns`)

| Métrica | Fórmula |
|---|---|
| Contribución | `ingresos · margen_contribución%` |
| Beneficio tras anuncios | `contribución − gasto` |
| POAS | `contribución / gasto` (1 = equilibrio) |
| ROAS de equilibrio | `1 / margen_contribución%` |

Decisión: ver la tabla del docstring de `campaigns.py`. Por defecto hacen falta 5 compras para juzgar, se escala con un colchón del 20 % sobre el equilibrio y se pausa por debajo del 80 %. Una campaña con pocas compras se pausa igualmente si ya ha gastado lo que costarían 5 ventas en equilibrio (calculado con el ticket medio de la cuenta).

**Limitación:** usa un margen de contribución único para toda la cuenta. Si una campaña vende sobre todo un producto de margen muy distinto, analízala con el margen de ese producto.

## 3. LTV y cohortes (`ltv`)

- **LTV histórico** = ingresos por cliente observados × margen de contribución. Es lo que ya ha pasado, no una predicción.
- **CAC** = gasto en adquisición / clientes cuya primera compra cae en el periodo indicado.
- **Cohortes**: ingresos acumulados por cliente desde su mes de primera compra. Los meses aún no transcurridos se muestran como `-`, no como 0, para no infravalorar las cohortes recientes.

## 4. Puntuación de creativos (`creatives`)

### Métricas por etapa

| Etapa | Métrica | Pregunta que responde |
|---|---|---|
| Atención | Hook rate = vistas 3 s / impresiones (vídeo) | ¿Para el scroll? |
| Retención | Hold rate = thruplays / vistas 3 s (vídeo) | ¿Mantiene la atención? |
| Interés | CTR = clics / impresiones | ¿Genera ganas de saber más? |
| Conversión | CVR = compras / clics | ¿Lo prometido encaja con la web? |
| Negocio | ROAS = ingresos / gasto | ¿Da dinero? |

### Puntuación relativa (0-100)

`puntuación = min(100, 50 · valor / referencia)`

- 50 = igual que la referencia; 100 = el doble o más; 25 = la mitad.
- Referencia de hook, hold, CTR y CVR: **mediana de los creativos analizados** con datos suficientes.
- Referencia del ROAS: **ROAS de equilibrio** (recomendado) o, si no se indica, la mediana de la cuenta.
- No se usan benchmarks externos: varían mucho por sector, país y formato, y una cuenta se entiende mejor comparada consigo misma.

Métricas sin datos suficientes no puntúan (se reparte su peso entre el resto): hook/hold/CTR requieren `min_impressions` (1000), CVR `min_clicks` (100), ROAS `min_purchases` (3).

### Pesos por defecto

| Componente | Peso |
|---|---|
| Hook rate | 15 |
| Hold rate | 10 |
| CTR | 20 |
| CVR | 20 |
| ROAS | 35 |

Total = `0,7 · rendimiento + 0,3 · rúbrica`. La rúbrica (1-5) se convierte a 0-100 con `(media − 1) / 4 · 100`.

### Reglas de decisión

1. Pocas compras (< 3) → **TESTEAR MÁS**, salvo 0 compras tras gastar 2 × CPA objetivo → **PAUSAR**.
2. ROAS < 0,8 × equilibrio → **PAUSAR**.
3. ROAS ≥ equilibrio y fatiga (frecuencia ≥ 3,5 o CTR −25 % entre periodos) → **REFRESCAR**.
4. ROAS ≥ 1,2 × equilibrio → **ESCALAR**.
5. Resto → **ITERAR**.

La puntuación total ordena dentro de cada decisión; la decisión depende de la rentabilidad, no de la puntuación. Así un creativo bonito pero que no vende nunca se recomienda escalar.

### Diagnóstico

- La etapa con peor puntuación (< 40, es decir, menos del 80 % de la mediana) se marca como cuello de botella con una recomendación concreta.
- Cada ítem de la rúbrica con valor ≤ 2 añade una acción.

Todos los umbrales están en `examples/scoring_config.json`.
