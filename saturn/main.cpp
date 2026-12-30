// Saturn platform entry: hardware setup, then OpenLara's game loop.

#include "game.h"
#include "cd.h"
#include "crash.h"
#include "debug.h"
#include "fmv.h"
#include "hw.h"
#include "input.h"
#include "render.h"
#include "screen.h"
#include "slave.h"
#include "sound.h"
#include "system.h"
#include "trace.h"
#include "overlay.h"

// make START_LEVEL=LVL_TR1_2 ... starts in a level, for testing
#ifndef START_LEVEL
    #define START_LEVEL LVL_TR1_TITLE
#endif

int32 fps;

#ifdef TICK_REPLAY
// make REPLAY=FILE (tools/replay.py): the pad's keys from FILE, a tick at a
// time, and one tick a frame however long a frame takes, so the game runs as
// the host's (host/host.cpp) and a run made there plays the same here.
#include "replay.h"     // REPLAY_LEVEL, REPLAY_NEW_GAME, kReplay[]: ticks, keys ... 0

struct ReplayCursor
{
    uint32 at;          // the pair holding tick first..
    uint32 first;
};
ReplayCursor gReplayMaster, gReplaySlave;
static uint32 gReplayTick;      // the master's: the tick this frame updates
static uint32 gReplayNext;      // the tick of the slave's update a frame ahead
ReplayRec gReplayRing[64];      // the game after each tick, at gReplayRing[tick & 63]
#if defined(HW_LOG) && defined(HW_TRACE_AT)
bool gReplayTraced;             // debug.h
#endif
// A replay with a takeover (tools/replay.py): from tick REPLAY_TAKEOVER the pad plays, at the game's own pace,
// Lara invincible in a debug build. debug.h: the overlay's chords back then.
bool gReplayLive;

#ifdef REPLAY_WINDOW
// A replay too long to compile in: pair p at pair p % REPLAY_WINDOW of
// kReplay, the pairs from the master's cursor on kept written by the test's
// driver (tools/replaycheck.py), read uncached.
static uint32 replayWord(uint32 i)
{
    return *(volatile uint16*)uncached(&kReplay[i % (REPLAY_WINDOW * 2)]);
}

// A driver that starts the run at one of its levels (tools/perfsoak.py) stops
// here, before the game starts, and writes gReplayCarry (game.h).
extern "C" void __attribute__((noinline)) replayCarryPoint()
{
    asm volatile("");
}
#elif defined(REPLAY_COMPACT)
// Pairs as bytes, the keys by their place in kReplayKeys.
static uint32 replayWord(uint32 i)
{
    const uint32 b = kReplay[i];
    return (i & 1) ? kReplayKeys[b] : b;
}
#else
static uint32 replayWord(uint32 i)
{
    return kReplay[i];
}
#endif

// A tick's keys; each CPU asks for ticks in order.
static uint32 replayKeys(ReplayCursor &c, uint32 tick)
{
    uint32 ticks;
    while ((ticks = replayWord(c.at * 2)) && tick >= c.first + ticks)
    {
        c.first += ticks;
        c.at++;
    }
    return ticks ? replayWord(c.at * 2 + 1) : 0;
}

static LevelID replayLevel()
{
    for (int32 i = 0; i < LVL_MAX; i++)
    {
        const char* name = (const char*)gLevelInfo[i].data;
        if (name && !strcmp(name, REPLAY_LEVEL))
            return LevelID(i);
    }
    return LVL_TR1_1;
}

#ifndef REPLAY_WINDOW
// Rows of text for the screen, for a run nobody drives (the Saturn).
static __attribute__((unused)) char* reportText(char* p, const char* text)
{
    while (*text) {
        *p++ = *text++;
    }
    *p = 0;
    return p;
}

static __attribute__((unused)) char* reportNumber(char* p, const char* name, int32 value)
{
    p = reportText(p, name);
    uint32 v = value < 0 ? uint32(-value) : uint32(value);
    if (value < 0) {
        *p++ = '-';
    }
    char digits[10];
    int32 n = 0;
    do {
        digits[n++] = char('0' + v % 10);
        v /= 10;
    } while (v);
    while (n) {
        *p++ = digits[--n];
    }
    *p = 0;
    return p;
}
#endif

#if !defined(REPLAY_WINDOW) && !defined(REPLAY_SAMPLES)
// The replay's end, for a run nobody drives (the Saturn): after its last tick the game stops and the screen
// reads how long it took and where it left the game, to set beside another build's and the host's record
// of that tick.
static uint32 gReplayEnd;           // the replay's ticks
static uint32 gReplayStart;         // the vertical blank its first tick ran in
static uint32 gReplayLast;          // the vertical blank the last frame began in
static uint32 gReplayBlanks;        // vertical blanks its ticks took
static uint32 gReplayFrames[3];     // frames of 2 vertical blanks or under, of 3, of more
static ReplayRec gReplayFinal;      // the game after its last tick

// The room block's counters (renderer/roomstream.h) over the level the replay ended in.
static void replayReportMore()
{
    uint32 s[6];
    renderStreamStats(s);
    char row[64];
    char* p = reportNumber(row, "rooms most ", int32(s[1]));
    reportNumber(p, " copied ", int32(s[2]));
    overlayRow(7, row);
    p = reportNumber(row, "wait ", int32(s[3]));
    p = reportNumber(p, " out ", int32(s[4]));
    reportNumber(p, " gap ", int32(s[5]));
    overlayRow(8, row);
}

// After a tick's update: gReplayTick ticks have run.
static void replayReport()
{
    static uint32 first;            // the replay's first tick: a carried level's own
    if (!gReplayEnd)
    {
        first = gReplayTick;
        gReplayEnd = first - 1;
        for (uint32 i = 0; replayWord(i * 2); i++) {
            gReplayEnd += replayWord(i * 2);
        }
    }
    uint32 now = gVblankCount;
    if (gReplayTick == first) {
        gReplayStart = now;
    }
    else if (gReplayTick <= gReplayEnd)
    {
        uint32 took = now - gReplayLast;
        gReplayFrames[took <= 2 ? 0 : took == 3 ? 1 : 2]++;
    }
    gReplayLast = now;
    if (gReplayTick == gReplayEnd)
    {
        gReplayBlanks = now - gReplayStart;
        gReplayFinal = gReplayRing[(gReplayTick - 1) & 63];
    }
    if (gReplayTick < gReplayEnd)
        return;
    char row[64];
    char* p = reportNumber(row, "replay ticks ", int32(gReplayEnd));
    reportNumber(p, " blanks ", int32(gReplayBlanks));
    overlayRow(3, row);
    p = reportNumber(row, "frames of 2: ", int32(gReplayFrames[0]));
    p = reportNumber(p, " 3: ", int32(gReplayFrames[1]));
    reportNumber(p, " more: ", int32(gReplayFrames[2]));
    overlayRow(4, row);
    p = reportNumber(row, "room ", gReplayFinal.room);
    p = reportNumber(p, " x ", gReplayFinal.x);
    p = reportNumber(p, " y ", gReplayFinal.y);
    reportNumber(p, " z ", gReplayFinal.z);
    overlayRow(5, row);
    p = reportNumber(row, "health ", gReplayFinal.health);
    p = reportNumber(p, " seed ", int32(gReplayFinal.seed >> 16));
    reportNumber(p, " ", int32(gReplayFinal.seed & 0xFFFF));
    overlayRow(6, row);
    replayReportMore();
    overlayFrame();
    // held there, over the last frame drawn: the game going on would cover it (a death's passport)
    crashHold(true);    // no frames from here on, and meant
    while (1) {
    }
}
#endif
#endif

#if !defined(TICK_REPLAY) || defined(REPLAY_TAKEOVER)
// The pad as the game's keys: the master's at the frame's top, the slave's
// before the next frame's update.
#ifdef SPLIT_TOGGLE
extern "C" volatile int32 gSplitsOff;
#endif
#ifdef SLIVER_TOGGLE
extern "C" volatile int32 gSliversOff;
#endif
static void updateInput()
{
    uint16 pad = padButtons();
    static const struct { uint16 pad; uint32 key; } map[] = {
        { PAD_UP,    IK_UP    }, { PAD_DOWN,  IK_DOWN  },
        { PAD_LEFT,  IK_LEFT  }, { PAD_RIGHT, IK_RIGHT },
        { PAD_A,     IK_A     }, { PAD_B,     IK_B     }, { PAD_C, IK_C },
        { PAD_X,     IK_X     }, { PAD_Y,     IK_Y     }, { PAD_Z, IK_Z },
        { PAD_L,     IK_L     }, { PAD_R,     IK_R     },
        { PAD_START, IK_SELECT }    // inventory, as in the original (IK_START is a free camera)
    };

    keys = 0;
    for (uint32 i = 0; i < sizeof(map) / sizeof(map[0]); i++)
    {
        if (pad & map[i].pad) {
            keys |= map[i].key;
        }
    }
#ifdef SPLIT_TOGGLE
    static uint32 held;     // uncached: either CPU reads the pad
    const uint32 c = keys & IK_C;
    if (c && !*(volatile uint32*)uncached(&held)) {
        *(volatile int32*)uncached(&gSplitsOff) = !*(volatile int32*)uncached(&gSplitsOff);
    }
    *(volatile uint32*)uncached(&held) = c;
    keys &= ~IK_C;
#endif
#ifdef SLIVER_TOGGLE
    static uint32 sliverHeld;
    const uint32 cNow = keys & IK_C;
    if (cNow && !*(volatile uint32*)uncached(&sliverHeld)) {
        *(volatile int32*)uncached(&gSliversOff) = !*(volatile int32*)uncached(&gSliversOff);
    }
    *(volatile uint32*)uncached(&sliverHeld) = cNow;
    keys &= ~IK_C;
#endif

    // no pad: START held, so that the game opens the ring once and waits
    // there (retail's ControlPhase, 0600f66c)
    if (!padPresent()) {
        keys = IK_SELECT;
    }
}

#if defined(TEST_FLY) && !defined(HW_LOG)
// A FLY=1 build's one chord, START held and R: flying on and off, as in a debug build (debug.cpp debugChords), and
// without its overlay. A START let go with no R pressed meanwhile is the game's (the inventory), given as it goes
// up. These stand where updateInput was called, so that no code the frame runs moves.
#define FLY_CODE __attribute__((noinline, section(".fly")))
static uint32 gFlyHeld;         // R, the chord's until it's let go
static uint32 gFlyStart;        // updates still to give the game the START that went up alone

// on either CPU: what the master's flyInputTop set, read past the cache
FLY_CODE static void flyInput()
{
    updateInput();
    if (keys & IK_SELECT) {
        keys &= ~IK_R;          // a chord's: the slave reads the pad before the master sees it
    }
    keys &= ~(IK_SELECT | *(volatile uint32*)uncached(&gFlyHeld));
    if (*(volatile uint32*)uncached(&gFlyStart)) {
        keys |= IK_SELECT;
    }
}

// the master's, once a frame at its top
FLY_CODE static void flyInputTop()
{
    static uint32 last;
    static bool chord;          // R pressed while START has been down
    updateInput();
    const uint32 rising = keys & ~last, falling = last & ~keys;
    last = keys;
    if (gFlyStart) {
        gFlyStart--;
    }
    if (keys & IK_SELECT)
    {
        if (rising & IK_R)
        {
            gFly = !gFly;
            chord = true;
            gFlyHeld = IK_R;
        }
    }
    else if (falling & IK_SELECT)
    {
        if (!chord) {
            gFlyStart = 2;
        }
        chord = false;
    }
    gFlyHeld &= keys;
    flyInput();
}
#else
#define flyInput    updateInput
#define flyInputTop updateInput
#endif
#endif

// The game's ticks after this many pairs of fields. A frame is a pair at least: at 60 Hz the 30 Hz tick, at a PAL
// Saturn's 50 Hz 25 a second, so every fifth pair counts two ticks and the game keeps its speed against the
// clock and the CD's music. PAL_SPEED=slow leaves it a tick a pair, 17% slow and even.
static inline uint32 pairTicks(uint32 pairs)
{
#ifdef PAL_SLOW
    return pairs;
#else
    return gPal ? pairs + pairs / 5 : pairs;
#endif
}

// Frames overlap on the two CPUs in play. Once frame N's draw list is made
// (what N draws of the game is recorded by then), the slave runs frame N+1's
// update and walks N+1's rooms (renderer/frame.h frameNextWork) while the
// master finishes N; the master waits for it at N+1's top. The inventory, the
// title, cutscenes and a level ending keep the update on the master at the
// frame's top. What an update changes that the renderer reads waits for the
// frame's top (level.h levelCommit). The pad is read just before the update,
// about two thirds of a frame earlier than at the frame's top.
static bool gNextHanded;        // the master's: the slave updates the next frame in this one's render
static bool gNextDone;          // the master's: this frame's update is the slave's
static uint32 gNextRan;         // uncached: the slave ran it
static uint32 gNextTick;        // the tick the updates have run to, at times one past the clock's
#ifdef REPLAY_SAMPLES
static bool gNextFast;          // the master's: ticks run alone, no frames drawn
#endif

static void nextFrame()
{
    cachePurge();       // the game as the master left it
    traceBegin(TRACE_SLAVE, TR_SLAVE_UPDATE);
    int32 delta = 1;
#ifdef TICK_REPLAY
    keys = replayKeys(gReplaySlave, gReplayNext);
#ifdef REPLAY_TAKEOVER
    if (*uncached(&gReplayLive))
#endif
#endif
#if !defined(TICK_REPLAY) || defined(REPLAY_TAKEOVER)
    {
        flyInput();
#ifdef HW_LOG
        keys = debugGameKeys(keys);
#endif
        // The clock is read partway through a frame, so two frames can read the
        // same tick, or skip one. Each still runs a tick at least; one run ahead
        // of the clock is taken off the next frame's.
        const uint32 pairs = gVblankCount >> 1;
        const uint32 tick = pairTicks(pairs);
        delta = X_MAX(X_MIN(int32(tick - gNextTick), MAX_UPDATE_FRAMES), 1);
        gNextTick += delta;
        if (int32(tick - gNextTick) > 0) {
            gNextTick = tick;       // more than a frame runs at most: the rest is dropped
        }
#ifdef PAL_BLEND
        // the frame's own time is 6/5 of its pairs: so far from the tick before the last to the last
        tweenSet(gPal ? int32(pairs % 5) + 5 * int32(tick - gNextTick) : 5);
#endif
    }
#endif
    gameUpdateItems(delta);
    sndFrame();
    traceEnd(TRACE_SLAVE, TR_SLAVE_UPDATE);
    // a flip's rooms aren't the renderer's yet (levelCommit): the master walks them
    if (gameInPlay() && !gFlipsDue)
    {
        traceBegin(TRACE_SLAVE, TR_SLAVE_WALK);
        renderWalkAheadSeen(players[0]->extraL->camera.view.room);
        traceEnd(TRACE_SLAVE, TR_SLAVE_WALK);
    }
    *uncached(&gNextRan) = 1;
}

#if defined(REPLAY_SAMPLES) && !defined(PERF_SOAK)
#error a replay with samples is a PERF_SOAK=1 build
#endif
#ifdef PERF_SOAK
// testing (tools/perfsoak.py): for the level being played, each frame's spare time on the master (its wait for
// the next tick, in FRT ticks of 128 cycles) counted in half milliseconds; the same with its wait on VDP1 added
// back (the CPUs' own margin); the vertical blanks from tick to tick; and the 16 tightest frames' ticks. Another
// level starts the counts again.
struct PerfSoak
{
    uint32 level;
    uint32 frames;
    uint32 spare[72];       // by 112 FRT ticks (half a millisecond), the last all past
    uint32 cpu[72];
    uint32 vblanks[8];      // 1 .. 7, the last 8 and more
    uint32 tightSpare[16];
    uint32 tightTick[16];
};
// what each of the renderer's fixed tables had left at the least, the tick, and the frames it had none
struct PerfTable
{
    int32 least;
    uint32 tick, none;
};
extern PerfTable gPerfTables[PERF_TABLES] asm("_gPerfTables");
PerfTable gPerfTables[PERF_TABLES];
int32_t gPerfTablesLeft[PERF_TABLES];
extern PerfSoak gPerfSoak asm("_gPerfSoak");
PerfSoak gPerfSoak;

static void perfSoakFrame(uint32 spare, uint32 vdp1Wait, uint32 vblanks, uint32 tick)
{
    PerfSoak &p = gPerfSoak;
    if (p.level != uint32(gLevelID))
    {
        memset(&p, 0, sizeof(p));
        memset(p.tightSpare, 0xFF, sizeof(p.tightSpare));
        p.level = gLevelID;
        memset(gPerfTables, 0, sizeof(gPerfTables));
        for (uint32 i = 0; i < PERF_TABLES; i++) {
            gPerfTables[i].least = 0x7FFFFFFF;
        }
    }
    for (uint32 i = 0; i < PERF_TABLES && p.frames > 1; i++)    // (the first are the frame before the level's)
    {
        PerfTable &t = gPerfTables[i];
        const int32 left = gPerfTablesLeft[i];
        t.none += left < (i < PERF_TABLES - 2 ? 1 : 0);
        if (left < t.least)
        {
            t.least = left;
            t.tick = tick;
        }
    }
    p.frames++;
    p.spare[X_MIN(spare / 112, 71u)]++;
    p.cpu[X_MIN((spare + vdp1Wait) / 112, 71u)]++;
    p.vblanks[X_MIN(X_MAX(vblanks, 1u), 8u) - 1]++;
    uint32 loosest = 0;
    for (uint32 i = 1; i < 16; i++)
    {
        if (p.tightSpare[i] > p.tightSpare[loosest])
            loosest = i;
    }
    if (spare < p.tightSpare[loosest])
    {
        p.tightSpare[loosest] = spare;
        p.tightTick[loosest] = tick;
    }
}

// Each frame as it ended, in FRT ticks, the last 256 kept for a driver to read (tools/perfsoak.py).
struct PerfFrame
{
    uint32 tick;                // the tick it updated, the vertical blanks from its top to the next in the top byte
    uint16 span, spare;         // top to top; the master's wait for the next tick
    uint16 vdp1Wait, slaveWait; // the master's waits on VDP1 and on the slave
    uint16 vdp1, slave;         // the last list VDP1 drew; the slave's work
};
extern PerfFrame gPerfRing[256] asm("_gPerfRing");
extern uint32 gPerfRingAt asm("_gPerfRingAt");
PerfFrame gPerfRing[256];
uint32 gPerfRingAt;             // frames written

#ifdef REPLAY_SAMPLES
// testing (tools/satsample.py): the replay's samples, REPLAY_SAMPLE_TICKS each from the ticks
// kReplaySamples gives, measured frame by frame and summed; between them the game runs its ticks alone,
// nothing drawn, as fast as it can, to REPLAY_SAMPLE_SETTLE ticks before the next. After the last, a page
// of the sums, on the playback page's colour (debug.cpp) for the tool to read off the Saturn's picture.
#define REPLAY_SAMPLE_SETTLE    90
struct ReplaySample
{
    uint32 tick, frames, slow, blanks;
    uint32 master, slave, vdp1, vdp1Wait, slaveWait, spare;    // sums
    uint32 masterMost, slaveMost, vdp1Most, tight;
    uint32 seed;            // the logic's seed after its first frame's tick (the replay's record): the same frames on both
};
extern ReplaySample gReplaySamples[REPLAY_SAMPLES] asm("_gReplaySamples");
ReplaySample gReplaySamples[REPLAY_SAMPLES];
static uint32 gSampleAt;        // the sample measured or next
static uint32 gFastBlanks;      // vertical blanks run alone

// While the next sample is further than its settling away.
static bool replayFast()
{
    return gSampleAt < REPLAY_SAMPLES && gReplayTick + REPLAY_SAMPLE_SETTLE < kReplaySamples[gSampleAt];
}

// A level's ticks as minutes and seconds.
static char* sampleClock(char* p, uint32 ticks)
{
    const uint32 secs = ticks / 30;
    p = reportNumber(p, "", int32(secs / 60));
    *p++ = ':';
    *p++ = char('0' + secs % 60 / 10);
    *p++ = char('0' + secs % 10);
    *p = 0;
    return p;
}

// While the game runs its ticks alone: the picture black, a line saying where it is and where to, its sound
// effects off.
static void sampleSkipping(bool fast)
{
    static bool was;
#ifndef HW_LOG
    static uint32 shown;
#endif
    if (fast != was)
    {
        was = fast;
#ifndef HW_LOG
        shown = 0;
#endif
        if (fast && screenCaptured()) {
            screenRelease(false);   // the loading picture away: it would hold the screen, and the line off it
        }
        screenFramesHidden(fast);
        sndQuiet(fast);
#ifndef HW_LOG
        if (!fast) {
            overlayFrame();     // the line gone
        }
#endif
    }
    if (!fast)
        return;
    crashAlive();           // no frames meanwhile, but the stall screen if the ticks stop
#ifndef HW_LOG      // the debug overlay's pages own the rows there
    if (shown++ % 150)
        return;
    const uint32 start = gReplayCarry.on ? gReplayCarry.tick : 0;
    char row[48];
    char* p = reportText(row, "SKIPPING AHEAD ");
    p = sampleClock(p, gReplayTick - start);
    p = reportText(p, " TO ");
    p = sampleClock(p, kReplaySamples[gSampleAt] - start);
    p = reportNumber(p, "  SAMPLE ", int32(gSampleAt + 1));
    reportNumber(p, " OF ", REPLAY_SAMPLES);
    overlayRow(12, row, OVERLAY_CENTRE);
    overlayFrame();
#endif
}

static void sampleFrame(const PerfFrame &f, uint32 vblanks)
{
    const uint32 tick = f.tick & 0xFFFFFF;
    if (gSampleAt >= REPLAY_SAMPLES || tick < kReplaySamples[gSampleAt])
        return;
    ReplaySample &s = gReplaySamples[gSampleAt];
    const uint32 master = X_MAX(int32(f.span) - f.spare - f.vdp1Wait - f.slaveWait, 0);
    s.tick = kReplaySamples[gSampleAt];
    if (!s.frames++) {
        s.seed = gReplayRing[tick & 63].seed & 0xFFFF;   // as its tick left it (the slave may be a tick on by now)
    }
    s.slow += vblanks > 2;
    s.blanks += vblanks;
    s.master += master;
    s.slave += f.slave;
    s.vdp1 += f.vdp1;
    s.vdp1Wait += f.vdp1Wait;
    s.slaveWait += f.slaveWait;
    s.spare += f.spare;
    s.masterMost = X_MAX(s.masterMost, master);
    s.slaveMost = X_MAX(s.slaveMost, uint32(f.slave));
    s.vdp1Most = X_MAX(s.vdp1Most, uint32(f.vdp1));
    s.tight += f.spare + f.vdp1Wait < 2 * 224;
    if (tick + 1 >= kReplaySamples[gSampleAt] + REPLAY_SAMPLE_TICKS) {
        gSampleAt++;
    }
}

// A sum's mean in hundredths of a millisecond (an FRT tick is 128 cycles of 28.636 MHz).
static uint32 sampleMs(uint32 sum, uint32 frames)
{
    return frames ? uint32(uint64_t(sum) * 1280000u / (uint64_t(2863636u) * frames)) : 0;
}

static char* sampleDigits(char* p, uint32 v, int32 width)
{
    for (int32 i = width - 1; i >= 0; i--, v /= 10) {
        p[i] = char('0' + v % 10);
    }
    p[width] = ' ';
    return p + width + 1;
}

// A page row: its 41 characters and the check character tools/trace.py reads (row_checked).
static void sampleRow(int32 row, char* text, char* end)
{
    while (end < text + 41) {
        *end++ = ' ';
    }
    uint32 total = 0;
    for (int32 i = 0; i < 41; i++) {
        total += uint32(i + 1) * uint8(text[i]);
    }
    text[41] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[total % 36];
    text[42] = 0;
    overlayRow(row, text);
}

// Stands in for the end: a driver in Mednafen stops here and reads gReplaySamples.
extern "C" void __attribute__((noinline)) replaySamplesDone()
{
    asm volatile("");
}

static void __attribute__((unused)) sampleReport()
{
    replaySamplesDone();
    char row[44];
    char* p = row;
    *p++ = 'R';
    *p++ = ' ';
    p = sampleDigits(p, uint32(gLevelID), 2);
    p = sampleDigits(p, REPLAY_SAMPLES, 2);
    p = sampleDigits(p, gFastBlanks, 7);
    sampleRow(0, row, p);
    int32 r = 1;
    for (uint32 i = 0; i < REPLAY_SAMPLES && r + 1 < OVERLAY_ROWS; i++)
    {
        const ReplaySample &s = gReplaySamples[i];
        p = row;
        *p++ = 'A';
        p = sampleDigits(p, i % 10, 1);
        p = sampleDigits(p, s.tick, 7);
        p = sampleDigits(p, s.frames, 3);
        p = sampleDigits(p, s.slow, 3);
        p = sampleDigits(p, s.blanks, 5);
        p = sampleDigits(p, sampleMs(s.master, s.frames), 4);
        p = sampleDigits(p, sampleMs(s.slave, s.frames), 4);
        p = sampleDigits(p, sampleMs(s.vdp1, s.frames), 4);
        sampleRow(r++, row, p);
        p = row;
        *p++ = 'B';
        p = sampleDigits(p, i % 10, 1);
        p = sampleDigits(p, sampleMs(s.vdp1Wait, s.frames), 4);
        p = sampleDigits(p, sampleMs(s.slaveWait, s.frames), 4);
        p = sampleDigits(p, sampleMs(s.spare, s.frames), 4);
        p = sampleDigits(p, sampleMs(s.masterMost, 1), 4);
        p = sampleDigits(p, sampleMs(s.vdp1Most, 1), 4);
        p = sampleDigits(p, s.tight, 3);
        p = sampleDigits(p, s.seed, 5);
        sampleRow(r++, row, p);
    }
    while (r < OVERLAY_ROWS)
    {
        p = row;
        *p++ = 'Z';
        sampleRow(r++, row, p);
    }
    screenFramesHidden(true);
    vdp2SetBackColor(RGB(0, 16, 31));
    overlayFrame();
    crashHold(true);    // no frames from here on, and meant
    while (1) {
    }
}
#endif

// The frame just ended, from the loop's top: kept, and counted in a sample.
static void __attribute__((unused)) perfFrame(uint32 tick, uint32 span, uint32 spare, uint32 vdp1Wait, uint32 slaveWait, uint32 vblanks)
{
    PerfFrame &f = gPerfRing[gPerfRingAt & 255];
    f.tick = (tick & 0xFFFFFF) | (X_MIN(vblanks, 255u) << 24);
    f.span = uint16(X_MIN(span, 0xFFFFu));
    f.spare = uint16(X_MIN(spare, 0xFFFFu));
    f.vdp1Wait = uint16(X_MIN(vdp1Wait, 0xFFFFu));
    f.slaveWait = uint16(X_MIN(slaveWait, 0xFFFFu));
    f.vdp1 = uint16(gStats.vdp1Ticks);
    f.slave = uint16(X_MIN(gStats.slaveWorkTicks, 0xFFFFu));
    gPerfRingAt++;
#ifdef REPLAY_SAMPLES
    sampleFrame(f, vblanks);
#endif
}
#endif

#if defined(SAVE_SPOT) || defined(LOAD_SPOT)
// Testing on the Saturn: a spot to come back to without replaying the way there. SAVE_SPOT=1 with a takeover replay
// saves the game as the takeover comes, to the system memory's own spot file (os.cpp), never the player's save;
// LOAD_SPOT=1 (with START_LEVEL, whose level loads first) loads it at boot, as the passport's Load Game would.
// A red crash screen when it can't.
static void spotFailed(const char* title)
{
    static const char* const labels[] = { "SYSTEM MEMORY" };
    const uint32_t values[] = { uint32_t(osBackupState(BACKUP_SYSTEM, nullptr)) };
    crashReport(RGB(12, 0, 0), title, labels, values, 1);
}
#endif

#ifdef SAVE_SPOT
static void spotSave()
{
    osBackupUse(BACKUP_SYSTEM);
    if (!gameSave()) {
        spotFailed("SPOT NOT SAVED");
    }
}
#endif

#ifdef LOAD_SPOT
static void spotLoad()
{
    osBackupUse(BACKUP_SYSTEM);
    if (!osCheckSave()) {
        spotFailed("NO SPOT SAVED");
    }
#ifdef START_HUE
    gGraphicsChanged |= GRAPHICS_HUE | GRAPHICS_ANTI_CRUNCH;     // the build's choice, not the saved game's
#endif
    gNextLevel = LVL_LOAD;
}
#endif

// At the frame's top: the slave's update of this frame waited for, if it was
// given one. Returns the wait, in ticks.
static uint32 nextFrameWait()
{
    if (!gNextHanded)
        return 0;
    gNextHanded = false;
    uint32 t0 = timerTicks();
    traceBeginAt(TRACE_MASTER, t0, TR_UPDATE_WAIT);
    renderNextWait();
    uint32 t1 = timerTicks();
    traceEndAt(TRACE_MASTER, t1, TR_UPDATE_WAIT);
    cachePurge();       // the game as the slave left it
    gNextDone = *uncached(&gNextRan);
    *uncached(&gNextRan) = 0;
    return (t1 - t0) & 0xFFFF;
}

// The frame's update: what the slave didn't do of it, what updates changed
// given to the renderer; then the next frame's handed to the slave if in play.
static void frameUpdate(int32 delta, uint32 tick)
{
    bool done = gNextDone;
    gNextDone = false;
    levelCommit();
    uint32 starts = gLevelStarts;
#ifdef PAL_BLEND
    if (!done) {
        tweenSet(5);
    }
#endif
    gameUpdate(delta, !done);
    if (gLevelStarts != starts) {
        // a load took seconds: the clock starts again from now, one tick to
        // the next frame (retail's GameLoop starts with one, and its level
        // start zeroes the vblank count)
        tick = pairTicks(gVblankCount >> 1);
    }
    renderPoll();
    if (!done) {
        sndFrame();
    }
    levelCommit();
#ifdef TICK_REPLAY
    replayRecord(gReplayRing[gReplayTick & 63], gReplayTick);
    gReplayNext = gReplayTick + 1;
    gReplaySlave = gReplayMaster;   // its tick is past the master's: the pairs a window keeps
#endif
#ifdef REPLAY_SAMPLES
    gNextHanded = gameInPlay() && !gNextFast;
#else
    gNextHanded = gameInPlay();
#endif
    if (gNextHanded && !done) {
        gNextTick = tick;
    }
    renderNextWork(gNextHanded ? nextFrame : nullptr);
}

int main()
{
    cpuInit(false);
    systemInit();
    screenInit();
    crashInit();
    slaveInit();
#ifdef HW_LOG
    traceInit();
    debugProfileInit();
#ifdef SYNC_TEST
    debugSyncTest();
#endif
#endif
    crashLog("CD", cdInit());
    sndInit();
#if defined(HW_LOG) && defined(SOUND_BENCH)
    sndCrowd();
    sndBench();
    sndCalibrate();
#endif
    crashLog("SOUND", 0);
    padInit();

    gLevelID = START_LEVEL;
#ifdef TICK_REPLAY
    gLevelID = replayLevel();
    gTestNewGame = REPLAY_NEW_GAME;
#ifdef REPLAY_WINDOW
    replayCarryPoint();
    cachePurge();       // what the driver wrote
#elif defined(REPLAY_CARRY)
    static_assert(sizeof(kReplayCarry) <= sizeof(gReplayCarry), "replay.h's carry as game.h lays it out");
    memcpy(&gReplayCarry, kReplayCarry, sizeof(kReplayCarry));
    gReplayCarry.level = uint32(gLevelID);
#endif
#if defined(REPLAY_WINDOW) || defined(REPLAY_CARRY)
    if (gReplayCarry.on)
    {
        gLevelID = LevelID(gReplayCarry.level);
        gReplayTick = gReplayCarry.tick;
        gReplayMaster.at = gReplayCarry.at;
        gReplayMaster.first = gReplayCarry.first;
        gReplaySlave = gReplayMaster;
    }
#endif
#endif

    // the original's opening: publisher, developer (not to be skipped),
    // then the story's start (retail's 06043068 callers)
    if (gLevelID == LVL_TR1_TITLE)
    {
        fmvPicture("EIDOS224", 320, 90);
        fmvPlay("CORELOGO", false);
        fmvPlay("CAFE");
    }

    gameInit();
#ifdef LOAD_SPOT
    spotLoad();
#endif

#ifdef START_YAW
    // testing: Lara's exact heading where LARA_START put her (items keep a
    // quarter turn)
    if (players[0]) {
        players[0]->angle.y = int16(START_YAW);
    }
#endif

    uint32 tickDelay = 0;       // vertical blanks the ticks have slipped by (renderTickSlip)
    uint32 lastTick = gVblankCount >> 1;
    uint32 fpsStart = gVblankCount;
    uint32 fpsFrames = 0;

#ifdef PERF_SOAK
    uint32 waitedLast = 0;      // the last frame's wait for the slave's update
#endif
    while (1)
    {
        // Game logic runs in 30 Hz ticks, and tick here counts pairs of fields
        // (pairTicks): wait for the next one. The pads
        // are read from an interrupt, so a slow frame doesn't wait for theirs.
        uint32 tick;
#ifdef REPLAY_SAMPLES
        const bool fast = replayFast();
        gNextFast = fast;
        sampleSkipping(fast);
#endif
#ifdef PERF_SOAK
        const uint32 waitFrom = timerTicks(), vdp1Wait = gStats.waitTicks;
#endif
        traceBegin(TRACE_MASTER, TR_TICK_WAIT);
#ifdef REPLAY_SAMPLES
        if (fast) {
            tick = (gVblankCount - tickDelay) >> 1;
        }
        else
#endif
        {
            if (renderTickSlip()) {
                tickDelay++;
            }
            while ((tick = (gVblankCount - tickDelay) >> 1) == lastTick) {
                renderPoll();
            }
            renderTickCame();
        }

#ifdef TICK_REPLAY
        int32 delta = 1;
#ifdef REPLAY_TAKEOVER
        if (gReplayLive) {
            delta = X_MIN(int32(pairTicks(tick) - pairTicks(lastTick)), MAX_UPDATE_FRAMES);
        }
#endif
#else
        int32 delta = X_MIN(int32(pairTicks(tick) - pairTicks(lastTick)), MAX_UPDATE_FRAMES);
#endif
#ifdef PERF_SOAK
        {
            static uint32 vblankLast, frameTop;
            static bool drawn;      // the last time round drew its frame
#ifndef REPLAY_SAMPLES
            const bool fast = false;
#endif
            const uint32 now = timerTicks();
            if (!fast)
            {
#ifdef TICK_REPLAY
                perfSoakFrame(now - waitFrom, vdp1Wait, gVblankCount - vblankLast, gReplayTick);
                if (drawn) {
                    perfFrame(gReplayTick - 1, (now - frameTop) & 0xFFFF, (now - waitFrom) & 0xFFFF, vdp1Wait,
                              waitedLast + gStats.slaveWaitTicks, gVblankCount - vblankLast);
                }
#else
                perfSoakFrame(now - waitFrom, vdp1Wait, gVblankCount - vblankLast, tick);
#endif
            }
#ifdef REPLAY_SAMPLES
            else {
                gFastBlanks += gVblankCount - vblankLast;
            }
#endif
            vblankLast = gVblankCount;
            frameTop = now;
            drawn = !fast;
        }
#endif
        lastTick = tick;
        const uint32 clock = pairTicks(gVblankCount >> 1);     // the slave's, which takes no slips off

        uint32 t0 = timerTicks();
        traceEndAt(TRACE_MASTER, t0, TR_TICK_WAIT);
        traceBeginAt(TRACE_MASTER, t0, TR_UPDATE);
        uint32 waited = nextFrameWait();
#ifdef PERF_SOAK
        waitedLast = waited;
#endif
#ifdef TICK_REPLAY
        keys = replayKeys(gReplayMaster, gReplayTick);
#ifdef REPLAY_TAKEOVER
        if (gReplayTick >= REPLAY_TAKEOVER && !gReplayLive)
        {
            gReplayLive = true;     // the pad from here on
#ifdef SAVE_SPOT
            spotSave();
#endif
#ifdef FLY_TEST
            gInvincible = true;
#endif
        }
        if (gReplayLive) {
            updateInput();
        }
#endif
#else
        flyInputTop();
#endif
#if defined(HW_LOG) || defined(PERF_SOAK)
        renderDrawFarStep();
#endif
#ifdef HW_LOG
        debugUpdate();
        if (debugHeld())
        {
            debugPlayFrame();
            continue;
        }
#endif
        renderPoll();
        uint32 starts = gLevelStarts;
        frameUpdate(delta, clock);
        if (gLevelStarts != starts) {
            lastTick = (gVblankCount - tickDelay) >> 1;    // see frameUpdate
        }
#ifdef TICK_REPLAY
        gReplayTick++;
#ifdef SAMPLE_HEARTBEAT
        // a hang's place on the Saturn: the row stops where the loop does
        if (gReplayTick % 10 == 0)
        {
            char row[48];
            char* p = reportNumber(row, "T", int32(gReplayTick));
            p = reportNumber(p, " F", int32(gStats.frames));
            p = reportNumber(p, " V", int32(gVblankCount));
#ifdef REPLAY_SAMPLES
            p = reportNumber(p, " S", int32(gSampleAt));
            reportNumber(p, fast ? " FAST" : " DRAW", int32(vdp1DebugState() & 0xFFFF));
#else
            reportNumber(p, " DRAW", int32(vdp1DebugState() & 0xFFFF));
#endif
            overlayRow(25, row);
            overlayFrame();
        }
#endif
#ifdef REPLAY_SAMPLES
#ifdef REPLAY_TAKEOVER
        if (false) {    // a takeover's sample is only where the skip ends: the game goes on in the player's hands
#else
        if (gSampleAt >= REPLAY_SAMPLES) {
#endif
#if defined(HW_LOG) && defined(HW_TRACE_AT)
            gReplayTraced = true;   // the trace's rings hold the last sample's frames: its playback instead
#else
            sampleReport();
#endif
        }
        if (fast)
            continue;
#elif !defined(REPLAY_WINDOW)
        replayReport();
#endif
#endif
#ifdef HW_LOG
        if (const ItemObj* lara = (const ItemObj*)(const void*)players[0]) {
            tracePlace(uint32(lara->room - rooms), lara->pos.x, lara->pos.y, lara->pos.z, uint16(lara->angle.y));
        }
#endif
        // the Graphics item's Resolution; a PAL Saturn has none, its choice only kept in the save
        renderLines(gPal ? SCREEN_LINES_PAL : gResolutionTall ? SCREEN_LINES_TALL : SCREEN_LINES_LOW);
        uint32 t1 = timerTicks();
        traceEndAt(TRACE_MASTER, t1, TR_UPDATE);
        traceBeginAt(TRACE_MASTER, t1, TR_RENDER);
        gameRender();
        renderSwap();
        uint32 t2 = timerTicks();
        traceEndAt(TRACE_MASTER, t2, TR_RENDER);

        gStats.updateTicks = ((t1 - t0) & 0xFFFF) - waited;
        gStats.renderTicks = (t2 - t1) & 0xFFFF;
        gStats.frames++;
#ifdef HW_LOG
        debugFrameDone();
#endif
        if (gStats.frames <= 3) {
            crashLog("FRAME", gStats.frames);
        }

        fpsFrames++;
        if (gVblankCount - fpsStart >= (gPal ? 50 : 60))
        {
            fps = gStats.fps = fpsFrames;
            fpsFrames = 0;
            fpsStart += gPal ? 50 : 60;
        }
    }

    return 0;
}
