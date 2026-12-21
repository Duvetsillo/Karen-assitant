[CmdletBinding()]
param(
    [string]$ExecutablePath = (Join-Path $env:LOCALAPPDATA 'Programs\Karen Desktop Pet\Karen Desktop Pet.exe')
)

$ErrorActionPreference = 'Stop'
$executable = (Resolve-Path -LiteralPath $ExecutablePath).ProviderPath
if ((Get-Item -LiteralPath $executable).VersionInfo.ProductVersion -ne '1.10.4.0') {
    throw 'El ejecutable no es Karen Desktop 1.10.4.'
}

$shortcutPaths = @(
    (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Karen Desktop Pet.lnk'),
    (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Karen Desktop Pet.lnk')
)
$backupRoot = Join-Path $env:LOCALAPPDATA ('Karen Desktop shortcut backups\1.10.4-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
$shell = New-Object -ComObject WScript.Shell

foreach ($path in $shortcutPaths) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
    $shortcut = $shell.CreateShortcut($path)
    if ($shortcut.TargetPath -ne $executable) {
        throw "Se conservó un acceso directo con destino diferente: $path"
    }
    if ($shortcut.Arguments -eq '--resume') { continue }
    if ($shortcut.Arguments) {
        throw "Se conservó un acceso directo con argumentos existentes: $path"
    }
    Copy-Item -LiteralPath $path -Destination (Join-Path $backupRoot (Split-Path $path -Leaf))
    $shortcut.Arguments = '--resume'
    $shortcut.WorkingDirectory = Split-Path -Parent $executable
    $shortcut.Save()
}

Write-Output "Accesos de Karen configurados para reanudar tras un cierre completo. Respaldo: $backupRoot"
