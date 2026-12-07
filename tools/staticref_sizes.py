#!/usr/bin/env python3
"""Mide con el compilador el tamano real de cada objeto que el motor usa por direccion fija.

Para cada `StaticRef<T>(0xADDR)` y `StaticPtr<T>(0xADDR)` obtiene sizeof(T) y alignof(T):
  - en x86 (i686-pc-windows-msvc, como el exe): extension real del objeto en la imagen de datos;
  - en aarch64 (Android): tamano en el host. Si difiere del x86, el objeto cambia de layout en 64 bits.

No toca el motor: copia el arbol de fuentes a .build/staticref-sizes/source, sustituye cada llamada por
`StaticRefProbe<T, 0xADDR>()`, cuya instanciacion falla a proposito con un static_assert que lleva en el mensaje la
direccion, el tamano y la alineacion, y compila con clang -fsyntax-only (prioridad baja).

Uso: python -I tools/staticref_sizes.py [--jobs 4] [--target x86|arm64|ambos] [--limite N]
Salida: .build/staticref-sizes/tamanos.csv  (direccion, tam_x86, alin_x86, tam_arm64, alin_arm64, tipo, archivo)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arm64_probe  # noqa: E402  (reutiliza clang del NDK, includes y definiciones)

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/resa/source"
OUT = ROOT / ".build/staticref-sizes"
SHADOW = OUT / "source"
VCVARS32 = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars32.bat")

PROBE_H = """#pragma once
// generado por tools/staticref_sizes.py
template<unsigned long long Addr, unsigned long long Size, unsigned long long Align>
struct StaticRefSize { static constexpr bool ok = false; };
template<class T, unsigned long long Addr>
T& StaticRefProbe() {
    static_assert(StaticRefSize<Addr, sizeof(T), alignof(T)>::ok);
    static T* p = nullptr;
    return *p;
}
template<class T, unsigned long long Addr>
T* StaticPtrProbe() { return &StaticRefProbe<T, Addr>(); }
"""
RX_RESULT = re.compile(r"StaticRefSize<(\d+)(?:ULL|ull)?, (\d+)(?:ULL|ull)?, (\d+)(?:ULL|ull)?>::ok")
WIN_DEFINES = ["DIRECTINPUT_VERSION=0x0800", "FIX_BUGS", "GTASA_WITH_LIBJPEG=1", "GTASA_WITH_ZLIB_LIBPNG=1", "NOMINMAX",
               "NOTSA_USE_SDL3", "PNG_NO_PROGRESSIVE_READ", "PNG_NO_READ_iTXt", "PNG_NO_STDIO", "PNG_NO_WRITE_iTXt",
               "PNG_NO_WRITE_tIME", "PNG_USER_MEM_SUPPORTED", "SA_SKINNED_PEDS", "SPDLOG_COMPILED_LIB",
               "SPDLOG_USE_STD_FORMAT", "USE_D3D9", "USE_DSOUND", "WIN32", "_CRT_SECURE_NO_WARNINGS", "_MBCS",
               "_WINDOWS", "GTASA_STANDALONE_EXE"]


def transformar(texto: str) -> tuple[str, int]:
    """StaticRef<T>(0xADDR) -> StaticRefProbe<T, 0xADDR>() con T de plantillas anidadas."""
    out, i, n = [], 0, 0
    for m in re.finditer(r"\bStatic(Ref|Ptr)\s*<", texto):
        if m.start() < i:
            continue
        j, prof = m.end(), 1
        while j < len(texto) and prof:
            c = texto[j]
            if c in "<([":
                prof += 1
            elif c in ">)]":
                prof -= 1
            elif c in ";{}":
                break
            j += 1
        if prof:
            continue
        tipo = texto[m.end():j - 1]
        d = re.match(r"\s*\(\s*(0x[0-9A-Fa-f]{5,8})u?\s*\)", texto[j:])
        if not d:
            continue
        out.append(texto[i:m.start()])
        out.append(f"Static{m.group(1)}Probe<{tipo}, {d.group(1)}>()")
        i = j + d.end()
        n += 1
    out.append(texto[i:])
    return "".join(out), n


def preparar_sombra() -> list[Path]:
    if SHADOW.exists():
        shutil.rmtree(SHADOW)
    con_uso = []
    for p in SRC.rglob("*"):
        if p.is_dir() or "/DatosExe/Imagen/" in p.as_posix():
            continue
        dst = SHADOW / p.relative_to(SRC)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix.lower() in (".h", ".hpp", ".cpp", ".inl", ".inc"):
            texto = p.read_bytes().decode("utf-8-sig", errors="surrogateescape")
            nuevo, n = transformar(texto)
            dst.write_bytes(nuevo.encode("utf-8", errors="surrogateescape"))
            if n:
                con_uso.append(dst)
        else:
            shutil.copy2(p, dst)
    (OUT / "staticref_probe.h").write_text(PROBE_H, encoding="utf-8")
    return con_uso


def msvc_include() -> list[str]:
    r = subprocess.run(f'"{VCVARS32}" >nul && set INCLUDE', shell=True, capture_output=True, text=True)
    m = re.search(r"^INCLUDE=(.*)$", r.stdout, re.M)
    return [d for d in (m.group(1).split(";") if m else []) if d]


def incs_sombra(incs: list[str]) -> list[str]:
    return [str(SHADOW / Path(d).relative_to(SRC)) if Path(d).is_relative_to(SRC) else d for d in incs]


def medir(cpp: Path, target: str, incs: list[str], msvc: list[str]) -> list[tuple]:
    base = [str(arm64_probe.CLANG), "-fsyntax-only", "-ferror-limit=0", "-w", "-include", str(OUT / "staticref_probe.h")]
    if target == "x86":
        args = base + ["--target=i686-pc-windows-msvc", "-std=c++23", "-fms-compatibility", "-fms-compatibility-version=19.50", "-fms-extensions",
                       "-fdelayed-template-parsing", "-Xclang", "-fno-validate-pch"]
        args += [f"-D{d}" for d in WIN_DEFINES] + [f"-isystem{d}" for d in msvc]
    else:
        args = base + ["--target=aarch64-linux-android26", "-std=c++23", "-fms-extensions", "-DNOTSA_PORT_ANDROID=1",
                       *arm64_probe.FLAGS_ACCESO, *arm64_probe.DEFINES]
    args += [f"-I{d}" for d in incs] + [str(cpp)]
    p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=0x00004000 if sys.platform == "win32" else 0)
    rel = cpp.relative_to(SHADOW).as_posix()
    return [(int(a), int(s), int(al), rel) for a, s, al in RX_RESULT.findall(p.stderr)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--target", choices=("x86", "arm64", "ambos"), default="ambos")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--filtro", default="")
    ap.add_argument("--reusar-sombra", action="store_true")
    a = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    if a.reusar_sombra and SHADOW.exists():
        con_uso = [p for p in SHADOW.rglob("*") if p.suffix in (".h", ".hpp", ".cpp", ".inl") and "Probe<" in p.read_text(encoding="utf-8", errors="replace")]
    else:
        con_uso = preparar_sombra()
    print(f"archivos con StaticRef/StaticPtr literales: {len(con_uso)}", flush=True)

    # Unidades a compilar: los .cpp con usos, mas un .cpp que incluya cada cabecera con usos (StdInc.h cubre casi todas)
    cpps = sorted(p for p in con_uso if p.suffix == ".cpp" and p.relative_to(SHADOW).as_posix().startswith(a.filtro))
    if a.limite:
        cpps = cpps[:a.limite]
    incs = incs_sombra(arm64_probe.include_dirs())
    msvc = msvc_include() if a.target in ("x86", "ambos") else []
    targets = ["x86", "arm64"] if a.target == "ambos" else [a.target]

    res: dict[str, dict[int, tuple]] = {t: {} for t in targets}
    for t in targets:
        with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for k, lst in enumerate(ex.map(lambda c: medir(c, t, incs, msvc), cpps), 1):
                for addr, s, al, rel in lst:
                    prev = res[t].get(addr)
                    if prev is None or s > prev[0]:
                        res[t][addr] = (s, al, rel)
                if k % 50 == 0:
                    print(f"{t}: {k}/{len(cpps)}  direcciones: {len(res[t])}", flush=True)
        print(f"{t}: {len(res[t])} direcciones medidas", flush=True)

    dirs = sorted(set().union(*[set(r) for r in res.values()]))
    with (OUT / "tamanos.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["direccion", "tam_x86", "alin_x86", "tam_arm64", "alin_arm64", "archivo"])
        for d in dirs:
            x = res.get("x86", {}).get(d, ("", "", ""))
            r = res.get("arm64", {}).get(d, ("", "", ""))
            w.writerow([f"0x{d:08X}", x[0], x[1], r[0], r[1], x[2] or r[2]])
    distintos = sum(1 for d in dirs if "x86" in res and "arm64" in res and d in res["x86"] and d in res["arm64"]
                    and res["x86"][d][0] != res["arm64"][d][0])
    print(f"-> {OUT / 'tamanos.csv'}: {len(dirs)} direcciones; con tamano distinto entre x86 y arm64: {distintos}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
