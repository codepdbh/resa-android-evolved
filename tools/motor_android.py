#!/usr/bin/env python3
"""Compila el motor (engine/resa/source) para Android ARM64 con CMake + Ninja del SDK y el NDK.

Uso: python -I tools/motor_android.py [--jobs 3] [--reconfigurar] [--build-type Debug|Release]

Configura native/motor/CMakeLists.txt en .build/motor-android y compila con `ninja -k 0` (sigue tras los errores) con
prioridad baja. Al terminar resume los archivos que no compilan en .build/motor-android/fallos.json.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import arm64_probe as ap  # noqa: E402  (NDK y cabeceras de terceros)

SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "AppData/Local/Android/Sdk"))
CMAKE_BIN = SDK / "cmake/3.31.6/bin"
SALIDA = ROOT / ".build/motor-android"
BAJA = 0x00004000 if sys.platform == "win32" else 0  # BELOW_NORMAL_PRIORITY_CLASS
# NDK 28 (clang 19), no el 29: el clang 21 del NDK 29 con -std=c++23 lee mal las referencias globales con inicializador
# dinamico definidas en la misma unidad (`int& r = f(); ... return r;` carga el puntero como si fuera el valor; P2280).
# El motor usa ese patron en miles de sitios (`auto& x = StaticRef<...>(...)`). Con C++20 o clang 19 sale bien.
NDK_MOTOR = SDK / "ndk/28.2.13676358"

FALLO_RX = re.compile(r"^FAILED: (?P<obj>\S+)", re.M)
ERR_RX = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+):(?P<line>\d+):(?P<col>\d+): (?:fatal error|error): (?P<msg>.*)$", re.M)


def configurar(build_type: str) -> None:
    incs = ";".join(Path(p).as_posix() for p in ap.include_dirs())
    args = [
        str(CMAKE_BIN / "cmake.exe"), "-G", "Ninja", "-S", str(ROOT / "native/motor"), "-B", str(SALIDA),
        f"-DCMAKE_MAKE_PROGRAM={(CMAKE_BIN / 'ninja.exe').as_posix()}",
        f"-DCMAKE_TOOLCHAIN_FILE={(NDK_MOTOR / 'build/cmake/android.toolchain.cmake').as_posix()}",
        "-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-26", "-DANDROID_STL=c++_shared",
        f"-DCMAKE_BUILD_TYPE={build_type}",
        f"-DRESA_MOTOR={(ap.ENGINE / 'source').as_posix()}",
        f"-DRESA_INCLUDES={incs}",
    ]
    subprocess.run(args, check=True, creationflags=BAJA)


def compilar(jobs: int) -> int:
    log = SALIDA / "ninja.log.txt"
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        p = subprocess.run([str(CMAKE_BIN / "ninja.exe"), "-C", str(SALIDA), "-k", "0", f"-j{jobs}"],
                           stdout=f, stderr=subprocess.STDOUT, creationflags=BAJA)
    texto = log.read_text(encoding="utf-8", errors="replace")
    # cada bloque FAILED va seguido de la orden y los errores hasta la siguiente linea "[n/m]"
    fallos = []
    for bloque in re.split(r"^\[\d+/\d+\] ", texto, flags=re.M):
        m = FALLO_RX.search(bloque)
        if not m:
            continue
        cpp = re.search(r"-c (\S+\.cpp)", bloque)
        errs = [e.groupdict() for e in ERR_RX.finditer(bloque)]
        fuente = cpp.group(1) if cpp else m.group("obj")
        fallos.append({"cpp": fuente.split("/source/")[-1], "errors": errs})
    (SALIDA / "fallos.json").write_text(json.dumps(fallos, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"ninja termino con codigo {p.returncode}; archivos que no compilan: {len(fallos)}")
    for fl in fallos:
        e0 = fl["errors"][0] if fl["errors"] else {"file": "?", "line": "?", "msg": "(sin mensaje de clang)"}
        print(f"  {fl['cpp']}: {Path(e0['file']).name}:{e0['line']} {e0['msg'][:120]}")
    return p.returncode


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--jobs", type=int, default=3)
    a.add_argument("--reconfigurar", action="store_true")
    a.add_argument("--build-type", default="Debug")
    args = a.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    if args.reconfigurar or not (SALIDA / "build.ninja").exists():
        configurar(args.build_type)
    return compilar(args.jobs)


if __name__ == "__main__":
    raise SystemExit(main())
