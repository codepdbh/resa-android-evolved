<#
Ejecuta gta_sa_standalone.exe (ReSA) sin molestar al usuario:
 - carpeta de pruebas propia en .build\resa-run con JUNCTIONS de anim/audio/data/models/movies/text hacia la copia del usuario
   (no se copia ni se modifica nada de "Gta SA\GTA San Andreas"); DLL pequenas y stream.ini se copian;
 - partidas y ajustes en .build\resa-run\userfiles (nunca en Documentos);
 - lanzamiento con tools\launcher\NoFocusLauncher.cs: ventana sin foco, en la esquina, audio del proceso silenciado,
   ajustes globales de Windows guardados y restaurados, capturas periodicas.
Uso: powershell -File scripts\run_resa_standalone.ps1 [-Exe <ruta>] [-LimitS 180] [-ShotEveryS 15] [-SaveSlot 0] [-Label run]
#>
param(
    [string]$Exe = "",
    [int]$LimitS = 180,
    [int]$ShotEveryS = 15,
    [int]$SaveSlot = 0,        # -2 menu, -1 primera partida, 0 partida nueva, >=1 ranura
    [string]$Label = "run",
    [int]$SampleAtS = 40      # muestreo de hilos (EIP y pila) a los N s; 0 = solo al final
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$game = Join-Path $root 'Gta SA\GTA San Andreas'
$run  = Join-Path $root '.build\resa-run'
if (-not $Exe) { $Exe = Join-Path $root '.build\resa-standalone\gta_sa_standalone.exe' }
if (-not (Test-Path -LiteralPath $Exe)) { throw "No existe el ejecutable: $Exe" }
if (-not (Test-Path -LiteralPath $game)) { throw "No existe la copia del juego: $game" }

New-Item -ItemType Directory -Force -Path $run, (Join-Path $run 'userfiles'), (Join-Path $run 'logs') | Out-Null
foreach ($d in 'anim','audio','data','models','movies','text') {
    $j = Join-Path $run $d
    if (-not (Test-Path -LiteralPath $j)) { New-Item -ItemType Junction -Path $j -Target (Join-Path $game $d) | Out-Null }
}
foreach ($f in 'eax.dll','ogg.dll','vorbis.dll','vorbisFile.dll','stream.ini') {
    $src = Join-Path $game $f
    if ((Test-Path -LiteralPath $src) -and -not (Test-Path -LiteralPath (Join-Path $run $f))) { Copy-Item -LiteralPath $src -Destination $run }
}
Copy-Item -LiteralPath $Exe -Destination (Join-Path $run 'gta_sa_standalone.exe') -Force
$pdb = [IO.Path]::ChangeExtension($Exe, '.pdb')
if (Test-Path -LiteralPath $pdb) { Copy-Item -LiteralPath $pdb -Destination $run -Force }

$ini = @"
[FastLoader]
Enable = true
SaveGameToLoad = $SaveSlot
NoEAX = true
NoNVidia = true
NoLogo = true
NoTitleOrIntro = true
NoCopyright = true
NoFading = false
NoLoadingTune = true
RenderAtAllTimes = true
[Misc]
SkipDeviceSelection = true
SaveDirectoryPath = $run\userfiles
LoadSavesWithMismatchingVersion = true
"@
Set-Content -LiteralPath (Join-Path $run 'gta-reversed.ini') -Value $ini -Encoding ascii

$out = Join-Path $root (".build\resa-runs\{0}-{1}" -f $Label, (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Force -Path $out | Out-Null
Add-Type -Path (Join-Path $root 'tools\launcher\NoFocusLauncher.cs') -ReferencedAssemblies System.Drawing
$exeArgs = "--directorio-juego `"$run`" --salida `"$out`" --limite $LimitS"
$logPath = Join-Path $out 'lanzador.txt'
$w = [IO.StreamWriter]::new($logPath, $false); $w.AutoFlush = $true
try { $code = [NoFocusLauncher]::Run((Join-Path $run 'gta_sa_standalone.exe'), $exeArgs, $run, $out, $LimitS + 20, $ShotEveryS, $SampleAtS, $w) }
finally { $w.Dispose() }
Get-ChildItem -LiteralPath (Join-Path $run 'logs') -ErrorAction SilentlyContinue | Copy-Item -Destination $out -ErrorAction SilentlyContinue
Get-Content $logPath
"salida: $out"


