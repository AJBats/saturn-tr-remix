/* 0MAIN.BIN: loaded by the BIOS at 0x06004000 in high work RAM. */
OUTPUT_FORMAT("elf32-sh")
OUTPUT_ARCH(sh)
ENTRY(start)

MEMORY
{
    HWRAM (rwx) : ORIGIN = 0x06004000, LENGTH = 0x000FC000
    LWCODE (rwx) : ORIGIN = 0x002FF700, LENGTH = 0x800      /* common.h LOW_CODE_BYTES, under the trace's header */
}

SECTIONS
{
    /* The frame's hot code first, in a fixed order: what changes elsewhere
       can't move it in the cache, nor the frame's time with it: the
       renderer's assembly (faces, vertices, pose, the draw list, the walk)
       and C, the game's calls into it, then the lab's copy of the old
       renderer's (the game's way it measures against). C functions are in
       sections of their own (-ffunction-sections). */
    .text : {
        KEEP(*(.text.start))
        *facesroom.s.o(.text)
        *facesmesh.s.o(.text)
        *facesother.s.o(.text)
        *facesjoin.s.o(.text)
        *roomproject.s.o(.text)
        *meshproject.s.o(.text)
        *meshfeed.s.o(.text)
        *pose.s.o(.text)
        *draws.s.o(.text)
        *rooms.s.o(.text)
        /* The master's C that runs for every draw, together and in this order, at 0x300 into a 1 KB way of the
           cache (an offset in .text, which starts on a kilobyte): placed as the release measured fastest
           (tools/relmeasure.py, a fight in the flooded Cistern; 2026-12-30). Without it each change to the renderer's C moved
           these and the frame's time with them, up to half a millisecond. The gap before is zeros. Testing:
           make DRAW_CODE_AT=N tries another place. */
        . += ((DEFINED(DRAW_CODE_AT) ? DRAW_CODE_AT : 0x300) - .) & 0x3FF;
        *(.text._ZN6renderL14stagesTogether*)
        /* a function given its old size, so that what follows stays (a larger one is an error) */
        __frame_mesh = .;
        *(.text._ZN6render9frameMeshE*)
        *(.blockflags)
        . = __frame_mesh + 0x168;
        *(.text._ZN6render15frameMeshHinted*)
        *(.text._ZN6renderL16frameMeshNearCut*)
        *(.text._ZN6render13verticesDrawsE*)
        *(.text._ZN6render19verticesMeshesStart*)
        *(.text._ZN6render22verticesMeshesTryStart*)
        *(.text._ZN6render18verticesMeshesFeed*)
        *(.text._ZN6render17verticesCardShade*)
        *(.text._ZN6render15verticesCountOf*)
        *(.text._ZN6render16verticesInsideOf*)
        *(.text._ZN6render17verticesRoomFaces*)
        *(.text._ZN6render19verticesWobblePhase*)
        *(.text._ZN6renderL10jobWritten*)
        *(.text._ZN6renderL11meshNormals*)
        *(.text._ZN6renderL8seenFrom*)
        *(.text._ZN6render*)
        *(.text.*shadeTableMiss*)
        *(.text.*flush_c*)
        __render_model = .;
        *(.text._Z11renderModelPK*)
        *(.blockfaces)                   /* push blocks' small ones, in the room renderModel leaves */
        . = __render_model + 0x388;
        *(.text.*renderModel*)
        *(.text.*renderStatic*)
        *(.text.*renderSprite*)
        *(.text.*drawRoomObjects*)
        *(.text.startup.main)
        *gameflush.s.o(.text)
        *gamefaces.s.o(.text)
        *gamemeshxform.s.o(.text)
        *gamexform.s.o(.text)
        __hot_end = .;
        *bench/obj/*(.text .text.*)      /* a bench's, player and all: nothing moves its code (.fmvcode) */
        *(EXCLUDE_FILE(*fmvplay.cpp.o *cinepak.cpp.o) .text EXCLUDE_FILE(*fmvplay.cpp.o *cinepak.cpp.o) .text.*)
        *(.hue)                 /* what only hue rows take (faces.h HueShading), moving nothing */
        *(.itemsight)                    /* openlara/item.h floorHides: no code that runs each frame moved */
        *(.blockdraw)                    /* push blocks' own (renderer/blocks.cpp, saturn/blocks.cpp): after the
                                            code every frame runs, which they don't move */
        *(.slivers)                      /* room faces seen at a low angle, as two triangles (renderer/facesroom.s) */
        *(.eggstill)                     /* a waiting mutant egg's one mesh (saturn/render.cpp itemDrawn) */
        *(.unpause)                      /* the inventory's opening and closing (saturn/render.cpp): moves nothing */
        *(.floorsquare)                  /* the floor square Lara stands on (saturn/render.cpp, renderer/frame.cpp): moves nothing */
        *(.fly)                          /* FLY=1 builds' own (openlara/room.h, saturn/main.cpp) */
        KEEP(*(.measure .measure.*))     /* MEASURE=1 builds' own (saturn/measure): after all the code */
        __text_end = .;
    } > HWRAM

    /* on a 1 KB boundary (the cache's sets repeat every 1 KB): as code grows
       or shrinks, the data after it keeps its sets */
    .rodata ALIGN(1024) : {
        *bench/obj/*(.rodata .rodata.*)
        *(EXCLUDE_FILE(*fmvplay.cpp.o *cinepak.cpp.o) .rodata EXCLUDE_FILE(*fmvplay.cpp.o *cinepak.cpp.o) .rodata.*)
    } > HWRAM

    .init_array : {
        . = ALIGN(4);
        __init_array_start = .;
        KEEP(*(.ctors.65434))           /* priority 101: os.cpp lowCodeMove, fmv.cpp videoCodeStore, before all others */
        KEEP(*(SORT(.init_array.*)))
        KEEP(*(.init_array))
        KEEP(*(.ctors))
        __init_array_end = .;
    } > HWRAM

    .data : { *(.data .data.*) } > HWRAM

    /* the frame's height in the code (renderer/resfix.inc) */
    .resfix : {
        . = ALIGN(4);
        __resfix_start = .;
        KEEP(*(.resfix))
        __resfix_end = .;
    } > HWRAM

    /* Code that only the inventory runs, in low work RAM: slower to fetch, and there is room. The BIOS loads it where
       .bss starts, and it is moved before anything uses that (os.cpp lowCodeMove) */
    .lowcode : AT(__resfix_end) {
        __low_code_start = .;
        *(.lowcode)
        . = ALIGN(4);
        __low_code_end = .;
    } > LWCODE
    __low_code_load = LOADADDR(.lowcode);
    __bss_clear = __resfix_end + SIZEOF(.lowcode) + SIZEOF(.fmvcode);   /* crt0 clears from here, past the code the BIOS loaded; its movers clear the rest */
    ASSERT(__init_array_end - __init_array_start >= 8, "lowCodeMove isn't among the constructors")

    /* what lives from boot to power-off; the renderer's buffers come last, in .levelbss */
    .bss (NOLOAD) : {
        . = ALIGN(4);
        __bss_start = .;
        *(.bss._ZN6render12gStreamStatsE)      /* test builds' numbers, kept as the next level starts */
        EXCLUDE_FILE(*renderer/*.cpp.o) *(.bss .bss.*)
        *(COMMON)
        . = ALIGN(16);
    } > HWRAM

    /* The renderer's buffers (renderer/*.cpp), each level's and each frame's, are idle while a video plays:
       the video takes them and the high work RAM the level takes past them (os.cpp highReset), then zeroes
       them again, as at power-on (saturn/fmv.cpp fmvPlay) */
    .levelbss (NOLOAD) : {
        __levelbss_start = .;
        *(.bss .bss.*)
        *(.blockbss)
        . = ALIGN(4);
        __bss_end = .;
    } > HWRAM

    /* The PlayStation videos' player, over the renderer's buffers too: copied there for each video (saturn/fmv.cpp
       fmvPlay) from low work RAM, where it waits. The BIOS loads it after .lowcode, where .bss starts, and it is moved before
       anything uses that (videoCodeStore) */
    .fmvcode __levelbss_start : AT(__resfix_end + SIZEOF(.lowcode)) {
        __fmv_code_start = .;
        *fmvplay.cpp.o(.text .text.* .rodata .rodata.*)
        *cinepak.cpp.o(.text .text.* .rodata .rodata.*)
        *(.fmvcode)
        . = ALIGN(16);
        __fmv_code_end = .;
    }
    __fmv_code_load = LOADADDR(.fmvcode);
    PROVIDE(__fmv_store_bytes = 0);
    ASSERT(SIZEOF(.fmvcode) <= __fmv_store_bytes, "the video player outgrew its place in low work RAM (common.h VIDEO_CODE_BYTES)")
    ASSERT(SIZEOF(.fmvcode) == 0 || __init_array_end - __init_array_start >= 12, "videoCodeStore isn't among the constructors")

    /* tables a video needs while it plays (cinepak.h FMV_TABLE), filled again for each: after its code, its picture
       after them */
    .fmvbss __fmv_code_end (NOLOAD) : {
        *(.fmvbss .fmvbss.*)
        . = ALIGN(16);
        __fmvbss_end = .;
    }

    __stack_top = ORIGIN(HWRAM) + LENGTH(HWRAM);

    /* the master's stack grows down from the top into what bss leaves: it
       went 780 bytes deep through boot, a level's load, play and the
       inventory (Mednafen, 2026-10-27, HW_LOG build) */
    ASSERT(__stack_top - __bss_end >= 0x1000, "less than 4 KB of high work RAM left for the master's stack")

    /* a PlayStation video's picture past its tables, the master's 8 KB
       stack kept (saturn/fmv.cpp playStream); 0 in a build that doesn't ask */
    PROVIDE(__fmv_picture_bytes = 0);
    ASSERT(__stack_top - 0x2000 - ALIGN(__fmvbss_end, 16) >= __fmv_picture_bytes,
           "no room for a PlayStation video's picture (saturn/fmv.cpp)")

    /DISCARD/ : { *(.comment) *(.eh_frame) *(.eh_frame_hdr) }
}
