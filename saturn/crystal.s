! The save crystal's texels a row of a face (render.cpp crystalFace): count
! bytes (at least one), each two texels of the ring, the left in the high half.
!
! void crystalRowAsm(uint8* out, const uint8* ring, uint32 uv, int32 duv, int32 count)
!
! uv: v 9.7 in the high half, u 7.9 in the low (the ring 128 texels round, so
! u wraps by itself; a wrap carries 1/128 of a row into v, which the caller's
! margin keeps within the ring); duv: a texel's step, packed the same way.
! The texel at uv: ring[v_int * 128 + u_int]: swap.w brings v_int * 128 low
! (under the mask), swap.b u_int * 2 (and the next bit). Each texel is a byte
! (colour 0 .. 15).

    .text
    .align 2
    .global _crystalRowAsm
    .type   _crystalRowAsm, @function
_crystalRowAsm:
    mov.l   r8, @-r15
    mov.l   @(4,r15), r8            ! count (the fifth argument, above the saved r8)
    mov.l   r9, @-r15
    mov.l   .Lrows, r9
1:
    swap.w  r6, r0
    and     r9, r0                  ! v_int * 128
    swap.b  r6, r1
    extu.b  r1, r1
    shlr    r1                      ! u_int
    or      r1, r0
    mov.b   @(r0,r5), r2            ! the left texel
    add     r7, r6
    swap.w  r6, r0
    and     r9, r0
    swap.b  r6, r1
    extu.b  r1, r1
    shlr    r1
    or      r1, r0
    mov.b   @(r0,r5), r3            ! the right
    shll2   r2
    shll2   r2
    or      r3, r2
    add     r7, r6
    mov.b   r2, @r4
    dt      r8
    bf/s    1b
    add     #1, r4
    mov.l   @r15+, r9
    rts
    mov.l   @r15+, r8

    .align 2
.Lrows:
    .long   0x0000FF80
    .size   _crystalRowAsm, . - _crystalRowAsm
