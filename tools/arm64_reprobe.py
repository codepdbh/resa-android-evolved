#!/usr/bin/env python3
"""Repite el censo ARM64 solo sobre los archivos que fallaban en un censo anterior (detalle.json)."""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arm64_probe as ap  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--anterior", default=str(ap.ROOT / ".build/arm64-probe-full/detalle.json"))
    p.add_argument("--salida", default=str(ap.ROOT / ".build/arm64-reprobe"))
    p.add_argument("--jobs", type=int, default=6)
    a = p.parse_args()
    previo = json.loads(Path(a.anterior).read_text(encoding="utf-8"))
    fallidos = [r["cpp"] for r in previo if not r["ok"]]
    src = ap.ENGINE / "source"
    incs = ap.include_dirs()
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        res = list(ex.map(lambda c: ap.probe(src / c, incs, []), fallidos))
    nuevos = {r["cpp"]: r for r in res}
    combinado = [nuevos.get(r["cpp"], r) for r in previo]
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    (out / "detalle.json").write_text(json.dumps(combinado, indent=1, ensure_ascii=False), encoding="utf-8")
    ok = sum(r["ok"] for r in combinado)
    origen = collections.Counter()
    for r in combinado:
        if r["errors"]:
            origen[Path(r["errors"][0]["file"]).as_posix().split("/source/")[-1]] += 1
    print(f"ahora sin errores: {ok}/{len(combinado)} (antes {sum(r['ok'] for r in previo)})")
    for k, n in origen.most_common(15):
        print(f"  {n:4d} {k}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
