# Abre el chat neuronal en el navegador. Cerrar esta ventana lo apaga.
$python = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $python)) { $python = 'python' }
Start-Job { Start-Sleep 2; Start-Process 'http://127.0.0.1:8790' } | Out-Null
& $python "$PSScriptRoot\server.py"
