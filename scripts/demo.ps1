# Arranca toda la plataforma en local para la demo. Ctrl+C lo detiene todo.
#   pwsh scripts/demo.ps1
# La primera vez pide una contraseña para las cuentas de demostración (8 caracteres o más).
# Tras cambiar la interfaz, borra uis/backoffice/.next o define REBUILD=1.
# Opcionales, si ya están en el entorno: OPENAI_API_KEY, OPENAI_BASE_URL, DATABASE_URL.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$api = Join-Path $root 'services/api'

if (-not $env:JWT_SECRET) { $env:JWT_SECRET = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)) }
$env:APP_ENV = 'development'
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = $root
$env:PIPELINE_BACKEND = 'local'
$env:PIPELINE_LOCAL_SOURCE = Join-Path $root 'data/raw/telemetry_events.sample.json'
$env:PIPELINE_STATE_DIR = Join-Path $root 'data/eval'
$env:ACCESS_TOKEN_EXPIRE_MINUTES = '240'
$env:TELEMETRY_LOCAL_FILE = Join-Path $root 'data/eval/telemetry_events.local.jsonl'
$env:NEXT_PUBLIC_TELEMETRY_ENDPOINT = '/platform-api/telemetry/events'
$env:NEXT_PUBLIC_OFFICE = 'valencia'
# El proxy de Next no reenvía WebSocket: el chat de soporte habla directamente con la API.
$env:NEXT_PUBLIC_PLATFORM_WS_URL = 'ws://127.0.0.1:8000'
if (-not $env:QDRANT_URL -and -not $env:QDRANT_PATH) { $env:QDRANT_PATH = Join-Path $root 'data/qdrant' }

uv sync --project $api --python 3.12 -q
$python = Join-Path $api '.venv/Scripts/python.exe'
foreach ($app in 'services/talent-api', 'uis/backoffice') {
    if (-not (Test-Path (Join-Path $root "$app/node_modules"))) { npm ci --prefix (Join-Path $root $app) --no-audit --no-fund }
}
if (-not (Test-Path (Join-Path $api 'suppliers.db.json'))) {
    if (-not $env:DEMO_PASSWORD) { $env:DEMO_PASSWORD = Read-Host 'Contraseña para las cuentas de demostración' -MaskInput }
    & $python (Join-Path $root 'scripts/seed_demo_users.py'); if ($LASTEXITCODE) { exit 1 }
    Push-Location $api; & $python seed.py; & $python inventory_seed.py; Pop-Location
    & $python (Join-Path $root 'scripts/seed_incidents.py')
    & $python (Join-Path $root 'scripts/onboarding.py') --seed
    # Semana con datos de ejemplo para el informe semanal.
    & $python (Join-Path $root 'data/pipelines/pipeline.py') --week-start 2026-08-03 --trigger-source backfill
}

if (-not (Test-Path (Join-Path $root 'uis/backoffice/.next/BUILD_ID')) -or $env:REBUILD) {
    npm run build --prefix (Join-Path $root 'uis/backoffice'); if ($LASTEXITCODE) { exit 1 }
}

$jobs = @(
    Start-Process $python '-m uvicorn main:app --port 8000' -WorkingDirectory $api -NoNewWindow -PassThru
    Start-Process cmd '/c npm start' -WorkingDirectory (Join-Path $root 'services/talent-api') -NoNewWindow -PassThru
    Start-Process cmd '/c npm start -- -p 3001 -H 127.0.0.1' -WorkingDirectory (Join-Path $root 'uis/backoffice') -NoNewWindow -PassThru
)
try {
    # La primera vez la API puede tardar cerca de un minuto en arrancar.
    while (-not $jobs[0].HasExited) {
        try { Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 1 }
    }
    if ($jobs[0].HasExited) { throw 'La API no ha arrancado; mira el error de arriba.' }
    Write-Host "`nLista: http://127.0.0.1:3001  (entra, por ejemplo, con laura.mendoza@nexova.example)`n"
    Wait-Process -Id $jobs.Id
} finally { $jobs | ForEach-Object { taskkill /T /F /PID $_.Id 2>$null | Out-Null } }
