#!/usr/bin/env python3
"""Reescribe los accesos crudos a datos del exe hechos con una constante con nombre como StaticPtr<T>(...).

Complementa a tools/rewrite_raw_derefs.py, que solo ve literales (`reinterpret_cast<T*>(0xC979C8)`). Aqui la direccion
viene de una constante del mismo archivo:

  constexpr uintptr_t kEngineStaticGlobals = 0xC979C8;
  reinterpret_cast<RwGlobals*>(kEngineStaticGlobals)           ->  StaticPtr<RwGlobals>(kEngineStaticGlobals)
  reinterpret_cast<uint32*>(kTabla + i * 4)                    ->  StaticPtr<uint32>(kTabla + i * 4)

Solo cuenta como dato una constante cuyo valor cae en .rdata/.data del gta_sa.exe (secciones leidas del exe del
usuario, que no se modifica). Los punteros a funcion se dejan: van por GuestCode. En x86 StaticPtr es el mismo
reinterpret_cast, asi que el build de Windows no cambia.

Uso: python -I tools/rewrite_named_derefs.py [--aplicar]   (sin --aplicar solo informa)
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "engine/resa/source"
EXE = RAIZ / "Gta SA/GTA San Andreas/gta_sa.exe"
# No se compilan en Android (salvo WindowedMode.cpp, que se trata aparte)
EXCLUIR = ("game_sa/Crt/", "app/platform/win/", "game_sa/DatosExe/", "game_sa/ExeProtectionStub", "port/tests/",
           "toolsmenu/", "reversiblehooks/", "libs/")
INCLUIR_SIEMPRE = ("app/platform/win/WindowedMode.cpp",)

RE_CONST = re.compile(
    r"\b(?:static\s+|inline\s+)*constexpr\s+(?:std::)?(?:uintptr_t|uint32_t|uint32|unsigned(?:\s+int)?|int32|int|auto|DWORD)"
    r"\s+(k\w+)\s*=\s*(0x[0-9A-Fa-f]{6,8})u?\s*;")
RE_INICIO = re.compile(r"reinterpret_cast\s*<\s*([^;<>]*(?:<[^;<>]*>[^;<>]*)?)\s*\*\s*>\s*\(")


def regiones_datos() -> list[tuple[int, int]]:
    b = EXE.read_bytes()[:4096]
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    n = struct.unpack_from("<H", b, pe + 6)[0]
    opt = struct.unpack_from("<H", b, pe + 20)[0]
    base = struct.unpack_from("<I", b, pe + 24 + 28)[0]
    o = pe + 24 + opt
    out = []
    for _ in range(n):
        nombre = b[o:o + 8].rstrip(b"\0").decode(errors="replace")
        vs, va = struct.unpack_from("<II", b, o + 8)
        # datos del exe original (no los del envoltorio de proteccion, que viven por encima de 0x1300000)
        if nombre in (".rdata", ".data", "_rwdseg") and base + va < 0x1300000:
            out.append((base + va, base + va + vs))
        o += 40
    return out


def cierre(texto: str, i: int) -> int:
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    regiones = regiones_datos()

    def es_dato(v: int) -> bool:
        return any(ini <= v < fin for ini, fin in regiones)

    cambios = Counter()
    con_aritmetica = []
    for p in sorted(list(SRC.rglob("*.cpp")) + list(SRC.rglob("*.h")) + list(SRC.rglob("*.hpp"))):
        rel = p.relative_to(SRC).as_posix()
        if rel.startswith(EXCLUIR) and rel not in INCLUIR_SIEMPRE:
            continue
        crudo = p.read_bytes()
        bom = crudo.startswith(b"\xef\xbb\xbf")
        texto = crudo.decode("utf-8-sig", errors="surrogateescape")
        constantes = {m.group(1) for m in RE_CONST.finditer(texto) if es_dato(int(m.group(2), 16))}
        if not constantes:
            continue
        re_arg = re.compile(r"\s*\(?\s*(" + "|".join(sorted(constantes, key=len, reverse=True)) + r")\b")

        salida, pos = [], 0
        for m in RE_INICIO.finditer(texto):
            if m.start() < pos:
                continue
            fin = cierre(texto, m.end())
            if fin < 0:
                continue
            arg = texto[m.end():fin]
            if not re_arg.match(arg):
                continue
            tipo = re.sub(r"\bvolatile\s+", "", m.group(1)).strip()
            if "(" in tipo or tipo.endswith("*)"):
                continue  # puntero a funcion
            salida.append(texto[pos:m.start()])
            salida.append(f"StaticPtr<{tipo}>({arg.strip()})")
            pos = fin + 1
            cambios[rel] += 1
            if re.search(r"k\w+\s*\)?\s*[+\-]", arg) and "*" in tipo:
                linea = texto.count("\n", 0, m.start()) + 1
                con_aritmetica.append(f"{rel}:{linea}: StaticPtr<{tipo}>({' '.join(arg.split())[:90]})")
        salida.append(texto[pos:])
        nuevo = "".join(salida)
        if nuevo != texto and a.aplicar:
            p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + nuevo.encode("utf-8", errors="surrogateescape"))

    print(f"{'aplicado' if a.aplicar else 'simulado'}: {sum(cambios.values())} accesos en {len(cambios)} archivos")
    for rel, n in cambios.most_common(40):
        print(f"  {n:4d} {rel}")
    print(f"con aritmetica y tipo puntero (revisar el paso: x86 frente a host): {len(con_aritmetica)}")
    for x in con_aritmetica:
        print("  " + x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
