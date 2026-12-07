#!/usr/bin/env python3
"""Excluye del build de Android las partes de un archivo de RenderWare de ReSA que son del driver D3D9.

Uso: python -I tools/rw_separar_d3d9.py game_sa/RenderWare/rw/rwcore.cpp [--aplicar]

Recorre el archivo por elementos de nivel superior (funciones, structs/enums, declaraciones). Un elemento cuyo codigo
(sin comentarios) nombra D3D9 o SSE se envuelve en `#if !defined(NOTSA_PORT_ANDROID)`; los consecutivos se agrupan en
un solo bloque. La proteccion se propaga: un elemento que usa un tipo, constante o funcion interna ya protegidos
tambien se protege (hasta punto fijo). En las funciones *InjectHooks* solo se protegen las lineas afectadas, para que
las funciones del nucleo sigan registrandose en GuestCode. En Windows nada cambia (la condicion siempre es cierta).

Las funciones libres protegidas cuya firma no usa tipos de D3D9 se declaran en una rama `#else`: son la interfaz que
tiene que ofrecer el driver GLES3 (y lo que falte al enlazar en Android es exactamente eso).

Sin --aplicar solo informa. tools/rw_quitar_guardas.py lo deshace.
"""
import argparse
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "engine/resa/source"
# Uso real de D3D9/SSE: tipos y constantes de D3D9, COM, el dispositivo, intrinsecos x86. Las LLAMADAS a funciones con
# D3D9 en el nombre (RwD3D9SetRenderState, _rpD3D9PluginAttach...) no cuentan: son la API de plataforma de RenderWare,
# que en Android implementa el driver GLES3 con las mismas firmas (port/gles3/RwPlataforma.h).
D3D = re.compile(r"\b(?:(?:\w*D3D9\w*)\b(?!\s*\()|IDirect3D\w*|D3D[A-Z_]\w*|ComCall|kSlot\w*|Direct3DCreate9"
                 r"|\w*RwD3DDevice\w*|_mm_\w+|__m128\w*|__m64|__cpuid\w*|__readeflags|__writeeflags|_rwCPUHaveSSE\w*)\b")
INCLUDES_D3D = re.compile(r'^#include\s*[<"](xmmintrin\.h|emmintrin\.h|intrin\.h|WindowedMode\.hpp|RenderWare/D3D9[^"]+'
                          r'|d3d9\.h|d3dx9\w*\.h|extensions/SilentPatchMSAA\.h)[>"]')
# prefijo: tipos, calificadores y atributos con parentesis como __declspec(noinline)
FUNC = re.compile(r"^(?!namespace\b|struct\b|class\b|enum\b|union\b|static_assert\b|using\b|typedef\b|template\b)"
                  r"(?:[\w:<>,\*&\s\[\]]|\(\w*\))*?(?<!\w)([A-Za-z_~][\w:~]*)\s*\(")
TIPO = re.compile(r"^(?:typedef\s+)?(?:struct|class|enum|union)\b[^;]*$")
NOMBRE_TIPO = re.compile(r"^(?:typedef\s+)?(?:struct|class|enum(?:\s+class)?|union)\s+(?:alignas\([^)]*\)\s*)?(\w+)")
SOLO_TIPO = re.compile(r"^[\w:\*&<>,\s]+$")  # tipo de retorno en su propia linea
GUARDA_INI = "#if !defined(NOTSA_PORT_ANDROID) // driver D3D9 (en Android, port/gles3)"
GUARDA_FIN = "#endif // driver D3D9"
GUARDA_ELSE = "#else // Android: lo aporta el driver GLES3 (port/gles3)"
PALABRAS_CLAVE = {"static", "inline", "constexpr", "const", "extern", "using", "typedef", "auto", "void", "int", "float",
                  "return", "sizeof", "struct", "class", "enum", "namespace", "if", "for", "while"}


def sin_comentarios(texto: str) -> str:
    texto = re.sub(r"/\*.*?\*/", " ", texto, flags=re.S)
    texto = re.sub(r"//[^\n]*", "", texto)
    texto = re.sub(r'"(?:\\.|[^"\\])*"', '""', texto)
    return texto


def fin_de(t: str) -> str:
    return sin_comentarios(t).rstrip()


def prototipo(lineas, ini, fin):
    """Cabecera de una funcion libre como declaracion, o None si no se puede/debe declarar."""
    cab = []
    for k in range(ini, fin + 1):
        cab.append(fin_de(lineas[k]))
        if cab[-1].endswith("{"):
            break
    texto = " ".join(c.strip() for c in cab).rstrip("{").strip()
    if not texto or texto.startswith(("template", "static ", "inline ", "constexpr ")) or D3D.search(texto):
        return None
    if re.search(r"SSE|Sse|3DNow", texto):  # variantes por CPU x86: en ARM64 se usan las genericas
        return None
    return texto + ";"


def nombre_decl(codigo: str):
    """Nombre declarado por una declaracion de nivel superior (constante, variable, alias), si se reconoce."""
    c = codigo.strip()
    if c.startswith(("static_assert", "NOTSA_", "RH_", "#")):
        return None
    m = re.match(r"using\s+(\w+)\s*=", c)
    if m:
        return m.group(1)
    m = re.search(r"(?<![\w.>:])([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*(?:=|;|\{)", c)
    if m and m.group(1) not in PALABRAS_CLAVE:
        return m.group(1)
    return None


def elementos(lineas):
    """Devuelve (ini, fin, tipo, nombre) con fin inclusivo."""
    i, n = 0, len(lineas)
    while i < n:
        l = lineas[i]
        if l.startswith("/*"):  # bloque de comentario: no es codigo
            while i < n and "*/" not in lineas[i]:
                i += 1
            i += 1
            continue
        cab = fin_de(l)
        prefijo = (l.startswith("template") and not cab.endswith(";")) or (
            cab and SOLO_TIPO.match(cab) and not TIPO.match(cab) and not cab.startswith(("namespace", "}"))
            and i + 1 < n and FUNC.match(lineas[i + 1]))
        if prefijo:
            # cabecera de plantilla o tipo de retorno en su propia linea: va con el elemento siguiente
            siguiente = next(elementos(lineas[i + 1:]), None)
            if siguiente and siguiente[0] == 0:
                _, fin, tipo, nombre = siguiente
                yield i, i + 1 + fin, tipo, nombre
                i = i + 2 + fin
                continue
        if l and not l[0].isspace() and not l.startswith(("//", "#", "}")):
            m = FUNC.match(l)
            if m and "{" in cab and cab.endswith("}"):  # funcion de una sola linea
                yield i, i, "func", m.group(1)
                i += 1
                continue
            abre =cab.endswith("{") or (i + 1 < n and lineas[i + 1].strip() == "{")
            # cabecera de funcion repartida en varias lineas: buscar la llave
            if m and not abre and not cab.endswith(";"):
                k = i
                while k + 1 < n and not fin_de(lineas[k]).endswith(("{", ";")) and lineas[k + 1][:1].isspace():
                    k += 1
                abre = fin_de(lineas[k]).endswith("{") or (k + 1 < n and lineas[k + 1].strip() == "{")
            if (m and abre) or TIPO.match(cab):
                j = i + 1
                while j < n and not lineas[j].startswith("}"):
                    j += 1
                if m:
                    nombre = m.group(1)
                else:
                    mt = NOMBRE_TIPO.match(cab)
                    nombre = mt.group(1) if mt else "?"
                yield i, j, "func" if m else "tipo", nombre
                i = j + 1
                continue
            # declaracion: hasta el ';' de nivel superior
            j = i
            while j < n and not fin_de(lineas[j]).endswith((";", "{", "}")) and j + 1 < n and lineas[j + 1][:1].isspace():
                j += 1
            yield i, j, "decl", ""
            i = j + 1
            continue
        if INCLUDES_D3D.match(l):
            yield i, i, "include", l
        i += 1


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("archivo")
    a.add_argument("--aplicar", action="store_true")
    args = a.parse_args()
    ruta = RAIZ / args.archivo
    texto = ruta.read_text(encoding="utf-8")
    if GUARDA_INI in texto:
        print("ya separado; nada que hacer")
        return 0
    lineas = texto.split("\n")

    anonimo = [False] * len(lineas)
    dentro_anon = False
    for k, l in enumerate(lineas):
        if l.startswith("namespace {"):
            dentro_anon = True
        elif dentro_anon and l.startswith("}"):
            dentro_anon = False
        anonimo[k] = dentro_anon

    elems = list(elementos(lineas))
    codigos = [sin_comentarios("\n".join(lineas[ini:fin + 1])) for ini, fin, _, _ in elems]
    protegido = [False] * len(elems)
    perdidos = set()     # nombres que dejan de existir en Android (tipos, constantes, funciones internas)
    prototipos = {}      # linea final del elemento -> declaracion para la rama de Android
    while True:
        extra = re.compile(r"\b(" + "|".join(sorted(map(re.escape, perdidos))) + r")\b") if perdidos else None
        nuevos = 0
        for e, (ini, fin, tipo, nombre) in enumerate(elems):
            if protegido[e] or tipo in ("include",) or (tipo == "func" and "InjectHooks" in nombre):
                continue
            propios = codigos[e]
            if not (D3D.search(propios) or (extra and extra.search(propios))):
                continue
            protegido[e] = True
            nuevos += 1
            if tipo == "tipo":
                perdidos.add(nombre)
            elif tipo == "decl":
                n = nombre_decl(propios)
                if n:
                    perdidos.add(n)
            elif tipo == "func" and "::" not in nombre:
                decl = None if anonimo[ini] else prototipo(lineas, ini, fin)
                if decl:
                    prototipos[fin] = decl
                else:
                    perdidos.add(nombre)
        if not nuevos:
            break

    proteger = [False] * len(lineas)
    resumen = {"func": 0, "tipo": 0, "decl": 0, "include": 0, "lineas_inject": 0}
    extra = re.compile(r"\b(" + "|".join(sorted(map(re.escape, perdidos))) + r")\b") if perdidos else None
    plataforma_incluida = False
    for e, (ini, fin, tipo, nombre) in enumerate(elems):
        if tipo == "include":
            proteger[ini] = True
            resumen["include"] += 1
            if re.search(r"[<\"/]intrin\.h", nombre):  # __movs*/__stos* siguen haciendo falta: version portable
                prototipos[fin] = '#include "port/intrin_compat.h"'
            elif "RenderWare/D3D9" in nombre and not plataforma_incluida:
                prototipos[fin] = '#include "port/gles3/RwPlataforma.h"'  # API de plataforma RwD3D9* sobre GLES3
                plataforma_incluida = True
        elif tipo == "func" and "InjectHooks" in nombre:
            for k in range(ini + 1, fin):
                linea = sin_comentarios(lineas[k])
                if D3D.search(linea) or (extra and extra.search(linea)):
                    proteger[k] = True
                    resumen["lineas_inject"] += 1
            if any(proteger[k] and re.search(r"RH_Scoped(Class|Namespace|NamespaceName)\b", lineas[k]) for k in range(ini + 1, fin)):
                # sin la clase o el espacio de nombres, el resto de registros no compila: fuera todo el cuerpo
                for k in range(ini + 1, fin):
                    resumen["lineas_inject"] += not proteger[k]
                    proteger[k] = True
        elif protegido[e]:
            for k in range(ini, fin + 1):
                proteger[k] = True
            resumen[tipo] += 1

    # comentarios y lineas en blanco entre dos tramos protegidos se unen al bloque
    k = 0
    while k < len(lineas):
        if not proteger[k]:
            j = k
            while j < len(lineas) and not proteger[j] and (lineas[j].strip() == "" or lineas[j].lstrip().startswith("//")):
                j += 1
            if k > 0 and proteger[k - 1] and j < len(lineas) and proteger[j] and j > k:
                for t in range(k, j):
                    proteger[t] = True
            k = max(j, k + 1)
        else:
            k += 1

    salida, dentro, pendientes = [], False, []

    def cerrar():
        if pendientes:
            salida.append(GUARDA_ELSE)
            salida.extend(pendientes)
            pendientes.clear()
        salida.append(GUARDA_FIN)

    for k, l in enumerate(lineas):
        if proteger[k] and not dentro:
            salida.append(GUARDA_INI)
            dentro = True
        elif not proteger[k] and dentro:
            cerrar()
            dentro = False
        salida.append(l)
        if k in prototipos:
            pendientes.append(prototipos[k])
    if dentro:
        cerrar()
    bloques = sum(1 for l in salida if l == GUARDA_INI)
    print(f"{args.archivo}: {resumen['func']} funciones, {resumen['tipo']} tipos, {resumen['decl']} declaraciones, "
          f"{resumen['include']} includes y {resumen['lineas_inject']} lineas de InjectHooks; {bloques} bloques; "
          f"{len([p for p in prototipos.values() if not p.startswith('#')])} declaraciones para el driver GLES3")
    if args.aplicar:
        ruta.write_text("\n".join(salida), encoding="utf-8", newline="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
