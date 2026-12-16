"""Runs meshrot.dsp (renderer/gen_meshrot.py) in tools/dspsim.py over the bench's
page 5 meshes (dspbench/test_meshlight.py), the planks unlit by their
normals, checks every vertex against meshxform.s's arithmetic, and times it
as Mednafen and as the Saturn would, beside meshlight3.dsp over the same
meshes. Then bodies (renderer/bodies.h): the lit meshes as pieces of bodies,
each body one job, against each piece a job of its own with the coefficients
the composition makes (its arithmetic here), between jobs of single meshes.

usage: test_meshrot.py
"""
import copy
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
sys.path.insert(0, os.path.join(HERE, '..', 'dspbench'))
from dspsim import DSP, Memory, load  # noqa: E402
import test_meshlight as bench  # noqa: E402

M32 = 0xFFFFFFFF
PACKED = 0x06050000     # the meshes' groups
JOBS = 0x06078000
OUT = 0x060B0000


def pack(mesh, lit):
    """A mesh's groups as vertices.cpp packMesh lays them out."""
    words = []
    count = mesh['count']
    for g in range((count + 3) // 4):
        if lit:
            for v in range(4 * g, 4 * g + 4):
                n = mesh['norms'][v][:3] if v < count else [0, 0, 0]
                words.append(sum(((c + 128) & 0xFF) << (24 - 8 * i) for i, c in enumerate(n)))
        halves = []
        for v in range(4 * g, 4 * g + 4):
            halves += mesh['verts'][v] if v < count else [0, 0, 0]
        words += [((halves[i] & 0xFFFF) << 16) | (halves[i + 1] & 0xFFFF) for i in range(0, 12, 2)]
    return words


def run(meshes, timing, prog, labels):
    mem = Memory()
    data, out, rec = PACKED, OUT, JOBS
    for mesh in meshes:
        lit = any(mesh['xf'][a] for a in ('lx', 'ly', 'lz'))
        words = pack(mesh, lit)
        for i, w in enumerate(words):
            mem.write(data + 4 * i, w)
        groups = (mesh['count'] + 3) // 4
        mesh['out_rot'] = out
        out += groups * 32
        xf = mesh['xf']
        r = xf['rows']
        k = []
        for row, t in ((0, 'tx'), (1, 'ty'), (2, 'tz')):
            k += [4 * xf[t]] + [4 * r[row * 3 + c] for c in range(3)]
        light = [xf[a] * xf['range'] * -4 for a in ('lx', 'ly', 'lz')]
        k += [((xf['ambient'] << 16) | 0xFFFF) - 128 * sum(light)] + [4 * c for c in light]
        tail = [data >> 2, groups] + ([labels['normals'], 0, 10] if lit else [labels['coords'], 4, 6])
        for i, w in enumerate(k + tail):
            mem.write(rec + 4 * i, w)
        data += 4 * len(words)
        rec += 21 * 4
    for i in range(21):
        mem.write(rec + 4 * i, 0)       # the list's end
    dsp = DSP(prog, mem, timing)
    for i, v in enumerate([65536, 0xFFFF, 0x7F00, 0xFF]):
        dsp.ram[1][24 + i] = v
    dsp.ram[2][10] = 1
    dsp.ram[3][20] = JOBS >> 2
    dsp.ram[3][21] = (OUT >> 2) - 8
    dsp.run(labels['start'])
    return dsp, mem, 'out_rot'


def expected(mesh):
    """Each vertex's two longwords as meshrot.dsp makes them: meshxform.s's place, the shade in quarter levels
    (4 ambient + 3 less the light's product >> 12, its bits 8 .. 14)."""
    out = []
    xf = mesh['xf']
    for i, (xy, zg) in enumerate(bench.expected(mesh)):
        nx, ny, nz, _ = mesh['norms'][i]
        nl = nx * xf['lx'] + ny * xf['ly'] + nz * xf['lz']
        t4 = 4 * xf['ambient'] + 3 - ((nl * bench.s16(xf['range'])) >> 12)
        out.append((xy, (zg & 0xFFFF0000) | (min(max(t4, 0), 0x7FFF) & 0x7F00)))
    return out


def check(meshes, mem, key):
    bad = 0
    for m, mesh in enumerate(meshes):
        for i, (xy, zg) in enumerate(expected(mesh)):
            got = (mem.read(mesh[key] + i * 8), mem.read(mesh[key] + i * 8 + 4))
            if got != (xy, zg):
                if bad < 5:
                    print(f'  mesh {m} vertex {i}: got {got[0]:08X} {got[1]:08X}, want {xy:08X} {zg:08X}')
                bad += 1
    return bad


def coefficients(xf):
    """A mesh's 16 coefficients, as verticesFeedAsm makes them."""
    r = xf['rows']
    k = []
    for row, t in ((0, 'tx'), (1, 'ty'), (2, 'tz')):
        k += [4 * xf[t]] + [4 * r[row * 3 + c] for c in range(3)]
    light = [xf[a] * xf['range'] * -4 for a in ('lx', 'ly', 'lz')]
    return k + [((xf['ambient'] << 16) | 0xFFFF) - 128 * sum(light)] + [4 * c for c in light]


def s32v(v):
    v &= M32
    return v - (1 << 32) if v >> 31 else v


def composed(root, rec):
    """A body's piece's coefficients as meshrot.dsp's compose and its light's first make them."""
    d, cols = rec[0:3], [rec[3:6], rec[6:9], rec[9:12]]
    out = []
    for r in range(4):
        x = root[4 * r:4 * r + 4]
        out.append(s32v(x[0] + x[1] * d[0] + x[2] * d[1] + x[3] * d[2]))
        for col in cols:
            t = (x[1] * col[0] + x[2] * col[1] + x[3] * col[2]) & ((1 << 48) - 1)
            out.append(s32v(t >> 16))
    total = s32v(out[13] + out[14] + out[15])
    out[12] = s32v(rec[14] - 32 * total)
    return out



def rotation(rng):
    """A random rotation, 14-bit, as the game's matrices hold it."""
    import math
    a, b, c = (rng.uniform(-math.pi, math.pi) for _ in range(3))
    ry = [[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]
    rx = [[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]]
    rz = [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]
    mul = lambda p, q: [[sum(p[i][k] * q[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    m = mul(mul(ry, rx), rz)
    return [[round(v * 16384) for v in row] for row in m]


def bodies_run(meshes, timing, prog, labels, as_bodies):
    """The lit meshes in bodies of 7 .. 12 pieces, a single mesh's job before and after each body: as body
    jobs (as_bodies), or each piece its own job with the composed coefficients."""
    import random
    rng = random.Random(431)
    mem = Memory()
    data, out, rec, records = PACKED, OUT, JOBS, 0x06090000
    lit = [m for m in meshes if any(m['xf'][a] for a in ('lx', 'ly', 'lz'))]
    jobs, at = [], 0
    while at + 2 < len(lit):
        n = min(rng.randint(7, 12), len(lit) - at - 1)
        jobs.append(('one', lit[at]))
        jobs.append(('body', lit[at + 1:at + 1 + n]))
        at += 1 + n
    for mesh in lit:
        mesh['addr'] = data
        words = pack(mesh, True)
        for i, w in enumerate(words):
            mem.write(data + 4 * i, w)
        data += 4 * len(words)
    mem_out = []

    def job(k, tail):
        nonlocal rec
        for i, w in enumerate(k + tail):
            mem.write(rec + 4 * i, w & M32)
        rec += 21 * 4

    for kind, what in jobs:
        if kind == 'one':
            groups = (what['count'] + 3) // 4
            job(coefficients(what['xf']), [what['addr'] >> 2, groups, labels['normals'], 0, 10])
            mem_out.append((out, groups))
            out += groups * 32
            continue
        root = coefficients(what[0]['xf'])
        amb = ((what[0]['xf']['ambient'] << 16) | 0xFFFF)
        recs = []
        for mesh in what:
            m = rotation(rng)
            d = [rng.randint(-400, 400) for _ in range(3)]
            cols = [4 * m[i][j] for j in range(3) for i in range(3)]
            groups = (mesh['count'] + 3) // 4
            recs.append(d + cols + [mesh['addr'] >> 2, groups, amb])
            mem_out.append((out, groups))
            out += groups * 32
        if as_bodies:
            # the first piece's record, the ambient's, the others' records (14 longwords each)
            words = recs[0][:14] + [amb] + [w for r in recs[1:] for w in r[:14]]
            for i, w in enumerate(words):
                mem.write(records + 4 * i, w & M32)
            job(root, [records >> 2, len(recs), labels['body'], 24, 15])
            records += 4 * len(words)
        else:
            for r in recs:
                job(composed(root, r), [r[12], r[13], labels['normals'], 0, 10])
    for i in range(21):
        mem.write(rec + 4 * i, 0)
    dsp = DSP(prog, mem, timing)
    for i, v in enumerate([65536, 0xFFFF, 0x7F00, 0xFF]):
        dsp.ram[1][24 + i] = v
    dsp.ram[2][10] = 1
    dsp.ram[3][20] = JOBS >> 2
    dsp.ram[3][21] = (OUT >> 2) - 8
    dsp.ram[3][22] = 0
    for r in range(4):
        dsp.ram[3][40 + 4 * r:44 + 4 * r] = [28 + 4 * r] + [29 + 4 * r] * 3
    dsp.run(labels['start'])
    words = [mem.read(a + 4 * i) for a, g in mem_out for i in range(g * 8)]
    pieces = sum(len(w) for k, w in jobs if k == 'body')
    return dsp, words, pieces, sum(1 for k, _ in jobs if k == 'body')


def main():
    meshes = bench.build()
    for mesh in meshes[-12:]:           # the planks
        for a in ('lx', 'ly', 'lz'):
            mesh['xf'][a] = 0
    nv = sum(m['count'] for m in meshes)
    lit = sum(m['count'] for m in meshes if any(m['xf'][a] for a in ('lx', 'ly', 'lz')))
    print(f'{len(meshes)} meshes, {nv} vertices, {lit} lit by their normals')
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'meshrot.dsp')
        subprocess.run([sys.executable, os.path.join(HERE, 'gen_meshrot.py'), src], check=True)
        prog, labels = load(src)
        words = len(prog) - next(i for i, w in enumerate(reversed(prog)) if w)
    print(f'meshrot.dsp: {words} instructions')
    for timing in ('mednafen', 'saturn'):
        for name in ('v3', 'packed'):
            ms = copy.deepcopy(meshes)
            if name == 'v3':
                dsp, mem, key = bench.run_v3(ms, timing)
            else:
                dsp, mem, key = run(ms, timing, prog, labels)
            bad = bench.check(ms, mem, key) if name == 'v3' else check(ms, mem, key)
            sh2 = dsp.cycles * 2
            print(f'{name:6s} {timing:8s}: {sh2 / 28636:6.2f} ms, {sh2 / nv:6.1f} SH-2 cycles a vertex '
                  f'({dsp.executed} instructions, {dsp.stalls * 2 / 28636:.2f} ms waiting on DMA); '
                  f'{"exact" if not bad else f"{bad} vertices differ"}')
        runs = {}
        for as_bodies in (False, True):
            runs[as_bodies] = bodies_run(copy.deepcopy(meshes), timing, prog, labels, as_bodies)
        (d0, w0, pieces, bodies), (d1, w1, _, _) = runs[False], runs[True]
        differ = sum(a != b for a, b in zip(w0, w1))
        print(f'bodies {timing:8s}: {bodies} bodies of {pieces} pieces, as one job each {d1.cycles * 2 / 28636:.2f} ms, '
              f'a job a piece {d0.cycles * 2 / 28636:.2f} ms ({(d1.cycles - d0.cycles) * 2 / pieces:+.0f} SH-2 cycles a '
              f'piece); {"exact" if not differ and len(w0) == len(w1) else f"{differ} of {len(w0)} longwords differ"}')


if __name__ == '__main__':
    main()
