! Retail's Sound_Effect (060236e0) told to a ring, for tools/retailrun.py --sounds: its first
! twelve bytes (six pushes) are turned to a jump here, done here and gone on from. An entry,
! 12 bytes: the tick index's low half and flags and the sound (halfword, byte, byte), x / 4
! and z / 4 (halfwords; 0 with no place), y / 4 and the caller's return address / 4 less
! 0x06000000 (halfwords). `count` counts every call told, entry i is at i % 256. The sound
! sources' calls (SoundEffects, every tick) aren't told: retail's data lost the places.
! Only r0-r3 are used: Sound_Effect's arguments are r4-r6, the rest are the caller's.
    .section .text
    .global _start
_start:
    sts     pr,r0
    mov.l   sources,r1
    cmp/eq  r1,r0
    bt      done
    mova    count,r0
    mov     r0,r3
    mov.l   @r3,r1          ! the call's number
    mov     r1,r2
    add     #1,r2
    mov.l   r2,@r3
    extu.b  r1,r1
    mov     r1,r2
    shll    r2
    add     r1,r2
    shll2   r2              ! * 12
    mov.l   ring,r3
    add     r2,r3           ! the entry
    mov.l   index,r1
    mov.l   @r1,r0
    mov.w   r0,@(0,r3)
    mov     r6,r0
    mov.b   r0,@(2,r3)
    mov     r4,r0
    mov.b   r0,@(3,r3)
    mov     #0,r0
    tst     r5,r5
    bt/s    nowhere
    mov.w   r0,@(4,r3)
    mov.l   @r5,r0
    shlr2   r0
    mov.w   r0,@(4,r3)
    mov.l   @(8,r5),r0
    shlr2   r0
    mov.w   r0,@(6,r3)
    mov.l   @(4,r5),r0
    shlr2   r0
    bra     caller
    mov.w   r0,@(8,r3)
nowhere:
    mov.w   r0,@(6,r3)
    mov.w   r0,@(8,r3)
caller:
    sts     pr,r0
    shlr2   r0
    mov.w   r0,@(10,r3)
done:
    mov.l   back,r0
    mov.l   r8,@-r15
    mov.l   r9,@-r15
    mov.l   r10,@-r15
    mov.l   r11,@-r15
    mov.l   r12,@-r15
    jmp     @r0
    mov.l   r13,@-r15
    .align 2
back:    .long 0x060236ec
ring:    .long 0x00200200
index:   .long 0            ! the pad stub's index (the driver writes its address)
sources: .long 0            ! SoundEffects' return address (the driver's)
    .global count
count:   .long 0
