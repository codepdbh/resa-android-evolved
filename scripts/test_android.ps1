param([string]$Serial = '')
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$TestArguments = @((Join-Path $ProjectRoot 'tools/test_android.py'))
if ($Serial) { $TestArguments += @('--serial', $Serial) }
& python @TestArguments
if ($LASTEXITCODE -ne 0) { throw 'Fallo al verificar Touch Lab en Android' }
