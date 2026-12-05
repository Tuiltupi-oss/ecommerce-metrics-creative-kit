# Rúbrica cualitativa de creativos (1-5)

Sirve para que la revisión humana sea consistente entre personas y semanas. Puntúa **antes** de mirar los resultados del anuncio, para no dejarte influir por el ROAS.

Consejo: que lo puntúen dos personas por separado y se haga la media.

## hook: ¿para el scroll en los primeros 2-3 segundos?

| Nota | Criterio |
|---|---|
| 1 | Empieza con logo, intro lenta o plano sin acción. |
| 3 | Hay movimiento o texto, pero no plantea un problema ni genera curiosidad. |
| 5 | Muestra un problema, resultado o situación reconocible al instante; texto en pantalla que se entiende sin sonido. |

## value_prop: ¿se entiende qué es, para quién y por qué es mejor?

| Nota | Criterio |
|---|---|
| 1 | No se sabe qué se vende hasta el final (o nunca). |
| 3 | Se ve el producto, pero el beneficio principal es genérico ("de calidad", "el mejor"). |
| 5 | Beneficio concreto y diferencial, con el producto en uso real. |

## social_proof: ¿por qué debería creérmelo?

| Nota | Criterio |
|---|---|
| 1 | Ninguna prueba. |
| 3 | Una mención genérica ("a nuestros clientes les encanta"). |
| 5 | UGC real, reseñas verificables, demostración o comparación honesta. |

> No inventes reseñas ni cifras de clientes: además de engañoso, puede incumplir la normativa de consumo y las políticas de anuncios.

## cta: ¿queda claro qué hacer y por qué ahora?

| Nota | Criterio |
|---|---|
| 1 | Sin llamada a la acción. |
| 3 | CTA genérico ("compra ya") sin motivo. |
| 5 | CTA explícito con un motivo real para actuar (oferta con fecha, envío gratis, stock limitado real). |

## format_fit: ¿está hecho para la plataforma donde se publica?

| Nota | Criterio |
|---|---|
| 1 | Formato reciclado (horizontal en Reels/TikTok, texto ilegible, cortado por la interfaz). |
| 3 | Formato correcto, pero estética de anuncio tradicional. |
| 5 | Vertical 9:16, subtítulos, zonas seguras respetadas y estética nativa. |

## Plantilla para añadir un creativo al JSON

```json
{
  "id": "CR-XX",
  "name": "Descripción corta",
  "format": "video",
  "angle": "Ángulo o mensaje principal",
  "days_running": 0,
  "metrics": {
    "spend": 0, "impressions": 0, "clicks": 0, "purchases": 0, "revenue": 0,
    "video_3s_views": 0, "thruplays": 0, "frequency": 0,
    "ctr_first_period": 0, "ctr_last_period": 0
  },
  "rubric": {"hook": 3, "value_prop": 3, "social_proof": 3, "cta": 3, "format_fit": 3}
}
```

`format` admite `video`, `static` o `carousel` (hook y hold solo se calculan en vídeo). Los campos de `metrics` que no tengas se pueden omitir.
