"""A tick replay (the pad a tick at a time) as the header a replay build
compiles in (make REPLAY=FILE, saturn/main.cpp TICK_REPLAY).

    python tools/replay.py FILE OUT.h

FILE, as the host reads it too (host/host.cpp REPLAY):

    # comment
    start LEVEL1 newgame        the level, and as a new game starts it or
                                with every gun (kit), as make START_LEVEL
    30 -                        30 ticks of no key
    12 UP+A                     12 ticks of these held

A level of a chained run, as the host's CARRY=1 printed it (host/host.cpp), its pairs from TICK on:

    start LEVEL5 carry
    carry TICK SEEDL SEEDD PROGRESSHEX

Samples (saturn/main.cpp REPLAY_SAMPLES, tools/satsample.py): the ticks each sample of TICKS frames starts at,
the ticks between run alone, nothing drawn. The pairs go in as bytes, the keys by their place in a table:

    samples TICKS T1 T2 ...

A takeover (with a sample at the same tick, for the skip there): from tick T the pad plays, at the game's own pace,
Lara invincible in a debug build (saturn/main.cpp REPLAY_TAKEOVER):

    takeover T

Keys: UP DOWN LEFT RIGHT A B C X Y Z L R START, as the pad's buttons.

A replay of more than WINDOW_OVER pairs (a whole chained bot run) doesn't fit
in the build: it gets a window of WINDOW pairs instead, its first ones, which
tools/replaycheck.py keeps written ahead in Mednafen (no Saturn plays it).
"""
import sys

KEYS = {'UP': 'IK_UP', 'DOWN': 'IK_DOWN', 'LEFT': 'IK_LEFT', 'RIGHT': 'IK_RIGHT', 'A': 'IK_A', 'B': 'IK_B',
        'C': 'IK_C', 'X': 'IK_X', 'Y': 'IK_Y', 'Z': 'IK_Z', 'L': 'IK_L', 'R': 'IK_R', 'START': 'IK_SELECT'}
# their bits (openlara/common.h InputKey), for the driver writing a window's pairs
BITS = {'UP': 1 << 0, 'RIGHT': 1 << 1, 'DOWN': 1 << 2, 'LEFT': 1 << 3, 'A': 1 << 4, 'B': 1 << 5, 'C': 1 << 6,
        'X': 1 << 7, 'Y': 1 << 8, 'Z': 1 << 9, 'L': 1 << 10, 'R': 1 << 11, 'START': 1 << 15}
WINDOW_OVER = 8192
WINDOW = 512


def read(path, extra=None):
    """(level, new game, [(ticks, [key names])]); extra, if given, gets the carry and samples lines' words."""
    level, new_game, runs = None, False, []
    for n, line in enumerate(open(path), 1):
        words = line.split('#', 1)[0].split()
        if not words:
            continue
        if words[0] == 'start':
            if len(words) != 3 or words[2] not in ('newgame', 'kit', 'carry'):
                sys.exit(f'{path}:{n}: start LEVEL newgame|kit|carry')
            level, new_game = words[1], words[2] == 'newgame'
            continue
        if words[0] in ('carry', 'samples', 'takeover'):
            if extra is None:
                sys.exit(f'{path}:{n}: {words[0]} lines only in a build replay')
            extra[words[0]] = words[1:]
            continue
        if len(words) != 2 or not words[0].isdigit():
            sys.exit(f'{path}:{n}: TICKS KEYS')
        names = [] if words[1] == '-' else words[1].split('+')
        for k in names:
            if k not in KEYS:
                sys.exit(f'{path}:{n}: no key {k}')
        runs.append((int(words[0]), names))
    if level is None:
        sys.exit(f'{path}: no start line')
    return level, new_game, runs


def pairs_of(runs):
    """The build's pairs: (ticks, key names), at most 65535 ticks each."""
    pairs = []
    for ticks, names in runs:
        while ticks > 0:
            n = min(ticks, 65535)
            pairs.append((n, names))
            ticks -= n
    return pairs


def carry_bytes(words):
    """The carry line as the build's ReplayCarry (openlara/game.h): on, level (the build's, from REPLAY_LEVEL),
    tick, the pair it starts in (0) and its first tick, both seeds, the progress."""
    import struct
    tick, seed_logic, seed_draw, progress = int(words[0]), int(words[1], 16), int(words[2], 16), words[3]
    return struct.pack('>7I', 1, 0, tick, 0, tick, seed_logic, seed_draw) + bytes.fromhex(progress)


def compact(pairs):
    """The pairs as bytes (ticks up to 255, then the key set's place) and the key sets."""
    keys, out = [], []
    for n, names in pairs:
        k = '|'.join(KEYS[k] for k in names) or '0'
        if k not in keys:
            keys.append(k)
        while n > 0:
            out.append((min(n, 255), keys.index(k)))
            n -= 255
    if len(keys) > 256:
        sys.exit(f'{len(keys)} key sets: more than a byte holds')
    return out, keys


def main():
    extra = {}
    level, new_game, runs = read(sys.argv[1], extra)
    pairs = pairs_of(runs)
    window = len(pairs) > WINDOW_OVER and 'samples' not in extra
    with open(sys.argv[2], 'w', newline='\n') as f:
        f.write(f'// tools/replay.py from {sys.argv[1]}\n')
        f.write(f'#define REPLAY_LEVEL "{level}"\n')
        f.write(f'#define REPLAY_NEW_GAME {int(new_game)}\n')
        if 'carry' in extra:
            data = carry_bytes(extra['carry'])
            f.write('#define REPLAY_CARRY 1\n')
            f.write('static const uint8 kReplayCarry[] = {\n')
            for i in range(0, len(data), 16):
                f.write('    ' + ', '.join(f'0x{b:02x}' for b in data[i:i + 16]) + ',\n')
            f.write('};\n')
        if 'takeover' in extra:
            f.write(f'#define REPLAY_TAKEOVER {int(extra["takeover"][0])}\n')
        if 'samples' in extra:
            ticks = [int(w) for w in extra['samples']]
            f.write(f'#define REPLAY_SAMPLES {len(ticks) - 1}\n')
            f.write(f'#define REPLAY_SAMPLE_TICKS {ticks[0]}\n')
            f.write('static const uint32 kReplaySamples[] = { ' + ', '.join(str(t) for t in ticks[1:]) + ' };\n')
            out, keys = compact(pairs)
            f.write('#define REPLAY_COMPACT 1\n')
            f.write('static const uint16 kReplayKeys[] = {\n')
            for k in keys:
                f.write(f'    {k},\n')
            f.write('};\n')
            f.write('static const uint8 kReplay[] = {\n')
            for i in range(0, len(out), 8):
                f.write('    ' + ' '.join(f'{n}, {k},' for n, k in out[i:i + 8]) + '\n')
            f.write('    0, 0\n};\n')
            print(f'{sys.argv[1]}: {len(out)} pairs as bytes, {len(keys)} key sets')
            return
        if window:
            f.write(f'#define REPLAY_WINDOW {WINDOW}\n')
            f.write('uint16 kReplay[REPLAY_WINDOW * 2] = {\n')
        else:
            f.write('static const uint16 kReplay[] = {\n')
        for n, names in pairs[:WINDOW] if window else pairs:
            f.write(f'    {n}, {"|".join(KEYS[k] for k in names) or "0"},\n')
        f.write('};\n' if window else '    0, 0\n};\n')
    if window:
        print(f'{sys.argv[1]}: {len(pairs)} pairs, a window of {WINDOW} in the build, '
              f'kept written by tools/replaycheck.py in Mednafen')


if __name__ == '__main__':
    main()
