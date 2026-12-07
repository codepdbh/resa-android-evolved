#!/usr/bin/env python3
"""Escrituras de vtables del exe en objetos -> NOTSA_VTABLE_EXE (port/VtableExe.h) y tabla de vtables nativas.

1. Censo: `*reinterpret_cast<uint32*>(obj) = 0x85ADC0;` (tambien uintptr_t/int32/DWORD/unsigned), clasificado por la
   funcion que lo contiene: pegamento de hooks (`void* /*edx*/`) o nativa (la puede llamar el motor C++).
2. Mapa vtable del exe -> clase: RH_ScopedVirtualClass(clase, 0x..., n) de ReSA, mas EXTRA (revisado a mano).
3. --aplicar: reescribe cada escritura como `NOTSA_VTABLE_EXE(0x85ADC0, obj);` (en Windows, la misma escritura de 4 bytes)
   y genera port/VtableExeTabla.inl con el simbolo Itanium `_ZTV...` de cada clase.
Uso: python -I tools/exe_vtables.py [--aplicar]
Salida: .build/exe-vtables.csv
"""
from __future__ import annotations

import argparse
import collections
import csv
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "engine/resa/source"
OUT = RAIZ / ".build/exe-vtables.csv"
TABLA = SRC / "port/VtableExeTabla.inl"

DIR = r"(0x8[5-8][0-9A-Fa-f]{4}u?|[A-Za-z_]\w*)"
RXS = [
    # *reinterpret_cast<uint32*>(obj) = 0x85ADC0;  (o una constante con nombre del mismo archivo)
    re.compile(r"\*\s*reinterpret_cast<\s*(?:uint32|uint32_t|std::uint32_t|uintptr_t|DWORD|int32|unsigned(?: int)?)\s*\*\s*>\s*\(([^;]*?)\)\s*=\s*" + DIR + r"\s*;"),
    # FieldAt<uint32>(self, 0x00) = 0x86FF00;
    re.compile(r"\bFieldAt<uint32>\(\s*(\w+)\s*,\s*0x0+\s*\)\s*=\s*" + DIR + r"\s*;"),
    # words[0] = 0x86D4A8;  (vista uint32* del propio objeto)
    re.compile(r"\b((?:d?words|dst))\[0\]\s*=\s*" + DIR + r"\s*;"),
]
RX_HECHO = re.compile(r"NOTSA_VTABLE_EXE\(\s*" + DIR + r"\s*,")
RX_CONST = re.compile(r"constexpr\s+(?:uint32|uint32_t|uintptr_t)\s+(\w+)\s*=\s*(0x8[5-8][0-9A-Fa-f]{4})u?\s*;")
RX_FUNC = re.compile(r"^[^\s#/][^;{}]*\b([A-Za-z_][\w:~]*)\s*\(([^;{}]*)\)\s*(?:const\s*)?(?:noexcept\s*)?\{", re.M)
RX_RH = re.compile(r"RH_ScopedVirtualClass\(\s*([\w:]+)\s*,\s*(0x[0-9A-Fa-f]+|\w+)")

# vtables del exe escritas por ReSA sin RH_ScopedVirtualClass (clase deducida del archivo y del comentario del sitio)
EXTRA = {
    0x85C6D0: "CAnimBlendAssociation",
    0x86C550: "CPedATMAttractor",
    0x86C5E4: "CPedLookAtAttractor",
    0x86C614: "CPedParkAttractor",
    0x86C598: "CPedPizzaAttractor",
    0x86C5FC: "CPedScriptedAttractor",
    0x86C568: "CPedSeatAttractor",
    0x86C62C: "CPedStepAttractor",
    0x86C580: "CPedStopAttractor",
    0x86C5CC: "CPedTriggerScriptAttractor",
    0x86C2AC: "CAEPedWeaponAudioEntity",
    0x85F418: "CAEStreamingDecoder",
    0x8630E8: "CCamera",
    0x867178: "COctTreeBase",
    0x86C198: "CDummyPed",
    0x867030: "CProjectile",
    0x85A7DC: "FxInfo_c",
    0x85A9E0: "FxPrim_c",
    0x85A9C4: "FxPrimBP_c",
    0x86C774: "CPedGroupDefaultTaskAllocatorChat",
    0x86C75C: "CPedGroupDefaultTaskAllocatorFollowAnyMeans",
    0x86C764: "CPedGroupDefaultTaskAllocatorFollowLimited",
    0x86C77C: "CPedGroupDefaultTaskAllocatorRandom",
    0x86C784: "CPedGroupDefaultTaskAllocatorSitInLeaderCar",
    0x86C76C: "CPedGroupDefaultTaskAllocatorStandStill",
    0x870314: "CTaskInteriorSitInChair",
    0x859DC4: "CEntitySeekPosCalculator",
    0x870114: "CTaskComplexFollowPatrolRoute",
    0x86D868: "CTaskComplexReactToAttack",
    0x8706F8: "CTaskComplexWaitForPed",
    0x86D7FC: "CTaskSimpleBeHitWhileMoving",
    0x86D7D8: "CTaskSimpleBeKickedOnGround",
    0x867170: "COctTree",
    0x86CD8C: "CObjectScanner",
    0x86D594: "CTaskSimpleRunAnimLoopedMiddle",
}
# sin clase nativa: en Android el objeto conserva su vptr (aviso en tiempo de ejecucion)
#   0x85A968 base abstracta de los FxInterpInfo del exe; 0x866DB0 base abstracta de CWinsockLink


def mangle(clase: str) -> str:
    partes = clase.split("::")
    if len(partes) == 1:
        return f"_ZTV{len(clase)}{clase}"
    return "_ZTVN" + "".join(f"{len(p)}{p}" for p in partes) + "E"


def leer(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode("utf-8-sig"), raw.startswith(b"\xef\xbb\xbf")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()

    mapa: dict[int, set[str]] = collections.defaultdict(set)
    archivos = [p for p in sorted(SRC.rglob("*.cpp")) if not p.relative_to(SRC).as_posix().startswith("port/")]
    textos = {p: leer(p) for p in archivos}
    def constantes(t: str) -> dict[str, int]:
        return {m.group(1): int(m.group(2).rstrip("uU"), 16) for m in RX_CONST.finditer(t)}

    def valor(texto: str, consts: dict[str, int]) -> int | None:
        if texto.startswith("0x"):
            return int(texto.rstrip("uU"), 16)
        return consts.get(texto)

    for p, (t, _) in textos.items():
        consts = constantes(t)
        for m in RX_RH.finditer(t):
            d = valor(m.group(2), consts)
            if d:
                mapa[d].add(m.group(1))
    for d, c in EXTRA.items():
        mapa[d].add(c)

    filas = []
    usadas: set[int] = set()
    for p, (t, bom) in textos.items():
        rel = p.relative_to(SRC).as_posix()
        if "/platform/" in rel:
            continue
        consts = constantes(t)
        for m in RX_HECHO.finditer(t):  # ya reescritas (la tabla las necesita igual)
            d = valor(m.group(1), consts)
            if d:
                usadas.add(d)
        funcs = [(m.start(), m.group(1), m.group(2)) for m in RX_FUNC.finditer(t)]
        cambios = []
        for rx in RXS:
            for m in rx.finditer(t):
                d = valor(m.group(2), consts)
                if d is None or not (0x850000 <= d < 0x890000):
                    continue
                linea = t.count("\n", 0, m.start()) + 1
                previas = [f for f in funcs if f[0] < m.start()]
                nombre = previas[-1][1] if previas else "?"
                pegamento = bool(previas) and ("/*edx*/" in previas[-1][2] or "__fastcall" in t[previas[-1][0]:previas[-1][0] + 300])
                clases = mapa.get(d, set())
                filas.append([rel, linea, nombre, f"0x{d:X}", m.group(1).strip()[:60], "pegamento" if pegamento else "nativa",
                              "|".join(sorted(clases))])
                usadas.add(d)
                cambios.append((m.start(), m.end(), f"NOTSA_VTABLE_EXE({m.group(2)}, {m.group(1).strip()});"))
        if cambios and a.aplicar:
            for ini, fin, nuevo in sorted(cambios, reverse=True):
                t = t[:ini] + nuevo + t[fin:]
            p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + t.encode("utf-8"))

    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "linea", "funcion", "vtable", "destino", "clase_funcion", "clase_nativa"])
        w.writerows(filas)

    ambiguas = {d: c for d, c in mapa.items() if d in usadas and len(c) > 1}
    sin = sorted(d for d in usadas if not mapa.get(d))
    c = collections.Counter(f[5] for f in filas)
    print(f"escrituras: {len(filas)} ({dict(c)}); vtables: {len(usadas)}; con clase: {len(usadas) - len(sin)}; sin clase: "
          f"{', '.join(f'0x{d:X}' for d in sin)}")
    for d, cs in ambiguas.items():
        print(f"  AMBIGUA 0x{d:X}: {sorted(cs)}")

    if a.aplicar:
        lineas = ["// Generado por tools/exe_vtables.py: vtable del exe -> simbolo Itanium de la vtable de la clase nativa.",
                  "// NOTSA_VTABLE_ENTRADA(direccion del exe, simbolo, \"clase\"), ordenado por direccion (busqueda binaria)."]
        for d in sorted(usadas):
            cs = mapa.get(d)
            if cs and len(cs) == 1:
                cl = next(iter(cs))
                lineas.append(f'NOTSA_VTABLE_ENTRADA(0x{d:X}, {mangle(cl)}, "{cl}")')
        TABLA.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        print(f"-> {TABLA.relative_to(RAIZ)}: {len(lineas) - 2} entradas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
