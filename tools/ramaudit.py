"""The game's RAM at each level, measured: a build of TRS as it ships (no
HW_LOG; the Makefile rebuilds for a change of flags) starting at the Gym,
booted in a Mednafen of its own
(tools/capture.py's), loads every level in turn (gNextLevel poked, its
video skipped) and, once one is playing (the game counting frames again),
reads what os.cpp took for it:

  high work RAM: the level's arena, from the program's bss to the master's
  stack (MASTER_STACK of it kept): its mesh store, the renderer's tables and
  the block the rooms in view are copied to (renderer/roomstream.h,
  render.cpp ROOM_STREAM_BYTES); what is left is free;
  low work RAM: the level's file, its room texture set, the colour tables'
  other versions and the inventory's item textures (osLoadLevel), then
  the creatures' path cells and, with all the rest, the pool of changeable
  sectors (gameLoadLevel): what that pool leaves unused is the level's
  spare low work RAM.

Before that, the program's own high work RAM from its ELF: code and data,
bss (its biggest buffers), the arena and the stack.

    ramaudit.py [--build build/ramaudit] [--top 12] [--ps1 [--hue] [--anti]] [--pictures DIR] [LEVEL ...]

--ps1 loads each level with the Lighting choice at Remix (the disc's second
set of level files); without it at Original (gPs1ColoursWanted set before
the loads either way). --hue too: with Multiply Light on, the disc's fourth; --anti: with
Anti-Crunch on, the third, or with --hue the fifth, of both.
--pictures: a picture of each level a moment after it starts, DIR/LEVEL.png.

The build is made first (make BUILD=... START_LEVEL=LVL_TR1_GYM disc).
LEVEL names as in the Makefile (GYM, LEVEL1, ..., CUT1, TITLE); all of them
by default.
"""
import argparse
import os
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capture  # noqa: E402
import maintree  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = ROOT if os.path.exists(os.path.join(ROOT, 'toolchain')) else maintree.MAIN
SIZE = os.path.join(MAIN, 'toolchain', 'gcc-14.2.0', 'sh2eb-elf', 'bin', 'sh2eb-elf-size')
KB = 1024
HWRAM_TOP = 0x06100000
SECTOR_SIZE = 8             # openlara Sector
MASTER_STACK = 8 * KB       # os.cpp

# openlara LevelID: each level's id, by the name its files have
LEVEL_IDS = {name: i for i, name in enumerate(
    ['TITLE', 'GYM', 'LEVEL1', 'LEVEL2', 'LEVEL3A', 'LEVEL3B', 'CUT1', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A',
     'LEVEL7B', 'CUT2', 'LEVEL8A', 'LEVEL8B', 'LEVEL8C', 'LEVEL10A', 'CUT3', 'LEVEL10B', 'CUT4', 'LEVEL10C'])}
LEVELS = list(LEVEL_IDS)[1:] + ['TITLE']


def program(elf, syms, top):
    """Prints the program's sections and its biggest bss buffers; returns
    the arena's start and size."""
    out = subprocess.run([SIZE, '-A', elf], capture_output=True, text=True, check=True).stdout
    sections = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0].startswith('.') and int(parts[2]) >= 0x06000000:
            sections[parts[0]] = (int(parts[1]), int(parts[2]))
    code = sum(size for name, (size, _) in sections.items() if name != '.bss')
    bss = sections['.bss'][0]
    arena_start = (capture.symbol(syms, '__bss_end') + 15) & ~15
    arena = HWRAM_TOP - MASTER_STACK - arena_start
    print('High work RAM (the program):')
    print(f'  code and data   {code / KB:6.1f} KB   ({", ".join(sorted(sections))})')
    print(f'  bss             {bss / KB:6.1f} KB')
    print(f'  level arena     {arena / KB:6.1f} KB   (to the master\'s stack)')
    print(f'  master\'s stack  {MASTER_STACK / KB:6.1f} KB')
    big = sorted(((size, name) for name, entries in syms.items() for addr, size in entries
                  if sections['.bss'][1] <= addr < sections['.bss'][1] + bss and size), reverse=True)[:top]
    names = subprocess.run([SIZE.replace('-size', '-c++filt')] + [name for _, name in big],
                           capture_output=True, text=True, check=True).stdout.split('\n')
    print('  bss\'s biggest:')
    for (size, _), name in zip(big, names):
        print(f'    {size / KB:6.1f} KB  {name.lstrip("_")}')
    return arena_start, arena


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--build', default='build/ramaudit')
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--ps1', action='store_true', help="the levels in the PlayStation's colours")
    ap.add_argument('--hue', action='store_true', help='with --ps1: and Multiply Light on')
    ap.add_argument('--anti', action='store_true', help='with --ps1: and Anti-Crunch on')
    ap.add_argument('--pictures')
    ap.add_argument('levels', nargs='*', default=LEVELS)
    args = ap.parse_args()
    if (args.hue or args.anti) and not args.ps1:
        ap.error('--hue and --anti go with --ps1')
    if args.pictures:
        os.makedirs(args.pictures, exist_ok=True)
    for name in args.levels:
        if name not in LEVEL_IDS:
            sys.exit(f'{name}: not a level ({", ".join(LEVELS)})')

    # (in a worktree, the main checkout's toolchain and discs: worktree builds take them by name)
    there = [] if MAIN == ROOT else [f'ER={MAIN}/external_resources'.replace(os.sep, '/'),
                                     f'TOOLCHAIN={MAIN}/toolchain/gcc-14.2.0'.replace(os.sep, '/'),
                                     f'M68K_PREFIX={MAIN}/toolchain/m68k/m68k-apple-macos-'.replace(os.sep, '/')]
    made = subprocess.run(['make', f'BUILD={args.build}', 'START_LEVEL=LVL_TR1_GYM', 'disc', '-j8'] + there, cwd=ROOT,
                          stdout=subprocess.DEVNULL)
    if made.returncode:
        sys.exit(f'make: exit {made.returncode}')
    elf = os.path.join(ROOT, args.build, '0MAIN.elf')
    syms = capture.symbols(elf)
    arena_start, arena = program(elf, syms, args.top)

    high_free = capture.symbol(syms, '__ZL9gHighFree')
    dyn_count = capture.symbol(syms, '_dynSectorsCount')
    dyn_max = capture.symbol(syms, '_dynSectorsMax')
    next_level = capture.symbol(syms, '_gNextLevel')
    level_id = capture.symbol(syms, '_gLevelID')
    skip = capture.symbol(syms, '__ZL10gSkipVideo')
    frames = capture.symbol(syms, '_gStats') + 24     # gStats.frames: the game's frames drawn

    print()
    print('Each level (KB):          arena used  left   changeable sectors  low work RAM spare')
    med = capture.Mednafen(os.path.join(ROOT, args.build, 'disc', 'tomb.cue'), name='ramaudit')
    try:
        med.send('deterministic', 'deterministic', 10)
        frame = 1800
        med.send(f'run_to_frame {frame}', 'done run_to_frame', 900)
        med.send(f"poke {capture.symbol(syms, '_gPs1ColoursWanted'):08X} {int(args.ps1):02X}", 'ok poke', 10)
        if '_gHueWanted' in syms:
            med.send(f"poke {capture.symbol(syms, '_gHueWanted'):08X} {int(args.hue):02X}", 'ok poke', 10)
        elif args.hue:
            sys.exit('--hue: a build with HUE_ROWS=0')
        med.send(f"poke {capture.symbol(syms, '_gAntiCrunchWanted'):08X} {int(args.anti):02X}", 'ok poke', 10)
        level_dir = capture.symbol(syms, '__ZL9gLevelDir')
        boot_set = med.read(capture.symbol(syms, '_gPs1Colours'), 1)[0]     # the set the Gym came up in
        for name in args.levels:
            lid = LEVEL_IDS[name]
            if args.hue or args.anti or boot_set != int(args.ps1) or name != 'GYM' or struct.unpack('>I', med.read(level_id, 4))[0] != lid:
                med.send(f'poke {skip:08X} 01', 'ok poke', 10)
                med.send(f'poke {next_level:08X} 00 00 00 {lid:02X}', 'ok poke', 10)
                drawn = None
                for _ in range(40):
                    frame += 120
                    med.send(f'run_to_frame {frame}', 'done run_to_frame', 900)
                    now = struct.unpack('>I', med.read(frames, 4))[0]
                    if struct.unpack('>I', med.read(level_id, 4))[0] != lid:
                        continue
                    if drawn is not None and now > drawn:
                        break
                    drawn = now
                else:
                    print(f'  {name:8s} did not load', flush=True)
                    continue
            frame += 240
            med.send(f'run_to_frame {frame}', 'done run_to_frame', 900)
            if args.pictures:
                med.send(f"screenshot {os.path.abspath(args.pictures).replace(os.sep, '/')}/{name}.png", 'screenshot', 30)
            from_dir = med.read(struct.unpack('>I', med.read(level_dir, 4))[0], 12).split(b'/')[0].decode('latin1')
            if from_dir != ('BOTHDATA' if args.hue and args.anti else 'HUEDATA' if args.hue else 'ANTIDATA' if args.anti else 'PS1DATA' if args.ps1 else 'DATA'):
                print(f"  {name:8s} loaded from {from_dir}: the disc has not the set asked for?", flush=True)
                continue
            high = struct.unpack('>I', med.read(high_free, 4))[0] - arena_start
            used = struct.unpack('>i', med.read(dyn_count, 4))[0]
            pool = struct.unpack('>i', med.read(dyn_max, 4))[0]
            print(f'  {name:8s} (id {lid:2d})        {high / KB:6.1f} {(arena - high) / KB:6.1f}   '
                  f'   {used:5d} of {pool:5d}   {(pool - used) * SECTOR_SIZE / KB:6.1f}', flush=True)
    finally:
        med.quit()


if __name__ == '__main__':
    main()
