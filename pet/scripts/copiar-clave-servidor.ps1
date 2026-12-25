# Copia la clave del Gateway del servidor al portapapeles, sin mostrarla.
# Uso: copiar-clave-servidor.ps1 [alias SSH] [contenedor]
param([string]$Servidor = 'karen-local', [int]$Contenedor = 101)
$leer = 'import json;print(json.load(open("/var/lib/karen/.openclaw/openclaw.json"))["gateway"]["auth"]["token"])'
$clave = ($leer | ssh -T -o BatchMode=yes $Servidor "pct exec $Contenedor -- python3 -" | Out-String).Trim()
if ($clave.Length -lt 16) { Write-Host 'No pude leer la clave. No copie nada.'; exit 1 }
Set-Clipboard -Value $clave
Write-Host 'Clave copiada. Pegala en el pet; la borro del portapapeles en 2 minutos.'
Start-Sleep 120
if ((Get-Clipboard -Raw) -eq $clave) { Set-Clipboard -Value ' ' }
Write-Host 'Portapapeles limpio.'
