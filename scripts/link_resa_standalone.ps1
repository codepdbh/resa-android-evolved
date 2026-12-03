<#
Enlaza gta_sa_standalone.exe de ReSA a partir de la compilacion ASI Debug ya hecha (upstream\resa\build).
Genera una copia adaptada de reversing\FnFase8\enlazar.cmd (sin modificar el original del upstream) en la que la linea
de bibliotecas de Conan, que en el upstream apunta a carpetas con hash de la cache del autor, se sustituye por las rutas
reales de la cache local (~\.conan2\p).
Salida: .build\resa-standalone\gta_sa_standalone.exe (+ link.log, .map, .pdb)
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$repo = Join-Path $root 'upstream\resa'
$out  = Join-Path $root '.build\resa-standalone'
$objDir = Join-Path $repo 'build\source\gta_reversed.dir\Debug'
if (-not (Test-Path -LiteralPath $objDir)) { throw "Faltan los .obj del ASI Debug: $objDir" }
New-Item -ItemType Directory -Force -Path $out | Out-Null

$conan = Join-Path $env:USERPROFILE '.conan2\p'
$want = 'imgui.lib','jpeg-static.lib','turbojpeg-static.lib','ogg.lib','SDL3-static.lib','spdlogd.lib','TracyClient.lib','vorbis.lib','vorbisenc.lib','vorbisfile.lib'
$libs = foreach ($n in $want) {
    $hit = Get-ChildItem -Path $conan -Recurse -Filter $n -File -ErrorAction SilentlyContinue |
           Where-Object { $_.FullName -match '\\p\\lib\\' } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $hit) {
        # Tracy y spdlog pueden no generar el sufijo de depuracion esperado: se registra y se omite (el enlace dira si falta un simbolo)
        Write-Warning "No se encontro $n en la cache de Conan"
        continue
    }
    $hit.FullName
}

$src = Get-Content -LiteralPath (Join-Path $repo 'reversing\FnFase8\enlazar.cmd')
$fixed = foreach ($line in $src) {
    if ($line -match '^for %%p in \(imgui[0-9a-f]+') {
        foreach ($l in $libs) { "echo `"$l`" >> `"%OUT%\link.rsp`"" }
    } elseif ($line -match '^for %%p in \(libjpeg-6b') {
        'if not exist "%FN%\lib" mkdir "%FN%\lib"'
        $line
    } else { $line }
}
$cmd = Join-Path $out 'enlazar_local.cmd'
Set-Content -LiteralPath $cmd -Value $fixed -Encoding ascii
"bibliotecas de Conan:"; $libs
& cmd.exe /c "`"$cmd`" `"$repo`" `"$out`" `"$objDir`""
$code = $LASTEXITCODE
"link exit=$code"
if ($code -ne 0) { Get-Content -LiteralPath (Join-Path $out 'link.log') -Tail 40 }
exit $code
