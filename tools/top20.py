"""The top 20: the worst depth-order faults of a whole-game run under a sort rule, as pictures to judge by eye, with
a history of every rule and build tried, and a way into any of them.

    python -I tools/top20.py run NAME --rule RULE [--set game3] [--note TEXT]
        Every captured frame of the set (tools/depthsoak.py's, build/depthstudy/SET_*/) painted in RULE's order and
        judged against the true picture; the worst pairs (what was painted over what) grouped into cases; the run
        added to the history. Rules: see RULES below; `drawn` is the order the build itself painted.
    python -I tools/top20.py page
        build/depthstudy/top20/page/index.html: each run's top 20, each case's history across the runs, what a run
        fixed and what it broke.
    python -I tools/top20.py note CASE [--verdict bug|fine|allow] [TEXT]
        The user's call on a case. `fine` and `allow` leave the ranks: the next worst takes the place.
    python -I tools/top20.py go CASE [--tree PATH] [--trigger ITEMS] [--make "VAR=VALUE ..."]
        A window with Lara where she stood in the case's worst frame, facing as she did, flying allowed, in a build
        of PATH's tree as it stands (default: this one), draw hints as that tree ships them. Its doors, blocks and
        creatures are as the level starts them, not as the run had left them: see `go` below.
    python -I tools/top20.py list [RUN]

A case is a pair of names (what was painted, what it was painted over) in a level at a place: the same pair seen
again with Lara within three floor squares is the same case. Cases keep their number for good, so a case fixed by
one rule and broken by the next is the same line in the history. A run ranks its cases by their worst single frame
(pixels wrong in it), not by their sum: sums reward where the bot stood about.

The frames are those of the set's build: a rule here is its order over that build's faces, so it shows what an
order would do, not what hints, wall cuts or new geometry in a later build do. For those, capture a set from the
build (tools/depthsoak.py run) and run `drawn` on it."""
import argparse
import datetime
import glob
import json
import math
import os
import subprocess
import sys
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace(os.sep, '/')
sys.path.insert(0, ROOT + '/tools')
HOME = ROOT + '/build/depthstudy/top20'
FOCAL = 210.0
LEAST = 40              # pixels a pair needs in a frame to count
NEAR = 3072             # Lara within this of a case's place: the same case
SHOWN = 20
LIVE = ('LARA', 'WOLF', 'BEAR', 'BAT', 'RAPTOR', 'REX', 'MUTANT_1', 'CROCODILE', 'RAT_', 'LION', 'PUMA', 'GORILLA',
        'CENTAUR', 'LARSON', 'PIERRE', 'NATLA', 'MR_T', 'SKATER', 'ADAM')
LEVELS = {'LVL_TR1_GYM': ("Lara's Home", 'GYM'), 'LVL_TR1_1': ('Caves', 'LEVEL1'), 'LVL_TR1_2': ('City of Vilcabamba', 'LEVEL2'),
          'LVL_TR1_3A': ('Lost Valley', 'LEVEL3A'), 'LVL_TR1_3B': ('Tomb of Qualopec', 'LEVEL3B'),
          'LVL_TR1_4': ("St. Francis' Folly", 'LEVEL4'), 'LVL_TR1_5': ('Colosseum', 'LEVEL5'),
          'LVL_TR1_6': ('Palace Midas', 'LEVEL6'), 'LVL_TR1_7A': ('The Cistern', 'LEVEL7A'),
          'LVL_TR1_7B': ('Tomb of Tihocan', 'LEVEL7B'), 'LVL_TR1_8A': ('City of Khamoon', 'LEVEL8A'),
          'LVL_TR1_8B': ('Obelisk of Khamoon', 'LEVEL8B'), 'LVL_TR1_8C': ('Sanctuary of the Scion', 'LEVEL8C'),
          'LVL_TR1_10A': ("Natla's Mines", 'LEVEL10A'), 'LVL_TR1_10B': ('Atlantis', 'LEVEL10B'),
          'LVL_TR1_10C': ('The Great Pyramid', 'LEVEL10C')}


def cell_factor(sx, sy):
    """renderer/faces.cpp facesCells (branch sort-distance): the factor of the 8 x 8 cell holding the frame point."""
    cx, cy = min(max(sx, 0) >> 3, 43), min(max(sy, 0) >> 3, 27)
    x, y = cx * 8 + 4 - 176, cy * 8 + 4 - 112
    square = 512 * 512 + (x * x + y * y) * 512 // 210 * 512 // 210
    root = 600
    for _ in range(8):
        root = (root + square // root) >> 1
    return 512 + min(root - 512, 200)


# --- the rules: a frame's judged faces to the order painted -------------------------------------------------------
# Each takes a Frame (below) and returns the judged faces' indices, the first painted first.

def rule_drawn(f):
    return list(f.judged)


def rule_main(f):
    """Main's: a room face by its farthest corner's depth, an object face by its corners' mean depth, 16-unit bins."""
    return f.by(lambda i: f.zfar[i] if f.faces[i]['list'] == 0 else f.zmean[i], True)


def rule_distance(f):
    """Branch sort-distance's (before held to floor): every face by its mean depth times its frame cell's factor."""
    return f.by(lambda i: f.cell[i], True)


def rule_true_distance(f):
    """Every face by its middle's straight-line distance, to the unit: no bins, no shortcut."""
    return f.by(lambda i: f.dist[i], False)


def rule_middles_depth(f):
    """Every face by its corners' mean depth, 16-unit bins."""
    return f.by(lambda i: f.zmean[i], True)


def rule_creatures_depth(f):
    """sort-distance's, but Lara's and creatures' faces by their mean depth."""
    return f.by(lambda i: f.zmean[i] if f.alive(i) else f.cell[i], True)


def rule_creatures_nearer(units):
    def rule(f):
        return f.by(lambda i: f.cell[i] - units if f.alive(i) else f.cell[i], True)
    rule.__doc__ = f"""sort-distance's, with Lara's and creatures' faces sorted as if {units} units nearer (Sonic R's rule for its
    racers: a fixed amount off every character face's number)."""
    return rule


RULES = {'creatures-nearer-256': rule_creatures_nearer(256), 'creatures-nearer-512': rule_creatures_nearer(512),
         'drawn': rule_drawn, 'main': rule_main, 'distance': rule_distance, 'true-distance': rule_true_distance,
         'middles-depth': rule_middles_depth, 'creatures-depth': rule_creatures_depth}


class Frame:
    def __init__(self, path, ds, v):
        import numpy as np
        self.cap = np.load(path)
        self.faces = faces = ds.faces_of(self.cap, v)
        W, H = ds.W, ds.H
        self.nearest = np.full(W * H, np.inf, np.float32)
        self.near_face = np.full(W * H, -1, np.int32)
        self.skip = np.zeros(W * H, bool)
        for i, f in enumerate(faces):
            if f['z'] is not None:
                closer = f['zfar'] < self.nearest[f['px']]
                self.nearest[f['px'][closer]] = f['zfar'][closer]
                self.near_face[f['px'][closer]] = i
            elif f['kind'] == 'unknown':
                self.skip[f['px']] = True
        self.judged = [i for i, f in enumerate(faces) if f['z'] is not None]
        self.zmean = {i: sum(faces[i]['zs']) / 4.0 for i in self.judged}
        self.zfar = {i: float(max(faces[i]['zs'])) for i in self.judged}
        self.dist, self.cell = {}, {}
        for i in self.judged:
            f = faces[i]
            pts = [((x - 176) * z / FOCAL, (y - 112) * z / FOCAL, z) for (x, y), z in zip(f['xy'], f['zs'])]
            self.dist[i] = math.sqrt(sum((sum(p[k] for p in pts) / 4.0) ** 2 for k in range(3)))
            x, y = sum(c[0] for c in f['xy']) >> 5, sum(c[1] for c in f['xy']) >> 5
            x, y = (x if 0 <= x <= 43 else 0 if x < 0 else 43), (y if 0 <= y <= 27 else 0 if y < 0 else 27)
            self.cell[i] = (sum(f['zs']) >> 2) * cell_factor(x * 8, y * 8) >> 9

    def alive(self, i):
        f = self.faces[i]
        return f['list'] == 1 and f['kind'] == 'object' and any(k in f['name'] for k in LIVE)

    def tie(self, i):           # inside a bin: room faces first, as made; then object faces, the last made first
        f = self.faces[i]
        return (f['list'], -f['slot'] if f['list'] else f['slot'])

    def by(self, key, bins):
        if bins:
            return sorted(self.judged, key=lambda i: (-(int(key(i)) >> 4),) + self.tie(i))
        return sorted(self.judged, key=lambda i: (-key(i),) + self.tie(i))

    def pairs(self, order, ds):
        """What was painted over what, wrongly: (over, under) -> pixels and their box; and the pixels."""
        import numpy as np
        W = ds.W
        last = np.full(len(self.nearest), -1, np.int32)
        zlast = np.zeros(len(self.nearest), np.float32)
        for i in order:
            f = self.faces[i]
            last[f['px']] = i
            zlast[f['px']] = f['z']
        wrong = (last >= 0) & ~self.skip & (zlast > self.nearest * 1.01 + 4)
        at = np.flatnonzero(wrong)
        out = {}
        if len(at):
            names = [f['name'] for f in self.faces]
            both = np.stack([last[at], self.near_face[at]])
            for (i, j) in set(map(tuple, both.T)):
                px = at[(both[0] == i) & (both[1] == j)]
                key = (names[i], names[j])
                o = out.setdefault(key, [0, 1 << 30, 1 << 30, -1, -1])
                o[0] += len(px)
                o[1], o[2] = min(o[1], int((px % W).min())), min(o[2], int((px // W).min()))
                o[3], o[4] = max(o[3], int((px % W).max())), max(o[4], int((px // W).max()))
        return out, wrong


def tools():
    import depthstudy as ds
    global _V
    try:
        _V
    except NameError:
        _V = ds.Vdp1(dll=ds.VDP1LIB)
    return ds, _V


def score_one(job):
    path, rule = job
    ds, v = tools()
    try:
        f = Frame(path, ds, v)
    except Exception as e:      # a frame the capture left half written
        return {'error': str(e), 'path': path}
    pairs, wrong = f.pairs(RULES[rule](f), ds)
    cap = f.cap
    return {'dir': os.path.basename(os.path.dirname(path)), 'frame': os.path.basename(path)[:-4], 'level': str(cap['level']),
            'lara': [int(x) for x in cap['lara']] if 'lara' in cap else None, 'wrong': int(wrong.sum()),
            'pairs': [[a, b] + o for (a, b), o in pairs.items() if o[0] >= LEAST // 2]}


def repaint(f, order, ds, v):
    """The frame with its judged faces painted in order, every other command where it was (RGB)."""
    import ctypes
    import numpy as np
    from vdp1 import rgb
    v.load_vram(f.cap['vram'].tobytes())
    v.reset()
    ret = ctypes.c_int32(-1)
    seq, addr, guard = [], 0, 0
    while addr >= 0 and guard < 0x10000:
        guard += 1
        if int(v.vram[addr]) & 0x8000:
            break
        seq.append(addr)
        addr, _ = v.step(addr, ret)
    end = addr
    at = lambda face: (ds.VRAM_FRAME_CMDS + face['slot'] * ds.COMMAND_BYTES) // 2
    place = {a: k for k, a in enumerate(seq)}
    moved = list(seq)
    for old, new in zip(f.judged, order):
        moved[place[at(f.faces[old])]] = at(f.faces[new])
    words = np.array(v.vram[:0x40000], dtype=np.uint16)
    for k, a in enumerate(moved):
        words[a + 1] = (moved[k + 1] if k + 1 < len(moved) else end) // 4
    v.load_vram(words.astype('>u2').tobytes())
    v.reset()
    v.fb[:] = 0
    v.plot()
    return rgb(v.fb, ds.W, ds.H).copy()


def picture(job):
    """A case's frame under a rule, twice the size, the case's wrong pixels in a box; the pixels wrong for the pair."""
    path, rule, over, under, out = job
    from PIL import Image, ImageDraw
    ds, v = tools()
    f = Frame(path, ds, v)
    order = RULES[rule](f)
    pairs, _ = f.pairs(order, ds)
    img = Image.fromarray(repaint(f, order, ds, v)).resize((ds.W * 2, ds.H * 2), Image.NEAREST)
    got = pairs.get((over, under))
    if got and got[0] >= LEAST // 2:
        ImageDraw.Draw(img).rectangle([got[1] * 2 - 6, got[2] * 2 - 6, got[3] * 2 + 7, got[4] * 2 + 7], outline=(255, 0, 255), width=2)
    img.save(out, quality=82)
    return got[0] if got else 0


# --- runs, cases, the history -------------------------------------------------------------------------------------

def load(name, default):
    p = f'{HOME}/{name}'
    return json.load(open(p)) if os.path.exists(p) else default


def save(name, data):
    os.makedirs(os.path.dirname(f'{HOME}/{name}'), exist_ok=True)
    json.dump(data, open(f'{HOME}/{name}', 'w'), indent=1)


def same_place(a, b):
    return a and b and abs(a[0] - b[0]) < NEAR and abs(a[2] - b[2]) < NEAR and abs(a[1] - b[1]) < NEAR // 2


def cases_of(frames):
    """A run's cases: (level, over, under) at a place, each with its worst frame; the worst first."""
    found = []
    for r in frames:
        pos = r['lara'][3:6] if r['lara'] else None
        for over, under, px, x0, y0, x1, y1 in r['pairs']:
            if px >= LEAST:
                found.append({'level': r['level'], 'over': over, 'under': under, 'px': px, 'pos': pos, 'dir': r['dir'],
                              'frame': r['frame'], 'lara': r['lara'], 'box': [x0, y0, x1, y1]})
    found.sort(key=lambda c: -c['px'])
    cases = []
    for c in found:
        for k in cases:
            if k['level'] == c['level'] and k['over'] == c['over'] and k['under'] == c['under'] and same_place(k['pos'], c['pos']):
                k['frames'] += 1
                k['total'] += c['px']
                break
        else:
            cases.append(dict(c, frames=1, total=c['px']))
    return cases


def match(registry, c):
    for cid, k in registry.items():
        if k['level'] == c['level'] and k['over'] == c['over'] and k['under'] == c['under'] and same_place(k['pos'], c['pos']):
            return cid
    return None


def run(a):
    if a.rule not in RULES:
        sys.exit(f'rules: {", ".join(RULES)}')
    paths = sorted(glob.glob(f'{ROOT}/build/depthstudy/{a.set}_*/*.npz'))
    if not paths:
        sys.exit(f'no frames in build/depthstudy/{a.set}_*/')
    if a.frames:
        paths = paths[::max(len(paths) // a.frames, 1)]
    with Pool(a.jobs) as p:
        frames = p.map(score_one, [(x, a.rule) for x in paths], chunksize=8)
    bad = [r for r in frames if 'error' in r]
    frames = [r for r in frames if 'error' not in r]
    cases = cases_of(frames)
    registry = load('cases.json', {})
    shown = 0
    for c in cases:
        cid = match(registry, c)
        verdict = registry[cid].get('verdict') if cid else None
        if cid is None and shown < SHOWN:
            cid = f'C{len(registry) + 1:03d}'
            registry[cid] = {'level': c['level'], 'over': c['over'], 'under': c['under'], 'pos': c['pos'], 'lara': c['lara'],
                             'set': a.set, 'dir': c['dir'], 'frame': c['frame'], 'first': a.name, 'verdict': None, 'note': ''}
        c['case'] = cid
        if cid and verdict not in ('fine', 'allow'):
            shown += 1
    runs = load('runs.json', [])
    runs = [r for r in runs if r['name'] != a.name]
    runs.append({'name': a.name, 'rule': a.rule, 'set': a.set, 'note': a.note or '', 'date': datetime.date.today().isoformat(),
                 'frames': len(frames), 'wrong': sum(r['wrong'] for r in frames), 'cases': len(cases)})
    save('runs.json', runs)
    save('cases.json', registry)
    save(f'runs/{a.name}.json', {'frames': [r for r in frames if r['pairs']], 'cases': cases})
    print(f'{a.name}: {len(frames)} frames ({len(bad)} unreadable), {sum(r["wrong"] for r in frames) / len(frames):.1f} wrong pixels a frame, '
          f'{len(cases)} cases of {LEAST}+ pixels')
    listing(a.name)


def listing(name):
    registry = load('cases.json', {})
    data = load(f'runs/{name}.json', None)
    if data is None:
        sys.exit(f'no run {name}')
    rank = 0
    print(f'{"":4s}{"case":5s} {"level":22s} {"painted":22s} {"over":22s} {"worst":>6s} {"frames":>6s}  frame')
    for c in data['cases']:
        k = registry.get(c['case']) if c['case'] else None
        if k is None or k.get('verdict') in ('fine', 'allow'):
            continue
        rank += 1
        print(f'{rank:3d} {c["case"]:5s} {LEVELS.get(c["level"], (c["level"],))[0][:22]:22s} {c["over"][:22]:22s} {c["under"][:22]:22s} '
              f'{c["px"]:6d} {c["frames"]:6d}  {c["dir"]}/{c["frame"]}')
        if rank == SHOWN:
            break


def pixels_at(data, k):
    """A registry case in a run: its pixels in the case's own frame, and its worst anywhere near."""
    own = 0
    for r in data['frames']:
        if r['dir'] == k['dir'] and r['frame'] == k['frame']:
            own = max([p[2] for p in r['pairs'] if p[0] == k['over'] and p[1] == k['under']], default=0)
            break
    worst = max([c['px'] for c in data['cases'] if c['level'] == k['level'] and c['over'] == k['over']
                 and c['under'] == k['under'] and same_place(k['pos'], c['pos'])], default=0)
    return own, max(worst, own)


def page(a):
    registry = load('cases.json', {})
    runs = load('runs.json', [])
    out = f'{HOME}/page'
    os.makedirs(out + '/pics', exist_ok=True)
    jobs, cases = [], {}
    top = {}
    for r in runs:
        data = load(f'runs/{r["name"]}.json', None)
        r['top'], rank = [], 0
        for c in data['cases']:
            k = registry.get(c['case']) if c['case'] else None
            if k is None or k.get('verdict') in ('fine', 'allow'):
                continue
            rank += 1
            r['top'].append({'case': c['case'], 'rank': rank, 'px': c['px'], 'frames': c['frames']})
            if rank == SHOWN:
                break
        top[r['name']] = data
    listed = {t['case'] for r in runs for t in r['top']} | {cid for cid, k in registry.items() if k.get('verdict')}
    for cid in sorted(listed):
        k = registry[cid]
        level = LEVELS.get(k['level'], (k['level'], ''))[0]
        history = []
        for r in runs:
            if r['set'] != k['set']:
                continue        # another build's frames: its own cases only
            own, worst = pixels_at(top[r['name']], k)
            pic = f'pics/{cid}_{r["name"]}.jpg'
            history.append({'run': r['name'], 'px': own, 'worst': worst, 'pic': pic})
            if not os.path.exists(f'{out}/{pic}') or a.redo:
                jobs.append((f'{ROOT}/build/depthstudy/{k["dir"]}/{k["frame"]}.npz', r['rule'], k['over'], k['under'], f'{out}/{pic}'))
        cases[cid] = {'id': cid, 'level': level, 'over': k['over'], 'under': k['under'], 'room': k['lara'][2] if k['lara'] else None,
                      'tick': k['lara'][0] if k['lara'] else None, 'first': k['first'], 'verdict': k.get('verdict'),
                      'note': k.get('note', ''), 'history': history}
    if jobs:
        with Pool(a.jobs) as p:
            p.map(picture, jobs, chunksize=2)
    with open(f'{out}/data.js', 'w') as f:
        f.write('window.TOP20 = ' + json.dumps({'made': datetime.date.today().isoformat(), 'least': LEAST, 'runs': runs, 'cases': cases}) + ';\n')
    template = ROOT + '/tools/top20.html'
    html = open(template, encoding='utf-8').read().replace('<script src="data.js"></script>',
                                                         '<script>' + open(f'{out}/data.js').read() + '</script>')
    open(f'{out}/index.html', 'w', encoding='utf-8').write(html)
    print(f'{out}/index.html: {len(runs)} runs, {len(cases)} cases, {len(jobs)} pictures made')


def note(a):
    registry = load('cases.json', {})
    if a.case not in registry:
        sys.exit(f'no case {a.case}')
    if a.verdict:
        registry[a.case]['verdict'] = None if a.verdict == 'bug' and not a.text else a.verdict
    if a.text:
        registry[a.case]['note'] = ' '.join(a.text)
    save('cases.json', registry)
    print(a.case, registry[a.case]['verdict'], registry[a.case]['note'])


def go(a):
    """Lara at the case's place in a fresh build of a tree. The level is as it starts: a door the bot had opened is
    shut, a block it had pushed is back, creatures it had killed are alive (--trigger wakes items by number). The
    moment itself, with everything as the run had left it, exists only in the set's own build, where the bot holds
    the pad: tools/depthsoak.py at."""
    registry = load('cases.json', {})
    k = registry.get(a.case)
    if k is None or not k['lara']:
        sys.exit(f'no case {a.case}, or its frame has no place for Lara')
    if k['level'] not in LEVELS:
        sys.exit(f'{k["level"]}: not a level to start in')
    tick, _, room, x, y, z, yaw = k['lara']
    tree = os.path.abspath(a.tree or ROOT).replace(os.sep, '/')
    name = f'top20_{a.case}'
    build = f'{tree}/build/{name}'
    cue = f'{build}/disc/{a.case} {LEVELS[k["level"]][0]} - {k["over"]} over {k["under"]}.cue'.replace("'", '')
    if not os.path.exists(cue):
        if os.path.exists(build):
            sys.exit(f'{build} exists without its disc: look at it first')
        env = dict(os.environ, AT_LEVEL=LEVELS[k['level']][1], AT_ID=k['level'], AT_START=f'{room}@{x}:{y}:{z}',
                   AT_YAW=f'0x{yaw & 0xFFFF:04X}', AT_TRIGGER=a.trigger or '',
                   MAKEFLAGS=f'ER={ROOT}/external_resources TOOLCHAIN={ROOT}/toolchain/gcc-14.2.0 '
                             f'M68K_PREFIX={ROOT}/toolchain/m68k/m68k-apple-macos- FMV=saturn FLY=1 {a.make}')
        os.utime(f'{tree}/saturn/depth_hints.txt')      # the hints made again, whichever file --make names
        script = open(f'{tree}/tools/hwtest.sh').read().replace('external_resources/', f'{ROOT}/external_resources/')
        os.makedirs(f'{tree}/build', exist_ok=True)
        open(f'{tree}/build/hwtest_top20.sh', 'w', newline='\n').write(script)
        print(f'building {tree} with Lara in room {room} of {LEVELS[k["level"]][0]} (a few minutes)', flush=True)
        log = f'{tree}/build/{name}.log'
        with open(log, 'w') as f:
            code = subprocess.call(['sh', 'build/hwtest_top20.sh', 'at'], cwd=tree, env=env, stdout=f, stderr=subprocess.STDOUT)
        text = open(log, errors='replace').read()
        if code or ' error' in text.lower():
            sys.exit(f'the build failed: {log}')
        import shutil
        os.makedirs(f'{build}/disc')
        for e in os.scandir(f'{tree}/build/disc'):
            # the audio tracks mkdisc linked to the retail disc's are linked again; a copy would cost 274 MB a case
            try:
                if os.stat(e.path).st_nlink < 2:
                    raise OSError('written by this build')
                os.link(e.path, f'{build}/disc/{e.name}')
            except OSError:
                shutil.copy2(e.path, f'{build}/disc/{e.name}')
        shutil.copy(f'{tree}/build/0MAIN.elf', build)
        os.rename(f'{build}/disc/tomb.cue', cue)
    # the window: build/play/play.py's (the user's keys, sound, real speed; it stays when this exits)
    sys.exit(subprocess.call([sys.executable, '-I', ROOT + '/build/play/play.py', name], env=dict(os.environ, PLAY_CUE=cue)))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('run')
    s.add_argument('name')
    s.add_argument('--rule', required=True)
    s.add_argument('--set', default='game3')
    s.add_argument('--note')
    s.add_argument('--jobs', type=int, default=8)
    s.add_argument('--frames', type=int, help='about this many frames of the set, evenly: a quick look')
    s = sub.add_parser('page')
    s.add_argument('--jobs', type=int, default=8)
    s.add_argument('--redo', action='store_true', help='every picture again')
    s = sub.add_parser('note')
    s.add_argument('case')
    s.add_argument('--verdict', choices=('bug', 'fine', 'allow'))
    s.add_argument('text', nargs='*')
    s = sub.add_parser('go')
    s.add_argument('case')
    s.add_argument('--tree')
    s.add_argument('--trigger')
    s.add_argument('--make', default='', help='more for make, as VAR=VALUE ... (a trial tree: DEPTH_HINTS=build/no_hints.txt)')
    s = sub.add_parser('list')
    s.add_argument('run', nargs='?')
    a = p.parse_args()
    if a.cmd == 'list':
        runs = load('runs.json', [])
        if a.run:
            listing(a.run)
        else:
            for r in runs:
                print(f'{r["name"]:24s} {r["rule"]:18s} {r["date"]}  {r["wrong"] / r["frames"]:7.1f} wrong pixels a frame  {r["note"]}')
    else:
        {'run': run, 'page': page, 'note': note, 'go': go}[a.cmd](a)


if __name__ == '__main__':
    main()
