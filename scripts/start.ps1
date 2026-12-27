# Starts the database, blockchain and web server. Ctrl+C stops the web server; stop.ps1 stops the rest.
# -Demo adds sample data. -Lan also accepts connections from your local network (for scanning with a phone).
param([switch]$Demo, [switch]$Lan)
. "$PSScriptRoot\common.ps1"
$manage = Join-Path $Root 'backend\manage.py'
Start-Database
Start-Chain
Publish-Contract
& $Python $manage migrate --noinput; Assert-Success 'migrate'
if ($Demo) { & $Python $manage seed_demo; Assert-Success 'seed_demo' }
Write-Host ''
Write-Host 'CertiChain: http://localhost:8000   (Ctrl+C to stop)'
& $Python $manage runserver $(if ($Lan) { '0.0.0.0:8000' } else { '127.0.0.1:8000' }) --noreload
