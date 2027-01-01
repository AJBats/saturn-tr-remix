// A measuring build laid out as the release is (make MEASURE=1, tools/hwtest.sh with MEASURE=1): the frame's own
// counters, which every build keeps in gStats, summed over a window of frames and shown on a report screen that
// tools/relmeasure.py reads off a picture.
//
// Nothing of the game moves for it. Its code and data sit in their own sections after all the program's code
// (saturn.ld .measure), so every function is where the release has it and the data after the code move by whole
// kilobytes (.rodata starts on a kilobyte), which keeps each of their lines in the same place in the cache. It is
// reached only through the linker's --wrap of three functions other files call, so the game's code is the
// release's byte for byte but for the words that name them:
//   vblankInHandler   each vertical blank: the counters of a frame that ended since the last
//   fmvPicture        the title's first picture: the boot goes to MEASURE_LEVEL instead, as a release build starts
//                     a level (no START_LEVEL code), the level packed with the spot's start (hwtest.sh)
//   fmvPlay           the title's videos, skipped
//   padButtons        MEASURE_PAD only: the pad held for her, so that a spot she must swim to is measured (kPad)
// MEASURE_TALL (0 or 1) sets the Graphics item's Resolution, whatever the player's save says.
// MEASURE_NODRAW=1: VDP1 stops at each list's first command from MEASURE_FROM - 100 on, everything else as it was: the
// CPUs' own times, whole, where VDP1 is what holds the frame back.
// Lara's heading is set once her first frame is drawn (MEASURE_YAW, as START_YAW does before it).
//
// gStats holds a frame's numbers from its end (main.cpp gStats.frames++) until the next frame's flush starts, far
// longer than the vertical blank between.
#include <stdint.h>

#include "../system.h"
#include "../crash.h"
#include "../hw.h"
#include "../input.h"
#include "measure_probe.h"      // build/gen: MEASURE_LEVEL_ID, MEASURE_YAW_AT, MEASURE_LEVEL_SIZE

#ifndef MEASURE_FROM
#define MEASURE_FROM    300     // frames drawn before the window
#endif
#ifndef MEASURE_FRAMES
#define MEASURE_FRAMES  1800    // frames summed (a minute at 30 a second)
#endif

static_assert(MEASURE_LEVEL_SIZE == 4, "gLevelID is an int-sized enum");

#define CODE __attribute__((section(".measure"), noinline))
#define DATA __attribute__((section(".measure.data")))
#define CONST __attribute__((section(".measure.const")))

enum
{
    M_FRAMES, M_VBLANKS, M_MISSED, M_UPDATE, M_RENDER, M_VDP1WAIT, M_SLAVEWAIT, M_SLAVEWORK, M_VDP1DRAWN,
    M_FACES, M_MESHES, M_ROOMS, M_MOST, M_LEVEL, M_MAGIC, M_COUNT
};

DATA static uint32_t gSums[M_COUNT];
DATA static uint32_t gLast;
DATA static uint32_t gVblankFrom;
DATA static uint32_t gTookBoot;
DATA static uint32_t gTurned;

// labels as crashReport takes them: capitals and digits
CONST static const char kFrames[] = "FRAMES";
CONST static const char kVblanks[] = "VBLANKS";
CONST static const char kMissed[] = "MISSED";
CONST static const char kUpdate[] = "UPDATE";
CONST static const char kRender[] = "RENDER";
CONST static const char kVdp1Wait[] = "VDP1WAIT";
CONST static const char kSlaveWait[] = "SLAVEWAIT";
CONST static const char kSlaveWork[] = "SLAVEWORK";
CONST static const char kVdp1Drawn[] = "VDP1DRAWN";
CONST static const char kFaces[] = "FACES";
CONST static const char kMeshes[] = "MESHES";
CONST static const char kRooms[] = "ROOMS";
CONST static const char kMost[] = "MOST";
CONST static const char kLevel[] = "LEVEL";
CONST static const char kMagic[] = "MAGIC";
CONST static const char* const kLabels[M_COUNT] = {
    kFrames, kVblanks, kMissed, kUpdate, kRender, kVdp1Wait, kSlaveWait, kSlaveWork, kVdp1Drawn,
    kFaces, kMeshes, kRooms, kMost, kLevel, kMagic
};
CONST static const char kTitle[] = "Release layout measure";

// the game's, declared here without its headers
extern int32_t gLevelID;
extern uint8_t* players[];
extern uint8_t gResolutionTall;

// the linker's names for the wrapped functions and their wraps
extern "C" void __real_vblankInHandler(const uint32_t* irqStack);
extern "C" void __wrap_vblankInHandler(const uint32_t* irqStack);
extern "C" void __real__Z7fmvPlayPKcb(const char* name, bool skippable);
extern "C" void __wrap__Z7fmvPlayPKcb(const char* name, bool skippable);
extern "C" void __wrap__Z10fmvPicturePKcii(const char* name, int width, int frames);

// the real fmvPicture kept, by its address held here: --gc-sections would drop it, called from nowhere now, and
// move the code after it
extern "C" void __real__Z10fmvPicturePKcii(const char* name, int width, int frames);
DATA static void (*volatile gKeepPicture)(const char*, int, int) = __real__Z10fmvPicturePKcii;

CODE void __wrap__Z10fmvPicturePKcii(const char*, int, int)
{
    gLevelID = MEASURE_LEVEL_ID;
    gTookBoot = 1;
}

CODE void __wrap__Z7fmvPlayPKcb(const char* name, bool skippable)
{
    if (!gTookBoot) {
        __real__Z7fmvPlayPKcb(name, skippable);
    }
}

#ifdef MEASURE_PAD
#ifndef MEASURE_PAD_FROM
#define MEASURE_PAD_FROM 150    // frames drawn before the first button
#endif
extern "C" uint16_t __wrap__Z10padButtonsv();
extern "C" uint16_t __real__Z10padButtonsv();
DATA static uint16_t (*volatile gKeepPad)() = __real__Z10padButtonsv;     // kept as fmvPicture is

// Buttons and the vertical blanks they are held for, the last ones to the end. Tihocan's flooded hall (LEVEL7B,
// from 105@17000:4500:78336 facing 0x4000): 1 up to the surface and on to the platform's ledge, UP held there;
// 2 the same, then out of the water and a few steps on, standing; 3 up to the surface and treading there, moved
// to MEASURE_X, MEASURE_Z (anywhere on the water, her heading MEASURE_YAW) a step at a time, her room following,
// and with MEASURE_Z2 back and forth from there to it at a swim's pace, so that the camera is always on the move;
// 4 for a start out of the water beside it (90@23040:3840:81408, START_TRIGGER=73 there waking the centaur): moved
// over it as 3 does, her fall and dive, up to the surface and treading, her health kept;
// 5 her guns drawn where she stands, the health bar shown with them; 6 look held from the start's place, down for
// MEASURE_LOOK vertical blanks first; 7 the same, up; 8 the inventory opened with every gun and both medipacks, and
// turned one item on every 2.1 s (MEASURE_RING=0: its items in the old order, by their faces' own buckets)
CONST static const struct { uint16_t buttons, vblanks; } kPad[] = {
#if MEASURE_PAD == 4
    { 0, 260 }, { PAD_DOWN, 100 }, { PAD_A, 0 }     // held until she is up
#elif MEASURE_PAD == 5
    { PAD_C, 8 }, { 0, 0 }
#elif MEASURE_PAD == 6
    { PAD_Y, 6 }, { PAD_Y | PAD_UP, MEASURE_LOOK }, { PAD_Y, 0 }
#elif MEASURE_PAD == 7
    { PAD_Y, 6 }, { PAD_Y | PAD_DOWN, MEASURE_LOOK }, { PAD_Y, 0 }
#elif MEASURE_PAD == 8
    { PAD_START, 6 }, { 0, 0 }
#else
    { PAD_DOWN, 24 }, { PAD_A, 50 }, { 0, 80 },
#if MEASURE_PAD == 1
    { PAD_UP, 0 }
#elif MEASURE_PAD == 3
    { 0, 0 }
#else
    { PAD_UP, 130 }, { 0, 2 }, { PAD_B | PAD_UP, 20 }, { PAD_B, 20 }, { 0, 120 }, { PAD_UP, 60 }, { 0, 0 }
#endif
#endif
};
DATA static uint32_t gPadFrom;      // the vertical blank of the first button, 0 before it

// The game's read, on either CPU
CODE uint16_t __wrap__Z10padButtonsv()
{
    const uint32_t from = *(volatile uint32_t*)&gPadFrom;
    if (!from)
        return 0;
    uint32_t t = gVblankCount - from;
#if MEASURE_PAD == 8
    if (t >= 128)
        return (t & 127) < 6 ? PAD_RIGHT : 0;
#endif
    const auto* p = kPad;
    while (p->vblanks && t >= p->vblanks) {
        t -= p++->vblanks;
    }
#if MEASURE_PAD == 4
    if (p->buttons == PAD_A && *(volatile int32_t*)(uint32_t(players[0] + 12) | 0x20000000) < 4200)
        return 0;
#endif
    return p->buttons;
}
#endif

#if MEASURE_PAD == 8
extern uint8_t inventory[];     // its counts of each item, 16 bits, from byte 8
#ifdef MEASURE_RING
namespace render { extern const uint8_t* gRingOrders; }
#endif

CODE static void measureItems()
{
    volatile uint16_t* const counts = (volatile uint16_t*)(uint32_t(inventory + 8) | 0x20000000);
    counts[11] = counts[13] = counts[15] = counts[17] = counts[19] = counts[20] = 1;    // SLOT_PISTOLS and on
}
#endif

#if MEASURE_PAD == 3 || MEASURE_PAD == 4
#define MOVE_FROM   170     // vertical blanks after the first button
#define MOVE_EVERY  8       // vertical blanks a step
#define MOVE_STEP   900
#define MOVES       (MEASURE_PAD == 4 ? 80 : 12)
#define HEALTH_AT   44      // and her health
#define SWIM        128     // vertical blanks from one end to the other, a power of two
#define POS_AT      8       // Lara's x, y, z in her item

CODE static int32_t moveTo(int32_t from, int32_t to)
{
    const int32_t d = to - from;
    return from + (d > MOVE_STEP ? MOVE_STEP : d < -MOVE_STEP ? -MOVE_STEP : d);
}

CODE static void measureMove()
{
    const uint32_t t = gVblankCount - gPadFrom;
    if (!gPadFrom || t < MOVE_FROM)
        return;
#if MEASURE_PAD == 4
    *(volatile int16_t*)(uint32_t(players[0] + HEALTH_AT) | 0x20000000) = 1000;
#endif
#ifdef MEASURE_Z2
    if (t > MOVE_FROM + MOVE_EVERY * MOVES)
    {
        const int32_t there = int32_t(t & (2 * SWIM - 1)), n = there < SWIM ? there : 2 * SWIM - there;
        *(volatile int32_t*)(uint32_t(players[0] + POS_AT + 8) | 0x20000000) = MEASURE_Z + (MEASURE_Z2 - MEASURE_Z) * n / SWIM;
        return;
    }
#endif
    if (t > MOVE_FROM + MOVE_EVERY * MOVES || (t - MOVE_FROM) % MOVE_EVERY)
        return;
    volatile int32_t* const pos = (volatile int32_t*)(uint32_t(players[0] + POS_AT) | 0x20000000);    // the slave may have it cached
    pos[0] = moveTo(pos[0], MEASURE_X);
    pos[2] = moveTo(pos[2], MEASURE_Z);
    *(volatile int16_t*)(uint32_t(players[0] + MEASURE_YAW_AT) | 0x20000000) = int16_t(MEASURE_YAW);
}
#endif

CODE static void measureFrame()
{
    const uint32_t master = gStats.updateTicks + gStats.renderTicks;
    gSums[M_FRAMES]++;
    gSums[M_UPDATE] += gStats.updateTicks;
    gSums[M_RENDER] += gStats.renderTicks;
    gSums[M_VDP1WAIT] += gStats.waitTicks;
    gSums[M_SLAVEWAIT] += gStats.slaveWaitTicks;
    gSums[M_SLAVEWORK] += gStats.slaveWorkTicks;
    gSums[M_VDP1DRAWN] += gStats.vdp1Ticks;      // a list's start to its end interrupt: the last drawn
    gSums[M_FACES] += gStats.faces;
    gSums[M_MESHES] += gStats.meshes;
    gSums[M_ROOMS] += gStats.rooms;
    if (master > gSums[M_MOST]) {
        gSums[M_MOST] = master;
    }
}

CODE void __wrap_vblankInHandler(const uint32_t* irqStack)
{
    __real_vblankInHandler(irqStack);
#if MEASURE_PAD == 3 || MEASURE_PAD == 4
    measureMove();
#endif
#if MEASURE_PAD == 8 && defined(MEASURE_RING) && !MEASURE_RING
    *(const uint8_t* volatile*)(uint32_t(&render::gRingOrders) | 0x20000000) = nullptr;
#endif
    const uint32_t frames = gStats.frames;
#ifdef MEASURE_TALL
    if (frames < MEASURE_FROM) {
        gResolutionTall = MEASURE_TALL;
    }
#endif
#ifdef MEASURE_PAD
    if (!gPadFrom && frames >= MEASURE_PAD_FROM) {
#if MEASURE_PAD == 8
        measureItems();
#endif
        gPadFrom = gVblankCount;
    }
#endif
    if (frames == gLast)
        return;
#ifdef MEASURE_YAW
    if (!gTurned && players[0])
    {
        *(int16_t*)(players[0] + MEASURE_YAW_AT) = int16_t(MEASURE_YAW);
        gTurned = 1;
    }
#endif
    if (frames - gLast > 1 && gLast >= MEASURE_FROM) {
        gSums[M_MISSED] += frames - gLast - 1;
    }
    gLast = frames;
#ifdef MEASURE_NODRAW
    if (frames >= MEASURE_FROM - 100) {
        ((volatile vdp1_cmd_t*)VDP1_VRAM)[2].ctrl = CMD_END;    // the local coordinates' slot (render.cpp renderInit)
    }
#endif
    if (frames == MEASURE_FROM)
    {
        gVblankFrom = gVblankCount;
        return;
    }
    if (frames <= MEASURE_FROM)
        return;
    measureFrame();
    if (frames >= MEASURE_FROM + MEASURE_FRAMES)
    {
        gSums[M_VBLANKS] = gVblankCount - gVblankFrom;
        gSums[M_LEVEL] = uint32_t(gLevelID);    // the level measured: a check that the spot's build went where it should
        gSums[M_MAGIC] = 0x4D454153;     // "MEAS"
        crashReport(RGB(4, 10, 4), kTitle, kLabels, gSums, M_COUNT);
    }
}
