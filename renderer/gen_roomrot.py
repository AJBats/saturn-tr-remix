"""Writes roomrot.dsp: the rooms' vertices rotated and projected on the SCU
DSP for stage 2 (renderer/vertices.h), for the CPUs to finish
(roomproject.s: the frame and window flags, the clamps, the ripple, the
caustics and the fog).

usage: gen_roomrot.py OUT.dsp

A vertex comes in as the room keeps it, a longword of bytes x y z g, and goes
out as three longwords:
    px << 16 | py & 0xFFFF,  z << 16 | g << 8,  x << 16 | y & 0xFFFF
x y z = X Y Z >> 8, X Y Z the rows' sums t + m0 * 4x + m1 * 4y + m2 * 4z as xform.s makes
it (the coefficients times 256 here, the sums kept to 48 bits and their
upper 32 taken: >> 8 exactly). px and py are pixels: x * r >> 16 plus the
frame's centre, as roomproject.s makes them, but for r ~ 2^24 / z: from a
table of 48 here, by z * s, which lands within [16 << 16, 64 << 16) for the
z the room's s is chosen for (vertices.cpp roomScale): its high half u
picks the entry, its low half f goes between two (R = T + D * f >> 16,
R ~ 2^18 / (z * s >> 16)); then r = R * M >> 16, M = s << 6. A z outside
that leaves px and py meaningless: the CPU's z test sends such a vertex its
own way, from x y z.

Each group of 4 vertices, in one copy of the program:
  - the unpacking into MD1 0..11, x y z a vertex, and g << 8 into MD3 4p + 3:
    each byte rotated to the bottom and masked by P (0xFF), the last
    rotated once more for g << 8
  - the rows: per vertex three rows of four products, 256 times the
    translation first (256 from MD0 12), a product taken and one added
    every instruction, each row's sum >> 8 into MD3 4p .. 4p + 2
  - the next group's transfer into MD2 20..23
  - x and y packed into MD0 3p + 2
  - the projection, MD3's x and y to pixels
  - the packing of the pixels and z into MD0 3p, 3p + 1, then the 12
    longwords' transfer out
  - BTM to the next group (LOP the groups left), else the job's end
No transfer shares a bank with what runs beside it: the output (MD0) goes
during the next unpacking, which leaves CT0 at 12 for the rows; the input
(MD2) comes during the projection and the packing.

The jobs (vertices.cpp RoomDspJob), a room each, 17 longwords:
    0 its vertices' address / 4   1 its output's / 4   2 its groups (0 ends
    the list)   3..14 its coefficients, t 1024m 1024m 1024m a row (t times
    the 256 in MD0 12, here: 256t can pass 32 bits)   15 s   16 M = s << 6
A room's last group reads up to 3 vertices past its end (and the group
after: the data must go on 16 bytes in high work RAM), and writes whole
groups. Each room done, once its output has gone, the rooms done so far go
to a longword the SH-2 names, for a CPU to follow.

Data RAM (* set by the SH-2):
  MD0  0..11 a group's output   12 *256   16..63 *T << 16 by u (T = 2^18 / u)
  MD1  0..11 a group's x y z a vertex   16 s   17 *0xFFFF   18 f   19 M
       20 *176 << 16   21 *112 << 16   22 *65536   23 *0xFF
  MD2  0..16 the job   17 *the next job / 4   18 *the rooms done's longword
       / 4   19 *the rooms done (0)   20..23 a group's input
  MD3  4p .. 4p + 3 a vertex's x y z (x and y projected in place) and
       g << 8   16..63 *the table's steps by u, the next entry's T less this
       one's
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
from dspasm import general  # noqa: E402

POINTS = 4          # vertices a group
JOB = 17            # a job's longwords
IN = 20             # MD2: a group's input
C256 = 12           # MD0
S_AT, MASK16, F_AT, M_AT, EDGE_X, EDGE_Y, ONE16, MASK8 = 16, 17, 18, 19, 20, 21, 22, 23     # MD1
PROJECT_BASES = (0, 4, 8, 12)   # MD3: each vertex's x (then y, z, g << 8)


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


def unpack():
    """MD2's 4 longwords to x y z bytes in MD1 0..11 and g << 8 in MD3:
    each rotated a byte left and masked by P (0xFF), g once more; the next
    vertex's longword loaded as the last goes. (The CT1 set to the mask
    comes before: in the delay slot of the jump here.)"""
    ins = [Ins().put('x', 'mov m1,p').put('d1', f'mov #{IN},ct2'),
           Ins().put('y', 'mov mc2,a').put('d1', 'mov #0,ct1')]
    for p in range(POINTS):
        for k in range(3):
            a = Ins().put('alu', 'rl8').put('y', 'mov alu,a')
            if k == 0:
                a.put('d1', f'mov #{4 * p + 3},ct3')
            ins += [a, Ins().put('alu', 'and').put('d1', 'mov all,mc1')]
        ins.append(Ins().put('alu', 'rl8').put('y', 'mov alu,a'))
        g = Ins().put('alu', 'and').put('y', 'mov alu,a')
        if p == POINTS - 1:
            g.put('d1', 'mov #3,ct2')                       # the coefficients, for the rows
        ins.append(g)
        last = Ins().put('alu', 'rl8').put('d1', 'mov all,mc3')
        if p < POINTS - 1:
            last.put('y', 'mov mc2,a')
        ins.append(last)
    return ins


def rows():
    """The rows over the group's x y z in MD1, a vertex after another: three
    rows of four products, each row's sum >> 8 to MD3 in turn, past each
    vertex's g << 8. A product's factors load on instruction t, it is taken
    on t + 1 and added on t + 2."""
    slots = []
    for p in range(POINTS):
        for r in range(3):
            for j in range(4):
                d1 = None
                if j == 3 and r < 2:
                    d1 = f'mov #{3 * p},ct1'                # its x y z again
                elif j == 3:
                    d1 = 'mov #3,ct2'                       # the coefficients again
                elif j == 2 and r == 0 and p:
                    d1 = f'mov #{4 * p},ct3'                # past the last vertex's g << 8
                elif j == 0 and r == 0 and not p:
                    d1 = 'mov #0,ct1'                       # the first vertex's x y z
                slots.append((j, 'm0' if j == 0 else 'mc1', d1))
    ins = [Ins() for _ in range(len(slots) + 2)]
    for t, (j, x, d1) in enumerate(slots):
        ins[t].put('x', f'mov {x},x')
        ins[t].put('y', 'mov mc2,y')
        if d1:
            ins[t].put('d1', d1)
        ins[t + 1].x.insert(0, 'mov mul,p')
        ins[t + 1].y.insert(0, 'clr a' if j == 0 else 'mov alu,a')
        ins[t + 2].put('alu', 'ad2')
        if j == 3:
            ins[t + 2].put('d1', 'mov alh,mc3')
    ins[-2].put('d1', f'mov #{IN},ct2')     # the next group's place
    return ins


def coordinates():
    """MD3's x and y to MD0 3p + 2, x * 65536 with y & 0xFFFF, before the
    projection takes their place; RY 65536."""
    ins = [Ins().put('d1', f'mov #{ONE16},ct1'),
           Ins().put('y', 'mov m1,y').put('d1', 'mov #0,ct3'),                 # RY 65536
           Ins().put('x', 'mov mc3,x').put('d1', f'mov #{MASK16},ct1')]        # the first x
    for p in range(POINTS):
        ins += [
            Ins().put('x', 'mov m1,p').put('y', 'mov mc3,a').put('d1', f'mov #{3 * p + 2},ct0'),    # 0xFFFF, y
            Ins().put('alu', 'and').put('x', 'mov mul,p').put('y', 'mov alu,a').put('d1', f'mov #{4 * p + 4},ct3'),
            Ins().put('alu', 'or').put('x', 'mov mc3,x').put('d1', 'mov all,mc0'),     # the next x
        ]
    return ins


def projection():
    """The group's 4 vertices to pixels, in MD3 over their x and y; then CT0
    and CT3 0 and RY 65536 for the packing, CT1 at the mask."""
    ins = [Ins().put('d1', f'mov #{S_AT},ct1')]
    for b in PROJECT_BASES:
        ins += [
            Ins().put('d1', f'mov #{b + 2},ct3'),
            Ins().put('x', 'mov m3,x').put('y', 'mov mc1,y'),                   # z, s
            Ins().put('x', 'mov mul,p').put('y', 'clr a'),
            Ins().put('alu', 'ad2').put('y', 'mov alu,a').put('d1', 'mov alh,ct0'),     # z * s: its entry
            Ins().put('x', 'mov mc1,p').put('d1', 'mov alh,ct3'),               # 0xFFFF; the step's
            Ins().put('alu', 'and').put('y', 'mov m0,a').put('x', 'mov m3,x').put('d1', 'mov all,mc1'),  # f, T, D
            Ins().put('d1', f'mov #{F_AT},ct1'),
            Ins().put('y', 'mov m1,y').put('d1', f'mov #{b},ct3'),              # f
            Ins().put('x', 'mov mul,p').put('d1', f'mov #{M_AT},ct1'),          # D * f
            Ins().put('alu', 'ad2').put('y', 'mov mc1,y').put('d1', 'mov alh,rx'),      # R; M
            Ins().put('x', 'mov mul,p').put('y', 'clr a'),
            Ins().put('alu', 'ad2').put('y', 'mov m3,y').put('d1', 'mov alh,rx'),       # r; x
            Ins().put('x', 'mov mul,p').put('y', 'mov mc1,a'),                  # x * r, 176 << 16
            Ins().put('alu', 'ad2').put('d1', 'mov alh,mc3'),                   # its pixel
            Ins().put('y', 'mov m3,y'),                                         # y
            Ins().put('x', 'mov mul,p').put('y', 'mov m1,a').put('d1', f'mov #{S_AT},ct1'),  # y * r, 112 << 16
            Ins().put('alu', 'ad2').put('d1', 'mov alh,mc3'),                   # its pixel
        ]
    ins += [Ins().put('d1', f'mov #{ONE16},ct1'),
            Ins().put('y', 'mov m1,y').put('d1', 'mov #0,ct3'),                 # RY 65536
            Ins().put('x', 'mov mc3,x').put('d1', f'mov #{MASK16},ct1'),        # the first x
            Ins().put('d1', 'mov #0,ct0')]
    return ins


def packing():
    """MD3's vertices to MD0 3p, 3p + 1: per vertex px * 65536 with
    py & 0xFFFF, then z * 65536 with g << 8. RX holds the vertex's px as it
    begins."""
    ins = []
    for p in range(POINTS):
        first = Ins().put('x', 'mov m1,p').put('y', 'mov mc3,a')                # 0xFFFF, y
        if p:
            first.put('d1', f'mov #{3 * p},ct0')                                # past x and y
        ins += [
            first,
            Ins().put('alu', 'and').put('x', 'mov mul,p').put('x', 'mov mc3,x').put('y', 'mov alu,a'),  # x << 16, z
            Ins().put('alu', 'or').put('x', 'mov mul,p').put('y', 'mov mc3,a').put('d1', 'mov all,mc0'),  # z << 16, g
            Ins().put('alu', 'or').put('x', 'mov mc3,x').put('d1', 'mov all,mc0'),
        ]
    return ins


HEADER = [line and '; ' + line for line in __doc__.split('\n')[:-1]]

GROUP_END = f"""
iw:     jmp iw,t0                       ; the next group in
        nop
        mov #0,ct0
        dma mc0,d0,12                   ; the output
        btm                             ; the next group
        mov #{MASK8},ct1                ; the unpacking's mask

        ; a job's last group done: its output sent, the rooms done counted
        ; and sent, the next job
ow2:    jmp ow2,t0
        nop
        mov #19,ct2
        mov m2,a | mov #1,pl
        add | mov all,mc2
        mov #18,ct2
        mov mc2,wa0
        dma mc2,d0,1
        jmp job
        nop

        ; a job: its record into MD2, its first group after; none, the
        ; list's end
job:    mov #17,ct2
        mov m2,ra0
        mov m2,a | mov #{JOB},pl
        add | mov all,mc2               ; the job after
        mov #0,ct2
        dma d0,mc2,{JOB}
jw:     jmp jw,t0
        nop
        mov #0,ct2
        mov mc2,ra0                     ; its vertices
        mov mc2,wa0                     ; its output
        mov m2,a | mov #0,pl
        or | mov #15,ct2                ; its groups
        jmp done,z
        mov #1,pl
        sub | mov all,lop               ; less 1
        mov #{S_AT},ct1
        mov mc2,mc1                     ; s
        mov #{M_AT},ct1
        mov mc2,mc1                     ; M
        mov #group,top
        mov #{IN},ct2
        dma d0,mc2,4                    ; its first group
fw:     jmp fw,t0
        mov #{C256},ct0                 ; 256, for the rows
        jmp group
        mov #{MASK8},ct1
done:   endi                            ; the SCU's DSP end interrupt
"""


def main():
    lines = HEADER + ['', 'group:']
    lines += [n.text() for n in unpack()]
    lines += ['ow:     jmp ow,t0                       ; the last group\'s output gone (CT0 at 12)',
              '        mov #0,ct3']
    lines += [n.text() for n in rows()]
    lines += ['        dma d0,mc2,4                    ; the next group (past the last: unused)']
    lines += [n.text() for n in coordinates()]
    lines += [n.text() for n in projection()]
    lines += [n.text() for n in packing()]
    lines += GROUP_END.split('\n')
    with open(sys.argv[1], 'w', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
