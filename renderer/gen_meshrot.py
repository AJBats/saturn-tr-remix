"""Writes meshrot.dsp: the meshes' vertices rotated and lit on the SCU DSP for
stage 2 (renderer/vertices.h), from their data packed as the level
keeps it (int16 coordinates, byte normals) and unpacked here. It makes what
meshlight3.dsp (dspbench/gen_meshlight3.py) makes from data laid out for
it, a longword each.

usage: gen_meshrot.py OUT.dsp

What comes out of a mesh: each vertex
    x >> 14 << 16 | y >> 14 & 0xFFFF,  z >> 14 << 16 | t4 & 0x7F00
with t4 = 4 ambient + 3 - ((n . l) * range >> 12), the light's row times 4
(its first product by 4, the SH-2 sets its other coefficients 4 times
meshlight3.dsp's): the shade in quarter levels, 0 .. 127, in the g byte.

What goes in (vertices.cpp packMesh), a group of 4 vertices:
  - lit by its normals, 10 longwords: each vertex's normal as bytes nx ny
    nz and a spare, each plus 128 (4 longwords); then the vertices' int16
    x y z one after another (6 longwords)
  - else the 6 longwords of x y z alone
The +128 comes off in the light's first coefficient: ambient << 16 | 0xFFFF
less 128 (l'x + l'y + l'z).

A group, in turn, in one copy of the program (two would not fit):
  - the unpacking into MD1 0..23, x y z nx ny nz a vertex. A normal's bytes
    rotated to the bottom and masked; a longword's high half from its
    product with 1 (ALH); its low half from its product with 65536, the
    low 32 bits of that times 1 (ALH). A mesh unlit by its normals starts
    at its coordinates (TOP), its light's coefficients 0
  - the previous group's output sent from MD2 16..23
  - the rows (meshlight3.dsp's): per vertex four rows of four products,
    the translation (or the ambient) times 1 first, a product taken and one
    added every instruction, each row's sum >> 16 into MD3; halfway, the
    next group's transfer into MD2 (its place and length the job's)
  - the packing (meshlight3.dsp's) into MD2 16..23
  - BTM to the next group (LOP the groups left), else the next job
Neither transfer shares a bank with what runs beside it.

The jobs (vertices.cpp MeshDspJob), a mesh each, 21 longwords:
    0..15 its coefficients, 4t 4m 4m 4m a row and ambient' l' l' l'
    16 its groups' address / 4   17 its groups (0 ends the list)
    18 where a group begins (MESHROT_DSP_NORMALS or _COORDS)
    19 where a group lands in MD2 (0, or 4 without normals)   20 its longwords
The outputs follow each other from the address the SH-2 sets, whole groups
of 4 vertices, after 8 longwords of nothing (the first group sends the
output before it). Each job's last group fetches the group after it: the
data must go on 10 longwords in high work RAM.

A body at rest (renderer/bodies.h) is one job of many meshes, its pieces:
its coefficients are its root's, as any mesh's; 16 where its pieces'
records lie / 4; 17 its pieces; 18 BODY; 19 24 and 20 15, so that the job's
first group is the first piece's record and the body's ambient << 16 |
0xFFFF after it (into MD2 24 .. 38; the other pieces' records follow that).
A piece's record, 14 longwords: its offset from the root d0 d1 d2 (model
units), its rotation's columns times 4 (14-bit, so 16-bit fixed) 4R00 4R10
4R20, 4R01 4R11 4R21, 4R02 4R12 4R22, its groups' address / 4, its groups.
None changes from frame to frame: the SH-2 writes them only when they
have moved. Each piece's coefficients are the root's times its
record (compose: a row's translation as the root's row by 1 d0 d1 d2, a
32-bit sum; its rotation's and the light's by the rotation's columns, >> 16)
and its light's first coefficient the ambient's less 32 times the others'
sum; then its groups, as a job's with normals.

Data RAM (* set by the SH-2):
  MD0  0..20 the job
  MD1  0..23 a group's x y z nx ny nz a vertex  24 *65536  25 *0xFFFF
       26 *0x7F00  27 *0xFF
  MD2  0..9 a group's input  10 *1  16..23 a group's output
  MD3  0..6, 9..17 the rows' sums >> 16, x y z t a vertex  7 the job's
       place in MD2  8 its longwords  20 *the next job / 4
       21 *the first output / 4 - 8
  A body's besides:
  MD0  0..15 the piece's coefficients
  MD1  28..43 the root's
  MD2  24..37 the piece's record  38 the ambient's
  MD3  18 the light's sum  22 *the body's pieces left (0 between bodies)
       23 the next piece's record / 4  40..55 *the composition's places in
       MD1: 28 29 29 29 32 33 33 33 36 37 37 37 40 41 41 41
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from dspasm import general  # noqa: E402

POINTS = 4          # vertices a group
OUT_AT = 1          # the rows' instruction the output's transfer follows
IN_AT = 30          # and the next group's (its D1 free, after the output's has gone)
GAP = 7             # MD3: the job's place and length, between a vertex's z and t sums


class Ins:
    """A general instruction: its operations, a bus at a time."""

    def __init__(self):
        self.alu = None
        self.x = []
        self.y = []
        self.d1 = None

    def put(self, bus, op):
        if bus == 'alu':
            assert self.alu is None, (self.alu, op)
            self.alu = op
        elif bus == 'd1':
            assert self.d1 is None, (self.d1, op)
            self.d1 = op
        else:
            getattr(self, bus).append(op)
        return self

    def text(self):
        ops = ([self.alu] if self.alu else []) + self.x + self.y + ([self.d1] if self.d1 else [])
        line = ' | '.join(ops) if ops else 'nop'
        general(line.split('|'), 0, {})     # the pairing rules: raises if broken
        return '        ' + line


def normals():
    """MD2 0..3 to each vertex's nx ny nz in MD1: a longword into the
    accumulator, a byte at a time rotated to the bottom and masked by P."""
    ins = [Ins().put('y', 'mov mc2,a').put('x', 'mov m1,p').put('d1', 'mov #3,ct1')]     # P = 0xFF
    for p in range(POINTS):
        for c in range(3):
            a = Ins().put('alu', 'rl8').put('y', 'mov alu,a')
            if c == 0 and p:
                a.put('d1', f'mov #{6 * p + 3},ct1')
            b = Ins().put('alu', 'and').put('d1', 'mov all,mc1')
            if c == 2 and p < POINTS - 1:
                b.put('y', 'mov mc2,a')
            ins += [a, b]
    return ins


def coordinates():
    """MD2's 6 longwords of x y z to MD1, each vertex's at 6p. A longword w
    into P and RX (RY is 65536 throughout): its high half w * 1 >> 16 (AD2
    from 0, ALH); its low half from w * 65536, whose low 32 bits (ADD from
    0) go into P and come out >> 16 (AD2 from 0, ALH)."""
    ins = [Ins().put('x', 'mov mc2,p').put('x', 'mov mc2,x').put('y', 'clr a').put('d1', 'mov #0,ct1')]
    # the writes' places: a vertex's x y z, then a jump past its normal
    jumps = {(1, 'lo'): 6, (3, 'hi'): 12, (4, 'lo'): 18}
    for k in range(6):
        if (k, 'hi') in jumps:
            ins.append(Ins().put('d1', f'mov #{jumps[(k, "hi")]},ct1'))
        ins.append(Ins().put('alu', 'ad2').put('x', 'mov mul,p').put('d1', 'mov alh,mc1'))
        ins.append(Ins().put('alu', 'add').put('d1', 'mov all,pl'))
        if (k, 'lo') in jumps:
            ins.append(Ins().put('d1', f'mov #{jumps[(k, "lo")]},ct1'))
        lo = Ins().put('alu', 'ad2').put('d1', 'mov alh,mc1')
        if k < 5:
            lo.put('x', 'mov mc2,p').put('x', 'mov mc2,x')         # the next longword
        ins.append(lo)
    return ins


def rows():
    """meshlight3.dsp's rows over MD1's group: per vertex four rows of four
    products, each row's sum >> 16 to MD3 in turn, the light's (the fourth)
    first product by 4 where the others' are by 1. A product's factors load
    on instruction t, it is taken on t + 1 and added on t + 2."""
    slots = []
    for p in range(POINTS):
        for r in range(4):
            for j in range(4):
                d1 = f'mov #{4 if r == 3 else 1},rx' if j == 0 else None
                if j == 3 and r < 2:
                    d1 = f'mov #{6 * p},ct1'                # its x y z again
                elif j == 3 and r == 3:
                    d1 = 'mov #0,ct0'                       # the coefficients again
                slots.append((j, 'mc1' if j else None, d1))
    ins = [Ins() for _ in range(len(slots) + 2)]
    for t, (j, x, d1) in enumerate(slots):
        if x:
            ins[t].put('x', f'mov {x},x')
        ins[t].put('y', 'mov mc0,y')
        if d1 and t:
            ins[t].put('d1', d1)
        ins[t + 1].x.insert(0, 'mov mul,p')
        ins[t + 1].y.insert(0, 'clr a' if j == 0 else 'mov alu,a')
        ins[t + 2].put('alu', 'ad2')
        if j == 3:
            ins[t + 2].put('d1', 'mov alh,mc3')
    # the first 1 from MD2 10, D1 taking the group's first places
    ins[0].put('x', 'mov m2,x').put('d1', 'mov #0,ct1')
    ins[1].put('d1', 'mov #16,ct2')                 # the output to send
    ins[2].put('d1', 'mov #0,ct3')                  # the sums
    ins[IN_AT].put('d1', 'mov mc3,ct2')             # the job's place in MD2, from the gap
    ins[-1].put('y', 'mov mc1,y')                   # RY = 65536 (MD1 24), for the packing on
    return ins


def packing():
    """meshlight3.dsp's packing, MD3's sums to MD2 16..23: per vertex two
    masks and two sums of x >> 14 times 65536 with y's half, then of z's with
    t4 & 0x7F00."""
    ins = [Ins().put('d1', 'mov #0,ct3'),
           Ins().put('x', 'mov mc3,x').put('d1', 'mov #16,ct2')]
    for k in range(POINTS):
        a = Ins().put('x', 'mov mc1,p').put('y', 'mov mc3,a')
        if k:
            a.put('alu', 'or').put('d1', 'mov all,mc2')
        b = Ins().put('alu', 'and').put('x', 'mov mul,p').put('x', 'mov mc3,x').put('y', 'mov alu,a')
        if k == 1:
            b.put('d1', f'mov #{GAP + 2},ct3')      # past the gap
        c = Ins().put('alu', 'or').put('x', 'mov mc1,p').put('y', 'mov mc3,a').put('d1', 'mov all,mc2')
        d = Ins().put('alu', 'and').put('x', 'mov mul,p').put('y', 'mov alu,a')
        if k < POINTS - 1:
            d.put('x', 'mov mc3,x').put('d1', 'mov #25,ct1')
        else:
            d.put('d1', f'mov #{GAP},ct3')          # for the place in MD2 (CT1 left at 27, the mask)
        ins += [a, b, c, d]
    ins.append(Ins().put('alu', 'or').put('d1', 'mov all,mc2'))
    return ins


RECORD = 14         # a body's piece's record, longwords (MD2 24 ..); the first's followed by the ambient's


def compose():
    """A body's piece's coefficients, a row at a time (the loop's body, the
    instruction before its last the BTM's place): into MD0 in turn, from the
    root's row in MD1 (its place from MD3's table) and the record in MD2.
    The translation's sum is the row's by 1 d0 d1 d2 (ADD, 32 bits, ALL);
    each rotation's and the light's the row's last three by a column (AD2,
    ALH). The first product's factors load on t, it is taken on t + 1 and
    added on t + 2, the last stored then."""
    # each output's products: (its column, the first's RX from D1 by 1)
    outputs = [(0, 4), (1, 3), (2, 3), (3, 3)]
    slots = []
    for c, n in outputs:
        for q in range(n):
            slots.append((c, q, q == n - 1))
    ins = [Ins() for _ in range(len(slots) + 2)]
    for t, (c, q, last) in enumerate(slots):
        if c == 0 and q == 0:
            ins[t].put('d1', 'mov #1,rx')
        else:
            ins[t].put('x', 'mov mc2,x')
        ins[t].put('y', 'mov mc1,y')
        ins[t + 1].x.insert(0, 'mov mul,p')
        ins[t + 1].y.insert(0, 'clr a' if q == 0 else 'mov alu,a')
        ins[t + 2].put('alu', 'add' if c == 0 else 'ad2')
        if last:
            ins[t + 2].put('d1', 'mov all,mc0' if c == 0 else 'mov alh,mc0')
        if last and c < 3:
            ins[t].put('d1', 'mov mc3,ct1')     # the next output's row, from its first load on
    ins[len(slots) - 1].put('d1', 'mov #24,ct2')    # the next row's record, from its start
    ins[len(slots)].put('d1', 'mov mc3,ct1')        # and its root's row
    return ins


HEADER = [line and '; ' + line for line in __doc__.split('\n')[:-1]]

JOBS = f"""
        ; a job: its record into MD0, its first group into MD2, on to its
        ; groups (TOP) with LOP their count less 1; none, the list's end
job:    mov #22,ct3
        mov m3,a | mov #0,pl            ; a body's pieces left
        or
        jmp piece,nz
        mov #20,ct3
        mov m3,ra0
        mov m3,a | mov #21,pl
        add | mov all,mc3               ; the job after
        mov #0,ct0
        dma d0,mc0,21
jw:     jmp jw,t0
        nop
        mov #16,ct0
        mov mc0,ra0                     ; its groups
        mov m0,a | mov #0,pl
        or | mov mc0,lop
        jmp done,z
        mov mc0,top                     ; where a group begins
        mov #{GAP},ct3
        mov mc0,mc3                     ; where it lands in MD2
        mov mc0,mc3                     ; its longwords
first:  mov #{GAP},ct3
        mov mc3,ct2
        dma d0,mc2,mc3                  ; the first group
gw:     jmp gw,t0
        mov #0,ct0                      ; the coefficients
        mov #{GAP},ct3
        btm
        mov m3,ct2

        ; the last output sent
done:   mov #16,ct2
        dma mc2,d0,8
ew:     jmp ew,t0
        nop
        endi                            ; the SCU's DSP end interrupt

        ; the outputs from where the SH-2 says; RY 65536 from here on; the
        ; first job
start:  mov #21,ct3
        mov m3,wa0
        mov #24,ct1
        mov mc1,y
        jmp job
        mov #27,ct1
"""

BODY = f"""
        ; a body: the root's coefficients to MD1 28 .. 43; its pieces left
        ; (the first's record in MD2 from the job's first transfer) and the
        ; next's record
body:   mov #0,ct0
        mov #28,ct1
        mov #15,lop
        lps
        mov mc0,mc1
        mov #23,ct3
        mov mc0,a | mov #{RECORD + 1},pl
        add | mov all,mc3               ; the second's record
        mov mc0,a | mov #1,pl
        mov #22,ct3
        sub | mov all,mc3               ; its pieces less the first
        jmp compose
        nop

        ; a body's next piece: its record into MD2 24 ..
piece:  mov #23,ct3
        mov m3,ra0
        mov m3,a | mov #{RECORD},pl
        add | mov all,mc3               ; the next's
        mov #24,ct2
        dma d0,mc2,{RECORD}
pw:     jmp pw,t0
        mov #22,ct3
        mov m3,a | mov #1,pl
        sub | mov all,mc3               ; one less left

        ; its coefficients: the rows (the loop), then the light's first
compose: mov #40,ct3
        mov #3,lop
        mov #crow,top
        mov #0,ct0
        mov #24,ct2
        mov mc3,ct1
"""

FIX = f"""
        ; the light's first: ambient << 16 | 0xFFFF (MD2 38) less 32 (l0 + l1 + l2)
        mov #13,ct0
        mov mc0,a | mov #18,ct3
        mov mc0,p | mov #38,ct2
        add | mov alu,a | mov mc0,p
        add | mov alu,a | mov all,mc3
        mov #18,ct3
        mov m3,y | mov #32,rx
        mov mul,p | mov m2,a
        sub | mov alu,a | mov #12,ct0
        mov all,mc0

        ; its groups, as a job's with normals: RY 65536 and CT1 at MD1's mask
        ; again, as the unpacking takes them
        mov #36,ct2
        mov mc2,ra0
        mov mc2,lop
        mov #normals,top
        mov #{GAP},ct3
        mov #0,mc3
        mov #10,mc3
        mov #24,ct1
        mov mc1,y
        jmp first
        mov #27,ct1
"""


def main():
    lines = HEADER + ['', 'normals:']
    lines += [n.text() for n in normals()]
    lines += ['coords:']
    lines += [n.text() for n in coordinates()]
    for i, n in enumerate(rows()):
        lines.append(n.text())
        if i == OUT_AT:
            lines.append('        dma mc2,d0,8                    ; the previous group\'s output')
        elif i == IN_AT:
            lines.append('        dma d0,mc2,mc3                  ; the next group')
    lines += [n.text() for n in packing()]
    lines += ['        btm                             ; the next group',
              '        mov m3,ct2                      ; where it begins in MD2']
    lines += JOBS.split('\n')
    lines += BODY.split('\n')
    body = [n.text() for n in compose()]
    lines += ['crow:' + body[0][5:]] + body[1:-1] + ['        btm'] + body[-1:]
    lines += FIX.split('\n')
    with open(sys.argv[1], 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
