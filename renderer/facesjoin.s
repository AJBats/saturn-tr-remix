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
