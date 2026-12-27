# Stops the project's own blockchain and PostgreSQL cluster. Other PostgreSQL services are not touched.
. "$PSScriptRoot\common.ps1"
$pidFile = Join-Path $Local 'ganache.pid'
if (Test-Path $pidFile) {
    $process = Get-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue
    if ($process -and $process.ProcessName -eq 'node') { Stop-Process -Id $process.Id; Write-Host 'Ganache stopped' }
    Remove-Item $pidFile
}
if (Test-Path (Join-Path $PgData 'postmaster.pid')) {
    & (Join-Path (Find-PostgresBin) 'pg_ctl.exe') stop -D $PgData -m fast
}
