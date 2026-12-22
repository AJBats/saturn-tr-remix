"""The views that set a level's fog line (render.cpp gFogLines), looked at again: tools/picsoak.py's search found them.

    python -I tools/foglook.py states DISC RUN LEVEL [--top 14] [--floor 15360]     a save state at each of the views with
                                                the furthest needs, build/foglook/LEVEL/TICK.mc0 (for this DISC only)
    python -I tools/foglook.py look DISC RUN LEVEL FAR [FAR ...]    from each state, the picture at 20480 and at each FAR;
                                                build/foglook/LEVEL/TICK_FAR.png: both and what differs, x 4

RUN is the folder of picsoak's LEVEL.jsonl files, DISC a build with PERF_SOAK=1 and the replay.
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
import perfsoak  # noqa: E402
import picsoak  # noqa: E402
import replaycheck  # noqa: E402

WHOLE = 20480
OUT = os.path.join(ROOT, 'build', 'foglook')


class Game:
    def __init__(self, disc, level):
        self.level = level
        self.rpl, self.carry, self.end = picsoak.level_carry(level)
        self.cap, self.syms, self.cursor, self.ring, self.window, _ = depthsoak.tools(disc, self.rpl)
        popen = subprocess.Popen

        def lean(cmd, *p, **k):
            if '-cd.image_memcache' in cmd:
                cmd = list(cmd)
                cmd[cmd.index('-cd.image_memcache') + 1] = '0'
            return popen(cmd, *p, **k)
        self.cap.subprocess.Popen = lean
        self.disc = disc
        self.raw = self.cap.symbols(f'{disc}/0MAIN.elf')
        self.switch = self.cap.symbol(self.raw, '_gDrawFarWanted') | 0x20000000
        self.m = self.cap.Mednafen(f'{disc}/disc/tomb.cue', f'fl{level}', fast=True, life=3 * 3600)
        self.m.send('deterministic', 'deterministic', 10)

    def advance(self, n):
        self.m.send(f'frame_advance {n}', 'done frame_advance', 1800)

    def newest(self):
        data = self.m.read(self.ring, replaycheck.REC.size * replaycheck.RING)
        return max((replaycheck.REC.unpack_from(data, i * replaycheck.REC.size) for i in range(replaycheck.RING)),
                   key=lambda r: r[0])

    def begin(self):
        """the level from its carry, the replay's window filled"""
        m, mine = self.m, picsoak.level_id(self.level)
        m.send(f'breakpoint {perfsoak.symbol(self.disc, "_replayCarryPoint"):08X}', 'ok breakpoint', 10)
        m.send('run', 'break pc=', 900)
        if self.carry:
            tick, seed_logic, seed_draw, progress = self.carry
            at, first = perfsoak.pair_at(self.window, tick)
            data = struct.pack('>7I', 1, mine, tick, at, first, seed_logic, seed_draw) + progress
            m.send(f'poke {perfsoak.symbol(self.disc, "_gReplayCarry"):x} ' + ' '.join(f'{b:02x}' for b in data),
                   'ok poke', 30)
            self.window.written = at
            self.window.fill(m, at)
        m.send('breakpoint_clear', 'breakpoint', 10)

    def picture(self, path):
        import numpy as np
        from PIL import Image
        if os.path.exists(path):
            os.remove(path)
        self.m.send(f'screenshot {path}', 'screenshot', 30)
        self.advance(2)
        for _ in range(200):
            try:
                with Image.open(path) as im:
                    return np.asarray(im.convert('RGB')).astype(np.int16)
            except (OSError, SyntaxError):
                time.sleep(0.02)
        sys.exit(f'{path}: no picture')

    def shots(self, state, far, tmp):
        self.m.send(f'load_state {state}', 'load_state', 60)
        self.m.send(f'poke {self.switch:08X} ' + ' '.join(f'{b:02x}' for b in struct.pack('>i', far)), 'ok poke', 10)
        self.advance(picsoak.SETTLE)
        return [self.picture(f'{tmp}{k}.png') for k in range(picsoak.SHOTS)]


def views(a):
    rows = [json.loads(l) for l in open(f'{a.run}/{a.level}.jsonl')]
    rows = sorted((r for r in rows if r.get('need', 0) >= a.floor), key=lambda r: -r['need'])[:a.top]
    return sorted(rows, key=lambda r: r['tick'])


def states(a):
    out = os.path.join(OUT, a.level)
    os.makedirs(out, exist_ok=True)
    left = views(a)
    game = Game(a.disc, a.level)
    mine = picsoak.level_id(a.level)
    t0 = time.time()
    try:
        game.begin()
        pairs = len(game.window.pairs)
        tick = game.carry[0] if game.carry else 0
        while left:
            gap = left[0]['tick'] - tick
            # a tick is two vertical blanks at the least: never past the view
            game.advance(600 if gap > 1200 else max(1, min(60, gap)))
            game.window.fill(game.m, min(game.m.word(game.cursor), pairs))
            rec = game.newest()
            if rec[1] != mine:
                if rec[1] > mine and rec[0] > left[0]['tick']:
                    break
                continue
            tick = rec[0]
            if time.time() - t0 > a.limit:
                break
            if tick < left[0]['tick']:
                continue
            row = left.pop(0)
            off = max(abs(p - q) for p, q in zip(rec[3:6], row['pos']))
            game.m.send(f'save_state {perfsoak.path(os.path.join(out, str(row["tick"]) + ".mc0"))}', 'save_state', 60)
            print(f'{a.level} {row["tick"]} at {tick} room {rec[2]} ({row["room"]}) off {off} need {row["need"]}, '
                  f'{time.time() - t0:.0f} s', flush=True)
    finally:
        game.m.quit()
    print(f'{a.level} done, {len(left)} left, {time.time() - t0:.0f} s', flush=True)


def look(a):
    import numpy as np
    from PIL import Image
    out = os.path.join(OUT, a.level)
    game = Game(a.disc, a.level)
    try:
        game.m.send('frame_advance 1', 'done frame_advance', 60)
        for row in views(a):
            state = perfsoak.path(os.path.join(out, f'{row["tick"]}.mc0'))
            if not os.path.exists(state):
                continue
            tmp = perfsoak.path(os.path.join(out, 'tmp'))
            whole = game.shots(state, WHOLE, tmp)
            text = []
            for far in a.far:
                near = game.shots(state, far, tmp)
                best = None
                for i, p in enumerate(whole):
                    for j, q in enumerate(near):
                        d = np.abs(p - q).max(2)
                        s = (int((d > picsoak.CLEAR).sum()), int((d > 0).sum()), int(d.max()), i, j)
                        best = min(best, s) if best else s
                clear, any_, worst, i, j = best
                d = np.clip(np.abs(whole[i] - near[j]) * 4, 0, 255)
                Image.fromarray(np.concatenate([whole[i], near[j], d], 1).astype(np.uint8)).save(
                    os.path.join(out, f'{row["tick"]}_{far}.png'))
                text.append(f'{far}: {clear}/{any_} worst {worst}')
            print(f'{a.level} {row["tick"]} room {row["room"]} need {row["need"]}: ' + ', '.join(text), flush=True)
    finally:
        game.m.quit()


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('states', 'look'):
        p = sub.add_parser(name)
        p.add_argument('disc'), p.add_argument('run'), p.add_argument('level')
        if name == 'look':
            p.add_argument('far', type=int, nargs='+')
        p.add_argument('--top', type=int, default=14)
        p.add_argument('--floor', type=int, default=15360)
        p.add_argument('--limit', type=int, default=5400, help='seconds')
    args = ap.parse_args()
    {'states': states, 'look': look}[args.cmd](args)
