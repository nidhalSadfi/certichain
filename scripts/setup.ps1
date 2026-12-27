# One-time setup: dependencies, secrets, a private PostgreSQL cluster, contract, migrations.
# Safe to run again. Usage: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
. "$PSScriptRoot\common.ps1"
New-Item -ItemType Directory -Force $Local | Out-Null

Write-Host '== Python packages'
if (-not (Test-Path $Python)) { & py -3 -m venv (Join-Path $Root 'backend\.venv'); Assert-Success 'Creating the virtual environment' }
& $Python -m pip install -q -r (Join-Path $Root 'backend\requirements.txt'); Assert-Success 'pip install'

Write-Host '== Node packages'
foreach ($folder in 'contracts', 'frontend', 'e2e') {
    Push-Location (Join-Path $Root $folder)
    try { & npm.cmd install --no-audit --no-fund --loglevel=error; Assert-Success "npm install in $folder" } finally { Pop-Location }
}

Write-Host '== Configuration'
& $Python (Join-Path $Root 'scripts\make_env.py'); Assert-Success 'Creating .env'
$settings = Read-Settings

Write-Host '== Database'
$bin = Find-PostgresBin
if (-not (Test-Path (Join-Path $PgData 'PG_VERSION'))) {
    $passwordFile = Join-Path $Local 'pgpass.tmp'
    [IO.File]::WriteAllText($passwordFile, $settings.DB_PASSWORD)
    try {
        & "$bin\initdb.exe" -D $PgData -U $settings.DB_USER -A scram-sha-256 --pwfile=$passwordFile --encoding=UTF8 --locale=C | Out-Null
        Assert-Success 'initdb'
    } finally { Remove-Item $passwordFile }
}
Start-Database
$env:PGPASSWORD = $settings.DB_PASSWORD
$connection = @('-h', '127.0.0.1', '-p', $settings.DB_PORT, '-U', $settings.DB_USER)
$exists = & "$bin\psql.exe" @connection -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$($settings.DB_NAME)'"
if ($exists -ne '1') { & "$bin\createdb.exe" @connection $settings.DB_NAME; Assert-Success 'createdb' }
Remove-Item Env:PGPASSWORD

Write-Host '== Smart contract'
Start-Chain
Publish-Contract

Write-Host '== Django'
& $Python (Join-Path $Root 'backend\manage.py') migrate --noinput; Assert-Success 'migrate'

Write-Host ''
Write-Host 'Setup finished. Next: scripts\start.ps1 (add -Demo the first time for sample data).'
