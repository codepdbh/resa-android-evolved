#!/usr/bin/env python3
"""Vuelve a resolver, sin sondas nuevas, los accesos de accesos.csv que quedaron sin desplazamiento resuelto.

Sirve tras mejorar tools/record_layouts.py (p. ej. el alias CPool<A, A> = CPool<A>): usa el tipo ya sondeado y los volcados
de layout guardados. Solo vale si las lineas de los .cpp no se movieron desde la ultima sonda.
Uso: python -I tools/reresolve_pending.py [--tipo REGEX]   (reescribe .build/field-offsets/accesos.csv)
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from field_offsets import OUT, tam_acceso  # noqa: E402
from record_layouts import Layouts, expresion_offsetof  # noqa: E402


# typedefs que la sonda escribe por su nombre (los volcados solo nombran la plantilla)
ALIAS = {"CTxdPool": "CPool<TxdDef>", "CColPool": "CPool<ColDef>"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tipo", default="", help="solo tipos que casen con esta expresion regular")
    a = ap.parse_args()
    ruta_csv = OUT / "accesos.csv"
    filas = list(csv.DictReader(ruta_csv.open(encoding="utf-8")))
    cache: dict[str, Layouts] = {}
    nuevos = 0
    for f in filas:
        if f["aplicado"] or not f["tipo_objeto"] or f["offsetof"]:
            continue
        obj = re.sub(r"^(\w+)<(.+), \2>$", r"\1<\2>", f["tipo_objeto"])
        obj = ALIAS.get(obj, obj)
        if a.tipo and not re.search(a.tipo, obj):
            continue
        if f["archivo"] not in cache:
            cache.clear()
            dump = OUT / "layouts" / (f["archivo"].replace("/", "__") + ".txt")
            if not dump.exists():
                continue
            cache[f["archivo"]] = Layouts.desde_texto(dump.read_text(encoding="utf-8", errors="replace"))
        lay = cache[f["archivo"]]
        if lay.regs.get(obj) is None:
            # la plantilla puede estar volcada solo en otra unidad de compilacion (el layout es el mismo)
            clave = re.sub(r"(<|, )(\w)", r"\1(?:class |struct )?\2", re.escape(obj).replace(r"\ ", " "))
            rx = re.compile(r"\| (?:class|struct) " + clave + r"\n")
            for otro in sorted((OUT / "layouts").glob("*.txt")):
                texto = otro.read_text(encoding="utf-8", errors="replace")
                if rx.search(texto):
                    lay.anadir_texto(texto)
                    break
        r = lay.resolver(obj, int(f["desplaz"], 16), tam_acceso(f["tipo_acceso"]))
        if not r:
            continue
        expr = expresion_offsetof(lay, obj, r) or ""
        if not expr:
            continue
        f.update(tipo_objeto=obj, campo=r.ruta, tipo_campo=r.tipo, exacta="si" if r.exacta else "no", offsetof=expr)
        nuevos += 1
    with ruta_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    print(f"resueltos ahora: {nuevos}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
