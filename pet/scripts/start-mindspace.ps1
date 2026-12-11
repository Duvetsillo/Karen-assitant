[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$relayPath = Join-Path $PSScriptRoot 'mindspace-relay.cjs'
$relayLock = [Threading.Mutex]::new($false, 'Local\MindspaceServerRelay')
$owned = $false
try {
    $owned = $relayLock.WaitOne(10000)
    if (-not $owned) { throw 'Otro inicio de Mindspace sigue en curso.' }
    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8780 -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($process.CommandLine -notlike "*$relayPath*") { throw 'Puerto 8780 ocupado por otro proceso; no se modificó.' }
    } else {
        $nodePath = (Get-Command node -ErrorAction Stop).Source
        Start-Process -FilePath $nodePath -ArgumentList @(('"' + $relayPath + '"')) -WindowStyle Hidden | Out-Null
    }
    Write-Output 'Mindspace servidor: http://127.0.0.1:8780/v4'
} finally {
    if ($owned) { $relayLock.ReleaseMutex() }
    $relayLock.Dispose()
}
