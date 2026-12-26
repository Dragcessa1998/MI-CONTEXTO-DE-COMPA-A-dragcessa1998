# Nexova — Operations Platform API

Registro oficial y único de los **proveedores externos** de Nexova (job boards, ATS,
formación, nóminas, oficinas…), en sustitución de la hoja de cálculo que Patricia Solís
(HR Manager) compartía por email. Proyecto del syllabus **"Supplier Directory — Lightweight
Storage API"**, solicitado por el CTO Sergio Molina.

**Stack:** FastAPI + TinyDB + Pydantic + PyJWT, gestionado con [`uv`](https://docs.astral.sh/uv/).
**Stack:** FastAPI + TinyDB + SQLModel/PostgreSQL + Pydantic + JWT, gestionado con [`uv`](https://docs.astral.sh/uv/).
El modelo, las categorías, los estados y los datos del seeder replican **exactamente**
[CONTEXT.md](CONTEXT.md) (CONTEXT-nexova · supplier-directory).

## Ejecutar

```bash
cd services/api
cp .env.example .env                 # sustituye JWT_SECRET por un secreto aleatorio
uv run seed                          # carga inicial (idempotente, confirma el conteo)
uv run seed-inventory                # 6 assets, 4 entradas y 3 salidas (idempotente)
uv run uvicorn main:app --port 8000  # API + Swagger UI en http://localhost:8000/docs
uv run --group dev pytest -q         # pruebas de aceptación en TinyDB aislada
```

> `uv` instala Python y las dependencias automáticamente la primera vez.

Genera un secreto local seguro, por ejemplo con `openssl rand -hex 32`, y no lo
subas al repositorio. `ACCESS_TOKEN_EXPIRE_MINUTES` controla la vida del token.

Para Supabase, copia en `DATABASE_URL` la URI del **Transaction pooler**. Si la
variable está vacía, el desarrollo local usa `inventory.db`, que está ignorado
por Git. TinyDB sigue siendo la fuente exclusiva de usuarios y autenticación.
Para recuperación de contraseña, configura `RESEND_API_KEY`,
`PASSWORD_RESET_FROM_EMAIL` y `PASSWORD_RESET_FRONTEND_URL`. El token dura 30
minutos por defecto (`PASSWORD_RESET_EXPIRE_MINUTES`, permitido: 15–60), sólo se
guarda hasheado en TinyDB y se invalida después del primer uso. En desarrollo,
el remitente de onboarding de Resend permite probar sin dominio propio dentro
de las restricciones de la cuenta.

## Autenticación

1. Registra una cuenta con `POST /users`; siempre nace con rol `user` y su perfil
   uno-a-uno se crea en la misma operación.
2. Inicia sesión con `POST /auth/login` y copia `access_token`.
3. En Swagger, pulsa **Authorize** y pega el token. Las seis operaciones del
   directorio `/suppliers` requieren `Authorization: Bearer <token>`.

Rutas principales:

- `POST /users` público; listado y CRUD de credenciales protegidos. Un usuario
  solo accede a su cuenta, salvo administradores.
- `POST /auth/login` (JSON), `POST /auth/token` (formulario OAuth2 de Swagger) y
  `GET /auth/me`.
- `POST /auth/forgot-password`, `POST /auth/reset-password` y el endpoint
  autenticado `POST /auth/change-password`.
- `GET /profiles/me` y `PUT /profiles/me`; nombre, teléfono y dirección nunca
  viven en la tabla de credenciales.
- `/suppliers`: alta, listado, detalle, cambios de tarifa/estado y borrado,
  todos protegidos por la dependencia compartida `get_current_user`.

Las respuestas nunca incluyen la contraseña ni su hash. Token ausente,
malformado, expirado o perteneciente a un usuario inactivo devuelve `401`; un
intento de acceder a credenciales ajenas devuelve `403`.

## Gestor centralizado de incidentes

El módulo `/api/incidents` está autenticado y usa exactamente las categorías,
sedes, orígenes y transiciones de Nexova. La lógica de validación histórica y
del ciclo de vida vive en `packages/shared/nexova_shared/incidents.py`, y es
reutilizada por la API y el seeder.

Desde la raíz del monorepo:

```bash
services/api/.venv/bin/python scripts/seed_incidents.py
# 100 filas · 96 válidas/insertadas · 4 inválidas sin mostrar emails
# segunda ejecución: 0 insertadas · 96 omitidas
```

El `ticket_id` determina el `doc_id` de TinyDB para garantizar idempotencia,
pero no se almacena ni se expone como campo del incidente. El resumen esperado
tras sembrar es: estados 27 abiertos, 56 resueltos y 13 descartados; categorías
49 fallos técnicos, 35 errores de proceso y 12 quejas de cliente.

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/api/incidents` | Crea; errores de campos en JSON con `400` |
| GET | `/api/incidents` | Lista y filtra por status/origin/branch/category |
| GET | `/api/incidents/summary` | Totales por estado, categoría, origen y sede |
| GET | `/api/incidents/{id}` | Detalle o `404` |
| PATCH | `/api/incidents/{id}/status` | Solo transiciones válidas del ciclo de vida |
| POST | `/api/incidents/analyze` | Recibe CSV multipart y devuelve métricas agregadas |
| GET | `/api/incidents/results/export` | Descarga el último análisis como `results.csv` |

Las excepciones no controladas responden con un `500` genérico y nunca exponen
una traza. Un bloqueo reentrante serializa cada operación completa de TinyDB,
porque FastAPI atiende en paralelo y JSONStorage comparte un cursor de archivo.

### Analizador de archivos de incidentes

La lógica del proyecto **Company Incident File Analyzer** vive una sola vez en
`packages/shared/nexova_shared/incident_analysis.py`. El script raíz `analyze.py`
y los dos endpoints anteriores importan ese módulo; no duplican validaciones ni
cálculos. Contra `data/incidents-nexova.csv` produce exactamente 100 filas, 96
válidas, 4 inválidas, categorías 28/18/21/17/12, estados 27/56/13 y satisfacción
media 3,84. Ninguna salida incluye emails ni datos de filas individuales.

```bash
# CLI interactiva; responde y para crear results.csv
python analyze.py data/incidents-nexova.csv

# 46 pruebas: regresiones previas + CLI + análisis + upload/export
cd services/api
uv run --group dev pytest -q
```
## Inventario con ORM y doble base de datos

El inventario de equipos de Nexova vive en PostgreSQL/Supabase mediante SQLModel,
mientras usuarios y JWT permanecen en TinyDB. Cada petición obtiene su propia
sesión SQLModel mediante `Depends(get_db)`; no existe una sesión global.

- `Asset`, `AssetEntry` y `AssetExit` respetan los nombres del contexto NXV-0201.
- `current_stock` no es una columna: se calcula como entradas menos salidas por
  activo y oficina.
- Una salida que exceda el stock se rechaza con `400` antes de persistir.
- `allocation` exige `assigned_to`; `consumption` exige que sea nulo.
- Todas las escrituras guardan el UUID del usuario TinyDB autenticado.
- El listado de órdenes precarga el activo con `selectinload`, evitando N+1.

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET/POST | `/inventory/products` | Lista con stock calculado / alta autenticada |
| GET | `/inventory/products/{id}` | Detalle con stock calculado |
| POST | `/inventory/orders/inbound` | Registra recepción autenticada |
| POST | `/inventory/orders/outbound` | Registra asignación/consumo autenticado |
| GET | `/inventory/orders` | Entradas y salidas con datos del activo |

### Solución de problemas (macOS)

Si `uv run seed` falla con `ModuleNotFoundError: No module named 'seed'`: en carpetas
sincronizadas (iCloud/Desktop), macOS puede marcar los archivos del venv con el flag
`hidden` y Python ignora los `.pth` ocultos. Arréglalo con:

```bash
chflags -R nohidden .venv && uv run seed
# alternativa que no depende del venv editable:
uv run python seed.py
```

## Endpoints

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/users` | Registro público; crea credenciales y perfil enlazado |
| GET/PUT/DELETE | `/users`, `/users/{id}` | CRUD protegido con control de propiedad/admin |
| POST | `/auth/login` | Valida credenciales y entrega un JWT firmado |
| POST | `/auth/token` | Adaptador OAuth2 para **Authorize** en Swagger |
| GET | `/auth/me` | Usuario y perfil autenticados |
| POST | `/auth/forgot-password` | Respuesta neutra y envío del enlace con Resend |
| POST | `/auth/reset-password` | Consume un token corto y de un solo uso |
| POST | `/auth/change-password` | Cambio autenticado tras verificar la contraseña actual |
| GET/PUT | `/profiles/me` | Consulta y actualización del perfil propio |
| POST | `/suppliers` | Alta protegida (422 si la entrada es inválida) |
| GET | `/suppliers?country=&category=` | Lista protegida; filtra por país y/o categoría |
| GET | `/suppliers/{id}` | Detalle protegido por ID (404 si no existe) |
| PATCH | `/suppliers/{id}/rate` | Actualiza tarifa; protegida |
| PATCH | `/suppliers/{id}/status` | Activa/suspende; protegida |
| DELETE | `/suppliers/{id}` | Elimina; protegida |
| GET | `/health` | Estado del servicio |

## RFP: generación y evaluación de propuestas

Después de que `POST /api/rfps` complete la recepción y deje el ticket en
`intake_complete`, `POST /api/rfps/{ticket_id}/draft` inicia la Parte 2. El
backend reutiliza metadatos y aspectos clave persistidos, genera una sección por
departamento y ejecuta en paralelo los evaluadores de legibilidad, relevancia y
cumplimiento. El detalle del ticket expone borradores, historial de evaluaciones
y número de iteración. La arquitectura y ejemplos pass/fail están en
`docs/rfp/RFP_RESPONSE_GENERATION.md`.

La Parte 3 añade `POST /api/rfps/{ticket_id}/approvals/start`, reanudación por
departamento en `/approvals/{department_id}/resume`, trazas en `/approvals/trace`
y el documento consolidado en `/final`. Cada rama pausa con un `interrupt` real
y se conserva mediante un checkpointer SQLite durable; tickets, decisiones y
documentos siguen persistidos en PostgreSQL. Véase
`docs/rfp/RFP_APPROVAL_COMPLETION.md`.

## Tiempo real: SSE y chat WebSocket

`GET /api/rfps/events` envía `rfp_ticket_created` mediante SSE autenticado, con
keep-alive y replay por `Last-Event-ID`. `/agent/ws/{session_id}` expone el mismo
agente de soporte sobre WebSocket: el JWT va en el subprotocolo
`nexova.jwt.<token>` (nunca en la URL) y `client_id` va en el handshake, los
deltas se publican como `token_chunk` y `interrupt_requested` cancela el stream
activo antes de crear un turno nuevo. El contrato y las pruebas están en
`docs/realtime/`.

Todo `/api/rfps` exige rol `manager` o `admin`; autenticar como usuario de soporte
no concede permiso para generar ni aprobar propuestas.

## Controles de seguridad de IA

`/agent/query`, `/knowledge/query` y el resumen de guardrails requieren JWT. Las
rutas que invocan modelos comparten un límite temporal configurable con
`MODEL_RATE_LIMIT_REQUESTS` y `MODEL_RATE_LIMIT_WINDOW_SECONDS`; una cuota
agotada responde `429` y `Retry-After`.

`agent/guardrails.py` valida y normaliza toda entrada directa. El pipeline RAG
escapa y delimita cada fragmento recuperado como fuente externa no confiable,
neutralizando instrucciones incrustadas antes de construir el prompt. El
informe, las brechas abiertas y los comandos de evidencia están en
`docs/security/NIST_AI_SECURITY_REPORT.md`.

```bash
uv run --project services/api --group dev pytest -q services/api/tests/test_ai_security.py
uv run python scripts/security/check_tracked_secrets.py
```

### Validaciones (Pydantic → 422 antes de tocar TinyDB)

- `status` solo `active` / `suspended` · `monthly_rate` > 0 · `categories` ⊆ lista válida (mín. 1).
- **Moneda por país** (restricción del CONTEXT): `Spain → EUR`, `USA → USD`; combinaciones inconsistentes se rechazan.
- `rate_updated_at` lo **genera el sistema** (no se acepta del cliente): modelos de entrada (`SupplierIn`) y respuesta (`SupplierOut`) separados; los campos desconocidos también producen `422`.

### Ejemplos

```bash
TOKEN="pega-aqui-el-access-token"
curl -H "Authorization: Bearer $TOKEN" "localhost:8000/suppliers?country=Spain"
curl -H "Authorization: Bearer $TOKEN" "localhost:8000/suppliers?category=ats_software"
curl -X PATCH localhost:8000/suppliers/4/rate -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"monthly_rate": 325.0}'
curl -X PATCH localhost:8000/suppliers/5/status -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"status": "active"}'
```

## Estructura (la que pide la rúbrica)

```text
services/api/
  main.py           ← aplicación FastAPI (+ CORS para uis/backoffice)
  models.py         ← contratos Pydantic del directorio
  auth_models.py    ← contratos separados de credenciales y perfil
  auth_service.py   ← CRUD TinyDB sin acoplarlo a HTTP
  security.py       ← bcrypt, JWT y get_current_user
  incident_models.py / incident_service.py
  inventory_models.py / schemas.py / inventory_seed.py
  database.py       ← TinyDB + engine SQLModel + sesión por petición
  routes/
    auth.py         ← login y usuario autenticado
    users.py        ← registro y CRUD protegido
    profiles.py     ← perfil propio protegido
    suppliers.py    ← seis operaciones protegidas del directorio
    incidents.py    ← CRUD, filtros, ciclo de vida y resumen
    inventory.py    ← activos, entradas, salidas y stock derivado
  seed.py           ← carga inicial (uv run seed)
```

El frontend está en `uis/backoffice` → página **/suppliers** (tabla, filtros por país y
categoría sin recargar, alta con errores 422 inline, edición de tarifa, activar/suspender
con badge de color y aviso de renovaciones en <60 días).
