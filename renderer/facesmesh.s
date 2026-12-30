! Stage 3 the new way (faces.h): a mesh's faces straight to VDP1 commands.
!
! void facesMeshAsm(const FaceSet* set, const Vertex* vertices, uint32 mode, CommandList* list)
!
! Each face facing the camera and not culled has its command and gouraud
! table written at once into the list, chained into its depth bucket: its
! link is the bucket's last command added (heads), the first added recorded
! for the join (tails). A face the far plane cuts or lies wholly past is
! filled transparent behind everything instead, over its corners' box on
! the frame (.Lvoid), as rooms' are: what it would have covered shows no old
! frame. A draw under water (MESH_WATER) takes the loops built with its
! shading. labfaces.inc facesMeshC does the same in C.
!
! FaceSet: uint16 quads, triangles (with SET_GROUP: one of several of the mesh), cards, back; then the quads (the last
! 'cards' of them cards), then the triangles. FaceQuad: uint16 corners[4],
! byte offsets from the vertices given (frame.cpp frameMesh takes back off);
! uint16 material, half. FaceTriangle: uint16 corners[3], flags (TRI_*); uint16
! material, spare.
! Vertex: int16 x, y; int16 z; uint8 g, clip.
! Material: uint32 w0 (control | jump << 16), w1, w2, flags (MAT_SHADEABLE 1).
! CommandList: +0 cmd, +4 end, +8 grd, +12 link, +16 grdLink, +20 heads,
! +24 tails, +28 materials, +32 shadeGouraud (a vertex's shade 0 .. 127 to its entry), +36 shade (ShadeCache, or 0),
! +40 shadeLevel.
! ShadeCache: +0 frame, +4 copies (vram / 8), +8 vram, +12 miss(cache, key,
! slot), +16 keys[256], +1040 frames[256].
!
! Through a face: r1, r2, r3, r7 its corners A B C D; r4 the face; r8 the
! vertices; r9 its command, r10 its gouraud table, r11 its link, r12 its
! last word; r13 the list; r14 its material. The stack: +0 the quads' or
! triangles' end (or a run of quads left out's first), +4 the mode (MESH_*),
! +8 the triangles, +12 a triangle's flags, +16 a parallelogram's fourth
! corner for its fill (a Vertex), +24 the first card, +28 the run left out's
! end (0: none, or past it), +32 the quads' end past it, +36 how far the list's heads and tails are moved for the set (with SET_MOVED). mode's high half: a
! run of quads left out, its first << 8 | its count (a tree's plane, frame.cpp
! frameMeshNearCut), 0 for none. A card is never left for its winding: one under half a
! pixel wide has its corners on its line, a quad of no area that VDP1 still
! draws as the line.

    .include "renderer/resfix.inc"

    .equ    CLIP_FRAME,     0x01
    .equ    CLIP_LEFT,      0x02
    .equ    CLIP_RIGHT,     0x04
    .equ    CLIP_TOP,       0x08
    .equ    CLIP_BOTTOM,    0x10
    .equ    CLIP_DISCARD,   0x3E
    .equ    CLIP_EDGES,     0x1E    ! beyond a frame edge
    .equ    CLIP_PLANE,     0x20
    .equ    VIEW_NEAR,      64      ! a corner's z behind the near plane
    .equ    FAR_BUCKET,     1280    ! faces.cpp's: behind everything
    .equ    VOIDS_NONE,     2       ! faces.h FaceVoidWay
    .equ    MAT_SHADEABLE,  1
    .ifdef HUE_ROWS
    .equ    MAT_HUE,        2
    .equ    MAT_HUE_WET,    4
    .equ    WATER_BYTES,    206       ! WATER_SHADE's bytes as it was, up to its table
    .set    WATER_STUB, 0
    .endif
    .equ    MESH_INSIDE,    1
    .equ    MESH_WATER,     2
    .equ    TRI_PARALLELOGRAM, 1
    .equ    TRI_V0_AT_D,    2
    .equ    TRI_SWAP,       4
    .equ    SET_BACK,       6       ! a SET_MOVED set's: its bytes of heads and tails on from the set before
    .equ    SET_MOVED_HIGH, 0x40    ! faces.h SET_MOVED and SET_MORE, in the triangles' high byte
    .equ    SET_MORE_HIGH,  0x20

! acc (r14) op= how far vertex v lies off the frame; r0, r6 (flush.s OFF)
    .macro  OFF v, op, inv
    mov.l   @\v, r6
    mov     r6, r0
    shlr16  r0
    exts.w  r0, r0              ! x
    cmp/pz  r0
    bt      1f
    bra     2f
    \inv    r0, r14             ! left of the frame by -x
1:  mov     r0, r6
    mov     #88, r0
    shll2   r0                  ! FRAME_WIDTH
    cmp/gt  r0, r6
    bf      2f
    sub     r0, r6
    \op     r6, r14             ! right of it
2:  mov.l   @\v, r6
    exts.w  r6, r6              ! y
    cmp/pz  r6
    bt      3f
    bra     4f
    \inv    r6, r14
3:
    RES     RES_QUARTER8
    mov     #56, r0
    shll2   r0                  ! FRAME_HEIGHT
    cmp/gt  r0, r6
    bf      4f
    sub     r0, r6
    \op     r6, r14
4:
    .endm

! r within VDP1_COORD_MIN .. VDP1_COORD_MAX; r0
    .macro  CLAMP r
    mov     #4, r0
    shll8   r0
    add     #-1, r0             ! 1023
    cmp/gt  r0, \r
    bf      1f
    mov     r0, \r
1:  not     r0, r0              ! -1024
    cmp/ge  r0, \r
    bt      2f
    mov     r0, \r
2:
    .endm

! the corners from the offsets in r1 (A, B) and r7 (C, D, or C and a
! triangle's flags, then D = C)
    .macro  CORNERS triangle
    extu.w  r1, r2
    shlr16  r1
    add     r8, r1
    add     r8, r2
    mov     r7, r3
    shlr16  r3
    add     r8, r3
    .if \triangle
    extu.w  r7, r0
    mov.l   r0, @(12, r15)      ! the flags
    mov     r3, r7
    .else
    extu.w  r7, r7
    add     r8, r7
    .endif
    .endm

! A (r1), B (r2), C (r3) wind the wrong way on the frame: to 'skip'; r0, r5,
! r6, r14
    .macro  BACKFACE skip
    mov.w   @r1, r6             ! ax
    mov.w   @r2, r14
    mov.w   @r3, r5
    sub     r6, r14             ! bx - ax
    sub     r6, r5              ! cx - ax
    mov.l   @r1, r6             ! ay, in its low word: multiplies read no more
    mov.l   @r3, r0
    sub     r6, r0              ! cy - ay
    muls.w  r14, r0
    mov.l   @r2, r14
    sub     r6, r14             ! by - ay
    sts     macl, r6
    muls.w  r5, r14
    sts     macl, r0
    cmp/gt  r0, r6
    bf      \skip
    .endm

! unless inside: culled wholly beyond a frame edge, to 'skip'; with a corner
! past a plane, to 'void'; r5's low byte the corners' clip flags ored (0
! inside): each corner's last longword (z, shade, clip flags) anded and ored,
! loaded ahead of its use; r0, r6, r14
    .macro  CULL skip, void
    mov.l   @(4, r15), r0
    tst     #MESH_INSIDE, r0
    bf/s    1f
    mov     #0, r5
    mov.l   @(4, r1), r6
    mov.l   @(4, r2), r0
    mov     r6, r5
    and     r0, r6
    or      r0, r5
    mov.l   @(4, r3), r0
    mov.l   @(4, r7), r14
    and     r0, r6
    or      r0, r5
    and     r14, r6
    or      r14, r5
    mov     r6, r0
    tst     #CLIP_EDGES, r0
    bf      \skip
    mov     r5, r0
    tst     #CLIP_PLANE, r0
    bt      1f
    bra     \void
    nop
1:
    .endm

! a quad further off the frame on its AD side is drawn as B A D C, mirrored:
! r5 from the clip flags ored to what the control word is xored with; r0
    .macro  MIRROR
    mov     r5, r0
    tst     #CLIP_FRAME, r0
    bt/s    1f
    mov     #0, r5
    bsr     .Lmirror
    nop
1:
    .endm

! r6 = the bucket of the middle of A and C, doubled, by its distance about
! (faces.h facesFan), and the command's last word: its gouraud table; r0, r14
    .macro  DEPTH at
    .ifdef DEPTH_STUDY
    mov     #68, r0
    mov.l   @(r0, r13), r0      ! CommandList.study: a command at a has its corners' depths at this + (a >> 1)
    mov     r9, r14
    shlr    r14
    add     r0, r14
    mov.l   @(4, r1), r0
    mov.l   r0, @r14
    mov.l   @(4, r2), r0
    mov.l   r0, @(4, r14)
    mov.l   @(4, r3), r0
    mov.l   r0, @(8, r14)
    mov.l   @(4, r7), r0
    mov.l   r0, @(12, r14)
    .endif
    mov.w   @r1, r6
    mov.w   @r3, r14
    mov.w   .LfanCentre\at, r0
    add     r14, r6
    add     r0, r6
    mov.w   @(4, r1), r0
    muls.w  r6, r6
    mov     r0, r14
    mov.w   @(4, r3), r0
    sts     macl, r6
    add     r0, r14
    mov.w   .LfanRate\at, r0
    shlr8   r6
    add     r0, r6
    mulu.w  r14, r6
    mov.l   r12, @(28, r9)      ! w7
    mov.w   .LfanLimit\at, r0
    sts     macl, r6
    shlr16  r6
    cmp/hi  r0, r6
    bf/s    1f
    add     r6, r6
    bsr     .LfanDepth          ! a long face close by, out of the sum's reach
    mov     r14, r6
1:
    .endm

! the command's first word, the material's control word xored with r5,
! linked to the last in bucket r6 (doubled), and the bucket's last made this;
! r14 the material, its index at r4 + 8; then w1 and w2; r0,
! r5, r6
    .macro  LINK
    mov.w   @(8, r4), r0
    extu.w  r0, r0
    shll2   r0
    shll2   r0
    mov.l   @(28, r13), r14
    add     r0, r14             ! the material
    mov.l   @r14, r0
    xor     r0, r5              ! w0: control, perhaps mirrored
    mov.l   @(20, r13), r0
    add     r6, r0              ! the bucket's head
    mov.w   @r0, r0
    extu.w  r0, r0
    tst     r0, r0
    or      r0, r5
    mov.l   r5, @r9             ! w0
    mov.l   @(20, r13), r5
    add     r6, r5
    bf/s    2f
    mov.w   r11, @r5            ! this the bucket's last
    mov.l   @(24, r13), r5
    add     r6, r5
    mov.w   r11, @r5            ! and its first
2:  mov.l   @(4, r14), r0
    mov.l   r0, @(4, r9)        ! w1
    mov.l   @(8, r14), r0
    mov.l   r0, @(8, r9)        ! w2
    .endm

! the corners A B C D to the command; r0
    .macro  QUAD_CORNERS
    mov.l   @r1, r0
    mov.l   r0, @(12, r9)
    mov.l   @r2, r0
    mov.l   r0, @(16, r9)
    mov.l   @r3, r0
    mov.l   r0, @(20, r9)
    mov.l   @r7, r0
    mov.l   r0, @(24, r9)
    .endm

! the gouraud table of corners r1, r2, r3, r7, or a shaded copy of the
! colour table for one shade at all four; r0, r5, r6
    .macro  SHADE
prof_shade_s\@:                 ! the profile's parts (tools/profile_regions.py)
    mov.l   @(32, r13), r6      ! shadeGouraud
    mov.b   @(6, r1), r0
    extu.b  r0, r0
    add     r0, r0
    mov.w   @(r0, r6), r1
    mov.b   @(6, r2), r0
    extu.b  r0, r0
    add     r0, r0
    mov.w   @(r0, r6), r2
    mov.b   @(6, r3), r0
    extu.b  r0, r0
    add     r0, r0
    mov.w   @(r0, r6), r3
    mov.b   @(6, r7), r0
    extu.b  r0, r0
    add     r0, r0
    mov.w   @(r0, r6), r7
    mov     r1, r0
    or      r2, r0
    or      r3, r0
    or      r7, r0
    cmp/pz  r0
    bt      5f
    .ifdef HUE_ROWS
    bsr     .LdeepOrHue         ! past gouraud's 16 steps (SHADE_DEEP)
    .else
    bsr     .Ldeep              ! past gouraud's 16 steps (SHADE_DEEP)
    .endif
    nop
    bra     4f
    nop
5:  cmp/eq  r1, r2
    bf      3f
    cmp/eq  r1, r3
    bf      3f
    cmp/eq  r1, r7
    bf      3f
    mov.l   @(12, r14), r0
    tst     #MAT_SHADEABLE, r0
    bt      3f
    bsr     .LshadedCopy
    nop
    tst     r0, r0
    bf      4f                  ! drawn through the copy, no gouraud
    mov     r1, r2              ! (one shade, which the call kept in r1)
    mov     r1, r3
    mov     r1, r7
3:  shll16  r1
    or      r2, r1
    mov.l   r1, @r10
    shll16  r3
    or      r7, r3
    mov.l   r3, @(4, r10)
4:
prof_shade_e\@:
    .endm

! corner v's gouraud colour under water in place (render.cpp waterGouraud):
! its shade's level (its quarter levels' whole), red losing 2 for every 1024
    .ifdef HUE_ROWS
! beyond the first 1024 of depth; r6 shadeLevel, r14 1024; then to 'out', if given; r0, r5
    .macro  WATER v, grey, out
    mov.b   @(6, \v), r0
    extu.b  r0, r0
    shlr2   r0
    mov.b   @(r0, r6), r5       ! the level
    mov.w   @(4, \v), r0
    sub     r14, r0             ! z - 1024
    cmp/pl  r0
    bf/s    1f
    mov     r5, \v              ! red
    shlr8   r0
    shlr2   r0
    add     r0, r0
    sub     r0, \v
    cmp/pz  \v
    bt      1f
    mov     #0, \v
1:  mov.w   \grey, r0           ! 1056
    mulu.w  r0, r5
    sts     macl, r0
    .ifnb \out
    bra     \out
    .endif
    or      r0, \v              ! level << 10 | level << 5 | red
    .endm
    .else
! beyond the first 1024 of depth; r6 shadeLevel, r14 1024; r0, r5
    .macro  WATER v
    mov.b   @(6, \v), r0
    extu.b  r0, r0
    shlr2   r0
    mov.b   @(r0, r6), r5       ! the level
    mov.w   @(4, \v), r0
    sub     r14, r0             ! z - 1024
    cmp/pl  r0
    bf/s    1f
    mov     r5, \v              ! red
    shlr8   r0
    shlr2   r0
    add     r0, r0
    sub     r0, \v
    cmp/pz  \v
    bt      1f
    mov     #0, \v
1:  mov     r5, r0
    shll2   r0
    shll2   r0
    shll    r0
    or      r5, r0
    shll2   r0
    shll2   r0
    shll    r0
    or      r0, \v              ! level << 10 | level << 5 | red
    .endm
    .endif

! the gouraud table of corners r1, r2, r3, r7 under water; r0, r5, r6, r14
    .macro  WATER_SHADE
    .ifdef HUE_ROWS
8:  mov.l   @(40, r13), r6      ! shadeLevel
    tst     r6, r6
    bt      5f                  ! a level on hue rows
    mov     #4, r14
    shll8   r14                 ! 1024
    WATER   r1, 2f
    WATER   r2, 2f
    WATER   r3, 2f
    WATER   r7, 2f, 3f
5:  mov.l   9f, r0
    jsr     @r0
    nop
    bra     3f
    nop
    .if WATER_STUB == 0
    .set    WATER_STUB, 1
    ! .Ldeep, from the loops: a level on hue rows gives every shade HUE_MARK, to come here (saturn/render.cpp
    ! hueMarks), and then its faces go to .LhueFace
.LdeepOrHue:
    mov     #-64, r0
    shll8   r0                  ! HUE_MARK
    cmp/hs  r0, r1
    bt      7f
    bra     .Ldeep
    nop
7:  bra     .LhueAway
    nop
    .elseif WATER_STUB == 1
    .set    WATER_STUB, 2
.LhueAway:
    mov.l   6f, r0
    jmp     @r0
    nop
    .align 2
6:  .long   .LhueFace
    .endif
2:  .short  1056
    .align 2
9:  .long   .LwaterObject
    .space  WATER_BYTES - (. - 8b)      ! (what follows stays where it was in the cache)
3:  shll16  r1
    .else
    mov.l   @(40, r13), r6      ! shadeLevel
    mov     #4, r14
    shll8   r14                 ! 1024
    WATER   r1
    WATER   r2
    WATER   r3
    WATER   r7
    shll16  r1
    .endif
    or      r2, r1
    mov.l   r1, @r10
    shll16  r3
    or      r7, r3
    mov.l   r3, @(4, r10)
    .endm

! the shading: under water or not
    .macro  SHADING water
    .if \water
    WATER_SHADE
    .else
    SHADE
    .endif
    .endm

! on to the next command: T set when the list is full; r0
    .macro  NEXT
    add     #32, r9
    add     #8, r10
    add     #4, r11
    mov     #1, r0
    shll16  r0
    add     r0, r12
    mov.l   @(4, r13), r0
    cmp/eq  r0, r9
    .endm

    .text
    .align 2
    .global _facesMeshAsm
_facesMeshAsm:
    mov.l   r8, @-r15
    mov.l   r9, @-r15
    mov.l   r10, @-r15
    mov.l   r11, @-r15
    mov.l   r12, @-r15
    mov.l   r13, @-r15
    mov.l   r14, @-r15
    sts.l   pr, @-r15
    add     #-40, r15
    extu.w  r6, r0
    mov.l   r0, @(4, r15)       ! mode
    mov     r5, r8
    mov     r7, r13
    mov.l   @r13, r9
    mov.l   @(8, r13), r10
    mov.l   @(12, r13), r11
    mov.l   @(16, r13), r12
    mov.l   @(4, r13), r0
    cmp/eq  r0, r9
    bf      1f
    bra     .Ldone              ! no room left
    nop
1:
.LmeshSet:
    mov.w   @(2, r4), r0
    mov.l   r0, @(8, r15)       ! the triangles, under 0 with SET_GROUP
    mov.w   @(4, r4), r0
    mov     r0, r2
    add     r2, r2
    add     r0, r2
    shll2   r2                  ! the cards' bytes
    mov.w   @r4, r0
    extu.w  r0, r0
    add     #8, r4              ! the first quad
    mov     r0, r1
    add     r1, r1
    add     r0, r1
    shll2   r1                  ! the quads' bytes
    add     r4, r1
    mov.l   r1, @r15            ! their end
    sub     r2, r1
    mov.l   r1, @(24, r15)      ! the first card
    ! a run of quads left out (mode's high half: its first << 8 | its count; a tree's plane): the quads stop at it,
    ! then go on past it (.LquadsDone)
    mov     r6, r0
    shlr16  r0
    tst     r0, r0
    bt/s    2f
    mov     #0, r2
    mov     r0, r1
    shlr8   r1                  ! its first
    mov     r1, r2
    add     r2, r2
    add     r1, r2
    shll2   r2
    add     r4, r2              ! where it begins
    extu.b  r0, r0              ! its count
    mov     r0, r1
    add     r1, r1
    add     r0, r1
    shll2   r1
    add     r2, r1              ! where it ends
    mov.l   @r15, r0
    mov.l   r0, @(32, r15)      ! the quads' end, past it
    mov.l   r2, @r15            ! stop at it
    mov     r1, r2
2:  mov.l   r2, @(28, r15)      ! its end, or 0: none
    mov.l   @(4, r15), r0
    tst     #MESH_WATER, r0
    bt      .LquadTest
    bra     .LquadTestWater
    nop

! the quads, then the triangles, shaded under water or not; labels end in
! sfx
    .macro  FACES sfx, water
    .align 2
.LquadBack\sfx:                 ! wound away: left, unless a card (one too thin to have a side, its corners on its line)
    mov.l   @(24, r15), r0
    cmp/hs  r0, r4
    bf      .LquadNext\sfx
    bra     .LQuadCull\sfx
    nop
    nop
    nop                         ! the loops placed as measured fastest (Mednafen, the ledge: 1%)
.LquadNext\sfx:
    add     #12, r4
.LquadTest\sfx:
    mov.l   @r15, r0
    cmp/eq  r0, r4
    bf      .Lquad\sfx
    bra     .LquadsDone\sfx
    nop
.Lquad\sfx:
    mov.l   @r4, r1
    mov.l   @(4, r4), r7
    CORNERS 0
.LQuadBack\sfx:
    BACKFACE .LquadBack\sfx
.LQuadCull\sfx:
    CULL    .LquadNext\sfx, .LquadVoid\sfx
.LQuadMirror\sfx:
    MIRROR
.LQuadDepth\sfx:
    DEPTH   Q\sfx
.LQuadLink\sfx:
    LINK
.LQuadCorners\sfx:
    QUAD_CORNERS
.LQuadShade\sfx:
    SHADING \water
.LQuadNext\sfx:
    NEXT
    bt      .LfullQuads\sfx
    bra     .LquadNext\sfx
    nop
.LfullQuads\sfx:
    bra     .LsetFull
    nop
.LfanLimitQ\sfx:
    .short  1360                ! faces.h OT_FAN_LIMIT
.LfanCentreQ\sfx:
    .short  -352                ! ... -OT_CENTRE
.LfanRateQ\sfx:
    .short  1680                ! ... OT_FAN
    .short  0

.LquadsDone\sfx:
    mov.l   @(28, r15), r0
    tst     r0, r0
    bt      1f
    mov     r0, r4              ! on past the run left out
    mov.l   @(32, r15), r0
    mov.l   r0, @r15            ! to the quads' end
    mov     #0, r0
    bra     .LquadTest\sfx
    mov.l   r0, @(28, r15)
1:  mov.b   @(11, r15), r0      ! up to 127 (tools/facepack.py)
    mov     r0, r1
    add     r1, r1
    add     r0, r1
    shll2   r1                  ! the triangles' bytes
    add     r4, r1
    mov.l   r1, @r15            ! their end
    bra     .LtriTest\sfx
    nop

.LtriNext\sfx:
    add     #12, r4
.LtriTest\sfx:
    mov.l   @r15, r0
    cmp/eq  r0, r4
    bf      .Ltri\sfx
    bra     .LsetDone
    mov.l   @(8, r15), r0
.Ltri\sfx:
    mov.l   @r4, r1
    mov.l   @(4, r4), r7
    CORNERS 1
.LTriBack\sfx:
    BACKFACE .LtriNext\sfx
.LTriCull\sfx:
    CULL    .LtriNext\sfx, .LtriVoid\sfx
    mov.l   @(12, r15), r0
    tst     #TRI_PARALLELOGRAM, r0
    bt      1f
    bra     .Lparallelogram\sfx
    nop
1:  ! a quad A B C C
    MIRROR
.LTriDepth\sfx:
    DEPTH   T\sfx
.LTriLink\sfx:
    LINK
.LTriCorners\sfx:
    QUAD_CORNERS
.LTriShade\sfx:
    SHADING \water
.LTriNext\sfx:
    NEXT
    bt      .LfullTris\sfx
    bra     .LtriNext\sfx
    nop
.LfullTris\sfx:
    bra     .LsetFull
    nop
.LfanLimitT\sfx:
    .short  1360                ! faces.h OT_FAN_LIMIT
.LfanCentreT\sfx:
    .short  -352                ! ... -OT_CENTRE
.LfanRateT\sfx:
    .short  1680                ! ... OT_FAN
    .short  0

    ! v0 (r1), x (r2), y (r3): the parallelogram v0, x, x + y - v0, y, its v0
    ! at corner A or D
.Lparallelogram\sfx:
    tst     #TRI_SWAP, r0
    bt      1f
    mov     r2, r6
    mov     r3, r2
    mov     r6, r3              ! x, y = v2, v1
1:  mov     r3, r7
    mov     #0, r5
.LParaDepth\sfx:
    DEPTH   P\sfx                       ! v0 + x + y + y
    .ifdef DEPTH_STUDY
    ! its record's fourth corner marked, by a shade no corner has: 0xE0, with TRI_V0_AT_D if so (tools/depthstudy.py
    ! faces_of): the record is v0, x, y, y, not the command's corners
    mov     #68, r0
    mov.l   @(r0, r13), r0
    mov     r9, r14
    shlr    r14
    add     r0, r14
    mov.l   @(12, r15), r0
    and     #TRI_V0_AT_D, r0
    or      #0xE0, r0
    mov.b   r0, @(14, r14)
    .endif
.LParaLink\sfx:
    LINK
.LParaCorner\sfx:
    ! the fourth corner, within VDP1's coordinates
    mov.w   @r2, r5
    mov.w   @r3, r0
    add     r0, r5
    mov.w   @r1, r0
    sub     r0, r5
    CLAMP   r5
    mov.l   @r2, r0
    exts.w  r0, r6
    mov.l   @r3, r0
    exts.w  r0, r0
    add     r0, r6
    mov.l   @r1, r0
    exts.w  r0, r0
    sub     r0, r6
    CLAMP   r6
    shll16  r5
    extu.w  r6, r6
    or      r6, r5              ! x + y - v0
    mov.l   @(12, r15), r0
    tst     #TRI_V0_AT_D, r0
    bt      .LparaA\sfx
    ! v0 at D: x, p, y, v0, shaded x, x, y, v0
    mov.l   @r2, r0
    mov.l   r0, @(12, r9)
    mov.l   r5, @(16, r9)
    mov.l   @r3, r0
    mov.l   r0, @(20, r9)
    mov.l   @r1, r0
    mov.l   r0, @(24, r9)
    mov     r1, r7
    bra     .LparaShade\sfx
    mov     r2, r1
    ! v0 at A: v0, x, p, y, shaded v0, x, y, y
.LparaA\sfx:
    mov.l   @r1, r0
    mov.l   r0, @(12, r9)
    mov.l   @r2, r0
    mov.l   r0, @(16, r9)
    mov.l   r5, @(20, r9)
    mov.l   @r3, r0
    mov.l   r0, @(24, r9)
.LparaShade\sfx:
    SHADING \water
.LParaNext\sfx:
    NEXT
    bt      .LfullPara\sfx
    bra     .LtriNext\sfx
    nop
.LfullPara\sfx:
    bra     .LsetFull
    nop
.LfanLimitP\sfx:
    .short  1360                ! faces.h OT_FAN_LIMIT
.LfanCentreP\sfx:
    .short  -352                ! ... -OT_CENTRE
.LfanRateP\sfx:
    .short  1680                ! ... OT_FAN
    .short  0

.LquadVoid\sfx:
    bsr     .Lvoid
    nop
    bf      1f
    bra     .LsetFull              ! full
    nop
1:  bra     .LquadNext\sfx
    nop

.LtriVoid\sfx:
    mov.l   @(12, r15), r0
    tst     #TRI_PARALLELOGRAM, r0
    bt      1f
    ! its fourth corner, x + y - v0, at r7 on the stack (its z C's)
    mov.w   @r2, r5
    mov.w   @r3, r0
    add     r0, r5
    mov.w   @r1, r0
    sub     r0, r5
    mov.w   @(2, r2), r0
    mov     r0, r6
    mov.w   @(2, r3), r0
    add     r0, r6
    mov.w   @(2, r1), r0
    sub     r0, r6
    mov     r15, r7
    add     #16, r7
    mov.w   r5, @r7
    mov     r6, r0
    mov.w   r0, @(2, r7)
    mov.w   @(4, r3), r0
    mov.w   r0, @(4, r7)
1:  bsr     .Lvoid
    nop
    bf      2f
    bra     .LsetFull              ! full
    nop
2:  bra     .LtriNext\sfx
    nop
    .endm

    FACES   , 0

    ! a set's faces drawn, r0 its triangles' word: on to the mesh's next, its faces a bucket nearer or farther than they
    ! lie (tools/bodyorder.py), or the heads and tails back as they were
.LsetDone:
    cmp/pz  r0
    bt      .Ldone              ! the mesh's only one
    shlr8   r0
    tst     #SET_MOVED_HIGH, r0
    bt/s    1f
    mov     #0, r1
    mov.l   @(36, r15), r1
1:  tst     #SET_MORE_HIGH, r0
    bt      .LsetsBack
    mov.w   @(SET_BACK, r4), r0
    add     r0, r1
    mov.l   r1, @(36, r15)
    mov.l   @(20, r13), r1
    add     r0, r1
    mov.l   r1, @(20, r13)
    mov.l   @(24, r13), r1
    add     r0, r1
    mov.l   r1, @(24, r13)
    bra     .LmeshSet
    mov     #0, r6              ! no run of quads left out

    ! full in a set's midst
.LsetFull:
    mov.l   @(8, r15), r0
    cmp/pz  r0
    bt      .Ldone
    shlr8   r0
    tst     #SET_MOVED_HIGH, r0
    bt      .Ldone
    mov.l   @(36, r15), r1
.LsetsBack:
    mov.l   @(20, r13), r0
    sub     r1, r0
    mov.l   r0, @(20, r13)
    mov.l   @(24, r13), r0
    sub     r1, r0
    mov.l   r0, @(24, r13)

.Ldone:
    mov.l   r9, @r13
    mov.l   r10, @(8, r13)
    mov.l   r11, @(12, r13)
    mov.l   r12, @(16, r13)
    add     #40, r15
    lds.l   @r15+, pr
    mov.l   @r15+, r14
    mov.l   @r15+, r13
    mov.l   @r15+, r12
    mov.l   @r15+, r11
    mov.l   @r15+, r10
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

! r6 a long face's bucket, doubled, from its A's and C's z summed there: by its depth alone
.LfanDepth:
    shlr2   r6
    shlr2   r6
    shlr    r6
    rts
    add     r6, r6

    ! offFrame(A) + offFrame(D) > offFrame(B) + offFrame(C): the corners
    ! swapped to B A D C, r5 the control word's flip; r0, r6, r14
.Lmirror:
    mov     #0, r14
    OFF     r1, add, sub
    OFF     r7, add, sub
    OFF     r2, sub, add
    OFF     r3, sub, add
    cmp/pl  r14
    bf      1f
    mov     r1, r0
    mov     r2, r1
    mov     r0, r2
    mov     r3, r0
    mov     r7, r3
    mov     r0, r7
    mov     #16, r5
    shll16  r5                  ! CMD_FLIP_H << 16
1:
    ! ... and DEPTH's work, past which this returns: the middle no farther to the side than the frame's edge
    ! (faces.h facesFanMesh). A face wholly on the frame has it there anyway, and never comes here
    .ifdef DEPTH_STUDY
    mov     #68, r0
    mov.l   @(r0, r13), r0
    mov     r9, r14
    shlr    r14
    add     r0, r14
    mov.l   @(4, r1), r0
    mov.l   r0, @r14
    mov.l   @(4, r2), r0
    mov.l   r0, @(4, r14)
    mov.l   @(4, r3), r0
    mov.l   r0, @(8, r14)
    mov.l   @(4, r7), r0
    mov.l   r0, @(12, r14)
    .endif
    mov.w   @r1, r6
    mov.w   @r3, r14
    mov.w   .LfanCentreM, r0
    add     r14, r6
    sub     r0, r6              ! twice the middle's x from the frame's
    cmp/pz  r6
    bt      2f
    neg     r6, r6
2:  cmp/gt  r0, r6
    bf      3f
    mov     r0, r6
3:  mulu.w  r6, r6
    mov.w   @(4, r1), r0
    mov     r0, r14
    mov.w   @(4, r3), r0
    add     r0, r14
    sts     macl, r6
    shlr8   r6
    mov.w   .LfanRateM, r0
    add     r0, r6
    mulu.w  r14, r6
    mov.l   r12, @(28, r9)      ! w7
    mov.w   .LfanLimitM, r0
    sts     macl, r6
    shlr16  r6
    cmp/hi  r0, r6
    bf      4f
    extu.w  r14, r6             ! a long face close by, out of the sum's reach
    shlr2   r6
    shlr2   r6
    shlr    r6
4:  add     r6, r6
    mov.w   .LdepthBytes, r0
    sts     pr, r14
    add     r14, r0
    jmp     @r0
    nop
.LfanCentreM:
    .short  352                 ! OT_CENTRE
.LfanRateM:
    .short  1680                ! OT_FAN
.LfanLimitM:
    .short  1360                ! OT_FAN_LIMIT
.LdepthBytes:                   ! DEPTH's, which MIRROR's return stands before (the triangles' is as long)
    .short  .LQuadLink - .LQuadDepth

! shade entry v (faces.cpp rebaseDeep) to the steps it takes off; r0
    .macro  STEPS_OFF v
    mov     \v, r0
    and     #31, r0
    cmp/pz  \v
    bf      1f
    neg     r0, r0
    add     #16, r0             ! a gouraud entry: 16 - its level
1:  mov     r0, \v              ! SHADE_DEEP | steps: the steps
    .endm

! the steps a table takes (faces.cpp tableSteps) for corners lo (r5) .. hi
! (r6) down, to r4; to label wide for a face wider than a table; r0
    .macro  TABLE_STEPS wide
    mov     r6, r0
    add     #-16, r0
    cmp/pz  r0
    bt      1f
    mov     #0, r0              ! the least that draws alike: hi - 16, from 0
1:  cmp/gt  r5, r0
    bf      2f
    bra     \wide
    nop
2:  mov     #8, r4
    cmp/gt  r4, r0
    bt      3f
    cmp/ge  r4, r5
    bt      5f                  ! 8 where it will do
3:  mov     #15, r4
    cmp/gt  r4, r0
    bt      4f
    cmp/ge  r4, r5
    bt      5f                  ! else 15
4:  mov     r0, r4
5:
    .endm

! one channel of the colour r5 at bit s darkened r4 steps, from 0, into r6; r0
    .macro  DARKEN s
    mov     r5, r0
    .if \s == 5
    shlr2   r0
    shlr2   r0
    shlr    r0
    .elseif \s == 10
    shlr8   r0
    shlr2   r0
    .endif
    and     #31, r0
    sub     r4, r0
    cmp/pz  r0
    bt      1f
    mov     #0, r0
1:
    .if \s == 5
    shll2   r0
    shll2   r0
    shll    r0
    .elseif \s == 10
    shll8   r0
    shll2   r0
    .endif
    or      r0, r6
    .endm

    ! a face whose shades r1, r2, r3, r7 take more than gouraud's 16 steps, as
    ! faces.cpp rebaseDeep does it: a colour darkened in place, or a textured
    ! face's table k steps darker from the cache, the corners' gouraud taking
    ! the rest; a copy not in the cache or a face wider than a table by
    ! rebaseDeepSteps. facesDeep, for facesroom.s too: r6 the cache (or 0), r9
    ! the command, r10 its gouraud table. r0 .. r3, r5 .. r7
    .align 2
.Ldeep:
prof_deep_s:
    mov.l   @(36, r13), r6      ! the list's cache
    .global _facesDeep
_facesDeep:
    mov.l   r4, @-r15
    mov.l   r6, @-r15
    STEPS_OFF r1
    STEPS_OFF r2
    STEPS_OFF r3
    STEPS_OFF r7
    mov     r1, r5              ! lo
    mov     r1, r6              ! hi
    .irp    v, r2, r3, r7
    cmp/gt  \v, r5
    bf      1f
    mov     \v, r5
1:  cmp/gt  r6, \v
    bf      2f
    mov     \v, r6
2:
    .endr
    mov.l   @(4, r9), r0
    shlr16  r0
    and     #0x3F, r0           ! the colour mode
    tst     #4, r0              ! PMOD_GOURAUD
    bf      1f
    add     #4, r15
    rts                         ! no gouraud: its colours as they are
    mov.l   @r15+, r4
1:  tst     #0x38, r0
    bf      .LdeepTextured

    ! one colour: darkened in place
    cmp/eq  r5, r6
    bf      1f
    bra     .LdeepDarken
    mov     r5, r4              ! every corner alike: that many
1:  TABLE_STEPS .LdeepWideColour
    bra     .LdeepDarken
    nop
.LdeepWideColour:
    mov     r5, r4              ! the lightest corner's, from 0
    cmp/pz  r4
    bt      .LdeepDarken
    mov     #0, r4
.LdeepDarken:
    mov.l   @(4, r9), r5
    mov.l   .LdeepKeep, r0
    and     r5, r0
    mov     r0, r6
    DARKEN  0
    DARKEN  5
    DARKEN  10
    bra     .LdeepLeft
    mov.l   r6, @(4, r9)

.LdeepTextured:
    cmp/eq  #0x0C, r0           ! PMOD_LUT16 | PMOD_GOURAUD
    bf      .LdeepZero          ! half transparent: gouraud alone
    mov.l   @r15, r0
    tst     r0, r0
    bt      .LdeepZero          ! no cache: gouraud alone
    mov.l   r7, @-r15
    mov.l   r3, @-r15
    mov.l   r2, @-r15
    mov.l   r1, @-r15           ! the steps, for rebaseDeepSteps
    cmp/eq  r5, r6
    bf      1f
    mov     r5, r4              ! every corner alike: a copy that many darker, no gouraud
    bra     .LdeepCopy
    mov     #1, r7
1:  TABLE_STEPS .LdeepWide
.LdeepTexturedK:
    tst     r4, r4
    bt      .LdeepTexturedLeft  ! none to take: gouraud alone
    mov     #0, r7

    ! the copy of w1's table r4 steps darker in the cache, marked drawn (faces.cpp
    ! darkenedCopy), else rebaseDeepSteps; r0, r2, r3, r5, r6
.LdeepCopy:
    mov.l   @(16, r15), r6      ! the cache
    mov.l   @(4, r9), r5
    extu.w  r5, r5              ! the table / 8
    mov     #16, r0
    cmp/gt  r0, r4
    bt      1f
    sub     r4, r0              ! up to 16: the shaded copy of grey 16 - k
    mov     r0, r2
    shll2   r0
    shll2   r0
    shll    r0
    add     r0, r2
    shll2   r0
    shll2   r0
    shll    r0
    add     r0, r2              ! g = (16 - k) x 1057
    mov     r5, r3
    shll16  r3
    shlr    r3
    or      r2, r3              ! key: table << 15 | g
    bra     2f
    mov     r2, r0              ! low: g
1:  mov     r5, r3
    shll16  r3
    shlr    r3
    or      r4, r3
    mov.l   .LdeepKeyBit, r0
    or      r0, r3              ! key: 1 << 31 | table << 15 | k
    mov     r4, r0
    or      #0x40, r0           ! low: k | 0x40
2:  shll2   r0
    shll2   r0
    shll    r0
    xor     r5, r0
    mov.w   .LdeepPair, r2
    and     r2, r0
    add     r6, r0              ! the pair of slots, keys at +16
    mov.l   @(16, r0), r2
    cmp/eq  r3, r2
    bt      3f
    mov.l   @(20, r0), r2
    cmp/eq  r3, r2
    bf      .LdeepMiss
    add     #4, r0
3:  mov.l   @r6, r2             ! drawn this frame
    mov.w   .LdeepFrames, r3
    mov.l   r2, @(r0, r3)
    sub     r6, r0
    mov.l   @(4, r6), r2
    add     r2, r0              ! the copy / 8
.LdeepHit:
    mov.l   @(4, r9), r5
    tst     r7, r7
    bt      4f
    mov.l   .LdeepNoGouraud, r2
    and     r2, r5
    or      r0, r5
    mov.l   r5, @(4, r9)        ! drawn through the copy alone
    add     #20, r15
    rts
    mov.l   @r15+, r4
4:  shlr16  r5
    shll16  r5
    or      r0, r5
    mov.l   r5, @(4, r9)        ! w1 through the darkened copy
.LdeepTexturedLeft:
    mov.l   @r15+, r1
    mov.l   @r15+, r2
    mov.l   @r15+, r3
    bra     .LdeepLeft
    mov.l   @r15+, r7

    ! the copy for k not there (r0 its pair, r3 its key): made by the cache's miss, as
    ! faces.cpp darkenedCopy does, else rebaseDeepSteps
.LdeepMiss:
    sub     r6, r0
    shlr2   r0
    add     #1, r0              ! the pair's second slot
    sts.l   pr, @-r15
    mov.l   r4, @-r15
    mov.l   r7, @-r15
    mov     r6, r4
    mov     r0, r6
    mov.l   @(12, r4), r0
    jsr     @r0                 ! miss(cache, key, slot)
    mov     r3, r5
    mov.l   @r15+, r7
    mov.l   @r15+, r4
    lds.l   @r15+, pr
    tst     r0, r0
    bt      .LdeepC
    bra     .LdeepHit
    nop

    ! wider than a table: the lightest corner's steps, or more where the texture's
    ! picks say (faces.cpp pickedSteps)
.LdeepWide:
    mov     r5, r4
    cmp/pz  r4
    bt      1f
    mov     #0, r4
1:  mov.l   .LdeepRebase, r2
    mov.l   @(4, r9), r0
    extu.w  r0, r0
    mov.l   @r2, r3             ! base8
    sub     r3, r0
    shlr2   r0                  ! the table's slot
    mov.l   @(4, r2), r3
    cmp/hs  r3, r0
    bt      .LdeepTexturedK     ! not a room texture's
    mov.l   @(12, r2), r3       ! classOf
    mov.b   @(r0, r3), r0
    extu.b  r0, r0
    mov     r0, r3
    shll2   r0
    shll2   r0
    sub     r3, r0              ! its class x REBASE_PICKS (15)
    mov.l   .LdeepPicks, r3
    add     r3, r0
    mov     r6, r3
    mov     #31, r2
    cmp/gt  r2, r3
    bf      2f
    mov     r2, r3
2:  add     #-17, r3            ! the darkest corner's pick
    mov.b   @(r0, r3), r0
    extu.b  r0, r0
    cmp/gt  r4, r0
    bf      3f
    mov     r0, r4
3:  bra     .LdeepTexturedK
    nop

.LdeepC:
    sts.l   pr, @-r15
    mov     r9, r4
    mov     r10, r5
    mov     r15, r6
    add     #4, r6
    mov.l   .LrebaseDeepSteps, r0
    jsr     @r0
    mov.l   @(20, r15), r7      ! the cache
    lds.l   @r15+, pr
    add     #20, r15
    rts
    mov.l   @r15+, r4

    ! the corners' gouraud on a table r4 steps darker (faces.cpp shadeLeft)
.LdeepZero:
    mov     #0, r4
.LdeepLeft:
    mov.l   .LdeepGouraudAt, r6
    .irp    v, r1, r2, r3, r7
    mov     r4, r0
    sub     \v, r0
    add     r0, r0
    mov.w   @(r0, r6), \v
    .endr
    shll16  r1
    or      r2, r1
    mov.l   r1, @r10
    shll16  r3
    or      r7, r3
    mov.l   r3, @(4, r10)
    add     #4, r15
    rts
    mov.l   @r15+, r4

    .align 2
.LrebaseDeepSteps: .long  _rebaseDeepSteps
.LdeepRebase:   .long   _gShadeRebase
.LdeepPicks:    .long   _gRebasePicks
.LdeepKeep:     .long   0xFFFF8000  ! w1 without the colour's channels
.LdeepNoGouraud: .long  0xFFF80000  ! w1 without the colour calculation and table
.LdeepKeyBit:   .long   0x80000000
.LdeepGouraudAt: .long  .LdeepGouraud + 31 * 2
.LdeepFrames:   .short  1040        ! ShadeCache.frames
.LdeepPair:     .short  0x3F8       ! a pair's first slot * 4
    ! by k - d + 31: gouraud's level 16 - d + k, 0 to 31, as a colour
.LdeepGouraud:
    .set    gi, 0
    .rept   78
    .if     gi < 15
    .short  0
    .elseif gi > 46
    .short  31 * 1057
    .else
    .short  (gi - 15) * 1057
    .endif
    .set    gi, gi + 1
    .endr
prof_deep_e:

    ! a shaded copy of the material's colour table for gouraud value r1 in
    ! the list's cache (flush.s .LshadeTable): w1 written through it, r0 not
    ! 0; else r0 0, r1 kept. r0, r2, r3, r5 .. r7
.LshadedCopy:
prof_copy_s:
    mov.l   @(36, r13), r6      ! the cache
    tst     r6, r6
    bt      9f
    mov.l   @(4, r14), r5       ! w1
    mov     r1, r0
    shll2   r0
    shll2   r0
    shll    r0
    xor     r5, r0
    mov.w   .LpairSlots, r2
    and     r2, r0
    add     r6, r0              ! the pair of slots: (g << 3 ^ table >> 2) & ~1, keys at +16
    mov     r5, r7
    shll16  r7
    shlr    r7
    or      r1, r7              ! the key: table << 15 | gouraud value
    mov.l   @(16, r0), r2
    cmp/eq  r7, r2
    bt      5f
    mov.l   @(20, r0), r2
    cmp/eq  r7, r2
    bf      7f
    add     #4, r0
5:  mov.l   @r6, r2             ! a hit: drawn this frame
    mov.w   .LframesAt, r3
    mov.l   r2, @(r0, r3)
    sub     r6, r0
    mov.l   @(4, r6), r2
    add     r2, r0              ! the copy / 8
8:  mov.l   .LnoGouraud, r2
    and     r2, r5
    or      r0, r5
    rts
    mov.l   r5, @(4, r9)        ! w1 through the copy
7:  sts.l   pr, @-r15           ! shadeTableMiss(cache, key, slot)
    mov.l   r4, @-r15
    mov.l   r1, @-r15
    sub     r6, r0
    shlr2   r0
    mov     r6, r4
    mov     r0, r6
    mov.l   @(12, r4), r0
    jsr     @r0
    mov     r7, r5
    mov.l   @r15+, r1
    mov.l   @r15+, r4
    lds.l   @r15+, pr
    tst     r0, r0
    bf/s    8b
    mov.l   @(4, r14), r5       ! w1 again
9:  rts
    mov     #0, r0

    .align 2
.LnoGouraud:    .long   0xFFF80000  ! w1 without the colour calculation and table
.LframesAt:     .short  1040        ! ShadeCache.frames
.LpairSlots:    .short  0x3F8       ! a pair's first slot * 4
prof_copy_e:

    ! under water, out of the way of the loops above
    .align 2
    FACES   Water, 1

! lo, hi (registers) widened to take corner v's int16 at off; r0
    .macro  RANGE v, off, lo, hi
    mov.w   @(\off, \v), r0
    cmp/gt  r0, \lo
    bf      1f
    mov     r0, \lo
1:  cmp/gt  \hi, r0
    bf      2f
    mov     r0, \hi
2:
    .endm

    ! a face a plane cuts (corners r1, r2, r3, r7), unless a corner lies
    ! behind the near plane or the buffer is clear: a transparent fill over the
    ! corners' box on the frame, behind everything (labfaces.inc meshVoid, as
    ! facesroom.s .Lvoid for rooms), and on to the next command; T set when the list is then
    ! full, else clear (a fill made or not). r0 .. r3, r5 .. r7, r14
.Lvoid:
    mov.l   .LvoidWay, r0
    mov.l   @r0, r0
    cmp/eq  #VOIDS_NONE, r0
    bt      .LvoidNone
    mov     #VIEW_NEAR, r5
    mov.w   @(4, r1), r0
    cmp/gt  r5, r0
    bf      .LvoidNone
    mov.w   @(4, r2), r0
    cmp/gt  r5, r0
    bf      .LvoidNone
    mov.w   @(4, r3), r0
    cmp/gt  r5, r0
    bf      .LvoidNone
    mov.w   @(4, r7), r0
    cmp/gt  r5, r0
    bt      .LvoidMade
.LvoidNone:
    rts
    clrt
    .align 2
.LvoidWay:      .long   _gFacesVoidWay + 0x20000000
.LvoidMade:
    mov.w   @r1, r0
    mov     r0, r6              ! x: least
    mov     r0, r14             ! ... most
    RANGE   r2, 0, r6, r14
    RANGE   r3, 0, r6, r14
    RANGE   r7, 0, r6, r14
    mov.w   @(2, r1), r0
    mov     r0, r5              ! y: least
    mov     r0, r1              ! ... most
    RANGE   r2, 2, r5, r1
    RANGE   r3, 2, r5, r1
    RANGE   r7, 2, r5, r1
    cmp/pz  r6                  ! on the frame
    bt      1f
    mov     #0, r6
1:  cmp/pz  r5
    bt      2f
    mov     #0, r5
2:  mov     #88, r0
    shll2   r0
    add     #-1, r0             ! FRAME_WIDTH - 1
    cmp/gt  r0, r14
    bf      3f
    mov     r0, r14
3:
    RES     RES_QUARTER8
    mov     #56, r0
    shll2   r0
    add     #-1, r0             ! FRAME_HEIGHT - 1
    cmp/gt  r0, r1
    bf      4f
    mov     r0, r1
4:  mov     #0x10, r0           ! (CMD_POLYGON | CMD_JUMP) >> 8
    cmp/gt  r14, r6
    bt      5f
    cmp/gt  r1, r5
    bf      6f
5:  mov     #0x50, r0           ! empty: skipped
6:  shll8   r0
    or      #4, r0
    shll16  r0
    mov     r0, r2              ! w0 but its link
    mov     #(FAR_BUCKET * 2) >> 8, r3
    shll8   r3                  ! the far bucket's head and tail, 16 bits each
    mov.l   @(20, r13), r0
    add     r3, r0
    mov.w   @r0, r7
    extu.w  r7, r7              ! its last command
    or      r7, r2
    mov.l   r2, @r9             ! w0
    mov.w   r11, @r0            ! this the bucket's last
    tst     r7, r7
    bf      7f
    mov.l   @(24, r13), r0
    add     r3, r0
    mov.w   r11, @r0            ! and its first
7:  mov     #-64, r0
    extu.b  r0, r0
    shll16  r0
    mov.l   r0, @(4, r9)        ! w1: PMOD_NO_ECD_SPD << 16, colour 0
    shll16  r6
    shll16  r14
    extu.w  r5, r5
    extu.w  r1, r1
    mov     r6, r0
    or      r5, r0
    mov.l   r0, @(12, r9)       ! x0 y0
    mov     r14, r0
    or      r5, r0
    mov.l   r0, @(16, r9)       ! x1 y0
    mov     r14, r0
    or      r1, r0
    mov.l   r0, @(20, r9)       ! x1 y1
    mov     r6, r0
    or      r1, r0
    mov.l   r0, @(24, r9)       ! x0 y1
    mov.l   r12, @(28, r9)      ! w7
    NEXT
    rts
    nop


! --- the cards --------------------------------------------------------------
!
! void facesMeshCardsAsm(const FaceSet* set, Vertex* vertices, uint32 mode, const uint16* divTable, int32 shade)
!
! Each card's corners placed in the vertices (faces.h): its ends A and B, and
! their copies D and C, moved across the line between the ends by its half
! width at each end, as labfaces.inc facesMeshCardsC works it out; shade added
! to each end's and its copy's; a facing card's A first placed from B
! (.LcardFacing). The stack: +0 on the frame (corners neither flagged nor
! clamped), +4 .. +16 the offsets of A (x, y) and of B, in pixels, +52 shade.

    .macro  ROUND17 r           ! from half pixels and 16 bits below to pixels, rounded
    swap.w  \r, \r
    exts.w  \r, \r
    add     #1, \r
    shar    \r
    .endm

    .align 2
    .global _facesMeshCardsAsm
_facesMeshCardsAsm:
    mov.l   r8, @-r15
    mov.l   r9, @-r15
    mov.l   r10, @-r15
    mov.l   r11, @-r15
    mov.l   r12, @-r15
    mov.l   r13, @-r15
    mov.l   r14, @-r15
    sts.l   pr, @-r15
    add     #-20, r15
    mov.w   @(4, r4), r0
    extu.w  r0, r8              ! the cards
    tst     r8, r8
    bf      1f
    bra     .LcardsDone
    nop
1:  mov.w   @r4, r0
    extu.w  r0, r0
    sub     r8, r0              ! the quads before them
    mov     r0, r1
    add     r1, r1
    add     r0, r1
    shll2   r1
    add     #8, r4
    add     r1, r4              ! the first card

.Lcard:
    mov.w   @r4, r0
    extu.w  r0, r9
    add     r5, r9              ! its first end, A
    mov.w   @(2, r4), r0
    extu.w  r0, r10
    add     r5, r10             ! its second, B
    mov     r6, r0
    tst     #MESH_INSIDE, r0
    bf      1f
    mov.b   @(7, r9), r0
    mov     r0, r3
    mov.b   @(7, r10), r0
    or      r0, r3
    mov     r3, r0
    tst     #CLIP_PLANE, r0
    bt      1f
    bra     .LcardNext          ! an end past a plane: left
    nop

1:  mov.l   @(52, r15), r0
    tst     r0, r0
    bt      2f
    bsr     .LcardShade
    nop
2:  mov.b   @(10, r4), r0       ! a facing card's length / 2
    tst     r0, r0
    bt      3f
    bsr     .LcardFacing
    nop

    ! the half width at each end in sixteenths of a pixel, half *
    ! divTable[z >> 4] >> 8: A's to r1, B's to r2
3:  mov.w   @(10, r4), r0
    extu.b  r0, r13             ! half
    mov.w   @(4, r9), r0
    extu.w  r0, r0
    shlr2   r0
    shlr2   r0
    add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r13
    sts     macl, r1
    shlr8   r1
    mov.w   @(4, r10), r0
    extu.w  r0, r0
    shlr2   r0
    shlr2   r0
    add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r13
    sts     macl, r2
    shlr8   r2
    ! by the view's scale
    mov.l   .LcardFocal, r3
    mov.l   @r3, r3
    mulu.w  r1, r3
    sts     macl, r1
    shll2   r1
    shlr16  r1
    mulu.w  r2, r3
    sts     macl, r2
    shll2   r2
    shlr16  r2

    ! on the frame: the mesh inside it, or both ends M or more inside each
    ! edge, M the wider half width in pixels + 1
    mov     #1, r3
    mov     r6, r0
    tst     #MESH_INSIDE, r0
    bf      .LcardOnFrame
    mov     #0, r3
    mov.b   @(7, r9), r0
    mov     r0, r14
    mov.b   @(7, r10), r0
    or      r0, r14
    mov     r14, r0
    tst     #CLIP_FRAME, r0
    bf      .LcardOnFrame       ! (not)
    mov     r1, r14
    cmp/hs  r2, r14
    bt      2f
    mov     r2, r14
2:  shlr2   r14
    shlr2   r14
    add     #1, r14             ! M
    RES     RES_LOW8
    mov     #-32, r13
    RES     RES_SIGN
    extu.b  r13, r13            ! FRAME_HEIGHT
    sub     r14, r13
    sub     r14, r13            ! FRAME_HEIGHT - 2M
    cmp/pz  r13
    bf      .LcardOnFrame       ! (not)
    mov     #88, r12
    shll2   r12                 ! FRAME_WIDTH
    sub     r14, r12
    sub     r14, r12            ! FRAME_WIDTH - 2M
    mov.w   @r9, r0
    sub     r14, r0
    cmp/hi  r12, r0
    bt      .LcardOnFrame
    mov.w   @r10, r0
    sub     r14, r0
    cmp/hi  r12, r0
    bt      .LcardOnFrame
    mov.w   @(2, r9), r0
    sub     r14, r0
    cmp/hi  r13, r0
    bt      .LcardOnFrame
    mov.w   @(2, r10), r0
    sub     r14, r0
    cmp/hi  r13, r0
    bt      .LcardOnFrame
    mov     #1, r3
.LcardOnFrame:
    mov.l   r3, @r15

    ! the line from A to B: dx to r13, dy to r14, its longer side to r3,
    ! its shorter to r12; past 936 pixels halved until not, dx and dy with it
    mov.w   @r10, r13
    mov.w   @r9, r0
    sub     r0, r13
    mov.w   @(2, r10), r0
    mov     r0, r14
    mov.w   @(2, r9), r0
    sub     r0, r14
    mov     r13, r3
    cmp/pz  r3
    bt      3f
    neg     r3, r3
3:  mov     r14, r12
    cmp/pz  r12
    bt      4f
    neg     r12, r12
4:  cmp/hs  r12, r3
    bt      5f
    mov     r3, r0
    mov     r12, r3
    mov     r0, r12
5:  mov.w   .LcardHalve, r0
    cmp/hi  r0, r3
    bf      6f
    shar    r13
    shar    r14
    shlr    r3
    bra     5b
    shlr    r12

    ! each width times 65536 / 8L: L from 128 L = 123 longer + 51 shorter, in
    ! eighths of a pixel under 112 pixels (rounded, at least 8 x the longer
    ! side and 1), else in pixels (rounded, at least the longer side)
6:  mov     #123, r0
    mulu.w  r0, r3
    sts     macl, r11
    mov     #51, r0
    mulu.w  r0, r12
    sts     macl, r0
    add     r11, r0
    mov     #112, r11
    cmp/hs  r11, r3
    bt      9f
    add     #8, r0
    shlr2   r0
    shlr2   r0
    mov     r3, r11
    shll2   r11
    shll    r11
    cmp/hs  r11, r0
    bt      7f
    mov     r11, r0
7:  tst     r0, r0
    bf      8f
    mov     #1, r0
8:  add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r1
    sts     macl, r1
    mulu.w  r0, r2
    bra     .LcardOffsets
    sts     macl, r2
9:  add     #64, r0
    shll    r0
    shlr8   r0
    cmp/hs  r3, r0
    bt      10f
    mov     r3, r0
10: add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r1
    sts     macl, r1
    shlr2   r1
    shlr    r1
    mulu.w  r0, r2
    sts     macl, r2
    shlr2   r2
    shlr    r2

    ! the offsets: times dy and -dx, >> 16, half pixels, then pixels rounded
.LcardOffsets:
    neg     r13, r13
    mul.l   r14, r1
    sts     macl, r0
    ROUND17 r0
    mov.l   r0, @(4, r15)
    mul.l   r13, r1
    sts     macl, r0
    ROUND17 r0
    mov.l   r0, @(8, r15)
    mul.l   r14, r2
    sts     macl, r0
    ROUND17 r0
    mov.l   r0, @(12, r15)
    mul.l   r13, r2
    sts     macl, r0
    ROUND17 r0
    mov.l   r0, @(16, r15)

    ! A and D from the first end, B and C from the second
    mov.w   @r9, r0
    mov     r0, r13
    mov.w   @(2, r9), r0
    mov     r0, r14
    mov.l   @(4, r15), r1
    mov.l   @(8, r15), r2
    mov     r13, r0
    add     r1, r0
    mov     r14, r3
    add     r2, r3
    bsr     .LcardCorner
    mov     r9, r11
    mov.w   @(6, r4), r0
    extu.w  r0, r11
    add     r5, r11
    mov.l   @(4, r15), r1
    mov.l   @(8, r15), r2
    mov     r13, r0
    sub     r1, r0
    mov     r14, r3
    bsr     .LcardCorner
    sub     r2, r3
    mov.w   @r10, r0
    mov     r0, r13
    mov.w   @(2, r10), r0
    mov     r0, r14
    mov.l   @(12, r15), r1
    mov.l   @(16, r15), r2
    mov     r13, r0
    add     r1, r0
    mov     r14, r3
    add     r2, r3
    bsr     .LcardCorner
    mov     r10, r11
    mov.w   @(4, r4), r0
    extu.w  r0, r11
    add     r5, r11
    mov.l   @(12, r15), r1
    mov.l   @(16, r15), r2
    mov     r13, r0
    sub     r1, r0
    mov     r14, r3
    bsr     .LcardCorner
    sub     r2, r3

.LcardNext:
    dt      r8
    bt      .LcardsDone
    bra     .Lcard
    add     #12, r4
.LcardsDone:
    add     #20, r15
    lds.l   @r15+, pr
    mov.l   @r15+, r14
    mov.l   @r15+, r13
    mov.l   @r15+, r12
    mov.l   @r15+, r11
    mov.l   @r15+, r10
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

! a corner x (r0), y (r3) into the vertex at r11: unless on the frame
! (@r15), flagged and clamped as the projection does a vertex; r1, r2, r12
.LcardCorner:
    mov.l   @r15, r12
    tst     r12, r12
    bf      .LcornerXY
    mov     #88, r1
    shll2   r1                  ! FRAME_WIDTH
    RES     RES_LOW8
    mov     #-32, r2
    RES     RES_SIGN
    extu.b  r2, r2              ! FRAME_HEIGHT
    cmp/hi  r1, r0
    bt      1f
    cmp/hi  r2, r3
    bf      .LcornerFlags
1:  mov     #CLIP_FRAME, r12
    mov.w   .LcardCoordMax, r1
    cmp/gt  r1, r0
    bf      2f
    mov     r1, r0
2:  cmp/gt  r1, r3
    bf      3f
    mov     r1, r3
3:  not     r1, r1              ! -1024
    cmp/ge  r1, r0
    bt      4f
    mov     r1, r0
4:  cmp/ge  r1, r3
    bt      5f
    mov     r1, r3
5:  cmp/pz  r0
    bt      6f
    add     #CLIP_LEFT, r12
6:  mov     #88, r1
    shll2   r1
    cmp/gt  r1, r0
    bf      7f
    add     #CLIP_RIGHT, r12
7:  cmp/pz  r3
    bt      8f
    add     #CLIP_TOP, r12
8:  cmp/gt  r2, r3
    bf      .LcornerFlags
    add     #CLIP_BOTTOM, r12
.LcornerFlags:
    mov.w   r0, @r11
    mov     r12, r0
    mov.b   r0, @(7, r11)
    mov     r11, r1
    add     #2, r1
    rts
    mov.w   r3, @r1
.LcornerXY:
    mov.w   r0, @r11
    mov     r11, r1
    add     #2, r1
    rts
    mov.w   r3, @r1

    .align 2
.LcardHalve:    .short  936         ! (123 + 51) * 936 >> 7 < DIV_TABLE_SIZE
.LcardCoordMax: .short  1023        ! VDP1_COORD_MAX
    .align  2
.LcardFocal:    .long   _gFocalScale

! shade (r0) added to each end's and its copy's, within 0 .. 127; r1, r2, r3
.LcardShade:
    mov     r0, r1
    mov     #127, r2
    mov.w   @(6, r4), r0
    extu.w  r0, r3
    add     r5, r3              ! D
    mov.b   @(6, r9), r0
    extu.b  r0, r0
    add     r1, r0
    cmp/pz  r0
    bt      1f
    mov     #0, r0
1:  cmp/gt  r2, r0
    bf      2f
    mov     r2, r0
2:  mov.b   r0, @(6, r9)
    mov.b   r0, @(6, r3)
    mov.w   @(4, r4), r0
    extu.w  r0, r3
    add     r5, r3              ! C
    mov.b   @(6, r10), r0
    extu.b  r0, r0
    add     r1, r0
    cmp/pz  r0
    bt      3f
    mov     #0, r0
3:  cmp/gt  r2, r0
    bf      4f
    mov     r2, r0
4:  mov.b   r0, @(6, r10)
    rts
    mov.b   r0, @(6, r3)

! a facing card's first end (r9) placed from its second (r10), which stays:
! its length at the second's depth (length / 2 in r0), in sixteenths of a pixel
! (s), the way the line from the second points on the screen, lifted up the
! screen by about 0.3 s so that it never comes to nothing. r0 .. r3, r11, r13, r14
.LcardFacing:
    extu.b  r0, r1
    add     r1, r1
    mov.w   @(4, r10), r0
    extu.w  r0, r0
    shlr2   r0
    shlr2   r0
    add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r1
    sts     macl, r1
    shlr8   r1
    mov.l   .LfacingFocal, r3
    mov.l   @r3, r3
    mulu.w  r1, r3
    sts     macl, r1
    shll2   r1
    shlr16  r1                  ! s
    mov.w   @r9, r13
    mov.w   @r10, r0
    sub     r0, r13             ! dx
    mov.w   @(2, r9), r0
    mov     r0, r14
    mov.w   @(2, r10), r0
    sub     r0, r14
    mov     r1, r0
    shll2   r0
    add     r1, r0
    shlr8   r0
    sub     r0, r14             ! dy, less s * 5 / 256
    mov     r13, r2
    cmp/pz  r2
    bt      1f
    neg     r2, r2
1:  mov     r14, r3
    cmp/pz  r3
    bt      2f
    neg     r3, r3
2:  cmp/hs  r3, r2
    bt      3f
    mov     r2, r0
    mov     r3, r2
    mov     r0, r3              ! the longer side in r2, the shorter in r3
3:  mov.w   .LfacingHalve, r0
    cmp/hi  r0, r2
    bf      4f
    shar    r13
    shar    r14
    shlr    r2
    bra     3b
    shlr    r3
4:  mov     #123, r0
    mulu.w  r0, r2
    sts     macl, r11
    mov     #51, r0
    mulu.w  r0, r3
    sts     macl, r0
    add     r11, r0
    add     #64, r0
    shll    r0
    shlr8   r0                  ! its length L, in pixels
    cmp/hs  r2, r0
    bt      5f
    mov     r2, r0
5:  tst     r0, r0
    bf      6f
    mov     #1, r0
    mov     #-1, r14            ! no way at all: up the screen
6:  add     r0, r0
    mov.w   @(r0, r7), r0
    extu.w  r0, r0
    mulu.w  r0, r1
    sts     macl, r1
    shlr2   r1
    shlr2   r1                  ! s * 4096 / L
    mul.l   r13, r1
    sts     macl, r13
    swap.w  r13, r13
    exts.w  r13, r13
    mul.l   r14, r1
    sts     macl, r14
    swap.w  r14, r14
    exts.w  r14, r14
    mov.w   @r10, r0
    add     r13, r0
    mov.w   r0, @r9
    mov.w   @(2, r10), r0
    add     r14, r0
    rts
    mov.w   r0, @(2, r9)

    .align  2
.LfacingHalve:  .short  936
    .align  2
.LfacingFocal:  .long   _gFocalScaleY  ! a facing card stands upright: its length goes up the screen
    .ifdef HUE_ROWS

! --- on hue rows ------------------------------------------------------------------
! After all other code (saturn.ld .hue), so that it moves none of it.

    .section .hue, "ax"
    .align 2
    ! corners r1, r2, r3, r7 under water to their gouraud words, the material r14 on hue rows or not; r0, r5, r6, r14
.LwaterObject:
    mov.l   @(12, r14), r0
    tst     #MAT_HUE, r0
    bt      6f
    tst     #MAT_HUE_WET, r0
    bf      5f
    .irp    v, r1, r2, r3, r7
    mov.b   @(6, \v), r0
    extu.b  r0, \v
    .endr
    bra     .LhueWords
    nop
5:  mov.l   @(4, r9), r6        ! w1: the table after it, the colours themselves, or a plain face's own
    shlr16  r0
    add     r6, r0
    mov.l   r0, @(4, r9)
6:  mov.l   .LhueAt, r6
    mov.l   @(16, r6), r6       ! levels
    mov     #4, r14
    shll8   r14                 ! 1024
    WATER   r1, .LhueGrey
    WATER   r2, .LhueGrey
    WATER   r3, .LhueGrey
    WATER   r7, .LhueGrey
    rts
    nop
.LhueGrey:      .short  1056

    ! a face in the dry on a level on hue rows: its shades r1, r2, r3, r7, each HUE_MARK | shade, to its
    ! gouraud table: on the rows, or as other levels' if its colours aren't (gHue.greys); r0, r5, r6
.LhueFace:
    .irp    v, r1, r2, r3, r7
    extu.b  \v, \v
    .endr
    mov.l   @(12, r14), r0
    tst     #MAT_HUE, r0
    bt      1f
    sts.l   pr, @-r15
    bsr     .LhueWords
    nop
    bra     2f
    lds.l   @r15+, pr
1:  mov.l   .LhueAt, r6
    mov.l   @(12, r6), r6       ! greys
    .irp    v, r1, r2, r3, r7
    mov     \v, r0
    add     r0, r0
    mov.w   @(r0, r6), \v
    .endr
    mov     r1, r0
    or      r2, r0
    or      r3, r0
    or      r7, r0
    cmp/pz  r0
    bt      2f
    mov.l   .LdeepAt, r0        ! past gouraud's 16 steps
    jmp     @r0
    mov.l   @(36, r13), r6      ! the list's cache
2:  shll16  r1
    extu.w  r2, r2
    or      r2, r1
    mov.l   r1, @r10
    shll16  r3
    extu.w  r7, r7
    or      r7, r3
    rts
    mov.l   r3, @(4, r10)

    ! shades r1, r2, r3, r7 to their gouraud words on hue rows (faces.h MAT_HUE): the coarse row of the strength
    ! the brightest takes; r0, r6
.LhueWords:
    mov     r1, r6
    .irp    v, r2, r3, r7
    cmp/hs  r6, \v
    bt      1f
    mov     \v, r6
1:
    .endr
    mov.l   .LhueAt, r0
    mov.l   @r0, r0             ! byShade
    shll2   r6
    mov.l   @(r0, r6), r6
    add     #16, r6             ! past the HueRow's head
    .irp    v, r1, r2, r3, r7
    mov     \v, r0
    add     r0, r0
    mov.w   @(r0, r6), \v
    .endr
    extu.w  r2, r2
    rts
    extu.w  r7, r7
    .align 2
.LhueAt:        .long   _gHue
.LdeepAt:       .long   _facesDeep
    .endif
