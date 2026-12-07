#!/usr/bin/env python3
"""static_assert de layout x86 que fallan en aarch64 -> NOTSA_STATIC_ASSERT_X86 (port/CampoX86.h).

Lee el censo aarch64 (detalle.json de tools/arm64_probe.py / arm64_reprobe.py) y, para cada `static assertion failed`,
busca la sentencia static_assert que lo contiene. Si su condicion solo compara offsetof/sizeof/alignof con numeros y no
lleva mensaje, la cambia por NOTSA_STATIC_ASSERT_X86 (en x86 sigue comprobandose). Las demas se listan para revisarlas.
Uso: python -I tools/x86_asserts.py [--detalle RUTA] [--aplicar]
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "engine/resa/source"
TERM = r"(?:(?:offsetof|sizeof|alignof|__builtin_offsetof)\s*\((?:[^()]|\([^()]*\))*\)|0x[0-9A-Fa-f]+|\d+)"
SUMA = TERM + r"(?:\s*[+*]\s*" + TERM + r")*"
COMP = r"\(?\s*" + SUMA + r"\s*(?:==|<=|>=|<|>)\s*(?:0x[0-9A-Fa-f]+|\d+)u?\s*\)?"
RX_PURA = re.compile(r"^\s*" + COMP + r"(?:\s*&&\s*" + COMP + r")*\s*$", re.S)


def partir(args: str) -> tuple[str, str | None]:
    """condicion y mensaje (ultimo argumento de nivel superior si es una cadena)."""
    prof = 0
    for i in range(len(args) - 1, -1, -1):
        c = args[i]
        if c in ")]>":
            prof += 1
        elif c in "([<":
            prof -= 1
        elif c == "," and prof == 0 and args[i + 1:].strip().startswith('"'):
            return args[:i], args[i + 1:].strip()
    return args, None


def sentencia(t: str, pos: int, pos_ini: int = -1) -> tuple[int, int] | None:
    ini = t.rfind("static_assert", 0, pos + 1)
    if ini < 0:
        return None
    abre = t.find("(", ini)
    prof = 0
    for i in range(abre, len(t)):
        if t[i] == "(":
            prof += 1
        elif t[i] == ")":
            prof -= 1
            if prof == 0:
                return (ini, i + 1) if i + 1 >= (pos if pos_ini < 0 else pos_ini) else None
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--detalle", default=str(RAIZ / ".build/arm64-reprobe/detalle.json"))
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    d = json.loads(Path(a.detalle).read_text(encoding="utf-8"))
    items = d if isinstance(d, list) else list(d.values())
    sitios: dict[Path, set[int]] = {}
    for x in items:
        for e in x.get("errors", []):
            if "static assertion failed" in e["msg"]:
                p = Path(e["file"])
                if not p.is_absolute():
                    p = SRC / p
                sitios.setdefault(p.resolve(), set()).add(int(e["line"]))
    cambiadas = revisar = 0
    for p, lineas in sorted(sitios.items()):
        raw = p.read_bytes()
        bom = raw.startswith(b"\xef\xbb\xbf")
        t = raw.decode("utf-8-sig")
        offs = [0]
        for ln in t.split("\n"):
            offs.append(offs[-1] + len(ln) + 1)
        cambios = set()
        for n in sorted(lineas):
            s = sentencia(t, offs[n] - 1, offs[n - 1])
            if not s:
                print(f"  ? {p.relative_to(SRC).as_posix()}:{n}: no se encuentra el static_assert")
                revisar += 1
                continue
            cuerpo = t[s[0]:s[1]]
            cond, msg = partir(cuerpo[len("static_assert("):-1])
            if cuerpo.startswith("static_assert(") and '"' not in cond and RX_PURA.match(cond):
                cambios.add(s)
            else:
                print(f"  REVISAR {p.relative_to(SRC).as_posix()}:{n}: {' '.join(cuerpo.split())[:160]}")
                revisar += 1
        for ini, fin in sorted(cambios, reverse=True):
            t = t[:ini] + "NOTSA_STATIC_ASSERT_X86" + t[ini + len("static_assert"):]
        cambiadas += len(cambios)
        if cambios and a.aplicar:
            p.write_bytes((b"\xef\xbb\xbf" if bom else b"") + t.encode("utf-8"))
    print(f"static_assert x86 cambiadas: {cambiadas}{'' if a.aplicar else ' (simulacion)'}; a revisar: {revisar}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
