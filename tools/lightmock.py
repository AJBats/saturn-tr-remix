"""A mock-up for the lighting study: one view of a level's rooms drawn offline, the same picture
shaded several ways, to judge what finer vertex light is worth before the renderer learns it.

    python -I tools/lightmock.py OUT_DIR [LEVEL] [x y z yaw_degrees pitch_degrees]

Rooms, vertex light (256 levels), textures and their corners are the PlayStation level's
(tools/trpsx.py). The frame is 352 x 240 at the study's focal lengths. Each face is drawn through a
depth buffer; a corner's light fades with depth as the game's fog does.

The Saturn's ways add a gouraud value to each texel of a colour table held at a baseline light
(tools/ps1art.py lit), the corner values interpolated across the face a channel at a time and cut
to whole levels, as VDP1 does:
    floor       the corner's light cut to 32 levels, a grey value (the Saturn disc's light)
    nearest     its 256 levels to the nearest grey value
    three       its 256 levels to thirds of a level: none, red, green and blue, all three
    eight       to the nearest of the 8 mixes of channels, by brightness
    ideal       the value unrounded and the result unrounded: what the ways above aim at
    scaled      nearest's light, each step from the baseline sized by the texture's mean brightness
                (a grey value still): bright textures darken faster than dark ones, as multiplying does
and the PlayStation's own: texel x light / 128, dithered to 5 bits.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ps1art
import trpsx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 352, 240
FX, FY = 209.75, 228.8
NEAR = 96
FAR = 20480
FOG_MIN = 12288
BASE = int(os.environ.get('BASE', 13))  # the light (of 16 = unchanged) the colour tables are held at
KNEE = 4
LUM = np.array([0.299, 0.587, 0.114])
DITHER = np.array([[-4, 0, -3, 1], [2, -2, 3, -1], [-3, 1, -4, 0], [3, -1, 2, -2]])
# the 8 mixes of one more level in some channels, by how much brighter each is
MIXES = sorted((float(np.dot(m, LUM)), m) for m in
               [np.array([r, g, b]) for r in (0, 1) for g in (0, 1) for b in (0, 1)])
THIRDS = [(0.0, np.array([0, 0, 0])), (0.299, np.array([1, 0, 0])), (0.701, np.array([0, 1, 1])),
          (1.0, np.array([1, 1, 1]))]


def curve(light):
    """A light of 0..255 as the gouraud value the study's curve gives it (0 = nothing added), unrounded."""
    k = light / 8.0
    lift = 16 - BASE
    return np.where(k >= KNEE, np.minimum(k + lift, 31.0), k * (KNEE + lift) / KNEE) - 16.0


def stagger(value, steps):
    """Per-channel whole gouraud values (n x 3) for unrounded ones, by the mixes in steps."""
    base = np.floor(value)
    frac = value - base
    best = np.argmin(np.abs(frac[:, None] - np.array([s[0] for s in steps])[None, :]), axis=1)
    return base[:, None] + np.array([s[1] for s in steps])[best]


def clip_near(points):
    """A polygon's corners (each an array: x, y, z, then what rides along) cut at the near plane."""
    out = []
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        if a[2] >= NEAR:
            out.append(a)
        if (a[2] >= NEAR) != (b[2] >= NEAR):
            t = (NEAR - a[2]) / (b[2] - a[2])
            out.append(a + (b - a) * t)
    return out


def main():
    out_dir = sys.argv[1]
    name = sys.argv[2] if len(sys.argv) > 2 else 'LEVEL1'
    cam = [float(v) for v in sys.argv[3:8]] if len(sys.argv) > 7 else [75264, 2400, 3584, 0, 5]
    os.makedirs(out_dir, exist_ok=True)
    lvl = trpsx.load(os.path.join(ROOT, 'external_resources/ps1/files/files/PSXDATA'), name)
    tiles = []
    for t in lvl.tiles:
        b = np.frombuffer(t, dtype=np.uint8).reshape(256, 128)
        tile = np.empty((256, 256), dtype=np.uint8)
        tile[:, 0::2] = b & 15
        tile[:, 1::2] = b >> 4
        tiles.append(tile)
    cluts = np.array(lvl.cluts)
    full = np.stack([(cluts >> s) & 31 for s in (0, 5, 10)], axis=-1).astype(np.float64)       # clut, index, rgb
    held = np.array([[ps1art.lit(int(c) | 0x8000, BASE * 8) for c in row] for row in cluts])
    held = np.stack([(held >> s) & 31 for s in (0, 5, 10)], axis=-1).astype(np.float64)
    solid = cluts != 0

    yaw, pitch = math.radians(cam[3]), math.radians(cam[4])
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)

    def view(x, y, z):
        x, y, z = x - cam[0], y - cam[1], z - cam[2]
        x, z = x * cy - z * sy, x * sy + z * cy
        y, z = y * cp - z * sp, y * sp + z * cp
        return x, y, z

    ways = ['floor', 'nearest', 'three', 'eight', 'ideal', 'scaled', 'ps1']
    means = {}

    def mean_level(tex):
        # a texture's mean brightness at full colour, of 31
        if tex not in means:
            t = lvl.object_textures[tex]
            x0, y0, x1, y1 = ps1art.rect(t)
            index = tiles[t['tile']][y0:y1, x0:x1]
            rgb = full[t['clut']][index][solid[t['clut']][index]]
            means[tex] = float((rgb @ LUM).mean()) if len(rgb) else 16.0
        return means[tex]
    frames = {w: np.zeros((H, W, 3)) for w in ways}
    depth = np.full((H, W), np.inf)
    yy, xx = np.mgrid[0:H, 0:W]
    drawn = 0
    for room in lvl.rooms:
        faces = [(q[:4], q[4], (0, 1, 3, 2)) for q in room.quads] + [(t[:3], t[3], (0, 1, 2)) for t in room.triangles]
        for corners, tex, order in faces:
            t = lvl.object_textures[tex]
            pts = []
            for v, o in zip(corners, order):
                x, y, z, light = room.vertices[v]
                vx, vy, vz = view(x + room.x, y, z + room.z)
                pts.append(np.array([vx, vy, vz, t['uv'][o][0] + 0.5, t['uv'][o][1] + 0.5, float(light)]))
            if max(p[2] for p in pts) > FAR:
                continue
            pts = clip_near(pts)
            if len(pts) < 3:
                continue
            pts = np.array(pts)
            sx = W / 2 + FX * pts[:, 0] / pts[:, 2]
            sy_ = H / 2 + FY * pts[:, 1] / pts[:, 2]
            light = np.maximum(0.0, pts[:, 5] - np.floor(np.maximum(0.0, pts[:, 2] - FOG_MIN) / 32))
            value = curve(light)
            corner = {
                'floor': np.repeat(curve(np.floor(light / 8) * 8)[:, None], 3, axis=1),
                'nearest': np.repeat(np.floor(value + 0.5)[:, None], 3, axis=1),
                'three': stagger(value, THIRDS),
                'eight': stagger(value, MIXES),
                'ideal': np.repeat(value[:, None], 3, axis=1),
                # each step sized by the texture: a light's distance from the baseline times its mean
                # brightness, which is what multiplying does to its mean texel
                'scaled': np.repeat(np.clip(np.floor((light / 8 - BASE) * mean_level(tex) / 16 + 0.5), -16, 15)[:, None], 3, axis=1),
                'ps1': np.repeat(light[:, None], 3, axis=1),
            }
            for i in range(1, len(pts) - 1):
                tri = [0, i, i + 1]
                x0, y0, x1, y1, x2, y2 = sx[tri[0]], sy_[tri[0]], sx[tri[1]], sy_[tri[1]], sx[tri[2]], sy_[tri[2]]
                area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if area <= 1e-6:         # facing away
                    continue
                lo_x, hi_x = max(int(math.floor(min(x0, x1, x2))), 0), min(int(math.ceil(max(x0, x1, x2))), W - 1)
                lo_y, hi_y = max(int(math.floor(min(y0, y1, y2))), 0), min(int(math.ceil(max(y0, y1, y2))), H - 1)
                if lo_x > hi_x or lo_y > hi_y:
                    continue
                px = xx[lo_y:hi_y + 1, lo_x:hi_x + 1] + 0.5
                py = yy[lo_y:hi_y + 1, lo_x:hi_x + 1] + 0.5
                w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / area
                w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / area
                w2 = 1.0 - w0 - w1
                inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
                if not inside.any():
                    continue
                iz = w0 / pts[tri[0], 2] + w1 / pts[tri[1], 2] + w2 / pts[tri[2], 2]
                z = 1.0 / iz
                u = (w0 * pts[tri[0], 3] / pts[tri[0], 2] + w1 * pts[tri[1], 3] / pts[tri[1], 2] + w2 * pts[tri[2], 3] / pts[tri[2], 2]) * z
                v = (w0 * pts[tri[0], 4] / pts[tri[0], 2] + w1 * pts[tri[1], 4] / pts[tri[1], 2] + w2 * pts[tri[2], 4] / pts[tri[2], 2]) * z
                index = tiles[t['tile']][np.clip(v.astype(int), 0, 255), np.clip(u.astype(int), 0, 255)]
                region = depth[lo_y:hi_y + 1, lo_x:hi_x + 1]
                keep = inside & (z < region) & solid[t['clut']][index]
                if not keep.any():
                    continue
                region[keep] = z[keep]
                drawn += 1
                for way in ways:
                    c = corner[way]
                    g = w0[..., None] * c[tri[0]] + w1[..., None] * c[tri[1]] + w2[..., None] * c[tri[2]]
                    if way == 'ps1':
                        lit = full[t['clut']][index] * 8 * g / 128 + DITHER[py.astype(int) & 3, px.astype(int) & 3][..., None]
                        pixel = np.clip(np.floor(lit / 8), 0, 31)
                    elif way == 'ideal':
                        pixel = np.clip(full[t['clut']][index] * BASE / 16 + g, 0, 31)
                    else:
                        pixel = np.clip(held[t['clut']][index] + np.floor(g + 1e-9), 0, 31)
                    frames[way][lo_y:hi_y + 1, lo_x:hi_x + 1][keep] = pixel[keep]

    print(f'{name} from {cam}: {drawn} triangles drawn, {100 * np.isfinite(depth).mean():.0f}% of the frame covered')
    covered = np.isfinite(depth)
    ideal = frames['ideal']
    blur = lambda a: sum(np.roll(np.roll(a, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    print('way       brightness error   after a 3x3 blur   colour cast   (levels of 31; against the unrounded picture)')
    for way in ('floor', 'nearest', 'three', 'eight'):
        diff = frames[way] - ideal
        lum = (diff @ LUM)[covered]
        soft = (blur(diff) @ LUM)[covered]
        cast = (diff - (diff @ LUM)[..., None])[covered]
        print(f'{way:9s} {np.abs(lum).mean():10.3f} {np.abs(soft).mean():18.3f} {np.abs(cast).mean():14.3f}')
    for way in ways:
        img = Image.fromarray((np.clip(frames[way], 0, 31) * 255 / 31).astype(np.uint8))
        img.save(os.path.join(out_dir, way + '.png'))
        img.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(out_dir, way + '_x3.png'))
    np.save(os.path.join(out_dir, 'depth.npy'), depth)


if __name__ == '__main__':
    main()
