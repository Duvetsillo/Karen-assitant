[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$appPath = Join-Path $env:LOCALAPPDATA 'Programs\Karen Desktop Pet\Karen Desktop Pet.exe'
if (-not (Test-Path -LiteralPath $appPath)) { throw 'No se encontró Karen Desktop Pet instalada.' }
try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 3 }
catch { throw 'Ollama del PC no responde en 11434. No se cambió al servidor ni a cloud.' }
if (-not (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18789 -State Listen -ErrorAction SilentlyContinue)) {
    $task = Get-ScheduledTask -TaskName 'OpenClaw Gateway' -ErrorAction Stop
    Start-ScheduledTask -InputObject $task
    for ($attempt=0; $attempt -lt 30; $attempt++) {
        if (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18789 -State Listen -ErrorAction SilentlyContinue) { break }
        Start-Sleep -Milliseconds 200
    }
    if (-not (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18789 -State Listen -ErrorAction SilentlyContinue)) { throw 'No inició el Gateway local del PC.' }
}
Start-Process -FilePath $appPath -ArgumentList '--settings' -WindowStyle Hidden | Out-Null
Write-Output 'Karen PC: Gateway local 18789 y Ollama local 11434. Se conserva el perfil de usuario.'
