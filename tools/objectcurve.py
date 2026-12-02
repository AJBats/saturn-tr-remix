"""The one curve every object fades by (OPEN_ISSUES 398): the steps off at light 0 .. PS1_BASE whose
mean brightness is nearest the PlayStation's multiply over the levels' object textures, each weighted
alike (least squares, never lighter as the light falls). Remix colours.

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
WEIGHTS = np.array([77, 150, 29]) / 256


def lumas(lvl):
    """A row a texture: its mean brightness with 0 .. 31 steps off."""
    rows = []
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
            rgb = np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in cols])
            rows.append([(use / use.sum()) @ (np.maximum(rgb - d, 0) @ WEIGHTS) for d in range(32)])
    return np.array(rows)


def fit(rows):
    base = planepack.PS1_BASE
    out = [0] * (base + 1)
    for light in range(base - 1, -1, -1):
        err = ((rows - rows[:, :1] * light / base) ** 2).sum(0)
        err[:out[light + 1]] = np.inf
        out[light] = int(err.argmin())
    return out


def main():
    data_dir, psx_dir = sys.argv[1:3]
    parts = []
    for name in sys.argv[3:] or LEVELS:
        lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        pack_level.ps1_objects(lvl, psx)
        parts.append(lumas(lvl))
        print(name, len(parts[-1]), "textures", fit(parts[-1]), flush=True)
    print("all", fit(np.concatenate(parts)), "brightest mean", round(float(np.concatenate(parts)[:, 0].max()), 1))


if __name__ == "__main__":
    main()
