"""The one curve every object fades by (OPEN_ISSUES 398): the steps off at light 0 .. PS1_BASE nearest
what the PlayStation draws over the texels of the levels' object textures, each weighted alike (the
room textures' rule before 2026-12-09, planepack.rebase_curve_channels). Remix colours.

--mean: instead the steps off whose mean brightness as the eye sees it (luma) is nearest the PlayStation's
at the middle of each of our light steps (an object's light is the shade >> 8, eight of the PlayStation's
steps of 255 - shade >> 5), light 0 .. 31 (past PS1_BASE negative: brighter; black at light 0), never lighter as the light falls.

usage: python tools/objectcurve.py <DATA dir> <PSXDATA dir> [--mean] [LEVEL ...]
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


def channels_rgb(lvl):
    """The object textures' red, green and blue channels by value, 0 .. 31, each texture weighted alike."""
    total = np.zeros((3, 32))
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
                for k, s in enumerate((0, 5, 10)):
                    total[k][(c >> s) & 31] += use[i] / use.sum()
    return total


def ps1_mid(v, light):
    """A channel of v (of 31) as the PlayStation draws it at the middle of our light step (its vertex colour
    8 x light + 4 of 128; our colours held at PS1_BASE x 8), the mean over its dither, in 1/16 steps."""
    lit = v * 8 * (8 * light + 4) // (8 * planepack.PS1_BASE)
    return sum(min(255, max(min(lit, 255) + d, 0)) >> 3 for d in planepack.PS1_DITHER)


def mean_curve(rgb):
    """The steps off at light 0 .. 31 (negative: brighter) whose mean luma is nearest the PlayStation's, never
    lighter as the light falls."""
    luma = planepack.LUMA
    base = planepack.PS1_BASE

    def off(light, choices):
        want = sum(y * rgb[k][v] * ps1_mid(v, light) for k, y in enumerate(luma) for v in range(32))
        return min(choices, key=lambda d: abs(
            sum(y * rgb[k][v] * min(max(v - d, 0), 31) * 16 for k, y in enumerate(luma) for v in range(32)) - want))

    curve = [0] * 32
    for light in range(base - 1, -1, -1):
        curve[light] = off(light, range(curve[light + 1], 32))
    for light in range(base + 1, 32):
        curve[light] = off(light, range(curve[light - 1], -16, -1))
    curve[0] = 31           # black, every colour, as the PlayStation's: the mean alone leaves the brightest showing
    return curve


def main():
    data_dir, psx_dir = sys.argv[1:3]
    mean = "--mean" in sys.argv
    names = [a for a in sys.argv[3:] if a != "--mean"] or LEVELS
    fit = mean_curve if mean else planepack.rebase_curve_channels
    total = np.zeros((3, 32)) if mean else np.zeros(32)
    for name in names:
        lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
        pack_level.ps1_objects(lvl, psx)
        one = channels_rgb(lvl) if mean else channels(lvl)
        total += one
        print(name, fit(one), flush=True)
    print("all", fit(total))


if __name__ == "__main__":
    main()
