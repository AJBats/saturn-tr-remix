"""Runs roomrot.dsp (renderer/gen_roomrot.py) in tools/dspsim.py over a lab
scene's rooms, checks every vertex the room's s holds against this file's
model of the DSP's arithmetic, bit for bit (its x y z and g for every vertex),
says how far its pixels lie from the CPU's tables (roomproject.s) and from
an exact divide, and times it as Mednafen and as the Saturn would.

usage: test_roomrot.py SCENE.SCN [FAR]
"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
from dspsim import DSP, Memory, load  # noqa: E402

M32 = 0xFFFFFFFF
M48 = 0xFFFFFFFFFFFF
ROOM = struct.Struct('>9hh3i4i3iiBBBBi4H6H3I')  # lab/scene.h RoomScene
GEOMETRY = 0x06040000   # the rooms' vertices
JOBS = 0x06070000
OUT = 0x06080000
DONE = 0x0606FFF0    # the rooms done
JOB = 17
VIEW_EXACT = 2048
U_FIRST, U_END = 16, 64


def s32(v):
    v &= M32
    return v - (1 << 32) if v & 0x80000000 else v


def s16(v):
    v &= 0xFFFF
    return v - 65536 if v & 0x8000 else v


def tables():
    """vertices.cpp gRoomTable: T << 16 by u, T = 2^18 / u to the nearest, and each step to the next."""
    t = [((1 << 19) // u + 1) >> 1 for u in range(U_FIRST, U_END + 1)]
    return [v << 16 for v in t[:-1]], [t[k + 1] - t[k] for k in range(len(t) - 1)]


def room_scale(lo, hi, far):
    """vertices.cpp roomScale: the room's s from its depths' bounds (z >> 8, the least and the most), and the
    z its vertices go the DSP's way within, [first, end)."""
    zlo = max(VIEW_EXACT, lo)
    zhi = min(far, hi + 1)
    if zhi <= zlo:
        return (U_FIRST << 16) // VIEW_EXACT, 0, 0
    if zhi <= 4 * zlo:
        s = -(-(U_FIRST << 16) // zlo)
    else:
        s = ((U_END << 16) - 1) // (zhi - 1)
    first = max(-(-(U_FIRST << 16) // s), VIEW_EXACT)
    end = min(-(-(U_END << 16) // s), far)
    return s, first, max(end, first)


def model(x, y, z, s, T, D):
    """The DSP's x << 16 | y & 0xFFFF for view x y z >> 8."""
    zn = z * s
    u = (zn >> 16) & 63
    f = zn & 0xFFFF
    t = T[u - U_FIRST] if U_FIRST <= u < U_END else None
    if t is None:
        return None
    big_r = (((s32(t) & M48) + (s32(D[u - U_FIRST]) * f & M48)) & M48) >> 16 & M32
    r = ((s32(big_r) * s32(s << 6)) & M48) >> 16 & M32
    px = (((176 << 16) + s32(x) * s32(r)) & M48) >> 16 & M32
    py = (((112 << 16) + s32(y) * s32(r)) & M48) >> 16 & M32
    return ((px & 0xFFFF) << 16) | (py & 0xFFFF)


def cpu(xs, ys, zs):
    """roomproject.s's pixels for the sums, z between 2048 and the far plane."""
    zw = zs >> 8
    i = zw >> 4
    d = ((1 << 24) + 8 * i + 4) // (16 * i + 8)
    return ((s16(xs >> 8) * d + (176 << 16)) >> 16, (s16(ys >> 8) * d + (112 << 16)) >> 16)


def chunks(path):
    data = open(path, 'rb').read()
    count = struct.unpack('>I', data[4:8])[0]
    out = {}
    for i in range(count):
        cid, offset, size, _ = struct.unpack('>4sIII', data[8 + 16 * i:24 + 16 * i])
        out[cid.decode()] = data[offset:offset + size]
    return out


def main():
    scene = chunks(sys.argv[1])
    far = int(sys.argv[2]) if len(sys.argv) > 2 else 20480
    rooms = [ROOM.unpack_from(scene['ROOM'], ROOM.size * i) for i in range(len(scene['ROOM']) // ROOM.size)]
    geometry = scene['RGEO']
    T, D = tables()
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'roomrot.dsp')
        subprocess.run([sys.executable, os.path.join(HERE, 'gen_roomrot.py'), src], check=True)
        prog, labels = load(src)

    for timing in ('mednafen', 'saturn'):
        mem = Memory()
        for i in range(0, len(geometry) + 16, 4):
            mem.write(GEOMETRY + i, struct.unpack_from('>I', geometry + bytes(20), i)[0])
        want = {}       # address: (value, mask)
        out = OUT
        jobs = []
        total = held = 0
        why = dict(near=0, far=0, held=0, missed=0)
        stats = dict(same=0, one=0, more=0, worst=0, exact_worst=0.0, dsp_exact_worst=0.0)
        for r in rooms:
            m, t = r[0:9], r[10:13]
            count, vertices = r[28], r[38]
            groups = (count + 3) // 4
            sums = []
            for k in range(count):
                x, y, z, g = geometry[vertices + 4 * k:vertices + 4 * k + 4]
                sums.append([t[row] + 4 * (m[3 * row] * x + m[3 * row + 1] * y + m[3 * row + 2] * z)
                             for row in range(3)] + [g])
            zw = [v[2] >> 8 for v in sums]
            s, first, end = room_scale(min(zw), max(zw), far)
            coefficients = []
            for row in range(3):
                coefficients += [t[row] & M32] + [(1024 * m[3 * row + k]) & M32 for k in range(3)]
            jobs.append([(GEOMETRY + vertices) >> 2, out >> 2, groups] + coefficients + [s, s << 6])
            for k, (xs, ys, zs, g) in enumerate(sums):
                xw, yw, zv = xs >> 8, ys >> 8, zs >> 8
                want[out + 12 * k + 4] = (((zv & 0xFFFF) << 16) | g << 8, M32)
                want[out + 12 * k + 8] = (((xw & 0xFFFF) << 16) | (yw & 0xFFFF), M32)
                why['near' if zv < VIEW_EXACT else 'far' if zv >= far else 'held' if first <= zv < end else 'missed'] += 1
                if first <= zv < end:
                    held += 1
                    w0 = model(xw, yw, zv, s, T, D)
                    want[out + 12 * k] = (w0, M32)
                    px, py = s16(w0 >> 16), s16(w0)
                    cx, cy = cpu(xs & M32, ys & M32, zs & M32)
                    dx, dy = abs(px - cx), abs(py - cy)
                    key = 'same' if not dx and not dy else 'one' if max(dx, dy) <= 1 else 'more'
                    stats[key] += 1
                    stats['worst'] = max(stats['worst'], dx, dy)
                    ex, ey = xw * 256 / zv + 176, yw * 256 / zv + 112
                    stats['dsp_exact_worst'] = max(stats['dsp_exact_worst'], abs(px - ex), abs(py - ey))
                    stats['exact_worst'] = max(stats['exact_worst'], abs(cx - ex), abs(cy - ey))
            out += 12 * 4 * groups
            total += count
        jobs.append([0, 0, 0] + [0] * (JOB - 3))
        for j, job in enumerate(jobs):
            for k, v in enumerate(job):
                mem.write(JOBS + 4 * JOB * j + 4 * k, v)
        dsp = DSP(prog, mem, timing)
        dsp.ram[0][12] = 256
        for u in range(U_FIRST, U_END):
            dsp.ram[0][u] = T[u - U_FIRST]
            dsp.ram[3][u] = D[u - U_FIRST] & M32
        dsp.ram[1][17] = 0xFFFF
        dsp.ram[1][19] = 176 << 16
        dsp.ram[1][20] = 112 << 16
        dsp.ram[1][21] = 65536
        dsp.ram[1][22] = 0xFF
        dsp.ram[2][17] = JOBS >> 2
        dsp.ram[2][18] = DONE >> 2
        dsp.ram[2][19] = 0
        dsp.run(labels['job'])
        bad = [(hex(a), hex(mem.read(a)), hex(v)) for a, (v, mask) in want.items() if mem.read(a) & mask != v]
        done_bad = mem.read(DONE) != len(rooms)
        sh2 = dsp.cycles * 2
        n = max(held, 1)
        print(f'{timing}: {total} vertices in {len(rooms)} rooms, {held} the DSP projects; {len(bad)} longwords '
              f'wrong{" (" + str(bad[:4]) + ")" if bad else ""}{", rooms done wrong" if done_bad else ""}; '
              f'{sh2:.0f} SH-2 cycles ({sh2 / total:.1f} a vertex, {sh2 / 28636:.2f} ms), waiting on DMA '
              f'{dsp.stalls * 2:.0f}; {len(prog) - prog[::-1].index(next(w for w in prog[::-1] if w))} words')
        if timing == 'mednafen':
            print(f'  nearer than 2048 {why["near"]}, past the far plane {why["far"]}, outside the room window '
                  f'{why["missed"]}')
            print(f'  against the CPU\'s tables: the same {100 * stats["same"] / n:.1f}%, a pixel off '
                  f'{100 * stats["one"] / n:.1f}%, more {stats["more"]} (worst {stats["worst"]}); from an exact '
                  f'divide at most {stats["dsp_exact_worst"]:.2f} px (the CPU\'s {stats["exact_worst"]:.2f})')


if __name__ == '__main__':
    main()
