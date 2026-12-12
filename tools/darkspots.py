"""darkspots.py: the rooms the game's shading leaves darkest, and brightest, against the PlayStation (OPEN_ISSUES
398), to pick where the level's light needs lifting or darkening by hand (the curve tool's lights and Darken).

Every room face as the game draws it up close (no distance darkness): its corners' lights as the packer leaves them
(the PlayStation's light, the level's lights as changed in the curve tool added (tools/lightfix.py), corners moved by
tools/cornerfit.py but a darkened room's), the room art only with CRUNCH_LAB=1 as make packs it, its texture's curve as the game makes it
(planepack.rebase_curve, the Caves' hand curve), the steps falling evenly between the corners as VDP1's gouraud
does; the PlayStation's picture by its own light falling evenly, multiply and dither (levelcurves.ps1_mean). Both
as the brightness the eye sees (luma), averaged over a 5 x 5 grid on the face and its texels, of 255 (minus: the
Saturn darker). Dim faces only: the PlayStation's light on the face below its own colour's (PS1_BASE) on average;
above it the PlayStation multiplies bright texels brighter than gouraud's one added amount can, a lit place's
fault, not a dark one's. A room's spots are its darkest and its brightest neighbourhood: around each face, the faces
whose middles lie within 1536 units of its middle, their mean difference weighted by area (2 blocks of face at least);
rooms are ranked by their darkest spot (and, for the brightest list, by their brightest), the whole room's mean given
beside. Rooms with under 4 blocks of face and the flipped map's rooms are
left out. Not modelled: faces past gouraud's 16 steps drawn on one table, near
splits, fog.

    python -I tools/darkspots.py <DATA dir> <PSXDATA dir> [LEVEL ...]
        build/darkspots/darkspots.json: every level's rooms, darkest spot first, each with a place to look from at
        its darkest spot and at its brightest; prints the game's darkest 20 and brightest 20. tools/levelcurves.py
        then puts each level's darkest and brightest on its page.
    python -I tools/darkspots.py page <curves dir>
        <curves dir>/darkspots.html: the game's darkest 20 and brightest 20, each a picture from its level's page
        (PS1 left, Saturn right, taken by Edge headless) and a link that opens the page there. Build the level pages
        first.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.update(PS1_LIGHTING="1", PS1_PALETTE="1", FINE_LIGHT="1")
os.environ.pop("NO_HAND_CURVES", None)
import numpy as np  # noqa: E402
import trsat  # noqa: E402
import trpsx  # noqa: E402
import pack_level  # noqa: E402
import planepack  # noqa: E402
import cornerfit  # noqa: E402
import lightfix  # noqa: E402
from texart import texels_of  # noqa: E402

LEVELS = [("LEVEL1", "Caves", "caves"), ("LEVEL2", "City of Vilcabamba", "vilcabamba"), ("LEVEL3A", "The Lost Valley", "valley"),
          ("LEVEL3B", "Tomb of Qualopec", "qualopec"), ("LEVEL4", "St. Francis' Folly", "damocles"),
          ("LEVEL5", "Colosseum", "colosseum"), ("LEVEL6", "Palace Midas", "midas"), ("LEVEL7A", "The Cistern", "cistern"),
          ("LEVEL7B", "Tomb of Tihocan", "tihocan"), ("LEVEL8A", "City of Khamoon", "pumas"),
          ("LEVEL8B", "Obelisk of Khamoon", "obelisk"), ("LEVEL8C", "Sanctuary of the Scion", "sanctuary"),
          ("LEVEL10A", "Natla's Mines", "mines"), ("LEVEL10B", "Atlantis", "atlantis"), ("LEVEL10C", "The Great Pyramid", "pyramid")]
OUT = os.path.join(os.path.dirname(HERE), "build", "darkspots")
Y = np.array([77, 150, 29]) / 256
BASE = planepack.PS1_BASE
DITHER = np.array([-4, 0, -3, 1, 2, -2, 3, -1, -3, 1, -4, 0, 3, -1, 2, -2])
SIDE = np.linspace(0, 1, 5)
U, V = [a.ravel() for a in np.meshgrid(SIDE, SIDE)]
WEIGHTS = np.array([(1 - U) * (1 - V), U * (1 - V), U * V, (1 - U) * V])     # 4 corners x 25 points
STEPS = np.arange(-15, 31.01, 0.25)         # steps off, gouraud's brightening below 0
LIGHT8 = np.arange(0, 31 * 8 + 1)           # the PlayStation's light in eighths
MIN_AREA = 4.0                              # blocks (1024 x 1024) of face a room needs to be listed
NEAR, SPOT_AREA = 1536, 2.0                 # a spot: faces within this of a face's middle, at least this many blocks
EYE = 768                                   # a look-from place's height over its floor


def ps1_mean(v, l8):
    """What the PlayStation draws channel v (of 31) as under light l8 (eighths, BASE * 8 its own colour), the mean
    over its dither's 16 pixels, of 31 (levelcurves.ps1_mean, the same)."""
    e = np.minimum(255, (np.asarray(v) * 8 * np.asarray(l8)) // (BASE * 8))
    return (np.clip(e[..., None] + DITHER, 0, 255) >> 3).mean(-1)


def texture_tables(lvl, table, t, hand):
    """For a room texture: the game's steps off at each light in quarters (0 .. 127), the Saturn's brightness at
    each of STEPS and the PlayStation's at each of LIGHT8, both of 31, as the eye sees them."""
    pix, cols = table.sources[t][:2]
    rt = lvl.room_textures[t]
    tx = texels_of(bytes(pix), rt["w"] * 2, rt["h"] * 2)
    counts = np.bincount(tx.ravel(), minlength=16)
    use = counts * np.array([c != 0 for c in cols])
    use = use / (use.sum() or 1)
    C = np.array([[(c >> s) & 31 for s in (0, 5, 10)] for c in cols])
    curve = list(hand) if hand else planepack.rebase_curve(cols, counts.tolist())
    q = np.arange(128)
    light, part = q >> 2, q & 3
    c = np.array(curve + [curve[-1]])
    below = (c[np.minimum(light, BASE)] * (4 - part) + c[np.minimum(light + 1, BASE)] * part + 2) >> 2
    steps = np.where(light >= BASE, -np.minimum((q - 4 * BASE + 2) >> 2, 15), below).astype(float)
    sat = np.array([(np.clip(C - s, 0, 31) @ Y) @ use for s in STEPS])
    ps1 = np.array([(ps1_mean(C, l8) @ Y) @ use for l8 in LIGHT8])
    return steps, sat, ps1


def look_from(room, target):
    """A place to stand in the room, looking at target (x, y, z): the open sector whose middle is nearest 3000
    units from it, at eye height over its floor, and the yaw (of 65536) and pitch (radians) toward it."""
    best = None
    for sx in range(room.x_sectors):
        for sz in range(room.z_sectors):
            _, _, _, floor, _, ceiling = room.sectors[sx * room.z_sectors + sz]
            if floor == -127 or ceiling == -127:
                continue
            x, z = room.x + sx * 1024 + 512, room.z + sz * 1024 + 512
            y = max(ceiling * 256 + 128, floor * 256 - EYE)
            far = abs(math.hypot(x - target[0], z - target[2]) - 3000)
            if best is None or far < best[0]:
                best = (far, x, y, z)
    if best is None:
        return None
    _, x, y, z = best
    dx, dy, dz = target[0] - x, target[1] - y, target[2] - z
    yaw = int(round(math.atan2(dx, dz) / (2 * math.pi) * 65536)) & 0xFFFF
    pitch = math.atan2(-dy, math.hypot(dx, dz))
    return [int(x), int(y), int(z), yaw, round(pitch, 3)]


def level(data_dir, psx_dir, name):
    """The level's rooms (but the flipped map's and small ones), darkest spot first: room, the spot's darkness
    and the room's of 255, area in blocks, where to look from at the spot."""
    lvl, psx = trsat.load(data_dir, name), trpsx.load(psx_dir, name)
    pack_level.ps1_light(lvl, psx)
    # the PlayStation's own light for its side, then the hand-placed lights on the Saturn's (tools/lightfix.py)
    own = [[v[3] for v in room.vertices] for room in lvl.rooms], [[v[3] for v in r.vertices] for r in psx.rooms]
    darkened = set()
    lightfix.relight_rooms(lvl, psx, lightfix.load_rooms(name), darkened)
    fitted = cornerfit.fit(lvl, psx, name, darkened)
    table = pack_level.TextureTable(lvl)
    table.ps1_art(psx)
    if pack_level.crunch_lab():
        table.room_art()
    hand = planepack.level_curve(name)
    spare = {r.alternate for r in lvl.rooms}
    tables, rooms = {}, []
    for room in lvl.rooms:
        if room.index in spare:
            continue
        theirs = own[1][room.index]
        ps1_light, sat_light = [], []
        for i, v in enumerate(room.vertices):
            held = own[0][room.index][i] & 31
            ps1_light.append(theirs[i] / 8 if i < len(theirs) and abs(theirs[i] / 8 - held) <= 1 else held)
            sat_light.append(fitted[room.index].get(tuple(v), v[3] & 31))
        ps1_light, sat_light = np.array(ps1_light), np.array(sat_light)
        P = np.array([(room.x + v[0], v[1], room.z + v[2]) for v in room.vertices], float)
        got = []
        for ids, t in [(q[:4], q[4]) for q in room.quads] + [((tr[0], tr[1], tr[2], tr[2]), tr[3]) for tr in room.triangles]:
            if t >= len(lvl.room_textures):
                continue
            if t not in tables:
                tables[t] = texture_tables(lvl, table, t, hand)
            steps, sat, ps1 = tables[t]
            ids = list(ids)
            a, b, c, d = P[ids]
            area = (0.5 * np.linalg.norm(np.cross(b - a, c - a)) + 0.5 * np.linalg.norm(np.cross(c - a, d - a))) / 1024 ** 2
            if area <= 0:
                continue
            s = steps[np.clip(np.round(sat_light[ids] * 4), 0, 127).astype(int)] @ WEIGHTS
            l8 = (ps1_light[ids] * 8) @ WEIGHTS
            if l8.mean() >= BASE * 8:
                continue
            diff = float((np.interp(s, STEPS, sat) - np.interp(l8, LIGHT8, ps1)).mean()) * 255 / 31
            got.append((diff, area, *P[ids].mean(0)))
        if not got:
            continue
        g = np.array(got)
        diff, area, mid = g[:, 0], g[:, 1], g[:, 2:5]
        if area.sum() < MIN_AREA:
            continue
        near = np.linalg.norm(mid[:, None] - mid[None], axis=2) <= NEAR
        around = near @ area
        mean = np.where(around >= SPOT_AREA, (near @ (area * diff)) / np.maximum(around, 1e-9), np.nan)
        ok = np.isfinite(mean)
        worst = int(np.nanargmin(mean)) if ok.any() else int(np.argmin(diff))
        best = int(np.nanargmax(mean)) if ok.any() else int(np.argmax(diff))
        at = lambda k: float(mean[k] if ok[k] else diff[k])
        rooms.append({"room": room.index, "spot": round(at(worst), 1), "bright": round(at(best), 1),
                      "dark": round(float(area @ diff / area.sum()), 1), "area": round(float(area.sum()), 1),
                      "look": look_from(room, mid[worst]), "lookBright": look_from(room, mid[best])})
    return sorted(rooms, key=lambda r: r["spot"])


EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
HAND = "LEVEL1"                     # the Caves: one hand curve for every texture (planepack.level_curve)
VIEW = (540, 130, 1656, 688)        # the live view's box in a 1700 x 1300 shot of a level page


def page(curves):
    import html
    import subprocess
    from PIL import Image
    found = json.load(open(os.path.join(OUT, "darkspots.json")))
    title = {n: (t, k) for n, t, k in LEVELS}
    pics = os.path.join(curves, "darkspots")
    os.makedirs(pics, exist_ok=True)
    sections = []
    changed = {n: set(lightfix.load_rooms(n)) for n in found}       # rooms the user's lights file changes
    lists = [("darkest", "spot", "look", "d", 1, lambda n: n != HAND, 20), ("brightest", "bright", "lookBright", "b", -1, lambda n: n != HAND, 20),
             ("darkest in the Caves", "spot", "look", "d", 1, lambda n: n == HAND, 5),
             ("brightest in the Caves", "bright", "lookBright", "b", -1, lambda n: n == HAND, 5)]
    for kind, key, look, mark, order, which, many in lists:
        # a level page lists its rooms by the same order (tools/levelcurves.py), so a spot's number there is its place here
        shown = {n: sorted([r for r in rs if r.get(look)], key=lambda r: order * r.get(key, r["spot"])) for n, rs in found.items() if which(n)}
        every = sorted(((r.get(key, r["spot"]), n, i, r) for n, rs in shown.items() for i, r in enumerate(rs)),
                       key=lambda e: order * e[0])[:many]
        rows = []
        for rank, (spot, n, i, r) in enumerate(every, 1):
            name, level_key = title[n]
            # the level's own rule: the Caves' hand curve, else each texture's own (PS1 brightness)
            link = f"levelcurves_{level_key}.html#{'locked' if planepack.level_curve(n) else 'luma'},{mark}{i + 1}"
            shot = os.path.join(pics, f"{mark}{'c' if n == HAND else ''}{rank:02}.png")
            url = "file:///" + os.path.abspath(os.path.join(curves, link)).replace(os.sep, "/")
            subprocess.run([EDGE, "--headless=new", "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                            "--virtual-time-budget=15000", "--window-size=1700,1300", "--screenshot=" + os.path.abspath(shot), url],
                           capture_output=True, timeout=180)
            Image.open(shot).crop(VIEW).save(shot)
            print(f"{kind} {rank:3}. {name} room {r['room']}: {spot}", flush=True)
            rows.append(f'<div class="spot"><h2>{rank}. {html.escape(name)}, room {r["room"]}: {spot:+.1f} of 255 '
                        f'<span>(the room {r["dark"]:+.1f}, {r["area"]} blocks of face)'
                        f'{" &mdash; a room your lights file already changes" if r["room"] in changed[n] else ""}</span></h2>'
                        f'<a href="{html.escape(link)}"><img src="darkspots/{os.path.basename(shot)}"></a></div>')
        note = (' <span style="font-size:14px;color:#8a929c">(the Caves draw by your own hand curve, one for every '
                'texture, so their difference is that curve&#39;s)</span>') if 'Caves' in kind else ''
        sections.append(f'<h1>The {many} {kind} spots against the PS1{note}</h1>' + "".join(rows))
    with open(os.path.join(curves, "darkspots.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html><head><meta charset="utf-8"><title>Spots against the PS1</title><style>'
                'body{background:#15171a;color:#d8dde3;font:14px system-ui,sans-serif;margin:20px}h1{font-size:20px;margin-top:28px}'
                'h2{font-size:15px;margin:18px 0 6px}h2 span{color:#8a929c;font-weight:normal}img{width:900px;display:block}'
                'p{color:#9aa3ad;max-width:900px}</style></head><body>'
                '<p>Every room face as the game draws it up close, against the PS1 at the same corner lights, as the '
                'brightness the eye sees, of 255 (minus: the Saturn darker, plus: brighter), dim faces only (the PS1&#39;s '
                'light below its own colour&#39;s). A spot is a room&#39;s darkest, or brightest, neighbourhood (faces '
                'within 1.5 blocks of one another). Each picture is its level&#39;s curve tool page there, PS1 left, '
                'Saturn right; click it to open the page at that spot and walk about (tools/darkspots.py).</p>'
                + "".join(sections) + "</body></html>")
    print(os.path.join(curves, "darkspots.html"))


def main():
    if sys.argv[1] == "page":
        return page(sys.argv[2])
    data_dir, psx_dir = sys.argv[1:3]
    names = sys.argv[3:] or [n for n, _, _ in LEVELS]
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "darkspots.json")
    found = json.load(open(path)) if os.path.exists(path) else {}
    for name in names:
        found[name] = level(data_dir, psx_dir, name)
        json.dump(found, open(path, "w"), indent=0)
    title = {n: (t, k) for n, t, k in LEVELS}
    every = sorted(((r["spot"], n, r) for n, rs in found.items() for r in rs), key=lambda e: e[0])
    print(f"\nThe darkest 20 spots against the PlayStation, of 255 (minus: the Saturn darker), the room's own; face area:")
    for i, (d, n, r) in enumerate(every[:20], 1):
        print(f"{i:3}. {title[n][0]:24} room {r['room']:3}  spot {d:6.1f}  room {r['dark']:6.1f}  {r['area']:6.1f} blocks")
    bright = sorted(((r.get("bright", r["spot"]), n, r) for n, rs in found.items() for r in rs), key=lambda e: -e[0])
    print(f"\nThe brightest 20 spots against the PlayStation, of 255 (plus: the Saturn brighter), the room's own; face area:")
    for i, (d, n, r) in enumerate(bright[:20], 1):
        print(f"{i:3}. {title[n][0]:24} room {r['room']:3}  spot {d:6.1f}  room {r['dark']:6.1f}  {r['area']:6.1f} blocks")
    print(f"\n{path}")


if __name__ == "__main__":
    main()
