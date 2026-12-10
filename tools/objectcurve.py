"""The one curve every object fades by (OPEN_ISSUES 398): the steps off at light 0 .. PS1_BASE nearest
what the PlayStation draws over the texels of the levels' object textures, each weighted alike (the
room textures' rule before 2026-12-09, planepack.rebase_curve_channels). Remix colours.

usage: python tools/objectcurve.py <DATA dir> <PSXDATA dir> [LEVEL ...]
"""
import os
import struct
import sys

os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import trpsx  # noqa: E402
import trsat  # noqa: E402

LEVELS = ["LEVEL1", "LEVEL2", "LEVEL3A", "LEVEL3B", "LEVEL4", "LEVEL5", "LEVEL6", "LEVEL7A", "LEVEL7B", "LEVEL8A",
          "LEVEL8B", "LEVEL8C", "LEVEL10A", "LEVEL10B", "LEVEL10C"]


def channels(lvl):
    """The object textures' channels by value, 0 .. 31, each texture weighted alike."""
    total = np.zeros(32)
    data = lvl.object_tex_data
    for t in lvl.object_textures:
        if t["tile"] == 1:
            continue
        pix, lut, n = t["tile"] * 8, ((t["clut"] + t["tile"]) & 0xFFFF) * 8, t["w"] * t["h"] // 2
        if pix + n > len(data) or lut + 32 > len(data) or not n:
            continue
        cols = struct.unpack_from(">16H", data, lut)
        b = np.frombuffer(data[pix:pix + n], np.uint8)
        use = np.bincount(np.concatenate([b >> 4, b & 15]), minlength=16).astype(float)
        use[[i for i, c in enumerate(cols) if not c & 0x8000]] = 0
        if use.sum():
            for i, c in enumerate(cols):
                for s in (0, 5, 10):
                    total[(c >> s) & 31] += use[i] / use.sum()
    return total


def main():
    data_dir, psx_dir = sys.argv[1:3]
    total = np.zeros(32)
    for name in sys.argv[3:] or LEVELS:
        lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        pack_level.ps1_objects(lvl, psx)
        one = channels(lvl)
        total += one
        print(name, planepack.rebase_curve_channels(one), flush=True)
    print("all", planepack.rebase_curve_channels(total))


if __name__ == "__main__":
    main()
