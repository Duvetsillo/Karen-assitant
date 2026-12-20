[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$pet = Split-Path $PSScriptRoot -Parent
$electron = Join-Path $pet 'node_modules\electron\dist\electron.exe'
$entry = Join-Path $PSScriptRoot 'mindspace-workspace.cjs'
$icon = Join-Path $pet 'assets\karen.ico'
if (-not (Test-Path -LiteralPath $electron -PathType Leaf)) {
    throw 'Falta Electron del checkout. El acceso directo requiere el runtime existente del PET.'
}

$desktop = [Environment]::GetFolderPath([Environment+SpecialFolder]::DesktopDirectory)
$link = Join-Path $desktop 'Karen - Sala de trabajo.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($link)
if ((Test-Path -LiteralPath $link) -and
    ($shortcut.TargetPath -ne $electron -or $shortcut.Arguments -ne ('"' + $entry + '"'))) {
    throw 'Ya existe un acceso directo distinto con ese nombre.'
}
$shortcut.TargetPath = $electron
$shortcut.Arguments = '"' + $entry + '"'
$shortcut.WorkingDirectory = $pet
$shortcut.IconLocation = "$icon,0"
$shortcut.Description = 'Sala de trabajo local de Karen, Aqua y Rebecca'
$shortcut.Save()
Write-Output $link
