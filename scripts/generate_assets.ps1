$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$AssetsPackages = Join-Path $ProjectRoot '.build/python'
$OldPythonPath = $env:PYTHONPATH
try {
    if (-not (Test-Path -LiteralPath (Join-Path $AssetsPackages 'resvg_py'))) {
        & python -m pip install --disable-pip-version-check --target $AssetsPackages -r (Join-Path $ProjectRoot 'tools/requirements-assets.txt')
        if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias del generador' }
    }
    $env:PYTHONPATH = $AssetsPackages
    & python (Join-Path $ProjectRoot 'tools/generate_control_assets.py')
    if ($LASTEXITCODE -ne 0) { throw 'Error al generar los assets' }
} finally {
    $env:PYTHONPATH = $OldPythonPath
}
