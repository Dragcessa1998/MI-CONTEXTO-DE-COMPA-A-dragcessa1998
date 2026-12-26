# Proveedores y contratos

Un supervisor y dos especialistas responden a Javier Almeida, avisan de subidas y plazos y preparan comunicaciones.
Nada sale hacia un proveedor sin aprobación humana.

```mermaid
flowchart LR
  Q[Pregunta de Javier] --> S{Supervisor}
  S --> P[Especialista de precios]
  S --> K[Especialista de contratos]
  P --> S
  K --> S
  S --> R[Respuesta o resumen con orígenes]
  P -.-> H[(price_history.csv)]
  K -.-> C[(Contratos PDF)]
  R --> W[Borrador de comunicación] --> A{{Javier, y Laura si supera 150.000 EUR}} --> O[Buzón de salida]
```

## Contratos entre agentes

| Agente | Recibe | Devuelve | Herramientas |
|---|---|---|---|
| Supervisor | Pregunta | Hallazgos, datos que faltan, recomendación | Consultar especialistas (máximo 4 veces) |
| Precios | `PricingRequest`: `supplier_id`, `tasks` | `SpecialistReport` | `history`, `increase`, `impact`, `alternatives` |
| Contratos | `ContractRequest`: `supplier_id`, `tasks`, `increase` | `SpecialistReport` | `price_revision`, `deadlines`, `early_exit` |

`SpecialistReport` contiene `findings` (cada uno con `text`, `sources` y `data`) y `missing`. Un hallazgo sin origen no
pasa la validación.

## Por qué varios agentes

Precios y contratos usan fuentes, herramientas y criterios distintos, pero las preguntas importantes necesitan los dos:
«¿puede subirnos un 8 %?» exige el histórico y la cláusula. Con un solo agente, cada consulta cargaría todas las
herramientas y todo el contexto. El coste es la coordinación, que se acota con contratos Pydantic y un tope de consultas.

## Ejemplo de subida evaluada

JobReach Pro pasó de 650 a 702 EUR (+8 %, `price_history.csv:12` y `:13`). El contrato permite un 3 % anual (CT-NX-01,
cláusula 4, página 2), así que no está permitida. El impacto es de 24.960 EUR al año, de los que 15.600 EUR exceden el
máximo. [Resumen de renegociación completo](sample-brief.md).

## Uso

```bash
python scripts/supplier_contracts.py --seed     # datos con fechas relativas a hoy
python scripts/supplier_contracts.py --alerts   # lo que ejecuta el cron cada día a las 07:00
python scripts/supplier_contracts.py --ask "¿Podemos salir antes de tiempo del contrato de AssessPro?"
```

API: `/api/supplier-contracts` (`ask`, `alerts`, `alerts/run`, `communications`, `communications/{id}/decision`,
`audit/{run_id}`). Solo la usan Javier y Laura, con rol `manager` o `admin`.

## Decisiones

- **El modelo no escribe respuestas.** Decide qué consultar; los textos y las cifras salen de código con su origen. El
  modelo puede ampliar la consulta, pero no quitar lo que la regla considera imprescindible. Sin modelo funciona igual.
- **Una cláusula dudosa no se usa.** Si no da exactamente un valor, se pide revisión manual.
- **Las cláusulas de facturación se descartan al leer el PDF.** Las cuentas y los contactos no llegan a los agentes.
- **Datos de candidatos o clientes:** se elimina la frase entera y se avisa. Los nombres se cargan con
  `NEXOVA_CLIENT_NAMES` (separados por `|`).

## Límites conocidos

- Enviar significa dejar el mensaje en un buzón de salida (SQLite). Falta conectar el correo y resolver la dirección.
- La extracción cubre la redacción de los contratos de prueba. Otra redacción se marca como dudosa o ausente.
- AssessPro muestra variaciones menores durante el año. El sistema comprueba el máximo, no cuántas revisiones ha habido.
- El valor anual del contrato (312.000 EUR en JobReach Pro) no coincide con el gasto actual a precio nuevo (336.960 EUR).
  Para decidir quién aprueba se usa el del contrato.
