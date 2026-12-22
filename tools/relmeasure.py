"""The release layout's own numbers at a spot (make MEASURE=1, saturn/measure/measure.cpp), read off its report.

    python -I tools/hwtest.sh SPOT with MEASURE=1 in the environment builds the disc (build/disc)
    python -I tools/relmeasure.py sat FOLDER TAG      the Saturn: deployed, held under the run's own name till the
                                                      report is up, read, switched off; build/night/TAG_measure.*
    python -I tools/relmeasure.py med FOLDER TAG      Mednafen (both caches in full): the same, also read from memory
    python -I tools/relmeasure.py read PICTURE        a report's numbers from a picture of it
    python -I tools/relmeasure.py layoutcheck RELEASE.elf MEASURE.elf   the two laid out alike, or what differs
    python -I tools/relmeasure.py probe ASM OUT.h     (the Makefile's) measure_probe.h from probe.cpp's assembly

A measuring build is the release, every function where the release has it and its data moved by whole kilobytes,
so each cache line of both lies where the release's does (layoutcheck compares two ELFs). Its numbers are the
ones the game keeps in gStats each frame (main.cpp, render.cpp flush_c), summed over MEASURE_FRAMES frames after
MEASURE_FROM, in FRT ticks of 128 cycles:
    master work  update + render - its waits for VDP1 and the slave inside render
    spare        the frames' time - update - render (the tick wait, and the master's wait for the slave's update)
    slave work, and VDP1's own time on a list (the row SLAVEIDLE was, always 0 in a release)
"""
import json
import os
import re
import struct
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

LABELS = ('FRAMES', 'VBLANKS', 'MISSED', 'UPDATE', 'RENDER', 'VDP1WAIT', 'SLAVEWAIT', 'SLAVEWORK', 'VDP1DRAWN',
          'FACES', 'MESHES', 'ROOMS', 'MOST', 'LEVEL', 'MAGIC')
MAGIC = 0x4D454153
TICK_MS = 128 / 28636.36        # an FRT tick
VBLANK_MS = 1000 / 59.94
SCREEN_W, SCREEN_H = 352, 224   # the report bitmap as shown: 352 wide, 224 lines of background (crash.cpp)
BACK = (4, 10, 4)               # measure.cpp's report colour, 5 bits a channel

# crash.cpp's text(): 3 x 5 glyphs (font.cpp) at scale 2, 8 pixels apart; a row 11 lines down from 38
GLYPHS = {
    '0': "111101101101111", '1': "010110010010111", '2': "111001111100111", '3': "111001111001111",
    '4': "101101111001001", '5': "111100111001111", '6': "111100111101111", '7': "111001001001001",
    '8': "111101111101111", '9': "111101111001111", 'A': "010101111101101", 'B': "110101110101110",
    'C': "011100100100011", 'D': "110101101101110", 'E': "111100110100111", 'F': "111100110100100",
}


def probe(asm, out):
    text = open(asm, encoding='utf-8', errors='replace').read()
    values = {}
    for name in ('kMeasureLevel', 'kMeasureYawAt', 'kMeasureLevelSize'):
        # a namespace-scope const is internal even in extern "C": GCC names it _ZL<length><name>
        m = re.search(r'^_+(?:ZL\d+)?' + name + r':\s*\n\s*\.long\s+(-?\d+)', text, re.M)
        if not m:
            sys.exit(f'relmeasure probe: no {name} in {asm}')
        values[name] = int(m.group(1))
    with open(out, 'w') as f:
        f.write('// made by tools/relmeasure.py probe from saturn/measure/probe.cpp\n')
        f.write(f'#define MEASURE_LEVEL_ID {values["kMeasureLevel"]}\n')
        f.write(f'#define MEASURE_YAW_AT {values["kMeasureYawAt"]}\n')
        f.write(f'#define MEASURE_LEVEL_SIZE {values["kMeasureLevelSize"]}\n')


def screen_box(img):
    """The Saturn screen's place in a picture: the report's background colour's bounding box."""
    import numpy as np
    a = np.asarray(img.convert('RGB')).astype(int)
    want = np.array([c * 255 // 31 for c in BACK])
    near = (np.abs(a - want).sum(axis=2) < 60)
    rows = np.where(near.mean(axis=1) > 0.3)[0]
    cols = np.where(near.mean(axis=0) > 0.3)[0]
    if len(rows) < 20 or len(cols) < 20:
        return None
    return cols[0], rows[0], cols[-1] + 1, rows[-1] + 1


def value_rows(white, x0, x1):
    """The 15 value rows' tops and their spacing in the picture: runs of lit lines, 15 in a row equally spaced
    (a capture may crop the screen's top and bottom, so the rows place it, not the background's box)."""
    import numpy as np
    prof = white[:, x0:x1].sum(axis=1)
    runs, start = [], None
    for y, v in enumerate(prof):
        if v > 3 and start is None:
            start = y
        elif v <= 3 and start is not None:
            runs.append(start)
            start = None
    best = None
    for i in range(len(runs) - len(LABELS) + 1):
        tops = np.array(runs[i:i + len(LABELS)], float)
        steps = np.diff(tops)
        if steps.min() > 0 and steps.max() - steps.min() <= max(2, steps.mean() * 0.08):
            if best is None or steps.std() < best[1]:
                best = (tops, steps.std())
    return None if best is None else best[0]


def read_picture(path):
    """The report's numbers from a picture of it, or None if it isn't one (or doesn't read whole)."""
    from PIL import Image
    import numpy as np
    img = Image.open(path).convert('RGB')
    box = screen_box(img)
    if not box:
        return None
    x0, _, x1, _ = box
    sx = (x1 - x0) / SCREEN_W
    a = np.asarray(img).astype(int)
    lum = a.sum(axis=2) / 3
    tops = value_rows(lum > 150, int(x0), int(x0 + 200 * sx))
    if tops is None:
        return None
    sy = (tops[-1] - tops[0]) / ((len(LABELS) - 1) * 11)
    y0 = tops[0] - 38 * sy

    def lit(px, py):
        # the mean over the middle half of a glyph's 2 x 2 Saturn-pixel cell
        xa, xb = int(x0 + (px + 0.5) * sx), int(np.ceil(x0 + (px + 1.5) * sx))
        ya, yb = int(y0 + (py + 0.5) * sy), int(np.ceil(y0 + (py + 1.5) * sy))
        return lum[ya:max(yb, ya + 1), xa:max(xb, xa + 1)].mean() > 150

    values, worst = {}, 0
    for row, label in enumerate(LABELS):
        y = 38 + row * 11
        x = 8 + (len(label) + 1) * 8
        digits = ''
        for d in range(8):
            bits = ''.join('1' if lit(x + d * 8 + cx * 2, y + cy * 2) else '0' for cy in range(5) for cx in range(3))
            best = min(GLYPHS, key=lambda g: sum(p != q for p, q in zip(GLYPHS[g], bits)))
            worst = max(worst, sum(p != q for p, q in zip(GLYPHS[best], bits)))
            digits += best
        values[label] = int(digits, 16)
    if values['MAGIC'] != MAGIC or worst > 1:
        return None
    return values


def summary(v):
    n = max(v['FRAMES'], 1)
    frame = v['VBLANKS'] * VBLANK_MS / n
    update, render = v['UPDATE'] * TICK_MS / n, v['RENDER'] * TICK_MS / n
    vdp1, slave_wait = v['VDP1WAIT'] * TICK_MS / n, v['SLAVEWAIT'] * TICK_MS / n
    return {
        'frames': v['FRAMES'], 'fps': 1000 / frame, 'frame ms': frame,
        'master work': update + render - vdp1 - slave_wait, 'update': update, 'render': render,
        'vdp1 wait': vdp1, 'slave wait': slave_wait, 'spare': frame - update - render,
        'slave work': v['SLAVEWORK'] * TICK_MS / n, 'vdp1 drawn': v['VDP1DRAWN'] * TICK_MS / n,
        'most master ms': v['MOST'] * TICK_MS, 'faces': v['FACES'] / n, 'meshes': v['MESHES'] / n,
        'rooms': v['ROOMS'] / n, 'missed': v['MISSED'], 'level': v['LEVEL'],
    }


def show(name, s):
    print(f'{name}: {s["frames"]} frames, {s["fps"]:.1f} fps; master work {s["master work"]:.2f} ms (update '
          f'{s["update"]:.2f} render {s["render"]:.2f} less waits: VDP1 {s["vdp1 wait"]:.2f}, slave {s["slave wait"]:.2f}); '
          f'spare {s["spare"]:.2f}; slave work {s["slave work"]:.2f}; VDP1 drawing {s["vdp1 drawn"]:.2f}; '
          f'level {s["level"]}, scene {s["rooms"]:.1f} rooms {s["meshes"]:.1f} meshes {s["faces"]:.0f} faces; missed {s["missed"]}', flush=True)


def save(out, values, source):
    s = summary(values)
    json.dump({'values': values, 'summary': s, 'source': source}, open(out + '.json', 'w'), indent=1)
    show(os.path.basename(out), s)


def tool(name):
    # a worktree has no toolchain of its own: the main checkout's
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import maintree
    return next(p for p in (os.path.join(r, 'toolchain', 'gcc-14.2.0', 'sh2eb-elf', 'bin', 'sh2eb-elf-' + name)
                            for r in (ROOT, maintree.MAIN))
                if os.path.exists(p + '.exe') or os.path.exists(p))


def nm(elf, kinds=False):
    """Symbol to address; with kinds, symbol to its (address, kind) pairs in address order (local names repeat)."""
    out = {}
    for line in subprocess.run([tool('nm'), '-n', elf], capture_output=True, text=True).stdout.splitlines():
        p = line.split()
        if len(p) == 3 and p[1] not in 'aA':     # not the assembler's --defsym switches
            if kinds:
                out.setdefault(p[2], []).append((int(p[0], 16), p[1]))
            else:
                out[p[2]] = int(p[0], 16)
    return out


def layoutcheck(release, measure):
    """Every code symbol of the release at its address in the measuring build, every datum moved by whole
    kilobytes, and every word of the release's code the same but for those naming moved data or the wrapped
    functions. Exits 1 if not."""
    import collections
    import tempfile
    r, m = nm(release, True), nm(measure, True)
    bad = []
    for name, places in r.items():
        if len(m.get(name, [])) != len(places):
            bad.append(f'{name}: {len(places)} in the release, {len(m.get(name, []))} measuring')
            continue
        code = [p for p in places if p[1] in 'tTwW']
        data = [p for p in places if p[1] not in 'tTwW']
        for (at, _), (now, _) in zip(code, [p for p in m[name] if p[1] in 'tTwW']):
            if now != at and name != '__text_end':
                bad.append(f'code {name} moved {now - at:+d}')
        for (at, _), (now, _) in zip(data, [p for p in m[name] if p[1] not in 'tTwW']):
            if (now - at) % 1024:
                bad.append(f'datum {name} moved {now - at:+d}, not whole kilobytes')
    words = collections.Counter()
    with tempfile.TemporaryDirectory() as d:
        texts = []
        for i, elf in enumerate((release, measure)):
            path = os.path.join(d, f'{i}.bin')
            subprocess.run([tool('objcopy'), '-O', 'binary', '-j', '.text', elf, path], check=True)
            texts.append(open(path, 'rb').read())
    a, b = texts
    wrapped = {at for n in m if n.startswith('___wrap_') for at, _ in m[n]}
    for i in range(0, len(a) - 3, 4):
        if a[i:i + 4] != b[i:i + 4]:
            was, now = int.from_bytes(a[i:i + 4], 'big'), int.from_bytes(b[i:i + 4], 'big')
            if now in wrapped:
                words['names a wrap'] += 1
            elif (now - was) % 1024 == 0:
                words['names moved data'] += 1
            else:
                bad.append(f'code word at {0x06004000 + i:08x} {was:08x} -> {now:08x}')
    kinds = [k for places in r.values() for _, k in places]
    print(f'code symbols {sum(1 for k in kinds if k in "tTwW")}, data {sum(1 for k in kinds if k not in "tTwW")}; '
          f'code words differing: {dict(words)}; problems {len(bad)}')
    for line in bad[:20]:
        print('  ' + line)
    if bad:
        sys.exit(1)


def med(folder, tag):
    from capture import Mednafen
    out = os.path.join(ROOT, 'build', 'night', tag + '_measure')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sums = nm(os.path.join(os.path.dirname(folder.rstrip('/\\')), '0MAIN.elf')).get('__ZL5gSums')
    if sums is None:
        sys.exit('relmeasure med: no gSums in the build beside the disc folder (a MEASURE=1 build?)')
    home = 'rm' + re.sub(r'\W', '', tag)[-10:]
    import perfsoak
    perfsoak.timed_home(home)       # both caches modelled (ss.dbg_cem full)
    m = Mednafen(os.path.join(folder, 'tomb.cue'), home, life=3600)
    try:
        frame, values = 3000, None
        while frame < 20000:
            m.send(f'run_to_frame {frame}', 'done run_to_frame', 900)
            raw = m.read(sums, 4 * len(LABELS))
            if struct.unpack('>I', raw[-4:])[0] == MAGIC:
                values = dict(zip(LABELS, struct.unpack(f'>{len(LABELS)}I', raw)))
                break
            frame += 500
        if not values:
            sys.exit(f'{tag}: no report by frame {frame}')
        m.send('frame_advance 4', 'done frame_advance', 60)
        m.send(f'screenshot {out}.png'.replace(os.sep, '/'), 'screenshot', 30)
    finally:
        m.quit()
    seen = read_picture(out + '.png')
    print(f'the report read off the picture {"agrees" if seen == values else "DISAGREES"} with memory'
          + ('' if seen == values else f': {seen}'))
    save(out, values, 'mednafen')


def sat(folder, tag):
    import hw
    out = os.path.join(ROOT, 'build', 'night', tag + '_measure')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    hw.disc_files(folder)
    name = hw.run_name('relmeasure', tag)
    values = None
    with hw.held(name, f'a release-layout measure ({tag})'):
        hw.deploy(folder, out + '_boot.png')
        t0 = time.time()
        while time.time() - t0 < 300 and not values:
            hw.lock_needed(name)
            try:
                import contextlib
                import io
                with contextlib.redirect_stdout(io.StringIO()):
                    hw.shot(out + '.png')
                values = read_picture(out + '.png')
            except (OSError, ValueError, KeyError, SystemExit) as e:
                print(f'no picture: {e}', flush=True)
            if not values:
                time.sleep(2)
        print(f'report {"read" if values else "never read"} at {time.time() - t0:.0f} s', flush=True)
    if not values:
        sys.exit(1)
    save(out, values, 'saturn')


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == 'probe':
        probe(sys.argv[2], sys.argv[3])
    elif cmd == 'read':
        v = read_picture(sys.argv[2])
        if not v:
            sys.exit('not a report, or not read whole')
        show(sys.argv[2], summary(v))
    elif cmd == 'layoutcheck':
        layoutcheck(sys.argv[2], sys.argv[3])
    elif cmd == 'med':
        med(sys.argv[2], sys.argv[3])
    elif cmd == 'sat':
        sat(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
