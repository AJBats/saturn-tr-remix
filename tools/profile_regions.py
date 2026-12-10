"""Writes the bench page's named parts (debug.cpp gProfileRegions) into a
linked HW_BENCH_AT program, so the profile sums its samples in each part as
well as by 64-byte block.

usage: profile_regions.py ELF [PART=WHAT[,WHAT...] ...]

Each WHAT is a function, by its name as nm -C prints it without the
arguments (rebaseDeep, render::shadeLeft; ?NAME if the build may lack it), or label:NAME for the code
between the labels NAME_s and NAME_e (several pairs, as a macro makes,
NAME_s12 with NAME_e12). A sample counts in the first part it falls in, so
put parts inside a function before the function. Without parts, the
character shading's (issue 398).

Only the table's bytes change: the code sits where it would without them.
"""
import os
import re
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NM = os.path.join(ROOT, "toolchain", "gcc-14.2.0", "sh2eb-elf", "bin", "sh2eb-elf-nm")
MAGIC = 0x50524F46
REGIONS = 9                     # debug.cpp PROFILE_REGIONS
RANGES = 40                     # PROFILE_RANGES
NAME = 8

DEFAULT = [
    "shade=label:prof_shade",
    "deepcall=label:prof_deep",
    "rebase=rebaseDeep,rebaseDeepSteps",
    "darken=render::darkenedCopy,shadeTableMiss",
    "left=render::shadeLeft",
    "onecopy=label:prof_copy",
    "meshrest=facesMeshAsm,facesDeep",
    "hinted=render::facesMeshHinted",
    "rooms=facesRoomAsm,facesRoomNear",
]


def symbols(elf, nm):
    out = subprocess.run([nm, "-n", "-S", "-C", elf], capture_output=True, text=True, check=True).stdout
    syms = []
    for line in out.splitlines():
        parts = line.split(" ", 3)
        if len(parts) == 4:
            addr, size, kind, name = int(parts[0], 16), int(parts[1], 16), parts[2], parts[3]
        elif len(parts) == 3:
            addr, size, kind, name = int(parts[0], 16), None, parts[1], parts[2]
        else:
            continue
        syms.append((addr, size, kind, name))
    return syms


def ranges_of(what, syms):
    code = [s for s in syms if s[2] in "TtWw"]
    if what.startswith("label:"):
        base = what[6:]
        starts = {m.group(1): a for a, _, _, n in code if (m := re.fullmatch(re.escape(base) + r"_s(\d*)", n))}
        ends = {m.group(1): a for a, _, _, n in code if (m := re.fullmatch(re.escape(base) + r"_e(\d*)", n))}
        if not starts or set(starts) != set(ends):
            sys.exit(f"profile_regions: labels {base}_s/_e unpaired")
        return [(starts[k], ends[k]) for k in sorted(starts, key=lambda k: starts[k])]
    optional = what.startswith("?")
    what = what.lstrip("?")
    hits = [s for s in code if s[3] == what or s[3].startswith(what + "(")]
    if not hits and optional:
        return []
    if not hits:
        sys.exit(f"profile_regions: no function {what}")
    out = []
    for addr, size, _, name in hits:
        if not size:
            # an assembly function: up to the next function, its labels left out
            later = [a for a, _, _, n in code if a > addr and not n.startswith("prof_")]
            size = min(later) - addr
        out.append((addr, addr + size))
    return out


def patch(elf, addr, data):
    with open(elf, "r+b") as f:
        head = f.read(52)
        if head[:4] != b"\x7fELF" or head[4] != 1 or head[5] != 2:
            sys.exit("profile_regions: not a 32-bit big-endian ELF")
        shoff, = struct.unpack_from(">I", head, 32)
        shentsize, shnum = struct.unpack_from(">HH", head, 46)
        for i in range(shnum):
            f.seek(shoff + i * shentsize)
            _, kind, _, sh_addr, sh_offset, sh_size = struct.unpack(">IIIIII", f.read(24))
            if kind == 1 and sh_addr <= addr and addr + len(data) <= sh_addr + sh_size:
                f.seek(sh_offset + addr - sh_addr)
                if struct.unpack(">I", f.read(4))[0] != MAGIC:
                    sys.exit("profile_regions: the table's mark is missing")
                f.seek(sh_offset + addr - sh_addr)
                f.write(data)
                return
    sys.exit("profile_regions: the table is in no loaded section")


def main():
    elf = sys.argv[1]
    nm = os.environ.get("NM", NM)
    specs = sys.argv[2:] or DEFAULT
    syms = symbols(elf, nm)
    table = [a for a, _, _, n in syms if n == "gProfileRegions"]
    if not table:
        return                  # a build without the bench page
    if len(specs) > REGIONS:
        sys.exit(f"profile_regions: {REGIONS} parts at most")

    names, ranges = [], []
    for region, spec in enumerate(specs):
        name, whats = spec.split("=", 1)
        names.append(name[:NAME].encode().ljust(NAME, b"\0"))
        for what in whats.split(","):
            ranges += [(s, e, region) for s, e in ranges_of(what, syms)]
    if len(ranges) > RANGES:
        sys.exit(f"profile_regions: {len(ranges)} ranges, {RANGES} at most")

    data = struct.pack(">I", MAGIC) + b"".join(names).ljust(REGIONS * NAME, b"\0")
    for s, e, r in ranges:
        data += struct.pack(">III", s, e, r)
    data = data.ljust(4 + REGIONS * NAME + RANGES * 12, b"\0")
    patch(elf, table[0], data)
    for region, spec in enumerate(specs):
        mine = [(s, e) for s, e, r in ranges if r == region]
        print(f"profile part {spec.split('=')[0]:9s} {len(mine):2d} ranges, {sum(e - s for s, e in mine):6d} bytes")


if __name__ == "__main__":
    main()
