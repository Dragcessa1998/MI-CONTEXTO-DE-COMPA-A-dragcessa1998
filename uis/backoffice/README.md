# Nexova — Backoffice interno (Hito 4 · integrado con la API del Hito 5)

App interna de Nexova (Next.js + TypeScript) con **layout propio** (sidebar), separada
de la web pública. Su panel consume **datos en vivo** de la **Nexova Talent API** (Hito 5)
por HTTP (con CORS), demostrando el stack completo de punta a punta:

Todas las vistas operativas están protegidas por el flujo JWT de AUTH-02. La app
incluye `/login`, `/register` y `/account/profile`; restaura la sesión con
`GET /auth/me`, adjunta `Authorization: Bearer` a las llamadas protegidas y
limpia la sesión ante logout o cualquier respuesta `401`.

AUTH-03 añade `/forgot-password`, `/reset-password` y
`/account/change-password`. El primer formulario siempre muestra una
confirmación neutra, el segundo consume el token de la URL y el tercero exige
sesión y valida la confirmación antes de llamar al API.

```
[ Backoffice :3000 ]  ──fetch (CORS)──►  [ Talent API :4000 ]  ──@logic──►  [ /src lógica Hito 2 ]
```

> Antes (Hito 4) el panel importaba la lógica del Hito 2 de forma **estática** en build.
> Ahora la obtiene **en tiempo de ejecución desde la API real**, que a su vez reutiliza
> esa misma lógica. El backoffice ya solo reutiliza los **tipos** de `@logic` para tipar
> las respuestas (misma fuente de verdad que el backend).

## Qué muestra el panel (`/`)

- **KPIs en vivo** desde `GET /reports/summary` y `GET /reports/fill-rate`: nº de candidatos,
  salario esperado medio, cobertura (% de procesos terminados en *Hired*) y mejor match.
- **Candidatos por estado** y **top de habilidades**.
- **Ranking** de candidatos para la vacante vía `GET /vacancies/:id/ranking` (scoring 0-100 del Hito 2).
- **Alta de candidato** (botón *Nuevo candidato*) → `POST /candidates`. Las validaciones de
  negocio del Hito 2 que devuelve la API (400) se muestran inline; al crear con éxito, el
  panel **se recalcula al instante** (KPIs, ranking y conteos).
- Estados de **carga / error / sin conexión** (con instrucciones para arrancar la API) y botón **Refrescar**.

## Vista de procesos (`/processes`)

Tablero (pipeline) de los **procesos de selección** agrupados por etapa, en vivo desde
`GET /processes`. Mover a un candidato de etapa hace `PATCH /processes/:id` y recarga el
tablero al instante. Las etiquetas de etapa se muestran en español (nunca el valor crudo).

## Vista de proveedores (`/suppliers`)

**Directorio de Proveedores** de Nexova (proyecto *Supplier Directory — Lightweight Storage API*),
en vivo desde la **Supplier API** (FastAPI + TinyDB, `services/api`, puerto `8000`,
configurable con `NEXT_PUBLIC_SUPPLIERS_API_URL`):

- Tabla con nombre, país, categorías (etiquetas en español), tarifa + moneda, renovación y estado.
- **Filtros por país y categoría** vía query params de la API, sin recargar la página.
- **Alta de proveedor** (`POST /suppliers`) con validación en cliente y errores **422** de Pydantic inline.
- **Editar tarifa** inline (`PATCH /suppliers/:id/rate`) y **activar/suspender** (`PATCH /suppliers/:id/status`),
  reflejados en la lista al instante con la respuesta de la API.
- Distinción visual activo (verde) / suspendido (rojo + fila atenuada) y aviso de
  **renovación de contrato en <60 días** (ámbar) o vencida (rojo).

```bash
cd services/api
uv run seed                          # carga los 15 proveedores del CONTEXT
uv run uvicorn main:app --port 8000
```

## Gestor de incidentes (`/incidents`)

Vista autenticada contra la API FastAPI acumulativa:

- Login JWT local y cierre de sesión; el token se conserva en `localStorage` y
  también habilita las llamadas del directorio de proveedores.
- Resumen independiente con totales por estado, categoría, origen y las cuatro
  sedes exactas del CONTEXT de Nexova.
- Formulario con validación inline, carga/disabled, confirmación, errores
  legibles y sede resaltada cuando el origen es **Sede**.
- Listado con filtros, estados loading/error/empty/data, reintento y avance del
  ciclo de vida. Si un PATCH falla, restaura visualmente el estado anterior.

La URL HTTP se configura con `NEXT_PUBLIC_PLATFORM_API_URL` (por defecto
`http://localhost:8000`).

La ruta `/support` usa `NEXT_PUBLIC_PLATFORM_WS_URL` (por defecto
`/platform-api` same-origin) para el chat token-a-token. El JWT viaja en el
subprotocolo WebSocket, nunca en la URL. Conserva `session_id` y
`client_id` en el navegador, rehidrata el historial al reconectar y permite
interrumpir una respuesta sin borrar el contenido parcial.

El seeder histórico se ejecuta desde la raíz:

```bash
services/api/.venv/bin/python scripts/seed_incidents.py
```

## Analizador CSV de incidentes (`/incident-analysis`)

Página accesible desde el menú del backoffice. Permite seleccionar un CSV,
enviarlo como `multipart/form-data` a la API y ver totales, inválidos por regla,
categorías, estados y satisfacción. Incluye estados de carga/error, etiquetas de
dominio legibles y descarga autenticada de `results.csv`. La interfaz solo recibe
métricas agregadas; nunca muestra emails ni descripciones individuales.
## Reporting semanal (`/reporting`)

Dashboard ejecutivo autenticado para Laura Mendoza y Elena Vargas. Consume
`GET /reporting/weekly-office-program-performance` y muestra los cuatro KPI del
pipeline de negocio: coste de materiales, kits entregados, frecuencia de
faltantes y frecuencia de variaciones de coste. La semana ISO/UTC siempre está
visible; los filtros de oficina y programa son locales y EUR/USD nunca se suman
entre sí. El token JWT se comparte con la sesión iniciada en `/incidents`.
## Gestión de inventario (`/inventory/*`)

Interfaz autenticada del inventario operativo de Nexova, conectada exclusivamente
a la API FastAPI mediante el cliente tipado central `src/lib/inventory.ts`:

- `/inventory/products`: catálogo, stock actual por sede y alta de activos con SKU único.
- `/inventory/orders/inbound`: entrada de unidades con activo, cantidad, proveedor y sede derivada.
- `/inventory/orders/outbound`: salida por asignación o consumo, stock reactivo y bloqueo previo
  cuando la cantidad solicitada supera las existencias. Los errores 400 de la API también se
  muestran dentro del formulario.
- `/inventory/orders`: historial unificado de entradas y salidas, con activo, sede, usuario UUID,
  fecha y detalle de trazabilidad.

Todas las rutas del backoffice redirigen a `/login` si no existe una sesión JWT válida. Las
operaciones de escritura envían `Authorization: Bearer <token>`, y un 401 limpia la sesión.

Para preparar los datos mínimos y arrancar el servicio:

```bash
cd services/api
uv run seed-inventory
JWT_SECRET="cambia-este-valor" uv run uvicorn main:app --port 8000
```

## Ejecutar (API + backoffice)

El panel necesita la API corriendo. En **dos terminales**:

La ruta `/rfps` cubre ahora recepción y generación: tras completar el análisis,
el botón **Generar propuesta** dispara el loop generador-evaluadores, muestra el
borrador y el resultado estructurado por departamento, y distingue una evaluación
superada de `needs_human_review` sin exponer valores crudos de estado.

También cubre la aprobación humana de Parte 3: inicia una pausa independiente
por departamento, muestra el propietario correcto, valida feedback para rechazo
o cambios y presenta el documento final únicamente cuando todas las ramas están
aprobadas.

```bash
# Terminal 1 — plataforma FastAPI (auth + inventario)
cd services/api
uv run seed-inventory
JWT_SECRET="cambia-este-valor" uv run uvicorn main:app --port 8000

# Terminal 2 — Backoffice
cd uis/backoffice
npm install
npm run dev            # http://localhost:3000
```

### Configuración

La API histórica de talento usa `NEXT_PUBLIC_API_URL`; auth e inventario usan
`NEXT_PUBLIC_PLATFORM_API_URL` (por defecto `http://localhost:8000`). Para apuntar a otra
instancia, crea `uis/backoffice/.env.local`:

```bash
NEXT_PUBLIC_API_URL=http://localhost:4000
NEXT_PUBLIC_PLATFORM_API_URL=http://localhost:8000
NEXT_PUBLIC_AUTH_API_URL=http://localhost:8000
NEXT_PUBLIC_INVENTORY_API_URL=http://localhost:8000
NEXT_PUBLIC_AUTH_API_URL=http://localhost:8000
NEXT_PUBLIC_SUPPLIERS_API_URL=http://localhost:8000
```

Si la API no está arrancada, el panel muestra un estado de error con los pasos para levantarla
(no rompe el build: `next build` no llama a la API).

## Reutilización sin duplicar

`tsconfig.json` mantiene el alias `@logic/* → ../../src/*`, pero ahora **solo para tipos**:

```ts
import type { Candidate, Vacancy } from "@logic/types/models";
```

Las capas de acceso viven en [`src/lib/api.ts`](src/lib/api.ts) para talento y
[`src/lib/inventory.ts`](src/lib/inventory.ts) para inventario; ningún componente de inventario
hace `fetch` directamente.
