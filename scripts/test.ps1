# Runs every test: smart contract, backend and API, then the browser scenarios.
# Needs the project's PostgreSQL (it is started if necessary). The tests use their own databases and chains.
. "$PSScriptRoot\common.ps1"
Start-Database
Write-Host '== Smart contract'
Push-Location (Join-Path $Root 'contracts')
try { & npx.cmd hardhat test; Assert-Success 'Contract tests' } finally { Pop-Location }
Write-Host '== Backend and API'
& $Python (Join-Path $Root 'backend\manage.py') test accounts universities students certificates blockchain verification dashboard
Assert-Success 'Backend tests'
Write-Host '== Browser scenarios'
Push-Location (Join-Path $Root 'e2e')
try { & npx.cmd playwright test; Assert-Success 'Browser tests' } finally { Pop-Location }
Write-Host 'All tests passed.'
