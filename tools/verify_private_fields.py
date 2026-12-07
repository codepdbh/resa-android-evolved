#!/usr/bin/env python3
"""Verifica en x86 los NOTSA_CAMPO_PRIV (campos privados o protegidos, port/CampoX86.h).

MSVC no puede comprobarlos: offsetof no nombra campos privados desde fuera de la clase y en Windows la macro vale el
numero original. Aqui cada archivo que los usa se compila con clang para i686-pc-windows-msvc (cabeceras de MSVC,
como el exe) con -Xclang -fno-access-control y NOTSA_SIN_CONTROL_ACCESO: la macro pasa a ser NOTSA_CAMPO y su
static_assert comprueba que la expresion vale exactamente el desplazamiento x86.

Uso: python -I tools/verify_private_fields.py [--jobs 3]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arm64_probe  # noqa: E402
import staticref_sizes as sr  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/resa/source"


def compilar(cpp: Path, incs: list[str], msvc: list[str]) -> tuple[Path, int, list[str]]:
    usos = cpp.read_text(encoding="utf-8-sig", errors="replace").count("NOTSA_CAMPO_PRIV(")
    args = [str(arm64_probe.CLANG), "-fsyntax-only", "-ferror-limit=0", "-w", "--target=i686-pc-windows-msvc",
            "-std=c++23", "-fms-compatibility", "-fms-compatibility-version=19.50", "-fms-extensions",
            "-Xclang", "-fno-access-control", "-DNOTSA_SIN_CONTROL_ACCESO", "-D_CRT_USE_BUILTIN_OFFSETOF"]
    args += [f"-D{d}" for d in sr.WIN_DEFINES] + [f"-isystem{d}" for d in msvc] + [f"-I{d}" for d in incs] + [str(cpp)]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=0x00004000 if sys.platform == "win32" else 0)
    errores = []
    lineas = p.stderr.splitlines()
    for i, ln in enumerate(lineas):
        if " error: " not in ln:
            continue
        # solo errores que vienen de una NOTSA_CAMPO_PRIV: la comprobacion (static_assert) o la expresion misma
        bloque = "\n".join(lineas[i:i + 8])
        if "NOTSA_CAMPO" in bloque or "CampoX86" in bloque:
            errores.append(ln.strip())
    return cpp, usos, errores


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=3)
    a = ap.parse_args()
    cpps = sorted(p for p in SRC.rglob("*.cpp") if "NOTSA_CAMPO_PRIV(" in p.read_text(encoding="utf-8-sig", errors="replace")
                  and "/port/" not in p.as_posix())
    incs = arm64_probe.include_dirs()
    msvc = sr.msvc_include()
    total = fallos = 0
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for cpp, usos, errores in ex.map(lambda c: compilar(c, incs, msvc), cpps):
            total += usos
            rel = cpp.relative_to(SRC).as_posix()
            if errores:
                fallos += len(errores)
                print(f"FALLO {rel} ({usos} usos)")
                for e in errores:
                    print(f"    {e}")
            else:
                print(f"ok    {rel} ({usos} usos)")
    print(f"-> {len(cpps)} archivos, {total} NOTSA_CAMPO_PRIV; errores: {fallos}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
