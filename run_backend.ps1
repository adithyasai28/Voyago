# ─────────────────────────────────────────────────────────────
#  run_backend.ps1  —  Activate venv and start FastAPI server
#  Usage:  .\run_backend.ps1
# ─────────────────────────────────────────────────────────────

$VenvDir = ".venv"

if (-not (Test-Path "$VenvDir\Scripts\Activate.ps1")) {
    Write-Host "[ERROR] venv not found. Run .\setup.ps1 first." -ForegroundColor Red
    exit 1
}

Write-Host "[backend] Activating venv ..." -ForegroundColor Cyan
& "$VenvDir\Scripts\Activate.ps1"

Write-Host "[backend] Starting FastAPI on http://localhost:8000 ..." -ForegroundColor Green
Write-Host "[backend] Phoenix dashboard → http://localhost:6006`n" -ForegroundColor Yellow

python -m uvicorn backend.main:app --reload --port 8000
