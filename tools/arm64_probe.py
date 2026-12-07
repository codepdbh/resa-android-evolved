#!/usr/bin/env python3
"""Censo de errores al compilar el motor (engine/resa) para Android aarch64 con el clang del NDK.

Uso: python -I tools/arm64_probe.py [--filtro game_sa/] [--jobs 4] [--limite N] [--salida .build/arm64-probe]

Por cada .cpp ejecuta `clang++ --target=aarch64-linux-android26 -fsyntax-only` (solo analisis, no genera codigo) y
guarda los errores. El resumen agrupa los mensajes normalizados (sin nombres concretos) para ver que bloquea mas archivos.
Se ejecuta con prioridad baja para no molestar al usuario.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine" / "resa"
NDK_ROOT = Path(os.environ.get("ANDROID_NDK_HOME", Path.home() / "AppData/Local/Android/Sdk/ndk/29.0.14206865"))
CLANG = NDK_ROOT / "toolchains/llvm/prebuilt/windows-x86_64/bin/clang++.exe"
CONAN = Path.home() / ".conan2" / "p"

# Definiciones del ASI de Windows que tienen sentido en Android (USE_DSOUND con port/dsound_compat.h; sin USE_D3D9, NOTSA_WINDOWED_MODE, CRT_HEAP_HOOKS,
# USE_GTASA_ALLOCATOR ni TRACY_ENABLE, que son propias del EXE o de Windows)
DEFINES = ["-D" + d for d in (
    "FIX_BUGS", "SA_SKINNED_PEDS", "SPDLOG_USE_STD_FORMAT", "SPDLOG_COMPILED_LIB",
    "GTASA_WITH_ZLIB_LIBPNG=1", "GTASA_WITH_LIBJPEG=1", "PNG_USER_MEM_SUPPORTED", "PNG_NO_PROGRESSIVE_READ", "PNG_NO_STDIO",
    "PNG_NO_READ_iTXt", "PNG_NO_WRITE_iTXt", "PNG_NO_WRITE_tIME",
    # campos privados con offsetof (port/CampoX86.h): va junto con -Xclang -fno-access-control (FLAGS_ACCESO)
    "NOTSA_SIN_CONTROL_ACCESO",
    # audio con la interfaz de DirectSound sobre el mezclador propio (port/dsound_compat.h)
    "USE_DSOUND")]
FLAGS_ACCESO = ["-Xclang", "-fno-access-control"]

ERR_RX = re.compile(r"^(?P<file>(?:[A-Za-z]:)?[^:\n]+):(?P<line>\d+):(?P<col>\d+): (?P<kind>fatal error|error): (?P<msg>.*)$", re.M)


def include_dirs() -> list[str]:
    rsp = (ENGINE / "reversing/FnFase8/cl.rsp")
    if not rsp.exists():
        rsp = ROOT / "upstream/resa/reversing/FnFase8/cl.rsp"
    text = rsp.read_text(encoding="utf-8")
    dirs = [m.group(1).replace("\\", "/") for m in re.finditer(r'/I"@RAIZ@\\([^"]*)"', text)]
    # cabeceras de sistema de Windows que el port implementa (d3d9.h...): solo existen en el build de Android
    out = [str(ENGINE / "source/port/cabeceras_sistema")] + [str(ENGINE / d) for d in dirs]
    # cabeceras de terceros de la cache de Conan (solo cabeceras: son portables)
    for pkg in sorted(CONAN.glob("*")) + sorted((CONAN / "b").glob("*")):
        inc = pkg / "p" / "include"
        if inc.is_dir():
            out.append(str(inc))
            for sub in ("SDL3", "imgui"):
                if (inc / sub).is_dir():
                    out.append(str(inc / sub))
    imgui_res = list((CONAN / "b").glob("imgui*/p/res/bindings"))
    out += [str(p) for p in imgui_res]
    return out


def normalize(msg: str) -> str:
    msg = re.sub(r"'[^']*'", "'X'", msg)
    msg = re.sub(r"\d+", "N", msg)
    return msg[:140]


def probe(cpp: Path, incs: list[str], extra: list[str]) -> dict:
    args = [str(CLANG), "--target=aarch64-linux-android26", "-std=c++23", "-fsyntax-only", "-ferror-limit=25", "-w",
            "-fms-extensions", "-DNOTSA_PORT_ANDROID=1", *FLAGS_ACCESO, *DEFINES, *extra]
    args += [f"-I{d}" for d in incs]
    args.append(str(cpp))
    flags = 0x00004000 if sys.platform == "win32" else 0  # BELOW_NORMAL_PRIORITY_CLASS
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=flags)
    errs = [m.groupdict() for m in ERR_RX.finditer(p.stderr)]
    return {"cpp": cpp.relative_to(ENGINE / "source").as_posix(), "ok": p.returncode == 0, "errors": errs}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--filtro", default="game_sa/")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--salida", default=str(ROOT / ".build/arm64-probe"))
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args()
    src = ENGINE / "source"
    files = sorted(p for p in src.rglob("*.cpp") if p.relative_to(src).as_posix().startswith(a.filtro)
                   and "/DatosExe/Imagen/" not in p.as_posix())
    if a.limite:
        files = files[: a.limite]
    incs = include_dirs()
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    results = []
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for i, r in enumerate(ex.map(lambda f: probe(f, incs, a.extra), files), 1):
            results.append(r)
            if i % 50 == 0:
                print(f"{i}/{len(files)}", flush=True)
    ok = sum(r["ok"] for r in results)
    first = collections.Counter()
    allmsg = collections.Counter()
    origin = collections.Counter()
    for r in results:
        if r["errors"]:
            e0 = r["errors"][0]
            first[normalize(e0["msg"])] += 1
            origin[Path(e0["file"]).as_posix().split("/source/")[-1]] += 1
        for e in r["errors"]:
            allmsg[normalize(e["msg"])] += 1
    summary = {
        "archivos": len(results), "sin_errores": ok, "con_errores": len(results) - ok,
        "primer_error_mas_comun": first.most_common(25),
        "archivo_origen_del_primer_error": origin.most_common(25),
        "errores_mas_comunes": allmsg.most_common(25),
    }
    (out / "censo.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "detalle.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


