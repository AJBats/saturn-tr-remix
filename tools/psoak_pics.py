"""The whole game's frame headroom, level by level, for builds side by side (OPEN_ISSUES 398).

    make disc BUILD=build/ps_NAME REPLAY=build/bot/CHAIN.rpl PERF_SOAK=1 FMV=saturn
    python -I tools/perfsoak.py run build/ps_NAME build/bot/CHAIN.rpl NAME [--workers 8] [--levels LEVEL5,LEVEL7A]
    python -I tools/perfsoak.py run build/ps_NAME build/bot/CHAIN.rpl NAME --resume     (a run that was stopped)
    python -I tools/perfsoak.py stop NAME       (every level saves itself and the run ends, in a few seconds)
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

The workers run a Mednafen that draws only the frames a picture is taken of (capture.py soak; --plain: the everyday one),
after the PC's other work. 2026-12-22, a 13600K with seven other Mednafens going: 15 at once play 480 ticks a second
in all, 8 play 384, and the bot's chain is 1.2 million.

Each worker saves its level and its counts every CHECKPOINT vertical blanks (two files in turn, in
build/perfsoak/NAME/saves). One whose Mednafen crashes goes on from there, and --resume takes up a whole run that was
stopped: levels done stay done, the others go on from their last save, the same game with times a hair off
(docs/many-mednafens.md). The runner's workers end with it. A run to --save-at goes on from its last save when it is
started again, without --resume.

The PC stays usable: the run keeps off --free-cores of the fastest cores altogether, its Mednafens come after other work on the rest,
and starts a level only while --free-memory GB would still be left.

Mednafen's VDP1 runs slower than the Saturn's (memory: review-spots, the Saturn's 0.8 of Mednafen's), so frames
held up by VDP1 look tighter than they are; the CPUs' margin leaves VDP1 out. Speeds from here are Mednafen's:
the places it finds go to the Saturn to be measured.

The report sets each level's numbers side by side: frames, the spare at the 1st, 5th and 50th percentile, the share
of frames under 2 and 5 ms of spare, the CPUs' margin at the 1st and 5th, the share of frames longer than two
vertical blanks. `where` lists a level's worst stretches by CPU-tight frames, with the tick and where Lara was.
"""
import argparse
import ctypes
import glob
import json
import os
import pickle
import shutil
import struct
import subprocess
import sys
import threading
import time
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCH = ('draws', 'flashes', 'room vertices', 'mesh commands', 'rooms: no vertices')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from maintree import MAIN  # noqa: E402
import depthsoak  # noqa: E402
import depthstudy as ds  # noqa: E402
import medguard  # noqa: E402
import replay as replay_mod  # noqa: E402

# (a worktree has no toolchain of its own: the main checkout's beside it, as capture.py finds it)
if not os.path.exists(ds.NM):
    ds.NM = os.path.join(MAIN, 'toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm.exe')

OUT = os.path.join(ROOT, 'build', 'perfsoak')
STEP = 240
TRIES = 3               # a level whose worker fails (its Mednafen crashed) is taken up again, this many tries in all,
                        # the last from the level's start
WORKER_GB = 0.4         # memory a level takes: its Mednafen and its worker
STOPPED = 3             # a worker's exit code once it has saved itself on being asked to stop
STOP_WAIT = 90          # seconds a stopping run gives its workers (one still booting has nothing to save)
CHECKPOINT = 7200       # vertical blanks between a worker's saves (about two minutes with fifteen at once)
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


def core_masks():
    """Each core's logical processors as a bit mask, the fastest cores first (Windows' own order among equals)."""
    k = ctypes.windll.kernel32
    size = ctypes.c_ulong(0)
    k.GetLogicalProcessorInformationEx(0, None, ctypes.byref(size))         # 0: RelationProcessorCore
    buf = ctypes.create_string_buffer(size.value)
    if not k.GetLogicalProcessorInformationEx(0, buf, ctypes.byref(size)):
        raise ctypes.WinError()
    cores, at = [], 0
    while at < size.value:
        length = struct.unpack_from('<I', buf, at + 4)[0]
        cores.append((buf.raw[at + 9], struct.unpack_from('<Q', buf, at + 32)[0]))      # its efficiency class, its mask
        at += length
    return [m for _, m in sorted(cores, key=lambda c: (-c[0], c[1]))]


def leave_free(cores):
    """This process, and all it starts from here on, kept off that many of the fastest cores. (Its priority stays normal:
    behind other work, what it starts itself, such as nm, never ran while the slow cores were full. The Mednafens, which
    do the work, are behind it: capture.py soak.)"""
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    me = ctypes.c_void_p(k.GetCurrentProcess())
    medguard.full_speed()
    masks = core_masks()
    if not 0 <= cores < len(masks):
        sys.exit(f'--free-cores: this PC has {len(masks)} cores')
    use = sum(masks[cores:])
    if not k.SetProcessAffinityMask(me, ctypes.c_size_t(use)):
        raise ctypes.WinError()
    return bin(use).count('1')


def free_memory():
    """GB of memory nothing uses."""
    class Status(ctypes.Structure):
        _fields_ = [('size', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in 'abcdefg']
    st = Status(ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
        raise ctypes.WinError()
    return st.b / 2**30


def stop_file(name):
    return os.path.join(OUT, name, 'stop')


def stop(a):
    """Asks a run to save every level and end, and waits until it has."""
    if not os.path.exists(os.path.join(OUT, a.name, 'running')):
        sys.exit(f'{a.name} is not running')
    open(stop_file(a.name), 'w').close()
    t = time.time()
    while os.path.exists(os.path.join(OUT, a.name, 'running')):
        if time.time() - t > STOP_WAIT + 30:
            sys.exit('no answer from the run: was it ended some other way? Go on with it with --resume')
        time.sleep(0.5)
    print(f'stopped in {time.time() - t:.0f} s; go on with it: run ... {a.name} --resume')


def save_base(a, i):
    return os.path.join(OUT, a.name, 'saves', f'{a.level}_{i}').replace(os.sep, '/')


def save_checkpoint(m, a, i, counts):
    """The emulator's state and the worker's own counts, to go on from. The counts are written once the state is whole."""
    base = save_base(a, i)
    if os.path.exists(base + '.pickle'):
        os.replace(base + '.pickle', base + '.old')
    m.send(f'save_state {base}.mcs', 'ok save_state', 120)
    with open(base + '.tmp', 'wb') as f:
        pickle.dump(dict(counts, run=a.mark, size=os.path.getsize(base + '.mcs'), state=base + '.mcs', slot=i), f)
    os.replace(base + '.tmp', base + '.pickle')


def newest_checkpoint(a):
    """This run's furthest save of the level, or None."""
    found = []
    for i in range(2):
        try:
            with open(save_base(a, i) + '.pickle', 'rb') as f:
                c = pickle.load(f)
            if c['run'] == a.mark and os.path.getsize(c['state']) == c['size']:
                found.append(c)
        except (OSError, EOFError, pickle.UnpicklingError):
            continue
    return max(found, key=lambda c: c['frame'], default=None)


def behind(proc, yes):
    """proc behind the PC's other work, or level with it."""
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(int(proc._handle)), 0x4000 if yes else 0x20)


def hurry_when_stopping(a, proc):
    """On being asked to stop, the Mednafen no longer waits for other work, so that its last step and save are quick."""
    def wait():
        while not os.path.exists(stop_file(a.name)):
            time.sleep(1)
        behind(proc, False)
    threading.Thread(target=wait, daemon=True).start()


def end_with_runner():
    """The runner holds the other end of this worker's stdin: once that is gone the worker ends, and its Mednafen with it."""
    def wait():
        while os.read(0, 1):        # not sys.stdin: its lock, held here, would fail the worker as it exits
            pass
        os._exit(1)
    threading.Thread(target=wait, daemon=True).start()


def worker(a):
    medguard.full_speed()       # else Windows crowds it onto the slow cores with every other hidden program
    if a.run:
        end_with_runner()
    # whose saves it goes on from: its run's, or, on the way to --save-at, any earlier start's of the same thing
    a.mark = '-'.join((crc(f'{a.disc}/0MAIN.BIN'), crc(a.replay), str(a.save_at), str(a.untimed))) if a.save_at else a.run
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
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', tag, fast=True, life=12 * 3600, soak=not a.plain)     # a level, under load
    out = os.path.join(OUT, a.name)
    behind(m.proc, False)       # till the level plays: a boot has a time limit
    if a.run:
        hurry_when_stopping(a, m.proc)
    os.makedirs(os.path.join(out, 'saves'), exist_ok=True)
    saved = newest_checkpoint(a) if a.mark and not a.fresh else None
    try:
        m.send('deterministic', 'deterministic', 10)
        # stopped where the game is about to start, its memory set up (from boot, the level and cursor are
        # anything before that), and there written the level's carry if it isn't the chain's start
        if not saved:
            m.send(f'breakpoint {symbol(a.disc, "_replayCarryPoint"):08X}', 'ok breakpoint', 10)
            m.send('run', 'break pc=', 600)
        if saved:
            m.send(f'load_state {saved["state"]}', 'ok load_state', 120)
            window.written, mine = saved['written'], saved['mine']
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
        if not saved:
            m.send('breakpoint_clear', 'breakpoint', 10)
            m.send(f'poke {soak:x} ff ff ff ff', 'ok poke', 30)    # another level: the counts start again
        if vram:
            vtaken = m.word(vram_at)    # this level's frames from here
        pairs = len(window.pairs)
        frame, frames, idle, last, prev = 0, 0, 0, None, None
        was_none, just, rolling = {}, False, [f'{path(out)}/{a.level}_roll{k}.mcs' for k in (0, 1)]
        goal = json.load(open(f'{ROOT}/../trs_fastsoak/build/perfsoak/night/{a.level}.json'))['tables']
        timeline = []
        pictures = os.path.join(out, 'replaycheck_pictures')
        if a.pictures:
            os.makedirs(pictures, exist_ok=True)
        next_picture = ((carry[0] if carry else 0) // a.pictures + 1) * a.pictures if a.pictures else None
        slot, save_due = 0, a.checkpoint
        spots = sorted(int(x) for x in os.environ['PICS'].split(','))
        spots.reverse()
        next_picture = spots.pop()
        os.makedirs(pictures, exist_ok=True)
        if saved:
            frame, frames, idle, last, prev, timeline, next_picture = (saved[k] for k in (
                'frame', 'frames', 'idle', 'last', 'prev', 'timeline', 'next_picture'))
            kept, taken, lost, vkept, vtaken, vlost, tables = (saved[k] for k in (
                'kept', 'taken', 'lost', 'vkept', 'vtaken', 'vlost', 'tables'))
            slot, save_due = 1 - saved['slot'], frame + a.checkpoint
            print(f'going on from {frame}: {frames} frames', flush=True)

        if not a.plain and not (a.run and os.path.exists(stop_file(a.name))):
            behind(m.proc, True)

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
                    if not spots:
                        print('pictures done', flush=True)
                        return
                    next_picture = max(spots.pop(), newest_tick() + 1)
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
                    # a state kept from before each stretch a table ran out in, till the overnight run's count is reached
                    now = {n: tables[n][2] for n in WATCH}
                    grew = {n: now[n] - was_none.get(n, 0) for n in WATCH if now[n] > was_none.get(n, 0)}
                    if grew:
                        near = os.path.join(out, f'{a.level}_near_{newest_tick()}.mcs')
                        if os.path.exists(rolling[1]) and not just:
                            shutil.copy(rolling[1], near)
                        print(f'SHORT by tick {newest_tick()}: {grew} so far {now}', flush=True)
                    just = bool(grew)
                    was_none = now
                    if False:
                        print('all found', flush=True)
                        return
                    if not just:
                        rolling.reverse()
                        window.fill(m, m.word(cursor))
                        fresh = f'{path(out)}/{a.level}_new{frame}.mcs'
                        m.send(f'save_state {fresh}', 'ok save_state', 120)
                        os.replace(fresh, rolling[1])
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
            stopping = a.run and os.path.exists(stop_file(a.name))
            if a.mark and (stopping or a.checkpoint and frame >= save_due):
                save_checkpoint(m, a, slot, dict(
                    written=window.written, mine=mine, frame=frame, frames=frames, idle=idle, last=last, prev=prev,
                    timeline=timeline, next_picture=next_picture, kept=kept, taken=taken, lost=lost, vkept=vkept,
                    vtaken=vtaken, vlost=vlost, tables=tables))
                slot, save_due = 1 - slot, frame + a.checkpoint
            if stopping:
                print(f'stopped at {frame}, saved', flush=True)
                sys.exit(STOPPED)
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
    import numpy as np
    frames = np.array([k for k in kept if (k[0] & 0xFFFFFF) >= (carry[0] if carry else 0)], dtype=np.uint32).reshape(-1, 7)
    np.save(os.path.join(out, f'{a.level}_frames.npy'), frames)
    print(f'{len(frames)} frames kept frame by frame' + (f', {lost} lost' if lost else ''), flush=True)
    if vram:
        np.save(os.path.join(out, f'{a.level}_vram.npy'), np.array(vkept, dtype=np.uint16).reshape(-1, len(VRAM.unpack(bytes(VRAM.size)))))
        print(f'{len(vkept)} frames of VRAM use kept' + (f', {vlost} lost' if vlost else ''), flush=True)
    with open(os.path.join(out, f'{a.level}.json.tmp'), 'w') as f:      # last: the level is done once this is there
        json.dump(dict(rec, run=a.run), f)
    os.replace(os.path.join(out, f'{a.level}.json.tmp'), os.path.join(out, f'{a.level}.json'))
    print(f'done: {rec["level"]} {rec["frames"]} frames', flush=True)


def crc(p):
    with open(p, 'rb') as f:
        return f'{zlib.crc32(f.read()):08x}'


def run_id(a):
    """This run's mark, kept in its folder: --resume goes on only with the same disc, replay and settings, for a saved
    state holds its disc's program and wants the emulator settings it was saved under."""
    kept = os.path.join(OUT, a.name, 'run.json')
    want = dict(disc=crc(f'{a.disc}/0MAIN.BIN'), replay=crc(a.replay), untimed=a.untimed, plain=a.plain,
                pictures=a.pictures, picture_run=a.picture_run)
    if a.resume:
        if not os.path.exists(kept):
            sys.exit(f'nothing to go on with: no {kept}')
        with open(kept) as f:
            had = json.load(f)
        other = [k for k in want if had[k] != want[k]]
        if other:
            sys.exit(f'{a.name} was run with another {", ".join(other)}: start it again without --resume')
        return had['run']
    mark = f'{time.time():.0f}'
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    with open(kept, 'w') as f:
        json.dump(dict(want, run=mark), f)
    return mark


def done_in(a, mark, level):
    try:
        with open(os.path.join(OUT, a.name, f'{level}.json')) as f:
            return json.load(f).get('run') == mark
    except (OSError, ValueError):
        return False


def run(a):
    threads = leave_free(a.free_cores)
    print(f'{a.free_cores} cores left free, {threads} logical processors used; {free_memory():.1f} GB of memory free', flush=True)
    os.makedirs(os.path.join(OUT, a.name), exist_ok=True)
    flag = os.path.join(OUT, a.name, 'running')
    for f in (flag, stop_file(a.name)):
        if os.path.exists(f):
            os.replace(f, f + '.old')
    open(flag, 'w').close()
    try:
        play(a)
    finally:
        os.replace(flag, flag + '.old')


def play(a):
    mark = run_id(a)
    make_carries(a.replay)
    carries, _ = read_carries(a.replay)
    starts = sorted([(0, FIRST_LEVEL)] + [(c[0], name) for name, c in carries.items()])
    _, _, runs = replay_mod.read(a.replay)
    end = sum(n for n, _ in runs)
    lengths = {name: (starts[i + 1][0] if i + 1 < len(starts) else end) - t for i, (t, name) in enumerate(starts)}
    levels = sorted(lengths, key=lambda k: -lengths[k])
    if a.levels:
        levels = [k for k in levels if k in a.levels.split(',')]
    before = [k for k in levels if a.resume and done_in(a, mark, k)]
    if before:
        print('done before: ' + ', '.join(before), flush=True)
    levels = [k for k in levels if k not in before]
    me = [sys.executable, '-I', os.path.abspath(__file__)]
    logs = os.path.join(OUT, a.name, 'logs')
    os.makedirs(logs, exist_ok=True)
    begun, waiting, running, failed = time.time(), [(k, 1) for k in levels], {}, []
    stopping, next_start = None, 0
    while waiting or running:
        if stopping is None and os.path.exists(stop_file(a.name)):
            stopping, waiting = time.time(), []
        if stopping and time.time() - stopping > STOP_WAIT:
            break           # their stdin closes with this process, and they end
        for k, (p, go) in list(running.items()):
            if p.poll() is None:
                continue
            del running[k]
            if stopping and p.returncode:
                print(f'{k}: ' + ('saved' if p.returncode == STOPPED else 'ended, its last save kept'), flush=True)
                continue
            ok = p.returncode == 0
            print(f'{(time.time() - begun) / 60:5.1f} min: {k} ' + ('done' if ok else f'failed (try {go}): {logs}/{k}.txt'), flush=True)
            if not ok:
                (waiting if go < TRIES else failed).append((k, go + 1))
        if not waiting or len(running) >= a.workers or free_memory() < a.free_memory + WORKER_GB or time.time() < next_start:
            time.sleep(2)
            continue
        k, go = waiting.pop(0)
        next_start = time.time() + 5        # its memory taken before the next one's is judged
        cmd = me + ['worker', a.disc, a.replay, a.name, k, '--pictures', str(a.pictures), '--picture-run',
                    str(a.picture_run), '--run', mark, '--checkpoint', str(a.checkpoint)]
        cmd += ['--untimed'] * a.untimed + ['--plain'] * a.plain + ['--fresh'] * (go == TRIES)
        cmd += ['--save-at', str(a.save_at)] * bool(a.save_at)
        with open(f'{logs}/{k}.txt', 'a' if a.resume or go > 1 else 'w') as log:
            running[k] = (subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT), go)
        print(f'worker for {k} ({lengths[k]} ticks)', flush=True)
    if stopping:
        print(f'stopped after {(time.time() - begun) / 60:.1f} min; go on with --resume', flush=True)
        return
    if failed:
        sys.exit('levels that never finished: ' + ', '.join(k for k, _ in failed))
    print(f'all levels done in {(time.time() - begun) / 60:.1f} min', flush=True)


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
        if 'level' in r:        # run.json lies there too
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
    p.add_argument('--workers', type=int, default=8, help='levels at once: more were no faster on the cores --free-cores leaves')
    p.add_argument('--free-cores', type=int, default=4, help='this many of the fastest cores are never used')
    p.add_argument('--free-memory', type=float, default=5, help='GB left free: no level starts that would take from them')
    p.add_argument('--levels', help='only these levels (names as the chain\'s carries have them, LEVEL1 the first)')
    p.add_argument('--resume', action='store_true', help='go on with NAME\'s run, stopped before its end')
    p.add_argument('--checkpoint', type=int, default=CHECKPOINT, help='vertical blanks between saves (0: none)')
    p.add_argument('--save-at', type=int, default=0, help='a worker saves a state once past this tick, and stops')
    p.add_argument('--untimed', action='store_true', help='the instruction cache not modelled: quicker, for pictures')
    p.add_argument('--plain', action='store_true', help='the everyday Mednafen, drawing every frame (capture.py soak)')
    p.add_argument('--picture-run', type=int, default=6, help='this many vertical blanks\' pictures each time')
    p.add_argument('--pictures', type=int, default=0, help='pictures at every Nth tick of the chain, to '
                   'build/perfsoak/NAME/replaycheck_pictures (tools/replaypics.py sets two soaks\' side by side)')
    p = sub.add_parser('stop')
    p.add_argument('name')
    p = sub.add_parser('worker')
    p.add_argument('disc')
    p.add_argument('replay')
    p.add_argument('name')
    p.add_argument('level')
    p.add_argument('--pictures', type=int, default=0)
    p.add_argument('--save-at', type=int, default=0, help='a worker saves a state once past this tick, and stops')
    p.add_argument('--untimed', action='store_true', help='the instruction cache not modelled: quicker, for pictures')
    p.add_argument('--plain', action='store_true', help='the everyday Mednafen, drawing every frame (capture.py soak)')
    p.add_argument('--picture-run', type=int, default=6)
    p.add_argument('--run', default='', help='the run this worker is part of: its saves carry it')
    p.add_argument('--checkpoint', type=int, default=CHECKPOINT)
    p.add_argument('--fresh', action='store_true', help='from the level\'s start, whatever was saved')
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
    {'run': run, 'stop': stop, 'worker': worker, 'report': report, 'tables': tables, 'where': where}[a.cmd](a)


if __name__ == '__main__':
    main()
