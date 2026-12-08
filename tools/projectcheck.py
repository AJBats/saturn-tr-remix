"""A PROJECT_CHECK build at its spot in Mednafen: how the meshes the DSP projects compare with the CPU's arithmetic.
python -I tools/projectcheck.py DISC [--at FRAME] [--name NAME]

Boots DISC (a folder with tomb.cue and 0MAIN.elf, built with PROJECT_CHECK=1) in a Mednafen of its own, runs to the
debug frame asked for, then reads gProjectCheck: the vertices checked, the same as the CPU's, x or y a pixel off,
more, z or the clip flags different. Takes a screenshot (build/NAME.png)."""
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
args = ap.parse_args()
S = {}
for line in subprocess.run([NM, f'{args.disc}/0MAIN.elf'], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if len(p) == 3:
        S[p[2]] = int(p[0], 16)
check = next(a for n, a in S.items() if 'gProjectCheck' in n)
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
    m.send(f'screenshot {ROOT}/build/{args.name}.png'.replace(os.sep, '/'), 'screenshot', 30)
finally:
    m.quit()
n = max(c[0], 1)
print(f'debug frame {args.at}: {c[0]} projected vertices checked; the same {c[1]} ({100 * c[1] / n:.2f}%), '
      f'a pixel off {c[2]} ({100 * c[2] / n:.2f}%), more {c[3]}, z or clip flags different {c[4]}')
