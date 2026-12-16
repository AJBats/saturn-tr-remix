"""The rebase curve tool (OPEN_ISSUES 398): the Caves snow, snow meeting rock and rock textures
fading from light 16 to 0 as VDP1 would draw them (a colour table darkened k steps, gouraud the
rest), each texture's curve and rebase point placed by hand in a curves editor
(tools/curvetool.html). Game data inside, so it goes to build/.

usage: python tools/curvetool.py <DATA dir> <out.html>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import planepack  # noqa: E402
import trsat  # noqa: E402
from pack_level import TextureTable  # noqa: E402
from texart import texels_of  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTURES = [
    ("LEVEL1", 14, "Snow"),
    ("LEVEL1", 4, "S+R 4"),
    ("LEVEL1", 21, "S+R 21"),
    ("LEVEL1", 18, "Rock"),
]


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    levels, rows = {}, []
    for level, tex, name in TEXTURES:
        if level not in levels:
            lvl = trsat.load(data_dir, level)
            levels[level] = (lvl, TextureTable(lvl))
        lvl, table = levels[level]
        pixels, colors = table.sources[tex][:2]
        texels = texels_of(pixels, 64, 64)
        adds = planepack.rebase_adds(colors, texels.tolist())
        rows.append({
            "name": name,
            "colors": [[(c >> s) & 31 for s in (0, 5, 10)] for c in colors],
            "texels": "".join("0123456789abcdef"[i] for i in texels.ravel()),
            "own": [-adds[light] for light in range(17)],     # the build's curve, light 0 .. 16
        })
    template = open(os.path.join(HERE, "curvetool.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/null", json.dumps({"rows": rows}, separators=(",", ":"))))
    print(f"{out_path}: {len(rows)} textures")


if __name__ == "__main__":
    main()
