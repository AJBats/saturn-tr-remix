// HW_LOG builds only: the game as shipped has none of this. The debug pad
// (port 2), Mednafen keys in brackets:
//   up/down [arrows]  pick an option, left/right change it
// Changes show for a moment at the bottom of the screen. The player's pad is
// the game's, as in the release; START held with L opens the overlay and
// closes it, START held with R turns swim mode on and off (debugChords). While
// it is open R and L page it, a START alone closes it, and the menu is one of
// its pages, where its d-pad and A, B, C work the menu too (Lara stands
// still). Look held as it opens freezes the view till it closes: Lara holds
// still with her look held, the game runs on, the numbers are its own. The
// page of occlusion stamps freezes it too.

#ifdef HW_LOG

#include "debug.h"
#include "common.h"
#include "crash.h"
#include "dsp.h"
#include "hw.h"
#include "slave.h"

// the player's look button, as the Controls page's method has it (openlara/inventory.h kControlMethods)
static uint32_t lookKey()
{
    static const uint32_t look[3] = { IK_Y, IK_X, IK_Z };
    return look[gControlMethod];
}
#define IK_LOOK lookKey()
#include "input.h"
#include "overlay.h"
#include "render.h"
#include "screen.h"
#include "sound.h"
#include "system.h"
#include "trace.h"

struct Option
{
    const char* name;
    const char* const* values;
    int32 count;
    int32 (*get)();
    void (*set)(int32 value);
};

static const char* const kOnOff[] = { "Off", "On" };
static const char* const kTrace[] = { "Off", "Stages", "Detail" };
// Rooms past tiny windows: fade ticks (render.h renderFadeSet); items' light: ease (renderEaseSet)
static const char* const kFade[] = { "Off", "4 ticks", "8 ticks", "16 ticks" };
static const int32 kFadeTicks[] = { 0, 4, 8, 16 };
static const char* const kEase[] = { "Off", "1/2", "1/3", "1/4", "1/6" };
static const int32 kEaseBy[] = { 0, 2, 3, 4, 6 };

template <int32 N>
static int32 optionOf(const int32 (&values)[N], int32 value)
{
    for (int32 i = 0; i < N; i++)
    {
        if (values[i] == value)
            return i;
    }
    return 0;
}
static bool gHolesShown;        // what rooms' fills fill and what nothing draws, magenta

static bool gShowStats;
static void benchUpdate();
static void occludeUpdate(uint16 pressed);
static void occludeDraw();
static void frameShown(uint32_t plot);
#define FRAME_ROW   (OVERLAY_ROWS - 2)  // and the row under it (frameShown)
static volatile bool gFrameRows;    // they are pinned
static void sceneUpdate();

static const Option gOptions[] = {
    { "Stats", kOnOff, 2,
        [] { return int32(gShowStats); },
        [](int32 v) { gShowStats = v; } },
    { "Trace", kTrace, TRACE_MODES,
        [] { return int32(traceMode()); },
        [](int32 v) { traceSetMode(v); } },
    { "Holes", kOnOff, 2,
        [] { return int32(gHolesShown); },
        [](int32 v) { gHolesShown = v; renderHolesShown(v); } },
    { "Invincible", kOnOff, 2,
        [] { return int32(gInvincible); },
        [](int32 v) { gInvincible = v; } },
    { "Room fade", kFade, 4,
        [] { return optionOf(kFadeTicks, renderFade()); },
        [](int32 v) { renderFadeSet(kFadeTicks[v]); } },
    { "Light ease", kEase, 5,
        [] { return optionOf(kEaseBy, renderEase()); },
        [](int32 v) { renderEaseSet(kEaseBy[v]); } },
};

enum { OPTION_STATS,
       OPTION_TRACE, OPTION_HOLES, OPTION_INVINCIBLE, OPTION_FADE, OPTION_EASE,
       OPTION_COUNT };
static_assert(OPTION_COUNT == sizeof(gOptions) / sizeof(gOptions[0]), "an OPTION_ for each option");

static uint16 gPad;
static int32 gCursor;
// The player's pad is the game's, as in the release. The overlay is START held with a shoulder button:
// START+L opens and closes it, START+R turns swim mode on and off (lara.h flyUpdate). A START that goes up with
// no shoulder pressed while it was down is the game's, given as it goes up (the inventory). While the overlay is
// open R and L page it, and a START alone closes it; none of them is the game's. Look held as it opens keeps
// the view where it is, the game having only look, until it closes. Pages: the bench's table, then (held on
// the menu's Way, Base unless changed) the scene's rows with each frame's CPU, slave and VDP1 time, each
// frame's time by stage, the menu over each frame's times, the trace's playback (trace.h), which holds the
// game, and the occlusion stamps (the view kept where it is). Closed: nothing at all.
enum OverlayPage { PAGE_BENCH, PAGE_FRAME, PAGE_STAGES, PAGE_MENU, PAGE_NONE, PAGE_PLAYBACK, PAGE_OCCLUDE, PAGE_COUNT };
static int32 gPage = PAGE_NONE;
static int32 gPageOpen = PAGE_FRAME;    // the page the overlay opens on: the last one shown
static bool gFrozen;                // the view: the game has only look held
static uint32 gKeysHeld;            // the player's keys the game doesn't get: START, the shoulders when the overlay's
static uint32 gStartGive;           // updates still to give the game the START that went up alone
static bool gLookFrozen;            // HW_LOOK's: the view frozen once it has looked
#ifdef HW_LOOK
// A test disc for tools/hw.py, looking about by itself (Makefile): by the game's ticks, not frames, so
// that builds of different speeds come to the same view. Each tick's keys (gameUpdateItems), on either
// CPU: the count cache-through.
#define HW_LOOK_AFTER   60          // ticks of the level before the look
uint32_t debugLookTick(uint32_t pressed)
{
    static uint32_t ticks;
    volatile uint32_t* t = (volatile uint32_t*)(uintptr_t(&ticks) | 0x20000000);
    uint32_t n = ++*t;
    if (n <= HW_LOOK_AFTER)
        return pressed;
    if (n <= HW_LOOK_AFTER + HW_LOOK_FOR)
        return IK_LOOK | HW_LOOK;
    gLookFrozen = true;
    return IK_LOOK;
}
#endif

// The playback page holds the game and shows the trace's frames (trace.h)
// alone: on this colour round the overlay's text, for tools/trace.py to find.
#define PLAYBACK_BACK   RGB(0, 16, 31)

static void playbackStart()
{
    crashHold(true);    // the game loop stands still
    screenFramesHidden(true);
    vdp2SetBackColor(PLAYBACK_BACK);
    tracePlayStart(0);
}

static void playbackEnd()
{
    tracePlayStop();
    vdp2SetBackColor(RGB(0, 0, 0));
    screenFramesHidden(false);
    crashHold(false);
}

bool debugHeld()
{
    return gPage == PAGE_PLAYBACK;
}

void debugPlayFrame()
{
    tracePlayFrame();
}

static const char* gMessage;
static const char* gMessageName;
static uint32 gMessageEnd;

static void step(int32 index, int32 delta)
{
    const Option &o = gOptions[index];
    int32 v = (o.get() + delta + o.count) % o.count;
    o.set(v);

    gMessageName = o.name;
    gMessage = o.values[v];
    gMessageEnd = gVblankCount + 120;
}

static bool menuShown()
{
    return gPage == PAGE_MENU;
}

// On either CPU (the slave takes the next frame's keys in this one's render): what the master's debugChords set,
// read past the cache.
uint32_t debugGameKeys(uint32_t pressed)
{
    if (pressed & IK_SELECT) {
        pressed &= ~(IK_L | IK_R);  // a chord's: the slave reads the pad before the master's debugChords sees it
    }
    pressed &= ~(IK_SELECT | *(volatile uint32*)uncached(&gKeysHeld));
    if (*(volatile uint32*)uncached(&gStartGive)) {
        pressed |= IK_SELECT;
    }
    if (*(volatile bool*)uncached(&gFrozen) || *(volatile bool*)uncached(&gLookFrozen))
        return IK_LOOK;
    const int32 page = *(volatile int32*)uncached(&gPage);
    if (page == PAGE_MENU || page == PAGE_OCCLUDE)
        return 0;
    return pressed;
}

// The overlay's chords, from the player's keys once a frame (before debugGameKeys takes them for the game).
static void debugChords()
{
    static uint32 last;                 // the keys last time round
    static bool chord;                  // a shoulder pressed while START has been down
    static uint32 chordShoulders;       // and those shoulders, the game's again once let go
    static bool frozenOpen;             // look was held as the overlay opened
    const uint32 rising = keys & ~last, falling = last & ~keys;
    last = keys;
    if (gStartGive) {
        gStartGive--;
    }
    bool open = gPage != PAGE_NONE;
    bool toggle = false;
    if (keys & IK_SELECT)
    {
        if (rising & IK_L) {
            toggle = true;
        }
        if (rising & IK_R) {
            gFly = !gFly;
        }
        chord |= (rising & (IK_L | IK_R)) != 0;
        chordShoulders |= rising & (IK_L | IK_R);
    }
    else if (falling & IK_SELECT)
    {
        if (!chord && open) {
            toggle = true;
        } else if (!chord) {
            gStartGive = 2;
        }
        chord = false;
    }
    chordShoulders &= keys;
    if (toggle && !open)
    {
        gPage = gPageOpen;
        frozenOpen = (keys & IK_LOOK) != 0;
        open = true;
    }
    else if (toggle)
    {
        gPageOpen = gPage;
        gPage = PAGE_NONE;
        open = false;
    }
    else if (open && !(keys & IK_SELECT) && (rising & (IK_L | IK_R)))
    {
        const int32 step = (rising & IK_R) ? 1 : PAGE_COUNT - 1;
        do {
            gPage = (gPage + step) % PAGE_COUNT;
        } while (gPage == PAGE_NONE);
    }
    gFrozen = open && (frozenOpen || gPage == PAGE_OCCLUDE);
    gKeysHeld = IK_SELECT | chordShoulders | (open ? (IK_L | IK_R) : 0);
}

void debugUpdate()
{
    traceBegin(TRACE_MASTER, TR_DEBUG);
    uint16 pad = padDebug();

    int32 was = gPage;
#ifdef TICK_REPLAY
    if (gReplayLive)    // a replay's keys are the game's alone, till a takeover gives the game to the pad
#endif
    debugChords();
#ifdef HW_BENCH_AT
    // a test disc for tools/hw.py: the overlay away, then after this many frames the bench page, its
    // table and the master's sampling profile on show
    static int32 benchFrames;
    if (benchFrames < HW_BENCH_AT + 1)
    {
        gPage = ++benchFrames > HW_BENCH_AT ? PAGE_BENCH : PAGE_NONE;
    }
#endif
#if defined(HW_TRACE_AT) && defined(TICK_REPLAY)
    // a replay with samples (saturn/main.cpp): the overlay away, the trace on show once its samples are done
    gPage = gReplayTraced ? PAGE_PLAYBACK : PAGE_NONE;
#elif defined(HW_TRACE_AT)
    // a test disc for tools/hw.py: the overlay away, then after this many frames the trace on show
    static int32 tracedFrames;
    if (tracedFrames < HW_TRACE_AT + 1)
    {
        gPage = ++tracedFrames > HW_TRACE_AT ? PAGE_PLAYBACK : PAGE_NONE;
    }
#endif
    if (gPage != was && was == PAGE_PLAYBACK) {
        playbackEnd();
    }
    if (gPage != was && gPage == PAGE_PLAYBACK) {
        playbackStart();
    }
    if (gPage == PAGE_MENU || gPage == PAGE_OCCLUDE) {
        pad |= padButtons() & ~(PAD_START | PAD_L | PAD_R | PAD_Y);
    }
#ifdef TICK_REPLAY
    if (gReplayLive)    // a replay's keys are the game's, every one (the slave's are too), till a takeover
#endif
    keys = debugGameKeys(keys);

    uint16 pressed = pad & ~gPad;
    gPad = pad;

    if (menuShown())
    {
        if (pressed & PAD_UP) {
            gCursor = (gCursor + OPTION_COUNT - 1) % OPTION_COUNT;
        }
        if (pressed & PAD_DOWN) {
            gCursor = (gCursor + 1) % OPTION_COUNT;
        }
        if (pressed & PAD_LEFT) {
            step(gCursor, -1);
        }
        if (pressed & PAD_RIGHT) {
            step(gCursor, 1);
        }
    }

    occludeUpdate(pressed);
    vdp1OnShown(frameShown);
    if ((gPage == PAGE_BENCH || gPage == PAGE_NONE || gPage == PAGE_PLAYBACK) && gFrameRows)
    {
        gFrameRows = false;
        overlayUnpin(FRAME_ROW);
        overlayUnpin(FRAME_ROW + 1);
    }
    else if (!(gPage == PAGE_BENCH || gPage == PAGE_NONE || gPage == PAGE_PLAYBACK) && !gFrameRows)
    {
        // the frame rows are frameShown's from the page's first frame on
        overlayClaim(FRAME_ROW);
        overlayClaim(FRAME_ROW + 1);
        gFrameRows = true;
    }
    benchUpdate();
    sceneUpdate();
    traceEnd(TRACE_MASTER, TR_DEBUG);
}

static char* append(char* p, const char* text)
{
    while (*text) {
        *p++ = *text++;
    }
    *p = 0;
    return p;
}

static char* appendStat(char* p, const char* name, uint32 value)
{
    p = append(p, name);
    int2str(int32(value), p);
    while (*p) {
        p++;
    }
    return append(p, "  ");
}

// Share of a 30 fps frame (FRT ticks at the master's clock / 128).
static uint32 framePercent(uint32 ticks)
{
    return ticks * 100 / 7457;
}

// Hardware measurements without a second pad: while the bench page shows,
// every 4 seconds of play the frame's averages over the last 3 seconds, and
// where the master's time went then.
#define BENCH_WINDOW    240     // vblanks a window lasts
#define BENCH_SETTLE    60      // the first of them aren't averaged

// A number right-aligned in a column of 5.
static char* appendColumn(char* p, uint32 value)
{
    char digits[12];
    int2str(int32(value), digits);
    for (int32 n = strlen(digits); n < 5; n++) {
        *p++ = ' ';
    }
    return append(p, digits);
}

// the frame's VDP1 and master CPU time, the master's drawing (its calls,
// before flush), the slave's work in the frame
static struct { uint32 vdp1, cpu, draw, slave, fps; } gBench;
// the sound CPU over the window: the fewest samples it had decoded ahead of
// a voice, ADPCM blocks decoded a second; as the bench's row 6 shows them
// (without the trace's text too)
static struct { int32 low; uint32 blocks, blocksAt; } gSound;
static char gSoundRow[OVERLAY_COLUMNS + 1];

// and the CPUs' time by stage, as gStats keeps it: the master's update, calls,
// flush (the frame's stages, the list's upload) and waits in the frame; the
// slave's work and waits
enum { SPLIT_UPDATE, SPLIT_DRAW, SPLIT_FLUSH, SPLIT_MASTER_WAIT, SPLIT_SLAVE, SPLIT_SLAVE_WAIT, SPLIT_COUNT };
static const char* const kSplitNames[SPLIT_COUNT] = { "upd ", "draw ", "flush ", "wait ", "work ", "wait " };
static uint32 gSplit[SPLIT_COUNT];

// A sampling profiler for the master CPU, while the bench page measures: the
// free-running timer's compare A interrupts it every PROFILE_TICKS (128
// cycles each) and up to 31 more at random, and the interrupted PC counts
// towards its 64-byte block of the program.
#define FRT_TIER        (*(volatile uint8*)0xFFFFFE10)
#define FRT_FTCSR       (*(volatile uint8*)0xFFFFFE11)
#define FRT_OCRAH       (*(volatile uint8*)0xFFFFFE14)
#define FRT_OCRAL       (*(volatile uint8*)0xFFFFFE15)
#define FRT_TOCR        (*(volatile uint8*)0xFFFFFE17)
#define INTC_IPRB       (*(volatile uint16*)0xFFFFFE60)
#define INTC_VCRC       (*(volatile uint16*)0xFFFFFE66)
#define FRT_OCIAE       0x08    // TIER, FTCSR: compare A
#define FRT_OCRS        0x10    // TOCR: OCRB selected
#define BIOS_SET_UINT   (*(void (**)(uint32, void (*)()))0x06000310)

#define PROFILE_VECTOR  0x65    // as libyaul numbers it
#define PROFILE_LEVEL   1       // under every other interrupt
#define PROFILE_TICKS   40
#define PROFILE_TOP     15      // three to a row, under the table

static_assert(8 + PROFILE_TOP / 3 <= OVERLAY_ROWS, "the profile's rows fit the overlay");

extern "C" void profileEntry();     // irq.s
static uint32 gProfileSamples, gProfileOther;
static uint32 gProfileRanked;           // gProfileSamples when ranked
static bool gProfiling;
static uint32 gProfileRandom = 2463534242u;
static struct { uint16 block, share; } gProfileTop[PROFILE_TOP];  // share in tenths of a percent

// Named parts of the program the profile also sums samples in: their address
// ranges, the first a part's PC falls in counting, are written into the
// linked program by tools/profile_regions.py (HW_BENCH_AT builds), so the
// code's place is the same as a build without them.
#define PROFILE_REGIONS 9       // three to a row
#define PROFILE_RANGES  40
struct ProfileRegions
{
    uint32 magic;
    char names[PROFILE_REGIONS][8];
    struct { uint32 start, end, region; } ranges[PROFILE_RANGES];   // end 0 after the last
};
extern "C" {
__attribute__((used)) ProfileRegions gProfileRegions = { 0x50524F46 };  // "PROF"
}
static uint32 gProfileRegion[PROFILE_REGIONS];
static uint16 gProfileRegionShare[PROFILE_REGIONS];     // tenths of a percent, when ranked
static_assert(9 + PROFILE_TOP / 3 + 1 + PROFILE_REGIONS / 3 <= OVERLAY_ROWS, "the regions' rows fit the overlay");

// From the count now: a sample held back past its compare (behind another
// interrupt) would otherwise wait for the counter to come round again.
static void profileArm()
{
    uint32 x = gProfileRandom;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    gProfileRandom = x;
    uint32 next = timerTicks() + PROFILE_TICKS + (x & 31);
    FRT_OCRAH = next >> 8;
    FRT_OCRAL = next;
}

// From the timer interrupt (irq.s), with the interrupted PC.
extern "C" void profileHandler(uint32 pc)
{
    FRT_FTCSR = FRT_FTCSR & ~FRT_OCIAE;
    profileArm();
    gProfileSamples++;
    uint32 at = pc & 0x07FFFFFF;
    for (const auto& r : gProfileRegions.ranges)
    {
        if (!r.end)
            break;
        if (at - r.start < r.end - r.start)
        {
            gProfileRegion[r.region]++;
            break;
        }
    }
    uint16* profile = traceProfileBlocks();   // held at 0xFFFF
    uint32 offset = at - TRACE_PROFILE_START;
    if (profile && offset < uint32(gTextEnd) - TRACE_PROFILE_START)
    {
        uint16 &n = profile[offset >> TRACE_PROFILE_SHIFT];
        if (n != 0xFFFF) {
            n++;
        }
    }
    else
    {
        gProfileOther++;
    }
}

void debugProfileInit()
{
    BIOS_SET_UINT(PROFILE_VECTOR, profileEntry);
    INTC_VCRC = (INTC_VCRC & 0xFF00) | PROFILE_VECTOR;
    INTC_IPRB = (INTC_IPRB & ~0x0F00) | (PROFILE_LEVEL << 8);
    FRT_TOCR = FRT_TOCR & ~FRT_OCRS;
}

static void profileSampling(bool on)
{
    if (on == gProfiling)
        return;
    gProfiling = on;
    if (on)
    {
        profileArm();
        FRT_FTCSR = FRT_FTCSR & ~FRT_OCIAE;
        FRT_TIER = FRT_TIER | FRT_OCIAE;
    }
    else
    {
        FRT_TIER = FRT_TIER & ~FRT_OCIAE;
    }
}

// The blocks with the most samples, for the table.
static void profileRank()
{
    uint32 total = gProfileSamples;
    const uint16* profile = traceProfileBlocks();
    if (!total || !profile)
        return;
    gProfileRanked = total;
    memset(gProfileTop, 0, sizeof(gProfileTop));
    for (int32 b = 0, blocks = traceProfileCount(); b < blocks; b++)
    {
        uint32 share = profile[b] * 1000 / total;
        if (share <= gProfileTop[PROFILE_TOP - 1].share)
            continue;
        int32 i = PROFILE_TOP - 1;
        for (; i > 0 && gProfileTop[i - 1].share < share; i--) {
            gProfileTop[i] = gProfileTop[i - 1];
        }
        gProfileTop[i].block = b;
        gProfileTop[i].share = share;
    }
    for (int32 i = 0; i < PROFILE_REGIONS; i++) {
        gProfileRegionShare[i] = gProfileRegion[i] * 1000 / total;
    }
}

// The bench table's rows, in traceText.
typedef char OverlayText[OVERLAY_COLUMNS + 1];
#define BENCH_TEXT_AT   320
static_assert(BENCH_TEXT_AT + OVERLAY_ROWS * sizeof(OverlayText) <= TRACE_TEXT_BYTES, "the bench's rows fit in traceText");

static OverlayText* benchRows()
{
    char* text = traceText();
    return text ? (OverlayText*)(text + BENCH_TEXT_AT) : nullptr;
}

static bool gBenchChanged = true;   // the bench's rows to compose again

// With the bench's rows hidden: where Lara stands (room, x, y, z, heading, as
// LARA_START and START_YAW take them) and what the scene costs, averaged
// over half a second, so that two views can be compared and reproduced.
#define SCENE_ROWS      5
#define SCENE_WINDOW    30      // vblanks averaged
static char gSceneRows[SCENE_ROWS][OVERLAY_COLUMNS + 1];

extern Lara* players[MAX_PLAYERS];

static char* appendHex(char* p, uint32 value, int32 digits)
{
    static const char hex[] = "0123456789abcdef";
    for (int32 d = (digits - 1) * 4; d >= 0; d -= 4) {
        *p++ = hex[(value >> d) & 15];
    }
    *p = 0;
    return p;
}

// With frames erased (vdp1EraseFrames): lists on a swept buffer, on one not swept,
// sweeps asked too late, the list's time and the frame rate, 5 seconds at a time.
#define ERASE_WINDOW    300

static void eraseUpdate()
{
    static uint32 start, frames, vdp1;

    frames++;
    vdp1 += gStats.vdp1Ticks;
    if (gVblankCount - start < ERASE_WINDOW)
        return;
    const EraseCounts c = vdp1EraseTake();
    gSceneRows[4][0] = 0;
    if (c.swept || c.unswept)
    {
        char* p = appendStat(gSceneRows[4], "er ", c.swept);
        p = appendStat(p, "late ", c.unswept);
        p = appendStat(p, "tl ", c.tooLate);
        uint32 hundredths = vdp1 * 100 / frames * 100 / 22354;
        p = appendStat(p, "ms ", hundredths / 100);
        p -= 2;
        *p++ = '.';
        *p++ = '0' + hundredths / 10 % 10;
        *p++ = '0' + hundredths % 10;
        *p++ = ' ';
        appendStat(p, "fps10 ", frames * 600 / (gVblankCount - start));
    }
    start = gVblankCount;
    frames = vdp1 = 0;
}

static void sceneUpdate()
{
    static uint32 start, frames, vdp1, cpu, drawn, roomVertices, vertices, faces, meshes;

    eraseUpdate();
    frames++;
    vdp1 += gStats.vdp1Ticks;
    cpu += gStats.updateTicks + gStats.renderTicks - gStats.waitTicks;
    drawn += gStats.rooms;
    roomVertices += gStats.roomVertices;
    vertices += gStats.vertices;
    faces += gStats.faces;
    meshes += gStats.meshes;

    if (gVblankCount - start < SCENE_WINDOW)
        return;

    char* p = gSceneRows[0];
    *p = 0;
    const ItemObj* lara = (const ItemObj*)(const void*)players[0];
    if (lara)
    {
        p = appendStat(p, "room ", uint32(lara->room - rooms));
        p = appendStat(p, "", uint32(lara->pos.x));
        p = appendStat(p, "", uint32(lara->pos.y));
        p = appendStat(p, "", uint32(lara->pos.z));
        appendHex(p, uint16(lara->angle.y), 4);
    }

    p = appendStat(gSceneRows[1], "rooms ", drawn / frames);
    p = appendStat(p, "rv ", roomVertices / frames);
    p = appendStat(p, "mv ", (vertices - roomVertices) / frames);
    appendStat(p, "cmds ", faces / frames);

    p = appendStat(gSceneRows[2], "meshes ", meshes / frames);
    p = appendStat(p, "vdp1 ", framePercent(vdp1 / frames));
    p = appendStat(p, "cpu ", framePercent(cpu / frames));
    appendStat(p, "fps ", frames * 60 / (gVblankCount - start));

    // the camera, as the room row has Lara, its pitch and heading after
    p = gSceneRows[3];
    *p = 0;
    if (lara)
    {
        const Camera &camera = lara->extraL->camera;
        p = appendStat(p, "cam ", uint32(camera.view.room - rooms));
        p = appendStat(p, "", uint32(camera.view.pos.x));
        p = appendStat(p, "", uint32(camera.view.pos.y));
        p = appendStat(p, "", uint32(camera.view.pos.z));
        p = appendHex(p, uint16(camera.angle.x), 4);
        p = append(p, " ");
        appendHex(p, uint16(camera.angle.y), 4);
    }

    start = gVblankCount;
    frames = vdp1 = cpu = drawn = roomVertices = vertices = faces = meshes = 0;
}

// --- occlusion stamps, by hand ---------------------------------------------------
// The rooms the walk lists, largest first: the one picked flashes magenta, so
// what it adds to the picture shows. A leaves it out of this view (its faces and
// vertices: what stands in it still draws), B puts it back, C clears the view's
// stamp, left and right set how far the stamp reaches, X shows them all, for a
// photo, Y shows what nothing draws in green (with the view still, the frames
// before look just like a room left out). A stamp holds for the camera in its room
// and within reach blocks of its own, heading within an eighth of a circle either
// way, pitched alike (up, level, down). A trial: they last until the level changes.
#define STAMPS          48
#define STAMP_ROOMS     18
#define STAMP_PITCH     3277    // of 16384: a view past it looks up or down

struct Stamp
{
    int16 bx, bz;
    uint8 room, heading, pitch, reach, count;
    uint8 rooms[STAMP_ROOMS];
};

static Stamp gStamps[STAMPS];
static int32 gStampCount;
static int32 gStampLevel = -1;
static int32 gStampReach = 1;
static bool gStampsShown;
static uint16 gOccRooms[128];
static int32 gOccCount, gOccRoom = -1;
static struct { int32 bx, bz, room, heading, pitch; } gHere;    // the walk's view

static void stampsHide(const int32_t camera[3], const int32_t view[12], uint32_t cameraRoom, uint8_t* hidden)
{
    for (int32 i = 0; i < level.roomsCount; i++) {
        hidden[i] = 0;
    }
    // of eight around the circle, the forward's x and z
    int32 fx = view[8], fy = view[9], fz = view[10];
    int32 ax = fx < 0 ? -fx : fx, az = fz < 0 ? -fz : fz;
    int32 heading;
    if (fx >= 0) {
        heading = fz >= 0 ? (ax < az ? 0 : 1) : (ax < az ? 3 : 2);
    } else {
        heading = fz >= 0 ? (ax < az ? 7 : 6) : (ax < az ? 4 : 5);
    }
    int32 pitch = fy < -STAMP_PITCH ? 0 : fy > STAMP_PITCH ? 2 : 1;
    int32 bx = camera[0] >> 10, bz = camera[2] >> 10;
    auto* here = uncached(&gHere);
    here->bx = bx;
    here->bz = bz;
    here->room = cameraRoom;
    here->heading = heading;
    here->pitch = pitch;
    int32 count = *uncached(&gStampCount);
    for (int32 i = 0; i < count; i++)
    {
        const Stamp* s = uncached(&gStamps[i]);
        if (s->room != cameraRoom || s->pitch != pitch || ((heading - s->heading + 9) & 7) > 2)
            continue;
        int32 dx = bx - s->bx, dz = bz - s->bz;
        if (dx < -s->reach || dx > s->reach || dz < -s->reach || dz > s->reach)
            continue;
        for (int32 k = 0; k < s->count; k++) {
            hidden[s->rooms[k]] = 1;
        }
    }
}

// The stamp of the view exactly, made if asked for and there's room.
static Stamp* stampHere(bool make)
{
    for (int32 i = 0; i < gStampCount; i++)
    {
        Stamp &s = gStamps[i];
        if (s.room == gHere.room && s.bx == gHere.bx && s.bz == gHere.bz && s.heading == gHere.heading && s.pitch == gHere.pitch)
            return &s;
    }
    if (!make || gStampCount == STAMPS)
        return nullptr;
    Stamp &s = gStamps[gStampCount];
    s.room = gHere.room;
    s.bx = gHere.bx;
    s.bz = gHere.bz;
    s.heading = gHere.heading;
    s.pitch = gHere.pitch;
    s.reach = gStampReach;
    s.count = 0;
    gStampCount++;
    return &s;
}

static bool stampHolds(const Stamp* s, int32 room)
{
    for (int32 k = 0; s && k < s->count; k++)
    {
        if (s->rooms[k] == room)
            return true;
    }
    return false;
}

static void stampRemove(Stamp* s)
{
    *s = gStamps[gStampCount - 1];
    gStampCount--;
}

static void occludeUpdate(uint16 pressed)
{
    static bool hooked;
    if (!hooked)
    {
        renderHideWith(stampsHide);
        hooked = true;
    }
    if (gStampLevel != int32(gLevelID))
    {
        gStampLevel = gLevelID;
        gStampCount = 0;
        gOccRoom = -1;
    }
    if (gPage != PAGE_OCCLUDE)
    {
        renderPaintRoom(-1);
        return;
    }
    gHere = *uncached(&gHere);

    // the walk's rooms, largest first
    gOccCount = renderListCopy(gOccRooms, 128);
    for (int32 i = 1; i < gOccCount; i++)
    {
        uint16 r = gOccRooms[i];
        int32 v = rooms[r].info->verticesCount, k = i - 1;
        for (; k >= 0 && rooms[gOccRooms[k]].info->verticesCount < v; k--) {
            gOccRooms[k + 1] = gOccRooms[k];
        }
        gOccRooms[k + 1] = r;
    }
    int32 at = 0;
    for (int32 i = 0; i < gOccCount; i++)
    {
        if (gOccRooms[i] == gOccRoom)
            at = i;
    }
    if (gOccCount)
    {
        if (pressed & PAD_UP) {
            at = (at + gOccCount - 1) % gOccCount;
        }
        if (pressed & PAD_DOWN) {
            at = (at + 1) % gOccCount;
        }
        gOccRoom = gOccRooms[at];
    }

    Stamp* s = stampHere(false);
    if (pressed & (PAD_LEFT | PAD_RIGHT))
    {
        gStampReach = (gStampReach + (pressed & PAD_RIGHT ? 1 : 3)) & 3;
        if (s) {
            s->reach = gStampReach;
        }
    }
    if ((pressed & PAD_A) && gOccRoom >= 0)
    {
        const ItemObj* lara = (const ItemObj*)(const void*)players[0];
        if (gOccRoom == gHere.room || (lara && gOccRoom == lara->room - rooms))
        {
            gMessageName = "Stamp";
            gMessage = "not the camera's or Lara's room";
            gMessageEnd = gVblankCount + 120;
        }
        else
        {
            s = stampHere(true);
            if (s && !stampHolds(s, gOccRoom) && s->count < STAMP_ROOMS) {
                s->rooms[s->count++] = gOccRoom;
            }
        }
    }
    if ((pressed & PAD_B) && s)
    {
        for (int32 k = 0; k < s->count; k++)
        {
            if (s->rooms[k] == gOccRoom)
            {
                s->rooms[k] = s->rooms[--s->count];
                break;
            }
        }
        if (!s->count) {
            stampRemove(s);
            s = nullptr;
        }
    }
    if ((pressed & PAD_C) && s) {
        stampRemove(s);
        s = nullptr;
    }
    if (pressed & PAD_X) {
        gStampsShown = !gStampsShown;
    }
    if (pressed & PAD_Y) {
        gHolesShown = !gHolesShown;
    }
    renderHolesShown(gHolesShown);
    renderPaintRoom((gVblankCount & 16) && !stampHolds(stampHere(false), gOccRoom) ? gOccRoom : -1);
}

static void occludeDraw()
{
    char text[64];
    const Stamp* s = stampHere(false);
    int32 at = 0;
    for (int32 i = 0; i < gOccCount; i++)
    {
        if (gOccRooms[i] == gOccRoom)
            at = i;
    }
    // over the frame rows, what's picked, what's left out, the buttons
    char* p = appendStat(text, "> room ", uint32(gOccRoom < 0 ? 0 : gOccRoom));
    p = appendStat(p, "", uint32(at + 1));
    p = appendStat(p, "of ", uint32(gOccCount));
    if (gOccRoom >= 0) {
        p = appendStat(p, "v ", uint32(rooms[gOccRoom].info->verticesCount));
    }
    append(p, stampHolds(s, gOccRoom) ? "HIDDEN" : "shown");
    overlayRow(OVERLAY_ROWS - 5, text);

    p = append(text, "here");
    for (int32 k = 0; s && k < s->count && p - text < OVERLAY_COLUMNS - 4; k++)
    {
        *p++ = ' ';
        int2str(int32(s->rooms[k]), p);
        while (*p) {
            p++;
        }
    }
    overlayRow(OVERLAY_ROWS - 4, text);

    p = append(text, "A hide B show C clear Y holes r");
    int2str(gStampReach, p);
    while (*p) {
        p++;
    }
    p = append(p, " n");
    int2str(gStampCount, p);
    overlayRow(OVERLAY_ROWS - 3, text);

    if (gStampsShown)
    {
        // all of them, as a photo would be typed up: room, block, heading, pitch, reach, rooms
        for (int32 i = 0; i < gStampCount && i < 14; i++)
        {
            const Stamp &t = gStamps[i];
            p = appendStat(text, "", uint32(t.room));
            p = appendStat(p, "", uint32(t.bx));
            p = appendStat(p, "", uint32(t.bz));
            *p++ = '0' + t.heading;
            *p++ = '0' + t.pitch;
            *p++ = '0' + t.reach;
            *p++ = ':';
            *p = 0;
            for (int32 k = 0; k < t.count && p - text < OVERLAY_COLUMNS - 4; k++)
            {
                *p++ = ' ';
                int2str(int32(t.rooms[k]), p);
                while (*p) {
                    p++;
                }
            }
            overlayRow(6 + i, text);
        }
    }
}

// With the bench's rows hidden, the two bottom rows show the frame on screen
// now, set from the vblank-out interrupt as it comes on: its plot's number
// (vdp1Plots), the vblanks since the last frame came on (2 at 30 fps, more is
// a dropped frame), its CPU and VDP1 time, and where Lara stood for it. Each
// matches the picture under it, so a video or a replay stepped frame by
// frame shows what each frame cost.
#define FRAME_TAGS  8

struct FrameTag
{
    uint32 plot;
    uint32 cpu;
    uint32 update, draw, flush, wait;   // the master's stages
    uint32 slave, idle;                 // the slave's work and waits
    int32 room, x, y, z;
    uint32 yaw;
};
static FrameTag gFrameTags[FRAME_TAGS];

void debugFrameDone()
{
    uint32 plot = vdp1Plots();
    FrameTag &t = gFrameTags[plot % FRAME_TAGS];
    t.cpu = gStats.updateTicks + gStats.renderTicks - gStats.waitTicks;
    t.update = gStats.updateTicks;
    t.draw = gStats.drawTicks;
    t.flush = gStats.flushTicks;
    t.wait = gStats.waitTicks + gStats.slaveWaitTicks;
    t.slave = gStats.slaveWorkTicks;
    t.idle = gStats.slaveIdleTicks;
    const ItemObj* lara = (const ItemObj*)(const void*)players[0];
    t.room = lara ? int32(lara->room - rooms) : -1;
    t.x = lara ? lara->pos.x : 0;
    t.y = lara ? lara->pos.y : 0;
    t.z = lara ? lara->pos.z : 0;
    t.yaw = lara ? uint16(lara->angle.y) : 0;
    t.plot = plot;
}

static void frameShown(uint32_t plot)
{
    static uint32 last;
    uint32 vblanks = gVblankCount - last;
    last = gVblankCount;
    if (gPage == PAGE_BENCH || gPage == PAGE_NONE || gPage == PAGE_PLAYBACK)
        return;

    const FrameTag &t = gFrameTags[plot % FRAME_TAGS];
    bool tagged = t.plot == plot;
    char text[OVERLAY_COLUMNS + 1];
    char* p = appendStat(text, "#", plot);
    p = appendStat(p, "vb ", vblanks);
    if (gPage == PAGE_STAGES)
    {
        // the master: update, drawing (rooms queued, meshes), flush, waits
        if (tagged)
        {
            p = appendStat(p, "u ", framePercent(t.update));
            p = appendStat(p, "d ", framePercent(t.draw));
            p = appendStat(p, "f ", framePercent(t.flush));
            appendStat(p, "w ", framePercent(t.wait));
        }
        overlayPin(FRAME_ROW, text);

        // the slave: its work in the frame, its waits there
        p = text;
        *p = 0;
        if (tagged)
        {
            p = appendStat(p, "slv ", framePercent(t.slave));
            appendStat(p, "w ", framePercent(t.idle));
        }
        overlayPin(FRAME_ROW + 1, text);
        gFrameRows = true;
        return;
    }

    if (tagged)
    {
        p = appendStat(p, "cpu ", framePercent(t.cpu));
        p = appendStat(p, "slv ", framePercent(t.slave));
    }
    appendStat(p, "vdp1 ", framePercent(gStats.vdp1Ticks));
    overlayPin(FRAME_ROW, text);

    p = text;
    *p = 0;
    if (tagged && t.room >= 0)
    {
        p = appendStat(p, "room ", uint32(t.room));
        p = appendStat(p, "", uint32(t.x));
        p = appendStat(p, "", uint32(t.y));
        p = appendStat(p, "", uint32(t.z));
        appendHex(p, t.yaw, 4);
    }
    overlayPin(FRAME_ROW + 1, text);
    gFrameRows = true;
}

static void benchUpdate()
{
    static uint32 start;
    static uint32 frames, vdp1, cpu, draw, slave;
    static uint32 split[SPLIT_COUNT];
    static uint32 generation;

    // the trace's memory set up afresh: the profile counts again from empty
    // blocks (emptied again here of the samples since), and the rows kept
    // there are composed again
    if (generation != traceGeneration())
    {
        generation = traceGeneration();
        if (uint16* profile = traceProfileBlocks()) {
            memset(profile, 0, traceProfileCount() * sizeof(uint16));
        }
        gProfileSamples = gProfileOther = 0;
        memset(gProfileRegion, 0, sizeof(gProfileRegion));
        gBenchChanged = true;
    }

    // a fresh window when the page shows again
    if (gPage != PAGE_BENCH)
    {
        profileSampling(false);
        start = gVblankCount;
        frames = vdp1 = cpu = draw = slave = 0;
        memset(split, 0, sizeof(split));
        return;
    }

    uint32 t = gVblankCount - start;
    profileSampling(t >= BENCH_SETTLE && t < BENCH_WINDOW);
    if (t >= BENCH_SETTLE)
    {
        frames++;
        vdp1 += gStats.vdp1Ticks;
        cpu += gStats.updateTicks + gStats.renderTicks - gStats.waitTicks;
        draw += gStats.drawTicks;
        slave += gStats.slaveWorkTicks;
        split[SPLIT_UPDATE] += gStats.updateTicks;
        split[SPLIT_DRAW] += gStats.drawTicks;
        split[SPLIT_FLUSH] += gStats.flushTicks;
        split[SPLIT_MASTER_WAIT] += gStats.slaveWaitTicks;
        split[SPLIT_SLAVE] += gStats.slaveWorkTicks;
        split[SPLIT_SLAVE_WAIT] += gStats.slaveIdleTicks;
    }

    if (t < BENCH_WINDOW)
        return;

    if (frames)
    {
        gBench.vdp1 = framePercent(vdp1 / frames);
        gBench.cpu = framePercent(cpu / frames);
        gBench.draw = framePercent(draw / frames);
        gBench.slave = framePercent(slave / frames);
        gBench.fps = frames * 60 / (t - BENCH_SETTLE);
        uint32 blocks;
        sndStats(gSound.low, blocks);
        gSound.blocks = (blocks - gSound.blocksAt) * 60 / t;
        gSound.blocksAt = blocks;
        char text[64];
        char* p = appendStat(text, "snd low ", uint32(X_MAX(gSound.low, 0)));
        if (gSound.low < 0) {
            p = append(p - 2, " under  ");
        }
        p = appendStat(p, "blk/s ", gSound.blocks);
        appendStat(p, "track ", uint32(X_MAX(gCurTrack, 0)));
        strncpy(gSoundRow, text, OVERLAY_COLUMNS);
        for (int32 i = 0; i < SPLIT_COUNT; i++) {
            gSplit[i] = framePercent(split[i] / frames);
        }
    }
    profileRank();
    gBenchChanged = true;
    memset(split, 0, sizeof(split));
    start = gVblankCount;
    frames = vdp1 = cpu = draw = slave = 0;
}

// A number in tenths, as "12.3".
static char* appendTenths(char* p, uint32 tenths)
{
    char digits[12];
    int2str(int32(tenths / 10), digits);
    for (int32 n = strlen(digits); n < 3; n++) {
        *p++ = ' ';
    }
    p = append(p, digits);
    *p++ = '.';
    *p++ = '0' + tenths % 10;
    *p = 0;
    return p;
}

// Rows 1 on: the CPU stages, the table, then the profile's hottest blocks:
// each the low 5 hex digits of its address and its share of the samples.
// Composed only when they change, so the frames measured don't pay for it.
static void benchCompose(OverlayText* rows)
{
    memset(rows, 0, OVERLAY_ROWS * sizeof(OverlayText));
    char text[64];

    // the master's stages, then the slave's
    char* p = text;
    *p = 0;
    for (int32 i = 0; i < SPLIT_SLAVE; i++) {
        p = appendStat(p, kSplitNames[i], gSplit[i]);
    }
    strncpy(rows[1], text, OVERLAY_COLUMNS);
    p = append(text, "slave ");
    for (int32 i = SPLIT_SLAVE; i < SPLIT_COUNT; i++) {
        p = appendStat(p, kSplitNames[i], gSplit[i]);
    }
    strncpy(rows[2], text, OVERLAY_COLUMNS);

    strncpy(rows[4], " vdp1  cpu draw  slv  fps", OVERLAY_COLUMNS);
    p = text;
    *p = 0;
    if (gBench.fps)
    {
        p = appendColumn(p, gBench.vdp1);
        p = appendColumn(p, gBench.cpu);
        p = appendColumn(p, gBench.draw);
        p = appendColumn(p, gBench.slave);
        appendColumn(p, gBench.fps);
    }
    strncpy(rows[5], text, OVERLAY_COLUMNS);

    int32 row = 7;
    p = append(text, "profile ");
    appendStat(p, "samples ", gProfileRanked);
    strncpy(rows[row++], text, OVERLAY_COLUMNS);
    for (int32 i = 0; i < PROFILE_TOP && row < OVERLAY_ROWS; i += 3, row++)
    {
        p = text;
        for (int32 j = i; j < i + 3 && gProfileTop[j].share; j++)
        {
            static const char hex[] = "0123456789abcdef";
            uint32 addr = (TRACE_PROFILE_START & 0xFFFFF) + (gProfileTop[j].block << TRACE_PROFILE_SHIFT);
            for (int32 d = 16; d >= 0; d -= 4) {
                *p++ = hex[(addr >> d) & 15];
            }
            p = appendTenths(p, gProfileTop[j].share);
            p = append(p, "   ");
        }
        *p = 0;
        strncpy(rows[row], text, OVERLAY_COLUMNS);
    }

    // the named parts, when the program has them
    if (!gProfileRegions.names[0][0])
        return;
    strncpy(rows[++row], "parts", OVERLAY_COLUMNS);
    for (int32 i = 0; i < PROFILE_REGIONS && row + 1 < OVERLAY_ROWS; i += 3)
    {
        p = text;
        for (int32 j = i; j < i + 3 && gProfileRegions.names[j][0]; j++)
        {
            char name[9] = {};
            memcpy(name, gProfileRegions.names[j], 8);
            p = append(p, name);
            p = append(p, " ");
            p = appendTenths(p, gProfileRegionShare[j]);
            p = append(p, "  ");
        }
        *p = 0;
        strncpy(rows[++row], text, OVERLAY_COLUMNS);
    }
}

// The display's health (system.h SyncStats), a second at a time: field
// length in FRT ticks (least-most), TVSTAT ORed/ANDed, TVMD and EXTEN read
// back, VDP1's EDSR at the last frame change.
static const char* syncRow()
{
    static char text[64];   // 42 columns with 4-digit fields; a stall can make them 5
    static uint32 start;
    if (gVblankCount - start < 60 && text[0])
        return text;
    start = gVblankCount;
    SyncStats s = syncStatsTake();
    char* p = appendStat(text, "fld ", s.least);
    p = appendStat(p - 2, "-", s.most);
    p = append(p - 1, "st ");
    p = appendHex(p, s.statOr, 3);
    p = append(p, "/");
    p = appendHex(p, s.statAnd, 3);
    p = append(p, " md ");
    p = appendHex(p, VDP2_TVMD, 4);
    p = append(p, " ex ");
    p = appendHex(p, VDP2_EXTEN, 1);
    p = append(p, " ed ");
    appendHex(p, s.edsr, 1);
    return text;
}

static void benchDraw()
{
    OverlayText* rows = benchRows();
    if (!rows)
        return;
    if (gBenchChanged)
    {
        benchCompose(rows);
        gBenchChanged = false;
    }
    overlayRow(3, syncRow());
    for (int32 i = 0; i < OVERLAY_ROWS; i++)
    {
        if (rows[i][0]) {
            overlayRow(i, rows[i]);
        }
    }
}

#ifdef SYNC_TEST
static char* appendShare(char* p, const char* name, uint32 value)
{
    p = append(p, name);
    int2str(int32(value), p);
    while (*p) {
        p++;
    }
    return append(p, " ");
}

typedef char TraceRow[OVERLAY_COLUMNS + 1];

// The boot's sync test (debug.h), under the stages page's rows.
#define SYNC_ROWS   3
#define SYNC_TEXT_AT 1472
static_assert(SYNC_TEXT_AT + SYNC_ROWS * sizeof(TraceRow) <= TRACE_TEXT_BYTES, "the sync rows fit in traceText");
static_assert(BENCH_TEXT_AT + OVERLAY_ROWS * sizeof(OverlayText) <= SYNC_TEXT_AT, "the bench's rows end before them");

static void syncRows(int32 row)
{
    char* text = traceText();
    if (!text)
        return;
    TraceRow* rows = (TraceRow*)(text + SYNC_TEXT_AT);
    if (!rows[0][0])    // once for each trace area: a fresh one is empty
    {
        const SyncResults &s = gSync;
        char line[64];
        char* p = appendShare(line, "sync lost raw ", s.raw);
        p = appendShare(p, "tas ", s.tas);
        p = appendShare(p, "pet ", s.peterson);
        appendShare(p, "claim ", s.claim);
        strncpy(rows[0], line, OVERLAY_COLUMNS);

        p = appendShare(line, "order ", s.order);
        p = appendShare(p, "took ", s.claimMaster);
        p = appendShare(p, "/", s.claimSlave);
        p = appendShare(p, "gbr ", s.gbr);
        appendShare(p, "kept ", debugSyncKept());
        strncpy(rows[1], line, OVERLAY_COLUMNS);

        p = appendShare(line, "cycles unc ", s.uncachedCycles);
        p = appendShare(p, "lock ", s.lockCycles);
        p = appendShare(p, "tas2 ", s.tasCycles);
        appendShare(p, "pet2 ", s.petersonCycles);
        strncpy(rows[2], line, OVERLAY_COLUMNS);
    }
    for (int32 i = 0; i < SYNC_ROWS; i++) {
        overlayRow(row + i, rows[i]);
    }
}
#endif

// Over the frame on VDP2 (overlay.h), with the fps counter: the frame's
// measurements don't count them.
static void drawDebug();

void osDrawDebug()
{
    traceBegin(TRACE_MASTER, TR_OVERLAY);
    drawDebug();
    traceEnd(TRACE_MASTER, TR_OVERLAY);
}

static void drawDebug()
{
    char text[64];

    if (gPage == PAGE_NONE)
    {
        // the frame rate alone, a row the bitmap takes again once a second
        int2str(fps, text);
        overlayRow(0, text, OVERLAY_RIGHT);
        overlayFrame();
        return;
    }

    int2str(fps, text);
    overlayRow(0, text, OVERLAY_RIGHT);

    if (menuShown())
    {
        for (int32 i = 0; i < OPTION_COUNT; i++)
        {
            const Option &o = gOptions[i];
            char* p = append(text, i == gCursor ? "> " : "  ");
            p = append(p, o.name);
            p = append(p, "  ");
            append(p, o.values[o.get()]);
            overlayRow(2 + i, text);
        }
    }

    int32 row = OVERLAY_ROWS - 3;   // above the frame rows

    if (int32(gMessageEnd - gVblankCount) > 0)
    {
        char* p = append(text, gMessageName);
        p = append(p, "  ");
        append(p, gMessage);
        overlayRow(row--, text, OVERLAY_CENTRE);
    }

    if (gShowStats)
    {
        char* p = appendStat(text, "vdp1 ", framePercent(gStats.vdp1Ticks));
        p = appendStat(p, "cpu ", framePercent(gStats.updateTicks + gStats.renderTicks - gStats.waitTicks));
        appendStat(p, "uploads ", gStats.detailUploads);
        overlayRow(row--, text, OVERLAY_CENTRE);
    }

    if (!menuShown() && gPage != PAGE_NONE)
    {
        if (gPage != PAGE_BENCH)
        {
            for (int32 i = 0; i < SCENE_ROWS; i++) {
                overlayRow(2 + i, gSceneRows[i]);
            }
#ifdef SYNC_TEST
            if (gPage == PAGE_STAGES) {
                syncRows(3 + SCENE_ROWS);
            }
#endif
            if (gPage == PAGE_OCCLUDE) {
                occludeDraw();
            }
        }
        else
        {
            overlayRow(6, gSoundRow);
            benchDraw();
            // the rooms' block (renderer/roomstream.h): KB held and the most, KB copied in all, walks with a
            // room waiting for its copy or left out for the block's size, rooms let go to make a gap
            uint32 stream[6];
            renderStreamStats(stream);
            char text[64];
            char* p = appendStat(text, "rooms ", stream[0] >> 10);
            p = appendStat(p, "most ", stream[1] >> 10);
            p = appendStat(p, "in ", stream[2] >> 10);
            p = appendStat(p, "wait ", stream[3]);
            p = appendStat(p, "out ", stream[4]);
            appendStat(p, "gap ", stream[5]);
            overlayRow(13, text);
        }
    }

    overlayFrame();
}

#endif
