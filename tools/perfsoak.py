"""The whole game's frame headroom, level by level, for builds side by side (OPEN_ISSUES 398).

    make disc BUILD=build/ps_NAME REPLAY=build/bot/CHAIN.rpl PERF_SOAK=1 FMV=saturn
    python -I tools/perfsoak.py run build/ps_NAME build/bot/CHAIN.rpl NAME [--workers 12]
    python -I tools/perfsoak.py report NAME [NAME ...]

A replay build with PERF_SOAK (saturn/main.cpp) counts, for the level being played, every frame's spare time on
the master (its wait for the next tick: what is left of the frame once its own work, its waits on the slave and on
VDP1 are done), that spare with its wait on VDP1 added back (the CPUs' own margin, were VDP1 as quick as it needs
to be), and the vertical blanks from one tick to the next (2 is 30 fps), plus the 16 tightest frames' ticks.

One Mednafen, the leader, plays the replay as fast as it goes with Mednafen's quick timing (tools/depthsoak.py's
leader) and keeps a save state each time the level changes, in build/perfsoak/NAME/states. Each state then gets a
worker: a Mednafen with the calibrated timing and the instruction cache modelled (ss.dbg_cem full, as
tools/frameprof.py profiles), which plays that level from the state and reads the counts when the level changes,
to build/perfsoak/NAME/LEVEL.json. Mednafen's VDP1 runs about 1.25 times the Saturn's (memory: review-spots), so
frames held up by VDP1 look tighter than they are; the CPUs' margin leaves VDP1 out.

The report sets each level's numbers side by side: frames, the spare at the 1st, 5th and 50th percentile, the share
of frames under 2 and 5 ms of spare, the CPUs' margin at the 1st and 5th, the share of frames longer than two
vertical blanks, and the tightest ticks (tools/depthsoak.py `at` finds a tick again).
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import depthsoak  # noqa: E402
import depthstudy as ds  # noqa: E402

# (a worktree has no toolchain of its own: the main checkout's beside it, as capture.py finds it)
if not os.path.exists(ds.NM):
    ds.NM = os.path.join(ROOT, '..', 'TombRaiderSaturn', 'toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe')

OUT = os.path.join(ROOT, 'build', 'perfsoak')
STEP = 240
IDLE = 30000            # a worker with no frame counted for this long ends
BIN_TICKS = 112         # the counts' bins: 112 FRT ticks of 128 cycles, half a millisecond
BINS = 72
SOAK = struct.Struct('>2I72I72I8I16I16I')   # saturn/main.cpp PerfSoak
MS = 128 / 28636.36     # an FRT tick in ms


def path(p):
    return os.path.abspath(p).replace(os.sep, '/')


def soak_symbol(disc):
    out = subprocess.run([ds.NM, f'{disc}/0MAIN.elf'], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        p = line.split()
        if len(p) == 3 and p[2] == '_gPerfSoak':
            return int(p[0], 16)
    sys.exit(f'{disc}/0MAIN.elf has no gPerfSoak: build it with PERF_SOAK=1')


def timed_home(name):
    """A Mednafen home whose settings model the instruction cache (the trace home's, ss.dbg_cem full)."""
    home = os.path.join(ROOT, 'build', f'{name}_home')
    seed = os.path.join(ROOT, 'build', 'trace_home')
    os.makedirs(home, exist_ok=True)
    if not os.path.exists(os.path.join(home, 'firmware')):
        shutil.copytree(os.path.join(seed, 'firmware'), os.path.join(home, 'firmware'))
    cfg = open(os.path.join(seed, 'mednafen.cfg'), encoding='utf-8', errors='replace').read()
    cfg = cfg.replace('ss.dbg_cem auto', 'ss.dbg_cem full')
    if 'ss.dbg_cem full' not in cfg:
        sys.exit('the trace home has no ss.dbg_cem line to set')
    open(os.path.join(home, 'mednafen.cfg'), 'w', encoding='utf-8').write(cfg)


def leader(a):
    a.name = f'perf_{a.name}'       # depthsoak's leader keeps its states under build/depthstudy/NAME/states
    depthsoak.leader(a)


def states_of(name):
    return os.path.join(ds.OUT, f'perf_{name}', 'states')


def worker(a):
    cap, syms, cursor, ring, window, replay_file = depthsoak.tools(a.disc, a.replay)
    soak = soak_symbol(a.disc)
    ids = ds.level_ids()
    base = os.path.basename(a.state)[:-4]
    tag = f'ps{a.name}W{base.split("_")[0]}'
    timed_home(tag)
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', tag, fast=True)
    out = os.path.join(OUT, a.name)
    os.makedirs(out, exist_ok=True)
    try:
        m.send('deterministic', 'deterministic', 10)
        m.send(f'load_state {path(a.state)}', 'ok load_state', 120)
        at = m.word(cursor)
        window.written = at
        window.fill(m, at)
        m.send(f'poke {soak:x} ff ff ff ff', 'ok poke', 30)    # another level: the counts start again
        pairs = len(window.pairs)
        mine = m.word(syms['gLevelID'])
        frame, frames, idle, last = int(base.split('_')[0]), 0, 0, None
        while idle < IDLE:
            m.send(f'frame_advance {STEP}', 'done frame_advance', 3600)
            frame += STEP
            at = m.word(cursor)
            if at >= pairs or m.word(syms['gLevelID']) != mine:
                break
            window.fill(m, at)
            raw = m.read(soak, SOAK.size)
            got = SOAK.unpack(raw)
            if got[0] == mine:
                last = raw
                idle = 0 if got[1] != frames else idle + STEP
                frames = got[1]
            else:
                idle += STEP
            print(f'{frame}: {ids[mine] if mine < len(ids) else mine} {frames} frames', flush=True)
    finally:
        m.quit()
    if last is None:
        print('no frames counted', flush=True)
        return
    v = SOAK.unpack(last)
    rec = dict(level=ids[mine] if mine < len(ids) else str(mine), state=base, frames=v[1],
               spare=list(v[2:2 + BINS]), cpu=list(v[2 + BINS:2 + 2 * BINS]), vblanks=list(v[2 + 2 * BINS:10 + 2 * BINS]),
               tight=sorted(zip(v[10 + 2 * BINS:26 + 2 * BINS], v[26 + 2 * BINS:42 + 2 * BINS])))
    json.dump(rec, open(os.path.join(out, f'{base}.json'), 'w'))
    print(f'done: {rec["level"]} {rec["frames"]} frames', flush=True)


def run(a):
    os.makedirs(OUT, exist_ok=True)
    states = states_of(a.name)
    me = [sys.executable, '-I', os.path.abspath(__file__)]
    logs = os.path.join(OUT, a.name, 'logs')
    os.makedirs(logs, exist_ok=True)
    lead = subprocess.Popen(me + ['leader', a.disc, a.replay, a.name], stdout=open(f'{logs}/leader.txt', 'w'),
                            stderr=subprocess.STDOUT)
    started, running = set(), []
    while True:
        done = os.path.exists(os.path.join(states, 'done'))
        for s in sorted(glob.glob(f'{states}/*.mcs')):
            if s in started:
                continue
            running = [p for p in running if p.poll() is None]
            if len(running) >= a.workers:
                break
            started.add(s)
            b = os.path.basename(s)[:-4]
            running.append(subprocess.Popen(me + ['worker', a.disc, a.replay, a.name, s],
                                            stdout=open(f'{logs}/{b}.txt', 'w'), stderr=subprocess.STDOUT))
            print(f'worker for {b}', flush=True)
        if done and lead.poll() is not None and len(started) == len(glob.glob(f'{states}/*.mcs')):
            break
        time.sleep(10)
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
        k = r['level']
        if k in out:        # a level played twice (the replay came back to it): counts added
            o = out[k]
            for key in ('spare', 'cpu', 'vblanks'):
                o[key] = [x + y for x, y in zip(o[key], r[key])]
            o['frames'] += r['frames']
            o['tight'] = sorted(o['tight'] + r['tight'])[:16]
        else:
            out[k] = r
    return out


def report(a):
    runs = [(n, load(n)) for n in a.names]
    levels = []
    for _, r in runs:
        levels += [k for k in r if k not in levels]
    f = lambda v: '   -' if v is None else f'{v:4.1f}'
    print('spare: the master\'s wait for the next tick, ms (33.3 a frame at 30 fps); cpu: with its wait on VDP1 added back')
    print(f'{"level":10} {"build":12} {"frames":>7}  spare p1   p5  p50  <2ms  <5ms   cpu p1   p5  >2vbl  tightest ticks')
    for k in levels:
        for n, r in runs:
            if k not in r:
                continue
            x = r[k]
            longer = 100 * sum(x['vblanks'][2:]) / max(1, x['frames'])
            print(f'{k:10} {n:12} {x["frames"]:7}  {f(percentile(x["spare"], .01))} {f(percentile(x["spare"], .05))} '
                  f'{f(percentile(x["spare"], .5))} {f(under(x["spare"], 2))}% {f(under(x["spare"], 5))}%   '
                  f'{f(percentile(x["cpu"], .01))} {f(percentile(x["cpu"], .05))}  {longer:4.1f}%  '
                  + ' '.join(str(t) for _, t in x['tight'][:6]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    for cmd in ('run', 'leader'):
        p = sub.add_parser(cmd)
        p.add_argument('disc')
        p.add_argument('replay')
        p.add_argument('name')
        p.add_argument('--workers', type=int, default=12)
    p = sub.add_parser('worker')
    p.add_argument('disc')
    p.add_argument('replay')
    p.add_argument('name')
    p.add_argument('state')
    p = sub.add_parser('report')
    p.add_argument('names', nargs='+')
    a = ap.parse_args()
    {'run': run, 'leader': leader, 'worker': worker, 'report': report}[a.cmd](a)


if __name__ == '__main__':
    main()
