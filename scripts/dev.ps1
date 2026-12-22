# Start the API (FastAPI, :8000) and the web UI (Next.js, :3000) for a local demo.
#
#   powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
#
# The launcher, not the app, loads the repo .env: the API keeps reading os.environ only, so
# tests and Cloud Run are unaffected. APP_ENV is forced to prod after loading, because only prod
# may read the live__ collections. No variable value is ever printed. Ctrl+C stops both.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path .env)) { Write-Error 'dev: .env not found at the repo root (copy .env.example)'; exit 2 }
if (-not (Test-Path web/node_modules)) { Write-Error "dev: run 'npm ci' in web/ first"; exit 2 }
# A leftover server would answer the health check and hide a failed start.
foreach ($port in 8000, 3000) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
        Write-Error "dev: port $port is already in use; stop the old server first"; exit 2
    }
}

# Minimal dotenv parser: KEY=VALUE lines, '#' comments, optional surrounding quotes.
foreach ($line in Get-Content .env -Encoding UTF8) {
    if ($line -match '^\s*(#|$)') { continue }
    if ($line -notmatch '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
        Write-Error 'dev: .env has a line that is not KEY=VALUE'; exit 2
    }
    $name = $Matches[1]
    $value = $Matches[2].Trim()
    if ($value.Length -ge 2 -and (($value[0] -eq '"' -and $value[-1] -eq '"') -or ($value[0] -eq "'" -and $value[-1] -eq "'"))) {
        $value = $value.Substring(1, $value.Length - 2)
    }
    Set-Item -Path "Env:$name" -Value $value
}
$env:APP_ENV = 'prod'
$env:PYTHONUTF8 = '1'
$env:GIT_COMMIT = (git rev-parse HEAD)

# Resolve uv.exe explicitly: Start-Process cannot launch a non-.exe shim that may come first on PATH.
$uv = (Get-Command uv.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$api = Start-Process -FilePath $uv -ArgumentList 'run', '--locked', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000' `
    -WorkingDirectory (Join-Path $root 'api') -NoNewWindow -PassThru
$loop = Start-Process -FilePath $uv -ArgumentList 'run', '--locked', '--project', 'api', 'python', 'scripts/ingest_loop.py' `
    -WorkingDirectory $root -NoNewWindow -PassThru
# The loop exits at once when a variable is missing; say so, but keep serving the API and web.
Start-Sleep -Seconds 3
if ($loop.HasExited) { Write-Warning 'dev: ingest worker loop failed to start (missing variable?)' }
else { Write-Host 'dev: ingest worker loop running' }
try {
    Write-Host 'dev: waiting for the API on http://127.0.0.1:8000/healthz ...'
    $ready = $false
    for ($i = 0; $i -lt 60 -and -not $ready; $i++) {
        if ($api.HasExited) { Write-Error 'dev: the API exited during startup'; exit 1 }
        try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:8000/healthz | Out-Null; $ready = $true }
        catch { Start-Sleep -Seconds 1 }
    }
    if (-not $ready) { Write-Error 'dev: the API did not answer in 60 s'; exit 1 }
    Write-Host 'dev: API ready; starting the web UI on http://localhost:3000'

    Push-Location (Join-Path $root 'web')
    try { npm run dev } finally { Pop-Location }
}
finally {
    # Kill the whole tree (uv -> python), not just uv.
    if (-not $loop.HasExited) { taskkill /PID $loop.Id /T /F | Out-Null }
    if (-not $api.HasExited) { taskkill /PID $api.Id /T /F | Out-Null }
}
