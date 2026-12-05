# Cómo contribuir

¡Gracias por tu interés! El objetivo es que el kit siga siendo pequeño, transparente y sin dependencias.

## Antes de empezar

- Para cambios grandes (fórmulas nuevas, cambios en los criterios de decisión), abre primero un **issue** con el caso real que quieres resolver.
- Para errores, incluye el comando, la salida y un CSV/JSON **mínimo y ficticio** que lo reproduzca.

## Flujo de trabajo

1. Haz un fork y crea una rama: `git checkout -b feat/importador-meta-ads`.
2. Escribe el cambio **y sus tests** en `tests/`.
3. Comprueba que todo pasa: `python -m unittest discover -s tests -v`.
4. Si cambias una fórmula o un umbral, actualiza `docs/metodologia.md`.
5. Añade una línea en `CHANGELOG.md` (sección *Sin publicar*).
6. Abre un pull request explicando **qué** cambia y **por qué**.

## Normas

- Solo librería estándar de Python 3.10+. Si una dependencia parece imprescindible, discútela antes en un issue.
- Los módulos de cálculo devuelven datos; la impresión va en `cli.py` y los informes en `report.py`.
- Cualquier criterio de decisión debe ser configurable y estar documentado. Nada de "números mágicos" escondidos.
- No añadas benchmarks del sector sin una fuente pública citada en la documentación.
- Commits claros en imperativo: `Añade importador de CSV de Meta Ads`.
- **Nunca** incluyas datos reales de clientes, pedidos, cuentas publicitarias, tokens ni claves.

## Código de conducta

Respeto ante todo. Las críticas, al código y no a las personas.
