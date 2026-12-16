"""The draw order by boxes (issue 311's column order with its gaps closed), tried on captured frames that hold
the camera (tools/depthsoak.py frames), in the level's own coordinates.

    python -I tools/depthboxes.py score DIR [DIR ...] [--pictures OUT]
    python -I tools/depthboxes.py why FRAME.npz [...]       the biggest wrong pairs in the box order, piece by piece

A box is one room's part of one sector column. The order:
    boxes of columns farthest first, by sectors across plus along from the camera's column;
    boxes stacked in one column (a pool under a hall) the farthest in height first;
    in a box the room's faces, then the objects' pieces among themselves as the frame drew them.
A room's wall belongs to the column on the camera's side of its line. An object's face is cut at the column
lines and at the heights where boxes meet (here pixel by pixel); a piece inside no box (under a floor, inside a
wall) goes by its own height among its column's boxes, so the floor or wall is painted after it; a piece in a
box but past the plane of one of its floor or ceiling faces (a block sunk in a slope) goes before that box's faces. An object face
standing on a column line (a door's slab, a block's side) goes whole to the column on the camera's side, as a
wall of it: after its room faces, before the objects standing in it.

The camera the capture holds is a frame off the list it holds, so it is only where the search starts: the tilt
and turn are fitted to the room corners on the level's grid as tools/depthcolumn.py does, within 6 degrees of
the captured ones, and the place taken as the grid place nearest the captured one.

--pictures: each frame as drawn | in the box order | what changed (green: wrong as drawn, right now; red: right
as drawn, wrong now; yellow: other pixels that changed).
"""
import argparse
import ctypes
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import depthstudy as ds      # noqa: E402
import depthcolumn as dc     # noqa: E402

W, H = ds.W, ds.H
CX, CY = 176.0, 112.0
SECTOR, CLICK = 1024.0, 256.0
WALL = -127             # a sector with no floor: solid, or a room's rim
ON_LINE = 24            # an object face this near a column line all over stands on it
INSIDE = 16             # a piece this far past a box's floor or ceiling is still in it
PAST = 4                # a piece this far behind a floor's or ceiling's plane is past it
EDGE = 4                # a pixel is placed this far inside its face's corners: VDP1's lines run past them


def view_points(xy, z, focal):
    z = np.asarray(z, float)
    return np.stack([(xy[..., 0] - CX) * z / focal, (xy[..., 1] - CY) * z / focal, z], axis=-1)


def rotation(phi, theta):
    """View space to the level's axes: tilt phi about x, then turn theta about y (degrees)."""
    p, t = np.radians(phi), np.radians(theta)
    return np.array([[np.cos(t), np.sin(t) * np.sin(p), np.sin(t) * np.cos(p)],
                     [0.0, np.cos(p), -np.sin(p)],
                     [-np.sin(t), np.cos(t) * np.sin(p), np.cos(t) * np.cos(p)]])


def world_camera(cap, faces_pts):
    """The frame's own camera from the captured one (a frame off) and the room corners in view space (focal 1):
    the focal length, the rotation, the camera's place, and the share of corners within 24 units of quarter-sector
    lines both ways."""
    a = cap['view'].astype(float).reshape(3, 4)[:, :3]
    focal = 256.0 * np.linalg.norm(a[0]) / np.linalg.norm(a[2])
    r0 = np.stack([a[0] / np.linalg.norm(a[0]), a[1] / np.linalg.norm(a[1]), a[2] / np.linalg.norm(a[2])]).T
    phi0 = np.degrees(np.arctan2(-r0[1][2], r0[1][1]))
    theta0 = np.degrees(np.arctan2(-r0[2][0], r0[0][0]))
    pts = np.concatenate(faces_pts) * np.array([1.0 / focal, 1.0 / focal, 1.0])
    w = 1.0 / np.maximum(pts[:, 2], 512.0) ** 2        # a corner is known to a pixel: its depth / focal units

    def on_grid(x, pitch):
        return (w * np.exp(2j * np.pi * x / pitch)).sum() / w.sum()

    def fit(phi, theta):
        g = pts @ rotation(phi, theta).T
        return abs(on_grid(g[:, 0], CLICK)) + abs(on_grid(g[:, 1], CLICK)) + abs(on_grid(g[:, 2], CLICK))

    got = (-1.0, phi0, theta0)
    for dp in np.arange(-6.0, 6.01, 0.25):
        for dt in np.arange(-6.0, 6.01, 0.25):
            got = max(got, (fit(phi0 + dp, theta0 + dt), phi0 + dp, theta0 + dt))
    _, phi, theta = got
    for step in (0.05, 0.01, 0.002):
        for _ in range(3):
            phi = dc.best(lambda p: fit(p, theta), phi, ((step * 5, step),))[0]
            theta = dc.best(lambda t: fit(phi, t), theta, ((step * 5, step),))[0]
    rot = rotation(phi, theta)
    g = pts @ rot.T
    at = cap['camera'].astype(float)
    place = np.zeros(3)
    for k in range(3):
        off = (-np.angle(on_grid(g[:, k], CLICK)) * CLICK / (2 * np.pi))      # g + off lies on the lines
        place[k] = at[k] + ((off - at[k] + CLICK / 2) % CLICK - CLICK / 2)
    # Across and along, the grid fit knows the lines to a quarter sector (split faces' corners lie on quarters) and
    # the camera can move more than half a quarter in a frame: the walls, which stand on sector lines, say which.
    lines_clear = []
    for k in (0, 2):
        votes = np.zeros(4, int)
        for face in faces_pts:
            fg = (face * np.array([1.0 / focal, 1.0 / focal, 1.0])) @ rot.T + place
            n = dc.normal(fg)
            if dc.is_wall(n) and abs(n[k]) > abs(n[2 - k]) and fg[:, k].max() - fg[:, k].min() < 60:
                votes[int(np.round(-fg[:, k].mean() / CLICK)) % 4] += 1
        top = np.sort(votes)
        clear = bool(top[3] >= 2 and top[3] >= 4 * top[2])
        lines_clear.append(clear)
        if clear:
            place[k] += ((int(np.argmax(votes)) * CLICK + SECTOR / 2) % SECTOR) - SECTOR / 2
            place[k] = at[k] + ((place[k] - at[k] + SECTOR / 2) % SECTOR - SECTOR / 2)
    near = lambda x: np.abs((x + CLICK / 2) % CLICK - CLICK / 2) < 24
    wd = g + place
    return focal, rot, place, float((near(wd[:, 0]) & near(wd[:, 2])).mean()), (phi - phi0, theta - theta0, place - at), lines_clear


class Level:
    """Each room's sectors: which rooms are open at a column, and from what height to what."""
    def __init__(self, lvl):
        self.columns = {}
        for n, room in enumerate(lvl.rooms):
            for i in range(room.x_sectors):
                for j in range(room.z_sectors):
                    s = room.sectors[i * room.z_sectors + j]
                    if s[3] != WALL:
                        self.columns.setdefault((room.x // 1024 + i, room.z // 1024 + j), {})[n] = (s[5] * CLICK, s[3] * CLICK)


def score_frame(path, v, debug=None):
    cap = np.load(path)
    if 'camera' not in cap:
        return {'frame': os.path.basename(path)[:-4], 'error': 'a capture with no camera'}
    faces = ds.faces_of(cap, v)
    level = Level(ds._levels[str(cap['level'])])
    depth = cap['depth'].reshape(ds.MAX_CMDS, 4)
    vram = np.frombuffer(cap['vram'].tobytes(), '>u2')
    nearest = np.full(W * H, np.inf, np.float32)
    near_face = np.full(W * H, -1, np.int32)
    skip = np.zeros(W * H, bool)
    for i, f in enumerate(faces):
        if f['z'] is not None:
            closer = f['zfar'] < nearest[f['px']]
            nearest[f['px'][closer]] = f['zfar'][closer]
            near_face[f['px'][closer]] = i
        elif f['kind'] == 'unknown':
            skip[f['px']] = True
    judged = [i for i, f in enumerate(faces) if f['z'] is not None]
    result = {'frame': os.path.basename(path)[:-4], 'level': str(cap['level']), 'lara': [int(x) for x in cap['lara']], 'orders': {}}
    corner = {}
    for i in judged:
        f = faces[i]
        a = (ds.VRAM_FRAME_CMDS + f['slot'] * ds.COMMAND_BYTES) // 2
        c = vram[a + 6:a + 14].astype(np.int32)
        c = np.where(c & 0x8000, c - 65536, c).reshape(4, 2)
        rec = depth[f['slot']]
        z = np.array(f['zs'])
        sure = np.array([not int(rec[q]) & 0xFF & ds.CLIP_UNSURE and z[q] > 0 and abs(c[q][0]) < ds.COORD_UNSURE
                         and abs(c[q][1]) < ds.COORD_UNSURE for q in range(4)])
        corner[i] = view_points(c[sure].astype(float), z[sure], 1.0)
    room_pts = [corner[i] for i in judged if faces[i]['kind'] == 'room']
    if sum(len(p) for p in room_pts) < 12:
        result['error'] = 'too few room corners'
        return result
    focal, rot, cam, fit, moved, lines_clear = world_camera(cap, room_pts)
    result['lines_clear'] = lines_clear
    result['camera'] = [round(float(x), 1) for x in cam]
    result['fit'] = round(fit, 3)
    result['from_captured'] = [round(float(moved[0]), 2), round(float(moved[1]), 2)] + [round(float(x)) for x in moved[2]]
    scale = np.array([1.0 / focal, 1.0 / focal, 1.0])
    world = lambda p: (p * scale) @ rot.T + cam
    cam_col = (int(np.floor(cam[0] / SECTOR)), int(np.floor(cam[2] / SECTOR)))

    def camera_side(line, axis):
        """The column, along one axis, on the camera's side of a column line."""
        return int(line) if cam[axis] > line * SECTOR else int(line) - 1

    def paint(order):
        last = np.full(W * H, -1, np.int32)
        zlast = np.zeros(W * H, np.float32)
        for i, px, z in order:
            last[px] = i
            zlast[px] = z
        wrong = (last >= 0) & ~skip & (zlast > nearest * 1.01 + 4)
        counts = dict.fromkeys(ds.CLASSES, 0)
        at = np.flatnonzero(wrong)
        both, n = np.unique(np.stack([last[at], near_face[at]]), axis=1, return_counts=True) if len(at) else ((), ())
        pairs = {}
        for (i, j), count in zip(np.transpose(both), n):
            a, b = faces[i], faces[j]
            if a['kind'] == 'room':
                c = 'room over room' if b['kind'] == 'room' else 'room over object'
            elif b['kind'] == 'room':
                c = 'object over room'
            else:
                c = 'object, its own faces' if a['inst'] == b['inst'] else 'object over object'
            counts[c] += int(count)
            pairs[a['name'], b['name']] = pairs.get((a['name'], b['name']), 0) + int(count)
        return counts, sorted(([a, b, n] for (a, b), n in pairs.items()), key=lambda x: -x[2])[:8], last, wrong

    drawn = [(i, faces[i]['px'], faces[i]['z']) for i in judged]
    result['orders']['drawn'], result['pairs_drawn'], drawn_last, drawn_wrong = paint(drawn)

    # room faces: each one's box (column, room), and the heights its faces span there
    place = {i: n for n, i in enumerate(judged)}
    box_of, spans, lids = {}, {}, {}
    for i in judged:
        if faces[i]['kind'] != 'room':
            continue
        g = world(corner[i])
        mid = g.mean(axis=0)
        cx, cz = int(np.floor(mid[0] / SECTOR)), int(np.floor(mid[2] / SECTOR))
        n = dc.normal(g)
        if dc.is_wall(n):
            if abs(n[0]) > abs(n[2]):
                cx = camera_side(np.round(mid[0] / SECTOR), 0)
            else:
                cz = camera_side(np.round(mid[2] / SECTOR), 2)
        box = (cx, cz, faces[i]['inst'])
        box_of[i] = box
        if not dc.is_wall(n) and abs(n[1]) > 0:
            # a floor or ceiling: its plane, its corners' box across and along, and the camera's side of it
            lids.setdefault(box, []).append((n, g[0], g[:, 0].min(), g[:, 0].max(), g[:, 2].min(), g[:, 2].max(),
                                             np.sign(n @ (cam - g[0]))))
        t = spans.setdefault(box, [np.inf, -np.inf])
        t[0], t[1] = min(t[0], g[:, 1].min()), max(t[1], g[:, 1].max())
    rooms_seen = {b[2] for b in spans}
    for (cx, cz), rooms in level.columns.items():
        for room, (top, bottom) in rooms.items():
            if (cx, cz, room) in spans or room in rooms_seen:       # a room not on the frame may be the other of a flipped pair
                t = spans.setdefault((cx, cz, room), [np.inf, -np.inf])
                t[0], t[1] = min(t[0], top), max(t[1], bottom)
    by_column = {}
    for (cx, cz, room), t in spans.items():
        by_column.setdefault((cx, cz), []).append((room, t[0], t[1]))

    def away(top, bottom):
        """How far in height a span lies from the camera."""
        return 0.0 if top <= cam[1] <= bottom else min(abs(cam[1] - top), abs(cam[1] - bottom))

    def key(col, height, kind, i):
        return (-(abs(col[0] - cam_col[0]) + abs(col[1] - cam_col[1])), col[0], col[1], -height, kind, place[i])

    def order(cut):
      pieces = []
      for i in judged:
          f = faces[i]
          if f['kind'] == 'room':
              cx, cz, room = box_of[i]
              pieces.append((key((cx, cz), away(*spans[cx, cz, room]), 0, i), i, f['px'], f['z']))
              continue
          px = f['px']
          g = world(view_points(np.stack([px % W, px // W], axis=-1).astype(float), (f['z'] + f['zfar']) / 2, 1.0))
          gc = world(corner[i])
          if not cut:         # the face whole, where its middle lies
              g[:] = gc.mean(axis=0)
          if len(gc) == 4:        # every corner known: no pixel lies outside them
              for axis in (0, 1, 2):
                  lo, hi = gc[:, axis].min() + EDGE, gc[:, axis].max() - EDGE
                  g[:, axis] = np.clip(g[:, axis], min(lo, hi), max(lo, hi)) if lo < hi else (lo + hi) / 2
          cx = np.floor(g[:, 0] / SECTOR).astype(np.int64)
          cz = np.floor(g[:, 2] / SECTOR).astype(np.int64)
          kind = 2
          for axis, col in ((0, cx), (2, cz)):
              line = np.round(gc[:, axis].mean() / SECTOR)
              if np.abs(gc[:, axis] - line * SECTOR).max() < ON_LINE:
                  col[:] = camera_side(line, axis)
                  kind = 1        # as a wall of that column: before the objects standing in it
          both = cx * 65536 + cz
          for u in np.unique(both):
              m = both == u
              c = (int(cx[m][0]), int(cz[m][0]))
              y = g[m, 1]
              left = np.ones(len(y), bool)
              sub_px, sub_z = px[m], f['z'][m]
              for room, top, bottom in sorted(by_column.get(c, []), key=lambda b: b[2] - b[1]):
                  inside = left & (y >= top - INSIDE) & (y <= bottom + INSIDE)
                  if not inside.any():
                      continue
                  left &= ~inside
                  # the part past one of the box's floor or ceiling faces, from the camera: before the room's faces
                  past = np.zeros(len(y), bool)
                  gm = g[m]
                  for n, p0, x0, x1, z0, z1, side in lids.get((c[0], c[1], room), []):
                      over = inside & (gm[:, 0] >= x0 - 1) & (gm[:, 0] <= x1 + 1) & (gm[:, 2] >= z0 - 1) & (gm[:, 2] <= z1 + 1)
                      past |= over & (((gm - p0) @ n) * side < -PAST * np.linalg.norm(n))
                  if (inside & past).any():
                      pieces.append((key(c, away(top, bottom), -1, i), i, sub_px[inside & past], sub_z[inside & past]))
                  inside &= ~past
                  if inside.any():
                      pieces.append((key(c, away(top, bottom), kind, i), i, sub_px[inside], sub_z[inside]))
              if left.any():      # inside no box: by its own height, before a box as far
                  pieces.append((key(c, float(np.abs(y[left] - cam[1]).mean()), -1, i), i, sub_px[left], sub_z[left]))
      pieces.sort(key=lambda p: p[0])
      return pieces

    whole = order(False)
    result['orders']['whole'], result['pairs_whole'], _, _ = paint([p[1:] for p in whole])
    pieces = order(True)
    result['orders']['boxes'], result['pairs_boxes'], boxes_last, boxes_wrong = paint([p[1:] for p in pieces])
    if debug is not None:
        debug.update(cap=cap, faces=faces, drawn_last=drawn_last, drawn_wrong=drawn_wrong, pieces=pieces,
                     boxes_last=boxes_last, boxes_wrong=boxes_wrong, world=world, corner=corner, box_of=box_of,
                     spans=spans, cam=cam, near_face=near_face, judged=judged)
    return result


def picture(d, v, out):
    """As drawn | in the box order | what changed."""
    from PIL import Image
    from vdp1 import rgb
    faces, cap = d['faces'], d['cap']
    by_slot = {f['slot']: i for i, f in enumerate(faces)}
    v.load_vram(cap['vram'].tobytes())
    v.reset()
    v.fb[:] = 0
    ret = ctypes.c_int32(-1)
    addr, guard = 0, 0
    colour = {}
    top = np.full(W * H, -1, np.int32)
    while addr >= 0 and guard < 0x10000:
        guard += 1
        word = int(v.vram[addr])
        if word & 0x8000:
            break
        nxt, cost = v.step(addr, ret)
        addr = nxt
        i = by_slot.get((cost.addr * 8 - ds.VRAM_FRAME_CMDS) // ds.COMMAND_BYTES)
        if i is not None and not word & 0x4000 and (word & 0xF) < 8:
            px = faces[i]['px']
            full = np.zeros(W * H, np.uint16)
            full[px] = v.fb[:H, :W][px // W, px % W]
            colour[i] = full
            top[px] = i
    drawn_fb = v.fb[:H, :W].copy()
    col = np.zeros(W * H, np.uint16)
    for _, i, px, z in d['pieces']:
        col[px] = colour[i][px]
    new_fb = drawn_fb.reshape(-1).copy()
    # only where the judged face left on top is what the eye sees: sprites and see-through faces stay
    swap = (d['boxes_last'] != d['drawn_last']) & (top == d['drawn_last'])
    new_fb[swap] = col[swap]
    a = rgb(drawn_fb, W, H).copy()
    b = rgb(new_fb.reshape(H, W), W, H).copy()
    differ = (a != b).any(axis=2).reshape(-1)
    m = b.copy()
    flat = m.reshape(-1, 3)
    flat[differ] = (255, 255, 0)
    flat[differ & d['drawn_wrong'] & ~d['boxes_wrong']] = (0, 255, 0)
    flat[d['boxes_wrong'] & ~d['drawn_wrong']] = (255, 0, 0)
    gap = np.zeros((H, 4, 3), np.uint8)
    both = np.concatenate([a, gap, b, gap, m], axis=1)
    Image.fromarray(both).resize((both.shape[1] * 2, H * 2), Image.NEAREST).save(out)


def score(a):
    v = ds.Vdp1(dll=ds.VDP1LIB)
    if a.pictures:
        os.makedirs(a.pictures, exist_ok=True)
    total = {}
    for folder in a.dirs:
        for path in sorted(glob.glob(f'{folder}/*.npz')):
            d = {}
            cap = np.load(path)
            ds.mesh_names(str(cap['level']), cap['index'])       # loads the level
            r = score_frame(path, v, d)
            name = f'{os.path.basename(os.path.dirname(path))}_{os.path.basename(path)[:-4]}'
            if 'error' in r:
                print(f'{name}: {r["error"]}', flush=True)
                continue
            with open(path[:-4] + '.boxes.json', 'w') as f:
                json.dump(r, f)
            t = {k: sum(c.values()) for k, c in r['orders'].items()}
            for k, n in t.items():
                total[k] = total.get(k, 0) + n
            print(f'{name}: drawn {t["drawn"]}, whole {t["whole"]}, boxes {t["boxes"]}; fit {r["fit"]}, from the captured camera {r["from_captured"]}')
            print(f'    drawn {r["pairs_drawn"][:3]}')
            print(f'    boxes {r["pairs_boxes"][:3]}', flush=True)
            if a.pictures:
                picture(d, v, f'{a.pictures}/{name}.png')
    print('all:', total)


def why(a):
    """A frame's biggest wrong pairs in the box order, piece against piece: where each lies and its place in the order."""
    v = ds.Vdp1(dll=ds.VDP1LIB)
    for path in a.dirs:
        cap = np.load(path)
        ds.mesh_names(str(cap['level']), cap['index'])
        d = {}
        r = score_frame(path, v, d)
        faces, pieces = d['faces'], d['pieces']
        print(path, 'camera', r['camera'], 'column', [int(r['camera'][0] // 1024), int(r['camera'][2] // 1024)])
        piece_at = np.full(W * H, -1, np.int32)
        for n, (_, i, px, z) in enumerate(pieces):
            piece_at[px] = n
        first = {}
        for n, (_, i, px, z) in enumerate(pieces):
            first.setdefault(i, n)
        at = np.flatnonzero(d['boxes_wrong'])
        under = d['near_face'][at]
        both, count = np.unique(np.stack([piece_at[at], under]), axis=1, return_counts=True) if len(at) else (np.zeros((2, 0), int), [])
        for c, n, j in sorted(zip(count, both[0], both[1]), reverse=True)[:a.top]:
            k, i, px, z = pieces[n]
            g = d['world'](view_points(np.stack([px % W, px // W], axis=-1).astype(float), z, 1.0))
            print(f'  {c} px: {faces[i]["name"]} piece, order key {k[:5]}, x {g[:, 0].min():.0f}..{g[:, 0].max():.0f} '
                  f'y {g[:, 1].min():.0f}..{g[:, 1].max():.0f} z {g[:, 2].min():.0f}..{g[:, 2].max():.0f}')
            uk = pieces[first[j]][0]
            ug = d['world'](d['corner'][j])
            print(f'       over {faces[j]["name"]}, order key {uk[:5]}' + (f', box {d["box_of"][j]} span {[round(float(x)) for x in d["spans"][d["box_of"][j]]]}' if j in d['box_of'] else '')
                  + f', corners {np.round(ug).astype(int).tolist()}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('score', 'why'))
    ap.add_argument('dirs', nargs='+')
    ap.add_argument('--pictures')
    ap.add_argument('--top', type=int, default=4)
    a = ap.parse_args()
    {'score': score, 'why': why}[a.what](a)


if __name__ == '__main__':
    main()
