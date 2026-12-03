#!/usr/bin/env python3
"""Inventario de accesos por direccion fija del exe en un arbol de ReSA / GTA Reversed.

Uso: python -I tools/fixed_address_inventory.py <raiz del repo> [--csv salida.csv] [--resumen salida.json]

Clasifica cada aparicion en el codigo de `source/` (sin `toolsmenu/` ni `libs/`):
  staticref     StaticRef<T>(0xADDR)            global por direccion (dato)
  scopedstatic  ScopedStaticRef<T>(0x..)        estatica local por direccion
  call          plugin::Call*<0xADDR>(...)      llamada a funcion del exe
  castcall      ((ret(__cc*)(...))0xADDR)(...)  llamada por puntero a funcion
  deref         *(T*)0xADDR  / reinterpret_cast<T*>(0xADDR)   acceso crudo
  hook          RH_Scoped*Install(.., 0xADDR)   registro de hook (no necesario fuera del ASI)
  vtable        direcciones de vtable (0x86xxxx/0x87xxxx en contexto de vtable)
y, para cada direccion, la region del exe (codigo del juego, RenderWare, .rdata, .data, .bss).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
from pathlib import Path

ADDR = r"0x[0-9A-Fa-f]{5,8}"
PATTERNS = [
    ("hook", re.compile(r"RH_Scoped\w*Install\s*\([^;]*?(" + ADDR + ")")),
    ("scopedstatic", re.compile(r"ScopedStaticRef<[^;]*?\((" + ADDR + ")")),
    ("staticref", re.compile(r"StaticRef<(?P<type>(?:[^<>]|<(?:[^<>]|<[^<>]*>)*>)+)>\s*\(\s*(" + ADDR + r")")),
    ("call", re.compile(r"plugin::Call\w*\s*<\s*(" + ADDR + ")")),
    ("castcall", re.compile(r"\)\s*\)?\s*(" + ADDR + r")\s*\)\s*\(")),
    ("deref", re.compile(r"(?:\*\s*\(\s*[\w:<>\s]+\*\s*\)\s*|reinterpret_cast<[^>]+\*>\s*\(\s*)(" + ADDR + ")")),
]

# Regiones del exe 1.0 US (layout documentado por ReSA y comprobado en GAME_BINARY_AUDIT.md)
REGIONS = [
    (0x401000, 0x750000, "codigo_juego"),
    (0x750000, 0x857000, "codigo_renderware"),
    (0x857000, 0x858000, "rwcseg"),
    (0x858000, 0x8A4000, "rdata"),
    (0x8A4000, 0x8E4000, "data"),
    (0x8E4000, 0xC9E000, "bss"),
    (0xC9E000, 0xCB1000, "rw_datos"),
]


def region(a: int) -> str:
    for lo, hi, name in REGIONS:
        if lo <= a < hi:
            return name
    return "fuera"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--csv")
    ap.add_argument("--resumen")
    a = ap.parse_args()
    src = Path(a.root) / "source"
    rows = []
    for p in sorted(src.rglob("*")):
        if p.suffix.lower() not in {".cpp", ".h", ".hpp", ".inl"}:
            continue
        rel = p.relative_to(src).as_posix()
        if rel.startswith(("toolsmenu/", "libs/")) or "/DatosExe/Imagen/" in "/" + rel:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for ln, line in enumerate(text.splitlines(), 1):
            code = line.split("//", 1)[0]
            seen = set()
            for kind, rx in PATTERNS:
                for m in rx.finditer(code):
                    addr_s = m.group(m.lastindex) if kind != "staticref" else m.group(2)
                    key = (m.start(), addr_s)
                    if any(abs(m.start() - s) < 3 and ad == addr_s for s, ad in seen):
                        continue
                    seen.add(key)
                    addr = int(addr_s, 16)
                    if not (0x400000 <= addr < 0xD00000):
                        continue  # constantes que no son direcciones del exe
                    rows.append({
                        "archivo": rel, "linea": ln, "forma": kind,
                        "direccion": f"0x{addr:06X}", "region": region(addr),
                        "tipo": (m.group("type").strip() if kind == "staticref" else ""),
                        "carpeta": rel.split("/")[1] if rel.startswith("game_sa/") and rel.count("/") > 1 else rel.split("/")[0],
                    })
    by_form = collections.Counter(r["forma"] for r in rows)
    by_form_region = collections.Counter((r["forma"], r["region"]) for r in rows)
    needed = [r for r in rows if r["forma"] != "hook"]
    by_file = collections.Counter(r["archivo"] for r in needed)
    uniq_data = {r["direccion"] for r in needed if r["forma"] in ("staticref", "scopedstatic", "deref")}
    ptr_types = collections.Counter()
    for r in rows:
        if r["forma"] == "staticref":
            t = r["tipo"]
            ptr_types["con_puntero_probable" if ("*" in t or "Ptr" in t or "void" in t) else "otros"] += 1
    resumen = {
        "total": len(rows),
        "por_forma": dict(by_form.most_common()),
        "por_forma_y_region": {f"{f}/{g}": n for (f, g), n in sorted(by_form_region.items())},
        "direcciones_de_datos_unicas": len(uniq_data),
        "staticref_tipos": dict(ptr_types),
        "archivos_con_mas_accesos_no_hook": by_file.most_common(30),
    }
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    if a.resumen:
        Path(a.resumen).write_text(json.dumps(resumen, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(resumen, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
