#!/usr/bin/env python3
"""Genera la tabla de datos invitados (GuestData) del port ARM64 de reSA.

Entrada:
  - inventario de accesos por direccion fija (.build/audit/resa_direcciones.csv, de fixed_address_inventory.py);
  - tabla de objetos de datos del exe de ReSA (upstream/resa/docs/DatosExe/actual/objetos.csv): direccion y tamano x86;
  - opcional: el gta_sa.exe del usuario, SOLO para clasificar cada objeto (a cero, con valor inicial, con
    contenido que parece punteros). No se copia ningun byte del exe en la salida.

Salida: engine/resa/source/port/GuestDataTabla.inl con una entrada {direccion, tamano_x86, flags} por objeto usado,
ordenada por direccion (busqueda binaria sin bloqueo en tiempo de ejecucion).
"""
from __future__ import annotations

import argparse
import bisect
import csv
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FORMAS = {"staticref", "deref", "scopedstatic"}
REGIONES = {"bss", "data", "rdata", "rw_datos"}

# Deben coincidir con GuestData.h
F_IMAGEN = 1  # el exe tiene bytes no nulos para el objeto (.data/.rdata)
F_PUNTEROS = 2  # algun dword alineado del valor inicial cae en el rango de imagen del exe: no copiar tal cual
F_TIPO_PUNTERO = 4  # algun acceso del codigo lo usa con un tipo puntero
F_SIN_OBJETO = 8  # la direccion no esta en la tabla de objetos: tamano estimado
F_INTERIOR = 16  # region con accesos en desplazamientos interiores: su layout debe ser identico al x86
F_LAYOUT = 32  # medido: algun tipo usado en la region tiene distinto sizeof en x86 y en aarch64
F_MEDIDO = 64  # la extension de la region se ha medido con el compilador (tools/staticref_sizes.py)


class ImagenPE:
    def __init__(self, ruta: Path):
        self.datos = ruta.read_bytes()
        pe = struct.unpack_from("<I", self.datos, 0x3C)[0]
        nsec = struct.unpack_from("<H", self.datos, pe + 6)[0]
        opt = struct.unpack_from("<H", self.datos, pe + 20)[0]
        self.base = struct.unpack_from("<I", self.datos, pe + 24 + 28)[0]
        self.secciones = []
        for i in range(nsec):
            o = pe + 24 + opt + 40 * i
            nombre = self.datos[o:o + 8].rstrip(b"\0").decode("latin-1")
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", self.datos, o + 8)
            self.secciones.append((nombre, self.base + va, vsize, rptr, rsize))

    def leer(self, va: int, n: int) -> bytes:
        for _, sva, vsize, rptr, rsize in self.secciones:
            if sva <= va < sva + max(vsize, rsize):
                off = va - sva
                disp = max(0, min(n, rsize - off))
                return self.datos[rptr + off:rptr + off + disp] + b"\0" * (n - disp)
        return b"\0" * n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventario", default=RAIZ / ".build/audit/resa_direcciones.csv", type=Path)
    ap.add_argument("--objetos", default=RAIZ / "upstream/resa/docs/DatosExe/actual/objetos.csv", type=Path)
    ap.add_argument("--exe", default=RAIZ / "Gta SA/GTA San Andreas/gta_sa.exe", type=Path)
    ap.add_argument("--tamanos", default=RAIZ / ".build/staticref-sizes/tamanos.csv", type=Path)
    ap.add_argument("--salida", default=RAIZ / "engine/resa/source/port/GuestDataTabla.inl", type=Path)
    a = ap.parse_args()

    objs = sorted((int(r["va"], 16), int(r["tam"]), r["seccion"]) for r in csv.DictReader(a.objetos.open(encoding="utf-8")))
    vas = [o[0] for o in objs]

    # 0) tamanos medidos con el compilador: sizeof(T) en x86 (extension real en el exe) y en aarch64
    medidas: dict[int, tuple[int, int]] = {}
    if a.tamanos.is_file():
        for r in csv.DictReader(a.tamanos.open(encoding="utf-8")):
            if r["tam_x86"]:
                medidas[int(r["direccion"], 16)] = (int(r["tam_x86"]), int(r["tam_arm64"] or 0))
    else:
        print(f"aviso: sin {a.tamanos}; se usan solo los tamanos de la tabla de ReSA", file=sys.stderr)

    # 1) objeto mas interno que contiene cada acceso
    accesos: list[tuple[int, int, int, bool]] = []  # (inicio, tam, addr, tipo puntero)
    for r in csv.DictReader(a.inventario.open(encoding="utf-8")):
        if r["forma"] not in FORMAS or r["region"] not in REGIONES:
            continue
        addr = int(r["direccion"], 16)
        i = bisect.bisect_right(vas, addr) - 1
        if i >= 0 and addr < objs[i][0] + objs[i][1]:
            accesos.append((objs[i][0], objs[i][1], addr, "*" in r["tipo"]))
        else:
            accesos.append((addr, -4, addr, "*" in r["tipo"]))  # tam negativo: sin objeto, estimado
        if addr in medidas:
            accesos.append((addr, medidas[addr][0], addr, "*" in r["tipo"]))  # extension medida del tipo x86

    # 2) los objetos de ReSA pueden estar anidados (arrays con subobjetos): se fusionan en regiones disjuntas
    rangos = sorted({(ini, abs(t)) for ini, t, _, _ in accesos})
    regiones: list[list[int]] = []  # [inicio, fin]
    for ini, t in rangos:
        if regiones and ini < regiones[-1][1]:
            regiones[-1][1] = max(regiones[-1][1], ini + t)
        else:
            regiones.append([ini, ini + t])
    inicios = [r[0] for r in regiones]
    usados: dict[int, dict] = {r[0]: {"tam": r[1] - r[0], "flags": 0, "host": 0} for r in regiones}
    for ini, t, addr, esptr in accesos:
        base = inicios[bisect.bisect_right(inicios, addr) - 1]
        e = usados[base]
        if t < 0:
            e["flags"] |= F_SIN_OBJETO
        if esptr:
            e["flags"] |= F_TIPO_PUNTERO
        if addr != base:
            e["flags"] |= F_INTERIOR
        if addr in medidas:
            tx86, tarm = medidas[addr]
            e["flags"] |= F_MEDIDO
            if tarm and tarm != tx86:
                e["flags"] |= F_LAYOUT
            e["host"] = max(e["host"], addr - base + max(tx86, tarm))

    pe = ImagenPE(a.exe) if a.exe.is_file() else None
    if pe is None:
        print(f"aviso: sin exe en {a.exe}; no se clasifican valores iniciales", file=sys.stderr)
    lo, hi = (pe.base, pe.base + 0x900000) if pe else (0, 0)
    for base, e in usados.items():
        if not pe:
            continue
        b = pe.leer(base, e["tam"])
        if any(b):
            e["flags"] |= F_IMAGEN
            for k in range(0, len(b) - 3, 4):
                v = struct.unpack_from("<I", b, k)[0]
                if lo + 0x1000 <= v < hi:
                    e["flags"] |= F_PUNTEROS
                    break

    lineas = [
        "// GENERADO por tools/gen_guest_table.py; no editar a mano.",
        "// {direccion x86, tamano x86, flags, tamano host medido (0 = desconocido)}: objetos de datos del exe que el motor usa por direccion fija.",
        "// No contiene bytes del juego: los valores iniciales se leen en ejecucion del gta_sa.exe del usuario.",
    ]
    for base in sorted(usados):
        e = usados[base]
        lineas.append(f"{{0x{base:08X}u, {e['tam']}u, {e['flags']}u, {e['host']}u}},")
    a.salida.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")

    def n(f): return sum(1 for e in usados.values() if e["flags"] & f)
    total = sum(e["tam"] for e in usados.values())
    print(f"objetos: {len(usados)}  bytes x86: {total}  con valor inicial: {n(F_IMAGEN)}  "
          f"con punteros en el valor inicial: {n(F_PUNTEROS)}  usados como puntero: {n(F_TIPO_PUNTERO)}  "
          f"sin objeto: {n(F_SIN_OBJETO)}  con accesos interiores: {n(F_INTERIOR)}")
    print(f"regiones medidas: {n(F_MEDIDO)}  con layout distinto en aarch64: {n(F_LAYOUT)}")
    riesgo = [(b, e) for b, e in sorted(usados.items()) if e["flags"] & F_INTERIOR and e["flags"] & (F_TIPO_PUNTERO | F_PUNTEROS | F_LAYOUT)]
    print(f"regiones con accesos interiores y punteros (revisar layout): {len(riesgo)}")
    for b, e in riesgo:
        print(f"  0x{b:08X} tam {e['tam']} flags {e['flags']}")
    print(f"-> {a.salida.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
