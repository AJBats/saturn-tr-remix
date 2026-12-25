"""Random buttons in the menus of a release disc in Mednafen, from power-on: title, inventory, options, passport, saves.

    make disc BUILD=build/rel
    python -I tools/menumonkey.py build/rel [--seeds 4] [--first-seed 1] [--blanks 20000] [--sav FILE.bkr] [--play LOG]

Watches for the crash screen (saturn/crash.cpp, which also comes up when the game loop stands still) and for pictures
that stay black. Each seed's buttons are written to build/menumonkey/SEED.log ("BLANKS KEYS" a line; --play repeats one),
with a contact sheet of the run and the picture at a fault. --sav: the save memory it starts with, else what the last
run left, empty at first.
"""
import argparse
import glob
import itertools
import os
import random
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from PIL import Image  # noqa: E402
import capture  # noqa: E402
import perfsoak  # noqa: E402

OUT = os.path.join(ROOT, 'build', 'menumonkey').replace(os.sep, '/')
BOOT = 1500             # vertical blanks before the first button: the BIOS, the disc's checks
BLACK = 1500            # vertical blanks of black before it counts: past a load's
LOOK = 60               # vertical blanks between looks


def moves(seed):
    """Taps for the rings (turn, choose, back), quick mashing, and holds; START often, as it opens the inventory."""
    r = random.Random(seed)
    turn, choose = ['LEFT', 'RIGHT', 'UP', 'DOWN'], ['C', 'C', 'C', 'A', 'B', 'START']
    while True:
        kind = r.random()
        if kind < 0.45:         # a menu's pace
            yield r.randint(3, 8), r.choice(turn)
            yield r.randint(10, 40), ''
        elif kind < 0.80:
            yield r.randint(3, 8), r.choice(choose)
            yield r.randint(10, 60), ''
        elif kind < 0.92:       # mashing, a button on the last one's heels
            for _ in range(r.randint(3, 12)):
                yield r.randint(1, 3), r.choice(turn + choose)
                yield r.randint(1, 3), ''
        elif kind < 0.97:       # two at once
            yield r.randint(2, 30), r.choice(turn) + '+' + r.choice(choose + ['X', 'Y', 'Z', 'L', 'R'])
            yield r.randint(1, 20), ''
        else:
            yield r.randint(60, 300), r.choice(['', *turn, 'C'])


def run(a, seed, script):
    tag = 'menumonk'
    perfsoak.timed_home(tag, True)
    if a.sav:
        kept = glob.glob(f'{ROOT}/build/{tag}_home/sav/*.bkr')
        if not kept:
            sys.exit('run a seed without --sav first: the file to put it over has the disc in its name')
        for f in kept:
            shutil.copyfile(a.sav, f)
    m = capture.Mednafen(f'{a.disc}/disc/tomb.cue', tag, fast=True, life=3 * 3600)
    crashed = perfsoak.symbol(a.disc, '__ZL8gCrashed')
    for f in (f'{OUT}/{seed}_look.png', f'{OUT}/{seed}_fault.png'):
        if os.path.exists(f):
            os.replace(f, f'{OUT}/{seed}_old.png')
    at, looked, dark, looks, end, log = 0, 0, 0, [], None, open(f'{OUT}/{seed}.log', 'w', newline='\n')
    held = []
    try:
        m.send('deterministic', 'deterministic', 10)
        for blanks, keys in script:
            if at >= a.blanks or end:
                break
            now = [k for k in keys.split('+') if k]
            for k in held:
                m.send(f'input_release {k}', 'ok input_release', 10)
            for k in now:
                m.send(f'input {k}', 'ok input', 10)
            held = now
            log.write(f'{blanks} {keys}\n')
            m.send(f'frame_advance {blanks}', 'done frame_advance', 600)
            at += blanks
            if at - looked < LOOK:
                continue
            path = f'{OUT}/{seed}_look.png'
            m.send(f'screenshot {path}', 'screenshot', 30)      # (Mednafen writes over no file)
            os.replace(path, f'{OUT}/{seed}_last.png')
            im = Image.open(f'{OUT}/{seed}_last.png').convert('RGB')
            dark = dark + at - looked if im.convert('L').getextrema()[1] < 12 else 0
            looked = at
            if len(looks) * a.blanks < at * 48:
                looks.append(im.resize((176, 120)))
            if m.read(crashed, 1) != b'\0' and at > BOOT:
                end = 'CRASH SCREEN'
            elif dark >= BLACK:
                end = f'BLACK for {dark} blanks'
        if end:
            m.send('frame_advance 30', 'done frame_advance', 60)
            m.send(f'screenshot {OUT}/{seed}_fault.png', 'screenshot', 30)
    finally:
        log.close()
        m.quit()
    sheet = Image.new('RGB', (8 * 176, (len(looks) + 7) // 8 * 120))
    for i, im in enumerate(looks):
        sheet.paste(im, (i % 8 * 176, i // 8 * 120))
    sheet.save(f'{OUT}/{seed}_sheet.png')
    return f'{end or "fine"} after {at} blanks'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('disc')
    ap.add_argument('--seeds', type=int, default=4)
    ap.add_argument('--first-seed', type=int, default=1)
    ap.add_argument('--blanks', type=int, default=20000)
    ap.add_argument('--sav')
    ap.add_argument('--play')
    a = ap.parse_args()
    a.disc = os.path.abspath(a.disc).replace(os.sep, '/')
    os.makedirs(OUT, exist_ok=True)
    if a.play:
        script = [(int(p[0]), p[1] if len(p) > 1 else '') for p in map(str.split, open(a.play))]
        a.blanks = sum(n for n, _ in script)
        print('again:', run(a, 'again', script))
        return
    for seed in range(a.first_seed, a.first_seed + a.seeds):
        print(seed, run(a, seed, itertools.chain([(BOOT, '')], moves(seed))), flush=True)


if __name__ == '__main__':
    main()
