"""Issue 311's draw order by sector column, scored on tools/depthsoak.py's captured frames beside the order drawn.

    python -I tools/depthcolumn.py score NAME [--jobs 8] [--only LEVEL] [--limit N]
    python -I tools/depthcolumn.py report NAME
    python -I tools/depthcolumn.py focal NAME

A captured frame holds each face's corners on the screen and their depths, but no camera. The camera's tilt, its
turn and its place inside its own sector column are found from the room faces' corners, which all lie on the
level's grid (1024 across and along, 256 in height): the tilt and turn that put the most corners on grid lines.
Where the camera's column lies in the level isn't needed: the order counts columns from the camera's.

The order scored: columns farthest first, by sectors across plus sectors along from the camera's column; in one
column the room faces (rooms stacked in it the farthest in height first), then the object faces, each kind
among its own as the frame drew them. A wall belongs to the column on the camera's side of it. Object faces two ways:
    face    a face whole, in the column of its middle
    cut     a face cut at the column lines (here pixel by pixel), each piece in its own column
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import depthstudy as ds      # noqa: E402

W, H = ds.W, ds.H
FOCAL = 208.0
CX, CY = 176.0, 112.0
SECTOR, CLICK = 1024.0, 256.0
DEBUG = None     # a dict, to have score_frame leave its working in it


def view_points(xy, z, focal=FOCAL):
    z = np.asarray(z, float)
    return np.stack([(xy[..., 0] - CX) * z / focal, (xy[..., 1] - CY) * z / focal, z], axis=-1)


def best(score, centre, spans):
    """The angle of the highest score: a coarse scan, then finer ones about the best so far."""
    at = centre
    for span, step in spans:
        angles = np.arange(at - span, at + span + step / 2, step)
        at = angles[int(np.argmax([score(a) for a in angles]))]
    return at, score(at)


def camera(pts):
    """From room corners in view space: tilt, turn (degrees), the camera's place in its column, how well they fit."""
    w = 1.0 / np.maximum(pts[:, 2], 512.0)

    def tilted(phi):
        r = np.radians(phi)
        return pts[:, 1] * np.cos(r) - pts[:, 2] * np.sin(r), pts[:, 1] * np.sin(r) + pts[:, 2] * np.cos(r)

    def on_grid(a, pitch):
        return (w * np.exp(2j * np.pi * a / pitch)).sum() / w.sum()

    def turned(phi, theta):
        y, zt = tilted(phi)
        r = np.radians(theta)
        return pts[:, 0] * np.cos(r) + zt * np.sin(r), y, -pts[:, 0] * np.sin(r) + zt * np.cos(r)

    # Corners of faces split near the camera lie on quarter sectors, so the angles are fitted to 256 all three
    # ways. Height alone can fit a wrong tilt well: the best few tilts each get their best turn, and the pair
    # that fits all three ways wins.
    def fit(phi, theta):
        x, y, z = turned(phi, theta)
        return abs(on_grid(x, CLICK)) + abs(on_grid(y, CLICK)) + abs(on_grid(z, CLICK))

    tilts = np.arange(-90.0, 90.5, 1.0)
    by_height = np.array([abs(on_grid(tilted(p)[0], CLICK)) for p in tilts])
    peaks = [k for k in range(len(tilts)) if by_height[k] >= by_height[max(k - 1, 0)] and by_height[k] >= by_height[min(k + 1, len(tilts) - 1)]]
    peaks = sorted(peaks, key=lambda k: -by_height[k])[:6]
    turns = np.arange(0.0, 90.0, 0.5)
    got = (-1.0, 0.0, 0.0)
    for k in peaks:
        phi = tilts[k]
        theta = turns[int(np.argmax([fit(phi, t) for t in turns]))]
        for step in (0.25, 0.05, 0.01):
            for _ in range(3):
                phi = best(lambda p: fit(p, theta), phi, ((step * 4, step),))[0]
                theta = best(lambda t: fit(phi, t), theta, ((step * 4, step),))[0]
        got = max(got, (fit(phi, theta), phi, theta))
    score, phi, theta = got
    x, y, z = turned(phi, theta)
    near = lambda a: np.abs((a + CLICK / 2) % CLICK - CLICK / 2) < 48
    quarter = lambda a: (-np.angle(on_grid(a, CLICK)) * CLICK / (2 * np.pi)) % CLICK
    qx, qz = quarter(x), quarter(z)
    # the fits reported: how well heights sit on their steps (1 = all), and the share of corners within 48 units
    # of a quarter-sector line both ways
    return phi, theta, qx, qz, float(abs(on_grid(y, CLICK))), float((near(x + qx) & near(z + qz)).mean())


def normal(g):
    """A face's normal, not unit length: Newell's sum over its corners."""
    n = np.zeros(3)
    for a, b in zip(g, np.roll(g, -1, axis=0)):
        n += np.cross(a, b)
    return n


def is_wall(n):
    return abs(n[1]) < 0.5 * max(abs(n[0]), abs(n[2]))


def sector_lines(cam, room_faces):
    """Which of the quarter-sector lines are the sectors': the camera fit knows the lines to a quarter (split faces'
    corners lie on quarters). The witnesses: walls, which stand on sector lines whole or split, and faces a whole
    sector long, whose ends are sector lines. Returns the camera with its place in its column, and for each way
    across whether the witnesses were clear."""
    votes = np.zeros((2, 4), int)
    for g in room_faces:
        g = to_grid(g, cam)
        n = normal(g)
        for axis, col in ((0, 0), (1, 2)):
            low, high = g[:, col].min(), g[:, col].max()
            if is_wall(n) and abs(n[col]) > abs(n[2 - col]):
                if high - low < 60:
                    votes[axis][int(np.round(-(low + high) / 2 / CLICK)) % 4] += 1
            elif abs(high - low - SECTOR) < 60:
                votes[axis][int(np.round(-low / CLICK)) % 4] += 1
    out, clear = [], []
    for axis in (0, 1):
        top = np.sort(votes[axis])
        out.append(int(np.argmax(votes[axis])))
        clear.append(bool(top[3] >= 2 and top[3] >= 4 * top[2]))
    return (cam[0], cam[1], (cam[2] + out[0] * CLICK) % SECTOR, (cam[3] + out[1] * CLICK) % SECTOR) + tuple(cam[4:]), clear, votes.tolist()


def to_grid(p, cam):
    """View space to the grid's axes, the camera's column the one from 0 to 1024 both ways; height from the camera."""
    phi, theta, ox, oz = cam[:4]
    r = np.radians(phi)
    y = p[..., 1] * np.cos(r) - p[..., 2] * np.sin(r)
    zt = p[..., 1] * np.sin(r) + p[..., 2] * np.cos(r)
    r = np.radians(theta)
    return np.stack([p[..., 0] * np.cos(r) + zt * np.sin(r) + ox, y, -p[..., 0] * np.sin(r) + zt * np.cos(r) + oz], axis=-1)


def score_frame(path, v, focal=FOCAL):
    cap = np.load(path)
    faces = ds.faces_of(cap, v)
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
    result = {'frame': os.path.basename(path)[:-4], 'dir': os.path.basename(os.path.dirname(path)), 'level': str(cap['level']),
              'lara': [int(x) for x in cap['lara']] if 'lara' in cap else None, 'orders': {}}
    # each judged face's sure corners, in view space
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
        corner[i] = view_points(c[sure].astype(float), z[sure], focal)
    room_pts = [corner[i] for i in judged if faces[i]['kind'] == 'room']
    if sum(len(p) for p in room_pts) < 12:
        result['error'] = 'too few room corners'
        return result
    cam = camera(np.concatenate(room_pts))
    cam, clear, votes = sector_lines(cam, room_pts)
    result['camera'] = [round(float(x), 3) for x in cam]
    result['lines_clear'] = clear
    result['votes'] = votes

    def paint(order):
        """order: (face, pixels, depths) painted one after the other."""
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
        return counts, sorted(([a, b, n] for (a, b), n in pairs.items()), key=lambda x: -x[2])[:8]

    whole = lambda i: (i, faces[i]['px'], faces[i]['z'])
    result['orders']['drawn'], result['pairs_drawn'] = paint([whole(i) for i in judged])

    # each face's column, counted from the camera's
    col, height = {}, {}
    for i in judged:
        g = to_grid(corner[i], cam)
        mid = g.mean(axis=0)
        cx, cz = np.floor(mid[0] / SECTOR), np.floor(mid[2] / SECTOR)
        if faces[i]['kind'] == 'room':
            n = normal(g)
            if is_wall(n):      # the column on the camera's side of its line
                if abs(n[0]) > abs(n[2]):
                    line = np.round(mid[0] / SECTOR)
                    cx = line if cam[2] > line * SECTOR else line - 1
                else:
                    line = np.round(mid[2] / SECTOR)
                    cz = line if cam[3] > line * SECTOR else line - 1
        col[i] = (int(cx), int(cz))
        height[i] = (float(g[:, 1].min()), float(mid[1]), float(g[:, 1].max()))
    # Rooms stacked in one column: the farthest in height first. An object lying past a room's faces in height
    # (under a floor seen from above, over a ceiling seen from below) goes before that room, as the game would
    # know from the item's own room; otherwise after every room of its column.
    spans = {}
    for i in judged:
        if faces[i]['kind'] == 'room':
            lo, mid, hi = height[i]
            t = spans.setdefault(col[i], {}).setdefault(faces[i]['inst'], [lo, hi, 0.0, 0])
            t[0], t[1], t[2], t[3] = min(t[0], lo), max(t[1], hi), t[2] + abs(mid), t[3] + 1
    stacks = {c: sorted(rooms.items(), key=lambda kv: -kv[1][2] / kv[1][3]) for c, rooms in spans.items()}
    place = {i: n for n, i in enumerate(judged)}

    def key(i, c):
        far = abs(c[0]) + abs(c[1])
        stack = stacks.get(c, [])
        if faces[i]['kind'] == 'room':
            at = next((n for n, (room, t) in enumerate(stack) if room == faces[i]['inst']), len(stack))
            return (-far, c[0], c[1], at * 2 + 1, place[i])
        y = height[i][1]
        at = next((n for n, (room, t) in enumerate(stack) if (t[1] > 0 and y > t[1] + 32) or (t[0] < 0 and y < t[0] - 32)), len(stack))
        return (-far, c[0], c[1], at * 2, place[i])

    if DEBUG is not None:
        DEBUG.update(faces=faces, col=col, corner=corner, cam=cam, near_face=near_face, nearest=nearest, skip=skip, key=key, judged=judged)
    by_face = sorted(judged, key=lambda i: key(i, col[i]))
    result['orders']['face'], result['pairs_face'] = paint([whole(i) for i in by_face])

    pieces = []
    for i in judged:
        f = faces[i]
        if f['kind'] == 'room':
            pieces.append((key(i, col[i]), i, f['px'], f['z']))
            continue
        px = f['px']
        z = (f['z'] + f['zfar']) / 2
        g = to_grid(view_points(np.stack([px % W, px // W], axis=-1).astype(float), z, focal), cam)
        cx = np.floor(g[:, 0] / SECTOR).astype(np.int64)
        cz = np.floor(g[:, 2] / SECTOR).astype(np.int64)
        both = cx * 4096 + cz
        for u in np.unique(both):
            m = both == u
            pieces.append((key(i, (int(cx[m][0]), int(cz[m][0]))), i, px[m], f['z'][m]))
    pieces.sort(key=lambda p: p[0])
    if DEBUG is not None:
        DEBUG['pieces'] = pieces
    result['orders']['cut'], result['pairs_cut'] = paint([p[1:] for p in pieces])
    return result


_vdp1 = None


def score_one(job):
    global _vdp1
    path, out = job
    if os.path.exists(out):
        return 0
    if _vdp1 is None:
        _vdp1 = ds.Vdp1(dll=ds.VDP1LIB)
    try:
        result = score_frame(path, _vdp1)
    except Exception as e:
        result = {'frame': os.path.basename(path)[:-4], 'dir': os.path.basename(os.path.dirname(path)), 'error': repr(e)}
    with open(out + '.tmp', 'w') as f:
        json.dump(result, f)
    os.replace(out + '.tmp', out)
    return 1


def score(a):
    from multiprocessing import Pool
    paths = sorted(glob.glob(f'{ds.OUT}/{a.name}_*/*.npz'))
    if a.only:
        paths = [p for p in paths if os.path.dirname(p).endswith('_' + a.only)]
    if a.limit:
        paths = paths[::max(1, len(paths) // a.limit)]
    jobs = [(p, p[:-4] + '.col.json') for p in paths]
    with Pool(a.jobs) as pool:
        done = sum(pool.imap_unordered(score_one, jobs, chunksize=4))
    print(f'{done} frames scored, {len(jobs)} in all', flush=True)


def report(a):
    rows = [json.load(open(p)) for p in sorted(glob.glob(f'{ds.OUT}/{a.name}_*/*.col.json'))]
    bad = [r for r in rows if 'error' in r]
    rows = [r for r in rows if 'error' not in r]
    print(f'{len(rows)} frames scored, {len(bad)} not ({len([r for r in bad if "too few" in r["error"]])} with too few room corners)')
    fits = np.array([r['camera'][4:6] for r in rows])
    for lim in (0.3, 0.5, 0.7):
        print(f'  camera fit under {lim}: height {int((fits[:, 0] < lim).sum())}, across {int((fits[:, 1] < lim).sum())}')
    sure = [r for r in rows if all(r['lines_clear']) and r['camera'][5] >= 0.5]
    for title, pick in (('all frames', rows), ('sector lines found clearly', sure),
                        ('the rest', [r for r in rows if r not in sure])):
        n = len(pick)
        print(f'{title}: {n} frames, wrong pixels in all')
        print(f'  {"":26s}' + ''.join(f'{x:>12s}' for x in ('drawn', 'face', 'cut')))
        for c in ds.CLASSES:
            print(f'  {c:26s}' + ''.join(f'{sum(r["orders"][x][c] for r in pick):12d}' for x in ('drawn', 'face', 'cut')))
        print(f'  {"all":26s}' + ''.join(f'{sum(sum(r["orders"][x].values()) for r in pick):12d}' for x in ('drawn', 'face', 'cut')))
        for limit in (20, 100, 500):
            print(f'  frames with {limit}+ wrong'.ljust(28) + ''.join(
                f'{sum(sum(r["orders"][x].values()) >= limit for r in pick):12d}' for x in ('drawn', 'face', 'cut')))
    # the pairs with the most wrong pixels as drawn (each frame's 8 biggest), and what the column orders leave of them
    pairs = {}
    for r in rows:
        for k, x in enumerate(('drawn', 'face', 'cut')):
            for over, under, n in r['pairs_' + x]:
                level = 'all' if over == under == 'LARA' else r['level'][8:]
                pairs.setdefault((level, over, under), [0, 0, 0])[k] += n
    print('the 25 biggest pairs as drawn: wrong pixels drawn / face / cut')
    for (level, over, under), t in sorted(pairs.items(), key=lambda kv: -kv[1][0])[:25]:
        print(f'  {level:5s} {over[:20]:20s} over {under[:20]:20s} {t[0]:8d} {t[1]:8d} {t[2]:8d}')
    print('the 15 biggest pairs in the cut order')
    for (level, over, under), t in sorted(pairs.items(), key=lambda kv: -kv[1][2])[:15]:
        print(f'  {level:5s} {over[:20]:20s} over {under[:20]:20s} {t[0]:8d} {t[1]:8d} {t[2]:8d}')
    levels = {}
    for r in rows:
        t = levels.setdefault(r['level'][8:], [0, 0, 0, 0])
        t[0] += 1
        for k, x in enumerate(('drawn', 'face', 'cut')):
            t[k + 1] += sum(r['orders'][x].values())
    print('by level: frames, wrong pixels a frame drawn / face / cut')
    for name, t in levels.items():
        print(f'  {name:8s} {t[0]:5d} {t[1] / t[0]:8.1f} {t[2] / t[0]:8.1f} {t[3] / t[0]:8.1f}')


def focal(a):
    """Which focal length puts the room corners on the grid best, over a sample of the frames."""
    paths = sorted(glob.glob(f'{ds.OUT}/{a.name}_*/*.npz'))
    paths = paths[::max(1, len(paths) // 40)]
    v = ds.Vdp1(dll=ds.VDP1LIB)
    for f in (200, 204, 206, 207, 208, 209, 210, 212, 216):
        fits = []
        for p in paths:
            r = score_frame(p, v, float(f))
            if 'camera' in r:
                fits.append(r['camera'][4:6])
        fits = np.array(fits)
        print(f'focal {f}: fit in height {fits[:, 0].mean():.3f}, across {fits[:, 1].mean():.3f}, {len(fits)} frames', flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('what', choices=('score', 'report', 'focal'))
    ap.add_argument('name')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--only')
    ap.add_argument('--limit', type=int)
    a = ap.parse_args()
    {'score': score, 'report': report, 'focal': focal}[a.what](a)


if __name__ == '__main__':
    main()
