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
// Lara's heading is set once her first frame is drawn (MEASURE_YAW, as START_YAW does before it).
//
// gStats holds a frame's numbers from its end (main.cpp gStats.frames++) until the next frame's flush starts, far
// longer than the vertical blank between.
#include <stdint.h>

#include "../system.h"
#include "../crash.h"
#include "../hw.h"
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
    M_FRAMES, M_VBLANKS, M_MISSED, M_UPDATE, M_RENDER, M_VDP1WAIT, M_SLAVEWAIT, M_SLAVEWORK, M_SLAVEIDLE,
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
CONST static const char kSlaveIdle[] = "SLAVEIDLE";
CONST static const char kFaces[] = "FACES";
CONST static const char kMeshes[] = "MESHES";
CONST static const char kRooms[] = "ROOMS";
CONST static const char kMost[] = "MOST";
CONST static const char kLevel[] = "LEVEL";
CONST static const char kMagic[] = "MAGIC";
CONST static const char* const kLabels[M_COUNT] = {
    kFrames, kVblanks, kMissed, kUpdate, kRender, kVdp1Wait, kSlaveWait, kSlaveWork, kSlaveIdle,
    kFaces, kMeshes, kRooms, kMost, kLevel, kMagic
};
CONST static const char kTitle[] = "Release layout measure";

// the game's, declared here without its headers
extern int32_t gLevelID;
extern uint8_t* players[];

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

CODE static void measureFrame()
{
    const uint32_t master = gStats.updateTicks + gStats.renderTicks;
    gSums[M_FRAMES]++;
    gSums[M_UPDATE] += gStats.updateTicks;
    gSums[M_RENDER] += gStats.renderTicks;
    gSums[M_VDP1WAIT] += gStats.waitTicks;
    gSums[M_SLAVEWAIT] += gStats.slaveWaitTicks;
    gSums[M_SLAVEWORK] += gStats.slaveWorkTicks;
    gSums[M_SLAVEIDLE] += gStats.slaveIdleTicks;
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
    const uint32_t frames = gStats.frames;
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
