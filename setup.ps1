# ─────────────────────────────────────────────────────────────
#  setup.ps1  —  venv creation + two-stage dependency install
#  Usage:  .\setup.ps1
# ─────────────────────────────────────────────────────────────

$VenvDir = ".venv"
$Pip = "$VenvDir\Scripts\pip.exe"
$Python = "$VenvDir\Scripts\python.exe"

Write-Host "`n[1/5] Creating virtual environment in $VenvDir ..." -ForegroundColor Cyan
python -m venv $VenvDir
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: venv creation" -ForegroundColor Red; exit 1 }

Write-Host "`n[2/5] Upgrading pip inside venv ..." -ForegroundColor Cyan
& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: pip upgrade" -ForegroundColor Red; exit 1 }

Write-Host "`n[3/5] Installing core backend packages ..." -ForegroundColor Cyan
& $Pip install `
    "fastapi==0.115.6" `
    "uvicorn[standard]==0.32.1" `
    "sqlalchemy==2.0.50" `
    "psycopg2-binary==2.9.12" `
    "serpapi==1.0.2" `
    "google-search-results==2.4.2" `
    "ollama==0.6.2" `
    "apscheduler==3.11.2" `
    "python-dotenv>=1.0.0" `
    "httpx>=0.25.0" `
    "requests>=2.31.0" `
    "pytz>=2024.1"
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: core packages" -ForegroundColor Red; exit 1 }

Write-Host "`n[4/5] Installing Arize Phoenix + OpenTelemetry (with version constraints) ..." -ForegroundColor Cyan
# uvicorn is already pinned at 0.32.1 — constraints.txt prevents pip from
# backtracking to old versions that require uvloop (not supported on Windows)
& $Pip install `
    arize-phoenix `
    opentelemetry-sdk `
    opentelemetry-instrumentation-ollama `
    -c constraints.txt
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: Phoenix/OTel packages" -ForegroundColor Red; exit 1 }

Write-Host "`n[5/5] All done!" -ForegroundColor Green
Write-Host ""
Write-Host "  Activate venv  :  .\.venv\Scripts\Activate.ps1" -ForegroundColor Yellow
Write-Host "  Start backend  :  python -m uvicorn backend.main:app --reload --port 8000" -ForegroundColor Yellow
Write-Host "  Phoenix UI     :  http://localhost:6006" -ForegroundColor Yellow
Write-Host ""
