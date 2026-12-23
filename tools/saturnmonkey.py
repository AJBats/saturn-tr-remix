"""Random play off the bot's route on the real Saturn build in Mednafen, compared with the host, tick for tick.

    make disc BUILD=build/ps_l REPLAY=build/bot/CHAIN.rpl PERF_SOAK=1
    python -I tools/saturnmonkey.py build/ps_l build/bot/CHAIN.rpl [--levels LEVEL5,...] [--seeds 1] [--first-seed 1]
                                    [--ticks 2400] [--lead 3000] [--workers 2]

A try starts at a level's own start (its carry, tools/perfsoak.py), plays the bot's route for a random part of --lead
ticks, then a random player's keys (tools/retailmonkey.py's moves). The disc is one for all: its replay is a window,
and each try's own keys are written into it. A record that parts, a run with no more ticks or a crash is a fault of
the Saturn build alone (its two CPUs, its assembly, its memory), which the host cannot have. Results and the picture
where a try parted or stopped: build/saturnmonkey/.
"""
import argparse
import os
import random
import struct
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from maintree import MAIN  # noqa: E402
import perfsoak  # noqa: E402
import replaycheck  # noqa: E402
import retailmonkey  # noqa: E402

OUT = os.path.join(ROOT, 'build', 'saturnmonkey')
DEMOS = os.path.join(MAIN, 'external_resources', 'disc', 'files', 'DEMODATA')     # the title's, after a death
READ_EVERY = 40         # a tick takes two vertical blanks or more: each stays in the ring of 64 through three reads
HELD = 6000             # vertical blanks with no tick (the longest load is far under it)


def host_replay(path, replay, level, carry, last):
    """A level's own replay for the host: the run's carry there, and the run's keys from its first tick to last. (A
    run may be levels' own routes joined, each with its carry: played through, it would leave other seeds.)"""
    tick, _, seed_logic, seed_draw, progress = carry
    out, at = [], 0
    for line in open(replay):
        p = line.split()
        if len(p) != 2 or not p[0].isdigit():
            continue
        n = int(p[0])
        k = min(at + n, last + 1) - max(at, tick)
        if k > 0:
            out.append(f'{k} {p[1]}\n')
        at += n
    head = [f'start {level} carry\n', f'carry 0 {seed_logic & 0xFFFFFFFF:08x} {seed_draw & 0xFFFFFFFF:08x} {progress.hex()}\n']
    with open(path, 'w', newline='\n') as f:
        f.writelines((head if tick else [f'start {level} newgame\n']) + out)


def host_records(replay, first, last):
    """{the run's tick: record}, the host playing a level's own replay from the run's tick first."""
    host = os.environ.get('HOST_LOGIC', os.path.join(ROOT, 'build', 'host', 'logic'))
    proc = subprocess.Popen(['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', perfsoak.wsl(ROOT), '--', 'env',
                             f'REPLAY={perfsoak.wsl(replay)}', f'DEMO_DIR={perfsoak.wsl(DEMOS)}', 'REC=1', 'EVERY=100000000', 'qemu-ppc', perfsoak.wsl(host),
                             perfsoak.wsl(os.path.join(ROOT, 'build', 'data')), '-', str(last - first + 1)],
                            stdout=subprocess.PIPE, text=True, errors='replace', env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    kept = {}
    for line in proc.stdout:
        w = line.split()
        if w and w[0] == 'rec':
            kept[first + int(w[1])] = (int(w[3]), int(w[5]), int(w[7]), int(w[8]), int(w[9]), int(w[11]), int(w[13]),
                               int(w[15]), int(w[17]), int(w[19], 16), int(w[21], 16))
    return kept, proc.wait()


def play(a, level, carry, seed, worker):
    tick, level_id, seed_logic, seed_draw, progress = carry
    name = f'{level}_{seed}'
    lead = random.Random(f'{level} {seed}').randrange(60, a.lead)
    head = retailmonkey.cut(a.replay, tick + lead)
    if head is None:
        return name, 'past the end of the replay'
    replay = f'{OUT}/{name}.rpl'
    with open(replay, 'w', newline='\n') as f:
        f.writelines(head + [f'{n} {k}\n' for n, k in retailmonkey.tail(seed, a.ticks)])
    last = tick + lead + a.ticks - 1
    own = f'{OUT}/{name}_host.rpl'
    host_replay(own, replay, level, carry, last)
    host, code = host_records(own, tick, last)
    if code or not host:
        return name, f'the host ended with {code} after {len(host)} ticks'
    last = min(last, max(host))
    cap, syms, cursor, ring, window, _ = perfsoak.depthsoak.tools(a.disc, replay)
    tag = f'satmonk{worker}'
    perfsoak.timed_home(tag, True)
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', tag, fast=True, life=3 * 3600)
    pending, compared, unsure, newest, quiet = {}, 0, 0, tick - 1, 0
    final = tick + 1        # the tick after the carry's: the game's own first is in the ring by then
    end = None
    try:
        m.send('deterministic', 'deterministic', 10)
        m.send(f'breakpoint {perfsoak.symbol(a.disc, "_replayCarryPoint"):08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 600)
        at, first = perfsoak.pair_at(window, tick)
        window.written = at
        data = struct.pack('>7I', 1, level_id, tick, at, first, seed_logic & 0xFFFFFFFF, seed_draw & 0xFFFFFFFF) + progress
        if tick:        # the run's first level starts from boot
            m.send(f'poke {perfsoak.symbol(a.disc, "_gReplayCarry"):x} ' + ' '.join(f'{b:02x}' for b in data), 'ok poke', 30)
        window.fill(m, at)
        m.send(f'poke {ring:x} ' + ' '.join(['00'] * (replaycheck.REC.size * replaycheck.RING)), 'ok poke', 30)
        m.send('breakpoint_clear', 'breakpoint', 10)
        while final <= last and not end:
            m.send(f'frame_advance {READ_EVERY}', 'done frame_advance', 600)
            window.fill(m, min(m.word(cursor), len(window.pairs)))
            data, before = m.read(ring, replaycheck.REC.size * replaycheck.RING), newest
            for i in range(replaycheck.RING):
                r = replaycheck.REC.unpack_from(data, i * replaycheck.REC.size)
                if final <= r[0] <= last + replaycheck.RING and r[0] & 63 == i:
                    pending.setdefault(r[0], Counter())[r[1:]] += 1
                    newest = max(newest, r[0])
            quiet = 0 if newest > before else quiet + READ_EVERY
            if quiet >= HELD:
                end = f'HELD: no tick after {newest}'
            # a tick's record is whole once it has been read the same twice, and is judged once it leaves the ring
            for t in range(final, min(newest - replaycheck.RING + 1, last + 1) if not end else min(newest + 1, last + 1)):
                rec, n = pending.pop(t, Counter([None])).most_common(1)[0]
                final = t + 1
                if rec is None or n < 2:
                    unsure += 1
                    continue
                compared += 1
                if t in host and rec != host[t]:
                    end = f'PART at tick {t}: ' + ', '.join(
                        f'{f} host {h} saturn {s}' for f, h, s in zip(replaycheck.FIELDS, host[t], rec) if h != s)
                    break
        if end:
            m.send(f'screenshot {OUT}/{name}.png'.replace(os.sep, '/'), 'screenshot', 30)
    finally:
        m.quit()
    return name, f'{end or "ALIKE"} ({compared} ticks compared, {unsure} not; off the route at {tick + lead})'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('disc')
    ap.add_argument('replay')
    ap.add_argument('--levels')
    ap.add_argument('--seeds', type=int, default=1)
    ap.add_argument('--first-seed', type=int, default=1)
    ap.add_argument('--ticks', type=int, default=2400)
    ap.add_argument('--lead', type=int, default=3000)
    ap.add_argument('--workers', type=int, default=2)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    perfsoak.make_carries(a.replay)
    carries = {'LEVEL1': (0, 0, 0, 0, b''), **perfsoak.read_carries(a.replay)[0]}
    levels = a.levels.split(',') if a.levels else list(carries)
    jobs = [(lv, carries[lv], a.first_seed + k) for k in range(a.seeds) for lv in levels]
    free = list(range(a.workers))
    faults = 0

    def one(job):
        w = free.pop()
        try:
            return play(a, *job, w)
        except Exception as e:      # one try's Mednafen lost is that try's verdict, not the run's end
            return f'{job[0]}_{job[2]}', f'NO VERDICT: {type(e).__name__} {e}'
        finally:
            free.append(w)

    with ThreadPoolExecutor(a.workers) as ex:
        for name, said in ex.map(one, jobs):
            faults += not said.startswith('ALIKE')
            print(f'{name}: {said}', flush=True)
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
