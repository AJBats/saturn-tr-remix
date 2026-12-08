"""A PROJECT_CHECK build at its spot in Mednafen: how the meshes the DSP projects compare with the CPU's arithmetic.
python -I tools/projectcheck.py DISC [--at FRAME] [--name NAME] [--pictures]

Boots DISC (a folder with tomb.cue and 0MAIN.elf, built with PROJECT_CHECK=1) in a Mednafen of its own, runs to the
debug frame asked for, then reads gProjectCheck: the vertices checked, the same as the CPU's, x or y a pixel off,
more, z or the clip flags different; and gRoomCheck, the rooms' vertices the DSP projected, the same way. Takes a screenshot (build/NAME.png).

--pictures: the same moment twice from one saved state, the CPU's x and y kept (gProjectCpu poked) and the DSP's, as
build/NAME_cpu.png and build/NAME_dsp.png, and build/NAME_sheet.png: the two, the pixels that differ in red over the
DSP's picture dimmed, and the part of the frame where they differ enlarged."""
import argparse
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '/tools')
from capture import Mednafen  # noqa: E402

MAIN = os.path.join(os.path.dirname(ROOT), 'TombRaiderSaturn')
NM = MAIN + '/toolchain/gcc-14.2.0/sh2eb-elf/bin/sh2eb-elf-nm'
ap = argparse.ArgumentParser()
ap.add_argument('disc')
ap.add_argument('--at', type=int, default=200)
ap.add_argument('--name', default='projectcheck')
ap.add_argument('--pictures', action='store_true')
ap.add_argument('--label', default='meshes and rooms')
args = ap.parse_args()
S = {}
for line in subprocess.run([NM, f'{args.disc}/0MAIN.elf'], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if len(p) == 3:
        S[p[2]] = int(p[0], 16)
check = next(a for n, a in S.items() if 'gProjectCheck' in n)
cpu = next(a for n, a in S.items() if 'gProjectCpu' in n)
rooms = next((a for n, a in S.items() if 'gRoomCheck' in n), None)
traced = next((a for n, a in S.items() if 'tracedFrames' in n), None)
m = Mednafen(f'{args.disc}/tomb.cue', args.name)
try:
    def stats():
        return struct.unpack('>20I', m.read(S['_gStats'], 80))

    def debug_frame():
        return m.word(traced) if traced else stats()[6]
    m.send('run_to_frame 900', 'done run_to_frame', 900)
    for _ in range(600):
        if debug_frame() >= args.at:
            break
        m.send('frame_advance 4', 'done frame_advance', 60)
    else:
        sys.exit('the game never reached the debug frame asked for')
    c = struct.unpack('>5I', m.read(check | 0x20000000, 20))
    rc = struct.unpack('>7I', m.read(rooms | 0x20000000, 28)) if rooms else None
    m.send(f'screenshot {ROOT}/build/{args.name}.png'.replace(os.sep, '/'), 'screenshot', 30)
    if args.pictures:
        state = f'{ROOT}/build/{args.name}.mcs'.replace(os.sep, '/')
        m.send(f'save_state {state}', 'ok save_state', 120)
        frames = {}
        for kind, flag in (('cpu', 1), ('dsp', 0)):
            m.send(f'load_state {state}', 'ok load_state', 120)
            m.send(f'poke {cpu | 0x20000000:08X} 00 00 00 {flag:02X}', 'ok poke', 10)
            m.send('frame_advance 12', 'done frame_advance', 60)
            frames[kind] = stats()
            m.send(f'screenshot {ROOT}/build/{args.name}_{kind}.png'.replace(os.sep, '/'), 'screenshot', 30)
        if frames['cpu'][6] != frames['dsp'][6]:
            print(f"the two runs are at different frames ({frames['cpu'][6]}, {frames['dsp'][6]}): "
                  'the pictures are not of one moment')
finally:
    m.quit()
n = max(c[0], 1)
print(f'debug frame {args.at}: {c[0]} projected vertices checked; the same {c[1]} ({100 * c[1] / n:.2f}%), '
      f'a pixel off {c[2]} ({100 * c[2] / n:.2f}%), more {c[3]}, z or clip flags different {c[4]}')
if rc:
    n = max(rc[0], 1)
    print(f'rooms: {rc[0]} vertices the DSP projected checked; the same {rc[1]} ({100 * rc[1] / n:.2f}%), '
          f'a pixel off {rc[2]} ({100 * rc[2] / n:.2f}%), more on the frame {rc[3]}, more off it {rc[6]}; '
          f'odd vertices placed from the DSP x y z {rc[4]}, wrong {rc[5]}')

if args.pictures:
    import time
    from PIL import Image, ImageDraw
    time.sleep(1)
    a = Image.open(f'{ROOT}/build/{args.name}_cpu.png').convert('RGB')
    b = Image.open(f'{ROOT}/build/{args.name}_dsp.png').convert('RGB')
    w, h = a.size
    pa, pb = a.load(), b.load()
    diff = Image.eval(b.convert('L'), lambda v: v // 3).convert('RGB')
    pd = diff.load()
    box = [w, h, 0, 0]
    n = 0
    for y in range(h):
        for x in range(w):
            if pa[x, y] != pb[x, y]:
                n += 1
                pd[x, y] = (255, 40, 40)
                box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
    print(f'{n} pixels of {w * h} differ ({100 * n / (w * h):.2f}%)')
    k = 2
    panels = [('CPU projection (main)', a), (f'DSP projection ({args.label})', b), (f'pixels that differ: {n}', diff)]
    rows = [panels]
    # the two biggest clusters of differing pixels (16 pixel cells with 6 or more, touching), each enlarged
    cells = {}
    for y in range(h):
        for x in range(w):
            if pa[x, y] != pb[x, y]:
                cells[x // 16, y // 16] = cells.get((x // 16, y // 16), 0) + 1
    dense = {c for c, v in cells.items() if v >= 6}
    clusters = []
    while dense:
        todo, group = [dense.pop()], []
        while todo:
            cx, cy = todo.pop()
            group.append((cx, cy))
            for nb in ((cx + i, cy + j) for i in (-1, 0, 1) for j in (-1, 0, 1)):
                if nb in dense:
                    dense.remove(nb)
                    todo.append(nb)
        clusters.append(group)
    clusters.sort(key=lambda g: -sum(cells[c] for c in g))
    for group in clusters[:2]:
        x0 = max(min(c[0] for c in group) * 16 - 8, 0)
        y0 = max(min(c[1] for c in group) * 16 - 8, 0)
        x1 = min(max(c[0] for c in group) * 16 + 24, w)
        y1 = min(max(c[1] for c in group) * 16 + 24, h)
        z = max(2, min(8, (h * k) // (y1 - y0), (w * k) // (x1 - x0)))
        rows.append([(f'{t.split(":")[0]}, {z}x', im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * z // k, (y1 - y0) * z // k),
                     Image.NEAREST)) for t, im in panels])
    label = 18
    cw = max(sum(im.size[0] * k for _, im in r) for r in rows) + 8 * (len(panels) + 1)
    chh = sum(max(im.size[1] * k for _, im in r) + label + 8 for r in rows) + 8
    sheet = Image.new('RGB', (cw, chh), (24, 24, 24))
    d = ImageDraw.Draw(sheet)
    y = 8
    for r in rows:
        x = 8
        for t, im in r:
            big = im.resize((im.size[0] * k, im.size[1] * k), Image.NEAREST)
            d.text((x, y), t, fill=(230, 230, 230))
            sheet.paste(big, (x, y + label))
            x += big.size[0] + 8
        y += max(im.size[1] * k for _, im in r) + label + 8
    sheet.save(f'{ROOT}/build/{args.name}_sheet.png')
    print(f'build/{args.name}_sheet.png')
