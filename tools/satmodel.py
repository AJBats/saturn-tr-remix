"""What the Saturn would measure, from Mednafen: a measuring disc's (make MEASURE=1) held scene run with both caches
emulated in full, its work and its cache line fills a frame, beside the Saturn's own report of the same disc.

    python -I tools/satmodel.py run FOLDER NAME [FRAMES=120]    FOLDER: tomb.cue, its tracks and 0MAIN.elf (or build/X with disc/)
                                                    leaves build/satmodel/NAME.json

The numbers are relmeasure.py's (the game's own gStats summed over frames of its window) and the line fills of each
CPU over FILL_FRAMES frames. A held scene repeats itself, so 120 frames say what the Saturn's 1,800 do;
a scene with creatures loose needs them all (1700). MEDNAFEN_EXE names a Mednafen with cache_study_start and
ss.sh2.cost.slow (the main checkout's sibling mednafen_sat/mednafen_sat2.exe by default, branch sat-cost)."""
import array
import hashlib
import json
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
OUT = os.path.join(ROOT, 'build', 'satmodel')
FORK = os.path.join(os.path.dirname(ROOT), 'mednafen_sat', 'mednafen_sat2.exe')
LINES = 131073          # the fork's counts: low work RAM's 65536 lines, high's, the rest
FILL_FRAMES = 60
FRAMES_AT = 60          # frames into the window the sums are taken from
VDP1_SCALE = float(os.environ.get('VDP1_SCALE', 0))
# Mednafen settings over the timed home's, NAME=VALUE. Mednafen's CPUs run some 8.7% fast for this game: these two slow
# them to the Saturn's, set from main17's Midas garden and Colosseum and pin's ledge. MED_SET= for the stock speed.
SETTINGS = os.environ.get('MED_SET', 'ss.sh2.cost.slow=1350 ss.sh2.cost.slow_slave=1380').split()
KEPT = ('MOST', 'LEVEL', 'MAGIC')       # not sums


def places(folder):
    folder = folder.rstrip('/\\')
    if os.path.exists(os.path.join(folder, '0MAIN.elf')) and os.path.exists(os.path.join(folder, 'tomb.cue')):
        return os.path.join(folder, 'tomb.cue'), os.path.join(folder, '0MAIN.elf')
    return os.path.join(folder, 'disc', 'tomb.cue'), os.path.join(folder, '0MAIN.elf')


def fills(path, frames):
    c = array.array('I')
    c.frombytes(open(path, 'rb').read())
    out = {}
    for cpu, who in ((0, 'master'), (1, 'slave')):
        for k, what in enumerate(('fetches', 'code fills', 'reads', 'data fills')):
            out[f'{who} {what}'] = sum(c[cpu * LINES * 4 + k:(cpu + 1) * LINES * 4:4]) / frames
        out[f'{who} low fills'] = sum(c[cpu * LINES * 4 + i * 4 + k] for i in range(65536) for k in (1, 3)) / frames
    return out


def run(folder, name, count):
    os.environ.setdefault('MEDNAFEN_EXE', FORK)
    import perfsoak
    import relmeasure
    from capture import Mednafen
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, name)
    cue, elf = places(folder)
    sym = relmeasure.nm(elf)
    sums = next(a for n, a in sym.items() if n.endswith('gSumsE') or n == '__ZL5gSums')
    home = 'sm' + hashlib.md5(name.encode()).hexdigest()[:10]     # a home of its own for each NAME
    perfsoak.timed_home(home)
    # VDP1 at Mednafen's own (light) prices: at the calibrated ones it is slower than the Saturn's at today's scenes,
    # a list misses its vertical blank and the wait for it counts as the master's work
    cfg = os.path.join(ROOT, 'build', home + '_home', 'mednafen.cfg')
    text = open(cfg, encoding='utf-8').read()
    open(cfg, 'w', encoding='utf-8').write(re.sub(r'(?m)^(ss\.vdp1\.cost\.\w+) (\d+)$', lambda m: f'{m[1]} {round(int(m[2]) * VDP1_SCALE)}', text))
    if SETTINGS:
        with open(cfg, 'a', encoding='utf-8') as f:
            f.write('\n' + '\n'.join(s.replace('=', ' ', 1) for s in SETTINGS) + '\n')
    n_labels = len(relmeasure.LABELS)
    m = Mednafen(cue, home, fast=True, life=3600)
    try:
        def values():
            v = dict(zip(relmeasure.LABELS, struct.unpack(f'>{n_labels}I', m.read(sums, 4 * n_labels))))
            v['VBLANKS'] = m.word(sym['_gVblankCount'])     # the disc sums it only when its window ends
            v['LEVEL'] = m.word(sym['_gLevelID'])           # so too
            return v
        m.send('run_to_frame 1500', 'done run_to_frame', 900)
        frame, v = 1500, values()
        while v['FRAMES'] < FRAMES_AT:
            frame += 50
            if frame > 12000:
                sys.exit(f'{name}: the window never started')
            m.send(f'run_to_frame {frame}', 'done run_to_frame', 300)
            v = values()
        v = values()
        first = v['FRAMES']
        m.send('cache_study_start -', 'ok cache_study_start', 10)
        while values()['FRAMES'] < first + FILL_FRAMES:
            m.send('frame_advance 2', 'done frame_advance', 60)
        frames = values()['FRAMES'] - first
        m.send(f'cache_study_stop {out}.counts'.replace(os.sep, '/'), 'ok cache_study_stop', 60)
        f = fills(out + '.counts', frames)
        while values()['FRAMES'] < first + count:
            m.send('frame_advance 20', 'done frame_advance', 120)
        last = values()
        v = {k: last[k] - v[k] if k not in KEPT else last[k] for k in last}
    finally:
        m.quit()
    s = relmeasure.summary(v)
    json.dump({'name': name, 'settings': SETTINGS, 'vdp1 scale': VDP1_SCALE, 'summary': s, 'fills': f, 'values': v}, open(out + '.json', 'w'), indent=1)
    relmeasure.show(name, s)
    print('  fills a frame: ' + ', '.join(f'{k} {x:.0f}' for k, x in f.items() if 'fill' in k), flush=True)


def main():
    if len(sys.argv) in (4, 5) and sys.argv[1] == 'run':
        run(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 120)
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
