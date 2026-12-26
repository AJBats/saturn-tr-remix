"""Random play off the bot's route, compared with retail's own game, tick for tick.

    python -I tools/retailmonkey.py REPLAY STATES [--seeds 2] [--ticks 2400] [--workers 2] [--cue CUE] [--only TICK,...]

STATES: a glob of retail save states named ..._TICK.mcs, made on the way through REPLAY (tools/retailrun.py
--save-every). From each, the replay goes on LEAD ticks and then plays a random player's keys (host/monkey.h's
moves) on the host build and on retail (tools/retailrun.py --state): the first tick where Lara or the control seed
part is a difference in the game's logic that the bot's own route never meets. Results: build/retailmonkey/.
"""
import argparse
import glob
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retailrun  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'retailmonkey')
LEAD = 60
MOVES = [('UP', 10, 70, 22), ('UP+LEFT', 4, 30, 10), ('UP+RIGHT', 4, 30, 10), ('LEFT', 3, 25, 5), ('RIGHT', 3, 25, 5),
         ('DOWN', 4, 25, 4), ('UP+A', 8, 40, 9), ('UP+A+B', 15, 60, 9), ('UP+B', 15, 70, 7), ('B', 10, 60, 6),
         ('A', 5, 30, 3), ('A+B', 15, 50, 3), ('LEFT+A', 5, 20, 2), ('RIGHT+A', 5, 20, 2), ('DOWN+A', 5, 20, 2),
         ('UP+L', 15, 60, 4), ('DOWN+L', 10, 40, 2), ('X', 5, 25, 1), ('Z', 5, 25, 1), ('DOWN+B', 20, 60, 4),
         ('LEFT+B', 15, 50, 2), ('RIGHT+B', 15, 50, 2), ('R', 10, 40, 1), ('-', 5, 40, 3)]


def tail(seed, ticks):
    """[(ticks, keys)]: a random player's, a tap of the guns or a roll with some moves."""
    rng, out, left = random.Random(seed), [], ticks
    while left > 0:
        keys, least, most, _ = rng.choices(MOVES, [m[3] for m in MOVES])[0]
        n = min(left, rng.randint(least, most))
        left -= n
        if n > 3 and rng.randrange(12) == 0:
            tap = 'C' if rng.randrange(3) else 'Y'
            out.append((3, tap if keys == '-' else f'{keys}+{tap}'))
            n -= 3
        out.append((n, keys))
    return out


def cut(path, ticks):
    """The replay's lines up to its first ticks."""
    out, n = [], 0
    for line in open(path):
        m = re.match(r'(\d+) (\S+)\s*$', line)
        if not m:
            out.append(line)
            continue
        k = min(int(m.group(1)), ticks - n)
        if k > 0:
            out.append(f'{k} {m.group(2)}\n')
            n += k
        if n >= ticks:
            return out
    return None


def play(a, state, seed, worker):
    tick = int(re.search(r'_(\d+)\.mcs$', state).group(1))
    replay, name = f'{OUT}/{tick}_{seed}.rpl', f'{tick}_{seed}'
    head = cut(a.replay, a.host_tick(tick + LEAD))
    if head is None:
        return name, 'past the end of the replay'
    with open(replay, 'w', newline='\n') as f:
        f.writelines(head + [f'{n} {k}\n' for n, k in tail(seed, a.ticks)])
    # each worker's records over its last try's (the host's whole run is 25 MB), the try's own kept
    run = subprocess.run([sys.executable, '-I', a.retailrun, replay, f'{OUT}/w{worker}.txt', '--name', f'rmonk{worker}',
                          '--state', os.path.abspath(state)], cwd=ROOT, capture_output=True, text=True, errors='replace')
    log = run.stdout + run.stderr
    for end in ('.txt', '_host.txt', '_held.png'):
        if os.path.exists(f'{OUT}/w{worker}{end}'):
            os.replace(f'{OUT}/w{worker}{end}', f'{OUT}/{name}{end}')
    open(f'{OUT}/{name}.log', 'w').write(log)
    said = [s for s in log.splitlines() if re.search(r'ALIKE|PART|LOST|no game tick since|rror:', s)]
    if said and 'no game tick since' in said[0] and 'PART' not in log:
        last = [r for r in open(f'{OUT}/{name}.txt') if r.startswith('rec ')][-1:] if os.path.exists(f'{OUT}/{name}.txt') else []
        dead = last and int(last[0].split(' health ')[1].split()[0]) <= 0
        return name, 'alike till ' + ('she died' if dead else 'retail held in a menu') + ': ' + said[0].strip()[:40]
    return name, said[0].strip() if said else 'no verdict: ' + log[-200:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('replay')
    ap.add_argument('states')
    ap.add_argument('--seeds', type=int, default=2)
    ap.add_argument('--first-seed', type=int, default=1)
    ap.add_argument('--ticks', type=int, default=2400)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--only')
    ap.add_argument('--retailrun', default=os.path.join(ROOT, 'tools', 'retailrun.py'))
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    states = sorted(glob.glob(a.states), key=lambda s: int(re.search(r'_(\d+)\.mcs$', s).group(1)))
    if a.only:
        states = [s for s in states if re.search(r'_(\d+)\.mcs$', s).group(1) in a.only.split(',')]
    # the states are named by retail's game ticks; the replay has the inventory's between them
    _, keys, _ = retailrun.read_replay(a.replay)
    kept, _ = retailrun.split_inventory(keys, retailrun.host_records(a.replay, len(keys), f'{OUT}/hostrun.txt'))
    a.host_tick = lambda t: kept[min(t, len(kept) - 1)]
    jobs = [(s, a.first_seed + k) for k in range(a.seeds) for s in states]
    free = list(range(a.workers))

    def one(job):
        w = free.pop()
        try:
            return play(a, *job, w)
        finally:
            free.append(w)

    with ThreadPoolExecutor(a.workers) as ex:
        for name, said in ex.map(one, jobs):
            print(f'{name}: {said}', flush=True)


if __name__ == '__main__':
    main()
