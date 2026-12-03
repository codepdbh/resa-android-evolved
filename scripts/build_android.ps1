param([ValidateSet('both', 'debug', 'release')][string]$Variant = 'both')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
& python (Join-Path $ProjectRoot 'tools/build_android.py') --variant $Variant
if ($LASTEXITCODE -ne 0) { throw 'Error al construir Touch Lab para Android' }
