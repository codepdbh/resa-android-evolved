#!/usr/bin/env python3
"""Aplica al motor los campos resueltos por tools/field_offsets.py.

Cada `reinterpret_cast<T*>(BASE + 0xN)` resuelto pasa a `reinterpret_cast<T*>(BASE + NOTSA_CAMPO(0xN, offsetof(...)))`
(port/CampoX86.h: en x86 comprueba en compilacion que la expresion vale 0xN).

Solo se aplican los accesos seguros:
  - el acceso empieza en el campo y cabe en el (exacta), o cae en un bloque de campos de bits;
  - no se lee un puntero como entero de 32 bits (eso es un error de port aparte: se lista).
Uso: python -I tools/apply_field_offsets.py [--aplicar]
Salida: .build/field-offsets/pendientes.csv (lo no aplicado, con el motivo)
"""
from __future__ import annotations

import argparse
import collections
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from field_offsets import OUT, SRC, cierre, tam_acceso  # noqa: E402
from field_offsets import RX_ACCESO  # noqa: E402


def es_puntero(t: str) -> bool:
    return t.replace("const", "").strip().endswith("*")


def motivo_rechazo(f: dict) -> str | None:
    if f.get("aplicado"):
        return "ya aplicado"
    if not f["tipo_objeto"]:
        return "sin tipo (origen no encontrado o no es un cast de bytes)"
    if not f["offsetof"]:
        return "desplazamiento no resuelto"
    bits = "sizeof(std::declval" in f["offsetof"] or re.search(r"\+ 0x[0-9a-f]+$", f["offsetof"])
    if f["exacta"] != "si" and not bits:
        return "acceso parcial a un campo"
    if es_puntero(f["tipo_campo"]) != es_puntero(f["tipo_acceso"]) and (tam_acceso(f["tipo_acceso"]) or 0) >= 4 and not bits:
        return "puntero leido como entero (o al reves)"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--candidatos", action="store_true",
                    help="aplicar la clase comun de candidatos.csv (tools/derived_candidates.py) en vez de accesos.csv")
    ap.add_argument("--excluir", default="", help="archivo:linea separados por comas (revisados a mano)")
    a = ap.parse_args()

    excl = {tuple(x.rsplit(":", 1)) for x in a.excluir.split(",") if x}
    if a.candidatos:
        filas = []
        for c in csv.DictReader((OUT / "candidatos.csv").open(encoding="utf-8")):
            if c["comun"] and c["offsetof"] and (c["archivo"], c["linea"]) not in excl:
                filas.append({"archivo": c["archivo"], "linea": c["linea"], "base": c["base"], "desplaz": c["desplaz"],
                              "tipo_acceso": c["tipo_acceso"], "tipo_objeto": c["comun"], "campo": "", "tipo_campo": c["tipo_acceso"],
                              "exacta": "si", "offsetof": c["offsetof"], "aplicado": ""})
    else:
        filas = [f for f in csv.DictReader((OUT / "accesos.csv").open(encoding="utf-8")) if (f["archivo"], f["linea"]) not in excl]
    # sitios que MSVC rechazo por acceso (miembro privado/protegido): se dejan con el numero original
    privados = set()
    pb = OUT / "pendientes_build.txt"
    if pb.exists():
        for ln in pb.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^(.+?):(\d+): ", ln)
            if m:
                privados.add((m.group(1), int(m.group(2))))
    for f in filas:
        if (f["archivo"], int(f["linea"])) in privados and not f.get("aplicado"):
            # campo privado/protegido: NOTSA_CAMPO_PRIV (port/CampoX86.h; MSVC conserva el numero)
            f["macro"] = "NOTSA_CAMPO_PRIV"
    por_archivo: dict[str, dict[tuple[int, int], dict]] = collections.defaultdict(dict)
    pendientes = []
    motivos = collections.Counter()
    for f in filas:
        m = motivo_rechazo(f)
        if m and m.startswith("puntero") and es_puntero(f["tipo_campo"]) and f["exacta"] == "si":
            # puntero escrito como entero: solo se corrige si la sentencia es "= 0;" (ver abajo)
            f = {**f, "solo_cero": "1"}
        elif m:
            motivos[m] += 1
            pendientes.append({**f, "motivo": m})
            continue
        por_archivo[f["archivo"]][(int(f["linea"]), int(f["desplaz"], 16))] = f

    aplicados = 0
    for rel, sitios in sorted(por_archivo.items()):
        p = SRC / rel
        crudo = p.read_bytes()
        bom = crudo.startswith(b"\xef\xbb\xbf")
        texto = crudo.decode("utf-8-sig")
        cambios = []  # (ini, fin, nuevo) sobre el texto del desplazamiento
        for m in RX_ACCESO.finditer(texto):
            fin = cierre(texto, m.end())
            if fin < 0:
                continue
            arg = texto[m.end():fin]
            d = re.search(r"\+\s*(0x[0-9A-Fa-f]+|\d+)u?\s*$", arg)
            if not d:
                continue
            linea = texto.count("\n", 0, m.start()) + 1
            f = sitios.get((linea, int(d.group(1), 0)))
            if not f:
                continue
            # envoltorios de un solo miembro privado (FixedFloat::value, EntityRef::m_Ptr): se nombra el contenedor,
            # que empieza en la misma posicion
            expr = re.sub(r"\.(?:value|m_Ptr)\)$", ")", f["offsetof"])
            campo = f"{f.get('macro') or 'NOTSA_CAMPO'}({d.group(1)}, {expr})"
            if f.get("solo_cero"):
                # *reinterpret_cast<uint32*>(base + N) = 0;  ->  *reinterpret_cast<void**>(base + CAMPO) = nullptr;
                # (en x86 son los mismos 4 bytes; en ARM64 se borra el puntero entero)
                z = re.match(r"\)\s*=\s*0u?\s*;", texto[fin:])
                if not z or texto[m.start() - 1] != "*":
                    motivos["puntero leido como entero (o al reves)"] += 1
                    pendientes.append({**{k: v for k, v in f.items() if k != "solo_cero"}, "motivo": "puntero leido como entero (o al reves)"})
                    continue
                base = arg[:d.start()].rstrip()
                cambios.append((m.start(), fin + z.end(), f"reinterpret_cast<void**>({base} + {campo}) = nullptr;"))
                motivos["(corregido) puntero puesto a cero como entero"] += 1
                continue
            ini = m.end() + d.start(1)
            cambios.append((ini, m.end() + d.end(1), campo))
        for ini, fin, nuevo in sorted(cambios, reverse=True):
            texto = texto[:ini] + nuevo + texto[fin:]
        aplicados += len(cambios)
        if cambios and a.aplicar:
            p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + texto.encode("utf-8"))

    with (OUT / ("pendientes_candidatos.csv" if a.candidatos else "pendientes.csv")).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()) + ["motivo"], extrasaction="ignore")
        w.writeheader()
        w.writerows(pendientes)
    print(f"accesos: {len(filas)}; aplicables: {aplicados} en {len(por_archivo)} archivos"
          f"{' (aplicados)' if a.aplicar else ' (simulacion)'}")
    for k, v in motivos.most_common():
        print(f"  pendiente - {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
