"""The random player's finds (host/monkey.h), made into replays of their own.

    python -I tools/monkey.py join REPLAY TAIL OUT.rpl      the replay up to where the tail left it, then the tail

REPLAY is the one the fork left (a level's own, with its carry line), TAIL the MONKEY_DIR/LEVEL_TICK_SEED.tail of a
fork that found something. OUT plays on the host (REPLAY=), and on retail and on the Saturn as any replay does.
"""
import re
import sys


def join(replay, tail, out):
    left = int(re.search(r'_(\d+)_\d+\.tail$', tail).group(1)) + 1      # ticks 0 to TICK are the replay's
    lines = []
    for line in open(replay):
        m = re.match(r'(\d+) (\S+)\s*$', line)
        if not m:
            lines.append(line)
            continue
        n = min(int(m.group(1)), left)
        if n:
            lines.append(f'{n} {m.group(2)}\n')
        left -= n
        if not left:
            break
    if left:
        sys.exit(f'{replay} ends {left} ticks before {tail} leaves it')
    with open(out, 'w', newline='\n') as f:
        f.writelines(lines + open(tail).readlines())


if __name__ == '__main__':
    if len(sys.argv) != 5 or sys.argv[1] != 'join':
        sys.exit(__doc__)
    join(*sys.argv[2:])
