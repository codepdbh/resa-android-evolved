import bisect
import pathlib
import re

SRC = pathlib.Path("engine/resa/source")
tabla = []
for m in re.finditer(r"\{0x([0-9A-Fa-f]+)u, (\d+)u, (\d+)u, (\d+)u\}", (SRC / "port/GuestDataTabla.inl").read_text()):
    tabla.append((int(m.group(1), 16), int(m.group(2)), int(m.group(3)), int(m.group(4))))
tabla.sort()
inicios = [t[0] for t in tabla]

RX = re.compile(r"Static(?:Ref|Ptr)<([^>]*)>\((0x[0-9A-Fa-f]+)u? *\+")
for p in sorted(SRC.rglob("*.cpp")):
    if "/port/" in p.as_posix():
        continue
    for n, ln in enumerate(p.read_text(encoding="utf-8-sig", errors="replace").split("\n"), 1):
        for m in RX.finditer(ln):
            a = int(m.group(2), 16)
            i = bisect.bisect_right(inicios, a) - 1
            reg = tabla[i] if i >= 0 and tabla[i][0] <= a < tabla[i][0] + tabla[i][1] else None
            if reg is None:
                estado = "SIN REGION"
            else:
                flags = reg[2]
                estado = ("LAYOUT" if flags & 32 else "igual") + f" region 0x{reg[0]:X} x86={reg[1]} host={reg[3]}"
            print(f"{estado:50s} {p.relative_to(SRC).as_posix()}:{n} {m.group(1)} @0x{a:X}")
