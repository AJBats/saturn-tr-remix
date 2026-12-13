! Interrupt entry points registered with the BIOS (BIOS_SET_SINT).
!
! The BIOS dispatcher calls these as subroutines (they return with rts) and
! does not save the caller-saved registers, so the entries do, then call the
! C handlers with the stack holding all that (crash.cpp reads the interrupted
! context from it).

    .macro IRQ_ENTRY name, handler
    .text
    .align 2
    .global \name
\name:
    mov.l   r0, @-r15
    mov.l   r1, @-r15
    mov.l   r2, @-r15
    mov.l   r3, @-r15
    mov.l   r4, @-r15
    mov.l   r5, @-r15
    mov.l   r6, @-r15
    mov.l   r7, @-r15
    sts.l   pr, @-r15
    sts.l   mach, @-r15
    sts.l   macl, @-r15
    stc.l   gbr, @-r15

    mov.l   1f, r0
    jsr     @r0
    mov     r15, r4

    ldc.l   @r15+, gbr
    lds.l   @r15+, macl
    lds.l   @r15+, mach
    lds.l   @r15+, pr
    mov.l   @r15+, r7
    mov.l   @r15+, r6
    mov.l   @r15+, r5
    mov.l   @r15+, r4
    mov.l   @r15+, r3
    mov.l   @r15+, r2
    mov.l   @r15+, r1
    rts
    mov.l   @r15+, r0

    .align 2
1:  .long \handler
    .endm

! The sampling profiler's timer interrupt (debug.cpp, HW_LOG builds), straight
! from the vector table: profileHandler with the interrupted PC, then rte.
    .text
    .align 2
    .global _profileEntry
_profileEntry:
    mov.l   r0, @-r15
    mov.l   r1, @-r15
    mov.l   r2, @-r15
    mov.l   r3, @-r15
    mov.l   r4, @-r15
    mov.l   r5, @-r15
    mov.l   r6, @-r15
    mov.l   r7, @-r15
    sts.l   pr, @-r15
    sts.l   mach, @-r15
    sts.l   macl, @-r15
    stc.l   gbr, @-r15

    mov.l   2f, r0
    jsr     @r0
    mov.l   @(48, r15), r4      ! the exception frame's PC

    ldc.l   @r15+, gbr
    lds.l   @r15+, macl
    lds.l   @r15+, mach
    lds.l   @r15+, pr
    mov.l   @r15+, r7
    mov.l   @r15+, r6
    mov.l   @r15+, r5
    mov.l   @r15+, r4
    mov.l   @r15+, r3
    mov.l   @r15+, r2
    mov.l   @r15+, r1
    mov.l   @r15+, r0
    rte
    nop

    .align 2
2:  .long _profileHandler
    .weak _profileHandler       ! HW_LOG builds only, which alone install the entry

    IRQ_ENTRY _vblankInEntry, _vblankInHandler
    IRQ_ENTRY _vblankOutEntry, _vblankOutHandler
    IRQ_ENTRY _spriteEndEntry, _spriteEndHandler
    IRQ_ENTRY _dspEndEntry, _dspEndHandler

! CPU exceptions, on either CPU: crashException with the exception frame (PC,
! SR), PR, the vector and whether it is the slave. It doesn't return.
    .macro EXC_ENTRY name, vector, slave
    .text
    .align 2
    .global \name
\name:
    mov     r15, r4
    sts     pr, r5
    mov     #\vector, r6
    mov.l   1f, r0
    jmp     @r0
    mov     #\slave, r7
    .align 2
1:  .long _crashException
    .endm

    EXC_ENTRY _crashIllegalEntry, 4, 0
    EXC_ENTRY _crashSlotEntry, 6, 0
    EXC_ENTRY _crashAddressEntry, 9, 0
    EXC_ENTRY _crashDmaEntry, 10, 0
    EXC_ENTRY _crashSlaveIllegalEntry, 4, 1
    EXC_ENTRY _crashSlaveSlotEntry, 6, 1
    EXC_ENTRY _crashSlaveAddressEntry, 9, 1
    EXC_ENTRY _crashSlaveDmaEntry, 10, 1

! Slave CPU entry after SMPC SSHON (the BIOS has set its stack): mask
! interrupts, point GBR at its CpuState (common.h), then run slaveMain.
    .global _slaveEntry
    .align 2
_slaveEntry:
    mov.l   1f, r0
    ldc     r0, sr
    mov.l   3f, r0
    ldc     r0, gbr
    mov.l   2f, r0
    jmp     @r0
    nop

    .align 2
1:  .long 0xF0
2:  .long _slaveMain
3:  .long _gSlaveState

! Slave interrupts that may arrive before slaveEntry masks them.
    .global _slaveIgnoreIrq
    .align 2
_slaveIgnoreIrq:
    rte
    nop

! Timer 0 (system.cpp atLines, onLine), straight from the vector table: the plane's fog change due
! written to colour offset A before anything else, in the hblank before its line, with the offsets
! screen.cpp keeps for its steps, then the next one's T0C. The rest through lineHandler: onLine's
! call, after the field's changes; a change whose line has come before its interrupt could meet it.
! Taking an interrupt masks all of the SCU's, which the BIOS's dispatcher puts back as it returns:
! so does this, from the mask the BIOS keeps.
! gLineFog: +0 the change due (system.h LineFog: line, red, greenBlue), +4 the field's end, +8 T0C
! for onLine's call.
    .text
    .align 2
    .global _lineEntry
_lineEntry:
    mov.l   r0, @-r15
    mov.l   r1, @-r15
    mov.l   r2, @-r15
    mov.l   r3, @-r15
    mov.l   r4, @-r15
    mov.l   .Lline_fog, r3
    mov.l   @r3, r2
    mov.l   @(4, r3), r0
    cmp/hs  r0, r2
    bt      .Lline_handler      ! the field's changes done: onLine's
    mov.b   @(1, r2), r0        ! red's steps
    mov.l   .Lline_offsets, r1
    add     r0, r0
    mov.w   @(r0, r1), r4
    mov.b   @(2, r2), r0        ! green and blue's
    add     r0, r0
    mov.w   @(r0, r1), r0
    mov.l   .Lline_coar, r1
    mov.w   r4, @r1             ! COAR
    mov.w   r0, @(2, r1)        ! COAG
    mov.w   r0, @(4, r1)        ! COAB
    mov.l   .Lline_steps, r1    ! the steps shown, for screen.cpp's fades
    mov.b   @(1, r2), r0
    mov.b   r0, @r1
    mov.b   @(2, r2), r0
    mov.b   r0, @(1, r1)
    add     #3, r2              ! the next change
    mov.l   r2, @r3
    mov.l   @(4, r3), r0
    cmp/hs  r0, r2
    bt      1f
    mov.b   @r2, r4
    extu.b  r4, r4              ! its line
    mov     r4, r0
    add     #1, r0              ! T0C met in the hblank before it (system.cpp LINE_COUNT_FROM)
    mov.l   .Lline_t0c, r1
    mov.l   r0, @r1
    mov.l   .Lline_exten, r1    ! its line come already (this one late): the timer won't meet it
    mov.w   @r1, r0             ! latches VCNT
    mov.w   @(8, r1), r0
    mov.w   .Lline_vmask, r1
    and     r1, r0
    add     #1, r0
    cmp/hs  r4, r0
    bt      .Lline_handler
    bra     2f
    nop
1:  mov.l   @(8, r3), r0        ! onLine's
    mov.l   .Lline_t0c, r1
    mov.l   r0, @r1
2:  mov.l   .Lline_mask, r1     ! the SCU masks every interrupt as it gives one: back to the BIOS's mask
    mov.l   @r1, r0
    mov.l   .Lline_ims, r1
    mov.l   r0, @r1
    mov.l   @r15+, r4
    mov.l   @r15+, r3
    mov.l   @r15+, r2
    mov.l   @r15+, r1
    mov.l   @r15+, r0
    rte
    nop

.Lline_handler:
    mov.l   .Lline_mask, r1     ! the BIOS's mask first, so that a vblank's interrupt can come meanwhile
    mov.l   @r1, r0
    mov.l   .Lline_ims, r1
    mov.l   r0, @r1
    mov.l   r5, @-r15
    mov.l   r6, @-r15
    mov.l   r7, @-r15
    sts.l   pr, @-r15
    sts.l   mach, @-r15
    sts.l   macl, @-r15
    stc.l   gbr, @-r15
    mov.l   .Lline_c, r0
    jsr     @r0
    nop
    ldc.l   @r15+, gbr
    lds.l   @r15+, macl
    lds.l   @r15+, mach
    lds.l   @r15+, pr
    mov.l   @r15+, r7
    mov.l   @r15+, r6
    bra     2b
    mov.l   @r15+, r5

    .align 1
.Lline_vmask:   .word 0x01FF
    .align 2
.Lline_fog:     .long _gLineFog
.Lline_offsets: .long _gPlaneOffsets
.Lline_steps:   .long _gPlaneSteps
.Lline_coar:    .long 0x25F80114
.Lline_t0c:     .long 0x25FE0090
.Lline_exten:   .long 0x25F80002
.Lline_mask:    .long 0x26000348    ! the BIOS's SCU mask as it stands (SBL's SYS_GETSCUIM), past the cache
.Lline_ims:     .long 0x25FE00A0    ! SCU IMS
.Lline_c:       .long _lineHandler
