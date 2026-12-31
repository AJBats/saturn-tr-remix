"""How wrong a frame's draw order is, counted in pixels, on frames the game itself made; and what another order
would make of the same frame.

    make disc BUILD=build/ds_NAME DEPTH_STUDY=1 [START_LEVEL=... | REPLAY=...]
    python -I tools/depthstudy.py capture build/ds_NAME NAME --from F [--to F] --every N [--replay FILE]
    python -I tools/depthstudy.py score NAME [NAME ...] [--png] [--rel 0.01] [--abs 4]

A DEPTH_STUDY build keeps, beside each room or mesh face's command, its corners' depths (renderer/faces.h
gDepthStudy) and who made which commands (STEPWISE's marks). capture runs the disc in a private Mednafen and, at
each frame asked for, takes the list as frameUpload is about to send it (the depths, the marks) and VDP1's memory
as the plot starts, into build/depthstudy/NAME/FRAME.npz.

score draws each list a command at a time with the Mednafen fork's own VDP1 code (tools/crunch/vdp1lib, the
library tools/stepwise.py builds), so the pixels a command writes are exact, see-through texels left out. A
face's depth at a pixel comes from the plane through its corners (1 / z is straight across the frame). A pixel
is wrong when the face painted last lies behind the nearest face written there by more than the allowance
(--rel of the depth plus --abs units), each face's depth taken a pixel either way on the frame in its favour
(a face seen nearly edge on changes depth fast, and VDP1's lines run a pixel past its true edge). Wrong pixels are counted by what was painted over what:

    room over room          two room faces
    room over object        a room face over a mesh that is nearer
    object over room        a mesh over a nearer room face
    object, its own faces   two faces of one item
    object over object      two items

Left out: fills and black polygons with no depth (behind everything on purpose), see-through commands (shadows).
A pixel written by anything else with no depth (a sprite, a shimmer, a face with corners held at the near plane
or clamped) isn't judged; the report says how many.

Each frame is scored as drawn, and again in other orders made here from the same faces:
    today    16-unit buckets; in one the rooms' faces as made, then the meshes' the last made first, or in a
             cutscene's level by their depth to a unit, ties as made (checked against the frame as drawn)
    retail   one unit of depth for both, ties as made (rooms before meshes)
    old      16-unit buckets, rooms before meshes in one, each the last made first
"""
import argparse
import bisect
import ctypes
import glob
import json
import os
import re
import struct
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'crunch'))
from vdp1 import Vdp1                   # noqa: E402
import trsat                            # noqa: E402

NM = ROOT + '/toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe'
OUT = ROOT + '/build/depthstudy'
VDP1LIB = ROOT + '/build/stepwise/vdp1lib.dll'
DATA = ROOT + '/external_resources/disc/files/DATA'
W, H = 352, 224
MAX_CMDS = 1792
STEP_MARKS = 512
COMMAND_BYTES = 32
VRAM_FRAME_CMDS = 0x60
FACE_ROOM_BYTES = 112
OT_SHIFT, OT_LAST = 4, 1279
CLIP_UNSURE = 0xE0      # a corner nearer than the plane, behind the camera, or held near the frame: not where its depth says
COORD_UNSURE = 1000     # ... or clamped to VDP1's coordinates
PARALLELOGRAM, V0_AT_D = 0xE0, 2    # a fourth corner's shade that marks a triangle's record (renderer/facesmesh.s)
CLASSES = ('room over room', 'room over object', 'object over room', 'object, its own faces', 'object over object')


def symbols(elf):
    syms = {}
    for line in subprocess_run([NM, '-C', elf]).splitlines():
        p = line.split(None, 2)
        if len(p) == 3:
            syms.setdefault(p[2], int(p[0], 16))
    return syms


def subprocess_run(cmd):
    import subprocess
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def symbol(syms, name):
    return next(a for s, a in syms.items() if s == name or s.startswith(name + '('))


def level_ids():
    s = open(ROOT + '/openlara/common.h', encoding='latin-1').read()
    body = s[s.index('enum LevelID'):]
    body = body[body.index('{') + 1:body.index('}')]
    return re.findall(r'\b(LVL_\w+)', body)


def level_file(lvl_id):
    name = lvl_id.replace('LVL_TR1_', '')
    name = 'CUT' + name[4:] if name.startswith('CUT_') else name if name == 'GYM' else 'LEVEL' + name
    return name if os.path.exists(f'{DATA}/{name}.SAT') else None


def capture(disc, name, first, last, every, replay):
    """A frame every 'every' vertical blanks from first to last, or to the replay's end. A whole run's replay is a
    window in the build (tools/replay.py), kept written ahead of the game as tools/replaycheck.py does."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('capture', ROOT + '/tools/capture.py')    # not tools/crunch's
    cap = importlib.util.module_from_spec(spec)
    sys.modules['capture'] = cap
    spec.loader.exec_module(cap)
    out = f'{OUT}/{name}'
    os.makedirs(out, exist_ok=True)
    elf = f'{ROOT}/{disc}/0MAIN.elf'
    syms = symbols(elf)
    ids = level_ids()
    m = cap.Mednafen(f'{ROOT}/{disc}/disc/tomb.cue', f'ds{name}', fast=True, life=12 * 3600)
    window = cursor = None
    if replay:
        import replay as replay_file
        import replaycheck
        raw = cap.symbols(elf)
        table = raw.get('_kReplay', [])
        cursor = cap.symbol(raw, '_gReplayMaster')
        if table and table[0][1] == replay_file.WINDOW * 4:
            window = replaycheck.Window(replay, table[0][0])
    pairs = len(window.pairs) if window else 0
    try:
        m.send('deterministic', 'deterministic', 10)
        frame, due, before = 0, first, None
        while due <= last:
            frame = min(due, frame + 240)
            m.send(f'run_to_frame {frame}', 'done run_to_frame', 1800)
            if window:
                at = m.word(cursor)
                if pairs <= at < pairs + replay_file.WINDOW:
                    print(f'{name}: the replay ended by vertical blank {frame}', flush=True)
                    break
                if at < pairs:      # (before the program has cleared its memory it reads anything)
                    window.fill(m, at)
            flowing = m.read(syms['render::gStepHead'], 8)
            drawing, before = flowing != before, flowing
            if frame < due:
                continue
            due += every
            if not drawing:         # a video, a loading screen: no list to wait for
                print(f'{name} {frame}: no frame drawn', flush=True)
                continue
            try:
                m.send(f'breakpoint {syms["render::frameUpload()"]:08X}', 'ok breakpoint', 10)
                m.send('run', 'break pc=', 20)
                depth = m.read(syms['render::gDepthStudy'], MAX_CMDS * 16)
                marks = m.read(syms['render::gStepMarks'], STEP_MARKS * 8 * 2)
                heads = m.read(syms['render::gStepHead'], 8)
                level = m.word(syms['gLevelID'])
                store_at = m.word(syms['gMeshStore'])
                header = struct.unpack('>8I', m.read(store_at, 32))
                index = m.read(store_at + header[4], header[1] * 2)
                m.send('breakpoint_clear', 'breakpoint', 10)
                m.send(f'breakpoint {symbol(syms, "plotStart"):08X}', 'ok breakpoint', 10)
                m.send('run', 'break pc=', 20)
                vram = m.read(0x25c00000, 0x80000)
            except SystemExit:      # no list this while: a video, a loading screen
                m.send('breakpoint_clear', 'breakpoint', 10)
                print(f'{name} {frame}: no frame drawn', flush=True)
                continue
            m.send('breakpoint_clear', 'breakpoint', 10)
            np.savez_compressed(f'{out}/{frame:07d}.npz', vram=np.frombuffer(vram, np.uint8), depth=np.frombuffer(depth, '>u4'),
                                marks=np.frombuffer(marks, '>u4'), heads=np.frombuffer(heads, '>u4'),
                                index=np.frombuffer(index, '>u2'), level=ids[level] if level < len(ids) else '',
                                cmds_at=syms['render::gFrameCmds'])
            print(f'{name} {frame}: {ids[level] if level < len(ids) else level}', flush=True)
    finally:
        m.quit()


_levels = {}


def mesh_names(level_id, index):
    """A mesh store record's model, by name."""
    if level_id not in _levels:
        f = level_file(level_id) if level_id else None
        _levels[level_id] = trsat.load(DATA, f) if f else None
    lvl = _levels[level_id]
    names = {}
    if lvl is None:
        return names
    s = open(ROOT + '/openlara/common.h', encoding='latin-1').read()
    body = s[s.index('#define ITEM_TYPES(E)'):]
    types = re.findall(r'E\(\s*(\w+)\s*\)', body[:body.index('\n\n')])
    for m in lvl.models:
        name = types[m['type']] if m['type'] < len(types) else f'model {m["type"]}'
        for mesh in range(m['start'], m['start'] + m['count']):
            if mesh < len(index):
                names.setdefault(int(index[mesh]), 'LARA' if name.startswith('LARA') else name)
    for st in lvl.static_meshes:
        if st['mesh'] < len(index):
            names.setdefault(int(index[st['mesh']]), f'static {st["id"]}')
    return names


def owners(cap):
    """slot -> (kind, instance): kind 'room', 'object', 'fill' or 'other'; instance a number the faces of one room
    or one item share, and its name."""
    cmds_at = int(cap['cmds_at'])
    marks = cap['marks'].reshape(2, STEP_MARKS, 2)
    lists = []
    for k in (0, 1):
        got, above = [], 1 << 30
        head = int(cap['heads'][k])
        for j in range(head - 1, max(head - STEP_MARKS, -1), -1):
            cmd, who = (int(x) for x in marks[k][j % STEP_MARKS])
            slot = ((cmd & 0x07FFFFFF) - (cmds_at & 0x07FFFFFF)) // COMMAND_BYTES
            if slot > above or slot < 0:
                break
            got.append((slot, who))
            above = slot
        lists.append(got[::-1])
    rooms, draws = lists
    names = mesh_names(str(cap['level']), cap['index'])
    room_slots = [r[0] for r in rooms]
    draw_slots = [d[0] for d in draws]
    # the draws of one item follow one another, its meshes in the model's order
    instance, inst_name, last_mesh = [], [], None
    n = 0
    for slot, who in draws:
        name = names.get(who & 0xFFFF) if who >> 24 == 2 else None
        if not inst_name or name != inst_name[-1] or name is None or (who & 0xFFFF) <= last_mesh:
            inst_name.append(name)
            n += 1
        instance.append(n - 1)
        last_mesh = who & 0xFFFF

    def owner(slot):
        if draw_slots and slot >= draw_slots[0]:
            i = bisect.bisect_right(draw_slots, slot) - 1
            who = draws[i][1]
            if who >> 24 == 3:
                return 'fill', -1, 'fill'
            return 'object', 10000 + instance[i], inst_name[instance[i]] or f'draw type {(who >> 16) & 0xFF}'
        if room_slots and slot >= room_slots[0]:
            who = rooms[bisect.bisect_right(room_slots, slot) - 1][1]
            return 'room', who & 0xFFFF, f'room {who & 0xFFFF}'
        return 'other', -1, 'the frame'

    return owner, (draw_slots[0] if draw_slots else MAX_CMDS)


def plane(xy, z, sure):
    """1 / z as a x + b y + c through the corners: from the three sure corners spanning the most of the frame."""
    pts = [i for i in range(4) if sure[i]]
    # a triangle's parallelogram: its fourth corner on the frame is no vertex
    if 3 in pts and z[3] == z[2] and tuple(xy[3]) != tuple(xy[2]):
        pts.remove(3)
    best, tri = 0.0, None
    for a in range(len(pts)):
        for b in range(a + 1, len(pts)):
            for c in range(b + 1, len(pts)):
                i, j, k = pts[a], pts[b], pts[c]
                area = abs((xy[j][0] - xy[i][0]) * (xy[k][1] - xy[i][1]) - (xy[k][0] - xy[i][0]) * (xy[j][1] - xy[i][1]))
                if area > best:
                    best, tri = area, (i, j, k)
    if tri is None or best < 2:
        return None
    m = np.array([[xy[i][0], xy[i][1], 1.0] for i in tri])
    return np.linalg.solve(m, np.array([1.0 / z[i] for i in tri]))


def faces_of(cap, v):
    """The frame's commands in the order drawn: each one's pixels, and its depth at them where it has one."""
    owner, draw_first = owners(cap)
    depth = cap['depth'].reshape(MAX_CMDS, 4)
    v.load_vram(cap['vram'].tobytes())
    v.reset()
    fb = v.fb
    fb[:] = 0
    ret = ctypes.c_int32(-1)
    addr, guard = 0, 0
    out = []
    while addr >= 0 and guard < 0x10000:
        guard += 1
        word = int(v.vram[addr])
        if word & 0x8000:
            break
        kind = word & 0xF
        mask = None
        if not word & 0x4000 and kind < 8:
            before = fb.copy()
            for sentinel in (0xFC1F, 0x83E0):
                fb[:] = sentinel
                v.step(addr, ctypes.c_int32(ret.value))
                got = fb[:H, :W] != sentinel
                mask = got if mask is None else mask | got
            fb[:] = before
        at = addr
        nxt, cost = v.step(addr, ret)
        addr = nxt
        if mask is None:
            continue
        px = np.flatnonzero(mask).astype(np.int32)
        if not len(px):
            continue
        c = [int(x) for x in v.vram[at:at + 0x10]]
        slot = (cost.addr * 8 - VRAM_FRAME_CMDS) // COMMAND_BYTES
        okind, inst, name = owner(slot)
        mode = c[2]
        face = {'slot': slot, 'px': px, 'kind': okind, 'inst': inst, 'name': name, 'z': None, 'list': 1 if slot >= draw_first else 0}
        rec = depth[slot] if 0 <= slot < MAX_CMDS else np.zeros(4, np.uint32)
        if mode & 0x0101:               # mesh, shadow or half transparent: see-through
            face['kind'] = 'through'
        elif not rec.any():
            black = kind == 4 and (c[3] & 0x7FFF) == 0
            face['kind'] = 'fill' if okind == 'fill' or black else 'unknown'
        else:
            z = [int(r) >> 16 for r in rec]
            z = [x - 65536 if x & 0x8000 else x for x in z]
            clip = [int(r) & 0xFF for r in rec]
            xy = [(c[6 + 2 * i] - 65536 if c[6 + 2 * i] & 0x8000 else c[6 + 2 * i],
                   c[7 + 2 * i] - 65536 if c[7 + 2 * i] & 0x8000 else c[7 + 2 * i]) for i in range(4)]
            sure = [not clip[i] & CLIP_UNSURE and z[i] > 0 and abs(xy[i][0]) < COORD_UNSURE and abs(xy[i][1]) < COORD_UNSURE
                    for i in range(4)]
            mark = int(rec[3]) >> 8 & 0xFF
            if mark >= PARALLELOGRAM:       # kept as v0, x, y, y; drawn x, p, y, v0 or v0, x, p, y (facesmesh.s)
                v0, x, y = z[:3]
                a, b, c = clip[:3]
                fourth = max(1, x + y - v0)
                if mark & V0_AT_D:
                    z, clip = [x, fourth, y, v0], [b, CLIP_UNSURE, c, a]
                else:
                    z, clip = [v0, x, fourth, y], [a, b, CLIP_UNSURE, c]
                sure = [not clip[i] & CLIP_UNSURE and z[i] > 0 and abs(xy[i][0]) < COORD_UNSURE
                        and abs(xy[i][1]) < COORD_UNSURE for i in range(4)]
            face['zs'] = z
            face['xy'] = xy
            good = [z[i] for i in range(4) if sure[i]]
            if len(good) < 3:
                face['kind'] = 'unknown'
            else:
                p = plane(xy, z, sure)
                if p is None:
                    near = far = np.full(len(px), float(np.mean(good)), np.float32)
                else:
                    # a pixel either way on the frame: VDP1's lines don't stop at a face's true edge
                    w = p[0] * (px % W) + p[1] * (px // W) + p[2]
                    slack = abs(p[0]) + abs(p[1])
                    near = (1.0 / np.maximum(w + slack, 1e-6)).astype(np.float32)
                    far = (1.0 / np.maximum(w - slack, 1e-6)).astype(np.float32)
                face['z'] = np.clip(near, min(good), max(good))
                face['zfar'] = np.clip(far, min(good), max(good))
        out.append(face)
    return out


def orders(faces, by_depth):
    """The judged faces' places in each order: the frame's own, and those made here."""
    judged = [i for i, f in enumerate(faces) if f['z'] is not None]

    def key(f):
        zs = f['zs']
        return max(zs) if f['list'] == 0 else (sum(zs) & 0xFFFFFFFF) >> 2

    def bucket(i):
        return min(max(key(faces[i]) >> OT_SHIFT, 0), OT_LAST)

    def place(i):       # a mesh face's, within its bucket
        return key(faces[i]) & ((1 << OT_SHIFT) - 1) if faces[i]['list'] else 0

    if by_depth:
        today = sorted(judged, key=lambda i: (-bucket(i), faces[i]['list'], -place(i), faces[i]['slot']))
    else:
        today = sorted(judged, key=lambda i: (-bucket(i), faces[i]['list'], -faces[i]['slot'] if faces[i]['list'] else faces[i]['slot']))
    retail = sorted(judged, key=lambda i: (-key(faces[i]), faces[i]['list'], faces[i]['slot']))
    old = sorted(judged, key=lambda i: (-bucket(i), faces[i]['list'], -faces[i]['slot']))
    return {'drawn': judged, 'today': today, 'retail': retail, 'old': old}


def score(faces, order, nearest, near_face, skip, rel, absolute):
    """Wrong pixels by class, the faces painted in order; and where they are."""
    last = np.full(W * H, -1, np.int32)
    zlast = np.zeros(W * H, np.float32)
    for i in order:
        f = faces[i]
        last[f['px']] = i
        zlast[f['px']] = f['z']
    wrong = (last >= 0) & ~skip & (zlast > nearest * (1 + rel) + absolute)
    counts = dict.fromkeys(CLASSES, 0)
    pairs = {}
    at = np.flatnonzero(wrong)
    both, n = np.unique(np.stack([last[at], near_face[at]]), axis=1, return_counts=True) if len(at) else ((), ())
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
    return counts, wrong, pairs


def score_frame(path, v, rel, absolute, png):
    cap = np.load(path)
    faces = faces_of(cap, v)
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
    result = {'frame': os.path.basename(path)[:-4], 'level': str(cap['level']), 'commands': len(faces),
              'lara': [int(x) for x in cap['lara']] if 'lara' in cap else None,     # tools/depthsoak.py's
              'judged': int(((near_face >= 0) & ~skip).sum()), 'unjudged': int(skip.sum()), 'orders': {}}
    made = orders(faces, '_CUT_' in str(cap['level']))
    result['today_is_drawn'] = made['today'] == made['drawn']
    for name, order in made.items():
        counts, wrong, pairs = score(faces, order, nearest, near_face, skip, rel, absolute)
        result['orders'][name] = counts
        if name == 'drawn':     # what was painted over what, the most pixels first
            result['pairs'] = sorted(([a, b, n] for (a, b), n in pairs.items()), key=lambda x: -x[2])[:12]
            ys, xs = np.nonzero(wrong.reshape(H, W))
            result['box'] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None
        if png and name in ('drawn', 'retail'):
            from PIL import Image
            from vdp1 import rgb
            v.load_vram(cap['vram'].tobytes())
            v.reset()
            v.fb[:] = 0
            v.plot()
            img = rgb(v.fb, W, H).copy()
            img[wrong.reshape(H, W)] = (255, 0, 255)
            Image.fromarray(img).save(f'{path[:-4]}_{name}.png')
    return result


def report(results):
    names = list(results[0]['orders'])
    n = len(results)
    print(f'{n} frames; pixels judged a frame {sum(r["judged"] for r in results) / n:.0f} of {W * H}, not judged '
          f'{sum(r["unjudged"] for r in results) / n:.0f}; "today" made here is the order drawn in '
          f'{sum(r["today_is_drawn"] for r in results)} of {n}')
    print(f'wrong pixels a frame          ' + ''.join(f'{x:>10s}' for x in names))
    for c in CLASSES:
        print(f'  {c:26s}  ' + ''.join(f'{sum(r["orders"][x][c] for r in results) / n:10.1f}' for x in names))
    print(f'  {"all":26s}  ' + ''.join(f'{sum(sum(r["orders"][x].values()) for r in results) / n:10.1f}' for x in names))
    for limit in (50, 200):
        print(f'  frames with {limit}+ wrong'.ljust(30) + ''.join(
            f'{sum(sum(r["orders"][x].values()) >= limit for r in results):10d}' for x in names))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('capture')
    c.add_argument('disc')
    c.add_argument('name')
    c.add_argument('--from', dest='first', type=int, required=True)
    c.add_argument('--to', dest='last', type=int, default=1 << 30)
    c.add_argument('--every', type=int, default=30)
    c.add_argument('--replay', help="the replay the disc was built with, when it is a whole run's (a window in the build)")
    s = sub.add_parser('score')
    s.add_argument('names', nargs='+')
    s.add_argument('--png', action='store_true')
    s.add_argument('--rel', type=float, default=0.01)
    s.add_argument('--abs', dest='absolute', type=float, default=4)
    args = ap.parse_args()
    if args.cmd == 'capture':
        capture(args.disc, args.name, args.first, args.last, args.every, args.replay)
        return
    v = Vdp1(dll=VDP1LIB)
    for name in args.names:
        results = [score_frame(p, v, args.rel, args.absolute, args.png) for p in sorted(glob.glob(f'{OUT}/{name}/*.npz'))]
        json.dump(results, open(f'{OUT}/{name}/scores.json', 'w'))
        print(f'== {name}')
        report(results)


if __name__ == '__main__':
    main()
