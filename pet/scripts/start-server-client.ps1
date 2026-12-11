[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$relayPath = Join-Path $PSScriptRoot 'server-relay.cjs'
$appPath = Join-Path $env:LOCALAPPDATA 'Programs\Karen Desktop Pet\Karen Desktop Pet.exe'
if (-not (Test-Path -LiteralPath $appPath)) { throw 'No se encontró Karen Desktop Pet instalada.' }
$relayLock = [Threading.Mutex]::new($false, 'Local\KarenServerRelay')
$owned = $false
try {
    $owned = $relayLock.WaitOne(10000)
    if (-not $owned) { throw 'Otro inicio de Karen sigue en curso.' }
    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18790 -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($process.CommandLine -notlike "*$relayPath*") { throw 'Puerto 18790 ocupado por otro proceso; no se modificó.' }
    } else {
        $nodePath = (Get-Command node -ErrorAction Stop).Source
        Start-Process -FilePath $nodePath -ArgumentList @(('"' + $relayPath + '"')) -WindowStyle Hidden | Out-Null
        for ($attempt=0; $attempt -lt 30; $attempt++) {
            if (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18790 -State Listen -ErrorAction SilentlyContinue) { break }
            Start-Sleep -Milliseconds 100
        }
        if (-not (Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18790 -State Listen -ErrorAction SilentlyContinue)) { throw 'No inició el transporte del servidor.' }
    }
    Start-Process -FilePath $appPath -WindowStyle Hidden | Out-Null
} finally {
    if ($owned) { $relayLock.ReleaseMutex() }
    $relayLock.Dispose()
}
