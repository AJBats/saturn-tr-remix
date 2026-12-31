! Stage 3 the new way (faces.h): the two CPUs' lists' buckets joined far to
! near: a range of the buckets, so that each CPU can take a part. Inside a
! bucket the rooms' chain goes first, as it stands: its faces in the order
! made (facesroom.s LINK). The meshes' chain follows as it stands, the last
! made first.
!
! uint16* facesJoinPairs(CommandList* rooms, CommandList* meshes, uint8* linkBase,
!                        uint16* field, uint32 pairs)
!
! linkBase: where the link of the command VDP1 links to as 0 would lie (a
! command's link field is at linkBase + its link * 8); field: the link field
! the range's first chain goes into; pairs: the range's nearest pair of
! buckets << 16 | its farthest, an even number of pairs in all (faces.h
! JOIN_PAIRS). Each list's heads and tails hold OT_BUCKETS + 1 buckets (the
! last always empty), so that they go two to a longword; the join empties the
! range's heads, and the rooms' tails, for the next frame. Returns the link
! field the next chain goes into: the range's last command's.
!
! CommandList: +20 heads (uint16, 0 for none: a chain's first to draw), +24
! tails (uint16: its last).

! the chain from \first, whose last is the low word of \last, on to the one before; r7 its last's link field
    .macro  CHAIN first, last, high=0
    mov.w   \first, @r7
    .if \high
    mov     \last, r7
    shlr16  r7
    .else
    extu.w  \last, r7
    .endif
    shll2   r7
    shll    r7
    add     r12, r7
    .endm

! the pair of buckets at offset r0, far to near, and both empty for the next frame; r1 .. r5
    .macro  PAIR
    mov.l   @(r0, r8), r1       ! the rooms' two, the farther in the low word
    mov.l   @(r0, r10), r2      ! the meshes'
    mov     r1, r3
    or      r2, r3
    tst     r3, r3
    bt/s    9f
    extu.w  r1, r3
    mov.l   r14, @(r0, r8)
    mov.l   r14, @(r0, r10)
    mov.l   @(r0, r9), r4       ! their tails
    tst     r3, r3
    bt/s    1f
    mov.l   @(r0, r11), r5
    CHAIN   r3, r4
1:  extu.w  r2, r3
    tst     r3, r3
    bt/s    2f
    mov.l   r14, @(r0, r9)
    CHAIN   r3, r5
2:  shlr16  r1
    tst     r1, r1
    bt/s    3f
    shlr16  r2
    CHAIN   r1, r4, 1
3:  tst     r2, r2
    bt      9f
    CHAIN   r2, r5, 1
9:
    .endm

    .text
    .align 2
    .global _facesJoinPairs
_facesJoinPairs:
    mov.l   r8, @-r15
    mov.l   r9, @-r15
    mov.l   r10, @-r15
    mov.l   r11, @-r15
    mov.l   r12, @-r15
    mov.l   r14, @-r15
    mov.l   @(20, r4), r8       ! the rooms' heads
    mov.l   @(24, r4), r9       ! ... tails
    mov.l   @(20, r5), r10      ! the meshes' heads
    mov.l   @(24, r5), r11      ! ... tails
    add     #-2 * 22, r8        ! their first buckets: types.h OT_LEAD, OT_MESH_LEAD
    add     #-2 * 22, r9
    add     #-2 * 14, r10
    add     #-2 * 14, r11
    mov     r6, r12
    mov.l   @(24, r15), r0      ! the pairs
    extu.w  r0, r1
    shlr16  r0
    sub     r0, r1              ! pairs past the nearest
    shll2   r0
    add     r0, r8              ! all four from the nearest pair on
    add     r0, r9
    add     r0, r10
    add     r0, r11
    mov     #0, r14
    mov     r1, r0
    shll2   r0                  ! the farthest pair's offset

    .align 2
.Lpairs:                        ! two pairs at a time, most of them empty
    mov.l   @(r0, r8), r1
    mov.l   @(r0, r10), r2
    add     #-4, r0
    mov.l   @(r0, r8), r3
    or      r1, r2
    mov.l   @(r0, r10), r4
    or      r3, r2
    or      r4, r2
    tst     r2, r2
    bf      .Lsome
.Lon:
    add     #-4, r0
    cmp/pz  r0
    bt      .Lpairs

    mov     r7, r0              ! the next chain's link field
    mov.l   @r15+, r14
    mov.l   @r15+, r12
    mov.l   @r15+, r11
    mov.l   @r15+, r10
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

.Lsome:
    add     #4, r0
    PAIR
    add     #-4, r0
    PAIR
    bra     .Lon
    nop

! facesJoinPairsByDepth: the same for a cutscene, but a bucket's meshes' commands by their places within it, the low
! bits of their last words (blocks.cpp facesMeshExact: 16 places, doubled), the farthest first; of one place as made,
! the last on top. Apart from the code that runs in play, which it doesn't move.

    .equ    PLACES,     16      ! a bucket's
    .equ    LASTS,      32      ! on the stack: each place's last command to draw; their firsts at 0 (0: none)
    .equ    FRAME,      64

! link r's link field's address, in f
    .macro  FIELD r, f
    mov     \r, \f
    shll2   \f
    shll    \f
    add     r12, \f
    .endm

    .section .blockdraw, "ax"
    .align 2
    .global _facesJoinPairsByDepth
_facesJoinPairsByDepth:
    mov.l   r8, @-r15
    mov.l   r9, @-r15
    mov.l   r10, @-r15
    mov.l   r11, @-r15
    mov.l   r12, @-r15
    mov.l   r13, @-r15
    mov.l   r14, @-r15
    sts.l   pr, @-r15
    add     #-FRAME, r15
    mov.l   @(20, r4), r8       ! the rooms' heads
    mov.l   @(24, r4), r9       ! ... tails
    mov.l   @(20, r5), r10      ! the meshes' heads
    mov.l   @(24, r5), r11      ! ... tails
    add     #-2 * 22, r8        ! their first buckets: types.h OT_LEAD, OT_MESH_LEAD
    add     #-2 * 22, r9
    add     #-2 * 14, r10
    add     #-2 * 14, r11
    mov     r6, r12
    mov     r7, r13             ! the link field the first chain goes into
    mov     #FRAME + 32, r0
    mov.l   @(r0, r15), r0      ! the pairs
    extu.w  r0, r1
    shlr16  r0
    sub     r0, r1              ! pairs past the nearest
    shll2   r0
    add     r0, r8              ! all four from the nearest pair on
    add     r0, r9
    add     r0, r10
    add     r0, r11
    mov     #0, r0
    mov     r15, r2
    mov     #PLACES / 2, r3
1:  mov.l   r0, @r2
    dt      r3
    bf/s    1b
    add     #4, r2
    mov     r15, r6
    add     #LASTS, r6
    mov     r1, r0
    shll2   r0                  ! the farthest pair's offset

.Lpair:
    mov.l   @(r0, r8), r1       ! the rooms' buckets 2p (high), 2p + 1 (low)
    mov.l   @(r0, r10), r2      ! the meshes'
    mov     r1, r3
    or      r2, r3
    tst     r3, r3
    bf      .Lfull
.Lnext:
    add     #-4, r0
    cmp/pz  r0
    bt      .Lpair

    mov     r13, r0             ! the next chain's link field
    add     #FRAME, r15
    lds.l   @r15+, pr
    mov.l   @r15+, r14
    mov.l   @r15+, r13
    mov.l   @r15+, r12
    mov.l   @r15+, r11
    mov.l   @r15+, r10
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

    ! far to near: bucket 2p + 1, then 2p; both empty for the next frame
.Lfull:
    mov     r0, r14
    extu.w  r1, r3
    tst     r3, r3
    bt      1f
    mov.w   r3, @r13            ! the rooms', as made
    add     #2, r0
    mov.w   @(r0, r9), r3
    FIELD   r3, r13
1:  extu.w  r2, r3
    tst     r3, r3
    bt      2f
    mov     r14, r5
    bsr     .Lmeshes
    add     #2, r5
    mov     r14, r0
    mov.l   @(r0, r8), r1
    mov.l   @(r0, r10), r2
2:  shlr16  r1
    tst     r1, r1
    bt      3f
    mov.w   r1, @r13
    mov     r14, r0
    mov.w   @(r0, r9), r3
    FIELD   r3, r13
3:  shlr16  r2
    tst     r2, r2
    bt      4f
    bsr     .Lmeshes
    mov     r14, r5
4:  mov     #0, r1
    mov     r14, r0
    mov.l   r1, @(r0, r8)
    mov.l   r1, @(r0, r9)
    bra     .Lnext
    mov.l   r1, @(r0, r10)

    ! the meshes' bucket at offset r5 of their heads and tails (not empty) on to the chain; r0 .. r5
.Lmeshes:
    mov     r5, r0
    mov.w   @(r0, r10), r1      ! the last made
    mov.w   @(r0, r11), r2      ! the first
    cmp/eq  r1, r2
    bt      .Lchain
    FIELD   r1, r4
    mov.w   @r4, r0
    cmp/eq  r0, r2
    bf      .Lmany

    ! two: the first made first, unless the last made lies farther
    FIELD   r2, r3
    mov.w   @(28, r3), r0
    and     #(PLACES - 1) * 2, r0
    mov     r0, r5
    mov.w   @(28, r4), r0
    and     #(PLACES - 1) * 2, r0
    cmp/hi  r5, r0
    bt      2f
    mov.w   r2, @r13
    mov.w   r1, @r3
    rts
    mov     r4, r13
2:  mov.w   r1, @r13            ! (it links to the first made as it stands)
    rts
    mov     r3, r13

    ! as it stands: from r1 to r2
.Lchain:
    mov.w   r1, @r13
    mov     r2, r13
    shll2   r13
    shll    r13
    rts
    add     r12, r13

    ! more: shared out by place from the last made (r1) to the first (r2), each put before those of
    ! its place, so that a place's run starts at its first made
.Lmany:
    FIELD   r1, r3
    mov.w   @(28, r3), r0
    mov.w   @r3, r4             ! the one made before it
    and     #(PLACES - 1) * 2, r0
    mov.w   @(r0, r15), r5
    tst     r5, r5
    bt/s    1f
    mov.w   r1, @(r0, r15)      ! the place's first to draw
    bra     2f
    mov.w   r5, @r3             ! on to the one that was
1:  mov.w   r1, @(r0, r6)       ! the place's last
2:  cmp/eq  r1, r2
    mov     r4, r1
    bf      .Lmany

    mov     r15, r3             ! the places two at a time, the farthest first
    add     #LASTS - 4, r3
    mov     #PLACES / 2, r4
3:  mov.l   @r3, r0
    tst     r0, r0
    bf      5f
4:  dt      r4
    bf/s    3b
    add     #-4, r3
    rts
    nop
5:  extu.w  r0, r1              ! the farther place's first
    swap.w  r0, r2
    extu.w  r2, r2              ! the nearer's
    mov     #0, r0
    mov.l   r0, @r3             ! both empty again
    mov     r3, r5
    add     #LASTS, r5
    tst     r1, r1
    bt      6f
    mov.w   r1, @r13
    mov.w   @(2, r5), r0
    FIELD   r0, r13
6:  tst     r2, r2
    bt      4b
    mov.w   r2, @r13
    mov.w   @r5, r0
    FIELD   r0, r13
    bra     4b
    nop
