"""APK del juego (reSA, org.resa.evolved): Java de android_juego/ y libresa.so del build del motor.

El APK no lleva datos del juego: los lee de la memoria interna (carpeta reSA). Uso:
    python tools/build_juego.py [--instalar]
libresa.so sale de `python tools/motor_android.py` (.build/motor-android/libresa.so). Firma de depuracion.
"""

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_android as ba  # noqa: E402  (herramientas fijadas: SDK, NDK, JDK)

ROOT = ba.ROOT
JAVA = ROOT / 'android_juego'
SO = ROOT / '.build/motor-android/libresa.so'
SALIDA = ROOT / 'dist/reSA-arm64-debug.apk'


def compilar_dex(work, bt, target, jdk):
    clases = work / 'classes'
    if clases.exists():
        shutil.rmtree(clases)
    clases.mkdir(parents=True)
    dex = work / 'dex'
    if dex.exists():
        shutil.rmtree(dex)
    dex.mkdir()
    ba.run(jdk / 'javac.exe', '--release', '8', '-Xlint:-options', '-encoding', 'UTF-8', '-classpath', target,
           '-d', clases, *sorted((JAVA / 'src').rglob('*.java')))
    jar = work / 'classes.jar'
    with zipfile.ZipFile(jar, 'w') as z:
        for f in sorted(clases.rglob('*.class')):
            ba.append_blob(z, f.relative_to(clases).as_posix(), f.read_bytes(), zipfile.ZIP_DEFLATED)
    ba.run(jdk / 'java.exe', '-cp', bt / 'lib/d8.jar', 'com.android.tools.r8.D8', '--min-api', ba.MIN_API,
           '--lib', target, '--output', dex, jar)
    return [(f.name, f.read_bytes()) for f in sorted(dex.glob('classes*.dex'))]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--instalar', action='store_true', help='adb install -r y permiso de acceso a archivos')
    args = p.parse_args()
    if not SO.is_file():
        raise SystemExit(f'Falta {SO}: compila antes el motor (tools/motor_android.py)')
    bt, ndk_bin, target, jdk = ba.locate()
    work = ROOT / '.build/android-juego'
    work.mkdir(parents=True, exist_ok=True)
    ba.elf_alignment(ndk_bin / 'llvm-readelf.exe', SO)
    # Sin informacion de depuracion (el build Debug pesa >1 GB); se conservan los simbolos para que los volcados de
    # logcat salgan con nombres. La copia completa queda en .build/motor-android para ndk-stack/llvm-symbolizer.
    so_apk = work / 'libresa.so'
    ba.run(ndk_bin / 'llvm-strip.exe', '--strip-debug', '-o', so_apk, SO)
    dex = compilar_dex(work, bt, target, jdk)
    crudo, alineado = work / 'raw.apk', work / 'aligned.apk'
    ba.run(bt / 'aapt2.exe', 'link', '-I', target, '--manifest', JAVA / 'AndroidManifest.xml', '--debug-mode', '-o', crudo)
    nombre_so = 'lib/arm64-v8a/libresa.so'
    with zipfile.ZipFile(crudo, 'a') as z:
        for nombre, datos in dex:
            ba.append_blob(z, nombre, datos, zipfile.ZIP_DEFLATED)
        ba.append_blob(z, nombre_so, so_apk.read_bytes(), zipfile.ZIP_STORED)
    ba.run(bt / 'zipalign.exe', '-f', '-P', '16', '4', crudo, alineado)
    keystore = ROOT / '.build/android/debug.keystore'
    if not keystore.exists():
        keystore.parent.mkdir(parents=True, exist_ok=True)
        ba.run(jdk / 'keytool.exe', '-genkeypair', '-storetype', 'PKCS12', '-keystore', keystore, '-storepass', 'android',
               '-keypass', 'android', '-alias', 'androiddebugkey', '-keyalg', 'RSA', '-keysize', '2048',
               '-validity', '10000', '-dname', 'CN=Android Debug,O=Android,C=US')
    SALIDA.parent.mkdir(exist_ok=True)
    firmador = [jdk / 'java.exe', '--enable-native-access=ALL-UNNAMED', '-jar', bt / 'lib/apksigner.jar']
    ba.run(*firmador, 'sign', '--ks', keystore, '--ks-pass', 'pass:android', '--v4-signing-enabled', 'false',
           '--out', SALIDA, alineado)
    desplazamiento = ba.same_alignment(SALIDA, bt / 'zipalign.exe', nombre_so)
    print(f'{SALIDA.name}: {SALIDA.stat().st_size // (1024 * 1024)} MB, libresa.so en {desplazamiento}')
    if args.instalar:
        adb = shutil.which('adb') or str(Path(ba.locate.__globals__['os'].environ['LOCALAPPDATA']) / 'Android/Sdk/platform-tools/adb.exe')
        subprocess.run([adb, 'install', '-r', str(SALIDA)], check=True)
        subprocess.run([adb, 'shell', 'appops', 'set', 'org.resa.evolved', 'MANAGE_EXTERNAL_STORAGE', 'allow'], check=False)


if __name__ == '__main__':
    main()
