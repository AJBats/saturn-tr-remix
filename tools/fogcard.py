"""The fog test card's textures (fogcard/card.cpp, make fogcard, OPEN_ISSUES 398):
room textures from several levels, full res, as the game uploads them, with
their 16-colour tables, into a header (game data inside, so it stays in build/).

usage: python tools/fogcard.py <DATA dir> <out.h>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402
from pack_level import TextureTable  # noqa: E402

# level, room texture, label (5 characters: the card's left margin)
TEXTURES = [
    ("LEVEL5", 65, "COL65"),    # Colosseum: the grandstand's step faces
    ("LEVEL5", 50, "COL50"),    # ... the steps' tops
    ("LEVEL5", 10, "COL10"),    # ... plain wall round the arena
    ("LEVEL5", 1, "COL01"),     # ... the arena wall's reliefs
    ("LEVEL5", 13, "COL13"),    # ... the arena's sand
    ("LEVEL1", 18, "CAV18"),    # Caves: rock, the level's commonest
    ("LEVEL1", 16, "CAV16"),    # ... ruin wall blocks
    ("LEVEL1", 8, "CAV08"),     # ... icy rock
    ("LEVEL1", 14, "CAV14"),    # ... snow, the brightest
    ("LEVEL2", 17, "VIL17"),    # Vilcabamba: ruin wall blocks
    ("LEVEL2", 11, "VIL11"),    # ... pale stone
    ("LEVEL3B", 46, "QUA46"),   # Qualopec: orange stone
    ("LEVEL3B", 37, "QUA37"),   # ... white rocks
    ("LEVEL8A", 13, "KHA13"),   # Khamoon: sandstone blocks
    ("LEVEL8A", 0, "KHA00"),    # ... pale sand rock
    ("LEVEL8A", 14, "KHA14"),   # ... sand
]


def main():
    data_dir, out_path = sys.argv[1], sys.argv[2]
    lines = ["// tools/fogcard.py: room textures for the fog test card", "",
             "static const FogTexture gTextures[] = {"]
    levels = {}
    for level, tex, label in TEXTURES:
        if level not in levels:
            lvl = trsat.load(data_dir, level)
            levels[level] = (lvl, TextureTable(lvl))
        lvl, table = levels[level]
        pixels, colors = table.sources[tex][:2]
        t = lvl.room_textures[tex]
        w, h = t["w"] * 2, t["h"] * 2      # full res: the table's size is a quadrant's
        assert w == 64 and len(pixels) == w * h // 2, (level, tex, w, h, len(pixels))
        lines.append(f'    {{"{label}", {h}, {{{", ".join(f"0x{c | 0x8000:04X}" for c in colors)}}},')
        body = ", ".join(f"0x{b:02X}" for b in pixels)
        lines.append(f"        {{{body}}}}},")
    lines += ["};", ""]
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print(f"{out_path}: {len(TEXTURES)} textures")


if __name__ == "__main__":
    main()
