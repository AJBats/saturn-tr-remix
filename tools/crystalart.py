"""The save crystal's picture: what its faces show (saturn/render.cpp
crystalShine).

PS1 TR draws the crystal with each vertex's normal, turned to the camera,
picking a texel of the screen it is drawing (SLUS_001.52 800530b8): u = 128 +
x * 127, v = 128 + y * 127, tinted by 0xff4040 (texel * colour / 128). The
Saturn's VDP1 reads no framebuffer, so each crystal has a picture in its place:
a ring of the rooms all round it, seen from where it floats
(four square views, a quarter turn each, side by side: 128 x 32 texels, column
c looking along x = sin, z = cos of c / 128 of a turn), tinted, in 15 colours of its own.
The game takes each face's texture from the nearest crystal's every frame as the PS1 takes it
from the screen, its columns turned with the camera, so the faces show what
lies beyond the crystal from wherever it is seen (tools/crystal_view.py shows
the PS1's beside the first way, a still view).

    bake(lvl, sources) -> [(item, texels, colours)] or None

sources: each room texture's (4-bit texels, 16 colours, ...) as
pack_level.TextureTable.sources holds them. texels: 128 x 32, a byte each
(colour 0 .. 14: 15 is VDP1's end code, which stops a face's rows; a byte, as the CPU reads it faster than half
of one), rows from the top;
colours: 16 RGB555 words.
"""
import numpy as np
from PIL import Image

import diet

WIDTH, HEIGHT = 128, 32     # the ring's texels: a turn round, and a quarter turn up and down
TINT = (0x40, 0x40, 0xFF)   # the PS1's colour: red, green, blue, 128 = as it is
VIEW = 64               # each quarter turn's view, square, its texels a side (2 x 2 to a ring texel)
NEAR = 32
ROOM_DEPTH = 3          # rooms through this many portals from the crystal's
CRYSTAL = 83            # common.h ITEM_CRYSTAL


def _rgb(c):
    return ((c & 31) * 255 / 31, ((c >> 5) & 31) * 255 / 31, ((c >> 10) & 31) * 255 / 31)


def _near_rooms(lvl, start):
    seen, edge = [start], [start]
    for _ in range(ROOM_DEPTH):
        nxt = []
        for r in edge:
            for p in lvl.rooms[r].portals:
                if p[0] not in seen:
                    seen.append(p[0])
                    nxt.append(p[0])
        edge = nxt
    return seen


def _centre(lvl, item):
    model = next(m for m in lvl.models if m["type"] == CRYSTAL)
    lift = diet.keyframes(lvl, model, model["anim"])[0]["p"]
    return np.array([item["x"], item["y"] + lift[1] - 100, item["z"]], float)


def _basis(turn):
    """A quarter turn's view: right, down, forward (TR's y points down)."""
    a = turn * np.pi / 2
    fwd = np.array([np.sin(a), 0, np.cos(a)])
    right = np.array([fwd[2], 0, -fwd[0]])
    return np.stack([right, np.cross(fwd, right), fwd])


def _clip_near(poly):
    """A polygon of (view xyz, uv, shade) points cut to z >= NEAR."""
    out = []
    for k in range(len(poly)):
        a, b = poly[k], poly[(k + 1) % len(poly)]
        ina, inb = a[0][2] >= NEAR, b[0][2] >= NEAR
        if ina:
            out.append(a)
        if ina != inb:
            t = (NEAR - a[0][2]) / (b[0][2] - a[0][2])
            out.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
    return out


def _render(lvl, sources, rooms, eye, basis):
    colour = np.zeros((VIEW, VIEW, 3))
    depth = np.full((VIEW, VIEW), np.inf)
    ys, xs = np.mgrid[0:VIEW, 0:VIEW] + 0.5
    textures = {}
    for ri in rooms:
        room = lvl.rooms[ri]
        if not room.vertices:
            continue
        pos = np.array([[room.x + v[0], v[1], room.z + v[2]] for v in room.vertices], float)
        view = (pos - eye) @ basis.T
        shade = np.array([(v[3] & 31) / 16 for v in room.vertices])
        faces = [(q[:4], q[4]) for q in room.quads] + [((t[0], t[1], t[2]), t[3]) for t in room.triangles]
        for idx, tex in faces:
            if tex >= len(lvl.room_textures) or sources[tex][0] is None:
                continue
            if tex not in textures:
                pixels, colours = sources[tex][:2]
                t = lvl.room_textures[tex]
                w, h = t["w"] * 2, t["h"] * 2
                nib = np.frombuffer(bytes(pixels), np.uint8)
                idx4 = np.stack([nib >> 4, nib & 15], 1).reshape(h, w)
                textures[tex] = np.array([_rgb(c) for c in colours])[idx4]
            img = textures[tex]
            uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
            tris = [(0, 1, 2), (0, 2, 3)] if len(idx) == 4 else [(0, 1, 2)]
            for tri in tris:
                poly = [(view[idx[k]], np.array(uvs[k], float), shade[idx[k]]) for k in tri]
                poly = _clip_near(poly)
                for k in range(1, len(poly) - 1):
                    _triangle(colour, depth, xs, ys, img, (poly[0], poly[k], poly[k + 1]))
    return colour, np.isfinite(depth).mean()


def _triangle(colour, depth, xs, ys, img, tri):
    h = VIEW / 2     # a quarter turn across: the focal length is half the view
    p = [(h + h * v[0] / v[2], h + h * v[1] / v[2], v[2]) for v, _, _ in tri]
    x0, x1 = int(max(0, min(q[0] for q in p))), int(min(VIEW, max(q[0] for q in p) + 1))
    y0, y1 = int(max(0, min(q[1] for q in p))), int(min(VIEW, max(q[1] for q in p) + 1))
    if x0 >= x1 or y0 >= y1:
        return
    (ax, ay, _), (bx, by, _), (cx, cy, _) = p
    area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if abs(area) < 1e-9:
        return
    X, Y = xs[y0:y1, x0:x1], ys[y0:y1, x0:x1]
    w1 = ((X - ax) * (cy - ay) - (Y - ay) * (cx - ax)) / area
    w2 = ((bx - ax) * (Y - ay) - (by - ay) * (X - ax)) / area
    w0 = 1 - w1 - w2
    inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
    if not inside.any():
        return
    iz = [1 / t[0][2] for t in tri]
    inv = w0 * iz[0] + w1 * iz[1] + w2 * iz[2]
    z = 1 / np.where(inside, inv, 1)
    block = depth[y0:y1, x0:x1]
    take = inside & (z < block)
    if not take.any():
        return
    pw = [w0 * iz[0] * z, w1 * iz[1] * z, w2 * iz[2] * z]
    u = sum(pw[k] * tri[k][1][0] for k in range(3))
    v = sum(pw[k] * tri[k][1][1] for k in range(3))
    s = sum(pw[k] * tri[k][2] for k in range(3))
    h, w = img.shape[:2]
    tx = np.clip((u * w).astype(int), 0, w - 1)
    ty = np.clip((v * h).astype(int), 0, h - 1)
    texel = img[ty, tx] * s[..., None]
    block[take] = z[take]
    colour[y0:y1, x0:x1][take] = texel[take]


def _ring(lvl, sources, item):
    """A crystal's ring, RGB, and how much of it the rooms cover."""
    rooms, eye = _near_rooms(lvl, item["room"]), _centre(lvl, item)
    views = [_render(lvl, sources, rooms, eye, _basis(turn)) for turn in range(4)]
    strip = np.concatenate([v.reshape(HEIGHT, 2, VIEW // 2, 2, 3).mean((1, 3)) for v, _ in views], 1)
    # column c looks along c / 128 of a turn: each view's middle at 32 k
    return np.roll(strip, -WIDTH // 8, 1), sum(c for _, c in views) / 4


def _colours(ring):
    tinted = np.clip(ring * np.array(TINT) / 128, 0, 255).astype(np.uint8)
    pic = Image.fromarray(tinted, "RGB").quantize(15, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = pic.getpalette()[:48]
    pal += [0] * (48 - len(pal))
    colours = [0x8000 | (round(pal[3 * k + 2] * 31 / 255) << 10) | (round(pal[3 * k + 1] * 31 / 255) << 5) |
               round(pal[3 * k] * 31 / 255) for k in range(16)]
    return bytes(np.asarray(pic, np.uint8).flatten()), colours, pic.convert("RGB")


def bake(lvl, sources, png=None):
    """Each crystal's ring, in the level's item order: [(item, texels,
    colours)], or None. png: a sheet of them all, to look at."""
    items = [it for it in lvl.items if it["type"] == CRYSTAL]
    if not items or not any(m["type"] == CRYSTAL for m in lvl.models):
        return None
    out, pics = [], []
    for item in items:
        texels, colours, pic = _colours(_ring(lvl, sources, item)[0])
        out.append((item, texels, colours))
        pics.append(pic)
    if png:
        sheet = Image.new("RGB", (WIDTH * 4, HEIGHT * 4 * len(pics) + 4 * (len(pics) - 1)))
        for k, pic in enumerate(pics):
            sheet.paste(pic.resize((WIDTH * 4, HEIGHT * 4), Image.NEAREST), (0, k * (HEIGHT * 4 + 4)))
        sheet.save(png)
    return out
