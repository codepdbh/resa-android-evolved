#!/usr/bin/env python3
"""Clasifica las funciones de un archivo de RenderWare de ReSA segun si tocan D3D9.

Uso: python -I tools/rw_d3d9_funciones.py game_sa/RenderWare/rw/rwcore.cpp [--csv salida.csv]

Heuristica: una funcion empieza en una linea sin sangria que termina en "{" (o cuya siguiente linea es "{") y acaba en la
primera "}" sin sangria. Se cuentan dentro las referencias a D3D9 (IDirect3D*, D3D*, RwD3D9*, _rwD3D9*, ComCall, kSlot*,
D3D9*). Sirve para decidir que queda en el nucleo portable y que pasa al driver (D3D9 en Windows, GLES3 en Android).
"""
import argparse
import csv
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "engine/resa/source"
D3D = re.compile(r"\b(IDirect3D\w*|D3D[A-Z0-9_]\w*|RwD3D9\w*|_rwD3D9\w*|_RwD3D9\w*|ComCall|kSlot\w*|D3D9\w*|Direct3DCreate9)\b")
INICIO = re.compile(r"^[A-Za-z_][\w:<>,\*&\s]*?\b([A-Za-z_~][\w:~]*)\s*\(")


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("archivo")
    a.add_argument("--csv")
    args = a.parse_args()
    lineas = (RAIZ / args.archivo).read_text(encoding="utf-8", errors="replace").split("\n")
    funcs = []
    i = 0
    while i < len(lineas):
        l = lineas[i]
        m = INICIO.match(l)
        abre = l.rstrip().endswith("{") or (i + 1 < len(lineas) and lineas[i + 1].strip() == "{")
        if m and abre and not l.startswith(("namespace", "struct", "class", "enum", "union", "static_assert", "#")):
            j = i + 1
            while j < len(lineas) and not lineas[j].startswith("}"):
                j += 1
            cuerpo = "\n".join(lineas[i:j + 1])
            refs = len(D3D.findall(cuerpo))
            funcs.append((i + 1, j + 1, m.group(1), refs))
            i = j + 1
            continue
        i += 1
    con = [f for f in funcs if f[3]]
    lin_con = sum(f[1] - f[0] + 1 for f in con)
    lin_sin = sum(f[1] - f[0] + 1 for f in funcs if not f[3])
    print(f"{len(funcs)} funciones: {len(con)} tocan D3D9 ({lin_con} lineas), {len(funcs) - len(con)} no ({lin_sin} lineas)")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["linea_ini", "linea_fin", "funcion", "refs_d3d9"])
            w.writerows(funcs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
