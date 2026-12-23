"""What a saved game doesn't bring back, over the bot's whole game: the lines of host/savetest.h's saves and loads, sorted.

    python -I tools/savesweep.py run REPLAY[:EVERY] ... [--jobs 8] [--out build/savesweep]
    python -I tools/savesweep.py death REPLAY[:EVERY] ... [--jobs 8] [--out build/deathsweep]
    python -I tools/savesweep.py report [--out build/savesweep] [--all] [--level LEVEL4] [--type 48]

run plays each replay (build/bot/NAME.rpl) on the host, and at every EVERY ticks saves and loads the game in a fork of
it, shared out over the jobs; report groups what differed by the kind of thing (an item's type, a sector, a box) and
field, with how many of the loads had it, in which levels, and the first example. A field nothing after a load reads
(IGNORE, each with why) is left out unless --all.

death (host/deathtest.h) saves there, plays on at random, dies, and picks each kind of row the passport offers: nothing
done since the save may show in what loads, nor a menu stand in its way. PICKUPS=1 on the host lists the pickups with a
trigger under them.
"""
import argparse, collections, concurrent.futures, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = os.environ.get('HOST_LOGIC', 'build/host/logic')
DATA = os.environ.get('HOST_DATA', 'build/hostdata')

# (kind, field): why a difference there is no loss
IGNORE = {
    ('item', 'roomFloor'): 'worked out again by each update that reads it',
    ('lara', 'healthTimer'): 'the health bar shown for a while after a load',
    ('lara', 'lastInput'): 'the pad, read again',
    ('lara', 'hitTimer'): 'how long she has been hit, a few ticks',
    ('lara', 'headX'): 'her look, eased back', ('lara', 'headY'): 'her look, eased back',
    ('lara', 'torsoX'): 'her look, eased back', ('lara', 'torsoY'): 'her look, eased back',
    ('lara', 'targetR'): 'found again', ('game', 'dynSectors'): 'how many are copied, not what they say',
}


# what each check's lines start with, and how the host is asked for it
CHECKS = {
    'run': ('SAVETEST={step} SAVESHARD={shard}', 'build/savesweep'),
    'death': ('DEATHTEST={step} DEATH_SHARD={shard}', 'build/deathsweep'),
}


def item_names():
    names = {}
    text = open(os.path.join(ROOT, 'openlara/common.h'), encoding='utf8').read()
    m = re.search(r'#define ITEM_TYPES?\(E\)(.*?)\n\s*\n', text, re.S)
    if m:
        for i, n in enumerate(re.findall(r'E\(\s*(\w+)\s*\)', m.group(1))):
            names[i] = n
    return names


def wsl(cmd, out):
    with open(out, 'w') as f:
        return subprocess.run(['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', ROOT.replace('\\', '/'), '--', 'sh', '-c', cmd], stdout=f, stderr=f).returncode


def run(args):
    out = os.path.join(ROOT, args.out)
    os.makedirs(out, exist_ok=True)
    todo = []
    for r in args.replays:
        name, _, every = r.partition(':')
        every = int(every or 1500)
        shards = args.shards
        for k in range(shards):
            step = every * shards
            ask = CHECKS[args.what][0].format(step=step, shard=every * k + every // 3)
            cmd = (f'{ask} REPLAY=build/bot/{name}.rpl EVERY=100000000 '
                   f'qemu-ppc {HOST} {DATA} - 0 2>&1 | grep "^sv\\|^dt\\|ticks a second\\|signal"')
            todo.append((cmd, os.path.join(out, f'{name}_{k}.txt')))
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as ex:
        list(ex.map(lambda t: wsl(*t), todo))
    for _, path in todo:
        if 'ticks a second' not in open(path).read():
            print(f'{path}: the run did not reach its end')
    return report(args)


def report(args):
    out = os.path.join(ROOT, args.out)
    names = item_names()
    loads = collections.Counter()
    seen = collections.defaultdict(lambda: [0, collections.Counter(), None, collections.Counter()])
    died = []
    sizes = collections.Counter()
    for f in sorted(os.listdir(out)):
        if not f.endswith('.txt'):
            continue
        for line in open(os.path.join(out, f)):
            p = line.split()
            row = p[0].partition(':')[2] if p else ''        # the death check's: which row was picked
            if line.startswith('svdone'):
                loads[p[2]] += 1
            elif line.startswith('dtdone'):
                loads[row] += 1
            elif line.startswith('svsize'):
                sizes[p[1]] = max(sizes[p[1]], int(p[2]))
            elif line.startswith(('svdied', 'dtdied')) or 'signal' in line:
                died.append((f, line.strip()))
            elif line.startswith(('sv ', 'dt:')) and len(p) == 9:
                _, tick, level, kind, index, typ, field, a, b = p
                if (args.level and level != args.level) or (args.type and typ != args.type):
                    continue
                if not args.all and (kind, field) in IGNORE:
                    continue
                key = (f'{row}: {kind}' if row else kind, typ if kind == 'item' else '', field)
                s = seen[key]
                s[0] += 1
                s[1][level] += 1
                s[3][index] += 1
                if s[2] is None:
                    s[2] = f'{f[:-4]} tick {tick} {level} {kind} {index} {typ}: {a} -> {b}'
    print('loads: ' + ', '.join(f'{k} {v}' for k, v in loads.items()) + f' = {sum(loads.values())}')
    print('largest save, bytes: ' + ', '.join(f'{k} {v}' for k, v in sizes.most_common(5)))
    for d in died:
        print('DIED', *d)
    for (kind, typ, field), (n, levels, example, idx) in sorted(seen.items(), key=lambda t: (t[0][0], t[0][1], -t[1][0])):
        what = f'{kind} {names.get(int(typ), "type " + typ)}({typ})' if typ else kind
        print(f'{what:44} {field:14} {n:6}  {len(idx):3} of them  {",".join(l[5:] for l in levels)}\n      {example}')
    return 1 if seen or died else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=['run', 'death', 'report'])
    ap.add_argument('replays', nargs='*')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--shards', type=int, default=1)
    ap.add_argument('--out', help='build/savesweep, or build/deathsweep for death')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--level')
    ap.add_argument('--type')
    args = ap.parse_args()
    args.out = args.out or CHECKS.get(args.what, CHECKS['run'])[1]
    return report(args) if args.what == 'report' else run(args)


if __name__ == '__main__':
    sys.exit(main())
