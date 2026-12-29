! The frame's height in the code: assembled for 224 lines, each place that
! holds it recorded with its kind in .resfix, which render.cpp renderLines
! rewrites for 240, or a PAL Saturn's 256 (the same kinds there). RES goes
! just before the instruction or constant.
! An 8-bit immediate is signed: 256 lines' half is -128 there, so the adds of
! it are recorded too (RES_SIGN) and become subs.
    .equ    RES_HALF7,      0       ! an instruction's 8-bit immediate: the height / 2, 127 at the most
    .equ    RES_HALF8,      1       ! ... the height / 2, -128 at 256 lines
    .equ    RES_QUARTER8,   2       ! ... the height / 4 (shll2 after)
    .equ    RES_LOW8,       3       ! ... the height's low 8 bits (extu.b after); 1 at 256 lines, that a swap.b
    .equ    RES_HALF4_8,    4       ! ... the height / 2 - 4
    .equ    RES_LAST8,      5       ! ... the height - 1, its low 8 bits (extu.b after)
    .equ    RES_WORD,       6       ! a .word: the height
    .equ    RES_HALF_WORD,  7       ! ... the height / 2
    .equ    RES_HOLD_WORD,  8       ! ... the height + 128 (faces.cpp OFF_FRAME_MAX)
    .equ    RES_EDGE,       9       ! a .long: (the height + 1) << 16, less 1
    .equ    RES_HALF_HIGH,  10      ! ... the height / 2 << 16
    .equ    RES_CENTRE,     11      ! ... FRAME_WIDTH / 2 << 16 | the height / 2

    ! instructions, as they stand but at 256 lines:
    .equ    RES_SIGN,       12      ! an add there a sub, a sub an add, an extu.b a swap.b
    .equ    RES_BRANCH,     13      ! a bt/s there a bf/s
    .equ    RES_SHIFT,      14      ! a shll there a shll8
    .equ    RES_DOUBLED8,   15      ! an 8-bit immediate: the height / 2, 1 at 256 lines (RES_SHIFT after)

    .macro  RES kind
    .pushsection .resfix, "a"
    .long   97531f + ((\kind) << 28)
    .popsection
97531:
    .endm
