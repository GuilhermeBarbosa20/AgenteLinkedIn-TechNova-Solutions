# Arranque da aplicação no Windows (PowerShell). Executar na raiz do projeto:
#   powershell -ExecutionPolicy Bypass -File scripts\run.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".venv\Scripts\streamlit.exe")) {
    Write-Host "Ambiente não instalado. Executa primeiro scripts\setup.ps1" -ForegroundColor Yellow
    exit 1
}
Write-Host "A iniciar o LinkedIn AI Growth Agent em http://localhost:8501 (Ctrl+C para terminar)"
.\.venv\Scripts\streamlit.exe run app.py --browser.serverAddress localhost
