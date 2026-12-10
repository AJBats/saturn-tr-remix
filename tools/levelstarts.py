"""The level starts the title's Start Game offers (openlara/game.h levelStartTake): each play level as the playtest
bot reached it in its 100% run, from the host's carries (tools/perfsoak.py's carries file, host/host.cpp CARRY=1).

    python -I tools/levelstarts.py take CARRIES saturn/levelstarts.txt     the carries kept, a line a level
    python -I tools/levelstarts.py pack saturn/levelstarts.txt OUT.DAT     the disc's DATA/STARTS.DAT

saturn/levelstarts.txt: LEVEL SEED_LOGIC SEED_DRAW PROGRESS (hex), as the carry lines give them. STARTS.DAT, big-endian:
'TRST', the progress's size (the game's sizeof(Progress): a file of another layout is left alone), the count, then
for each level its id, both seeds and the progress.
"""
import struct
import sys

PLAY = ['LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A', 'LEVEL7B', 'LEVEL8A', 'LEVEL8B',
        'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C']


def take(carries, out):
    lines = {}
    for line in open(carries):
        p = line.split()
        if p[0] == 'carry' and p[2] in PLAY:
            lines[p[2]] = f'{p[2]} {p[3]} {p[4]} {p[5]} {p[6]}\n'
    with open(out, 'w', newline='\n') as f:
        f.write(f'# tools/levelstarts.py take {carries}: LEVEL ID SEED_LOGIC SEED_DRAW PROGRESS\n')
        for name in PLAY:
            if name in lines:
                f.write(lines[name])
    print(f'{out}: {len(lines)} levels')


def pack(txt, out):
    entries, size = [], None
    for line in open(txt):
        p = line.split('#', 1)[0].split()
        if not p:
            continue
        progress = bytes.fromhex(p[4])
        if size is not None and len(progress) != size:
            sys.exit(f'{txt}: {p[0]} holds {len(progress)} bytes of progress, the others {size}')
        size = len(progress)
        entries.append(struct.pack('>3I', int(p[1]), int(p[2], 16), int(p[3], 16)) + progress)
    with open(out, 'wb') as f:
        f.write(b'TRST' + struct.pack('>2I', size or 0, len(entries)) + b''.join(entries))
    print(f'{out}: {len(entries)} levels, {size} bytes of progress each')


if __name__ == '__main__':
    {'take': take, 'pack': pack}[sys.argv[1]](*sys.argv[2:4])
