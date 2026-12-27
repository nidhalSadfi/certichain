# Shared helpers for the CertiChain scripts.
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Local = Join-Path $Root '.local'
$PgData = Join-Path $Local 'pgdata'
$Python = Join-Path $Root 'backend\.venv\Scripts\python.exe'

function Read-Settings {
    $settings = @{}
    foreach ($line in Get-Content (Join-Path $Root '.env')) {
        if ($line -match '^\s*([A-Z_]+)=(.*)$') { $settings[$Matches[1]] = $Matches[2].Trim('"') }
    }
    $settings
}

function Find-PostgresBin {
    if ($env:PG_BIN) { return $env:PG_BIN }
    $found = Get-ChildItem "$env:ProgramFiles\PostgreSQL" -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '^\d+$' -and [int]$_.Name -ge 14 -and (Test-Path "$($_.FullName)\bin\initdb.exe") } |
        Sort-Object { [int]$_.Name } -Descending | Select-Object -First 1
    if (-not $found) { throw 'PostgreSQL 14 or newer was not found. Install it, or set PG_BIN to its bin folder.' }
    Join-Path $found.FullName 'bin'
}

function Test-Port([int]$Port) {
    $client = New-Object Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); $true } catch { $false } finally { $client.Dispose() }
}

function Wait-Port([int]$Port, [string]$Name) {
    for ($i = 0; $i -lt 60; $i++) { if (Test-Port $Port) { return }; Start-Sleep -Milliseconds 500 }
    throw "$Name did not start on port $Port. See the logs in $Local."
}

function Assert-Success([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step failed (exit code $LASTEXITCODE)." }
}

function Start-Database {
    $port = [int](Read-Settings).DB_PORT
    if (Test-Port $port) { Write-Host "PostgreSQL already listening on port $port"; return }
    # Start-Process keeps the server from holding on to this console's output.
    Start-Process (Join-Path (Find-PostgresBin) 'pg_ctl.exe') -WindowStyle Hidden -ArgumentList `
        "start -D `"$PgData`" -l `"$Local\postgres.log`" -o `"-p $port -h 127.0.0.1`""
    Wait-Port $port 'PostgreSQL'
    Write-Host "PostgreSQL started on port $port"
}

function Start-Chain {
    $port = ([Uri](Read-Settings).BLOCKCHAIN_RPC_URL).Port
    if (Test-Port $port) { Write-Host "Blockchain already listening on port $port"; return }
    $process = Start-Process node -ArgumentList 'scripts/ganache.js' -WorkingDirectory (Join-Path $Root 'contracts') `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput "$Local\ganache.log" -RedirectStandardError "$Local\ganache.err.log"
    Set-Content "$Local\ganache.pid" $process.Id
    Wait-Port $port 'Ganache'
    Write-Host "Ganache started on port $port"
}

function Publish-Contract {
    Push-Location (Join-Path $Root 'contracts')
    try { & npx.cmd hardhat run scripts/deploy.js --network ganache; Assert-Success 'Contract deployment' } finally { Pop-Location }
}
