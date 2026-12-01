! Stage 3 the new way (faces.h): the two CPUs' lists' buckets joined far to
! near: a range of the buckets, so that each CPU can take a part. Inside a
! bucket the commands go by their places within it, the low 4 bits of their
! last words (the depth below a bucket's 16 units: facesroom.s BUCKET,
! facesmesh.s DEPTH), the farthest first; of one place, the rooms' before the
! meshes', each list's as made: the first made first, the last on top. So the
! order is retail's, to a unit of depth.
!
! uint16* facesJoinPairs(CommandList* rooms, CommandList* meshes, uint8* linkBase,
!                        uint16* field, uint32 pairs)
!
! linkBase: where the link of the command VDP1 links to as 0 would lie (a
! command's link field is at linkBase + its link * 8); field: the link field
! the range's first chain goes into; pairs: the range's nearest pair of
! buckets << 16 | its farthest. Each list's heads hold OT_SIZE + 1 buckets
! (the last always empty), so that they go two to a longword; the join
! empties the range's for the next frame. Returns the link field the next
! chain goes into: the range's last command's.
!
! CommandList: +20 heads (uint16, 0 for none), +24 tails (uint16).

    .equ    OT_SIZE,    1281
    .equ    PLACES,     16      ! a bucket's
    .equ    BOUND,      32      ! on the stack: the range's nearest pair's offset
    .equ    LASTS,      36      ! ... each place's last command to draw; their firsts at 0 (0: none), farthest first
    .equ    FRAME,      68

! link r's link field's address, in f
    .macro  FIELD r, f
    mov     \r, \f
    shll2   \f
    shll    \f
    add     r12, \f
    .endm

! a chain shared out into the places: r1 its last made, r2 its first; each command put before
! those of its place, so a place's run starts at its first made; r0, r3, r4, r7
    .macro  SHARE
1:  FIELD   r1, r3
    mov.w   @(28, r3), r0
    mov.w   @r3, r4             ! the one made before it
    and     #PLACES - 1, r0
    xor     #PLACES - 1, r0
    add     r0, r0
    mov.w   @(r0, r15), r7
    tst     r7, r7
    bt/s    2f
    mov.w   r1, @(r0, r15)      ! the place's first to draw
    bra     3f
    mov.w   r7, @r3             ! on to the one that was
2:  mov.w   r1, @(r0, r6)       ! the place's last
3:  cmp/eq  r1, r2
    extu.w  r4, r1
    bf      1b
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
    mov.l   r13, @-r15
    mov.l   r14, @-r15
    sts.l   pr, @-r15
    mov.l   @(32, r15), r0      ! the pairs
    add     #-FRAME, r15
    mov.l   @(20, r4), r8       ! the rooms' heads
    mov.l   @(24, r4), r9       ! ... tails
    mov.l   @(20, r5), r10      ! the meshes' heads
    mov.l   @(24, r5), r11      ! ... tails
    mov     r6, r12
    mov     r7, r13             ! the link field the first chain goes into
    extu.w  r0, r14
    shll2   r14                 ! the farthest pair's offset
    shlr16  r0
    shll2   r0
    mov.l   r0, @(BOUND, r15)   ! the nearest's
    mov     #0, r0
    mov     r15, r1
    mov     #PLACES / 2, r2
1:  mov.l   r0, @r1
    dt      r2
    bf/s    1b
    add     #4, r1
    mov     r15, r6
    add     #LASTS, r6

.Lpair:
    mov     r14, r0
    mov.l   @(r0, r8), r1       ! the rooms' buckets 2p (high), 2p + 1 (low)
    mov.l   @(r0, r10), r2      ! the meshes'
    or      r2, r1
    tst     r1, r1
    bf      .Lfull
.Lnext:
    mov.l   @(BOUND, r15), r0
    add     #-4, r14
    cmp/ge  r0, r14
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
    mov     r14, r5
    bsr     .Lbucket
    add     #2, r5
    bsr     .Lbucket
    mov     r14, r5
    mov     #0, r1
    mov     r14, r0
    mov.l   r1, @(r0, r8)
    bra     .Lnext
    mov.l   r1, @(r0, r10)

    ! the bucket at offset r5 of the heads and tails on to the chain; r0 .. r5, r7
.Lbucket:
    mov     r5, r0
    mov.w   @(r0, r8), r1
    mov.w   @(r0, r10), r2
    extu.w  r1, r1              ! the rooms' last made
    extu.w  r2, r2              ! the meshes'
    tst     r2, r2
    bf      .Lmeshes
    tst     r1, r1
    bt      .Lnone
    mov.w   @(r0, r9), r2
    extu.w  r2, r2              ! the rooms' first
    cmp/eq  r1, r2
    bt      .Lone
    ! one list's, r1 its last made, r2 its first: two when the last links to the first
.Lowns:
    FIELD   r1, r4
    mov.w   @r4, r0
    extu.w  r0, r0
    cmp/eq  r0, r2
    bf      .Lmany
    mov     r1, r0
    mov     r2, r1
    bra     .Ltwo
    mov     r0, r2
.Lmeshes:
    mov.w   @(r0, r11), r3
    extu.w  r3, r3              ! the meshes' first
    tst     r1, r1
    bf      .Lboth
    mov     r2, r1
    cmp/eq  r1, r3
    bt      .Lone
    bra     .Lowns
    mov     r3, r2
.Lboth:
    cmp/eq  r2, r3
    bf      .Lmany
    mov.w   @(r0, r9), r3
    extu.w  r3, r3
    cmp/eq  r1, r3
    bf      .Lmany
    ! two commands: r1 first unless r2 lies farther (r1 the rooms', or the first made)
.Ltwo:
    FIELD   r1, r3
    FIELD   r2, r4
    mov.w   @(28, r3), r0
    and     #PLACES - 1, r0
    mov     r0, r5
    mov.w   @(28, r4), r0
    and     #PLACES - 1, r0
    cmp/hi  r5, r0
    bt      1f
    mov.w   r1, @r13
    mov.w   r2, @r3
    rts
    mov     r4, r13
1:  mov.w   r2, @r13
    mov.w   r1, @r4
    rts
    mov     r3, r13

.Lone:                          ! r1 alone
    mov.w   r1, @r13
    FIELD   r1, r13
.Lnone:
    rts
    nop

    ! more: shared out by place, the meshes' first so that the rooms' come before them
.Lmany:
    mov     r5, r0
    mov.w   @(r0, r10), r1
    extu.w  r1, r1
    tst     r1, r1
    bt      4f
    mov.w   @(r0, r11), r2
    extu.w  r2, r2
    SHARE
4:  mov     r5, r0
    mov.w   @(r0, r8), r1
    extu.w  r1, r1
    tst     r1, r1
    bt      5f
    mov.w   @(r0, r9), r2
    extu.w  r2, r2
    SHARE
5:  mov     r15, r3             ! the places two at a time, the farthest first
    mov     #PLACES / 2, r4
6:  mov.l   @r3, r0
    tst     r0, r0
    bf      8f
7:  dt      r4
    bf/s    6b
    add     #4, r3
    rts
    nop
8:  extu.w  r0, r2              ! the nearer place's first
    swap.w  r0, r1
    extu.w  r1, r1              ! the farther's
    mov     #0, r0
    mov.l   r0, @r3             ! both empty again
    mov     r3, r7
    add     #LASTS, r7
    tst     r1, r1
    bt      9f
    mov.w   r1, @r13
    mov.w   @r7, r0
    extu.w  r0, r0
    FIELD   r0, r13
9:  tst     r2, r2
    bt      7b
    mov.w   r2, @r13
    mov.w   @(2, r7), r0
    extu.w  r0, r0
    FIELD   r0, r13
    bra     7b
    nop

