#!/usr/bin/env python3
"""Clasifica los accesos pendientes (.build/field-offsets/pendientes.csv) por la funcion que los contiene.

pegamento: funcion con el `void* /*edx*/` (o `uint32 entryEdx`) de los hooks __fastcall; reproduce un thiscall del exe y solo la
           llama el exe. En Android no hay exe que la llame: el acceso no se ejecuta (salvo que codigo nativo la llame,
           cosa que se comprueba buscando su nombre fuera de su definicion y de su registro RH_*).
nativa:    cualquier otra; el pendiente hay que resolverlo.
Uso: python -I tools/pending_by_function.py [--lista]
Salida: .build/field-offsets/pendientes_funcion.csv
"""
from __future__ import annotations

import argparse
import collections
import csv
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "engine/resa/source"
OUT = RAIZ / ".build/field-offsets"
RX_VARIABLE = re.compile(r"\*|&|\bsize_t\b|\blong\b|intptr|ptrdiff|^vptr$")


def layout_estable(tipo: str, archivo: str, cache: dict) -> bool | None:
    """True si el tipo no tiene punteros, vptr, size_t ni long (mismo layout en x86 y ARM64); None si no se conoce."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from record_layouts import Layouts
    if archivo not in cache:
        cache.clear()
        dump = OUT / "layouts" / (archivo.replace("/", "__") + ".txt")
        cache[archivo] = Layouts.desde_texto(dump.read_text(encoding="utf-8", errors="replace")) if dump.exists() else None
    lay = cache[archivo]
    reg = lay.regs.get(tipo) if lay else None
    if reg is None:
        return None
    pila = list(reg.raiz.hijos)
    while pila:
        e = pila.pop()
        if RX_VARIABLE.search(e.tipo):
            return False
        pila.extend(e.hijos)
    return True


RX_FUNC = re.compile(r"^[^\s#/][^;{}=]*?\b([A-Za-z_][\w:~]*)\s*\(([^;{}]*)\)\s*(?:const\s*)?(?:noexcept\s*)?\{", re.M)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lista", action="store_true")
    a = ap.parse_args()
    filas = [f for f in csv.DictReader((OUT / "pendientes.csv").open(encoding="utf-8")) if f["motivo"] != "ya aplicado"]
    textos: dict[str, str] = {}
    todo = None
    salida = []
    cache_lay: dict = {}
    for f in filas:
        rel = f["archivo"]
        if rel not in textos:
            textos[rel] = (SRC / rel).read_text(encoding="utf-8-sig", errors="replace")
        t = textos[rel]
        lineas = t.split("\n")
        pos = sum(len(x) + 1 for x in lineas[:int(f["linea"]) - 1])
        funcs = [m for m in RX_FUNC.finditer(t) if m.start() < pos]
        clase = "nativa"
        nombre = funcs[-1].group(1) if funcs else "?"
        if funcs:
            params = funcs[-1].group(2)
            if re.search(r"void\s*\*\s*/\*\s*edx\s*\*/|\bentryEdx\b", params):
                clase = "pegamento"
                corto = nombre.split("::")[-1]
                if todo is None:
                    todo = {p.relative_to(SRC).as_posix(): p.read_text(encoding="utf-8-sig", errors="replace")
                            for p in SRC.rglob("*.cpp")}
                # llamadas nativas: el nombre seguido de '(' fuera de su definicion y de RH_*
                usos = 0
                for r2, t2 in todo.items():
                    for m in re.finditer(r"\b" + re.escape(corto) + r"\s*\(", t2):
                        ln = t2[t2.rfind("\n", 0, m.start()) + 1:t2.find("\n", m.start())]
                        if "RH_" in ln or "__fastcall" in ln or "__thiscall" in ln or ln.lstrip().startswith("//"):
                            continue
                        usos += 1
                if usos:
                    clase = "pegamento llamado"
        est = layout_estable(f["tipo_objeto"], rel, cache_lay) if f["tipo_objeto"] else None
        layout = "estable" if est else ("cambia" if est is False else "?")
        salida.append({**f, "funcion": nombre, "clase_funcion": clase, "layout": layout})
    with (OUT / "pendientes_funcion.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(salida[0].keys()))
        w.writeheader()
        w.writerows(salida)
    c = collections.Counter((s["motivo"], s["clase_funcion"], s["layout"]) for s in salida)
    for (m, k, l), n in sorted(c.items()):
        print(f"{n:5d}  {k:18s} {l:8s} {m}")
    if a.lista:
        for s in salida:
            if s["clase_funcion"] != "pegamento":
                print(s["archivo"], s["linea"], s["funcion"], s["motivo"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
