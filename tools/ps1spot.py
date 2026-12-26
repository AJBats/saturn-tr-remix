"""A copy of the retail PS1 disc that boots into a level at a spot, to compare views with ours.

    ps1spot.py CUE OUT ROOM@X:Y:Z YAW [LEVEL NUMBER]

Copies the data track to OUT and hard-links the audio tracks. Two things change, in the copy:
Lara's item in the level file (her room, place and heading), and the game's main loop, which
starts the level instead of the title. Default: the Cistern (LEVEL7A, level 8). --creatures-as
also turns every creature into an item, to walk the level in peace.

The sectors touched get their EDC and ECC again, as a drive's read checks them.
"""
import argparse
import os
import re
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import housekeep
import trsat

RAW = 2352
USER = 24
SIZE = 2048
SECTOR_EDC = 0x818
TITLE_CALL = 0x80028B18     # the main loop's first: jal the title, its answer the level to start

ECC_F = [0] * 256
ECC_B = [0] * 256
EDC = [0] * 256
for i in range(256):
    j = ((i << 1) ^ (0x11D if i & 0x80 else 0)) & 0xFF
    ECC_F[i] = j
    ECC_B[i ^ j] = i
    e = i
    for _ in range(8):
        e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    EDC[i] = e


def ecc_block(sector, major_count, minor_count, major_mult, minor_inc, dest):
    size = major_count * minor_count
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for _ in range(minor_count):
            t = sector[12 + index]
            index += minor_inc
            if index >= size:
                index -= size
            a ^= t
            b ^= t
            a = ECC_F[a]
        a = ECC_B[ECC_F[a] ^ b]
        sector[dest + major] = a
        sector[dest + major + major_count] = a ^ b


def seal(sector):
    """Mode 2 form 1: EDC over the subheader and data; ECC with the address taken as zero."""
    crc = 0
    for b in sector[16:SECTOR_EDC]:
        crc = EDC[(crc ^ b) & 0xFF] ^ (crc >> 8)
    struct.pack_into('<I', sector, SECTOR_EDC, crc)
    address = bytes(sector[12:16])
    sector[12:16] = b'\0\0\0\0'
    ecc_block(sector, 86, 24, 2, 86, 0x81C)
    ecc_block(sector, 52, 43, 86, 88, 0x8C8)
    sector[12:16] = address


def read(f, lba, size):
    out = bytearray()
    for k in range((size + SIZE - 1) // SIZE):
        f.seek((lba + k) * RAW + USER)
        out += f.read(SIZE)
    return out[:size]


def find(f, path):
    pvd = read(f, 16, SIZE)
    lba, size = struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0]
    for part in path.split('/'):
        data = read(f, lba, size)
        pos = 0
        while pos < len(data):
            n = data[pos]
            if not n:
                pos = (pos // SIZE + 1) * SIZE
                continue
            rec = data[pos:pos + n]
            pos += n
            if bytes(rec[33:33 + rec[32]]).decode('latin1').split(';')[0] == part:
                lba, size = struct.unpack_from('<I', rec, 2)[0], struct.unpack_from('<I', rec, 10)[0]
                break
        else:
            raise SystemExit(f'{path}: no {part}')
    return lba, size


def write(f, lba, off, data):
    """data over a file's bytes at off, each sector touched sealed again."""
    while data:
        k = off // SIZE
        at = off % SIZE
        n = min(len(data), SIZE - at)
        f.seek((lba + k) * RAW)
        sector = bytearray(f.read(RAW))
        sector[USER + at:USER + at + n] = data[:n]
        seal(sector)
        f.seek((lba + k) * RAW)
        f.write(sector)
        data = data[n:]
        off += n


LIST_SEND = 0x8005E9B4      # a0: a list of primitives, handed to the GPU by DMA
TITLE = 0x80058EEC          # the title, which this disc never shows: room for the hook
TITLE_CALL_2 = 0x80028BCC   # the main loop's second call of it (back from a level)


def unlit(f, exe_lba, text, number):
    """Lighting off: before a list goes to the GPU, every textured polygon and rectangle in it gets the
    GPU's raw texture bit (command bit 0), which draws texels as they are, not times the vertex colour.
    Untextured primitives keep their colours. The hook lies over the title's code; the title's second
    call starts the level again instead."""
    hook = [
        0x00804021,     # move t0,a0
        0x3C0B00FF,     # lui t3,0x00ff
        0x356BFFFF,     # ori t3,t3,0xffff     the list's end
        0x3C0E8000,     # lui t6,0x8000
        # loop:
        0x8D090000,     # lw t1,0(t0)          tag: length << 24 | next
        0x00000000,
        0x00095602,     # srl t2,t1,24
        0x11400009,     # beq t2,zero,next
        0x00000000,
        0x910A0007,     # lbu t2,7(t0)         the command
        0x00000000,
        0x314C00A4,     # andi t4,t2,0xa4      a polygon or rectangle, textured
        0x240D0024,     # li t5,0x24
        0x158D0003,     # bne t4,t5,next
        0x00000000,
        0x354A0001,     # ori t2,t2,1
        0xA10A0007,     # sb t2,7(t0)
        # next:
        0x012B4024,     # and t0,t1,t3
        0x110B0003,     # beq t0,t3,done
        0x00000000,
        0x08000000 | ((TITLE + 4 * 4) >> 2 & 0x3FFFFFF),    # j loop
        0x010E4025,     # or t0,t0,t6
        # done: the two instructions the jump here replaced
        0x3C030400,     # lui v1,0x400
        0x3C028007,     # lui v0,0x8007
        0x08000000 | ((LIST_SEND + 8) >> 2 & 0x3FFFFFF),    # j back
        0x00000000,
    ]
    def at(addr):
        return addr - text + 0x800
    old = read(f, exe_lba, at(LIST_SEND) + 8)[at(LIST_SEND):]
    if old != bytes.fromhex('0004033c0780023c'):
        raise SystemExit(f'not the disc this was read from: {old.hex()} at the list send')
    write(f, exe_lba, at(TITLE), struct.pack(f'<{len(hook)}I', *hook))
    write(f, exe_lba, at(LIST_SEND), struct.pack('<2I', 0x08000000 | (TITLE >> 2 & 0x3FFFFFF), 0))


def assemble(base, lines):
    """MIPS words from a list of words, labels (str) and branches ('beq'/'bne'/'j', word, label)."""
    at, labels = base, {}
    for line in lines:
        if isinstance(line, str):
            labels[line] = at
        else:
            at += 4
    out, at = [], base
    for line in lines:
        if isinstance(line, str):
            continue
        if isinstance(line, tuple):
            kind, word, label = line
            if kind == 'j':
                word |= labels[label] >> 2 & 0x3FFFFFF
            else:
                word |= (labels[label] - at - 4) >> 2 & 0xFFFF
            line = word
        out.append(line)
        at += 4
    return out


def one_light(f, exe_lba, text, light):
    """One light everywhere: before a list goes to the GPU, every textured polygon and rectangle in
    it gets the vertex colour light, light, light at each corner (the GPU draws texel x colour / 128).
    The PlayStation game draws its plain coloured faces as textured ones too, of one texel. The hook
    lies over the title's code, as unlit's."""
    grey = light << 16 | light << 8 | light
    hook = assemble(TITLE, [
        0x00804021,                 # move t0,a0
        0x3C0B00FF,                 # lui t3,0x00ff
        0x356BFFFF,                 # ori t3,t3,0xffff     the list's end
        0x3C0E8000,                 # lui t6,0x8000
        0x3C0D0000 | grey >> 16,    # lui t5,grey >> 16
        0x35AD0000 | grey & 0xFFFF, # ori t5,t5,grey
        'loop',
        0x8D090000,                 # lw t1,0(t0)          tag: length << 24 | next
        0x00000000,
        0x00095602,                 # srl t2,t1,24
        ('beq', 0x11400000, 'next'),    # beq t2,zero,next
        0x00000000,
        0x910A0007,                 # lbu t2,7(t0)         the command
        0x00000000,
        0x314C00A4,                 # andi t4,t2,0xa4      a polygon or rectangle, textured
        0x398C0024,                 # xori t4,t4,0x24
        ('bne', 0x15800000, 'next'),    # bne t4,zero,next
        0x00000000,
        0x000A6600,                 # sll t4,t2,24
        0x018D6025,                 # or t4,t4,t5
        0xAD0C0004,                 # sw t4,4(t0)          the first corner's colour, the command kept
        0x314C00F0,                 # andi t4,t2,0xf0      a polygon with a colour a corner
        0x398C0030,                 # xori t4,t4,0x30
        ('bne', 0x15800000, 'next'),    # bne t4,zero,next
        0x00000000,
        0xAD0D0010,                 # sw t5,16(t0)
        0xAD0D001C,                 # sw t5,28(t0)
        0x314C0008,                 # andi t4,t2,8         four corners
        ('beq', 0x11800000, 'next'),    # beq t4,zero,next
        0x00000000,
        0xAD0D0028,                 # sw t5,40(t0)
        'next',
        0x012B4024,                 # and t0,t1,t3
        ('beq', 0x110B0000, 'done'),    # beq t0,t3,done
        0x00000000,
        ('j', 0x08000000, 'loop'),
        0x010E4025,                 # or t0,t0,t6
        'done',                     # the two instructions the jump here replaced
        0x3C030400,                 # lui v1,0x400
        0x3C028007,                 # lui v0,0x8007
        0x08000000 | ((LIST_SEND + 8) >> 2 & 0x3FFFFFF),    # j back
        0x00000000,
    ])
    if len(hook) * 4 > 0x80058FF8 - TITLE:
        raise SystemExit('the hook is longer than the title')

    def at(addr):
        return addr - text + 0x800
    old = read(f, exe_lba, at(LIST_SEND) + 8)[at(LIST_SEND):]
    if old != bytes.fromhex('0004033c0780023c'):
        raise SystemExit(f'not the disc this was read from: {old.hex()} at the list send')
    write(f, exe_lba, at(TITLE), struct.pack(f'<{len(hook)}I', *hook))
    write(f, exe_lba, at(LIST_SEND), struct.pack('<2I', 0x08000000 | (TITLE >> 2 & 0x3FFFFFF), 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cue')
    ap.add_argument('out')
    ap.add_argument('spot')
    ap.add_argument('yaw')
    ap.add_argument('level', nargs='?', default='LEVEL7A')
    ap.add_argument('number', nargs='?', type=int, default=8)
    ap.add_argument('--unlit', action='store_true', help='every textured primitive drawn as its texels alone')
    ap.add_argument('--light', type=int, help='every textured primitive lit alike: 128 draws its texels unchanged')
    ap.add_argument('--creatures-as', metavar='ITEM', help='every creature made this item (MEDIKIT_SMALL...), as '
                    'pack_level.py CREATURES_AS does ours')
    ap.add_argument('--items-at', metavar='ITEM@ROOM:X:Y:Z,...', help='items moved, as pack_level.py ITEMS_AT does '
                    'ours (a trap out of the spot\'s way)')
    a = ap.parse_args()
    room, x, y, z = map(int, re.fullmatch(r'(\d+)@(-?\d+):(-?\d+):(-?\d+)', a.spot).groups())
    yaw = int(a.yaw, 0)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sat = trsat.Level()
    sat.name = a.level
    er = os.environ.get('ER') or os.path.join(root, 'external_resources')     # make's ER: a worktree's is the main checkout's
    trsat.read_sat(sat, open(os.path.join(er, 'disc/files/DATA', a.level + '.SAT'), 'rb').read())
    lara = next(i for i in sat.items if i['type'] == 0)

    src = os.path.dirname(a.cue)
    os.makedirs(a.out, exist_ok=True)
    cue = open(a.cue).read()
    for k, t in enumerate(re.findall(r'FILE "([^"]+)"', cue)):
        new = f'tomb_track{k + 1:02d}.bin'
        cue = cue.replace(t, new)
        path = os.path.join(a.out, new)
        if os.path.exists(path):
            continue
        if k:
            os.link(os.path.join(src, t), path)
        else:
            shutil.copy(os.path.join(src, t), path)
    open(os.path.join(a.out, 'tomb.cue'), 'w').write(cue)

    with open(os.path.join(a.out, 'tomb_track01.bin'), 'r+b') as f:
        lba, size = find(f, f'PSXDATA/{a.level}.PSX')
        level = read(f, lba, size)
        record = struct.pack('<hhiii', 0, lara['room'], lara['x'], lara['y'], lara['z'])
        at = [m.start() for m in re.finditer(re.escape(record), level)]
        if len(at) != 1:
            raise SystemExit(f'Lara at the level start found {len(at)} times: make a new OUT')
        write(f, lba, at[0], struct.pack('<hhiiih', 0, room, x, y, z, yaw - 65536 if yaw >= 32768 else yaw))
        if a.creatures_as:
            # each creature's record found by its type and place, which the Saturn's level shares with the PS1's
            types = trsat.item_types()
            creatures = {types[n] for n in trsat.CREATURES}
            swapped = 0
            for it in sat.items:
                if it['type'] in creatures:
                    record = struct.pack('<HHiii', it['type'], it['room'], it['x'], it['y'], it['z'])
                    found = [m.start() for m in re.finditer(re.escape(record), level)]
                    if len(found) != 1:
                        raise SystemExit(f'a creature (type {it["type"]}, room {it["room"]}) found {len(found)} times')
                    write(f, lba, found[0], struct.pack('<H', types[a.creatures_as]))
                    swapped += 1
            print(f'{swapped} creatures made {a.creatures_as}')
        for placed in filter(None, (a.items_at or '').split(',')):
            # the item's record found by its type and place, as the creatures' are
            item, at = placed.split('@')
            it = sat.items[int(item)]
            record = struct.pack('<HHiii', it['type'], it['room'], it['x'], it['y'], it['z'])
            found = [m.start() for m in re.finditer(re.escape(record), level)]
            if len(found) != 1:
                raise SystemExit(f'item {item} found {len(found)} times')
            write(f, lba, found[0] + 2, struct.pack('<Hiii', *(int(v) for v in at.split(':'))))
            flags = struct.unpack_from('<H', level, found[0] + 20)[0]
            write(f, lba, found[0] + 20, struct.pack('<H', flags & ~0x100))   # not hidden until triggered
            print(f'item {item} to {at}')

        exe_lba, _ = find(f, 'SLUS_001.52')
        text = struct.unpack_from('<I', read(f, exe_lba, 0x800), 0x18)[0]
        off = TITLE_CALL - text + 0x800
        old = read(f, exe_lba, off + 4)[off:off + 4]
        if old != bytes.fromhex('bb63010c'):
            raise SystemExit(f'not the disc this was read from: {old.hex()} at the title call')
        write(f, exe_lba, off, struct.pack('<I', 0x24020000 | a.number))     # li v0,number
        if a.unlit:
            unlit(f, exe_lba, text, a.number)
        if a.light is not None:
            one_light(f, exe_lba, text, a.light)
    housekeep.record_disc(a.out)        # it goes an hour after its last use: this command makes it again
    print(f'{a.out}/tomb.cue: {a.level}, Lara room {room} at {x} {y} {z} heading {yaw:#06x}')


if __name__ == '__main__':
    main()
