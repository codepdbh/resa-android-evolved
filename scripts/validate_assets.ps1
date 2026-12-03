$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$OldPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $ProjectRoot '.build/python'
    & python (Join-Path $ProjectRoot 'tools/validate_control_assets.py')
    if ($LASTEXITCODE -ne 0) { throw 'Error en la validacion de los assets' }
} finally {
    $env:PYTHONPATH = $OldPythonPath
}
