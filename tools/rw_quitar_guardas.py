#!/usr/bin/env python3
"""Deshace tools/rw_separar_d3d9.py en un archivo: quita sus lineas de guarda (marcadores unicos)."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "engine/resa/source"
MARCAS = ("#if !defined(NOTSA_PORT_ANDROID) // driver D3D9 (en Android, port/gles3)", "#endif // driver D3D9")
for rel in sys.argv[1:]:
    p = RAIZ / rel
    lineas = p.read_text(encoding="utf-8").split("\n")
    quedan, en_else = [], False
    for l in lineas:
        if l == "#else // Android: lo aporta el driver GLES3 (port/gles3)":
            en_else = True  # las declaraciones de la rama de Android las genera la herramienta
        elif l == MARCAS[1]:
            en_else = False
        elif not en_else and l not in MARCAS:
            quedan.append(l)
    p.write_text("\n".join(quedan), encoding="utf-8", newline="")
    print(rel, "guardas quitadas:", len(lineas) - len(quedan))
