! The copy bench's plain loop (bench.cpp).

    .text
    .align 2

! void kCopyLongs(const void* src, void* dst, uint32 longs)
!   longs longwords (a multiple of 4) from src to dst, both through the cache:
!   a line fill for each 16 bytes read, a bus write for each longword stored
    .global _kCopyLongs
_kCopyLongs:
    shlr2   r6
1:  mov.l   @r4+, r0
    mov.l   @r4+, r1
    mov.l   @r4+, r2
    mov.l   @r4+, r3
    mov.l   r0, @r5
    mov.l   r1, @(4, r5)
    mov.l   r2, @(8, r5)
    mov.l   r3, @(12, r5)
    dt      r6
    bf/s    1b
    add     #16, r5
    rts
    nop
