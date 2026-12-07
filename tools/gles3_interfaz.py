#!/usr/bin/env python3
"""Lista la interfaz que el driver GLES3 tiene que ofrecer en Android.

Junta las declaraciones que tools/rw_separar_d3d9.py dejo en las ramas `#else // Android: lo aporta el driver GLES3`
de los archivos de RenderWare y busca cuales ya estan definidas en port/gles3. Uso:
    python -I tools/gles3_interfaz.py [--pendientes]
"""
import argparse
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "engine/resa/source"
ELSE = "#else // Android: lo aporta el driver GLES3 (port/gles3)"
FIN = "#endif // driver D3D9"


def interfaz():
    for cpp in sorted((RAIZ / "game_sa/RenderWare/rw").glob("*.cpp")):
        dentro = False
        for linea in cpp.read_text(encoding="utf-8").split("\n"):
            if linea == ELSE:
                dentro = True
            elif linea == FIN:
                dentro = False
            elif dentro and not linea.startswith("#"):
                m = re.search(r"([A-Za-z_]\w*)\s*\(", linea)
                yield cpp.name, (m.group(1) if m else "?"), linea


def definidas():
    nombres = set()
    carpeta = RAIZ / "port/gles3"
    for f in list(carpeta.rglob("*.cpp")) if carpeta.exists() else []:
        for m in re.finditer(r"^[\w\s\*&:<>,]*?\b([A-Za-z_]\w*)\s*\([^;{]*\)\s*(?:noexcept\s*)?\{", f.read_text(encoding="utf-8"), re.M):
            nombres.add(m.group(1))
    return nombres


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--pendientes", action="store_true", help="solo las que port/gles3 aun no define")
    args = a.parse_args()
    hechas = definidas()
    total = pend = 0
    actual = None
    for archivo, nombre, decl in interfaz():
        total += 1
        falta = nombre not in hechas
        pend += falta
        if args.pendientes and not falta:
            continue
        if archivo != actual:
            print(f"== {archivo}")
            actual = archivo
        print(f"  {'[ ]' if falta else '[x]'} {decl}")
    print(f"\n{total} funciones; {total - pend} hechas en port/gles3; {pend} pendientes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
