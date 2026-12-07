#!/usr/bin/env python3
"""Campo de una clase en un desplazamiento x86, con su expresion offsetof (para decisiones a mano).

Busca la clase en los volcados de layout de .build/field-offsets/layouts (el primero que la contenga).
Uso: python -I tools/campo_en.py CLASE 0xOFF [TAM] [CLASE 0xOFF [TAM] ...]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from record_layouts import Layouts, expresion_offsetof  # noqa: E402

DUMPS = Path(__file__).resolve().parent.parent / ".build/field-offsets/layouts"


def cargar(clase: str, cache: dict[str, Layouts]) -> Layouts | None:
    if clase in cache:
        return cache[clase]
    clave = re.sub(r"(<|, )(\w)", r"\1(?:class |struct )?\2", re.escape(clase).replace(r"\ ", " "))
    rx = re.compile(r"\| (?:class|struct) " + clave + r"\n")
    for p in sorted(DUMPS.glob("*.txt")):
        t = p.read_text(encoding="utf-8", errors="replace")
        if rx.search(t):
            cache[clase] = Layouts.desde_texto(t)
            return cache[clase]
    return None


def main() -> int:
    args = sys.argv[1:]
    cache: dict[str, Layouts] = {}
    i = 0
    while i < len(args):
        clase, off = args[i], int(args[i + 1], 16)
        tam = None
        i += 2
        if i < len(args) and args[i].isdigit():
            tam = int(args[i])
            i += 1
        lay = cargar(clase, cache)
        if lay is None:
            print(f"{clase} 0x{off:X}: clase no encontrada en los volcados")
            continue
        r = lay.resolver(clase, off, tam)
        if r is None:
            print(f"{clase} 0x{off:X}: sin campo")
            continue
        print(f"{clase} 0x{off:X}: {r.ruta} ({r.tipo}{'' if r.exacta else ', parcial'}) -> {expresion_offsetof(lay, clase, r)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
