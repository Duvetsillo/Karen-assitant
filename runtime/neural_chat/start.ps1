# Abre el chat neuronal en el navegador. Cerrar esta ventana lo apaga.
$url = 'http://127.0.0.1:8790'
$ready = {
    param($url)
    try { (Invoke-RestMethod "$url/api/state" -TimeoutSec 2) -ne $null } catch { $false }
}
if (& $ready $url) {
    Write-Host "El chat ya estaba encendido: $url"
    Start-Process $url
    exit
}
$python = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $python)) { $python = 'python' }
Write-Host "Chat neuronal: $url  (deja esta ventana abierta)"
# El navegador se abre cuando el servidor responde, no antes.
Start-Job -ArgumentList $url, $ready.ToString() {
    param($url, $text)
    $ready = [scriptblock]::Create($text)
    foreach ($i in 1..60) {
        if (& $ready $url) { Start-Process $url; break }
        Start-Sleep -Milliseconds 500
    }
} | Out-Null
& $python "$PSScriptRoot\server.py"
if ($LASTEXITCODE) { Read-Host 'El chat no pudo arrancar. Pulsa Intro para cerrar' }
