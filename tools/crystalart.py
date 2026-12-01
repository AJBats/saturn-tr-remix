"""The save crystal's picture: what its faces show (saturn/crystal.cpp).

PS1 TR draws the crystal with each vertex's normal, turned to the camera,
picking a texel of the screen it is drawing (SLUS_001.52 800530b8): u = 128 +
x * 127, v = 128 + y * 127, tinted by 0xff4040 (texel * colour / 128). The
Saturn's VDP1 reads no framebuffer, so a level has one picture in its place:
the screen's u 0..255, v 0..255 as the PS1 would draw it with Lara a step
from one of the level's crystals, its rooms alone, tinted, 64 x 64 in 16
colours: of each crystal seen from four sides (from within its rooms, seeing
nothing past them), the view with the most contrast (the most shapes).
The game makes each face's texture from it every frame, as the PS1 does from
the screen (tools/crystal_view.py shows both).

    bake(lvl, sources) -> (texels, colours) or None

sources: each room texture's (4-bit texels, 16 colours, ...) as
pack_level.TextureTable.sources holds them. texels: 64 x 64, a byte each
(colour 0 .. 15: the CPU reads it faster than half a byte); colours: 16
RGB555 words.
"""
import numpy as np
from PIL import Image

import diet

SIDE = 64               # the picture's texels a side
TINT = (0x40, 0x40, 0xFF)   # the PS1's colour: red, green, blue, 128 = as it is
SCREEN_W, SCREEN_H = 192, 120   # the PS1's frame (384 x 240) at half size: the picture is a quarter's
FOCAL = 112.5           # the game's 210 of 224 lines, on the PS1's 240, halved
WINDOW = 128            # the screen's u, v 0..255, halved
NEAR = 32
ROOM_DEPTH = 2          # rooms through this many portals from the crystal's
CAMERA_BACK, CAMERA_UP = 1500, 525  # the view: about the game's with Lara a step from the crystal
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


def _camera(lvl, item, turn, back_by):
    model = next(m for m in lvl.models if m["type"] == CRYSTAL)
    lift = diet.keyframes(lvl, model, model["anim"])[0]["p"]
    yaw = ((item["rotation"] & 0xFFFF) / 65536 + turn / 4) * 2 * np.pi
    centre = np.array([item["x"], item["y"] + lift[1] - 100, item["z"]], float)
    back = np.array([np.sin(yaw), 0, np.cos(yaw)])
    eye = centre + back * back_by + np.array([0, -CAMERA_UP * back_by / CAMERA_BACK, 0])
    fwd = centre - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross([0, 1, 0], fwd)       # TR's y points down
    right /= np.linalg.norm(right)
    down = np.cross(fwd, right)
    return eye, np.stack([right, down, fwd])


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
    colour = np.zeros((SCREEN_H, SCREEN_W, 3))
    depth = np.full((SCREEN_H, SCREEN_W), np.inf)
    ys, xs = np.mgrid[0:SCREEN_H, 0:SCREEN_W] + 0.5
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


def _inside(lvl, rooms, p):
    """Point p within one of the rooms' boxes."""
    for ri in rooms:
        r = lvl.rooms[ri]
        if (r.x < p[0] < r.x + 1024 * r.x_sectors and r.z < p[2] < r.z + 1024 * r.z_sectors and
                r.y_top < p[1] < r.y_bottom):
            return True
    return False


def _triangle(colour, depth, xs, ys, img, tri):
    p = [(SCREEN_W / 2 + FOCAL * v[0] / v[2], SCREEN_H / 2 + FOCAL * v[1] / v[2], v[2]) for v, _, _ in tri]
    x0, x1 = int(max(0, min(q[0] for q in p))), int(min(SCREEN_W, max(q[0] for q in p) + 1))
    y0, y1 = int(max(0, min(q[1] for q in p))), int(min(SCREEN_H, max(q[1] for q in p) + 1))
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


def bake(lvl, sources, png=None):
    items = [it for it in lvl.items if it["type"] == CRYSTAL]
    if not items or not any(m["type"] == CRYSTAL for m in lvl.models):
        return None
    best, small = -1, None
    for item in items:
        rooms = _near_rooms(lvl, item["room"])
        for turn in range(4):
            back_by = next((d for d in (CAMERA_BACK, 1000, 600)
                            if _inside(lvl, rooms, _camera(lvl, item, turn, d)[0])), None)
            if back_by is None:
                continue
            screen, covered = _render(lvl, sources, rooms, *_camera(lvl, item, turn, back_by))
            if covered < 0.98:     # it sees past the rooms near: holes
                continue
            window = np.concatenate([screen, np.repeat(screen[-1:], WINDOW - SCREEN_H, 0)])[:WINDOW, :WINDOW]
            view = window.reshape(SIDE, WINDOW // SIDE, SIDE, WINDOW // SIDE, 3).mean((1, 3))
            score = view.mean(2).std()
            if score > best:
                best, small = score, view
    if small is None:
        return None
    tinted = np.clip(small * np.array(TINT) / 128, 0, 255).astype(np.uint8)
    pic = Image.fromarray(tinted, "RGB").quantize(16, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    if png:
        pic.convert("RGB").resize((256, 256), Image.NEAREST).save(png)
    pal = pic.getpalette()[:48]
    pal += [0] * (48 - len(pal))
    colours = [0x8000 | (round(pal[3 * k + 2] * 31 / 255) << 10) | (round(pal[3 * k + 1] * 31 / 255) << 5) |
               round(pal[3 * k] * 31 / 255) for k in range(16)]
    idx = np.asarray(pic, np.uint8)
    texels = bytes(idx.flatten())
    return texels, colours
