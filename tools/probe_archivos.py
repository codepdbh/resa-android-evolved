#!/usr/bin/env python3
"""Analiza unos pocos archivos del motor para aarch64 (como arm64_probe, sin censo completo).

Uso: python -I tools/probe_archivos.py [--json salida.json] game_sa/Pad.cpp port/win32_api.cpp ...
Las rutas son relativas a engine/resa/source. Con --json guarda el detalle en el formato de arm64_probe
(lo acepta tools/x86_asserts.py --detalle).
"""
import argparse
import concurrent.futures as cf
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arm64_probe as ap  # noqa: E402


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--json")
    a.add_argument("archivos", nargs="+")
    args = a.parse_args()
    src = ap.ENGINE / "source"
    incs = ap.include_dirs()
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(lambda c: ap.probe(src / c, incs, []), args.archivos))
    if args.json:
        Path(args.json).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    for r in res:
        print(("OK  " if r["ok"] else "FAIL"), r["cpp"])
        for e in r.get("errors", [])[:8]:
            print("   ", e["file"].split("source")[-1], e["line"], e["msg"][:150])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
