// The rooms seen (rooms.h): the walk and the jobs through rooms.s.
#include "rooms.h"
#include "roomstream.h"

#include "platform.h"

#include <stddef.h>
#include <string.h>

namespace render {

static_assert(offsetof(RoomsContext, camera) == 12 && offsetof(RoomsContext, view) == 24 &&
              offsetof(RoomsContext, seen) == 44 && offsetof(RoomsContext, viewport) == 48 &&
              offsetof(RoomsContext, cameraRoom) == 64 && offsetof(RoomsContext, listEnd) == 72 &&
              offsetof(RoomsContext, viewMax) == 84 && offsetof(RoomsContext, geometry) == 88 &&
              offsetof(RoomsContext, jobs) == 100 && offsetof(RoomsContext, table) == 112 &&
              offsetof(RoomsContext, fills) == 116 && offsetof(RoomsContext, farScaled) == 120 &&
              offsetof(RoomsContext, rotation) == 124 && offsetof(RoomsContext, entries) == 144 &&
              offsetof(RoomsContext, entryCount) == 148 && sizeof(RoomEntry) == 8,
              "rooms.s's RoomsContext");
static_assert(sizeof(RoomLevel) == 16 && offsetof(RoomLevel, first) == 12 && sizeof(RoomSeen) == 68,
              "rooms.s's RoomLevel, RoomSeen");
static_assert(sizeof(FaceRoom) == 112 && offsetof(FaceRoom, quadsCount) == 16 && offsetof(FaceRoom, camera) == 32 &&
              offsetof(FaceRoom, m) == 44 && offsetof(FaceRoom, t) == 64 && offsetof(FaceRoom, clip) == 76 &&
              offsetof(FaceRoom, flags) == 92 && offsetof(FaceRoom, verticesCount) == 104 &&
              offsetof(FaceRoom, room) == 106 && offsetof(FaceRoom, caustics) == 108 &&
              sizeof(RoomGeometry) == 32 && offsetof(RoomGeometry, quadsCount) == 12 &&
              offsetof(RoomCaustics, starts) == 68, "rooms.s's FaceRoom, RoomGeometry, RoomCaustics");

#define FRAME_WIDTH     352
#define FRAME_HEIGHT    224

static RoomsContext gCtx;
static uint8_t gHidden[MAX_LEVEL_ROOMS];
static uint8_t gSeenNear[MAX_LEVEL_ROOMS];
static RoomsHide gHide;
static uint16_t gListCopy[ROOMS_LISTED];
static int32_t gListCopied;

static_assert(offsetof(RoomsContext, verticesTop) == 152 && offsetof(RoomsContext, hidden) == 156 &&
              offsetof(RoomsContext, seenNear) == 160 && offsetof(RoomsContext, tiny) == 164 &&
              offsetof(RoomsContext, boxes) == 168 && offsetof(RoomsContext, boxCount) == 172 &&
              offsetof(RoomsContext, solid) == 176 && offsetof(RoomsContext, solidCount) == 180 &&
              offsetof(RoomsContext, divFrom) == 184 && offsetof(RoomsContext, zTop) == 188 &&
              offsetof(RoomsContext, reach) == 192 && offsetof(RoomsContext, faded) == 196,
              "rooms.s's RoomsContext");
static_assert(sizeof(BoxSeen) == 40 && offsetof(BoxSeen, near) == 8 && offsetof(BoxSeen, lo) == 12 &&
              offsetof(BoxSeen, hi) == 24 && offsetof(BoxSeen, area) == 36 && sizeof(SolidBox) == 28,
              "rooms.s's BoxSeen, SolidBox");
static int32_t gView[12];
static int32_t gClip[MAX_LEVEL_ROOMS][4];
static uint8_t gVisible[MAX_LEVEL_ROOMS];
static uint16_t gList[ROOMS_LISTED + 1];
static RoomSeen gSeen[ROOMS_LISTED];
static FaceRoom gJobs[2][ROOM_JOBS];        // two deep (roomsSeen)
static int16_t gCausticsTable[2][32];
static int32_t gFills[2][ROOM_FILLS][4];
static int32_t gJobCounts[2], gVoids[2];
static int32_t gWalkSet, gFrameSet;         // the last walk's set, the frame's
static RoomEntry gEntries[ROOM_ENTRIES];
static int16_t gEntryFirst[MAX_LEVEL_ROOMS];    // each room's first entry, then gEntryNext's
static int16_t gEntryNext[ROOM_ENTRIES];
static bool gEntriesListed;     // gEntryFirst made for the walk's entries
static bool gItemsTest;
static const uint32_t* gSines;
static int32_t gSolidCount;
static BoxSeen gBoxes[2][BOXES_SEEN];       // two deep, as the jobs
static int32_t gBoxCounts[2];
#ifndef RENDER_LAB
static int32_t gFloorY = 0x7FFFFFFF;
static uint8_t gUnderOnly[2][UNDER_LISTED + 1];     // two deep, as the jobs: the count, then the rooms
#endif

// The rooms fading (roomsFade), two deep as the jobs: a walk reads the frame's and makes its own,
// so that a walk made again for the same frame steps no further. Kept cache-through: the walks
// alternate between the CPUs.
#define FADE_ROOMS      64      // rooms fading at once, kept
#define FADE_WET        4       // wet rooms fading a frame with their caustics; more fade without
#define FADE_SHADE      512     // the shade a step of fade adds (ROOM_FADE_DARK of them: 8191 and more)
struct FadeRoom
{
    uint8_t room, fade;
};
struct FadeSet
{
    int32_t tick;               // the walk's
    int32_t count;
    FadeRoom rooms[FADE_ROOMS];
    int32_t shownCount;         // the rooms fades[] has a shade for
    uint8_t shown[ROOMS_LISTED];
};
static FadeSet gFadeSets[2];
static uint16_t gFades[2][MAX_LEVEL_ROOMS];     // by set, cache-through: roomsFades
static int32_t gFadeTicks;      // roomsFade's
static uint8_t gReach[MAX_LEVEL_ROOMS];
static uint8_t gFaded[MAX_LEVEL_ROOMS];         // the walk's: the frame's fades by room (0 between walks)
static uint8_t gAllDark[MAX_LEVEL_ROOMS];       // the walk's with no fading: every tiny window filled
static int16_t gFadeTables[ROOM_FADE_DARK + 1][32];     // a dry room's caustics' table at each fade
static int16_t gFadeWet[2][FADE_WET][32];       // a wet one's, its caustics added

void roomsInit(const RoomsLevel &level)
{
    gCtx.level = level.level;
    gCtx.portals = level.portals;
    gCtx.divTable = divTable;
    gCtx.view = gView;
    gCtx.clip = gClip;
    gCtx.visible = gVisible;
    gCtx.list = gList;
    gCtx.seen = gSeen;
    for (uint32_t i = 0; i < level.count && i < MAX_LEVEL_ROOMS; i++)
    {
        gClip[i][0] = FRAME_WIDTH;
        gClip[i][1] = FRAME_HEIGHT;
        gClip[i][2] = 0;
        gClip[i][3] = 0;
        gVisible[i] = 0;
    }
    gCtx.k18 = 1 << 18;
    gCtx.k20 = 1 << 20;
    gCtx.viewMax = (1024 * 20) << 14;
    gCtx.divFrom = divTable + 32;
    gCtx.zTop = (uint32_t(gCtx.viewMax) >> 18) - 32;
    gCtx.geometry = level.geometry;
    gCtx.rgeo = level.rgeo;
    gCtx.vertices = level.vertices;
    gCtx.jobs = gJobs[0];
    gCtx.caustics = level.caustics;
    gCtx.table = gCausticsTable[0];
    gCtx.fills = gFills[0];
    gCtx.farScaled = 1;
    gCtx.entries = gEntries;
    gCtx.verticesTop = MAX_VERTICES;
    gCtx.hidden = uncached(gHidden);
    gCtx.seenNear = uncached(gSeenNear);
    gSines = level.sines;

    // no room fading in the new level
    gCtx.reach = gReach;
    memset(gReach, 0, sizeof(gReach));
    memset(gFaded, 0, sizeof(gFaded));
    memset(gAllDark, ROOM_FADE_DARK, sizeof(gAllDark));
    gCtx.faded = gAllDark;
    for (int32_t s = 0; s < 2; s++)
    {
        FadeSet* set = uncached(&gFadeSets[s]);
        set->count = 0;
        set->shownCount = 0;
        set->tick = 0;
        for (int32_t r = 0; r < MAX_LEVEL_ROOMS; r++) {
            uncached(gFades[s])[r] = 0;
        }
    }
    for (int32_t f = 0; f <= ROOM_FADE_DARK; f++)
    {
        for (int32_t i = 0; i < 32; i++) {
            gFadeTables[f][i] = int16_t(f * FADE_SHADE);
        }
    }
}

void roomsFade(int32_t ticks)
{
    gFadeTicks = ticks;
}

const uint16_t* roomsFades()
{
    return uncached(&gFadeSets[gFrameSet])->shownCount ? uncached(gFades[gFrameSet]) : nullptr;
}

uint32_t roomsTick()
{
    return uint32_t(uncached(&gFadeSets[gFrameSet])->tick);
}

void roomsFarScaled(bool on)
{
    gCtx.farScaled = on;
}

void roomsFar(int32_t far)
{
    gCtx.viewMax = far << 14;
    gCtx.zTop = (uint32_t(gCtx.viewMax) >> 18) - 32;
}

void roomsPortalsPrepare(void* portals, uint32_t count)
{
    struct Portal
    {
        uint16_t room;
        uint8_t facing, edges;
        int16_t lengths[2];
        int16_t v[4][3];
    };
    Portal* p = (Portal*)portals;
    for (uint32_t i = 0; i < count; i++, p++)
    {
        const int16_t* n = (const int16_t*)&p->facing;
        const int32_t axis = n[0] ? 0 : n[1] ? 1 : 2;
        const uint8_t facing = uint8_t(axis * 4 | (n[axis] < 0 ? 0x80 : 0));
        // a rectangle: corners 1 and 3 each a way along one axis from corner 0, and corner 2 both
        int32_t along[2] = { -1, -1 };
        int32_t lengths[2] = {};
        bool rect = true;
        for (int32_t e = 0; e < 2; e++)
        {
            const int16_t* to = p->v[e ? 3 : 1];
            for (int32_t k = 0; k < 3; k++)
            {
                const int32_t d = to[k] - p->v[0][k];
                if (d)
                {
                    rect = rect && along[e] < 0;
                    along[e] = k;
                    lengths[e] = d;
                }
            }
        }
        for (int32_t k = 0; k < 3 && rect; k++)
        {
            rect = p->v[2][k] == p->v[0][k] + (along[0] == k ? lengths[0] : 0) + (along[1] == k ? lengths[1] : 0);
        }
        rect = rect && along[0] >= 0 && along[1] >= 0 && lengths[0] == int16_t(lengths[0]) && lengths[1] == int16_t(lengths[1]);
        p->facing = facing;
        p->edges = rect ? uint8_t(along[0] | along[1] << 2 | 0x10) : 0;
        p->lengths[0] = int16_t(lengths[0]);
        p->lengths[1] = int16_t(lengths[1]);
    }
}

#ifndef RENDER_LAB
const RoomLevel* roomsLevelTable()
{
    return gCtx.level;
}

const void* roomsPortalTable()
{
    return gCtx.portals;
}

const RoomGeometry* roomsGeometryTable()
{
    return gCtx.geometry;
}
#endif

void roomsTiny(int32_t pixels)
{
    gCtx.tiny = pixels;
}

void roomsView(const int32_t camera[3], const int32_t view[12], const int32_t viewport[4], uint32_t cameraRoom)
{
    for (int32_t k = 0; k < 3; k++) {
        gCtx.camera[k] = camera[k];
    }
    for (int32_t k = 0; k < 12; k++) {
        gView[k] = view[k];
    }
    for (int32_t k = 0; k < 4; k++) {
        gCtx.viewport[k] = viewport[k];
    }
    gCtx.cameraRoom = cameraRoom;
}

RoomsContext& roomsContext()
{
    return gCtx;
}

void roomsSolidBoxes(const SolidBox* boxes, uint32_t count)
{
    gCtx.solid = boxes;
    gSolidCount = count;
}

const BoxSeen* roomsBoxes(const FaceRoom* jobs, int32_t &count)
{
    int32_t set = jobs == gJobs[1];
    count = gBoxCounts[set];
    return gBoxes[set];
}

#ifndef RENDER_LAB
void roomsFloorSet(int32_t y)
{
    gFloorY = y;
}

// The walk's rooms under the floor seen only through its openings (rooms.h roomsFloorSet).
static void underOnly(uint8_t* only)
{
    only[0] = 0;
    if (gFloorY == 0x7FFFFFFF || gCtx.camera[1] >= gFloorY || gCtx.entryCount > ROOM_ENTRIES)
        return;
    const RoomLevel* level = gCtx.level;
    const int32_t under = gFloorY - 2;
    // reached without an opening, from the camera's room on, till no more are
    uint8_t reached[MAX_LEVEL_ROOMS];
    memset(reached, 0, sizeof(reached));
    reached[gCtx.cameraRoom] = 1;
    for (bool more = true; more; )
    {
        more = false;
        for (int32_t e = 0; e < gCtx.entryCount; e++)
        {
            const RoomEntry &entry = gEntries[e];
            if (reached[entry.room] || !reached[entry.from])
                continue;
            const int16_t* p = (const int16_t*)entry.portal;    // Portal: to, normal, corners
            if ((((const uint8_t*)p)[2] & 12) == 4 && uint32_t(p[5] - under) <= 4 &&     // its normal's on y
                level[entry.from].yTop < under && level[entry.room].yTop >= under)
                continue;
            reached[entry.room] = 1;
            more = true;
        }
    }
    for (int32_t i = 0; i < gCtx.listed; i++)
    {
        const uint32_t room = gList[i];
        if (level[room].yTop >= under && !reached[room] && only[0] < UNDER_LISTED) {
            only[++only[0]] = uint8_t(room);
        }
    }
}

const uint8_t* roomsUnderOnly(const FaceRoom* jobs)
{
    return gUnderOnly[jobs == gJobs[1]];
}
#endif

// The frame's fading rooms where the walk reads them (gFaded), and no room come to yet.
static void fadeBefore()
{
    const FadeSet* was = uncached(&gFadeSets[gFrameSet]);
    const int32_t count = was->count;
    for (int32_t i = 0; i < count; i++) {
        gFaded[was->rooms[i].room] = was->rooms[i].fade;
    }
    gCtx.faded = gFadeTicks ? gFaded : gAllDark;
    memset(gReach, 0, sizeof(gReach));
    gReach[gCtx.cameraRoom] = REACH_CLEAR;
}

static uint8_t gShownWalk[MAX_LEVEL_ROOMS];     // the walk's: by room listed, the fade it shows
static bool gWalkFading;        // ... any

// The walk's fading rooms from the frame's, by how the walk came to each (stepped by the ticks
// since the frame's walk); what each room listed shows; the shades for what stands in them.
static void fadeAfter(int32_t set)
{
    const FadeSet* was = uncached(&gFadeSets[gFrameSet]);
    FadeSet* now = uncached(&gFadeSets[set]);
    const int32_t tick = gCtx.caustics ? gCtx.caustics->phase : 0;
    int32_t elapsed = tick - was->tick;
    elapsed = elapsed < 0 ? 0 : elapsed > 4 ? 4 : elapsed;
    const int32_t step = gFadeTicks ? elapsed * (ROOM_FADE_DARK / gFadeTicks) : 0;
    FadeRoom rooms[FADE_ROOMS];
    int32_t count = 0;
    if (gFadeTicks)
    {
        // listed, come to through tiny windows alone, not fading: begun
        for (int32_t i = 0; i < gCtx.listed && i < ROOMS_LISTED && step; i++)
        {
            const uint32_t room = gList[i];
            if (gReach[room] == REACH_TINY && !gFaded[room] && count < FADE_ROOMS)
            {
                gFaded[room] = 0xFF;    // listed twice: once
                rooms[count].room = uint8_t(room);
                rooms[count++].fade = uint8_t(step < ROOM_FADE_DARK ? step : ROOM_FADE_DARK);
            }
        }
        // fading: through a window past tiny, lighter; through tiny ones alone, darker; not come
        // to, done
        const int32_t was_count = was->count;
        for (int32_t i = 0; i < was_count; i++)
        {
            const uint32_t room = was->rooms[i].room;
            int32_t fade = was->rooms[i].fade;
            fade = gReach[room] & REACH_CLEAR ? fade - step : gReach[room] & REACH_TINY ? fade + step : 0;
            fade = fade < 0 ? 0 : fade > ROOM_FADE_DARK ? ROOM_FADE_DARK : fade;
            if (fade && count < FADE_ROOMS)
            {
                rooms[count].room = uint8_t(room);
                rooms[count++].fade = uint8_t(fade);
            }
        }
    }
    for (int32_t i = 0; i < was->count; i++) {
        gFaded[was->rooms[i].room] = 0;
    }
    for (int32_t i = 0; i < count; i++) {
        gFaded[rooms[i].room] = 0;
    }
    for (int32_t i = 0; i < count; i++) {
        gFaded[rooms[i].room] = rooms[i].fade;
    }

    // what a room listed shows: its own fade, or the darkness of the lightest way to it from the
    // camera's room if that's darker (a room seen only through one fading fades with it)
    gWalkFading = count > 0;
    if (gWalkFading)
    {
        memset(gShownWalk, 0xFF, sizeof(gShownWalk));
        gShownWalk[gCtx.cameraRoom] = gFaded[gCtx.cameraRoom];
        const int32_t entries = gCtx.entryCount;
        for (int32_t pass = 0; pass < 8 && entries <= ROOM_ENTRIES; pass++)
        {
            bool changed = false;
            for (int32_t e = 0; e < entries; e++)
            {
                const uint32_t from = gShownWalk[gEntries[e].from];
                if (from == 0xFF)
                    continue;
                const uint32_t own = gFaded[gEntries[e].room];
                const uint32_t shown = own > from ? own : from;
                if (shown < gShownWalk[gEntries[e].room])
                {
                    gShownWalk[gEntries[e].room] = uint8_t(shown);
                    changed = true;
                }
            }
            if (!changed)
                break;
        }
        for (int32_t i = 0; i < gCtx.listed && i < ROOMS_LISTED; i++)
        {
            const uint32_t room = gList[i];
            if (gShownWalk[room] == 0xFF) {
                gShownWalk[room] = gFaded[room];
            }
        }
    }

    // the shades for what stands in the rooms
    uint16_t* fades = uncached(gFades[set]);
    for (int32_t i = 0; i < now->shownCount; i++) {
        fades[now->shown[i]] = 0;
    }
    int32_t shownCount = 0;
    for (int32_t i = 0; i < gCtx.listed && i < ROOMS_LISTED && gWalkFading; i++)
    {
        const uint32_t room = gList[i];
        const int32_t shade = gShownWalk[room] * FADE_SHADE;
        if (shade)
        {
            fades[room] = uint16_t(shade < 8191 ? shade : 8191);
            now->shown[shownCount++] = uint8_t(room);
        }
    }
    now->shownCount = shownCount;
    for (int32_t i = 0; i < count; i++)
    {
        now->rooms[i] = rooms[i];
        gFaded[rooms[i].room] = 0;
    }
    now->count = count;
    now->tick = tick;
}

// The walk's jobs of rooms fading: their shades darkened by the caustics' table, a wet room's
// caustics kept while there are tables for them.
static void fadeJobs(int32_t set)
{
    if (!gWalkFading)
        return;
    int32_t wet = 0;
    for (int32_t j = 0; j < gCtx.jobCount; j++)
    {
        FaceRoom &job = gCtx.jobs[j];
        const int32_t fade = gShownWalk[job.room];
        if (!fade)
            continue;
        if (job.caustics && wet < FADE_WET)
        {
            int16_t* table = gFadeWet[set][wet++];
            for (int32_t i = 0; i < 32; i++) {
                table[i] = int16_t(job.caustics[i] + fade * FADE_SHADE);
            }
            job.caustics = table;
        }
        else
        {
            job.caustics = gFadeTables[fade];
        }
    }
}

void roomsSeen(bool take)
{
    int32_t set = gFrameSet ^ 1;
    gCtx.jobs = gJobs[set];
    gCtx.fills = gFills[set];
    gCtx.table = gCausticsTable[set];
    if (gHide) {
        gHide(gCtx.camera, gView, gCtx.cameraRoom, uncached(gHidden));
    }
    fadeBefore();
#ifndef RENDER_LAB
    gCtx.boxes = gBoxes[set];
    gCtx.solidCount = gSolidCount;
    roomsBoxesAsm(&gCtx);
    gBoxCounts[set] = gCtx.boxCount;
#endif
    roomsSeenAsm(&gCtx);
    fadeAfter(set);
#ifndef RENDER_LAB
    underOnly(gUnderOnly[set]);
#endif
    streamStep(&gCtx);
    roomsJobsAsm(&gCtx);
    fadeJobs(set);
    if (gHide)
    {
        for (int32_t i = 0; i < gCtx.listed && i < ROOMS_LISTED; i++) {
            uncached(gListCopy)[i] = gList[i];
        }
        *uncached(&gListCopied) = gCtx.listed;
    }
    gJobCounts[set] = gCtx.jobCount;
    gVoids[set] = gCtx.voids;
    gWalkSet = set;
    gEntriesListed = false;
    if (take) {
        roomsTake();
    }
}

void roomsTake()
{
    gFrameSet = gWalkSet;
}

void roomsNone()
{
    gJobCounts[gFrameSet] = gVoids[gFrameSet] = 0;
}

void roomsItemsTest(bool on)
{
    gItemsTest = on;
}

// The test's margin, world units: the frames between A and B, an enemy's
// head and neck turned past its frame's box, the planes' rounding.
#define SEEN_MARGIN     256
#define SEEN_DEPTH      24      // rooms back from an item's: further, it is taken as seen
#define WALL            (-127 * 256)

// A box turned about y: its centre from the camera, its heading's sine and
// cosine (2^14), its half sizes along its own x y z; places and sizes in 16
// world units (BOX_SHIFT: the test's sums fit a longword), sizes rounded up.
#define BOX_SHIFT       4
#define BOX_FAR         (1 << 14)   // a centre further than this many units, the box is taken as seen
struct Box
{
    int32_t c[3];
    int32_t sin, cos;
    int32_t h[3];
};

static uint8_t gSeenState[MAX_LEVEL_ROOMS];    // 1 searched, 2 seen from the camera's room

// v >> s, arithmetic, s 0 .. 63, the result's 32 bits, in the CPU's own
// shifts (GCC's 64-bit shift is a library call).
static inline int32_t shr64(int64_t v, int32_t s)
{
    int32_t high = int32_t(uint64_t(v) >> 32);
    uint32_t low = uint32_t(v);
    if (s >= 32)
        return high >> (s - 32);
    if (!s)
        return int32_t(low);
    return int32_t((uint32_t(high) << (32 - s)) | (low >> s));
}

// The number of bits v takes.
static int32_t bitLength(uint32_t v)
{
    int32_t bits = 0;
    if (v >> 16) {
        v >>= 16;
        bits += 16;
    }
    if (v >> 8) {
        v >>= 8;
        bits += 8;
    }
    if (v >> 4) {
        v >>= 4;
        bits += 4;
    }
    if (v >> 2) {
        v >>= 2;
        bits += 2;
    }
    if (v >> 1) {
        v >>= 1;
        bits += 1;
    }
    return bits + int32_t(v);
}

// A portal's planes through the camera and each of its edges, their normals
// cut to 15 bits and turned to its inside (0 0 0: the camera in the plane),
// kept for the frame in a slot of PLANE_SLOTS once made.
#define PLANE_SLOTS     32
static int16_t gPlanes[PLANE_SLOTS][4][3];
static int8_t gEntrySlot[ROOM_ENTRIES];     // -1: none yet
static int32_t gSlotsUsed;

static const int16_t (*portalPlanes(int32_t e, int16_t (*own)[3]))[3]
{
    if (gEntrySlot[e] >= 0)
        return gPlanes[gEntrySlot[e]];
    int16_t (*planes)[3] = own;
    if (gSlotsUsed < PLANE_SLOTS)
    {
        gEntrySlot[e] = int8_t(gSlotsUsed);
        planes = gPlanes[gSlotsUsed++];
    }
    const RoomEntry &entry = gEntries[e];
    const RoomLevel &from = gCtx.level[entry.from];
    const int16_t* corner = (const int16_t*)(entry.portal + 8);
    int32_t w[4][3];
    for (int32_t i = 0; i < 4; i++)
    {
        w[i][0] = (from.x << 8) + corner[3 * i] - gCtx.camera[0];
        w[i][1] = corner[3 * i + 1] - gCtx.camera[1];
        w[i][2] = (from.z << 8) + corner[3 * i + 2] - gCtx.camera[2];
    }
    int32_t m[3];
    for (int32_t k = 0; k < 3; k++) {
        m[k] = w[0][k] + w[1][k] + w[2][k] + w[3][k];
    }
    for (int32_t i = 0; i < 4; i++)
    {
        const int32_t* a = w[i];
        const int32_t* b = w[(i + 1) & 3];
        int64_t n[3] = {
            int64_t(a[1]) * b[2] - int64_t(a[2]) * b[1],
            int64_t(a[2]) * b[0] - int64_t(a[0]) * b[2],
            int64_t(a[0]) * b[1] - int64_t(a[1]) * b[0],
        };
        int64_t big = 0;
        for (int32_t k = 0; k < 3; k++)
        {
            int64_t v = n[k] < 0 ? -n[k] : n[k];
            big = v > big ? v : big;
        }
        uint32_t high = uint32_t(uint64_t(big) >> 32);
        int32_t bits = high ? 32 + bitLength(high) : bitLength(uint32_t(big));
        int32_t shift = bits > 15 ? bits - 15 : 0;
        int32_t nn[3];
        for (int32_t k = 0; k < 3; k++) {
            nn[k] = shr64(n[k], shift);
        }
        int64_t inner = int64_t(nn[0]) * m[0] + int64_t(nn[1]) * m[1] + int64_t(nn[2]) * m[2];
        for (int32_t k = 0; k < 3; k++) {
            planes[i][k] = int16_t(inner < 0 ? -nn[k] : nn[k]);
        }
    }
    return planes;
}

// The box reaching the inner side of each of entry e's planes (some ray from
// the camera through the portal may meet it).
static bool throughPortal(int32_t e, const Box &s)
{
    int16_t own[4][3];
    const int16_t (*planes)[3] = portalPlanes(e, own);
    for (int32_t i = 0; i < 4; i++)
    {
        const int16_t* nn = planes[i];
        // the centre's distance, the box's reach toward the plane along its
        // own x (cos, 0, -sin), y and z (sin, 0, cos)
        int32_t d = nn[0] * s.c[0] + nn[1] * s.c[1] + nn[2] * s.c[2];
        int32_t ax = (nn[0] * s.cos - nn[2] * s.sin) >> 14;
        int32_t az = (nn[0] * s.sin + nn[2] * s.cos) >> 14;
        int32_t reach = (ax < 0 ? 1 - ax : ax + 1) * s.h[0] + (nn[1] < 0 ? -nn[1] : nn[1]) * s.h[1] +
                        (az < 0 ? 1 - az : az + 1) * s.h[2];
        if (d + reach < 0)
            return false;
    }
    return true;
}

// Whether the box could show in room through some chain of the walk's
// entries back to the camera's room.
static bool seenFrom(uint32_t room, const Box &s, int32_t depth)
{
    if (room == gCtx.cameraRoom || depth > SEEN_DEPTH)
        return true;
    if (gSeenState[room])
        return gSeenState[room] == 2;
    gSeenState[room] = 1;
    for (int32_t e = gEntryFirst[room]; e >= 0; e = gEntryNext[e])
    {
        const RoomEntry &entry = gEntries[e];
        if (throughPortal(e, s) && seenFrom(entry.from, s, depth + 1))
        {
            gSeenState[room] = 2;
            return true;
        }
    }
    return false;
}

static bool boxSeen(uint32_t room, const Box &s)
{
    memset(gSeenState, 0, sizeof(gSeenState));
    return seenFrom(room, s, 0);
}

extern "C" int32_t roomsItemSeen(const ItemRecord* item, const int16_t* frameA, const int16_t* frameB,
                                 const CallRecord* call)
{
    uint32_t room = item->room;
    if (!gItemsTest || room == gCtx.cameraRoom || room >= MAX_LEVEL_ROOMS || gCtx.entryCount > ROOM_ENTRIES)
        return 1;
    if (!gEntriesListed)
    {
        for (uint32_t i = 0; i < MAX_LEVEL_ROOMS; i++) {
            gEntryFirst[i] = -1;
        }
        memset(gEntrySlot, -1, sizeof(gEntrySlot));
        gSlotsUsed = 0;
        // a portal the walk came back through listed once
        for (int32_t e = gCtx.entryCount - 1; e >= 0; e--)
        {
            int32_t same = gEntryFirst[gEntries[e].room];
            while (same >= 0 && gEntries[same].portal != gEntries[e].portal) {
                same = gEntryNext[same];
            }
            if (same >= 0)
                continue;
            gEntryNext[e] = gEntryFirst[gEntries[e].room];
            gEntryFirst[gEntries[e].room] = int16_t(e);
        }
        gEntriesListed = true;
    }
    // both frames' boxes in one, its centre turned to the item's heading
    int32_t lo[3], hi[3];
    for (int32_t k = 0; k < 3; k++)
    {
        lo[k] = frameA[2 * k] < frameB[2 * k] ? frameA[2 * k] : frameB[2 * k];
        hi[k] = frameA[2 * k + 1] > frameB[2 * k + 1] ? frameA[2 * k + 1] : frameB[2 * k + 1];
    }
    uint32_t sc = gSines[uint16_t(item->item.angle[1]) >> 4];
    Box s;
    s.sin = int16_t(sc >> 16);
    s.cos = int16_t(sc);
    int32_t cx = (lo[0] + hi[0]) >> 1, cz = (lo[2] + hi[2]) >> 1;
    int32_t c[3] = {
        item->item.pos[0] + ((cx * s.cos + cz * s.sin) >> 14) - gCtx.camera[0],
        item->item.pos[1] + ((lo[1] + hi[1]) >> 1) - gCtx.camera[1],
        item->item.pos[2] + ((cz * s.cos - cx * s.sin) >> 14) - gCtx.camera[2],
    };
    for (int32_t k = 0; k < 3; k++)
    {
        if (c[k] >= BOX_FAR << BOX_SHIFT || c[k] <= -(BOX_FAR << BOX_SHIFT))
            return 1;
        s.c[k] = c[k] >> BOX_SHIFT;
        s.h[k] = ((hi[k] - lo[k] + SEEN_MARGIN * 2) >> (BOX_SHIFT + 1)) + 2;
    }
    if (boxSeen(room, s))
        return 1;
    // its shadow: the box's floor plan, flat on the floor below it
    const CallRecord* next = call + 1;
    if (next->kind == CALL_SHADOW && next->index == call->index && next->args[0] != WALL)
    {
        int32_t floor = next->args[0] - gCtx.camera[1];
        if (floor >= BOX_FAR << BOX_SHIFT || floor <= -(BOX_FAR << BOX_SHIFT))
            return 1;
        s.c[1] = floor >> BOX_SHIFT;
        s.h[1] = (SEEN_MARGIN >> BOX_SHIFT) + 2;
        return boxSeen(room, s);
    }
    return 0;
}

extern "C" void roomsMakeWay(RoomsContext* ctx, int32_t over)
{
    RoomSeen* seen = ctx->seen;
    while (over > 0)
    {
        RoomSeen* least = nullptr;
        int32_t leastArea = 0;
        for (int32_t i = 0; i < ctx->listed; i++)
        {
            RoomSeen &s = seen[i];
            if (s.dropped || s.room == ctx->cameraRoom || !ctx->level[s.room].vertices)
                continue;
            int32_t area = (s.window[2] - s.window[0]) * (s.window[3] - s.window[1]);
            if (!least || area < leastArea)
            {
                least = &s;
                leastArea = area;
            }
        }
        if (!least)
            return;
        uint32_t room = least->room;
        if (ctx->voids < ROOM_FILLS)
        {
            for (int32_t k = 0; k < 4; k++) {
                ctx->fills[ctx->voids][k] = least->window[k];
            }
        }
        ctx->voids++;
        int32_t size = (ctx->level[room].vertices + 15) & ~15;
        for (int32_t i = 0; i < ctx->listed; i++)
        {
            if (seen[i].room == room && !seen[i].dropped)
            {
                seen[i].dropped = 1;
                over -= size;
            }
        }
    }
}

void roomsHideWith(RoomsHide hide)
{
    gHide = hide;
}

int32_t roomsListCopy(uint16_t* out, int32_t max)
{
    int32_t n = *uncached(&gListCopied);
    n = n < max ? n : max;
    for (int32_t i = 0; i < n; i++) {
        out[i] = uncached(gListCopy)[i];
    }
    return n;
}

FaceRoom* roomsJobs(uint32_t &count)
{
    count = gJobCounts[gFrameSet];
    return gJobs[gFrameSet];
}

FaceRoom* roomsJobsAhead(uint32_t &count)
{
    count = gJobCounts[gWalkSet];
    return gJobs[gWalkSet];
}

const int32_t (*roomsFills(int32_t &count))[4]
{
    count = gVoids[gFrameSet] < ROOM_FILLS ? gVoids[gFrameSet] : ROOM_FILLS;
    return gFills[gFrameSet];
}

}
