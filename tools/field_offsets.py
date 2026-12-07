#!/usr/bin/env python3
"""Traduce los accesos por desplazamiento x86 crudo (`base + 0xN`) a nombres de campo.

ReSA lee y escribe campos como `*reinterpret_cast<int32*>(raw + 0x474)`, con `raw = reinterpret_cast<uint8*>(ped)`.
En ARM64 los punteros miden 8 bytes y esos desplazamientos ya no apuntan al mismo campo. Esta herramienta:

  1. localiza cada acceso `reinterpret_cast<T*>(BASE + N)`;
  2. busca de donde sale BASE: `reinterpret_cast<uint8*>(EXPR)` en la misma linea o en su declaracion;
  3. averigua con clang (x86, como el exe) el tipo de EXPR, con una sonda que falla a proposito y lo nombra;
  4. resuelve N dentro de ese tipo con el volcado de layouts de clang (tools/record_layouts.py) y genera una
     expresion offsetof(...) portable.

No toca el motor: trabaja en una copia (.build/field-offsets/source).
Uso: python -I tools/field_offsets.py [--jobs 4] [--filtro game_sa/] [--reusar]
Salida: .build/field-offsets/accesos.csv
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arm64_probe  # noqa: E402
import staticref_sizes as sr  # noqa: E402
from record_layouts import Layouts, expresion_offsetof, nombre_tipo  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "engine/resa/source"
OUT = ROOT / ".build/field-offsets"
SHADOW = OUT / "source"
LAYOUTS = OUT / "layouts"

PROBE_H = """#pragma once
// generado por tools/field_offsets.py
#include <type_traits>
template<int Id, class T> struct NotsaTypeOf { static constexpr bool ok = false; };
template<int Id, class T> T&& NotsaTypeProbe(T&& v) {
    static_assert(NotsaTypeOf<Id, std::remove_cvref_t<T>>::ok);
    return static_cast<T&&>(v);
}
"""
RX_SONDA = re.compile(r"NotsaTypeOf<(\d+), (.+?)>::ok")

# reinterpret_cast<T*>(BASE + N): T puede llevar const/volatile y ser puntero a puntero
RX_ACCESO = re.compile(r"reinterpret_cast<\s*((?:const\s+)?(?:volatile\s+)?[\w:]+(?:\s*\*)?(?:\s*const)?(?:\s*volatile)?)\s*\*\s*>\(")
RX_NEW = re.compile(r"^\s*(?:::)?(?:\w+::)*operator\s+new(?:\[\])?\(\s*sizeof\(\s*([\w:<>, ]+?)\s*\)\s*\)\s*$")
RX_BYTES = re.compile(r"^(?:const\s+)?(?:volatile\s+)?(?:uint8|int8|unsigned char|char|std::byte|byte|uint8_t)\s*(?:const\s*)?\*$")


def cierre(t: str, i: int) -> int:
    """Indice del ')' que cierra el '(' anterior a i."""
    prof = 1
    while i < len(t):
        c = t[i]
        if c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
            if prof == 0:
                return i
        elif c in ";{}":
            return -1
        i += 1
    return -1


@dataclass
class Acceso:
    archivo: str
    linea: int
    tipo_acceso: str
    base: str
    desplaz: int
    origen: tuple[int, int] | None  # rango [ini, fin) de EXPR en el texto
    sonda: int = -1
    aplicado: str = ""  # tipo de un NOTSA_CAMPO ya escrito (se verifica)
    tipo_fijo: str = ""  # tipo conocido sin sonda (memoria de operator new(sizeof(T)))


def tam_acceso(t: str) -> int | None:
    t = re.sub(r"\b(?:const|volatile)\b", "", t).strip()
    if t.endswith("*"):
        return 4
    return {"uint8": 1, "int8": 1, "char": 1, "unsigned char": 1, "bool": 1, "uint16": 2, "int16": 2, "short": 2,
            "unsigned short": 2, "uint32": 4, "int32": 4, "int": 4, "unsigned int": 4, "float": 4, "DWORD": 4,
            "RwReal": 4, "RwInt32": 4, "RwUInt32": 4, "RwUInt16": 2, "RwInt16": 2, "RwUInt8": 1, "uint64": 8,
            "int64": 8, "double": 8, "CVector": 12, "CVector2D": 8, "RwV3d": 12, "CRGBA": 4}.get(t)


def buscar_origen(texto: str, base: str, hasta: int) -> tuple[int, int] | None:
    """Expresion EXPR de la declaracion `base = reinterpret_cast<bytes*>(EXPR)` mas cercana antes de `hasta`."""
    ini = max(0, hasta - 40000)
    rx = re.compile(r"\b" + re.escape(base) + r"\s*(?:=|\{)\s*(?:const_cast<[^>]*>\(\s*)?(?:reinterpret_cast|static_cast)<([^<>]*)>\(")
    mejor = None
    for m in rx.finditer(texto, ini, hasta):
        if RX_BYTES.match(m.group(1).strip()) and en_ambito(texto, m.start(), hasta):
            fin = cierre(texto, m.end())
            if fin > 0:
                mejor = (m.end(), fin)
    return mejor


def buscar_inicializador(texto: str, base: str, hasta: int) -> str:
    """Texto del inicializador de la declaracion visible mas cercana de `base` (hasta el ';')."""
    rx = re.compile(r"\b" + re.escape(base) + r"\s*=\s*([^;{}]+);")
    mejor = ""
    for m in rx.finditer(texto, max(0, hasta - 40000), hasta):
        if en_ambito(texto, m.start(), hasta):
            mejor = m.group(1)
    return mejor


def tipo_por_texto(expr: str, texto: str, hasta: int, prof: int = 0) -> str:
    """Tipo de objeto deducible del texto de una expresion de bytes: un recorrido NOTSA_TAM(N, sizeof(T)), un nodo de
    ThePaths.m_pPathNodes, o la llamada a una lambda local cuyo cuerpo cumple una de esas reglas."""
    t = re.search(r"NOTSA_TAM\(\s*\w+\s*,\s*sizeof\(\s*([\w:]+)\s*\)\s*\)", expr)
    if t:
        return t.group(1) + " *"
    if "m_pPathNodes" in expr:
        return "CPathNode *"
    c = re.match(r"^\s*(\w+)\s*\(", expr)
    if c and prof == 0:
        d = None
        for d in re.finditer(r"\b(?:const\s+)?auto\s+" + re.escape(c.group(1)) + r"\s*=\s*\[[^\]]*\]\s*\([^)]*\)\s*(?:->\s*[^{]+)?\{([^{}]*)\}", texto[max(0, hasta - 40000):hasta]):
            pass
        if d:
            return tipo_por_texto(d.group(1), texto, hasta, 1)
    return ""


def en_ambito(texto: str, decl: int, uso: int) -> bool:
    """La declaracion en `decl` sigue visible en `uso`: entre ambos no se cierra ningun bloque abierto antes de ella
    (si no, la variable es de otra funcion u otro bloque con el mismo nombre)."""
    prof = 0
    for c in texto[decl:uso]:
        if c == "{":
            prof += 1
        elif c == "}":
            prof -= 1
            if prof < 0:
                return False
    return True


def encontrar(texto: str, rel: str) -> list[Acceso]:
    res = []
    for m in RX_ACCESO.finditer(texto):
        fin = cierre(texto, m.end())
        if fin < 0:
            continue
        arg = texto[m.end():fin]
        aplicado = ""
        d = re.match(r"^\s*(.+?)\s*\+\s*(0x[0-9A-Fa-f]+|\d+)u?\s*$", arg, re.S)
        if not d:
            # ya sustituido: base + NOTSA_CAMPO(N, offsetof(T, ...)...) -> se vuelve a sondear para verificar T
            d = re.match(r"^\s*(.+?)\s*\+\s*NOTSA_CAMPO(?:_PRIV)?\((0x[0-9A-Fa-f]+|\d+),\s*offsetof\(([^,]+),.*\)\s*$", arg, re.S)
            if not d:
                continue
            aplicado = d.group(3).strip()
        base = d.group(1).strip()
        desplaz = int(d.group(2), 0)
        origen = None
        b = re.match(r"^(?:const_cast<[^>]*>\(\s*)?(?:reinterpret_cast|static_cast)<([^<>]*)>\(", base)
        if b and RX_BYTES.match(b.group(1).strip()):
            ini = m.end() + arg.index(base) + b.end()
            f2 = cierre(texto, ini)
            # la base debe ser solo el cast (sin "+ i * paso" variable, cuyo paso x86 no se traduce aqui)
            if f2 > 0 and f2 == m.end() + arg.index(base) + len(base) - 1:
                origen = (ini, f2)
        elif re.fullmatch(r"\w+", base):
            origen = buscar_origen(texto, base, m.start())
        tipo_fijo = ""
        if origen is None:
            # sin cast visible: tipo deducido del texto (recorridos con NOTSA_TAM, nodos de m_pPathNodes, lambdas)
            if re.fullmatch(r"\w+", base):
                ini_decl = buscar_inicializador(texto, base, m.start())
                tipo_fijo = tipo_por_texto(ini_decl, texto, m.start()) if ini_decl else ""
            else:
                tipo_fijo = tipo_por_texto(base, texto, m.start())
            if not tipo_fijo and not re.fullmatch(r"\w+", base) and not b:
                continue
        if origen:
            # memoria recien reservada para un tipo: operator new(sizeof(T)) -> T, sin sonda
            nw = RX_NEW.match(texto[origen[0]:origen[1]])
            if nw:
                tipo_fijo, origen = nw.group(1).strip() + " *", None
        res.append(Acceso(rel, texto.count("\n", 0, m.start()) + 1, m.group(1).strip(), base, desplaz, origen,
                          aplicado=aplicado, tipo_fijo=tipo_fijo))
    return res


def preparar(filtro: str) -> tuple[list[Acceso], list[Path]]:
    if SHADOW.exists():
        shutil.rmtree(SHADOW)
    accesos: list[Acceso] = []
    con_sonda: list[Path] = []
    sid = 0
    for p in SRC.rglob("*"):
        if p.is_dir() or "/DatosExe/Imagen/" in p.as_posix():
            continue
        rel = p.relative_to(SRC).as_posix()
        dst = SHADOW / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix == ".cpp" and rel.startswith(filtro) and not rel.startswith("port/"):
            texto = p.read_bytes().decode("utf-8-sig", errors="surrogateescape")
            acc = encontrar(texto, rel)
            if acc:
                # una sonda por origen distinto; se insertan de atras adelante para no mover los rangos
                origenes: dict[tuple[int, int], int] = {}
                for a in acc:
                    if a.origen:
                        if a.origen not in origenes:
                            origenes[a.origen] = sid
                            sid += 1
                        a.sonda = origenes[a.origen]
                for (ini, fin), s in sorted(origenes.items(), reverse=True):
                    texto = texto[:ini] + f"::NotsaTypeProbe<{s}>(" + texto[ini:fin] + ")" + texto[fin:]
                accesos += acc
                con_sonda.append(dst)
            dst.write_bytes(texto.encode("utf-8", errors="surrogateescape"))
        else:
            shutil.copy2(p, dst)
    (OUT / "type_probe.h").write_text(PROBE_H, encoding="utf-8")
    return accesos, con_sonda


def compilar(cpp: Path, incs: list[str], msvc: list[str]) -> tuple[dict[int, str], Path]:
    """Compila en x86 con la sonda; devuelve los tipos sondeados y el volcado de layouts de la unidad."""
    rel = cpp.relative_to(SHADOW).as_posix()
    dump = LAYOUTS / (rel.replace("/", "__") + ".txt")
    args = [str(arm64_probe.CLANG), "-fsyntax-only", "-ferror-limit=0", "-w", "-include", str(OUT / "type_probe.h"),
            "--target=i686-pc-windows-msvc", "-std=c++23", "-fms-compatibility", "-fms-compatibility-version=19.50",
            "-fms-extensions", "-Xclang", "-fdump-record-layouts-complete"]
    args += [f"-D{d}" for d in sr.WIN_DEFINES] + [f"-isystem{d}" for d in msvc] + [f"-I{d}" for d in incs] + [str(cpp)]
    with dump.open("w", encoding="utf-8", errors="replace") as f:
        p = subprocess.run(args, stdout=f, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                           creationflags=0x00004000 if sys.platform == "win32" else 0)
    tipos = {int(i): t for i, t in RX_SONDA.findall(p.stderr)}
    return tipos, dump


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--filtro", default="")
    ap.add_argument("--reusar", action="store_true", help="no recompilar: tipos.json y volcados de la ultima ejecucion")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    LAYOUTS.mkdir(parents=True, exist_ok=True)

    accesos, cpps = preparar(a.filtro)
    print(f"accesos: {len(accesos)} en {len(cpps)} archivos; con origen: {sum(1 for x in accesos if x.origen)}", flush=True)
    incs = sr.incs_sombra(arm64_probe.include_dirs())
    incs = [str(SHADOW / Path(d).relative_to(sr.SHADOW)) if Path(d).is_relative_to(sr.SHADOW) else d for d in incs]
    msvc = sr.msvc_include()

    tipos: dict[int, str] = {}
    por_archivo: dict[str, Path] = {}
    cache_tipos = OUT / "tipos.json"
    if a.reusar and cache_tipos.exists():
        tipos = {int(k): v for k, v in json.loads(cache_tipos.read_text(encoding="utf-8")).items()}
        for cpp in cpps:
            rel = cpp.relative_to(SHADOW).as_posix()
            por_archivo[rel] = LAYOUTS / (rel.replace("/", "__") + ".txt")
    else:
        with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
            for k, (cpp, (t, dump)) in enumerate(zip(cpps, ex.map(lambda c: compilar(c, incs, msvc), cpps)), 1):
                tipos.update(t)
                por_archivo[cpp.relative_to(SHADOW).as_posix()] = dump
                if k % 20 == 0:
                    print(f"  {k}/{len(cpps)}  tipos: {len(tipos)}", flush=True)
        cache_tipos.write_text(json.dumps(tipos), encoding="utf-8")

    filas = []
    cache: dict[str, Layouts] = {}
    for x in accesos:
        tipo = x.tipo_fijo or (tipos.get(x.sonda, "") if x.sonda >= 0 else "")
        obj = nombre_tipo(re.sub(r"\s*\*\s*(?:const\s*)?$", "", tipo)) if tipo.rstrip().endswith("*") else ""
        obj = re.sub(r"^(?:(?:const|volatile)\s+)+", "", obj).strip()
        # argumento de plantilla por defecto repetido (CPool<A, A> = CPool<A>): offsetof no admite la coma
        obj = re.sub(r"^(\w+)<(.+), \2>$", r"\1<\2>", obj)
        ruta = expr = tipo_campo = ""
        exacta = ""
        if obj:
            if x.archivo not in cache:
                cache.clear()  # un volcado cada vez: ocupan varios MB
                cache[x.archivo] = Layouts.desde_texto(por_archivo[x.archivo].read_text(encoding="utf-8", errors="replace"))
            lay = cache[x.archivo]
            r = lay.resolver(obj, x.desplaz, tam_acceso(x.tipo_acceso))
            if r:
                ruta, tipo_campo, exacta = r.ruta, r.tipo, "si" if r.exacta else "no"
                expr = expresion_offsetof(lay, obj, r) or ""
        filas.append([x.archivo, x.linea, x.base[:60], f"0x{x.desplaz:X}", x.tipo_acceso, obj, ruta, tipo_campo, exacta, expr,
                      x.aplicado])

    with (OUT / "accesos.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "linea", "base", "desplaz", "tipo_acceso", "tipo_objeto", "campo", "tipo_campo", "exacta", "offsetof",
                    "aplicado"])
        w.writerows(filas)
    # verificacion de los ya sustituidos: el tipo del offsetof escrito debe ser el del objeto sondeado
    ap = [r for r in filas if r[10]]
    malos = [r for r in ap if r[5] and nombre_tipo(r[10]) != r[5]]
    sin = [r for r in ap if not r[5]]
    with (OUT / "verificacion.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["archivo", "linea", "base", "desplaz", "tipo_escrito", "tipo_sondeado", "estado"])
        for r in ap:
            estado = "sin tipo" if not r[5] else ("ok" if nombre_tipo(r[10]) == r[5] else "DISTINTO")
            w.writerow([r[0], r[1], r[2], r[3], r[10], r[5], estado])
    print(f"ya sustituidos: {len(ap)}; tipo distinto: {len(malos)}; sin tipo al reverificar: {len(sin)}")
    con_tipo = sum(1 for r in filas if r[5])
    resueltos = sum(1 for r in filas if r[9])
    print(f"-> {OUT / 'accesos.csv'}: {len(filas)} accesos; con tipo: {con_tipo}; resueltos: {resueltos}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
