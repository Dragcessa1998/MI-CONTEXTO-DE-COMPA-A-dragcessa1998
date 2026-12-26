# Cierre financiero mensual

Agente único que prepara el cierre de Nexova, lo envía a Tom Reeves y lo distribuye solo cuando él lo aprueba.

```mermaid
flowchart LR
  A[analyze: ingesta, cálculo y explicación] --> B[compose: informe]
  B --> C{{review: Tom Reeves}}
  C -- aprueba --> D[distribute: 8 destinatarios]
  C -- rechaza con comentarios --> A
```

## Uso

```bash
python scripts/financial_close.py --seed          # CSV del último mes completo
python scripts/financial_close.py --month 2026-11 # fuerza un mes
python scripts/financial_close.py                 # el que ejecuta el cron
```

El cron (`infra/cron/financial-close.crontab`) se lanza cada día a las 06:00 de Valencia. El script solo actúa desde el
tercer día hábil y no repite un cierre ya hecho.

| Método | Ruta en `/api/financial-close` | Quién |
|---|---|---|
| POST | `/{mes}/run` | Tom |
| GET | `/runs/{id}` | Tom; los destinatarios, solo tras la aprobación |
| POST | `/runs/{id}/review` | Tom |
| GET | `/runs/{id}/figures/{cifra}` | Tom: devuelve los movimientos de origen |
| GET | `/runs/{id}/audit` | Tom |

## Estructura del informe

Resumen ejecutivo, resultado consolidado en EUR, ingresos por línea, gastos por país, desviaciones relevantes, datos
faltantes o dudosos y anexo de trazabilidad. Tras un rechazo se añade la respuesta a la revisión.

- [Informe de ejemplo](sample-report.md)
- [Informe con datos incompletos](sample-report-incomplete-data.md)

## Herramientas de cálculo (`calc.py`)

`total`, `to_eur`, `absolute_deviation`, `percentage_deviation`, `is_relevant`, `implied_unit_value`,
`third_business_day`, `closing_month` y `close_is_due`. Usan `Decimal` y cada una tiene prueba.

## Decisiones

- **El modelo no escribe números.** Pide cifras con herramientas y las cita como `{identificador}`; el código las
  sustituye. Un texto con un número propio, una cifra inexistente o el nombre de un cliente se descarta.
- **Sin modelo también hay informe.** Si no hay clave o la respuesta no es válida, una regla redacta la hipótesis con
  las mismas cifras. La auditoría registra `engine: model` o `engine: rules`.
- **Lo que falta no es cero.** Viajes aparece como «Sin registros». El consolidado compara con el presupuesto
  comparable, que excluye las partidas sin datos.
- **Las descripciones del libro no salen de la ingesta**, porque nombran clientes.
- **La identidad es el correo autenticado más el rol `manager` o `admin`.** El nombre del perfil no autoriza: es editable.

## Límites conocidos

- «Distribuir» deja el mensaje en un buzón de salida (SQLite). Falta conectar un servicio de correo.
- El calendario incluye los festivos nacionales de fecha fija, no Semana Santa ni los locales.
