# Instalação no Windows (PowerShell). Executar na raiz do projeto:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".venv")) {
    Write-Host "A criar o ambiente virtual (.venv)..."
    python -m venv .venv
}
Write-Host "A instalar dependências..."
.\.venv\Scripts\python.exe -m pip install --upgrade pip --quiet
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt --quiet
Write-Host "A verificar o ambiente..."
.\.venv\Scripts\python.exe scripts\check_environment.py
Write-Host ""
Write-Host "Instalação concluída. Para iniciar: powershell -ExecutionPolicy Bypass -File scripts\run.ps1"
