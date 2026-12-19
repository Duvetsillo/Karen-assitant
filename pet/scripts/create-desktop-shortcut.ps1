[CmdletBinding()]
param([string]$VoiceRoot = 'C:\karen')

$ErrorActionPreference = 'Stop'
$petDirectory = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).ProviderPath
$electron = Join-Path $petDirectory 'node_modules\electron\dist\electron.exe'
$entry = Join-Path $petDirectory 'dist-electron\electron\main.js'
if (!(Test-Path -LiteralPath $electron -PathType Leaf) -or !(Test-Path -LiteralPath $entry -PathType Leaf)) {
    throw 'Compila el Pet antes de crear el acceso directo local.'
}
$voiceDirectory = (Resolve-Path -LiteralPath $VoiceRoot).ProviderPath
if (!(Test-Path -LiteralPath (Join-Path $voiceDirectory 'voice-runtime\Scripts\python.exe') -PathType Leaf)) {
    throw 'La carpeta elegida no contiene voice-runtime\Scripts\python.exe.'
}

$desktop = [Environment]::GetFolderPath('DesktopDirectory')
if ([string]::IsNullOrWhiteSpace($desktop)) { throw 'Windows no devolvió la carpeta del escritorio.' }
$shortcutPath = Join-Path $desktop 'Karen - Perfil temporal.lnk'
$arguments = ('"{0}" --desktop-client --settings "--voice-root={1}"' -f $petDirectory, $voiceDirectory)
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
if (Test-Path -LiteralPath $shortcutPath -PathType Leaf) {
    if ($shortcut.TargetPath -ne $electron -or $shortcut.Arguments -ne $arguments) {
        throw 'Ya existe un acceso directo con ese nombre y otro destino.'
    }
} else {
    $shortcut.TargetPath = $electron
    $shortcut.WorkingDirectory = $petDirectory
    $shortcut.Arguments = $arguments
    $shortcut.Description = 'Karen local temporal, con voz y globo. Sin conexión al Core.'
    $shortcut.Save()
}
Write-Output $shortcutPath
