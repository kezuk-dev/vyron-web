# Lance l'API Vyron (et le site construit dans web\dist, s'il l'est) sur ce PC, avec une base SQLite (vyron.db).
#   powershell -ExecutionPolicy Bypass -File lancer-api.ps1                     http://127.0.0.1:8000
#   ... -Port 8080 -Hote 0.0.0.0                                                ouvert au réseau
# La première fois, il fait l'environnement Python (.venv) et y installe les paquets.
param(
    [int]$Port = 8000,
    [string]$Hote = '127.0.0.1'
)
$ErrorActionPreference = 'Stop'
$ici = $PSScriptRoot
$venv = Join-Path $ici '.venv\Scripts\python.exe'
if (-not (Test-Path $venv)) {
    $python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
    if (-not (Test-Path $python)) { $python = (Get-Command python -ErrorAction Stop).Source }
    Write-Host "Environnement Python : $ici\.venv"
    & $python -m venv (Join-Path $ici '.venv')
    & $venv -m pip install -q -r (Join-Path $ici 'requirements-dev.txt')
    if ($LASTEXITCODE -ne 0) { throw "L'installation des paquets Python a échoué." }
}
# --proxy-headers : derrière un proxy HTTPS (nginx, Caddy), l'adresse des serveurs liés est la vraie.
& $venv -m uvicorn --factory vyron_api.main:create_app --app-dir $ici --host $Hote --port $Port --proxy-headers
