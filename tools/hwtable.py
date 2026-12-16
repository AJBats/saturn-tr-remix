"""Self-tracing discs of a tree's HEAD at many spots, each read on the Saturn: a line a spot.
python -I tools/hwtable.py WORKTREE TAG SPOT [SPOT ...]   (builds in WORKTREE; don't edit it meanwhile)
A SPOT: a name of tools/hwtest.sh, NAME:LOOK_KEY:FRAMES, or at,LEVEL,ID,room@x:y:z,yaw[,items woken]
(items as AT_TRIGGER takes them, + between them; Lara's sector must have no floor data then).
Appends to build/night/TAG_table.txt in the main checkout. Each spot's disc overwrites WORKTREE/build/disc:
a row's ELF stays as build/TAG_LABEL.elf, and its disc can be rebuilt from the commit and the spot."""
import json
import os
import re
import subprocess
import sys

MAIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.dirname(os.path.abspath(__file__))
tree, tag = sys.argv[1:3]
spots = sys.argv[3:]
out = f'{MAIN}/build/night/{tag}_table.txt'
os.makedirs(os.path.dirname(out), exist_ok=True)
subprocess.run([sys.executable, '-I', f'{S}/housekeep.py', '--if-due'])


for item in spots:
    env_look = {}
    if item.startswith('at,'):
        # at,LEVEL,ID,room@x:y:z,yaw[,items woken]
        _, lv, ident, start, yaw, *woken = item.split(',')
        env_look = {'AT_LEVEL': lv, 'AT_ID': ident, 'AT_START': start, 'AT_YAW': yaw}
        if woken:
            env_look['AT_TRIGGER'] = woken[0].replace('+', ',')
        spot, look = 'at', []
        at_label = lv + '_r' + start.split('@')[0].replace(':', '_') + ('_w' + woken[0] if woken else '')
    else:
        spot, *look = item.split(':')
        at_label = ''
        if look:
            env_look = {'HW_LOOK': look[0], 'HW_LOOK_FOR': look[1]}
    def run(cmd, cwd, timeout=1200):
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=dict(os.environ, HW_TRACE_AT='240', **env_look))
    r = run(['sh', 'tools/hwtest.sh', spot], tree)
    if r.returncode:
        open(out, 'a').write(f'{spot}: build failed {r.returncode}\n')
        continue
    label = at_label or (spot + ('_' + look[0] + look[1] if look else ''))
    run(['cp', 'build/0MAIN.elf', f'build/{tag}_{label}.elf'], tree)
    name = f'{tag}_{label}'
    r = subprocess.run([sys.executable, '-I', f'{S}/hwtrace.py', f'{tree}/build/disc', name], cwd=MAIN, capture_output=True, text=True, timeout=1200)
    text = r.stdout
    m = re.search(r'in (\d+) frames \(([\d.]+) fps\)', text)
    stages = dict((a.strip(), float(b)) for a, b in re.findall(r'^\s+([A-Za-z() 0-9]+?)\s+([\d.]+)\s*$', text, re.M))
    work_master = sum(v for k, v in stages.items() if k in ('draws', 'chunks', 'draw list', 'pose', 'flush', 'objects', 'feed', 'upload', 'view', 'join', 'render', 'plan', 'update', 'overlay', 'debug', 'lara', 'item', 'shimmers'))
    work_slave = sum(v for k, v in stages.items() if k in ('rooms', 'slave walk', 'slave shimmers', 'slave update', 'jobs', 'slave join', 'ahead',
                                                            'slave help'))
    line = (f'{label:30} fps {m.group(2) if m else "?":6} frames {m.group(1) if m else "?":3} master work {work_master:5.1f} WAIT slave {stages.get("WAIT slave", 0):4.1f} '
            f'vdp1wait {stages.get("WAIT vdp1", 0):4.1f} slave work {work_slave:5.1f} (rooms {stages.get("rooms", 0):4.1f} walk {stages.get("slave walk", 0):3.1f} upd {stages.get("slave update", 0):3.1f} '
            f'shim {stages.get("slave shimmers", 0):3.1f}+{stages.get("shimmers", 0):3.1f} ahead {stages.get("ahead", 0):4.1f}) idle {stages.get("(slave idle)", 0):3.1f} draws {stages.get("draws", 0):4.1f} chunks {stages.get("chunks", 0):4.1f}')
    open(out, 'a').write(line + '\n')
    open(f'{MAIN}/build/night/{name}.txt', 'w').write(text)
    print(line, flush=True)
