#!/usr/bin/env python3
"""Compila el motor sobre sa_modern (native/sa) para Android ARM64 con CMake + Ninja del SDK y el NDK.

Uso: python -I tools/sa_android.py [--jobs 3] [--reconfigurar] [--build-type Debug|RelWithDebInfo|Release]

Configura native/sa/CMakeLists.txt en .build/sa-android y compila con `ninja -k 0` (sigue tras los errores) con
prioridad baja. Resume los errores en .build/sa-android/fallos.json y en la salida.
Necesita upstream/sa_modern, upstream/SDL2 (rama SDL2) y upstream/openal-soft.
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
SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "AppData/Local/Android/Sdk"))
CMAKE_BIN = SDK / "cmake/3.31.6/bin"
NDK = SDK / "ndk/28.2.13676358"
SALIDA = ROOT / ".build/sa-android"  # arm64; armeabi-v7a en .build/sa-android-v7a
BAJA = 0x00004000 if sys.platform == "win32" else 0  # BELOW_NORMAL_PRIORITY_CLASS

ERR_RX = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+):(?P<line>\d+):(?P<col>\d+): (?:fatal error|error): (?P<msg>.*)$", re.M)
UNDEF_RX = re.compile(r"undefined symbol: (?P<sym>.+)$", re.M)


def configurar(build_type: str, abi: str) -> None:
    args = [
        str(CMAKE_BIN / "cmake.exe"), "-G", "Ninja", "-S", str(ROOT / "native/sa"), "-B", str(SALIDA),
        f"-DCMAKE_MAKE_PROGRAM={(CMAKE_BIN / 'ninja.exe').as_posix()}",
        f"-DCMAKE_TOOLCHAIN_FILE={(NDK / 'build/cmake/android.toolchain.cmake').as_posix()}",
        f"-DANDROID_ABI={abi}", "-DANDROID_PLATFORM=android-26", "-DANDROID_STL=c++_shared",
        f"-DCMAKE_BUILD_TYPE={build_type}",
        f"-DPython3_EXECUTABLE={Path(sys.executable).as_posix()}",
    ]
    subprocess.run(args, check=True, creationflags=BAJA)


def compilar(jobs: int) -> int:
    log = SALIDA / "ninja.log.txt"
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        p = subprocess.run([str(CMAKE_BIN / "ninja.exe"), "-C", str(SALIDA), "-k", "0", f"-j{jobs}", "resa_sa"],
                           stdout=f, stderr=subprocess.STDOUT, creationflags=BAJA)
    texto = log.read_text(encoding="utf-8", errors="replace")
    errores: dict[str, list[dict]] = {}
    for e in ERR_RX.finditer(texto):
        errores.setdefault(e.group("file"), []).append(e.groupdict())
    indefinidos = sorted(set(m.group("sym").strip() for m in UNDEF_RX.finditer(texto)))
    (SALIDA / "fallos.json").write_text(json.dumps({"errores": errores, "indefinidos": indefinidos}, indent=1,
                                                   ensure_ascii=False), encoding="utf-8")
    print(f"ninja termino con codigo {p.returncode}; archivos con errores: {len(errores)}; simbolos sin definir: "
          f"{len(indefinidos)}")
    for fuente, errs in list(errores.items())[:40]:
        e0 = errs[0]
        print(f"  {Path(fuente).name}:{e0['line']} {e0['msg'][:140]}")
    for s in indefinidos[:40]:
        print(f"  indefinido: {s}")
    return p.returncode


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--jobs", type=int, default=3)
    a.add_argument("--reconfigurar", action="store_true")
    a.add_argument("--build-type", default="RelWithDebInfo")
    a.add_argument("--abi", default="arm64-v8a", choices=["arm64-v8a", "armeabi-v7a"],
                   help="armeabi-v7a: ARM de 32 bits, experimental (en .build/sa-android-v7a)")
    args = a.parse_args()
    global SALIDA
    if args.abi == "armeabi-v7a":
        SALIDA = ROOT / ".build/sa-android-v7a"
    SALIDA.mkdir(parents=True, exist_ok=True)
    if args.reconfigurar or not (SALIDA / "build.ninja").exists():
        configurar(args.build_type, args.abi)
    return compilar(args.jobs)


if __name__ == "__main__":
    sys.exit(main())
