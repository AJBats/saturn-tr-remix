"""The whole game's picture with a switch each way, a Mednafen a level: does a change that should show nothing show?

    make disc BUILD=build/soak REPLAY=build/bot/CHAIN.rpl PERF_SOAK=1 FMV=saturn START_LIGHTING=1
    python -I tools/picsoak.py run build/soak NAME SWITCH A B [--levels LEVEL5,...] [--workers 15] [--search HI:STEP]
    python -I tools/picsoak.py report NAME

SWITCH is a 32-bit variable of the build (its C name, as _gDrawFarWanted), A and B its values either way. Each level's
worker starts it from its carry (tools/perfsoak.py) and plays the bot's replay on. Whenever Lara has moved or
turned enough since the last look, it saves the state, and from it draws a few pictures with A and a few with B.
The two are compared at their nearest moments, as the frames' pace may part them by one. Every look goes to
build/picsoak/NAME/LEVEL.jsonl: the tick, room, place and heading, the pixels that differ, those by more than
CLEAR of 255, and the list's faces each way; the pictures of one that differs clearly are kept beside it. With
--search, for a switch that is a distance (_gDrawFarWanted), B is moved up from there by STEP to HI, by halves, to the
least at which that look is alike again (need); past HI it's no doing of the switch's.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
os.chdir(ROOT)
import depthsoak  # noqa: E402
import depthstudy as ds  # noqa: E402
import perfsoak  # noqa: E402
import replaycheck  # noqa: E402

OUT = os.path.join(ROOT, 'build', 'picsoak')
BOT = 'build/bot'
CLEAR = 24              # of 255: a difference seen
KEEP = 8                # pixels clearly different: the pictures are kept
STEP = 60               # vertical blanks between looks at where she is
SETTLE = 16             # ... from the switch to the first picture
SHOTS = 3
MOVED, TURNED = 384, 0x0E00     # since the last look
LOOKS = 500             # about the most a level: at least its ticks / LOOKS from one to the next
IDLE = 12000
STATS_FACES = 4         # gStats's faces, by longword (tools/frameprof.py FIELDS)

# each level's replay: the chain its carry is in, or a replay of its own with its carry in its _c file
CHAINS = {**{k: 'CHAIN_ea89' for k in ('LEVEL1', 'LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6')},
          **{k: 'CHAIN_late' for k in ('LEVEL7A', 'LEVEL7B', 'LEVEL8A')},
          **{k: f'CHAIN_late_{k}' for k in ('LEVEL8B', 'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C')}}


def level_carry(level):
    """(replay the window reads, (tick, seeds, progress) or None from boot, the tick it ends at or None)"""
    chain = CHAINS[level]
    k = f'{BOT}/{chain}_k.rpl'
    rpl = k if os.path.exists(k) else f'{BOT}/{chain}.rpl'
    own = f'{BOT}/{chain}_c.rpl' if chain.endswith(level) else f'{BOT}/{chain}.rpl'
    carries = f'build/perfsoak/carries/{chain}.txt'
    rows = [l.split() for l in open(carries) if l.startswith('carry')] if os.path.exists(carries) else []
    for i, p in enumerate(rows):
        if p[2] == level:
            end = int(rows[i + 1][1]) if i + 1 < len(rows) else None
            return rpl, (int(p[1]), int(p[4], 16), int(p[5], 16), bytes.fromhex(p[6])), end
    end = int(rows[0][1]) if rows else None
    for l in open(own):
        p = l.split()
        if p and p[0] == 'start' and p[2] == 'newgame':
            return rpl, None, end
        if p and p[0] == 'carry':
            return rpl, (int(p[1]), int(p[2], 16), int(p[3], 16), bytes.fromhex(p[4])), end
    sys.exit(f'{own}: no carry for {level}')


def level_id(level):
    return ds.level_ids().index('LVL_TR1_' + level.replace('LEVEL', ''))


def worker(a):
    import numpy as np
    from PIL import Image
    rpl, carry, end = level_carry(a.level)
    cap, syms, cursor, ring, window, _ = depthsoak.tools(a.disc, rpl)
    # fifteen discs in memory are more than the PC has free
    popen = subprocess.Popen

    def lean(cmd, *p, **k):
        if '-cd.image_memcache' in cmd:
            cmd = list(cmd)
            cmd[cmd.index('-cd.image_memcache') + 1] = '0'
        return popen(cmd, *p, **k)
    cap.subprocess.Popen = lean
    raw = cap.symbols(f'{a.disc}/0MAIN.elf')
    switch = cap.symbol(raw, a.switch) | 0x20000000
    stats = cap.symbol(raw, '_gStats')
    mine = level_id(a.level)
    swept = next((v[0][0] for k, v in raw.items() if 'gSceneSwept' in k), None)
    out = os.path.join(OUT, a.name)
    pics = os.path.join(out, a.level)
    os.makedirs(pics, exist_ok=True)
    # on from where a worker whose Mednafen crashed left off: the level played again to there, unlooked at
    jsonl = os.path.join(out, f'{a.level}.jsonl')
    done = [json.loads(l)['tick'] for l in open(jsonl)] if a.resume and os.path.exists(jsonl) else []
    log = open(jsonl, 'a' if done else 'w')
    state = perfsoak.path(os.path.join(pics, 's.mc0'))
    m = cap.Mednafen(f'{a.disc}/disc/tomb.cue', f'px{a.name}{a.level}', fast=True, life=6 * 3600)

    def advance(n):
        m.send(f'frame_advance {n}', 'done frame_advance', 1800)

    def newest():
        data = m.read(ring, replaycheck.REC.size * replaycheck.RING)
        return max((replaycheck.REC.unpack_from(data, i * replaycheck.REC.size) for i in range(replaycheck.RING)),
                   key=lambda r: r[0])

    def shots(value, tag):
        m.send(f'load_state {state}', 'load_state', 60)
        m.send(f'poke {switch:08X} ' + ' '.join(f'{b:02x}' for b in struct.pack('>i', value)), 'ok poke', 10)
        if m.word(switch) != value & 0xFFFFFFFF:
            sys.exit('the switch did not take')
        advance(SETTLE)
        got = []
        for k in range(SHOTS):
            p = perfsoak.path(os.path.join(pics, f'{tag}{k}.png'))
            if os.path.exists(p):
                os.remove(p)
            m.send(f'screenshot {p}', 'screenshot', 30)
            advance(2)
            for _ in range(200):
                try:
                    with Image.open(p) as im:
                        got.append(np.asarray(im.convert('RGB')).astype(np.int16))
                    break
                except (OSError, SyntaxError):
                    time.sleep(0.02)
            else:
                sys.exit(f'{p}: no picture')
        return got, m.word(stats + 4 * STATS_FACES), newest()[0]

    def nearest(pa, pb):
        best = None
        for i in range(SHOTS):
            for j in range(max(0, i - 1), min(SHOTS, i + 2)):
                d = np.abs(pa[i] - pb[j]).max(2)
                s = (int((d > CLEAR).sum()), int((d > 0).sum()), i, j)
                best = min(best, s) if best else s
        return best

    first_tick = carry[0] if carry else 0
    gap = ((end or sum(n for n, _ in window.pairs)) - first_tick) // LOOKS
    looked = max(done) if done else -gap
    looks = kept = idle = 0
    last = None
    t0 = time.time()
    try:
        m.send('deterministic', 'deterministic', 10)
        m.send(f'breakpoint {perfsoak.symbol(a.disc, "_replayCarryPoint"):08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 900)
        if carry:
            tick, seed_logic, seed_draw, progress = carry
            at, first = perfsoak.pair_at(window, tick)
            data = struct.pack('>7I', 1, mine, tick, at, first, seed_logic, seed_draw) + progress
            m.send(f'poke {perfsoak.symbol(a.disc, "_gReplayCarry"):x} ' + ' '.join(f'{b:02x}' for b in data),
                   'ok poke', 30)
            window.written = at
            window.fill(m, at)
        m.send('breakpoint_clear', 'breakpoint', 10)
        pairs, here = len(window.pairs), False
        ran = 0
        while idle < IDLE:
            advance(STEP)
            idle += STEP
            at = m.word(cursor)
            level = m.word(syms['gLevelID'])
            if here and (level != mine or at >= pairs):
                break
            window.fill(m, min(at, pairs))
            rec = newest()
            if level != mine or rec[1] != mine:
                continue
            if not here and swept:
                print(f'frames cleared each frame: {m.read(swept, 1)[0]}', flush=True)
            here = True
            if end is not None and rec[0] > ran:
                idle = 0        # a long rest in the play (the Colosseum's is 24,080 ticks): the level's end is known
            ran = max(ran, rec[0])
            if end is not None and rec[0] >= end - 60:
                break
            place = rec[2:7]
            if last and place[0] == last[0] and sum(abs(p - q) for p, q in zip(place[1:4], last[1:4])) < MOVED and \
                    abs((place[4] - last[4] + 0x8000 & 0xFFFF) - 0x8000) < TURNED:
                continue
            idle = 0
            if rec[0] < looked + gap:
                continue
            looked = rec[0]
            last = place
            idle = 0
            m.send(f'save_state {state}', 'save_state', 60)
            pa, fa, ta = shots(a.a, 'a')
            pb, fb, tb = shots(a.b, 'b')
            clear, any_, i, j = nearest(pa, pb)
            looks += 1
            row = dict(tick=rec[0], room=place[0], pos=place[1:4], yaw=place[4], clear=clear, any=any_, faces=[fa, fb],
                       ticks=[ta, tb])
            if clear >= KEEP:
                Image.fromarray(np.concatenate([pa[i], pb[j]], 1).astype(np.uint8)).save(
                    os.path.join(pics, f'{rec[0]:07}_{clear}.png'))
                kept += 1
                if a.search:
                    hi, step = (int(v) for v in a.search.split(':'))
                    lo, top = 0, (hi - a.b) // step + 1      # alike at top or past what's searched
                    while top - lo > 1:
                        mid = (lo + top) // 2
                        if nearest(pa, shots(a.b + mid * step, 'c')[0])[0] >= KEEP:
                            lo = mid
                        else:
                            top = mid
                    row['need'] = a.b + top * step
            log.write(json.dumps(row) + '\n')
            log.flush()
            m.send(f'load_state {state}', 'load_state', 60)
            if looks % 50 == 0:
                print(f'{looks} looks, {kept} kept, tick {rec[0]}, {time.time() - t0:.0f} s', flush=True)
        if a.words:
            name, n = a.words.split(':')
            data = m.read(cap.symbol(raw, name) & 0x1FFFFFFF, 4 * int(n))
            print(f'{name}:', *struct.unpack(f'>{n}I', data), flush=True)
    finally:
        m.quit()
    print(f'done: {looks} looks, {kept} kept, {time.time() - t0:.0f} s', flush=True)


def run(a):
    levels = a.levels.split(',') if a.levels else list(CHAINS)
    logs = os.path.join(OUT, a.name, 'logs')
    os.makedirs(logs, exist_ok=True)
    running = []
    for k in levels:
        while len(running) >= a.workers:
            time.sleep(5)
            running = [p for p in running if p.poll() is None]
        running.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), 'worker', a.disc, a.name, a.switch,
                                         str(a.a), str(a.b), k] + (['--search', a.search] if a.search else []), stdout=open(f'{logs}/{k}.txt', 'w'),
                                        stderr=subprocess.STDOUT))
        time.sleep(2)
    for p in running:
        p.wait()
    print('all levels done', flush=True)


def report(a):
    print(f'{"level":9} {"looks":>6} {"same":>6} {"clear":>6} {"worst":>6}  faces a frame, A -> B')
    for k in CHAINS:
        p = os.path.join(OUT, a.name, f'{k}.jsonl')
        if not os.path.exists(p):
            continue
        rows = [json.loads(l) for l in open(p)]
        if not rows:
            print(f'{k:9} none')
            continue
        fa, fb = (sum(r['faces'][i] for r in rows) / len(rows) for i in (0, 1))
        log = os.path.join(OUT, a.name, 'logs', f'{k}.txt')
        tail = open(log).read().strip().splitlines()[-1:] if os.path.exists(log) else []
        need = sorted((r['need'] for r in rows if 'need' in r), reverse=True)
        print(f'{k:9} {len(rows):6} {sum(r["any"] == 0 for r in rows):6} {sum(r["clear"] >= KEEP for r in rows):6} '
              f'{max(r["clear"] for r in rows):6}  {fa:5.0f} -> {fb:5.0f} ({fb - fa:+.0f})  rooms '
              f'{len({r["room"] for r in rows})}  need {need[:4]}  {tail[0][:50] if tail else ""}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('run')
    p.add_argument('disc'), p.add_argument('name'), p.add_argument('switch')
    p.add_argument('a', type=int), p.add_argument('b', type=int)
    p.add_argument('--levels'), p.add_argument('--workers', type=int, default=15), p.add_argument('--search')
    p = sub.add_parser('worker')
    p.add_argument('disc'), p.add_argument('name'), p.add_argument('switch')
    p.add_argument('a', type=int), p.add_argument('b', type=int), p.add_argument('level')
    p.add_argument('--search')
    p.add_argument('--words', help='SYMBOL:COUNT, a table of the build\'s printed at the level\'s end')
    p.add_argument('--resume', action='store_true', help='on from the last look of a run whose Mednafen crashed')
    p = sub.add_parser('report')
    p.add_argument('name')
    args = ap.parse_args()
    {'run': run, 'worker': worker, 'report': report}[args.cmd](args)
