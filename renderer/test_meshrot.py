"""Runs meshrot.dsp (renderer/gen_meshrot.py) in tools/dspsim.py over the bench's
page 5 meshes (dspbench/test_meshlight.py), the planks unlit by their
normals, checks every vertex against meshxform.s's arithmetic, and times it
as Mednafen and as the Saturn would, beside meshlight3.dsp over the same
meshes. Then again with every mesh it can take projected (its depths within
63 : 31): those vertices checked against this file's model of the DSP's
arithmetic, bit for bit, and how far its pixels lie from the CPU's tables'
(meshproject.s) and from an exact divide.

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


def view(mesh):
    """Each vertex's x, y, z in view space as the DSP's rows make them, >> 14."""
    xf = mesh['xf']
    r = xf['rows']
    out = []
    for vx, vy, vz in mesh['verts'][:mesh['count']]:
        out.append(((r[0] * vx + r[1] * vy + r[2] * vz + xf['tx']) >> 14,
                    (r[3] * vx + r[4] * vy + r[5] * vz + xf['ty']) >> 14,
                    (r[6] * vx + r[7] * vy + r[8] * vz + xf['tz']) >> 14))
    return out


def scale(mesh):
    """meshfeed.s's s for a mesh, 0 if its depths don't fit (here from its
    vertices; the game goes by the bounding sphere, wider)."""
    zs = [z for _, _, z in view(mesh)]
    near, far = min(zs) - 2, max(zs) + 2
    if near <= 64:
        return 0
    s = ((31 << 16) - 1 + near) // near
    return s if far * s < 63 << 16 else 0


TABLE = [round((1 << 19) / (31 + j)) for j in range(33)]   # 2^35 / u at u = (31 + j) << 16


def projected(x, y, z, s):
    """The DSP's pixels for a vertex of a projected mesh."""
    zn = z * s
    j = (zn >> 16) - 31
    assert 0 <= j < 32, (z, s, zn)
    f = zn & 0xFFFF
    big = ((TABLE[j] << 16) + (TABLE[j + 1] - TABLE[j]) * f) >> 16
    r = (big * 32 * s) >> 16
    return (x * r + (176 << 16)) >> 16, (y * r + (112 << 16)) >> 16


def tables(x, z):
    """meshproject.s's inside loop for one coordinate, less the frame's centre."""
    def s16(v):
        v &= 0xFFFF
        return v - 65536 if v & 0x8000 else v
    if z >= 1024:
        i = z >> 4
        d = ((1 << 24) + 8 * i + 4) // (16 * i + 8)
        return (s16(x) * d) >> 16
    return s16((x * (0x100000 // z)) >> 12)


def run(meshes, timing, prog, labels, project=False):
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
        k += [((xf['ambient'] << 16) | 0xFFFF) - 128 * sum(light)] + light
        tail = [data >> 2, groups] + ([labels['normals'], 0, 10] if lit else [labels['coords'], 4, 6])
        mesh['s'] = scale(mesh) if project else 0
        tail += [mesh['s'], 32 * mesh['s']]
        for i, w in enumerate(k + tail):
            mem.write(rec + 4 * i, w)
        data += 4 * len(words)
        rec += 23 * 4
    for i in range(23):
        mem.write(rec + 4 * i, 0)       # the list's end
    dsp = DSP(prog, mem, timing)
    for i, v in enumerate([65536, 0xFFFF, 0x1F00, 0xFF]):
        dsp.ram[1][24 + i] = v
    dsp.ram[2][10] = 1
    for j in range(32):
        dsp.ram[0][31 + j] = TABLE[j] << 16
        dsp.ram[3][31 + j] = (TABLE[j + 1] - TABLE[j]) & M32
    dsp.ram[1][29] = 0xFFFF
    dsp.ram[1][32] = 176 << 16
    dsp.ram[1][33] = 112 << 16
    dsp.ram[3][20] = JOBS >> 2
    dsp.ram[3][21] = (OUT >> 2) - 8
    dsp.run(labels['start'])
    return dsp, mem, 'out_rot'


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
        for name in ('v3', 'packed', 'projected'):
            ms = copy.deepcopy(meshes)
            if name == 'v3':
                dsp, mem, key = bench.run_v3(ms, timing)
            else:
                dsp, mem, key = run(ms, timing, prog, labels, name == 'projected')
            bad = bench.check([m for m in ms if not m.get('s')], mem, key)
            if name == 'projected':
                bad += check_projected(ms, mem, key, timing == 'mednafen')
            sh2 = dsp.cycles * 2
            print(f'{name:6s} {timing:8s}: {sh2 / 28636:6.2f} ms, {sh2 / nv:6.1f} SH-2 cycles a vertex '
                  f'({dsp.executed} instructions, {dsp.stalls * 2 / 28636:.2f} ms waiting on DMA); '
                  f'{"exact" if not bad else f"{bad} vertices differ"}')


def check_projected(meshes, mem, key, report):
    """The projected meshes' vertices against projected(), bit for bit; how
    far their pixels lie from the CPU's and from an exact divide."""
    bad = n = 0
    off_cpu, off_exact = {}, {}
    for m, mesh in enumerate(meshes):
        if not mesh['s']:
            continue
        want = bench.expected(mesh)
        for i, (x, y, z) in enumerate(view(mesh)):
            px, py = projected(x, y, z, mesh['s'])
            xy = ((px & 0xFFFF) << 16) | (py & 0xFFFF)
            got = (mem.read(mesh[key] + i * 8), mem.read(mesh[key] + i * 8 + 4))
            if got != (xy, want[i][1]):
                if bad < 5:
                    print(f'  projected mesh {m} vertex {i}: got {got[0]:08X} {got[1]:08X}, '
                          f'want {xy:08X} {want[i][1]:08X}')
                bad += 1
            n += 1
            for c, p, centre in ((x, px, 176), (y, py, 112)):
                d = abs(p - centre - tables(c, z))
                off_cpu[d] = off_cpu.get(d, 0) + 1
                d = abs(p - centre - (c * 256) // z)
                off_exact[d] = off_exact.get(d, 0) + 1
    if report:
        took = sum(1 for m in meshes if m['s'])
        print(f'projected: {took} of {len(meshes)} meshes, {n} vertices; pixels (x and y each) off the CPU\'s by '
              f'{dict(sorted(off_cpu.items()))}, off an exact divide by {dict(sorted(off_exact.items()))}')
    return bad


if __name__ == '__main__':
    main()
