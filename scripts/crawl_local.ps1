# Run the phapluat.gov.vn crawler from this machine against the configured (cloud) project.
#
#   powershell -ExecutionPolicy Bypass -File scripts/crawl_local.ps1 [--max-new N] [--dry-run] ...
#
# phapluat.gov.vn answers HTTP 403 to GitHub-hosted runners (datacenter IPs), so the crawl must
# run from a machine in Vietnam. Loads the repo .env like scripts/dev.ps1; no variable value is
# ever printed, only the NAME of a missing one. Arguments go to crawl.py.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path .env)) { Write-Error 'crawl_local: .env not found at the repo root (copy .env.example)'; exit 2 }

# Minimal dotenv parser: KEY=VALUE lines, '#' comments, optional surrounding quotes.
foreach ($line in Get-Content .env -Encoding UTF8) {
    if ($line -match '^\s*(#|$)') { continue }
    if ($line -notmatch '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
        Write-Error 'crawl_local: .env has a line that is not KEY=VALUE'; exit 2
    }
    $name = $Matches[1]
    $value = $Matches[2].Trim()
    if ($value.Length -ge 2 -and (($value[0] -eq '"' -and $value[-1] -eq '"') -or ($value[0] -eq "'" -and $value[-1] -eq "'"))) {
        $value = $value.Substring(1, $value.Length - 2)
    }
    Set-Item -Path "Env:$name" -Value $value
}
$env:PYTHONUTF8 = '1'

# --dry-run writes nothing, so only DATABASE_URL is needed (mirrors crawl.py).
$required = @('DATABASE_URL')
if ($args -notcontains '--dry-run') { $required += 'SUPABASE_URL', 'SUPABASE_SERVICE_ROLE_KEY' }
foreach ($name in $required) {
    if (-not [Environment]::GetEnvironmentVariable($name)) {
        Write-Error "crawl_local: $name is not set in .env"; exit 2
    }
}

$uv = (Get-Command uv.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
& $uv run --locked --project api python scripts/crawl.py @args
exit $LASTEXITCODE
