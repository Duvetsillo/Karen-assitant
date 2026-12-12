[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$runtime = Join-Path $repo 'runtime'
$data = Join-Path $runtime '.private\mindspace-desktop'
$python = Join-Path $env:LOCALAPPDATA 'Python\pythoncore-3.14-64\python.exe'
$remoteKey = Join-Path $repo '.private\mindspace-server\operator.key'
if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath $remoteKey)) { throw 'Falta Python existente o la credencial privada del servidor.' }
& (Join-Path $PSScriptRoot 'start-mindspace.ps1') | Out-Null
$lock = [Threading.Mutex]::new($false,'Local\MindspaceDesktop')
$owned = $false
try {
    $owned = $lock.WaitOne(10000)
    if (-not $owned) { throw 'Otro inicio de Mindspace PC sigue en curso.' }
    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8788 -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($process.CommandLine -notlike '*-m mindspace.desktop*') { throw 'Puerto 8788 ocupado por otro proceso; no se modificó.' }
        Write-Output 'Mindspace PC ya escucha en http://127.0.0.1:8788/v4'; return
    }
    New-Item -ItemType Directory -Path $data -Force | Out-Null
    $principal = (whoami)
    & icacls $data /inheritance:r /grant:r "${principal}:(OI)(CI)F" 'SYSTEM:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'No se pudieron proteger los datos del PC.' }
    $localKey = Join-Path $data 'operator.key'
    if (-not (Test-Path -LiteralPath $localKey)) {
        $bytes = New-Object byte[] 48
        $random = [Security.Cryptography.RandomNumberGenerator]::Create()
        try { $random.GetBytes($bytes) } finally { $random.Dispose() }
        [IO.File]::WriteAllText($localKey,[Convert]::ToBase64String($bytes),[Text.Encoding]::ASCII)
    }
    # Reuse only the already configured index and scopes; do not create or reindex a vault.
    $config = 'C:\karen\.private\obsidian.json'
    $index = 'C:\karen\.private\obsidian-index.sqlite3'
    if ((Test-Path -LiteralPath $config) -and (Test-Path -LiteralPath $index)) {
        $env:KAREN_OBSIDIAN_CONFIG = $config
        $env:MINDSPACE_OBSIDIAN_INDEX = $index
    }
    $arguments = @('-B','-m','mindspace.desktop','--data',('"'+$data+'"'),'--token-file',('"'+$localKey+'"'),'--server-token-file',('"'+$remoteKey+'"'))
    Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $runtime -WindowStyle Hidden | Out-Null
    Write-Output 'Mindspace PC con réplica: http://127.0.0.1:8788/v4'
    Write-Output ('Clave local: '+$localKey)
} finally {
    if ($owned) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
