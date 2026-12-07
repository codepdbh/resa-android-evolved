#!/usr/bin/env python3
"""Lee la salida de clang -Xclang -fdump-record-layouts(-complete) y resuelve desplazamientos a rutas de campos.

Uso como modulo:
    lay = Layouts.desde_texto(texto)
    lay.resolver("CVehicle", 0x48C, 4)  -> Resolucion(ruta="m_pEntityWeAreOn", tipo="CEntity *", ...)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

RX_CAB = re.compile(r"^\s*(\d+)(?::(\d+)-(\d+))? \|( *)(.*)$")
RX_TAM = re.compile(r"\[sizeof=(\d+), (?:dsize=\d+, )?align=(\d+)")


def nombre_tipo(t: str) -> str:
    t = t.strip()
    t = re.sub(r"^(?:class|struct|union|enum)\s+", "", t)
    t = re.sub(r"\b(?:class|struct|union|enum)\s+", "", t)
    t = t.replace("(anonymous namespace)::", "")
    return t.strip()


@dataclass
class Entrada:
    offset: int
    prof: int
    tipo: str          # tal como lo escribe clang (sin class/struct)
    nombre: str | None  # None para bases y punteros de vtable
    es_base: bool
    bits: tuple[int, int] | None
    hijos: list["Entrada"] = field(default_factory=list)
    padre: "Entrada | None" = None

    def ruta(self) -> str:
        partes = []
        e = self
        while e is not None and e.padre is not None:
            if e.nombre:
                partes.append(e.nombre)
            e = e.padre
        return ".".join(reversed(partes))


@dataclass
class Registro:
    nombre: str
    tam: int
    alin: int
    raiz: Entrada


@dataclass
class Resolucion:
    ruta: str
    tipo: str
    extension: int
    exacta: bool  # el acceso empieza justo en el campo y cabe en el
    delta: int = 0        # bytes a sumar a la posicion de 'ruta'
    tras: bool = False    # la posicion es el FINAL de 'ruta' (miembro anterior a un bloque de bits sin nombre)


class _Registros(dict):
    """Registros por nombre. `CPool<A, A>` (la sonda escribe el argumento por defecto) es el `CPool<A>` del volcado."""

    def get(self, k, d=None):
        r = super().get(k)
        if r is None and isinstance(k, str):
            m = re.match(r"^(\w+)<(.+), \2>$", k)
            if m:
                r = super().get(f"{m.group(1)}<{m.group(2)}>")
        return d if r is None else r


class Layouts:
    def __init__(self) -> None:
        self.regs: dict[str, Registro] = _Registros()

    @classmethod
    def desde_texto(cls, texto: str) -> "Layouts":
        lay = cls()
        lay.anadir_texto(texto)
        return lay

    def anadir_texto(self, texto: str) -> None:
        for bloque in texto.split("*** Dumping AST Record Layout")[1:]:
            lineas = bloque.strip("\n").splitlines()
            entradas: list[Entrada] = []
            tam = alin = None
            for ln in lineas:
                m = RX_TAM.search(ln)
                if m:
                    tam, alin = int(m.group(1)), int(m.group(2))
                    break
                m = RX_CAB.match(ln)
                if not m:
                    continue
                off = int(m.group(1))
                bits = (int(m.group(2)), int(m.group(3))) if m.group(2) else None
                prof = len(m.group(4)) // 2
                cuerpo = m.group(5).strip()
                es_base = cuerpo.endswith("(base)") or cuerpo.endswith("(primary base)") or cuerpo.endswith("(virtual base)")
                if cuerpo.startswith("("):  # puntero de vtable
                    entradas.append(Entrada(off, prof, "vptr", None, False, None))
                    continue
                if es_base:
                    t = re.sub(r"\s*\((?:primary |virtual )?base\)$", "", cuerpo)
                    entradas.append(Entrada(off, prof, nombre_tipo(t), None, True, bits))
                    continue
                if "(anonymous" in cuerpo or "(unnamed" in cuerpo:
                    # struct/union anonimo: contenedor sin nombre (sus miembros se nombran directamente)
                    entradas.append(Entrada(off, prof, nombre_tipo(cuerpo), "", False, None))
                    continue
                if prof == 0:
                    # la raiz es solo el tipo (una plantilla termina en '>', no en un identificador)
                    entradas.append(Entrada(off, 0, nombre_tipo(cuerpo), None, False, None))
                    continue
                # "TIPO NOMBRE" (el nombre es el ultimo identificador; los arrays llevan [N] en el tipo)
                mm = re.match(r"^(.*?)\s*(\w+)$", cuerpo)
                if not mm:
                    continue
                t, n = mm.group(1), mm.group(2)
                entradas.append(Entrada(off, prof, nombre_tipo(t), n, False, bits))
            if not entradas or tam is None:
                continue
            raiz = entradas[0]
            pila = [raiz]
            for e in entradas[1:]:
                while pila and pila[-1].prof >= e.prof:
                    pila.pop()
                if not pila:
                    break
                e.padre = pila[-1]
                pila[-1].hijos.append(e)
                pila.append(e)
            self.regs.setdefault(raiz.tipo, Registro(raiz.tipo, tam, alin or 1, raiz))

    # extension (bytes) de una entrada: tamano del registro si se conoce; si no, hasta la siguiente entrada que no sea
    # descendiente; los arrays, N * elemento
    def extension(self, e: Entrada, fin_padre: int) -> int:
        arr = re.match(r"^(.*?)\s*\[(\d+)\]$", e.tipo)
        if arr:
            el = self.tam_tipo(arr.group(1))
            if el:
                return el * int(arr.group(2))
        t = self.tam_tipo(e.tipo)
        if t:
            return t
        return max(0, fin_padre - e.offset)

    def tam_tipo(self, t: str) -> int | None:
        t = nombre_tipo(t)
        if t.endswith("*"):
            return 4
        prim = {"_Bool": 1, "bool": 1, "char": 1, "signed char": 1, "unsigned char": 1, "int8": 1, "uint8": 1, "int8_t": 1,
                "uint8_t": 1, "short": 2, "unsigned short": 2, "int16": 2, "uint16": 2, "int": 4, "unsigned int": 4,
                "long": 4, "unsigned long": 4, "float": 4, "int32": 4, "uint32": 4, "RwReal": 4, "RwInt32": 4,
                "RwUInt32": 4, "RwBool": 4, "double": 8, "long long": 8, "unsigned long long": 8, "int64": 8,
                "uint64": 8, "RwInt16": 2, "RwUInt16": 2, "RwInt8": 1, "RwUInt8": 1, "RwChar": 1, "size_t": 4}
        if t in prim:
            return prim[t]
        r = self.regs.get(t)
        return r.tam if r else None

    def _hermanos_fin(self, e: Entrada, fin_padre: int) -> int:
        if e.padre is None:
            return fin_padre
        sig = [h.offset for h in e.padre.hijos if h.offset > e.offset]
        return min(sig) if sig else fin_padre

    def _resolver_bits(self, cont: Entrada, offset: int, tam: int | None, prefijo: str) -> Resolucion | None:
        """Acceso a los bytes de un bloque de campos de bits: posicion del contenedor + delta. Si el contenedor no tiene
        nombre, se ancla al final del miembro anterior (no hay relleno: los bloques de bits son de alineacion 1-4 y sin
        punteros, asi que la distancia es la misma en x86 y ARM64)."""
        while cont.nombre == "" and cont.padre is not None and cont.padre.nombre == "" and cont.padre.padre is not None                 and cont.padre.offset == cont.offset:
            cont = cont.padre  # struct anonimo dentro de union anonima: anclar el contenedor exterior
        if cont.padre is None:
            return None
        def unir(r: str) -> str:
            return (prefijo + ("." if prefijo and r else "") + r) if r or prefijo else ""
        if cont.nombre:
            return Resolucion(unir(cont.ruta()), cont.tipo, 0, False, offset - cont.offset)
        if cont.offset == 0 and cont.padre.padre is None:
            return Resolucion(unir(""), cont.tipo, 0, False, offset)  # al principio del registro
        ant = [h for h in cont.padre.hijos if h.offset < cont.offset and h.bits is None and (h.nombre or h.es_base)]
        if not ant:
            return None
        a = max(ant, key=lambda h: h.offset)
        if not a.nombre:
            return None
        ext = self.extension(a, cont.offset)
        if a.offset + ext != cont.offset:
            return None  # hay relleno entre medias: no se puede anclar con seguridad
        return Resolucion(unir(a.ruta()), a.tipo, ext, False, offset - cont.offset, True)

    def resolver(self, tipo: str, offset: int, tam_acceso: int | None) -> Resolucion | None:
        reg = self.regs.get(nombre_tipo(tipo))
        if reg is None:
            return None
        return self._resolver_en(reg.raiz, 0, reg.tam, offset, tam_acceso, "")

    def _resolver_en(self, nodo: Entrada, base: int, fin: int, offset: int, tam: int | None, prefijo: str) -> Resolucion | None:
        # bajar por la cadena de entradas que contienen el desplazamiento
        mejor: Resolucion | None = None
        actual = nodo
        fin_actual = fin
        while True:
            cand = None
            candidatos = []
            for h in actual.hijos:
                if h.nombre is None and not h.es_base:
                    continue  # vptr
                ext = self.extension(h, self._hermanos_fin(h, fin_actual) if h.padre else fin_actual)
                if h.offset <= offset < h.offset + max(ext, 1):
                    candidatos.append((h, ext))
            if candidatos:
                # en una union, preferir un miembro con nombre que no sea de bits y en el que quepa el acceso
                def clave(c):
                    h, ext = c
                    cabe = tam is None or (h.offset <= offset and offset + tam <= h.offset + ext)
                    return (not cabe, h.bits is not None, h.nombre == "", h.offset != offset)
                cand = min(candidatos, key=clave)
            if cand is None:
                break
            h, ext = cand
            if h.bits is not None:
                return self._resolver_bits(actual, offset, tam, prefijo)
            ruta_h = h.ruta()
            ruta = (prefijo + ("." if prefijo and ruta_h else "") + ruta_h) if ruta_h or prefijo else ""
            if h.offset == offset and h.nombre and (tam is None or ext >= tam):
                mejor = Resolucion(ruta, h.tipo, ext, tam is None or ext >= tam)
                if tam is not None and ext == tam:
                    # coincide exactamente: si un hijo tambien empieza aqui con el mismo tamano, seguir bajando
                    pass
            arr = re.match(r"^(.*?)\s*\[(\d+)\]$", h.tipo)
            if arr and h.nombre:
                el_t = arr.group(1)
                el = self.tam_tipo(el_t)
                if el:
                    idx, dentro = divmod(offset - h.offset, el)
                    ruta_el = f"{ruta}[{idx}]"
                    if dentro == 0 and (tam is None or el >= tam):
                        mejor = Resolucion(ruta_el, el_t, el, True)
                    reg = self.regs.get(nombre_tipo(el_t))
                    if reg and (dentro or (tam is not None and tam < el)):
                        sub = self._resolver_en(reg.raiz, 0, reg.tam, dentro, tam, ruta_el)
                        if sub:
                            return sub
                    return mejor if (mejor and mejor.ruta.startswith(ruta_el)) else (mejor if dentro == 0 else None)
            if not h.hijos and offset > h.offset and not h.tipo.rstrip().endswith("*") and self.regs.get(nombre_tipo(h.tipo)) is None                     and h.nombre and (tam is None or offset + tam <= h.offset + ext):
                # byte(s) interiores de un escalar sin punteros (p. ej. un byte de un uint32 de flags): misma distancia
                return Resolucion(ruta, h.tipo, ext, False, offset - h.offset)
            if not h.hijos:
                # registro anidado expandido? (clang expande los miembros de tipo registro; si no, buscar por nombre)
                reg = self.regs.get(nombre_tipo(h.tipo))
                if reg and offset != h.offset or (reg and tam is not None and tam < ext):
                    sub = self._resolver_en(reg.raiz, 0, reg.tam, offset - h.offset, tam, ruta)
                    if sub:
                        return sub
                break
            actual, fin_actual = h, h.offset + ext
        return mejor


def _args_plantilla(t: str) -> list[str]:
    """'std::array<CVector, 4>' -> ['CVector', '4'] (separando solo por comas de primer nivel)."""
    i = t.find("<")
    if i < 0 or not t.endswith(">"):
        return []
    dentro, prof, actual, out = t[i + 1:-1], 0, "", []
    for c in dentro:
        if c in "<([":
            prof += 1
        elif c in ">)]":
            prof -= 1
        if c == "," and prof == 0:
            out.append(actual.strip())
            actual = ""
        else:
            actual += c
    out.append(actual.strip())
    return out


def _tipo_de(lay: Layouts, tipo: str, ruta: str) -> str | None:
    """Tipo del miembro 'a.b.c' (los indices [i] de arrays C dan el tipo del elemento)."""
    reg = lay.regs.get(nombre_tipo(tipo))
    if reg is None:
        return None
    if not ruta:
        return reg.nombre

    def buscar(e: Entrada, nombre: str) -> Entrada | None:
        for h in e.hijos:
            if h.nombre == nombre:
                return h
            if h.es_base or h.nombre == "":  # bases y structs/uniones anonimos (sus miembros se nombran directamente)
                r = buscar(h, nombre)
                if r:
                    return r
        return None

    e = reg.raiz
    t = reg.nombre
    for parte in ruta.split("."):
        m = re.match(r"^(\w+)((?:\[\d+\])*)$", parte)
        if not m:
            return None
        h = buscar(e, m.group(1))
        if h is None:
            return None
        t = h.tipo
        for _ in re.findall(r"\[\d+\]", m.group(2)):
            arr = re.match(r"^(.*?)\s*\[(\d+)\]$", t)
            if not arr:
                return None
            t = arr.group(1)
        e = h
        if m.group(2):
            sub = lay.regs.get(nombre_tipo(t))
            if sub:
                e = sub.raiz
    return nombre_tipo(t)


def expresion_offsetof(lay: Layouts, tipo: str, ruta: "str | Resolucion") -> str | None:
    """Expresion C++ portable del desplazamiento de 'ruta' en 'tipo'.

    Los elementos de std::array aparecen en el volcado como el miembro interno '_Elems' (STL de MSVC), que no existe en
    libc++: 'a._Elems[3].b' se convierte en offsetof(T, a) + 3 * sizeof(E) + offsetof(E, b).
    """
    tipo = nombre_tipo(tipo)
    if isinstance(ruta, Resolucion):
        r = ruta
        base = expresion_offsetof(lay, tipo, r.ruta)
        if base is None:
            return None
        if r.tras:
            miembro = re.sub(r"\._Elems\[(\d+)\]", r"[\1]", r.ruta)
            base += f" + sizeof(std::declval<{tipo}&>().{miembro})"
        if r.delta:
            base += f" + {r.delta:#x}"
        return base
    trozos = re.split(r"\._Elems\[(\d+)\]", ruta)
    cab = trozos[0]
    expr = [f"offsetof({tipo}, {cab})"] if cab else []
    actual = _tipo_de(lay, tipo, cab) if cab else tipo
    for k in range(1, len(trozos), 2):
        if actual is None:
            return None
        args = _args_plantilla(actual)
        if not actual.startswith("std::array<") or len(args) != 2:
            return None
        elem = args[0]
        expr.append(f"{trozos[k]} * sizeof({elem})")
        resto = trozos[k + 1].lstrip(".")
        if resto:
            expr.append(f"offsetof({elem}, {resto})")
            actual = _tipo_de(lay, elem, resto)
        else:
            actual = elem
    return " + ".join(expr) if expr else "0"
