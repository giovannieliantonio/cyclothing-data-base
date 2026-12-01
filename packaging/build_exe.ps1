# Build one-file Windows exe. No embebe credenciales.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
python -m pip install -r requirements.txt
# No copiar .env al bundle; se configura en runtime.
pyinstaller cyclothing.spec
Write-Host "OK -> dist/Cyclothing.exe"
