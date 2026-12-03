#!/usr/bin/env python3
"""Read-only audit of a GTA San Andreas PC install.

Usage: python scripts/audit_game.py "<game dir>" [--json out.json]

Never writes inside the game directory. Parses the PE header of gta_sa.exe
with the standard library only (no pefile dependency).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

KNOWN_EXES = {
    # Only sizes stated by upstream documentation. Size alone never proves identity.
    5189632: "1.0 US Compact (gta-reversed README reference)",
}

MACHINES = {0x14C: "i386", 0x8664: "x86_64", 0xAA64: "arm64"}
SECTION_FLAGS = {0x20: "CODE", 0x40: "IDATA", 0x80: "UDATA",
                 0x20000000: "X", 0x40000000: "R", 0x80000000: "W"}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def find_ci(root: Path, name: str) -> Path | None:
    for c in root.iterdir():
        if c.name.lower() == name.lower():
            return c
    return None


def rva_to_off(rva: int, sections: list[dict]) -> int | None:
    for s in sections:
        if s["va"] <= rva < s["va"] + max(s["vsize"], s["rawsize"]):
            return rva - s["va"] + s["rawptr"]
    return None


def cstr(data: bytes, off: int) -> str:
    end = data.index(b"\0", off)
    return data[off:end].decode("latin-1")


def parse_pe(path: Path) -> dict:
    data = path.read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("not an MZ file")
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("no PE signature")
    machine, nsec, timestamp, _, _, optsize, chars = struct.unpack_from("<HHIIIHH", data, pe + 4)
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic != 0x10B:
        raise ValueError(f"unexpected optional header magic {magic:#x}")
    (linker_major, linker_minor) = struct.unpack_from("<BB", data, opt + 2)
    entry = struct.unpack_from("<I", data, opt + 16)[0]
    image_base = struct.unpack_from("<I", data, opt + 28)[0]
    image_size = struct.unpack_from("<I", data, opt + 56)[0]
    subsystem = struct.unpack_from("<H", data, opt + 68)[0]
    dll_chars = struct.unpack_from("<H", data, opt + 70)[0]
    ndirs = struct.unpack_from("<I", data, opt + 92)[0]
    dirs = [struct.unpack_from("<II", data, opt + 96 + 8 * i) for i in range(ndirs)]

    sections = []
    sh = opt + optsize
    for i in range(nsec):
        name, vsize, va, rawsize, rawptr = struct.unpack_from("<8sIIII", data, sh + 40 * i)
        flags = struct.unpack_from("<I", data, sh + 40 * i + 36)[0]
        raw = data[rawptr:rawptr + rawsize]
        sections.append({
            "name": name.rstrip(b"\0").decode("latin-1"),
            "va": va, "vsize": vsize, "rawptr": rawptr, "rawsize": rawsize,
            "flags": "|".join(v for k, v in SECTION_FLAGS.items() if flags & k),
            "entropy": round(entropy(raw), 3),
        })

    imports: dict[str, list[str]] = {}
    imp_rva = dirs[1][0] if ndirs > 1 else 0
    if imp_rva:
        off = rva_to_off(imp_rva, sections)
        while off is not None:
            oft, _, _, name_rva, ft = struct.unpack_from("<IIIII", data, off)
            if not name_rva:
                break
            dll = cstr(data, rva_to_off(name_rva, sections)).lower()
            funcs = []
            thunk = rva_to_off(oft or ft, sections)
            while thunk is not None:
                v = struct.unpack_from("<I", data, thunk)[0]
                if not v:
                    break
                if v & 0x80000000:
                    funcs.append(f"#{v & 0xFFFF}")
                else:
                    o = rva_to_off(v, sections)
                    funcs.append(cstr(data, o + 2) if o is not None else f"?{v:#x}")
                thunk += 4
            imports[dll] = funcs
            off += 20

    entry_section = next((s["name"] for s in sections
                          if s["va"] <= entry < s["va"] + max(s["vsize"], s["rawsize"])), None)
    return {
        "machine": MACHINES.get(machine, hex(machine)),
        "timestamp": timestamp,
        "characteristics": hex(chars),
        "relocs_stripped": bool(chars & 0x1),
        "linker": f"{linker_major}.{linker_minor}",
        "entry_rva": hex(entry),
        "entry_va": hex(image_base + entry),
        "entry_section": entry_section,
        "image_base": hex(image_base),
        "image_size": image_size,
        "subsystem": subsystem,
        "dll_characteristics": hex(dll_chars),
        "reloc_dir": {"rva": hex(dirs[5][0]), "size": dirs[5][1]} if ndirs > 5 else None,
        "resource_dir": {"rva": hex(dirs[2][0]), "size": dirs[2][1]} if ndirs > 2 else None,
        "export_dir": {"rva": hex(dirs[0][0]), "size": dirs[0][1]},
        "sections": sections,
        "imports": imports,
    }


def entropy(b: bytes) -> float:
    if not b:
        return 0.0
    import math
    counts = [0] * 256
    for x in b:
        counts[x] += 1
    n = len(b)
    return -sum(c / n * math.log2(c / n) for c in counts if c)


def inventory(root: Path) -> dict:
    out = {}
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        files = [f for f in sub.rglob("*") if f.is_file()]
        out[sub.name] = {"files": len(files), "bytes": sum(f.stat().st_size for f in files)}
    return out


KEY_FILES = [
    "data/script/main.scm", "data/script/script.img", "models/gta3.img", "models/gta_int.img",
    "models/player.img", "models/gta3.img", "data/gta.dat", "data/default.ide", "data/handling.cfg",
    "data/timecyc.dat", "anim/ped.ifp", "anim/anim.img", "text/american.gxt", "audio/config/bankslot.dat",
    "models/coll/peds.col", "models/fonts.txd", "models/hud.txd",
]


def resolve_ci(root: Path, rel: str) -> Path | None:
    cur = root
    for part in rel.split("/"):
        nxt = find_ci(cur, part) if cur.is_dir() else None
        if nxt is None:
            return None
        cur = nxt
    return cur


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("game_dir")
    ap.add_argument("--json")
    ap.add_argument("--hash-key-files", action="store_true")
    a = ap.parse_args()
    root = Path(a.game_dir)
    exe = find_ci(root, "gta_sa.exe")
    if exe is None:
        print("gta_sa.exe not found", file=sys.stderr)
        return 1
    size = exe.stat().st_size
    report = {
        "exe": {"name": exe.name, "size": size, "sha256": sha256(exe),
                "known_size_match": KNOWN_EXES.get(size, "unknown"),
                "gta_reversed_compact": size == 5189632},
        "pe": parse_pe(exe),
        "dlls_present": sorted(p.name for p in root.iterdir() if p.suffix.lower() == ".dll"),
        "inventory": inventory(root),
        "key_files": {},
    }
    for rel in KEY_FILES:
        p = resolve_ci(root, rel)
        entry = {"present": p is not None}
        if p is not None:
            entry["size"] = p.stat().st_size
            if a.hash_key_files and p.stat().st_size < 512 * 1024 * 1024:
                entry["sha256"] = sha256(p)
        report["key_files"][rel] = entry
    text = json.dumps(report, indent=2)
    if a.json:
        Path(a.json).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
