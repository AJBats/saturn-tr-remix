"""The whole game's frame headroom, level by level, for builds side by side (OPEN_ISSUES 398).

    make disc BUILD=build/ps_NAME REPLAY=build/bot/CHAIN.rpl PERF_SOAK=1 FMV=saturn
    python -I tools/perfsoak.py run build/ps_NAME build/bot/CHAIN.rpl NAME [--workers 8] [--levels LEVEL5,LEVEL7A]
    python -I tools/perfsoak.py report NAME [NAME ...]
    python -I tools/perfsoak.py tables NAME
    python -I tools/perfsoak.py where NAME [NAME ...] --level LEVEL5 [--top 12]

A replay build with PERF_SOAK (saturn/main.cpp) counts, for the level being played, every frame's spare time on
the master (its wait for the next tick: what is left of the frame once its own work, its waits on the slave and on
VDP1 are done), that spare with its wait on VDP1 added back (the CPUs' own margin, were VDP1 as quick as it needs
to be), and the vertical blanks from one tick to the next (2 is 30 fps), plus the 16 tightest frames' ticks.

Every level starts at once. The host (host/host.cpp CARRY=1, HOST_LOGIC or the main checkout's build/host/logic)
replays the chain in a couple of minutes and prints, as each level loads, what the run had then (openlara/game.h
ReplayCarry), kept in build/perfsoak/carries/CHAIN.txt with Lara's place every 30 ticks. A worker per level boots
the disc, stops it at replayCarryPoint (saturn/main.cpp), writes that level's carry and plays the level from
there to its end, the chain's pairs kept written ahead in the build's window (tools/replaycheck.py), with the
calibrated timing and the instruction cache modelled (ss.dbg_cem full, as tools/frameprof.py profiles); the Caves
start from boot. A level replayed from its carry plays as in the whole run, tick for tick (the host's check of
every play level of the bot's chain; cutscenes part only in the menu after their film). The longest levels go
first; the longest (the Colosseum, about an hour) sets the time. Each level's counts go to
build/perfsoak/NAME/LEVEL.json, with a timeline: every STEP vertical blanks, the tick and how many frames since
the last read had under 2 ms of CPU margin, under 2 ms of spare, and took more than two vertical blanks; and
LEVEL_frames.npy, every frame of the level (saturn/main.cpp PerfFrame, read from its ring at each step): the tick,
the frame's length, the master's wait for the tick, its waits on VDP1 and on the slave, VDP1's list, the slave's
work, in FRT ticks (tools/satsample.py sets them beside the Saturn's).

Mednafen's VDP1 runs slower than the Saturn's (memory: review-spots, the Saturn's 0.8 of Mednafen's), so frames
held up by VDP1 look tighter than they are; the CPUs' margin leaves VDP1 out. Speeds from here are Mednafen's:
the places it finds go to the Saturn to be measured.

The report sets each level's numbers side by side: frames, the spare at the 1st, 5th and 50th percentile, the share
of frames under 2 and 5 ms of spare, the CPUs' margin at the 1st and 5th, the share of frames longer than two
vertical blanks. `where` lists a level's worst stretches by CPU-tight frames, with the tick and where Lara was.
"""
import argparse
import glob
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from maintree import MAIN  # noqa: E402
import depthsoak  # noqa: E402
import depthstudy as ds  # noqa: E402
import replay as replay_mod  # noqa: E402

# (a worktree has no toolchain of its own: the main checkout's beside it, as capture.py finds it)
if not os.path.exists(ds.NM):
    ds.NM = os.path.join(MAIN, 'toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe')

OUT = os.path.join(ROOT, 'build', 'perfsoak')
STEP = 240
CHECKPOINT_SECONDS = 120     # between the states a run to --save-at can go on from
IDLE = 30000            # a worker with no frame counted for this long ends
# the renderer's fixed tables (saturn/render.cpp gPerfTablesLeft, in its order) and their sizes; the last two are no
# tables but rooms left out of a frame, for want of vertices or of a copy of their geometry (fewest left: minus how many)
TABLES = (('calls', 384), ('items', 64), ('given meshes', 48), ('draws', 256), ('statics', 128), ('shadows', 32),
          ('sprite faces', 256), ('flashes', 4), ('hinted', 192), ('rooms', 64), ('room vertices', 3328),
          ('room commands', 0), ('mesh commands', 0), ('rooms: no vertices', 0), ('rooms: no copy', 0))
BIN_TICKS = 112         # the counts' bins: 112 FRT ticks of 128 cycles, half a millisecond
BINS = 72
TIGHT_BINS = 4          # under 2 ms
SOAK = struct.Struct('>2I72I72I8I16I16I')   # saturn/main.cpp PerfSoak
VRAM = struct.Struct('>H8B10H')              # saturn/render.cpp VramFrame (VRAM_STUDY builds, tools/vramstudy.py)
FRAME = struct.Struct('>I6H')               # saturn/main.cpp PerfFrame: tick (vertical blanks in its top byte), span,
RING = 256                                  # spare, vdp1Wait, slaveWait, vdp1, slave (FRT ticks); gPerfRing's frames
MS = 128 / 28636.36     # an FRT tick in ms
PLACE_EVERY = 30        # ticks between the places kept from the host's records
FIRST_LEVEL = 'LEVEL1'  # the chain's start: from boot


def path(p):
    return os.path.abspath(p).replace(os.sep, '/')


def wsl(p):
    p = os.path.abspath(p).replace(os.sep, '/')
    return f'/mnt/{p[0].lower()}{p[2:]}'


def symbol(disc, name, needed=True):
    out = subprocess.run([ds.NM, f'{disc}/0MAIN.elf'], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        p = line.split()
        if len(p) == 3 and p[2] == name:
            return int(p[0], 16)
    if not needed:
        return None
    sys.exit(f'{disc}/0MAIN.elf has no {name}: build it with PERF_SOAK=1 from a tree with the level carry (61755fa)')


def timed_home(name, untimed=False):
    """A Mednafen home whose settings model the instruction cache (the trace home's, ss.dbg_cem full)."""
    home = os.path.join(ROOT, 'build', f'{name}_home')
    seed = os.path.join(ROOT, 'build', 'trace_home')
    os.makedirs(home, exist_ok=True)
    if not os.path.exists(os.path.join(home, 'firmware')):
        shutil.copytree(os.path.join(seed, 'firmware'), os.path.join(home, 'firmware'))
    cfg = open(os.path.join(seed, 'mednafen.cfg'), encoding='utf-8', errors='replace').read()
    if not untimed:
        cfg = cfg.replace('ss.dbg_cem auto', 'ss.dbg_cem full')
    if not untimed and 'ss.dbg_cem full' not in cfg:
        sys.exit('the trace home has no ss.dbg_cem line to set')
    open(os.path.join(home, 'mednafen.cfg'), 'w', encoding='utf-8').write(cfg)


def carries_file(replay):
    return os.path.join(OUT, 'carries', os.path.splitext(os.path.basename(replay))[0] + '.txt')


def make_carries(replay):
    """The host's replay of the chain: each level's carry line and Lara's place every PLACE_EVERY ticks."""
    out = carries_file(replay)
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(replay):
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    host = os.environ.get('HOST_LOGIC', os.path.join(MAIN, 'build', 'host', 'logic'))
    cmd = ['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', wsl(MAIN), '--', 'env', f'REPLAY={wsl(replay)}', 'CARRY=1', 'REC=1',
           'EVERY=100000000', 'qemu-ppc', wsl(host), wsl(os.path.join(ROOT, 'build', 'data')), '-', '0']
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    kept = []
    for line in proc.stdout:
        if line.startswith('carry '):
            kept.append(line)
        elif line.startswith('rec '):
            p = line.split()
            if int(p[1]) % PLACE_EVERY == 0:      # rec TICK level L room R pos X Y Z
                kept.append(f'place {p[1]} {p[3]} {p[5]} {p[7]} {p[8]} {p[9]}\n')
    if proc.wait() or not any(k.startswith('carry ') for k in kept):
        sys.exit(f'the host printed no carry: is {host} built from a tree with the level carry (61755fa)?')
    with open(out + '.tmp', 'w', newline='\n') as f:
        f.writelines(kept)
    os.replace(out + '.tmp', out)
    return out


def read_carries(replay):
    """{level name: (tick, level id, seed logic, seed draw, progress bytes)} and [(tick, level, room, x, y, z)]."""
    carries, places = {}, []
    for line in open(carries_file(replay)):
        p = line.split()
        if p[0] == 'carry':
            carries[p[2]] = (int(p[1]), int(p[3]), int(p[4], 16), int(p[5], 16), bytes.fromhex(p[6]))
        elif p[0] == 'place':
            places.append(tuple(int(v) for v in p[1:]))
    return carries, places


def pair_at(window, tick):
    """The pair holding tick, and the tick it starts at."""
    first = 0
    for i, (n, _) in enumerate(window.pairs):
        if tick < first + n:
            return i, first
        first += n
    return len(window.pairs), first


def checkpoint(out, a, i):
    return os.path.join(out, f'{a.level}_checkpoint{i}').replace(os.sep, '/')


def save_checkpoint(m, out, a, i, written):
    """A run to --save-at, to go on from if it is stopped: two states in turn, a state's note written once it is whole."""
    base = checkpoint(out, a, i)
    if os.path.exists(base + '.json'):
        os.replace(base + '.json', base + '.old')
    m.send(f'save_state {base}.mcs', 'ok save_state', 120)
    with open(base + '.tmp', 'w') as f:
        json.dump(dict(state=base + '.mcs', written=written, time=time.time(), disc=disc_mark(a), size=os.path.getsize(base + '.mcs')), f)
    os.replace(base + '.tmp', base + '.json')


def disc_mark(a):
    """A state holds its disc's program: only that very build and replay go on from it."""
    with open(f'{a.disc}/0MAIN.BIN', 'rb') as f, open(a.replay, 'rb') as g:
        return f'{zlib.crc32(f.read()):08x}{zlib.crc32(g.read()):08x}'


def newest_checkpoint(out, a):
    found = []
    for i in range(2):
        try:
            with open(checkpoint(out, a, i) + '.json') as f:
                note = json.load(f)
        except (OSError, ValueError):
            continue
        if note['disc'] == disc_mark(a) and os.path.exists(note['state']) and os.path.getsize(note['state']) == note['size']:
            found.append(note)
    return max(found, key=lambda n: n['time'], default=None)


def worker(a):
    cap, syms, cursor, replay_ring, window, replay_file = depthsoak.tools(a.disc, a.replay)
    soak = symbol(a.disc, '_gPerfSoak')
    ring, ring_at = symbol(a.disc, '_gPerfRing'), symbol(a.disc, '_gPerfRingAt')
    tables_at, tables = symbol(a.disc, '_gPerfTables', False), {}
    kept, taken, lost = [], 0, 0      # each frame's record (saturn/main.cpp PerfFrame), as the ring had it
    vram, vram_at = symbol(a.disc, '_gVramRing', False), symbol(a.disc, '_gVramRingAt', False)
    vkept, vtaken, vlost = [], 0, 0   # a VRAM_STUDY build's frames (saturn/render.cpp VramFrame)
    ids = ds.level_ids()
    carries, _ = read_carries(a.replay)
    carry = carries.get(a.level)
    firsts, t = [], 0
    for n, _ in window.pairs:
        firsts.append(t)
        t += n
    tag = f'ps{a.name}W{a.level}'
    timed_home(tag, a.untimed)
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', tag, fast=True, life=12 * 3600)     # a level, under load
    out = os.path.join(OUT, a.name)
    os.makedirs(out, exist_ok=True)
    try:
        m.send('deterministic', 'deterministic', 10)
        resumed = newest_checkpoint(out, a) if a.save_at else None
        # stopped where the game is about to start, its memory set up (from boot, the level and cursor are
        # anything before that), and there written the level's carry if it isn't the chain's start
        if not resumed:
            m.send(f'breakpoint {symbol(a.disc, "_replayCarryPoint"):08X}', 'ok breakpoint', 10)
            m.send('run', 'break pc=', 600)
        if resumed:
            m.send(f'load_state {resumed["state"]}', 'ok load_state', 120)
            window.written = resumed['written']
            window.fill(m, m.word(cursor))
            mine, taken = m.word(syms['gLevelID']), m.word(ring_at)
            print(f'going on from {resumed["state"]}', flush=True)
        elif carry:
            tick, level, seed_logic, seed_draw, progress = carry
            at, first = pair_at(window, tick)
            data = struct.pack('>7I', 1, level, tick, at, first, seed_logic & 0xFFFFFFFF, seed_draw & 0xFFFFFFFF) + progress
            m.send(f'poke {symbol(a.disc, "_gReplayCarry"):x} ' + ' '.join(f'{b:02x}' for b in data), 'ok poke', 30)
            window.written = at
            window.fill(m, at)
            mine = level
        else:
            mine = ids.index('LVL_TR1_1')
        m.send('breakpoint_clear', 'breakpoint', 10)
        if not resumed:
            m.send(f'poke {soak:x} ff ff ff ff', 'ok poke', 30)    # another level: the counts start again
        checkpoints, checkpoint_at = 0, time.time()
        if vram:
            vtaken = m.word(vram_at)    # this level's frames from here
        pairs = len(window.pairs)
        frame, frames, idle, last, prev = 0, 0, 0, None, None
        timeline = []
        pictures = os.path.join(out, 'replaycheck_pictures')
        if a.pictures:
            os.makedirs(pictures, exist_ok=True)
        next_picture = ((carry[0] if carry else 0) // a.pictures + 1) * a.pictures if a.pictures else None

        def newest_tick():
            import replaycheck
            data = m.read(replay_ring, replaycheck.REC.size * replaycheck.RING)
            return max(replaycheck.REC.unpack_from(data, i * replaycheck.REC.size)[0] for i in range(replaycheck.RING))

        while idle < IDLE:
            step = STEP
            if next_picture is not None:
                # near a picture's tick: up to it a vertical blank at a time, then PICTURE_RUN pictures from the
                # one it shows up in (tools/replaycheck.py --pictures: tools/replaypics.py sets two soaks' side
                # by side)
                newest = newest_tick()
                if newest >= next_picture - STEP // 2:
                    while newest < next_picture:
                        near = max(1, 2 * (next_picture - newest) - 2)      # a tick takes two at the least
                        m.send(f'frame_advance {near}', 'done frame_advance', 600)
                        frame += near
                        newest = newest_tick()
                    import replaycheck
                    for k in range(a.picture_run):
                        shot = os.path.join(pictures, f'tick_{next_picture:07}_{k}.png').replace(os.sep, '/')
                        m.send(f'screenshot {shot}', 'screenshot', 30)
                        m.send('frame_advance 1', 'done frame_advance', 600)
                        frame += 1
                    next_picture += a.pictures
                    step = STEP // 4
            m.send(f'frame_advance {step}', 'done frame_advance', 3600)
            frame += step
            if a.save_at and newest_tick() >= a.save_at:
                state = os.path.join(out, f'{a.level}_{a.save_at}.mcs').replace(os.sep, '/')
                window.fill(m, m.word(cursor))
                m.send(f'save_state {state}', 'ok save_state', 120)
                print(f'saved a state at tick {newest_tick()}: {state}', flush=True)
                return
            at = m.word(cursor)
            if at >= pairs or m.word(syms['gLevelID']) != mine:
                break
            window.fill(m, at)
            if a.save_at and time.time() - checkpoint_at > CHECKPOINT_SECONDS:
                save_checkpoint(m, out, a, checkpoints % 2, window.written)
                checkpoints, checkpoint_at = checkpoints + 1, time.time()
            raw = m.read(soak, SOAK.size)
            written = m.word(ring_at)
            if written > taken:
                data = m.read(ring, RING * FRAME.size)
                lost += max(written - taken - RING, 0)
                for i in range(max(taken, written - RING), written):
                    kept.append(FRAME.unpack_from(data, (i % RING) * FRAME.size))
                taken = written
            if vram:
                vw = m.word(vram_at)
                if vw > vtaken:
                    data = m.read(vram, RING * VRAM.size)
                    vlost += max(vw - vtaken - RING, 0)
                    for i in range(max(vtaken, vw - RING), vw):
                        vkept.append(VRAM.unpack_from(data, (i % RING) * VRAM.size))
                    vtaken = vw
            got = SOAK.unpack(raw)
            if got[0] == mine:
                last = raw
                if tables_at:
                    t = struct.unpack(f'>{3 * len(TABLES)}I', m.read(tables_at, 12 * len(TABLES)))
                    tables = {n: [(t[3 * k] ^ 1 << 31) - (1 << 31), t[3 * k + 1], t[3 * k + 2], size]
                              for k, (n, size) in enumerate(TABLES)}
                idle = 0 if got[1] != frames else idle + STEP
                frames = got[1]
                if prev is not None and frames > prev[1]:
                    spare = sum(got[2:2 + TIGHT_BINS]) - sum(prev[2:2 + TIGHT_BINS])
                    cpu = sum(got[2 + BINS:2 + BINS + TIGHT_BINS]) - sum(prev[2 + BINS:2 + BINS + TIGHT_BINS])
                    slow = sum(got[2 + 2 * BINS + 2:10 + 2 * BINS]) - sum(prev[2 + 2 * BINS + 2:10 + 2 * BINS])
                    timeline.append([firsts[min(at, pairs - 1)], frames - prev[1], cpu, spare, slow])
                prev = got
            else:
                idle += STEP
            print(f'{frame}: {ids[mine] if mine < len(ids) else mine} {frames} frames', flush=True)
    finally:
        m.quit()
    if last is None:
        print('no frames counted', flush=True)
        return
    v = SOAK.unpack(last)
    rec = dict(tables=tables,
               level=ids[mine] if mine < len(ids) else str(mine), start=a.level, frames=v[1],
               spare=list(v[2:2 + BINS]), cpu=list(v[2 + BINS:2 + 2 * BINS]), vblanks=list(v[2 + 2 * BINS:10 + 2 * BINS]),
               tight=sorted(zip(v[10 + 2 * BINS:26 + 2 * BINS], v[26 + 2 * BINS:42 + 2 * BINS])), timeline=timeline)
    json.dump(rec, open(os.path.join(out, f'{a.level}.json'), 'w'))
    import numpy as np
    frames = np.array([k for k in kept if (k[0] & 0xFFFFFF) >= (carry[0] if carry else 0)], dtype=np.uint32).reshape(-1, 7)
    np.save(os.path.join(out, f'{a.level}_frames.npy'), frames)
    print(f'{len(frames)} frames kept frame by frame' + (f', {lost} lost' if lost else ''), flush=True)
    if vram:
        np.save(os.path.join(out, f'{a.level}_vram.npy'), np.array(vkept, dtype=np.uint16).reshape(-1, len(VRAM.unpack(bytes(VRAM.size)))))
        print(f'{len(vkept)} frames of VRAM use kept' + (f', {vlost} lost' if vlost else ''), flush=True)
    print(f'done: {rec["level"]} {rec["frames"]} frames', flush=True)


def run(a):
    make_carries(a.replay)
    carries, _ = read_carries(a.replay)
    starts = sorted([(0, FIRST_LEVEL)] + [(c[0], name) for name, c in carries.items()])
    _, _, runs = replay_mod.read(a.replay)
    end = sum(n for n, _ in runs)
    lengths = {name: (starts[i + 1][0] if i + 1 < len(starts) else end) - t for i, (t, name) in enumerate(starts)}
    levels = sorted(lengths, key=lambda k: -lengths[k])
    if a.levels:
        levels = [k for k in levels if k in a.levels.split(',')]
    me = [sys.executable, '-I', os.path.abspath(__file__)]
    logs = os.path.join(OUT, a.name, 'logs')
    os.makedirs(logs, exist_ok=True)
    running = []
    for k in levels:
        while len(running) >= a.workers:
            time.sleep(10)
            running = [p for p in running if p.poll() is None]
        running.append(subprocess.Popen(me + ['worker', a.disc, a.replay, a.name, k, '--pictures', str(a.pictures),
                                              '--picture-run', str(a.picture_run)] + ['--untimed'] * a.untimed + \
            ['--save-at', str(a.save_at)] * bool(a.save_at),
                                        stdout=open(f'{logs}/{k}.txt', 'w'), stderr=subprocess.STDOUT))
        print(f'worker for {k} ({lengths[k]} ticks)', flush=True)
    for p in running:
        p.wait()
    print('all levels done', flush=True)


def percentile(counts, q):
    """The bin's upper edge in ms below which q of the frames' spare lies."""
    total = sum(counts)
    if not total:
        return None
    need, seen = q * total, 0
    for i, c in enumerate(counts):
        seen += c
        if seen >= need:
            return (i + 1) * BIN_TICKS * MS
    return BINS * BIN_TICKS * MS


def under(counts, ms):
    total = sum(counts)
    k = int(round(ms / (BIN_TICKS * MS)))
    return 100 * sum(counts[:k]) / total if total else None


def load(name):
    out = {}
    for f in sorted(glob.glob(os.path.join(OUT, name, '*.json'))):
        r = json.load(open(f))
        out[r['level']] = r
    return out


def report(a):
    runs = [(n, load(n)) for n in a.names]
    levels = []
    for _, r in runs:
        levels += [k for k in r if k not in levels]
    levels.sort(key=lambda k: ds.level_ids().index(k) if k in ds.level_ids() else 99)
    f = lambda v: '   -' if v is None else f'{v:4.1f}'
    print('spare: the master\'s wait for the next tick, ms (33.3 a frame at 30 fps); cpu: with its wait on VDP1 added back')
    print(f'{"level":13} {"build":8} {"frames":>7}  spare p1   p5  p50  <2ms  <5ms   cpu p1   p5  <2ms  >2vbl')
    for k in levels:
        for n, r in runs:
            if k not in r:
                continue
            x = r[k]
            longer = 100 * sum(x['vblanks'][2:]) / max(1, x['frames'])     # vblanks[i]: frames of i + 1
            print(f'{k:13} {n:8} {x["frames"]:7}  {f(percentile(x["spare"], .01))} {f(percentile(x["spare"], .05))} '
                  f'{f(percentile(x["spare"], .5))} {f(under(x["spare"], 2))}% {f(under(x["spare"], 5))}%   '
                  f'{f(percentile(x["cpu"], .01))} {f(percentile(x["cpu"], .05))} {f(under(x["cpu"], 2))}%  {longer:4.1f}%')


def tables(a):
    """What each of the renderer's fixed tables had left at the least, level by level, and what went over."""
    for name in a.names:
        r = load(name)
        print(f'{name}: the least left of each table (its size), the frames with none')
        for k, (table, size) in enumerate(TABLES):
            row = [(x['tables'][table][0], level[5:], x['tables'][table]) for level, x in r.items() if x.get('tables')]
            if not row:
                sys.exit(f'{name} kept no tables: its build is from before them')
            row.sort()
            over = [f'{level} tick {t[1]}, {t[2]} frames' for _, level, t in row if t[2]]
            print(f'  {table:19} {size or "":>5}  ' + '  '.join(f'{level} {least}' for least, level, _ in row[:5]) +
                  ('   NONE LEFT: ' + '; '.join(over) if over else ''))


def where(a):
    """The level's worst stretches (CPU-tight frames in a minute of play), each run's, with where Lara was."""
    places = None
    for n in a.names:
        r = load(n)
        x = r.get(a.level) or next((v for v in r.values() if v.get('start') == a.level), None)
        if not x:
            print(f'{n}: no {a.level}')
            continue
        if places is None:
            replay = a.replay
            _, places = read_carries(replay)
        line = x['timeline']
        window = 3600 // (STEP // 2)        # a minute of play, in reads
        scored = []
        for i in range(len(line)):
            seg = line[i:i + window]
            scored.append((sum(s[2] for s in seg), sum(s[1] for s in seg), sum(s[4] for s in seg), seg[0][0]))
        scored.sort(reverse=True)
        print(f'{n} {x["level"]}: minutes with the most frames under 2 ms of CPU margin')
        shown = []
        for tight, frames, slow, tick in scored:
            if any(abs(tick - t) < 1800 for t in shown):
                continue
            shown.append(tick)
            p = min(places, key=lambda q: abs(q[0] - tick))
            print(f'  tick {tick:8}: {tight:5} of {frames} frames tight, {slow:4} over 2 vblanks; '
                  f'Lara room {p[2]} at {p[3]} {p[4]} {p[5]}')
            if len(shown) == a.top:
                break


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('run')
    p.add_argument('disc')
    p.add_argument('replay')
    p.add_argument('name')
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--levels', help='only these levels (names as the chain\'s carries have them, LEVEL1 the first)')
    p.add_argument('--save-at', type=int, default=0, help='a worker saves a state once past this tick, and stops')
    p.add_argument('--untimed', action='store_true', help='the instruction cache not modelled: quicker, for pictures')
    p.add_argument('--picture-run', type=int, default=6, help='this many vertical blanks\' pictures each time')
    p.add_argument('--pictures', type=int, default=0, help='pictures at every Nth tick of the chain, to '
                   'build/perfsoak/NAME/replaycheck_pictures (tools/replaypics.py sets two soaks\' side by side)')
    p = sub.add_parser('worker')
    p.add_argument('disc')
    p.add_argument('replay')
    p.add_argument('name')
    p.add_argument('level')
    p.add_argument('--pictures', type=int, default=0)
    p.add_argument('--save-at', type=int, default=0, help='a worker saves a state once past this tick, and stops')
    p.add_argument('--untimed', action='store_true', help='the instruction cache not modelled: quicker, for pictures')
    p.add_argument('--picture-run', type=int, default=6)
    p = sub.add_parser('report')
    p.add_argument('names', nargs='+')
    p = sub.add_parser('tables')
    p.add_argument('names', nargs='+')
    p = sub.add_parser('where')
    p.add_argument('names', nargs='+')
    p.add_argument('--level', required=True)
    p.add_argument('--replay', default=os.path.join(ROOT, 'build', 'bot', 'CHAIN_soak.rpl'))
    p.add_argument('--top', type=int, default=12)
    a = ap.parse_args()
    {'run': run, 'worker': worker, 'report': report, 'tables': tables, 'where': where}[a.cmd](a)


if __name__ == '__main__':
    main()
