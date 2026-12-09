! Stage 2 the new way (vertices.h): a room's vertices finished from what the
! DSP makes of them (roomrot.dsp): their pixels where the room's scale holds
! their depth, their z and shade, and where they lie. Here the frame and
! window flags, the clamps, the ripple, the caustics and the fog; and the
! vertices the DSP doesn't project (nearer than 2048, past the far plane,
! outside the room's scale) as saturn/xform.s from its multiplies on.
!
! void roomProjectAsm(const RoomProjected* src, int32 count, Vertex* dst, RoomProject* rp)
!
! RoomProjected (vertices.h): px << 16 | py, z << 16 | g << 8, x << 16 | y;
! x y z each the room's row times the vertex (its bytes times 4) plus the
! translation, >> 8.
! RoomProject (vertices.h), at GBR:
!   +0  const RoomVertex* points    the chunk's, for a vertex worked out here
!   +4  int32 x0, y0, x1, y1        viewport (inside the frame)
!   +20 const int16* divScaled      divTable << 4 from Z_FAST on
!   +24 int32 zMin, zMax            near and far planes << 8
!   +32 const int8* wibble          ripple offsets (32), or NULL
!   +36 int32 phase                 ripple phase
!   +40 const int16* caustics       shade offsets (32), by vertex index, or NULL
!   +44 int32 count                 the chunk's end in the room
!   +48 int32 farScaled             the lab: a vertex past the far plane scaled to it
!                                   exactly (vertices.h verticesFarScaled)
!   +52 int32 zExact                nearer than this << 8, 0x100000 / z instead
!                                   of the table, whose steps are wide up close
!   +56 const uint16* nearTable     0x100000 / z by z, up to zExact >> 8
!   +60 int32 safe                  bit 0: every x and y within the view bound;
!                                   bit 1: every z within zFirst's span as well;
!                                   bit 2: x y z within 16 bits of the bases
!                                   (vertices.h RoomSafe)
!   +64 int32 left, top, right, bottom   the viewport as this file compares it:
!                                   x0 y0 x1 + 1 y1 + 1, << 16 (vertices.h
!                                   roomProjectReady, with the ripple's base)
!   +80 const uint16* divide        divTable, at .Lodd
!   +88 const int16* farTable       past the far plane 0x1000000 / z by z >> 8;
!                                   none in the lab, which goes by farScaled
!   +92 const FaceRoom* room        its matrix, for a vertex worked out here
!   +96 int32 zFirst, zSpan         z << 16 the DSP projects from, and how far
!   +104 int32 base[3]              x y z of the room's least
!   +116 int32 zTable               past this << 8, the divide table
!   +120 const RoomVertex* pointsEnd    the chunk's end
!
! Vertex (render.h): int16 x, y; int16 z; uint8 g, clip.
!
! A loop for each kind of room (caustics or not, ripple or not, whether z needs
! its test). A pixel is in a longword's high half, the frame's near edge in it:
! an unsigned compare shows it on the frame, signed compares place it in the
! viewport (what's in the low half doesn't change them), and XTRCT packs the two
! coordinates. Off the frame a side's flags follow from the side (the viewport is
! inside the frame). A vertex whose z the DSP's scale doesn't hold goes by
! .LoddVertex, by call, and comes back with the two coordinates as the loop has
! them.

    .equ    CLIP_FRAME,     1
    .equ    CLIP_LEFT,      2
    .equ    CLIP_RIGHT,     4
    .equ    CLIP_TOP,       8
    .equ    CLIP_BOTTOM,    16
    .equ    R_POINTS,       0
    .equ    R_SCALED,       20
    .equ    R_ZMIN,         24
    .equ    R_ZMAX,         28
    .equ    R_WIBBLE,       32
    .equ    R_PHASE,        36
    .equ    R_CAUSTICS,     40
    .equ    R_COUNT,        44
    .equ    R_FAR_SCALED,   48
    .equ    R_ZEXACT,       52
    .equ    R_NEAR,         56
    .equ    R_SAFE,         60
    .equ    R_LEFT,         64
    .equ    R_TOP,          68
    .equ    R_RIGHT,        72
    .equ    R_BOTTOM,       76
    .equ    R_DIV,          80
    .equ    R_RIPPLE,       84
    .equ    R_FAR_TABLE,    88
    .equ    R_ROOM,         92
    .equ    R_ZFIRST,       96
    .equ    R_ZSPAN,        100
    .equ    R_XBASE,        104
    .equ    R_YBASE,        108
    .equ    R_ZBASE,        112
    .equ    R_ZTABLE,       116
    .equ    R_POINTS_END,   120
    .equ    SAFE_XY,        1
    .equ    SAFE_Z,         2
    .equ    SAFE_VIEW,      4
    .equ    ROOM_M,         44      ! FaceRoom's int16 m[9]
    .equ    FOG_MIN,        12288
    .equ    VERTICES_FAR_LAST, 335  ! vertices.h's

    .text
    .align 2

    ! r2 the frame's x bound; r3 the shade; r4 the DSP's vertices; r5 vertices left; r6 the vertices;
    ! r8 the frame's y bound; r10 z << 16 past which the fog starts; r11 z << 16 | g << 8; r12 x;
    ! r13 y << 16; r14 the clip flags. z in its test: r7 zFirst, r9 zSpan. The viewport at GBR.
    .macro  ROOMS c, r, z
    .align  2
.Lrooms\c\r\z:
1:  mov.l   @r4+, r12
    mov.l   @r4+, r11
    add     #4, r4
    .if \z == 0
    mov     r11, r0
    sub     r7, r0
    cmp/hs  r9, r0
    bt/s    8f
    .endif
    mov     #0, r14
    mov     r12, r13
    shll16  r13
2:  cmp/hi  r2, r12
    bt      5f
    cmp/hi  r8, r13
    bt      6f
    ! on the frame: the window's flags, bottom to left, then 0 for the frame
    mov.l   @(R_BOTTOM, gbr), r0
    cmp/ge  r0, r13
    mov.l   @(R_TOP, gbr), r0
    rotcl   r14
    cmp/gt  r13, r0
    mov.l   @(R_RIGHT, gbr), r0
    rotcl   r14
    cmp/ge  r0, r12
    mov.l   @(R_LEFT, gbr), r0
    rotcl   r14
    cmp/gt  r12, r0
    rotcl   r14
    shll    r14
    .if \r
    ! ripple of what is on the frame: x, y += wibble[(phase + x or y) & 31]; the phase is in
    ! the base, the table being there twice over
    mov.l   @(R_RIPPLE, gbr), r0
    mov     r0, r1
    swap.w  r12, r0
    and     #31, r0
    mov.b   @(r0, r1), r0
    shll16  r0
    add     r0, r12
    swap.w  r13, r0
    and     #31, r0
    mov.b   @(r0, r1), r0
    shll16  r0
    add     r0, r13
    .endif
4:
    .if \c
    ! caustics: shade += caustics[vertex index & 31], within 0..8191
    extu.w  r11, r3
    .ifdef FINE_LIGHT
    shlr2   r3                  ! quarters (eighths) << 8 to a level << 8
    .ifdef FINE_EIGHTHS
    shlr    r3
    .endif
    .endif
    mov.l   @(R_CAUSTICS, gbr), r0
    mov     r0, r1
    mov.l   @(R_COUNT, gbr), r0
    sub     r5, r0
    and     #31, r0
    add     r0, r0
    mov.w   @(r0, r1), r0
    mov.l   .LshadeMax\@, r1
    add     r0, r3
    cmp/hi  r1, r3
    bf      42f
    cmp/pz  r3
    bt/s    42f
    mov     r1, r3
    mov     #0, r3
42: ! fog: shade += z - FOG_MIN, at most 8191
    cmp/hi  r10, r11
    bf      10f
    mov     r11, r0
    shlr16  r0
    mov.w   .LfogMin\@, r1
    sub     r1, r0
    add     r0, r3
    mov.l   .LshadeMax\@, r1
    cmp/gt  r1, r3
    bf      10f
    mov     r1, r3
10: shlr16  r11
    shll16  r11
    .ifdef FINE_LIGHT
    shlr2   r3                  ! a level << 8 to quarters (eighths) << 8
    shlr2   r3
    .ifdef FINE_EIGHTHS
    shlr    r3
    .else
    shlr2   r3
    .endif
    .else
    shlr8   r3
    .endif
    shll8   r3
    or      r3, r11
    .else
    cmp/hi  r10, r11
    bt      9f
10:
    .endif
    ! store x|y, z|g|clip
    swap.w  r12, r12
    xtrct   r12, r13
    mov.l   r13, @r6
    or      r14, r11
    mov.l   r11, @(4, r6)
    dt      r5
    bf/s    1b
    add     #8, r6
    bra     .Ldone
    nop

    .if \z == 0
8:  bsr     .LoddVertex
    nop
    bra     2b
    nop
    .endif

    .if \c == 0
    ! fog: shade + (z - FOG_MIN) >> 8, at most 31
9:  mov     r11, r0
    shlr16  r0
    mov.w   .LfogMin\@, r1
    sub     r1, r0
    .ifdef FINE_LIGHT
    shlr2   r0                  ! in quarters (eighths)
    shlr2   r0
    .ifdef FINE_EIGHTHS
    shlr    r0
    .else
    shlr2   r0
    .endif
    .else
    shlr8   r0
    .endif
    extu.w  r11, r1
    shlr8   r1
    add     r0, r1
    .ifdef FINE_LIGHT
    .ifdef FINE_EIGHTHS
    mov     #-8, r0
    extu.b  r0, r0              ! 31 in eighths
    .else
    mov     #124, r0            ! 31 in quarters
    .endif
    .else
    mov     #31, r0
    .endif
    cmp/gt  r0, r1
    bf      91f
    mov     r0, r1
91: shll8   r1
    shlr16  r11
    shll16  r11
    bra     10b
    or      r1, r11
    .endif

    ! x off the frame
5:  shll2   r14                 ! the plane's flag in its place
    shll2   r14
    shll    r14
    cmp/pz  r12
    bt      51f
    add     #CLIP_FRAME + CLIP_LEFT, r14
    mov.l   .Llo\@, r0
    cmp/ge  r0, r12
    bt      52f
    bra     52f
    mov     r0, r12
51: add     #CLIP_FRAME + CLIP_RIGHT, r14
    mov.l   .Lhi\@, r0
    cmp/gt  r0, r12
    bf      52f
    mov     r0, r12
52: cmp/hi  r8, r13
    bt      61f
    mov.l   @(R_BOTTOM, gbr), r0
    cmp/ge  r0, r13
    bf      53f
    add     #CLIP_BOTTOM, r14
53: mov.l   @(R_TOP, gbr), r0
    cmp/gt  r13, r0
    bf      4b
    bra     4b
    add     #CLIP_TOP, r14

    ! y off the frame, x on it
6:  shll2   r14
    shll2   r14
    shll    r14
    add     #CLIP_FRAME, r14
    mov.l   @(R_LEFT, gbr), r0
    cmp/gt  r12, r0
    bf      60f
    add     #CLIP_LEFT, r14
60: mov.l   @(R_RIGHT, gbr), r0
    cmp/ge  r0, r12
    bf      61f
    add     #CLIP_RIGHT, r14
61: cmp/pz  r13
    bt      62f
    add     #CLIP_TOP, r14
    mov.l   .Llo\@, r0
    cmp/ge  r0, r13
    bt      4b
    bra     4b
    mov     r0, r13
62: add     #CLIP_BOTTOM, r14
    mov.l   .Lhi\@, r0
    cmp/gt  r0, r13
    bf      4b
    bra     4b
    mov     r0, r13

    .align 2
.LfogMin\@: .word   FOG_MIN
    .align 2
    .if \c
.LshadeMax\@: .long  8191
    .endif
.Llo\@:     .long   -1024 << 16
.Lhi\@:     .long   (1024 << 16) - 1
    .endm

    .global _roomProjectAsm
_roomProjectAsm:
    tst     r5, r5
    bf      1f
    rts
    nop
1:  mov.l   r8, @-r15
    mov.l   r9, @-r15
    mov.l   r10, @-r15
    mov.l   r11, @-r15
    mov.l   r12, @-r15
    mov.l   r13, @-r15
    mov.l   r14, @-r15
    sts.l   pr, @-r15
    stc.l   gbr, @-r15
    ldc     r7, gbr
    mov.l   .LfrX, r2
    mov.l   .LfrY, r8
    mov.l   .LfogBound, r10
    mov.l   @(R_ZFIRST, gbr), r0
    mov     r0, r7
    mov.l   @(R_ZSPAN, gbr), r0
    mov     r0, r9
    ! the loop: caustics, ripple, z tested or not
    mov     #0, r1
    mov.l   @(R_CAUSTICS, gbr), r0
    tst     r0, r0
    bt      2f
    add     #4, r1
2:  mov.l   @(R_WIBBLE, gbr), r0
    tst     r0, r0
    bt      3f
    bra     4f                  ! with a ripple z is always tested
    add     #8, r1
3:  mov.l   @(R_SAFE, gbr), r0
    and     #SAFE_XY + SAFE_Z, r0
    cmp/eq  #SAFE_XY + SAFE_Z, r0
    bf      4f
    add     #16, r1
4:  mova    .Lloops, r0
    mov.l   @(r0, r1), r1
    jmp     @r1
    nop

    .align 2
.LfrX:      .long   (353 << 16) - 1
.LfrY:      .long   (225 << 16) - 1
.LfogBound: .long   (FOG_MIN << 16) | 0xFFFF
.Lloops:
    .long   .Lrooms000, .Lrooms100, .Lrooms010, .Lrooms110, .Lrooms001, .Lrooms101

    ROOMS   0, 0, 0
    ROOMS   1, 0, 0
    ROOMS   0, 1, 0
    ROOMS   1, 1, 0
    ROOMS   0, 0, 1
    ROOMS   1, 0, 1

.Ldone:
    ldc.l   @r15+, gbr
    lds.l   @r15+, pr
    mov.l   @r15+, r14
    mov.l   @r15+, r13
    mov.l   @r15+, r12
    mov.l   @r15+, r11
    mov.l   @r15+, r10
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

    ! An odd vertex: x y z from the DSP's 16 bits of each, the room's bases placing them, or where those
    ! can't (a room too wide) from the room's data, as the DSP made them; then .Lodd. Back with x at the
    ! loop's scale in r12, y << 16 with the edge in r13, r11 z << 16 | g << 8 (z as .Lodd leaves it),
    ! r14 the plane's flag; r0, r1, r3.
.LoddVertex:
    sts.l   pr, @-r15
    mov.l   @(R_SAFE, gbr), r0
    tst     #SAFE_VIEW, r0
    bt      .Lrecompute
    mov     r4, r0
    add     #-4, r0
    mov.l   @r0, r3             ! x << 16 | y
    mov.l   @(R_XBASE, gbr), r0
    mov     r3, r12
    shlr16  r12
    sub     r0, r12
    extu.w  r12, r12
    add     r0, r12
    shll8   r12
    mov.l   @(R_YBASE, gbr), r0
    sub     r0, r3
    extu.w  r3, r13
    add     r0, r13
    shll8   r13
    mov.l   @(R_ZBASE, gbr), r0
    mov     r11, r1
    shlr16  r1
    sub     r0, r1
    extu.w  r1, r1
    add     r0, r1
    extu.w  r11, r3             ! g << 8, kept
    mov     r1, r11
    shll8   r11
.LoddCommon:
    bsr     .Lodd
    mov     #0, r14
    mov.l   .LedgeX, r0
    add     r0, r12
    sts     macl, r13
    mov.l   .LedgeY, r1
    add     r1, r13
    shll16  r11
    or      r3, r11
    lds.l   @r15+, pr
    rts
    nop

    ! the rows' sums from the vertex's bytes and the room's matrix: t + 4 (m . bytes), to 32 bits
.Lrecompute:
    mov     r5, r1
    shll2   r1
    mov.l   @(R_POINTS_END, gbr), r0
    sub     r1, r0
    mov.l   @r0, r3             ! x y z g
    mov.l   @(R_ROOM, gbr), r0
    mov     r0, r1
    add     #ROOM_M, r1
    mov     r3, r12
    shlr16  r12
    shlr8   r12
    mov     r3, r13
    shlr16  r13
    extu.b  r13, r13
    mov     r3, r11
    shlr8   r11
    extu.b  r11, r11
    extu.b  r3, r3
    shll8   r3                  ! g << 8, kept
    .rept   3
    mov.w   @r1+, r0
    muls.w  r0, r12
    sts     macl, r14
    mov.w   @r1+, r0
    muls.w  r0, r13
    sts     macl, r0
    add     r0, r14
    mov.w   @r1+, r0
    muls.w  r0, r11
    sts     macl, r0
    add     r0, r14
    shll2   r14
    mov.l   r14, @-r15
    .endr
    add     #2, r1              ! the translation, after the matrix
    mov.l   @r15+, r11
    mov.l   @(8, r1), r0
    add     r0, r11
    mov.l   @r15+, r13
    mov.l   @(4, r1), r0
    add     r0, r13
    mov.l   @r15+, r12
    mov.l   @r1, r0
    bra     .LoddCommon
    add     r0, r12

    .align 2
.LedgeX:    .long   176 << 16
.LedgeY:    .long   112 << 16

    ! x, y (r12, r13) times zMax (r0) / z (r11), the divider's 64 / 32 at
    ! r1 (DVSR set): projected at the far plane, they land where the vertex
    ! does; r14
    .macro  FAR_SCALE
    dmuls.l r0, r12
    sts     mach, r14
    mov.l   r14, @(16, r1)      ! DVDNTH
    sts     macl, r14
    mov.l   r14, @(20, r1)      ! DVDNTL: divides
    mov.l   @(20, r1), r12
    dmuls.l r0, r13
    sts     mach, r14
    mov.l   r14, @(16, r1)
    sts     macl, r14
    mov.l   r14, @(20, r1)
    mov.l   @(20, r1), r13
    .endm

    ! x, y (r12, r13) within what >> 8 holds in 16 bits; r0, r1
    .macro  XY_BOUND
    mov.l   .LxyMax, r1
    neg     r1, r0
    cmp/gt  r1, r12
    bf      91f
    mov     r1, r12
91: cmp/ge  r0, r12
    bt      92f
    mov     r0, r12
92: cmp/gt  r1, r13
    bf      93f
    mov     r1, r13
93: cmp/ge  r0, r13
    bt      94f
    mov     r0, r13
94:
    .endm

    ! The vertex whichever way it is: x, y, z (r12, r13, r11) -> x at the loop's scale, without the
    ! edge, in r12, y at its scale in MACL, z >> 8 in r11, r14 the plane's flag; r0, r1
.Lodd:
    mov.l   @(R_SAFE, gbr), r0
    tst     #SAFE_XY, r0
    bt      .LoddAll
    mov.l   .LzNearFast, r0
    cmp/gt  r0, r11
    bf      .LoddAll
    mov.l   @(R_ZEXACT, gbr), r0
    cmp/gt  r0, r11
    bt      .LoddAll
.LnearFast:
    mov.l   @(R_NEAR, gbr), r0
    mov     r0, r1
    shlr8   r11
    mov     r11, r0
    add     r0, r0
    mov.w   @(r0, r1), r1
    shll2   r1
    shll2   r1
    shlr8   r12
    shlr8   r13
    muls.w  r1, r12
    sts     macl, r12
    rts
    muls.w  r1, r13
.LoddAll:
    mov.l   @(R_ZMAX, gbr), r0
    cmp/ge  r0, r11
    bt      .Lfar
    mov.l   @(R_ZTABLE, gbr), r0
    cmp/gt  r0, r11
    bf      1f
    ! a room with x, y perhaps past what >> 8 holds, z where the loop's table goes
    XY_BOUND
    shlr8   r11
    shlr8   r12
    mov.l   @(R_SCALED, gbr), r0
    mov     r0, r1
    mov     r11, r0
    shlr2   r0
    shlr2   r0
    add     r0, r0
    mov.w   @(r0, r1), r1
    shlr8   r13
    muls.w  r1, r12
    sts     macl, r12
    rts
    muls.w  r1, r13
1:  mov.l   .LzNearFast, r0
    cmp/gt  r0, r11
    bf      2f
    mov.l   @(R_ZEXACT, gbr), r0
    cmp/gt  r0, r11
    bt      3f
    XY_BOUND
    bra     .LnearFast
    nop
2:  mov.l   @(R_ZMIN, gbr), r0
    cmp/gt  r0, r11
    bt      3f
    mov     r0, r11             ! behind the near plane
    bra     3f
    mov     #1, r14

    ! past the far plane: x and y by 0x1000000 / z to the nearest 256 of z, which lands them
    ! within a pixel or so where they lie; z at it. Only fills want them.
.Lfar:
    .ifdef RENDER_LAB
    mov.l   @(R_FAR_TABLE, gbr), r0
    tst     r0, r0
    bt      .LfarExact
    .endif
    mov.l   @(R_SAFE, gbr), r0
    tst     #SAFE_XY, r0
    bf      1f
    XY_BOUND
1:  mov.l   @(R_FAR_TABLE, gbr), r0
    mov     r0, r1
    swap.w  r11, r0
    extu.w  r0, r0
    mov.w   .LfarLast, r14
    cmp/hi  r14, r0
    bf      2f
    mov     r14, r0
2:  add     r0, r0
    mov.w   @(r0, r1), r1
    mov.l   @(R_ZMAX, gbr), r0
    mov     r0, r11
    shlr8   r11
    mov     #1, r14
    shlr8   r12
    shlr8   r13
    muls.w  r1, r12
    sts     macl, r12
    rts
    muls.w  r1, r13

    .ifdef RENDER_LAB
    ! ... or exactly, or as the original had them: as the lab's captures did
.LfarExact:
    mov.l   @(R_FAR_SCALED, gbr), r0
    tst     r0, r0
    bt      2f
    mov     #-1, r1
    shll8   r1                  ! the divider at 0xFFFFFF00
    mov.l   r11, @r1            ! DVSR: z
    mov.l   @(R_ZMAX, gbr), r0
    FAR_SCALE
2:  mov.l   @(R_ZMAX, gbr), r0
    mov     r0, r11
    mov     #1, r14
    .endif
    ! x, y to 16-bit view coordinates: within the bound, >> 8
3:  mov.l   @(R_SAFE, gbr), r0
    tst     #SAFE_XY, r0
    bf      7f
    XY_BOUND
7:  shlr8   r12
    shlr8   r13
    ! d: by the table, or exact up close
    mov.l   @(R_ZEXACT, gbr), r0
    cmp/gt  r0, r11
    shlr8   r11
    bt      8f
    mov.l   @(R_NEAR, gbr), r0
    mov     r0, r1
    mov     r11, r0
    add     r0, r0
    bra     9f
    mov.w   @(r0, r1), r1
8:  mov.l   @(R_DIV, gbr), r0
    mov     r0, r1
    mov     r11, r0
    shlr2   r0
    shlr2   r0
    add     r0, r0
    mov.w   @(r0, r1), r1
9:  muls.w  r1, r12
    sts     macl, r12
    muls.w  r1, r13
    sts     macl, r13
    ! screen x, y = (coordinate * d) >> 12, within what's projected: to the loop's scale
    mov.l   .LpMax, r1
    neg     r1, r0
    cmp/gt  r1, r12
    bf      10f
    mov     r1, r12
10: cmp/ge  r0, r12
    bt      11f
    mov     r0, r12
11: cmp/gt  r1, r13
    bf      12f
    mov     r1, r13
12: cmp/ge  r0, r13
    bt      13f
    mov     r0, r13
13: shll2   r12
    shll2   r12
    shll2   r13
    shll2   r13
    rts
    lds     r13, macl

    .align 2
.LzNearFast: .long  (513 << 8) - 1   ! past this d << 4 fits a word
.LxyMax:    .long   0x007FFF00  ! view x, y whose >> 8 fits in 16 bits
.LpMax:     .long   0x007FF000  ! projected 2047 << 12
.LfarLast:  .word   VERTICES_FAR_LAST
    .align  2

