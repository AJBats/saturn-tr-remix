"""Every sound retail asks for against every sound we ask for, over a replay both play: tick, sound, flags and place.

    python -I tools/sounddiff.py REPLAY RETAIL [--from TICK] [--list N]

RETAIL is tools/retailrun.py's --sounds file (one run's, or several joined). The host is run for ours (HOST_LOGIC and
HOST_DATA as there; CALLS=1, host/host.cpp). A call missing on one side is looked for at the ticks beside it, then with
another place, before it counts as missing. The sound sources' calls aren't in it (retail's data lost their places,
issue 380), and heard or not isn't asked: a call too far off is a call. Told by sound, caller and level, most first.
"""
import argparse
import bisect
import collections
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import retailrun as rr  # noqa: E402

LEVEL_NAMES = {2: '1', 3: '2', 4: '3A', 5: '3B', 7: '4', 8: '5', 9: '6', 10: '7A', 11: '7B', 13: '8A', 14: '8B', 15: '8C',
               16: '10A', 18: '10B', 20: '10C'}


RING = range(108, 117)     # the inventory's sounds


def low(v):
    return (v >> 2) & 0xFFFF


def host_calls(replay, ticks, late):
    rel = os.path.relpath(replay, rr.ROOT).replace('\\', '/')
    env = dict(os.environ, REPLAY=rel, CALLS='1', MSYS_NO_PATHCONV='1', WSLENV='REPLAY:CALLS')
    out = subprocess.Popen(['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', rr.ROOT.replace('\\', '/'), '--', 'qemu-ppc', rr.HOST,
                            os.environ.get('HOST_DATA', 'build/data'), '-', str(ticks)], env=env, stdout=subprocess.PIPE, text=True)
    for line in out.stdout:
        w = line.split()
        if w and w[0] == 'call' and int(w[2]) >= 0:
            t, sound, where, placed, x, y, z = map(int, w[1:8])
            yield t + late, (sound, where, low(x), low(y), low(z)) if placed else (sound, where, 0, 0, 0), w[8]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('replay')
    ap.add_argument('retail')
    ap.add_argument('--from', dest='start', type=int, default=0, help="the host's tick to compare from")
    ap.add_argument('--to', type=int, default=0, help='and the last (a run whose games parted there)')
    ap.add_argument('--list', type=int, default=6, help='ticks shown of each')
    args = ap.parse_args()
    _level, keys, carry, host = rr.host_run(args.replay, 0, os.path.splitext(args.retail)[0] + '_hostrun.txt')
    late = 1 if carry else 0        # (its first key is the level's load, no tick of the host's replay)
    kept, _script = rr.split_inventory(keys, host)
    kept_at = bytearray(len(keys) + 1)
    for t in kept:
        kept_at[t] = 1
    retail, lost = [], []
    for line in open(args.retail):
        w = line.split()
        if w[0] == 'lost':
            lost.append(int(w[1]))
            continue
        i, sound, where, x, y, z = map(int, w[:6])
        if 1 <= i <= len(kept):
            retail.append((kept[i - 1], (sound, where, x, y, z), w[6]))
    if not retail:
        sys.exit('no calls in ' + args.retail)
    first, last = max(args.start, min(r[0] for r in retail)), max(r[0] for r in retail)
    if args.to:
        last = min(last, args.to)
    retail = [r for r in retail if first <= r[0] <= last]
    # a stay in the inventory is one moment to retail's counter, the next game tick's: so ours too
    after = [0] * (len(keys) + 1)
    for t in range(len(keys) - 1, -1, -1):
        after[t] = t if kept_at[t] else after[t + 1]
    ours = [(after[c[0] + 1] if c[1][0] in RING and host[c[0]]['inv'] else c[0], *c[1:]) for c in host_calls(args.replay, min(len(keys), last + 2), late)]
    ours = [c for c in ours if first <= c[0] <= last]
    print(f'ticks {first} to {last}: retail {len(retail)} calls, ours {len(ours)}; lost at {lost}')

    def unmatched(a, b, key, near):
        """The calls of each left once each is paired with one of the other alike by key within near ticks."""
        at = collections.defaultdict(list)
        for n, c in enumerate(b):
            at[key(c)].append((c[0], n))
        used, left = set(), []
        for c in a:
            l = at[key(c)]
            k = bisect.bisect_left(l, (c[0] - near, -1))
            while k < len(l) and l[k][0] <= c[0] + near and l[k][1] in used:
                k += 1
            if k < len(l) and l[k][0] <= c[0] + near:
                used.add(l[k][1])
                pairs[near, key is whole].append((c, b[l[k][1]]))
            else:
                left.append(c)
        return left, [c for n, c in enumerate(b) if n not in used]

    def whole(c):
        # (with no place the flags aren't asked)
        return c[1] if any(c[1][2:]) else c[1][0]

    def sound(c):
        return c[1][0]
    pairs = collections.defaultdict(list)
    r, o = unmatched(retail, ours, whole, 0)
    r, o = unmatched(r, o, whole, 3)
    r, o = unmatched(r, o, sound, 0)
    r, o = unmatched(r, o, sound, 3)
    level = lambda t: LEVEL_NAMES.get(host[t - 1]['level'], '-') if t - 1 in host else '-'  # noqa: E731

    def told(title, calls):
        groups = collections.defaultdict(list)
        for c, what in calls:
            groups[c[1][0], c[1][1], c[2], what].append(c[0])
        print(f'{title}: {len(calls)}')
        for (s, w, caller, what), ticks in sorted(groups.items(), key=lambda g: -len(g[1])):
            print(f'  sound {s:3} flags {w} from {caller} {what}: {len(ticks)}, levels '
                  f'{" ".join(sorted({level(t) for t in ticks}))}, ticks {" ".join(map(str, ticks[:args.list]))}')
    told('retail alone', [(c, '') for c in r])
    told('ours alone', [(c, '') for c in o])
    told('at another tick', [(a, f'({b[0] - a[0]:+} ours)') for a, b in pairs[3, True]])
    placed = [(a, b) for near in (0, 3) for a, b in pairs[near, False]]
    told('from another place', [(a, '' if a[1][1] == b[1][1] else f'(ours flags {b[1][1]})') for a, b in placed])
    apart = collections.defaultdict(list)
    for a, b in placed:     # (the places kept are quarter units)
        apart[a[1][0], a[2]].append(4 * max(min((p - q) & 0xFFFF, (q - p) & 0xFFFF) for p, q in zip(a[1][2:], b[1][2:])))
    for (s, caller), far in sorted(apart.items(), key=lambda g: -max(g[1])):
        far.sort()
        print(f'  sound {s:3} from {caller}: {len(far)} apart by {far[0]} to {far[-1]}, half within {far[len(far) // 2]}')


if __name__ == '__main__':
    main()
