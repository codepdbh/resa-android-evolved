#!/usr/bin/env python3
"""Comprueba que cada simbolo `_ZTV...` de port/VtableExeTabla.inl lo emite el motor compilado para aarch64.

Compila a objeto (clang del NDK, -O0) los .cpp que registran o escriben esas vtables y busca los simbolos con llvm-nm.
Un simbolo que no aparece es un nombre mal derivado o una clase cuya vtable no se emite: daria error al enlazar en Android.
Los .cpp que aun no compilan en aarch64 se listan aparte (sus clases quedan sin verificar).
Uso: python -I tools/verify_vtable_symbols.py [--jobs N]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arm64_probe import CLANG, DEFINES, ENGINE, FLAGS_ACCESO, include_dirs  # noqa: E402

SRC = ENGINE / "source"
TABLA = SRC / "port/VtableExeTabla.inl"
OBJ = ENGINE.parent.parent / ".build/vtable-objs"
NM = CLANG.parent / "llvm-nm.exe"


def compilar(cpp: Path, incs: list[str]) -> tuple[Path, Path | None, str]:
    o = OBJ / (cpp.relative_to(SRC).as_posix().replace("/", "__") + ".o")
    args = [str(CLANG), "--target=aarch64-linux-android26", "-std=c++23", "-c", "-O0", "-w", "-ferror-limit=5",
            "-fms-extensions", "-DNOTSA_PORT_ANDROID=1", *FLAGS_ACCESO, *DEFINES, *[f"-I{d}" for d in incs], str(cpp), "-o", str(o)]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=0x00004000 if sys.platform == "win32" else 0)
    return cpp, (o if p.returncode == 0 else None), p.stderr[:300]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    entradas = re.findall(r'NOTSA_VTABLE_ENTRADA\((0x[0-9A-F]+), (\w+), "([^"]+)"\)', TABLA.read_text(encoding="utf-8"))
    simbolos = {s: (d, c) for d, s, c in entradas}
    cpps = []
    for p in sorted(SRC.rglob("*.cpp")):
        t = p.read_text(encoding="utf-8-sig", errors="replace")
        if "NOTSA_VTABLE_EXE" in t or "RH_ScopedVirtualClass" in t:
            cpps.append(p)
    OBJ.mkdir(parents=True, exist_ok=True)
    incs = include_dirs()
    ok, fallan = [], []
    with ThreadPoolExecutor(a.jobs) as ex:
        for cpp, o, err in ex.map(lambda c: compilar(c, incs), cpps):
            (ok if o else fallan).append((cpp, o))
    definidos: set[str] = set()
    for _, o in ok:
        out = subprocess.run([str(NM), "--defined-only", "-j", str(o)], capture_output=True, text=True).stdout
        definidos.update(x.strip() for x in out.splitlines() if x.startswith("_ZTV"))
    faltan = [(s, *simbolos[s]) for s in simbolos if s not in definidos]
    print(f"unidades: {len(cpps)}; compiladas: {len(ok)}; sin compilar aun: {len(fallan)}")
    print(f"simbolos: {len(simbolos)}; emitidos: {len(simbolos) - len(faltan)}; no vistos: {len(faltan)}")
    for s, d, c in faltan:
        print(f"  {d} {c} ({s})")
    if fallan:
        print("sin compilar en aarch64: " + ", ".join(p.relative_to(SRC).as_posix() for p, _ in fallan[:40]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
