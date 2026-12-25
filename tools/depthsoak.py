"""A whole replay's frames for tools/depthstudy.py, the levels captured side by side.

    make disc BUILD=build/ds_NAME DEPTH_STUDY=1 REPLAY=build/bot/CHAIN.rpl      (no FMV_SKIP_AT: the replay parts)
    python -I tools/depthsoak.py run build/ds_NAME build/bot/CHAIN.rpl NAME [--every 240] [--workers 8]

One Mednafen (the leader) plays the replay as fast as it goes and captures nothing; each time the game's level
changes it keeps a save state, build/depthstudy/NAME/states/VBLANK_LEVEL.mcs. For each state another Mednafen (a
worker) starts from it and captures a frame every --every vertical blanks until the level changes again, into
build/depthstudy/NAME_VBLANK_LEVEL/VBLANK.npz as depthstudy's capture does, with Lara's place beside each
(the replay ring's newest record: tick, room, x, y, z, yaw). The states stay: a frame found by the scores can be
gone back to (`at`), by its game tick.

    python -I tools/depthsoak.py at build/ds_NAME build/bot/CHAIN.rpl NAME LEVEL OUT TICK     OUT.mcs and OUT.png there
    python -I tools/depthsoak.py clip build/ds_NAME build/bot/CHAIN.rpl NAME LEVEL OUT TICK [TICK ...] [--span 75]
                                                            the screen in motion around ticks of one level, OUT/TICK.webp
    python -I tools/depthsoak.py frames build/ds_NAME build/bot/CHAIN.rpl NAME LEVEL OUT TICK [TICK ...]
                                                            frames at ticks of one level, with the camera, OUT/TICK.npz
    python -I tools/depthsoak.py score NAME [--jobs 8]      each frame's scores beside it (may run while workers do);
                                                            a frame with nothing wrong goes then: a set for
                                                            depthcolumn.py or top20.py needs --keep-frames
    python -I tools/depthsoak.py rank NAME                  the worst pairs (what was painted over what), by level
"""
import argparse
import glob
import json
import os
import struct
import subprocess
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import depthstudy as ds  # noqa: E402

REC = struct.Struct('>IHHiiiHHHhII')    # tools/replaycheck.py's: tick, level, room, x, y, z, yaw, ...
RING = 64
STEP = 240
ROOMS_CONTEXT = 192     # sizeof(RoomsContext)
LEAST = 20          # wrong pixels of one thing over another that make a frame worth keeping
IDLE = 30000        # a worker with no frame drawn for this long ends (the longest video runs under 9000)


def tools(disc, replay):
    import importlib.util
    spec = importlib.util.spec_from_file_location('capture', ROOT + '/tools/capture.py')    # not tools/crunch's
    cap = importlib.util.module_from_spec(spec)
    sys.modules['capture'] = cap
    spec.loader.exec_module(cap)
    import replay as replay_file
    import replaycheck
    elf = f'{disc}/0MAIN.elf'
    raw = cap.symbols(elf)
    window = replaycheck.Window(replay, raw['_kReplay'][0][0])
    syms = ds.symbols(elf)
    # the rooms' context is one of three statics named gCtx: the one of RoomsContext's size
    for line in ds.subprocess_run([ds.NM, '-C', '-S', elf]).splitlines():
        p = line.split(None, 3)
        if len(p) == 4 and p[3] == 'render::gCtx' and int(p[1], 16) == ROOMS_CONTEXT:
            syms['rooms context'] = int(p[0], 16)
    return cap, syms, cap.symbol(raw, '_gReplayMaster'), cap.symbol(raw, '_gReplayRing'), window, replay_file


def path(p):
    return os.path.abspath(p).replace(os.sep, '/')


def leader(a):
    cap, syms, cursor, _, window, replay_file = tools(a.disc, a.replay)
    ids = ds.level_ids()
    states = f'{ds.OUT}/{a.name}/states'
    os.makedirs(states, exist_ok=True)
    pairs = len(window.pairs)
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', f'dk{a.name}L', fast=True, life=12 * 3600)
    t0 = time.time()
    try:
        m.send('deterministic', 'deterministic', 10)
        frame, level, started = 0, None, False
        first = b''.join(struct.pack('>HH', *p) for p in window.pairs[:2])
        while True:
            frame += STEP
            m.send(f'run_to_frame {frame}', 'done run_to_frame', 1800)
            at = m.word(cursor)
            if not started:
                # nothing written till the program is in memory with its cursor at the start: a window filled
                # from what the cursor's place holds before that lands on the replay's first pairs
                if at > 2 or m.read(window.base, 8) != first:
                    continue
                started = True
            if pairs <= at < pairs + replay_file.WINDOW:
                print(f'the replay ended by vertical blank {frame}', flush=True)
                break
            if at >= pairs:         # before the program has cleared its memory it reads anything
                continue
            window.fill(m, at)
            now = m.word(syms['gLevelID'])
            if now != level and now < len(ids):
                level = now
                state = f'{states}/{frame:07d}_{ids[level]}.mcs'
                m.send(f'save_state {path(state)}.tmp', 'ok save_state', 120)
                os.replace(state + '.tmp', state)
                print(f'{frame}: {ids[level]}, pair {at} of {pairs}, {time.time() - t0:.0f} s', flush=True)
    finally:
        m.quit()
    open(f'{states}/done', 'w').close()


def take(m, syms, ring, ids):
    """The frame the game is making: the list as frameUpload is about to send it, VDP1's memory as the plot
    starts. None where no list comes (a video, a loading screen)."""
    try:
        m.send(f'breakpoint {syms["render::frameUpload()"]:08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 20)
        depth = m.read(syms['render::gDepthStudy'], ds.MAX_CMDS * 16)
        marks = m.read(syms['render::gStepMarks'], ds.STEP_MARKS * 8 * 2)
        heads = m.read(syms['render::gStepHead'], 8)
        level = m.word(syms['gLevelID'])
        store_at = m.word(syms['gMeshStore'])
        header = struct.unpack('>8I', m.read(store_at, 32))
        index = m.read(store_at + header[4], header[1] * 2)
        recs = [REC.unpack_from(m.read(ring, REC.size * RING), i * REC.size) for i in range(RING)]
        view = {}
        if 'rooms context' in syms:     # renderer/rooms.h RoomsContext: the camera +12, its matrix's place +24, its room +64
            ctx = m.read(syms['rooms context'], 68)
            view = dict(camera=np.array(struct.unpack_from('>3i', ctx, 12), np.int64),
                        view=np.array(struct.unpack('>12i', m.read(struct.unpack_from('>I', ctx, 24)[0], 48)), np.int64),
                        camera_room=struct.unpack_from('>I', ctx, 64)[0])
        m.send('breakpoint_clear', 'breakpoint', 10)
        m.send(f'breakpoint {ds.symbol(syms, "plotStart"):08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 20)
        vram = m.read(0x25c00000, 0x80000)
    except SystemExit:
        m.send('breakpoint_clear', 'breakpoint', 10)
        m.send('frame_advance 1', 'done frame_advance', 600)     # a wait that ran out leaves it running: held again
        return None
    m.send('breakpoint_clear', 'breakpoint', 10)
    lara = max((r for r in recs if r[1] == level), default=recs[0])
    return dict(vram=np.frombuffer(vram, np.uint8), depth=np.frombuffer(depth, '>u4'),
                marks=np.frombuffer(marks, '>u4'), heads=np.frombuffer(heads, '>u4'),
                index=np.frombuffer(index, '>u2'), level=ids[level] if level < len(ids) else '',
                cmds_at=syms['render::gFrameCmds'], lara=np.array(lara[:7], np.int64), **view)


def from_state(cap, a, window, cursor, state, tag):
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', f'dk{a.name}{tag}', fast=True, life=12 * 3600)
    m.send('deterministic', 'deterministic', 10)
    m.send(f'load_state {path(state)}', 'ok load_state', 120)
    at = m.word(cursor)
    window.written = at
    window.fill(m, at)
    return m


def worker(a):
    cap, syms, cursor, ring, window, replay_file = tools(a.disc, a.replay)
    ids = ds.level_ids()
    base = os.path.basename(a.state)[:-4]
    frame = int(base.split('_')[0])
    out = f'{ds.OUT}/{a.name}_{base}'
    os.makedirs(out, exist_ok=True)
    pairs = len(window.pairs)
    m = from_state(cap, a, window, cursor, a.state, 'W' + base.split('_')[0])
    try:
        mine = m.word(syms['gLevelID'])
        due, before, idle = frame + a.every, None, 0
        while idle < IDLE:
            step = min(STEP, due - frame)
            m.send(f'frame_advance {step}', 'done frame_advance', 1800)
            frame += step
            at = m.word(cursor)
            if at >= pairs or m.word(syms['gLevelID']) != mine:
                break
            window.fill(m, at)
            flowing = m.read(syms['render::gStepHead'], 8)
            drawing, before = flowing != before, flowing
            if frame < due:
                continue
            due += a.every
            got = take(m, syms, ring, ids) if drawing else None
            if got is None:
                idle += a.every
                print(f'{frame}: no frame drawn', flush=True)
                continue
            idle = 0
            np.savez_compressed(f'{out}/{frame:07d}.npz', **got)
            print(f'{frame}: {got["level"]} tick {got["lara"][0]} room {got["lara"][2]}', flush=True)
    finally:
        m.quit()
    open(f'{out}/done', 'w').close()
    print('done', flush=True)


def tick_of(m, syms, ring):
    """The game tick of the replay ring's newest record in the level being played."""
    level = m.word(syms['gLevelID'])
    recs = [REC.unpack_from(m.read(ring, REC.size * RING), i * REC.size) for i in range(RING)]
    return max((r[0] for r in recs if r[1] == level), default=0)


def to_tick(a, tick, tag):
    """A Mednafen from the level's state, run on to a game tick (a frame's `lara` tick, a worker log's). By tick
    and not by vertical blank: a worker's captures each hold the game a blank or two its count leaves out, so its
    blank numbers fall behind as a level goes on."""
    cap, syms, cursor, ring, window, _ = tools(a.disc, a.replay)
    state = sorted(glob.glob(f'{ds.OUT}/{a.name}/states/*_{a.level}.mcs'))[0]
    m = from_state(cap, a, window, cursor, state, tag)

    def advance(blanks, read=True):
        m.send(f'frame_advance {blanks}', 'done frame_advance', 1800)
        window.fill(m, m.word(cursor))
        return tick_of(m, syms, ring) if read else None     # reading the ring costs a second

    def reach(tick):                # a blank is half a tick at most
        now = tick_of(m, syms, ring)
        while now < tick:
            now = advance(STEP if now < tick - STEP // 2 else 16 if now < tick - 8 else 2)
        return now

    reach(tick)
    return m, advance, reach


def at(a):
    """A level run on to a game tick: a save state and a picture there."""
    m, _, _ = to_tick(a, a.ticks[0], f'A{a.ticks[0]}')
    try:
        m.send(f'save_state {path(a.out)}.mcs', 'ok save_state', 120)
        m.send(f'screenshot {path(a.out)}.png', 'screenshot', 30)
    finally:
        m.quit()


def frames(a):
    """Frames at game ticks of one level, captured as a worker's with the camera beside each: OUT/TICK.npz."""
    os.makedirs(a.out, exist_ok=True)
    wanted = sorted(a.ticks)
    cap, syms, cursor, ring, window, _ = tools(a.disc, a.replay)
    ids = ds.level_ids()
    m, advance, reach = to_tick(a, wanted[0] - 1, f'F{wanted[0]}')
    try:
        for tick in wanted:
            reach(tick - 1)         # held at a blank, the frame being made is this tick's or the next's
            got = take(m, syms, ring, ids)
            if got is None:
                print(f'{tick}: no frame drawn', flush=True)
                continue
            np.savez_compressed(f'{a.out}/{tick:07d}.npz', **got)
            print(f'{tick}: tick {got["lara"][0]} room {got["lara"][2]} camera {got.get("camera")}', flush=True)
    finally:
        m.quit()


def clip(a):
    """Moving pictures around game ticks of one level: the game's own screen, a picture every second vertical
    blank from --span ticks before to --span after, as OUT/TICK.webp; OUT/TICK.png is the tick itself."""
    from PIL import Image
    os.makedirs(a.out, exist_ok=True)
    wanted = sorted(a.ticks)
    m, advance, reach = to_tick(a, wanted[0] - a.span, f'C{wanted[0]}')
    try:
        for tick in wanted:
            now = reach(tick - a.span)
            shots, middle = [], None
            while now < tick + a.span and len(shots) < 8 * a.span:
                now = advance(2, len(shots) % 8 == 7) or now
                shot = f'{path(a.out)}/{tick}_{len(shots):04d}.png'
                m.send(f'screenshot {shot}', 'screenshot', 30)
                shots.append(shot)
                if middle is None and now >= tick:
                    middle = len(shots) - 1
            pictures = [Image.open(s).convert('RGB') for s in shots]
            pictures[0].save(f'{a.out}/{tick}.webp', save_all=True, append_images=pictures[1:], duration=33,
                             loop=0, quality=80)
            pictures[middle if middle is not None else -1].save(f'{a.out}/{tick}.png')
            for p in pictures:
                p.close()
            for s in shots:
                os.remove(s)        # the clip holds them
            print(f'{tick}: {len(shots)} pictures', flush=True)
    finally:
        m.quit()


def run(a):
    out = f'{ds.OUT}/{a.name}'
    states = f'{out}/states'
    os.makedirs(states, exist_ok=True)
    me = [sys.executable, '-I', os.path.abspath(__file__)]
    common = [a.disc, a.replay, a.name]
    lead = subprocess.Popen(me + ['leader'] + common, stdout=open(f'{out}/leader.txt', 'w'), stderr=subprocess.STDOUT)
    started, running = set(), {}
    while True:
        for state in sorted(glob.glob(f'{states}/*.mcs')):
            if state not in started and len(running) < a.workers:
                started.add(state)
                base = os.path.basename(state)[:-4]
                log = open(f'{out}/worker_{base}.txt', 'w')
                running[state] = subprocess.Popen(me + ['worker'] + common + [state, '--every', str(a.every)],
                                                  stdout=log, stderr=subprocess.STDOUT)
                print(f'worker {base}', flush=True)
        for state, p in list(running.items()):
            if p.poll() is not None:
                print(f'worker {os.path.basename(state)[:-4]} ended, code {p.returncode}', flush=True)
                del running[state]
        if lead.poll() is not None and not running and all(s in started for s in glob.glob(f'{states}/*.mcs')):
            break
        time.sleep(5)
    print(f'leader ended, code {lead.returncode}; {len(started)} levels', flush=True)


_vdp1 = None


def score_one(job):
    """A frame's scores beside it (FRAME.json), unless they are there."""
    global _vdp1
    npz, rel, absolute, clean_goes = job
    if os.path.exists(npz[:-4] + '.json'):
        return 0
    if _vdp1 is None:
        _vdp1 = ds.Vdp1(dll=ds.VDP1LIB)
    try:
        result = ds.score_frame(npz, _vdp1, rel, absolute, False)
    except Exception as e:      # a frame half written, a list the tool can't read: named, not fatal
        result = {'frame': os.path.basename(npz)[:-4], 'error': repr(e)}
    result['dir'] = os.path.basename(os.path.dirname(npz))
    with open(npz[:-4] + '.json.tmp', 'w') as f:
        json.dump(result, f)
    os.replace(npz[:-4] + '.json.tmp', npz[:-4] + '.json')
    if clean_goes and 'error' not in result and not any(n >= LEAST for _, _, n in result.get('pairs', [('', '', LEAST)])):
        os.remove(npz)
    return 1


def score(a):
    from multiprocessing import Pool
    jobs = [(p, 0.01, 4, not a.keep_frames) for p in sorted(glob.glob(f'{ds.OUT}/{a.name}_*/*.npz'))]
    with Pool(a.jobs) as pool:
        done = sum(pool.imap_unordered(score_one, jobs, chunksize=4))
    print(f'{done} frames scored, {len(jobs)} in all', flush=True)


def rank(a):
    """The worst of the run: frames grouped by level and by what was painted over what."""
    frames = []
    for p in sorted(glob.glob(f'{ds.OUT}/{a.name}_*/*.json')):
        r = json.load(open(p))
        if 'error' not in r:
            frames.append(r)
    bugs = {}
    for r in frames:
        for over, under, n in r['pairs']:
            if n < a.least:
                continue
            b = bugs.setdefault((r['level'], over, under), {'frames': 0, 'pixels': 0, 'worst': (0, None)})
            b['frames'] += 1
            b['pixels'] += n
            if n > b['worst'][0]:
                b['worst'] = (n, r)
    ranked = sorted(bugs.items(), key=lambda kv: -kv[1]['pixels'])
    out = [{'level': k[0], 'over': k[1], 'under': k[2], 'frames': b['frames'], 'pixels': b['pixels'],
            'worst': b['worst'][0], 'worst_frame': b['worst'][1]['frame'], 'dir': b['worst'][1]['dir'],
            'lara': b['worst'][1]['lara'], 'box': b['worst'][1]['box']} for k, b in ranked]
    json.dump(out, open(f'{ds.OUT}/{a.name}/bugs.json', 'w'), indent=1)
    print(f'{len(frames)} frames, {len(out)} pairs with {a.least}+ wrong pixels in a frame; build/depthstudy/{a.name}/bugs.json')
    print(f'{"level":14s} {"painted":22s} {"over":22s} {"frames":>6s} {"pixels":>8s} {"worst":>6s}  at')
    for b in out[:a.top]:
        print(f'{b["level"][8:]:14s} {b["over"][:22]:22s} {b["under"][:22]:22s} {b["frames"]:6d} {b["pixels"]:8d} '
              f'{b["worst"]:6d}  {b["dir"]}/{b["worst_frame"]}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('score')
    p.add_argument('name')
    p.add_argument('--jobs', type=int, default=8)
    p.add_argument('--keep-frames', action='store_true', help='the frames with nothing wrong stay as well')
    p = sub.add_parser('rank')
    p.add_argument('name')
    p.add_argument('--least', type=int, default=LEAST, help='wrong pixels of one thing over another, in a frame, to count')
    p.add_argument('--top', type=int, default=40)
    for name in ('run', 'leader', 'worker', 'at', 'clip', 'frames'):
        p = sub.add_parser(name)
        p.add_argument('disc')
        p.add_argument('replay')
        p.add_argument('name')
        if name == 'worker':
            p.add_argument('state')
        if name in ('run', 'worker'):
            p.add_argument('--every', type=int, default=240)
        if name == 'run':
            p.add_argument('--workers', type=int, default=8)
        if name in ('at', 'clip', 'frames'):
            p.add_argument('level', help="as in the state's name: LVL_TR1_3B")
            p.add_argument('out')
            p.add_argument('ticks', type=int, nargs=1 if name == 'at' else '+')
        if name == 'clip':
            p.add_argument('--span', type=int, default=75)
    a = ap.parse_args()
    if a.cmd in ('score', 'rank'):
        return {'score': score, 'rank': rank}[a.cmd](a)
    a.disc = path(a.disc)
    {'run': run, 'leader': leader, 'worker': worker, 'at': at, 'clip': clip, 'frames': frames}[a.cmd](a)


if __name__ == '__main__':
    main()
