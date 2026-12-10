"""Samples of a replay on the Saturn and in Mednafen, the same frames on both (OPEN_ISSUES 398): what the Saturn
takes against Mednafen, to read Mednafen's whole-game soak (tools/perfsoak.py) as the Saturn would play it.

    python -I tools/satsample.py rpl CHAIN CARRIES LEVEL OUT T1,T2,... [--ticks 240]
    python -I tools/satsample.py pick CHAIN CARRIES SOAK_DIR [SOAK_DIR ...] --out PLAN.json
    python -I tools/satsample.py plan PLAN.json CHAIN CARRIES DIR      (DIR/LEVEL.rpl for each level)
    make disc BUILD=build/ss_NAME REPLAY=OUT PERF_SOAK=1 ...
    python -I tools/satsample.py med build/ss_NAME NAME
    python -I tools/satsample.py read PICTURE_OR_VIDEO
    python -I tools/satsample.py trace build/st_NAME NAME [--seconds 24]   (HW_LOG HW_TRACE_AT=1: the trace)
    python -I tools/satsample.py compare DIR [DIR ...]      (every LEVEL_BUILD_sat.json beside its _med.json)
    python -I tools/satsample.py whole --soak BUILD=DIR ... --samples DIR ...

A sample replay (tools/replay.py `samples` line) starts at a level of a chained run (its carry from the host,
tools/perfsoak.py's carries file) and holds the chain's pairs to its last sample's end. The build
(saturn/main.cpp REPLAY_SAMPLES) runs the ticks before each sample alone, nothing drawn, as fast as the CPU
goes, draws REPLAY_SAMPLE_SETTLE ticks to settle, then sums each frame of the sample: the master's own work (its
frame less its waits for the tick, on VDP1 and on the slave), the slave's work, VDP1's list, the waits, the
vertical blanks. After the last sample a page of the sums stays on screen on the trace's playback colour.

`med` plays a sample build in Mednafen (calibrated timing, the instruction cache modelled, as perfsoak) and
reads the sums from memory into build/satsample/NAME.json. `read` reads the page off a picture or a video of the
Saturn (tools/hw.py shot / record), every row checked, into the same form.
"""
import argparse
import json
import os
import re
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

OUT = os.path.join(ROOT, 'build', 'satsample')
SAMPLE = struct.Struct('>15I')     # saturn/main.cpp ReplaySample
FIELDS = ('tick', 'frames', 'slow', 'blanks', 'master', 'slave', 'vdp1', 'vdp1Wait', 'slaveWait', 'spare',
          'masterMost', 'slaveMost', 'vdp1Most', 'tight', 'seed')
SUMS = ('master', 'slave', 'vdp1', 'vdp1Wait', 'slaveWait', 'spare')
MOSTS = ('masterMost', 'slaveMost', 'vdp1Most')
MS = 128 / 28636.36     # an FRT tick in ms


def rpl(a):
    """A level's sample replay: its carry, the samples, the chain's pairs from the carry to the last's end."""
    import replay
    carry = None
    for line in open(a.carries):
        p = line.split()
        if p[0] == 'carry' and p[2] == a.level:
            carry = (int(p[1]), p[4], p[5], p[6])
    if carry is None and a.level != FIRST_LEVEL:
        sys.exit(f'{a.carries}: no carry for {a.level}')
    samples = sorted(int(t) for t in a.samples.split(','))
    start, end = carry[0] if carry else 0, samples[-1] + a.ticks + 60
    _, _, runs = replay.read(a.chain)
    with open(a.out, 'w', newline='\n') as f:
        f.write(f'# tools/satsample.py: {a.level} of {a.chain}\n')
        if carry:
            f.write(f'start {a.level} carry\n')
            f.write(f'carry {carry[0]} {carry[1]} {carry[2]} {carry[3]}\n')
        else:
            f.write(f'start {a.level} newgame\n')
        f.write(f'samples {a.ticks} ' + ' '.join(str(t) for t in samples) + '\n')
        t = 0
        for n, names in runs:
            lo, hi = max(t, start), min(t + n, end)
            if lo < hi:
                f.write(f'{hi - lo} {"+".join(names) or "-"}\n')
            t += n
            if t >= end:
                break
    print(f'{a.out}: {a.level} from tick {start}, {len(samples)} samples, to {end}')


FIRST_LEVEL = 'LEVEL1'      # the chain's start: from boot
PLAY_LEVELS = ['LEVEL1', 'LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A', 'LEVEL7B',
               'LEVEL8A', 'LEVEL8B', 'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C']


def level_spans(chain, carries):
    """{level: (first tick, end tick)} of the chain's play levels."""
    import replay
    starts = [(0, FIRST_LEVEL)]
    for line in open(carries):
        p = line.split()
        if p[0] == 'carry':
            starts.append((int(p[1]), p[2]))
    _, _, runs = replay.read(chain)
    starts.append((sum(n for n, _ in runs), None))
    return {name: (t, starts[i + 1][0]) for i, (t, name) in enumerate(starts[:-1]) if name in PLAY_LEVELS}


def pick(a):
    """Each level's samples from soaks' timelines (tools/perfsoak.py): the two heaviest stretches (frames with
    under 2 ms of CPU margin, and frames past two vertical blanks counted twice, in every soak given), two with
    none of either, two between; each sample's 240 ticks round the stretch's end, apart from each other."""
    spans = level_spans(a.chain, a.carries)
    plan = {}
    for level, (first, end) in spans.items():
        score = {}
        for d in a.soaks:
            path = os.path.join(d, f'{level}.json')
            if not os.path.exists(path):
                continue
            for tick, frames, cpu, spare, slow in json.load(open(path))['timeline']:
                score[tick] = score.get(tick, 0) + cpu + 2 * slow
        ticks = sorted(t for t in score if first + 400 <= t - 120 and t + 600 <= end)
        chosen = []

        def take(candidates, n):
            for t in candidates:
                if len([c for c in chosen if c[1] in (kind,)]) >= n:
                    break
                start = t - 120
                if all(abs(start - c[0]) >= 1200 for c in chosen):
                    chosen.append((start, kind, score[t]))
        kind = 'heavy'
        take(sorted(ticks, key=lambda t: -score[t]), 2)
        kind = 'light'
        light = [t for t in ticks if score[t] == 0]
        # spread over the level's first half, nearer its start for a short run alone
        half = [t for t in light if t < first + (end - first) // 2] or light
        take([half[int(i * len(half) / 4)] for i in (0, 1, 2, 3) if half], 2)
        kind = 'medium'
        mid = sorted((t for t in ticks if score[t] > 0), key=lambda t: score[t])
        mid = mid[len(mid) // 3: 2 * len(mid) // 3] or mid
        mid = sorted(mid)
        take([mid[int(i * len(mid) / 4)] for i in (0, 1, 2, 3) if mid], 2)
        chosen.sort()
        plan[level] = [dict(tick=t, kind=k, score=sc) for t, k, sc in chosen]
        print(f'{level:9} ' + '  '.join(f'{k[0]}{(t - first) / 1800:5.1f}m({sc})' for t, k, sc in chosen))
    json.dump(plan, open(a.out, 'w'), indent=1)
    run_alone = sum(max(c['tick'] for c in v) - spans[k][0] for k, v in plan.items() if v)
    print(f'{a.out}: {sum(len(v) for v in plan.values())} samples; ticks run alone about {run_alone} '
          f'(about {run_alone / 245 / 60:.0f} min on the Saturn at the Colosseum\'s pace)')


def plan_rpls(a):
    """A sample replay for each level of a plan."""
    plan = json.load(open(a.plan))
    os.makedirs(a.dir, exist_ok=True)
    for level, samples in plan.items():
        if not samples:
            continue
        a2 = argparse.Namespace(chain=a.chain, carries=a.carries, level=level, out=os.path.join(a.dir, f'{level}.rpl'),
                                samples=','.join(str(s['tick']) for s in samples), ticks=a.ticks)
        rpl(a2)


def sample_count(build):
    text = open(os.path.join(build, 'gen', 'replay.h')).read()
    return int(re.search(r'#define REPLAY_SAMPLES (\d+)', text).group(1))


def capture_module():
    """tools/capture.py (not tools/crunch's), with the main checkout's nm in a worktree."""
    import importlib.util
    spec = importlib.util.spec_from_file_location('capture', os.path.join(ROOT, 'tools', 'capture.py'))
    cap = importlib.util.module_from_spec(spec)
    sys.modules['capture'] = cap
    spec.loader.exec_module(cap)
    if not os.path.exists(cap.NM):
        cap.NM = os.path.join(ROOT, '..', 'TombRaiderSaturn', 'toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe')
    return cap


def med(a):
    """The sample build in Mednafen: its sums from memory."""
    cap = capture_module()
    import perfsoak
    build = a.build
    raw = cap.symbols(f'{build}/0MAIN.elf')
    count = sample_count(build)
    tag = f'ss{a.name}'
    perfsoak.timed_home(tag)
    m = cap.Mednafen(f'{build}/disc/tomb.cue', tag, fast=True)
    t0 = time.time()
    try:
        m.send('deterministic', 'deterministic', 10)
        m.send(f'breakpoint {cap.symbol(raw, "_replaySamplesDone"):08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 7200)
        data = m.read(cap.symbol(raw, '_gReplaySamples'), SAMPLE.size * count)
        level = m.word(cap.symbol(raw, '_gLevelID'))
        # fog's shade tables, all made (a build whose replay crowds high work RAM would lose some, silently)
        tables = m.word(cap.symbol(raw, '__ZL13rebaseClasses')) if '__ZL13rebaseClasses' in raw else None
        if a.shot:
            m.send('breakpoint_clear', 'breakpoint', 10)
            m.send('frame_advance 30', 'done frame_advance', 600)
            if os.path.exists(a.shot):
                os.remove(a.shot)
            m.send(f'screenshot {os.path.abspath(a.shot).replace(os.sep, "/")}', 'screenshot', 30)
            m.send('frame_advance 2', 'done frame_advance', 60)
            for _ in range(100):
                if os.path.exists(a.shot):
                    break
                time.sleep(0.05)
    finally:
        m.quit()
    samples = [dict(zip(FIELDS, SAMPLE.unpack_from(data, i * SAMPLE.size))) for i in range(count)]
    rec = dict(name=a.name, build=build, level=level, source='mednafen', tables=tables,
               samples=[as_ms(s) for s in samples])
    os.makedirs(OUT, exist_ok=True)
    json.dump(rec, open(os.path.join(OUT, f'{a.name}.json'), 'w'), indent=1)
    print(f'{a.name}: {count} samples in {time.time() - t0:.0f} s' + (f', {tables} shade tables' if tables else ''))
    show(rec)


def as_ms(s):
    """Raw sums as the page shows them: means and the most in ms."""
    n = max(s['frames'], 1)
    out = dict(tick=s['tick'], frames=s['frames'], slow=s['slow'], blanks=s['blanks'], tight=s['tight'],
               seed=s['seed'])
    for k in SUMS:
        out[k] = round(s[k] * MS / n, 2)
    for k in MOSTS:
        out[k] = round(s[k] * MS, 2)
    del out['slaveMost']     # not on the page
    return out


def show(rec):
    print(f'{"tick":>8} {"frames":>6} {"slow":>4} {"master":>6} {"slave":>6} {"vdp1":>6} {"v.wait":>6} {"s.wait":>6} '
          f'{"spare":>6} {"m.most":>6} {"v.most":>6} {"tight":>5} {"seed":>5}')
    for s in rec['samples']:
        print(f'{s["tick"]:8} {s["frames"]:6} {s["slow"]:4} {s["master"]:6.2f} {s["slave"]:6.2f} {s["vdp1"]:6.2f} '
              f'{s["vdp1Wait"]:6.2f} {s["slaveWait"]:6.2f} {s["spare"]:6.2f} {s["masterMost"]:6.2f} '
              f'{s["vdp1Most"]:6.2f} {s["tight"]:5} {s["seed"]:5}')


# The page: 26 rows of 41 characters and a check character (saturn/main.cpp sampleReport).
HEADER = re.compile(r'R (\d{2}) (\d{2}) (\d{7}) *$')
ROW_A = re.compile(r'A(\d) (\d{7}) (\d{3}) (\d{3}) (\d{5}) (\d{4}) (\d{4}) (\d{4}) *$')
ROW_B = re.compile(r'B(\d) (\d{4}) (\d{4}) (\d{4}) (\d{4}) (\d{4}) (\d{3}) (\d{5}) *$')


class SampleReader:
    """The page's rows on a picture, matched against the font (tools/trace.py's reader, this page's columns)."""

    def __init__(self):
        import numpy as np
        import trace as tr
        self.tr = tr
        self.chars = sorted(set(tr.CHECK_DIGITS + 'RABZ '))
        self.glyphs = tr.font_glyphs(self.chars).astype(np.float32)
        self.rect = None
        digits = '0123456789'

        def bars(allowed):
            return np.array([[0 if c in a else 1000 for c in self.chars] for a in allowed], np.float32)

        def row(prefix, widths):
            cols = list(prefix)
            for w in widths:
                cols += [digits] * w + [' ']
            return cols + [' '] * (tr.PAGE_COLUMNS - 1 - len(cols)) + [tr.CHECK_DIGITS]
        self.kinds = [bars(row(['R', ' '], [2, 2, 7])),
                      bars(row(['A', digits, ' '], [7, 3, 3, 5, 4, 4, 4])),
                      bars(row(['B', digits, ' '], [4, 4, 4, 4, 4, 3, 5])),
                      bars(row(['Z'], []))]

    def read(self, img):
        import cv2
        import numpy as np
        tr = self.tr
        if self.rect is None:
            self.rect = tr.find_page(img)
            if self.rect is None:
                return None
        left, top, right, bottom = self.rect
        grey = cv2.cvtColor(img[top:bottom, left:right], cv2.COLOR_BGR2GRAY).astype(np.float32)
        small = cv2.resize(grey, (tr.PAGE_COLUMNS * 8, tr.PAGE_ROWS * 8), interpolation=cv2.INTER_AREA)
        lo, hi = np.percentile(small, 2), np.percentile(small, 98)
        lit = np.clip((small - lo) / max(hi - lo, 1), 0, 1)
        cells = lit.reshape(tr.PAGE_ROWS, 8, tr.PAGE_COLUMNS, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
        misses = ((cells[:, None, :] - self.glyphs[None, :, :]) ** 2).sum(axis=2).reshape(tr.PAGE_ROWS, tr.PAGE_COLUMNS, -1)
        rows = []
        for r in range(tr.PAGE_ROWS):
            # each row read as each kind; the kind whose reading checks and misses least
            best = None
            for k in ([0] if r == 0 else [1, 2, 3]):
                m = misses[r] + self.kinds[k]
                pick = m.argmin(axis=1)
                text = ''.join(self.chars[i] for i in pick)
                score = m[np.arange(len(pick)), pick].sum()
                if tr.row_checked(text) and (best is None or score < best[0]):
                    best = (score, text)
            rows.append(best[1] if best else None)
        return rows


def parse_page(rows):
    """The page's rows as a record, or None if any row is missing."""
    if not rows or rows[0] is None or any(r is None for r in rows):
        return None
    h = HEADER.match(rows[0][:-1])
    if not h:
        return None
    level, count, fast = (int(v) for v in h.groups())
    samples = []
    for i in range(count):
        a, b = ROW_A.match(rows[1 + 2 * i][:-1]), ROW_B.match(rows[2 + 2 * i][:-1])
        if not a or not b:
            return None
        va, vb = [int(v) for v in a.groups()], [int(v) for v in b.groups()]
        samples.append(dict(tick=va[1], frames=va[2], slow=va[3], blanks=va[4], master=va[5] / 100,
                            slave=va[6] / 100, vdp1=va[7] / 100, vdp1Wait=vb[1] / 100, slaveWait=vb[2] / 100,
                            spare=vb[3] / 100, masterMost=vb[4] / 100, vdp1Most=vb[5] / 100, tight=vb[6],
                            seed=vb[7]))
    return dict(level=level, fast_blanks=fast, samples=samples)


def read_source(path):
    """The page from a picture or every picture of a video: the reading most pictures agree on."""
    import collections
    import trace as tr
    reader = SampleReader()
    votes = collections.Counter()
    pictures = 0
    for img in tr.video_frames(path) if not path.lower().endswith(('.png', '.jpg')) else [__import__('cv2').imread(path)]:
        pictures += 1
        rows = reader.read(img)
        rec = parse_page(rows) if rows else None
        if rec is None:
            reader.rect = None
            continue
        votes[json.dumps(rec, sort_keys=True)] += 1
    if not votes:
        return None, pictures
    return json.loads(votes.most_common(1)[0][0]), pictures


def read(a):
    rec, pictures = read_source(a.source)
    if rec is None:
        sys.exit(f'{a.source}: no page read whole in {pictures} pictures')
    rec['source'] = a.source
    if a.name:
        rec['name'] = a.name
        json.dump(rec, open(os.path.join(OUT, f'{a.name}.json'), 'w'), indent=1)
    print(f'{a.source}: level {rec["level"]}, {len(rec["samples"])} samples, {rec["fast_blanks"]} blanks alone')
    show(rec)


def hw(*args):
    import subprocess
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'hw.py')] + list(args), capture_output=True,
                       text=True, cwd=ROOT)
    print(r.stdout[-300:], r.stderr[-300:], flush=True)
    return r.returncode


LOCK = 'satsample'


def sat(a):
    """The sample build on the Saturn: deployed, booted, a picture a second till the page is up, a few of it
    read, the Saturn off."""
    import cv2
    import trace as tr
    build = a.build
    count = sample_count(build)
    os.makedirs(OUT, exist_ok=True)
    shot = os.path.join(OUT, f'{a.name}_sat')
    t0 = time.time()

    def off():
        # a 30 year old machine: never left on after a capture
        hw('lock', LOCK, '--why', 'switching it off')
        hw('power', 'off', '--as', LOCK)
        hw('unlock', LOCK)
    if hw('test', os.path.join(build, 'disc'), '--as', LOCK, '--why', 'replay samples (issue 398)', '--out', shot,
          '--settle', '0', '--shots', '0', '--wait', '30'):
        off()
        sys.exit(1)
    hw('lock', LOCK, '--why', 'waiting for the samples page')
    up, pictures = False, []
    try:
        held = time.time()
        while time.time() - t0 < a.wait:
            if time.time() - held > 300:     # a hold lapses after 15 minutes without a command
                hw('lock', LOCK, '--why', 'waiting for the samples page')
                held = time.time()
            if hw('shot', '--out', shot + '_poll.png') == 0:
                img = cv2.imread(shot + '_poll.png')
                if img is not None and tr.find_page(img) is not None:
                    up = True
                    break
            time.sleep(2)
        print(f'page {"up" if up else "never seen"} at {time.time() - t0:.0f} s', flush=True)
        if up:
            for i in range(4):
                time.sleep(1)
                path = f'{shot}_{i}.png'
                if hw('shot', '--out', path) == 0:
                    pictures.append(path)
    finally:
        off()
    print(f'off at {time.time() - t0:.0f} s', flush=True)
    import collections
    votes = collections.Counter()
    for path in pictures:
        rec, _ = read_source(path)
        if rec:
            votes[json.dumps(rec, sort_keys=True)] += 1
    if not votes:
        sys.exit(f'{a.name}: no page read whole from {len(pictures)} pictures ({shot}_*.png)')
    rec = json.loads(votes.most_common(1)[0][0])
    if len(rec['samples']) != count:
        sys.exit(f'{a.name}: the page holds {len(rec["samples"])} samples, the build {count}')
    rec.update(name=a.name, build=build, source='saturn', pictures=pictures)
    json.dump(rec, open(os.path.join(OUT, f'{a.name}.json'), 'w'), indent=1)
    print(f'{a.name}: {count} samples, read from {votes.most_common(1)[0][1]} of {len(pictures)} pictures, '
          f'{time.time() - t0:.0f} s')
    show(rec)


def load_pairs(dirs):
    """[(level, build, saturn sample, Mednafen sample)] from DIR/LEVEL_BUILD_sat.json and _med.json, the same
    frames on both (their seeds agree), and the samples whose seeds don't."""
    import glob
    pairs, unsynced = [], []
    for d in dirs:
        for sat_path in sorted(glob.glob(os.path.join(d, '*_sat.json'))):
            med_path = sat_path[:-len('_sat.json')] + '_med.json'
            if not os.path.exists(med_path):
                continue
            level, build = os.path.basename(sat_path)[:-len('_sat.json')].rsplit('_', 1)
            sat_rec, med_rec = json.load(open(sat_path)), json.load(open(med_path))
            for s, m in zip(sat_rec['samples'], med_rec['samples']):
                (pairs if s['seed'] == m['seed'] and s['tick'] == m['tick'] else unsynced).append((level, build, s, m))
    return pairs, unsynced


def fit_ratio(xs, ys):
    """y = k x through the origin, least squares; and how far the samples lie from it (the spread of y / x)."""
    import numpy as np
    x, y = np.array(xs), np.array(ys)
    k = float((x * y).sum() / max((x * x).sum(), 1e-9))
    r = y / np.maximum(x, 1e-9)
    return k, float(r.min()), float(r.max())


def compare(a):
    pairs, unsynced = load_pairs(a.dirs)
    if unsynced:
        print(f'{len(unsynced)} samples whose seeds differ (not the same frames): ' +
              ', '.join(f'{lv} {b} {s["tick"]}' for lv, b, s, _ in unsynced))
    print(f'{"level":9} {"build":5} {"tick":>8} | {"master":>13} {"slave":>13} {"vdp1":>13} | {"slow":>7} '
          f'{"spare":>11}   Saturn / Mednafen, ms a frame')
    for level, build, s, m in pairs:
        print(f'{level:9} {build:5} {s["tick"]:8} | {s["master"]:6.2f}/{m["master"]:6.2f} {s["slave"]:6.2f}/{m["slave"]:6.2f} '
              f'{s["vdp1"]:6.2f}/{m["vdp1"]:6.2f} | {s["slow"]:3}/{m["slow"]:3} {s["spare"]:5.2f}/{m["spare"]:5.2f}')
    for build in sorted(set(b for _, b, _, _ in pairs)) + [None]:
        sel = [(s, m) for _, b, s, m in pairs if build is None or b == build]
        if not sel:
            continue
        line = []
        for k in ('master', 'slave', 'vdp1'):
            r, lo, hi = fit_ratio([m[k] for s, m in sel], [s[k] for s, m in sel])
            line.append(f'{k} x{r:.3f} ({lo:.2f}..{hi:.2f})')
        print(f'{build or "all"}: {len(sel)} samples: ' + ', '.join(line))


VBLANK = 3731.3     # FRT ticks in a vertical blank (16.68 ms)


def soak_frames(d, level):
    """A soak's frames of a level (tools/perfsoak.py LEVEL_frames.npy) in ms: tick, master's own work, slave,
    VDP1, the master's waits on VDP1 and on the slave, spare, vertical blanks."""
    import numpy as np
    path = os.path.join(d, f'{level}_frames.npy')
    if not os.path.exists(path):
        return None
    f = np.load(path).astype(np.float64)
    tick, span, spare, vwait, swait, vdp1, slave = f.T
    master = np.maximum(span - spare - vwait - swait, 0)
    return dict(tick=tick.astype(np.int64), master=master * MS, slave=slave * MS, vdp1=vdp1 * MS, vdp1Wait=vwait * MS,
                slaveWait=swait * MS, spare=spare * MS, blanks=np.maximum(np.rint(span / VBLANK), 1))


def frames_at(fr, tick, n=240):
    import numpy as np
    sel = (fr['tick'] >= tick) & (fr['tick'] < tick + n)
    return {k: v[sel] for k, v in fr.items()} if sel.any() else None


class Model:
    """The Saturn's ms from Mednafen's, a component at a time: piecewise straight through the samples' means
    (each build's), and a frame past two vertical blanks when the master's work and its waits on the slave,
    or VDP1's list, pass a limit set so the samples' slow frames come out as the Saturn's."""

    def __init__(self, pairs):
        import numpy as np
        self.maps = {}
        for k in ('master', 'slave', 'vdp1', 'slaveWait'):
            x = np.array([m[k] for s, m in pairs])
            y = np.array([s[k] for s, m in pairs])
            order = np.argsort(x)
            x, y = x[order], y[order]
            # the samples' ratios, smoothed over neighbours in load, as a function of Mednafen's ms
            r = y / np.maximum(x, 0.05)
            w = max(len(x) // 6, 1)
            rs = np.array([np.median(r[max(i - w, 0):i + w + 1]) for i in range(len(r))])
            self.maps[k] = (x, rs)
        self.limit = 33.0

    def ms(self, k, v):
        import numpy as np
        x, rs = self.maps[k]
        return v * np.interp(v, x, rs)

    def predict(self, fr):
        """Each frame's Saturn ms and whether it runs past two vertical blanks."""
        master = self.ms('master', fr['master']) + self.ms('slaveWait', fr['slaveWait'])
        vdp1 = self.ms('vdp1', fr['vdp1'])
        slave = self.ms('slave', fr['slave'])
        return master, slave, vdp1, (master > self.limit) | (vdp1 > self.limit)


def whole(a):
    import numpy as np
    soaks = dict(s.split('=', 1) for s in a.soak)
    pairs, unsynced = load_pairs(a.samples)
    if unsynced:
        print(f'{len(unsynced)} samples not the same frames on both: left out')
    # each sample's soak frames beside its Mednafen sums: the soak plays the same ticks
    print('the soak against the sample discs in Mednafen (master / VDP1 ms, slow frames):')
    used = []
    for level, build, s, m in pairs:
        fr = soak_frames(soaks[build], level) if build in soaks else None
        at = frames_at(fr, s['tick']) if fr is not None else None
        if at is None:
            continue
        soak_mean = {k: float(at[k].mean()) for k in ('master', 'slave', 'vdp1', 'slaveWait')}
        print(f'  {level:9} {build:5} {s["tick"]:8}  soak {soak_mean["master"]:6.2f} {soak_mean["vdp1"]:6.2f} '
              f'{int((at["blanks"] > 2).sum()):3}   disc {m["master"]:6.2f} {m["vdp1"]:6.2f} {m["slow"]:3}')
        used.append((level, build, s, m, at))
    for build in sorted(set(u[1] for u in used)):
        sel = [u for u in used if u[1] == build]
        model = Model([(s, m) for _, _, s, m, _ in sel])
        # the limit that makes the samples' slow frames the Saturn's, all samples together
        best = None
        for limit in np.arange(30.0, 36.01, 0.1):
            model.limit = limit
            err = sum(abs(int(model.predict(at)[3].sum()) - s['slow']) for _, _, s, _, at in sel)
            if best is None or err < best[0]:
                best = (err, limit)
        model.limit = best[1]
        print(f'{build}: limit {model.limit:.1f} ms; slow frames of each sample, Saturn / predicted from the soak:')
        for level, _, s, m, at in sel:
            print(f'  {level:9} {s["tick"]:8} {s["slow"]:4} / {int(model.predict(at)[3].sum()):4}')
        print(f'{build}: each level, the Saturn as the model reads the soak (frames past two vertical blanks, '
              f'master + slave-wait ms at the 99th percentile):')
        for level in PLAY_LEVELS:
            fr = soak_frames(soaks[build], level)
            if fr is None:
                continue
            master, slave, vdp1, slow = model.predict(fr)
            print(f'  {level:9} {len(slow):7} frames  slow {100 * slow.mean():5.1f}%  (Mednafen '
                  f'{100 * (fr["blanks"] > 2).mean():5.1f}%)  master p99 {np.percentile(master, 99):5.1f}  '
                  f'vdp1 p99 {np.percentile(vdp1, 99):5.1f}')


def trace(a):
    """A sample replay built with HW_LOG and HW_TRACE_AT=1 on the Saturn: it ends on the trace's playback (the last
    sample's frames), recorded and read by tools/trace.py video into build/satsample/NAME.json."""
    import subprocess
    import cv2
    import trace as tr
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, a.name)
    t0 = time.time()

    def off():
        hw('lock', LOCK, '--why', 'switching it off')
        hw('power', 'off', '--as', LOCK)
        hw('unlock', LOCK)
    if hw('test', os.path.join(a.build, 'disc'), '--as', LOCK, '--why', 'a replay trace (issue 398)', '--out', out,
          '--settle', '0', '--shots', '0', '--wait', '30'):
        off()
        sys.exit(1)
    hw('lock', LOCK, '--why', "waiting for the trace's playback")
    up, code = False, 1
    try:
        held = time.time()
        while time.time() - t0 < a.wait:
            if time.time() - held > 300:
                hw('lock', LOCK, '--why', "waiting for the trace's playback")
                held = time.time()
            if hw('shot', '--out', out + '_poll.png') == 0:
                img = cv2.imread(out + '_poll.png')
                if img is not None and tr.find_page(img) is not None:
                    up = True
                    break
            time.sleep(2)
        print(f'playback {"up" if up else "never seen"} at {time.time() - t0:.0f} s', flush=True)
        if up:
            code = hw('record', str(a.seconds), '--out', out + '.mkv', '--as', LOCK)
    finally:
        off()
    if code:
        sys.exit(f'{a.name}: no recording')
    r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'trace.py'), 'video', out + '.mkv', '--out',
                        out + '.json'], capture_output=True, text=True)
    print(r.stdout[-4000:], r.stderr[-800:])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('rpl')
    s.add_argument('chain')
    s.add_argument('carries')
    s.add_argument('level')
    s.add_argument('out')
    s.add_argument('samples')
    s.add_argument('--ticks', type=int, default=240)
    s = sub.add_parser('pick')
    s.add_argument('chain')
    s.add_argument('carries')
    s.add_argument('soaks', nargs='+')
    s.add_argument('--out', required=True)
    s = sub.add_parser('plan')
    s.add_argument('plan')
    s.add_argument('chain')
    s.add_argument('carries')
    s.add_argument('dir')
    s.add_argument('--ticks', type=int, default=240)
    s = sub.add_parser('med')
    s.add_argument('build')
    s.add_argument('name')
    s.add_argument('--shot')
    s = sub.add_parser('sat')
    s.add_argument('build')
    s.add_argument('name')
    s.add_argument('--wait', type=int, default=1200, help='seconds from the deploy for the page to come up')
    s = sub.add_parser('compare')
    s.add_argument('dirs', nargs='+')
    s = sub.add_parser('whole')
    s.add_argument('--soak', nargs='+', required=True)
    s.add_argument('--samples', nargs='+', required=True)
    s = sub.add_parser('trace')
    s.add_argument('build')
    s.add_argument('name')
    s.add_argument('--seconds', type=int, default=24)
    s.add_argument('--wait', type=int, default=1800)
    s = sub.add_parser('read')
    s.add_argument('source')
    s.add_argument('--name')
    a = p.parse_args()
    {'rpl': rpl, 'pick': pick, 'plan': plan_rpls, 'med': med, 'sat': sat, 'read': read, 'compare': compare, 'whole': whole, 'trace': trace}[a.cmd](a)


if __name__ == '__main__':
    main()
