#!/usr/bin/env python3
"""Para los accesos no resueltos de tools/field_offsets.py (campo de una clase hija leido con un puntero a la base),
lista las clases derivadas en las que el desplazamiento cae exactamente en un campo de tamano compatible.

La eleccion final se hace mirando el codigo (IsPed(), tipo de tarea, ...): x86 no puede verificarla, porque el
numero coincide en todas. Salida: .build/field-offsets/candidatos.csv
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from field_offsets import LAYOUTS, OUT, tam_acceso  # noqa: E402
from record_layouts import Layouts, expresion_offsetof, nombre_tipo  # noqa: E402


def bases_directas(lay: Layouts) -> dict[str, list[str]]:
    hijos: dict[str, list[str]] = defaultdict(list)
    for nombre, reg in lay.regs.items():
        for h in reg.raiz.hijos:
            if h.es_base:
                hijos[nombre_tipo(h.tipo)].append(nombre)
    return hijos


def derivadas(hijos: dict[str, list[str]], t: str) -> list[str]:
    out, pila = [], [t]
    while pila:
        for d in hijos.get(pila.pop(), []):
            if d not in out:
                out.append(d)
                pila.append(d)
    return out


def main() -> int:
    filas = [f for f in csv.DictReader((OUT / "pendientes.csv").open(encoding="utf-8"))
             if f["motivo"] == "desplazamiento no resuelto" and f["tipo_objeto"] and f["tipo_campo"] != "miembro privado"]
    por_archivo = defaultdict(list)
    for f in filas:
        por_archivo[f["archivo"]].append(f)
    salida = []
    for rel, fs in sorted(por_archivo.items()):
        dump = LAYOUTS / (rel.replace("/", "__") + ".txt")
        if not dump.exists():
            continue
        lay = Layouts.desde_texto(dump.read_text(encoding="utf-8", errors="replace"))
        hijos = bases_directas(lay)
        for f in fs:
            off = int(f["desplaz"], 16)
            tam = tam_acceso(f["tipo_acceso"])
            cands = []
            for d in derivadas(hijos, f["tipo_objeto"]):
                r = lay.resolver(d, off, tam)
                if r and (r.exacta or r.delta):
                    puntero_campo = r.tipo.rstrip().endswith("*")
                    puntero_acc = f["tipo_acceso"].replace("const", "").strip().endswith("*")
                    if puntero_campo != puntero_acc and (tam or 0) >= 4:
                        continue
                    cands.append((d, r))
            # clase comun: una candidata de la que derivan todas las demas, con el mismo campo
            comun = ""
            for d, r in cands:
                sub = set(derivadas(hijos, d)) | {d}
                if all(c in sub and rr.ruta == r.ruta for c, rr in cands):
                    comun = d
                    expr = expresion_offsetof(lay, d, r) or ""
                    break
            salida.append([rel, f["linea"], f["base"], f["desplaz"], f["tipo_acceso"], f["tipo_objeto"], len(cands),
                           comun, expr if comun else "", " | ".join(f"{d}:{r.ruta}" for d, r in cands[:8])])
    with (OUT / "candidatos.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "linea", "base", "desplaz", "tipo_acceso", "tipo_base", "n", "comun", "offsetof", "candidatos"])
        w.writerows(salida)
    n1 = sum(1 for s in salida if s[6] == 1)
    n0 = sum(1 for s in salida if s[6] == 0)
    nc = sum(1 for s in salida if s[7])
    print(f"{len(salida)} accesos; un candidato: {n1}; varios: {len(salida) - n1 - n0}; ninguno: {n0}; con clase comun: {nc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
