#!/usr/bin/env python3
"""Reescribe los accesos crudos a datos del exe como StaticPtr<T>(direccion).

  reinterpret_cast<T*>(0xADDR)            ->  StaticPtr<T>(0xADDR)
  reinterpret_cast<T*>(0xADDR + i * 4)    ->  StaticPtr<T>(0xADDR + i * 4)
  (T*)0xADDR                              ->  StaticPtr<T>(0xADDR)

En x86 StaticPtr<T>(a) es exactamente reinterpret_cast<T*>(a); en ARM64 resuelve por GuestData, que admite direcciones
interiores de una region y avisa en ejecucion si la region tiene en el host un layout distinto del x86 (tipo mayor). Solo
toca direcciones de datos (bss/data/rdata/rw_datos segun el inventario). No toca el CRT del exe, la plataforma Win32,
DatosExe ni el stub de proteccion, que no se compilan en Android.

Uso: python -I tools/rewrite_raw_derefs.py [--aplicar]   (sin --aplicar solo informa)
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "engine/resa/source"
REGIONES = {"bss", "data", "rdata", "rw_datos"}
EXCLUIR = ("game_sa/Crt/", "app/platform/win/", "game_sa/DatosExe/", "game_sa/ExeProtectionStub")

RE_INICIO = re.compile(r"reinterpret_cast\s*<\s*([^;]*?)\s*\*\s*>\s*\(")
RE_C = re.compile(r"\(\s*((?:const\s+|volatile\s+)*[\w:]+(?:\s*const)?(?:\s*\*)*)\s*\*\s*\)\s*(0x[0-9A-Fa-f]{6,8})u?\b(?!\s*[+\-*])")
RE_DIR = re.compile(r"\s*\(?\s*(0x[0-9A-Fa-f]{6,8})u?\b")


def cierre(texto: str, i: int) -> int:
    """Posicion del ')' que cierra el '(' anterior a i."""
    prof = 1
    while i < len(texto):
        c = texto[i]
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
            if prof == 0:
                return i
        elif c in ";{}":
            return -1
        i += 1
    return -1


def escribir(p: Path, datos: bytes) -> None:
    # en Windows otro proceso (el censo de clang) puede tener el archivo abierto un instante
    for intento in range(20):
        try:
            p.write_bytes(datos)
            return
        except OSError:
            time.sleep(0.5)
    raise OSError(f"no se pudo escribir {p}")


def tipo_limpio(t: str) -> str:
    return re.sub(r"\bvolatile\s+", "", t).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    datos: set[int] = set()
    archivos: set[str] = set()
    for r in csv.DictReader((RAIZ / ".build/audit/resa_direcciones.csv").open(encoding="utf-8")):
        if r["forma"] == "deref" and r["region"] in REGIONES:
            datos.add(int(r["direccion"], 16))
            if not r["archivo"].startswith(EXCLUIR):
                archivos.add(r["archivo"])

    cambios = Counter()
    con_aritmetica: list[str] = []
    for rel in sorted(archivos):
        p = SRC / rel
        crudo = p.read_bytes()
        bom = crudo.startswith(b"\xef\xbb\xbf")
        texto = crudo.decode("utf-8-sig")

        salida, pos = [], 0
        for m in RE_INICIO.finditer(texto):
            if m.start() < pos:
                continue
            fin = cierre(texto, m.end())
            if fin < 0:
                continue
            arg = texto[m.end():fin]
            d = RE_DIR.match(arg)
            if not d or int(d.group(1), 16) not in datos:
                continue
            tipo = tipo_limpio(m.group(1))
            if "(" in tipo or tipo.rstrip().endswith("*)"):
                continue  # puntero a funcion: no es un dato
            salida.append(texto[pos:m.start()])
            salida.append(f"StaticPtr<{tipo}>({arg.strip()})")
            pos = fin + 1
            cambios[rel] += 1
            if re.search(r"0x[0-9A-Fa-f]+u?\s*\)?\s*[+\-]", arg):
                linea = texto.count("\n", 0, m.start()) + 1
                marca = " [PUNTERO]" if "*" in tipo else ""
                con_aritmetica.append(f"{rel}:{linea}{marca}: StaticPtr<{tipo}>({' '.join(arg.split())[:90]})")
        salida.append(texto[pos:])
        nuevo = "".join(salida)

        def sub_c(mc: re.Match) -> str:
            if int(mc.group(2), 16) not in datos or "(" in mc.group(1):
                return mc.group(0)
            cambios[rel] += 1
            return f"StaticPtr<{tipo_limpio(mc.group(1))}>({mc.group(2)})"

        nuevo = RE_C.sub(sub_c, nuevo)
        if nuevo != texto and a.aplicar:
            escribir(p, (b"\xef\xbb\xbf" if bom else b"") + nuevo.encode("utf-8"))

    print(f"{'aplicado' if a.aplicar else 'simulado'}: {sum(cambios.values())} accesos en {len(cambios)} archivos")
    for rel, n in cambios.most_common(10):
        print(f"  {n:4d} {rel}")
    print(f"con aritmetica sobre la direccion: {len(con_aritmetica)} "
          f"(de ellos con tipo puntero: {sum('[PUNTERO]' in x for x in con_aritmetica)})")
    for x in con_aritmetica:
        if "[PUNTERO]" in x:
            print("  " + x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
