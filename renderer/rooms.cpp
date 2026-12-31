// The rooms seen (rooms.h): the walk and the jobs through rooms.s.
#include "rooms.h"
#include "roomstream.h"

#include "platform.h"

#include <stddef.h>
#include <string.h>

namespace render {

#ifdef PERF_SOAK
uint32_t gRoomsMadeWay;
#endif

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
#define FRAME_HEIGHT    gFrameHeight    // 224 or 240 lines (saturn/system.h)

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
static UnderOnly gUnderOnly[2];     // two deep, as the jobs
#endif

// The rooms fading (rooms.h ROOM_FADE_DARK), two deep as the jobs: a walk reads the frame's and
// makes its own, so that a walk made again for the same frame steps no further. Cache-through: the
// walks alternate between the CPUs.
#define FADE_ROOMS      64      // rooms fading at once, kept
struct FadeRoom
{
    uint8_t room, fade;
};
struct FadeSet
{
    int32_t tick;               // the walk's game tick
    int32_t count;
    FadeRoom rooms[FADE_ROOMS];
    int32_t shown;              // how many rooms listed show a fade (fades[] isn't 0)
};
static FadeSet gFadeSets[2];
static uint8_t gFades[2][MAX_LEVEL_ROOMS];      // by set, by room: the fade it shows (roomsFades)
// the walk's own, by room: how it came to it (REACH_*); the frame's fades (0 between walks); for
// each listed, the fade it shows
static uint8_t gReach[MAX_LEVEL_ROOMS];
static uint8_t gFaded[MAX_LEVEL_ROOMS];
static uint8_t gShown[MAX_LEVEL_ROOMS];

LEVEL_START void roomsInit(const RoomsLevel &level)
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
        // dropped where listed, so the walk makes its window a fill (rooms.s), as a debug build's hidden rooms
        uncached(gHidden)[i] = level.level[i].flags & ROOM_EMPTY;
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
    gCtx.faded = gFaded;
    memset(gFaded, 0, sizeof(gFaded));
    for (int32_t s = 0; s < 2; s++)
    {
        FadeSet* set = uncached(&gFadeSets[s]);
        set->count = 0;
        set->shown = 0;
        set->tick = 0;
        memset(uncached(gFades[s]), 0, sizeof(gFades[s]));
    }
}

const uint8_t* roomsFades()
{
    return uncached(&gFadeSets[gFrameSet])->shown ? uncached(gFades[gFrameSet]) : nullptr;
}

const uint8_t* roomsFadesOf(const FaceRoom* jobs)
{
    const int32_t set = jobs == gJobs[1];
    return uncached(&gFadeSets[set])->shown ? uncached(gFades[set]) : nullptr;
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

// The walk's rooms seen only through the floor's openings and doorways, and which (rooms.h roomsFloorSet).
static void underOnly(UnderOnly &only)
{
    only.count = only.openings = 0;
    if (gFloorY == 0x7FFFFFFF || gCtx.camera[1] >= gFloorY || gCtx.entryCount > ROOM_ENTRIES)
        return;
    const RoomLevel* level = gCtx.level;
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
            if (reached[entry.room] || !reached[entry.from] ||
                floorOpening((const int16_t*)entry.portal, level, entry.from, gFloorY))
                continue;
            reached[entry.room] = 1;
            more = true;
        }
    }
    // the openings crossed into rooms not reached, each room's own, and theirs to the rooms past it; with
    // too many openings, every one of them
    uint8_t through[MAX_LEVEL_ROOMS];
    memset(through, 0, sizeof(through));
    for (int32_t e = 0; e < gCtx.entryCount; e++)
    {
        const RoomEntry &entry = gEntries[e];
        if (reached[entry.room] || !reached[entry.from])
            continue;
        const int16_t* p = (const int16_t*)entry.portal;
        int32_t o = 0;
        while (o < only.openings && only.portal[o] != p) {
            o++;
        }
        if (o == only.openings && o < UNDER_OPENINGS)
        {
            only.from[o] = entry.from;
            only.portal[o] = p;
            only.openings++;
        }
        through[entry.room] |= o < UNDER_OPENINGS ? 1 << o : 0xFF;
    }
    for (bool more = true; more; )
    {
        more = false;
        for (int32_t e = 0; e < gCtx.entryCount; e++)
        {
            const RoomEntry &entry = gEntries[e];
            if (reached[entry.from] || (through[entry.room] | through[entry.from]) == through[entry.room])
                continue;
            through[entry.room] |= through[entry.from];
            more = true;
        }
    }
    for (int32_t i = 0; i < gCtx.listed; i++)
    {
        const uint32_t room = gList[i];
        if (!reached[room] && only.count < UNDER_LISTED)
        {
            only.rooms[only.count] = uint8_t(room);
            only.through[only.count] = through[room] ? through[room] : 0xFF;
            only.count++;
        }
    }
}

const UnderOnly* roomsUnderOnly(const FaceRoom* jobs)
{
    return &gUnderOnly[jobs == gJobs[1]];
}
#endif

// The frame's fading rooms where the walk reads them (gFaded), and no room come to yet.
static void fadeBefore()
{
    const FadeSet* was = uncached(&gFadeSets[gFrameSet]);
    const int32_t count = was->count;
    for (int32_t i = 0; i < count; i++)
    {
        const FadeRoom r = was->rooms[i];
        gFaded[r.room] = r.fade;
    }
    memset(gReach, 0, sizeof(gReach));
    gReach[gCtx.cameraRoom] = REACH_CLEAR;
}

// The walk's fading rooms from the frame's, a step for each tick since the frame's walk by how the
// walk came to each; the fade each room listed shows (roomsFades).
static void fadeAfter(int32_t set)
{
    const FadeSet* was = uncached(&gFadeSets[gFrameSet]);
    FadeSet* now = uncached(&gFadeSets[set]);
    const int32_t tick = gCtx.caustics ? gCtx.caustics->phase : 0;
    int32_t step = tick - was->tick;
    step = step < 0 ? 0 : step > 4 ? 4 : step;
    FadeRoom rooms[FADE_ROOMS];
    int32_t count = 0;
    const int32_t listed = gCtx.listed < ROOMS_LISTED ? gCtx.listed : ROOMS_LISTED;
    bool drawn = false;         // a room fading listed (not one kept black, which isn't)
    // listed, come to through tiny windows alone, not fading: begun
    for (int32_t i = 0; i < listed && step; i++)
    {
        const uint32_t room = gList[i];
        if (gReach[room] == REACH_TINY && !gFaded[room] && count < FADE_ROOMS)
        {
            gFaded[room] = 0xFF;        // listed twice: begun once
            rooms[count].room = uint8_t(room);
            rooms[count++].fade = uint8_t(step);
            drawn = true;
        }
    }
    // fading: through a window past tiny, lighter; through tiny ones alone, darker; not come to, done
    const int32_t wasCount = was->count;
    for (int32_t i = 0; i < wasCount; i++)
    {
        const FadeRoom r = was->rooms[i];
        const uint32_t reach = gReach[r.room];
        int32_t fade = reach & REACH_CLEAR ? r.fade - step : reach ? r.fade + step : 0;
        fade = fade > ROOM_FADE_DARK ? ROOM_FADE_DARK : fade;
        if (fade > 0 && count < FADE_ROOMS)
        {
            rooms[count].room = r.room;
            rooms[count++].fade = uint8_t(fade);
            drawn |= r.fade < ROOM_FADE_DARK || fade < ROOM_FADE_DARK;
        }
        gFaded[r.room] = 0;
    }

    uint8_t* fades = uncached(gFades[set]);
    if (now->shown) {
        memset(fades, 0, sizeof(gFades[set]));
    }
    int32_t shown = 0;
    if (drawn)
    {
        // what a room listed shows: its own fade, or that of the room it was seen from if darker,
        // over the walk's entries in the order it came to them, the lightest way kept
        for (int32_t i = 0; i < count; i++) {
            gFaded[rooms[i].room] = rooms[i].fade;
        }
        memset(gShown, 0xFF, sizeof(gShown));
        gShown[gCtx.cameraRoom] = gFaded[gCtx.cameraRoom];
        const int32_t entries = gCtx.entryCount < ROOM_ENTRIES ? gCtx.entryCount : ROOM_ENTRIES;
        for (int32_t e = 0; e < entries; e++)
        {
            const uint32_t room = gEntries[e].room;
            const uint32_t from = gShown[gEntries[e].from];
            const uint32_t own = gFaded[room];
            const uint32_t dark = own > from ? own : from;
            if (dark < gShown[room]) {
                gShown[room] = uint8_t(dark);
            }
        }
        for (int32_t i = 0; i < listed; i++)
        {
            const uint32_t room = gList[i];
            const uint32_t fade = gShown[room] != 0xFF ? gShown[room] : gFaded[room];
            fades[room] = uint8_t(fade);
            shown += fade != 0;
        }
        for (int32_t i = 0; i < count; i++) {
            gFaded[rooms[i].room] = 0;
        }
    }
    for (int32_t i = 0; i < count; i++) {
        now->rooms[i] = rooms[i];
    }
    now->shown = shown;
    now->count = count;
    now->tick = tick;
}

#ifdef WALK_CHECK
// Testing: each frame's rooms walked both ways, deep first and in the order come to, and what they found
// compared. The frame's are the deep walk's with gWalkDeep set.
extern "C" {
volatile int32_t gWalkDeep;
int32_t gWalkDeepNow;       // rooms.s's
struct WalkCheck
{
    uint32_t walks, rooms;          // compared, the rooms they listed
    uint32_t badRooms, badWindows, badDropped, badWays; // rooms found otherwise
    uint32_t lostFills;             // the deep walk's not within one of the wide's
    uint32_t newFills;              // ... and the other way round
    uint32_t deepIn, wideIn;        // doorways entered
    uint32_t deepAgain, wideAgain;  // ... the same one again
    uint32_t moved;                 // rooms at another place in the list
    uint32_t most;                  // the most doorways entered in a frame, the wide walk's
    uint32_t firstBad;              // the walk something was found otherwise in first
    uint32_t overFills;             // walks with more fills than are kept, either way
    uint32_t bareWalks;             // walks where a fill of the deep walk's isn't covered by all of the wide's together
    uint32_t barePixels, bareMost;  // its pixels left bare: in all, the most in a walk
    uint32_t bareRoom;              // the camera's room in the worst
    int32_t bareRect[4];            // ... and the fill
    uint32_t lostTiny;              // the deep walk's lost fills no bigger than a tiny window
    uint32_t lostUnseen;            // ... those not within the window of a faded room that the wide walk went into after all
} gWalkCheck;
}

struct WalkRoom
{
    int16_t window[4];
    uint8_t listed, dropped, way, place;
};
static WalkRoom gWalkRooms[MAX_LEVEL_ROOMS];
static int16_t gWalkFills[ROOM_FILLS][4];

static int32_t entriesAgain()
{
    int32_t again = 0;
    const int32_t n = gCtx.entryCount < ROOM_ENTRIES ? gCtx.entryCount : ROOM_ENTRIES;
    for (int32_t i = 1; i < n; i++)
    {
        int32_t j = 0;
        while (j < i && gEntries[j].portal != gEntries[i].portal) {
            j++;
        }
        again += j < i;
    }
    return again;
}

// The pixels of a fill that none of these fills covers.
static uint32_t fillBare(const int32_t* r, const int32_t (*o)[4], const int16_t (*s)[4], int32_t count)
{
    uint32_t bare = 0;
    for (int32_t y = r[1]; y <= r[3]; y++)
    {
        for (int32_t x = r[0]; x <= r[2];)
        {
            int32_t to = x;
            for (int32_t j = 0; j < count; j++)
            {
                int32_t f[4];
                for (int32_t k = 0; k < 4; k++) {
                    f[k] = o ? o[j][k] : s[j][k];
                }
                if (f[0] <= x && f[2] >= to && f[1] <= y && f[3] >= y) {
                    to = f[2] + 1;
                }
            }
            bare += to == x;
            x = to == x ? x + 1 : to;
        }
    }
    return bare;
}

// Whether this walk went, by a window past tiny, into a room faded black whose window holds this rectangle: the
// room itself is drawn there, where a walk that first saw it through a tiny window left a fill as well.
static bool fillEntered(const int32_t* r)
{
    for (int32_t i = 0; i < gCtx.listed; i++)
    {
        const RoomSeen &s = gSeen[i];
        if (gCtx.faded[s.room] == ROOM_FADE_DARK && (gReach[s.room] & REACH_CLEAR) && !s.dropped && s.window[0] <= r[0] &&
            s.window[1] <= r[1] && s.window[2] >= r[2] && s.window[3] >= r[3])
            return true;
    }
    return false;
}

static void walkCheck()
{
    WalkCheck &c = *uncached(&gWalkCheck);
    const int32_t deep = *uncached(&gWalkDeep) != 0;
    uint32_t bad = 0;
    int32_t was = 0, fills = 0, fillsWas = 0;
    for (int32_t pass = 0; pass < 2; pass++)
    {
        const int32_t way = pass ? deep : !deep;
        gWalkDeepNow = way;
        if (pass) {
            fadeBefore();
        }
        roomsSeenAsm(&gCtx);
        (way ? c.deepIn : c.wideIn) += gCtx.entryCount;
        (way ? c.deepAgain : c.wideAgain) += entriesAgain();
        if (!way && uint32_t(gCtx.entryCount) > c.most) {
            c.most = gCtx.entryCount;
        }
        if (!pass)
        {
            memset(gWalkRooms, 0, sizeof(gWalkRooms));
            was = gCtx.listed;
            for (int32_t i = 0; i < gCtx.listed; i++)
            {
                const RoomSeen &s = gSeen[i];
                WalkRoom &w = gWalkRooms[s.room];
                for (int32_t k = 0; k < 4; k++) {
                    w.window[k] = int16_t(s.window[k]);
                }
                w.listed = 1;
                w.dropped = s.dropped != 0;
                w.way = gReach[s.room];
                w.place = uint8_t(i);
            }
            fillsWas = gCtx.voids;
            fills = gCtx.voids < ROOM_FILLS ? gCtx.voids : ROOM_FILLS;
            for (int32_t i = 0; i < fills; i++) {
                for (int32_t k = 0; k < 4; k++) {
                    gWalkFills[i][k] = int16_t(gCtx.fills[i][k]);
                }
            }
        }
    }
    bad += was != gCtx.listed;
    for (int32_t i = 0; i < gCtx.listed; i++)
    {
        const RoomSeen &s = gSeen[i];
        const WalkRoom &w = gWalkRooms[s.room];
        const bool window = w.window[0] != s.window[0] || w.window[1] != s.window[1] || w.window[2] != s.window[2] ||
                            w.window[3] != s.window[3];
        c.badRooms += !w.listed;
        c.badWindows += window;
        c.badDropped += w.dropped != (s.dropped != 0);
        // noted clear, whether noted tiny too or not
        const bool way = (w.way & REACH_CLEAR) != (gReach[s.room] & REACH_CLEAR);
        c.badWays += way;
        c.moved += w.place != i;
        bad += !w.listed || window || w.dropped != (s.dropped != 0) || way;
    }
    // the fills of either within one of the other's (a room walked before its window has grown
    // leaves lesser ones too)
    const int32_t now = gCtx.voids < ROOM_FILLS ? gCtx.voids : ROOM_FILLS;
    uint32_t bareNow = 0;
    for (int32_t i = 0; i < fills + now; i++)
    {
        const bool first = i < fills;
        int32_t r[4];
        for (int32_t k = 0; k < 4; k++) {
            r[k] = first ? gWalkFills[i][k] : gCtx.fills[i - fills][k];
        }
        bool found = false;
        for (int32_t j = 0; j < (first ? now : fills) && !found; j++)
        {
            int32_t o[4];
            for (int32_t k = 0; k < 4; k++) {
                o[k] = first ? gCtx.fills[j][k] : gWalkFills[j][k];
            }
            found = o[0] <= r[0] && o[1] <= r[1] && o[2] >= r[2] && o[3] >= r[3];
        }
        (first == !deep ? c.lostFills : c.newFills) += !found;
        if (!found && first == !deep)
        {
            const uint32_t bare = first ? fillBare(r, gCtx.fills, nullptr, now) : fillBare(r, nullptr, gWalkFills, fills);
            bareNow += bare;
            c.lostTiny += (r[2] - r[0]) * (r[3] - r[1]) < gCtx.tiny;
            c.lostUnseen += !fillEntered(r);
            if (bareNow > c.bareMost)
            {
                c.bareMost = bareNow;
                c.bareRoom = gCtx.cameraRoom;
                for (int32_t k = 0; k < 4; k++) {
                    c.bareRect[k] = r[k];
                }
            }
        }
        bad += !found;
    }
    c.bareWalks += bareNow != 0;
    c.barePixels += bareNow;
    c.overFills += fillsWas > ROOM_FILLS || gCtx.voids > ROOM_FILLS;
    c.walks++;
    c.rooms += gCtx.listed;
    if (bad && !c.firstBad) {
        c.firstBad = c.walks;
    }
}
#endif

#ifndef RENDER_LAB
static const ViewFaces* gViewFaces;
#define NO_VIEW     0xFF
static uint8_t gViewLast;       // the last walk's sector, x << 4 | z from the bounds' corner

void roomsViewFaces(const ViewFaces* faces)
{
    *uncached(&gViewFaces) = faces;
    *uncached(&gViewLast) = NO_VIEW;
}

#define VIEW_CODE   __attribute__((noinline, section(".text.viewfaces")))

// A sector's x, 15 - x, z and 15 - z, as a rectangle has its sides, the even and the odd nibbles apart with a bit
// set over each: it is in a rectangle if none of the four is less than the rectangle's, which would borrow the bit.
struct ViewSector
{
    uint32_t even, odd;

    explicit ViewSector(uint32_t sector)
    {
        const uint32_t x = sector >> 4, z = sector & 15, sides = x << 12 | (15 - x) << 8 | z << 4 | (15 - z);
        even = (sides & 0x0F0F) | 0x1010;
        odd = (sides & 0xF0F0) | 0x10100;
    }
    bool in(uint32_t rect) const
    {
        return ((even - (rect & 0x0F0F)) & 0x1010) == 0x1010 && ((odd - (rect & 0xF0F0)) & 0x10100) == 0x10100;
    }
};

// The sector the camera is in as gViewLast has it, NO_VIEW if it isn't one of theirs.
static inline uint32_t viewSector(const ViewFaces* v, const int32_t camera[3])
{
    const uint32_t x = (camera[0] >> 10) - v->x0, z = (camera[2] >> 10) - v->z0;
    const int32_t y = camera[1] >> 8;
    const bool in = x < v->nx && z < v->nz && y >= v->y0 && y < v->y1 &&
        ((const uint16_t*)((const uint8_t*)v + v->sectorsAt))[x] & 1 << z;
    return in ? x << 4 | z : NO_VIEW;
}

VIEW_CODE bool viewItemUnseen(uint32_t item, const int32_t camera[3])
{
    const ViewFaces* v = *uncached(&gViewFaces);
    const uint32_t now = v ? viewSector(v, camera) : NO_VIEW;
    if (now == NO_VIEW)
        return false;
    const ViewRoom* r = (const ViewRoom*)((const uint8_t*)v + v->roomsAt) + v->rooms;
    while (--r, r->data & VIEW_ITEM)        // a list has a room before them
    {
        if (r->data != (VIEW_ITEM | item))
            continue;
        const uint16_t* rect = (const uint16_t*)((const uint8_t*)v + v->facesAt) + r->first;
        const ViewSector at(now);
        for (uint32_t i = r->count; i; i--)
        {
            if (at.in(*rect++))
                return true;
        }
    }
    return false;
}

VIEW_CODE uint32_t viewEgg(uint32_t item, const int32_t camera[3])
{
    const ViewFaces* v = *uncached(&gViewFaces);
    const uint32_t now = v && v->eggsAt ? viewSector(v, camera) : NO_VIEW;
    if (now == NO_VIEW)
        return 0;
    for (const uint8_t* egg = (const uint8_t*)v + v->eggsAt; *(const uint16_t*)egg != 0xFFFF; egg += 2 + 8 * v->nx)
    {
        if (*(const uint16_t*)egg == item)
            return egg[2 + (now >> 1)] >> (now & 1 ? 0 : 4) & 15;
    }
    return 0;
}

// A room's copy marked with what shows from neither sector.
static VIEW_CODE void viewMark(const ViewFaces* v, ViewRoom* r, const FaceRoom &job, uint32_t one, uint32_t other)
{
    const uint16_t* face = (const uint16_t*)((const uint8_t*)v + v->facesAt) + r->first;
    const ViewSector a(one), b(other);
    uint32_t some = 0, set = FACE_MARKED;
    for (uint32_t i = r->count; i; i--)
    {
        const uint32_t id = *face++;
        uint32_t rects = id >> VIEW_RECTS & 7;
        bool fromA = !rects, fromB = fromA;     // hidden from
        for (; rects; rects--)
        {
            const uint32_t rect = *face++;
            fromA = fromA || a.in(rect);
            fromB = fromB || b.in(rect);
        }
        const RoomQuad* q = (id & VIEW_TRIANGLE ? job.triangles : job.quads) + (id & VIEW_PLACE);
        uint8_t* flags = (uint8_t*)q + 1;
        if (fromA && fromB)
        {
            set |= FACE_UNSEEN;
            some++;
        }
        // read past the cache, as the other CPU may have written it; written through this CPU's
        *flags = uint8_t((*uncached(flags) & ~(FACE_UNSEEN | FACE_MARKED)) | set);
        set = 0;
    }
    r->some = uint16_t(some);
    r->marked = uint16_t(one << 8 | other);
}

// roomsJobsAsm, and with this walk's camera in one of the level's sectors for it and the last's in one too, the faces that
// show from neither marked. The frame before is still being drawn from the same copies, and as what can show
// from its own sector is never marked, it loses nothing by it: on the way from a sector to the next, a walk draws
// what either sees.
static VIEW_CODE void jobsMake(RoomsContext* ctx)
{
    roomsJobsAsm(ctx);
    const ViewFaces* v = *uncached(&gViewFaces);
    if (!v)
        return;
    v = uncached(v);
    const uint32_t now = viewSector(v, ctx->camera);
    const uint32_t last = *uncached(&gViewLast);
    *uncached(&gViewLast) = uint8_t(now);
    if (now == NO_VIEW || last == NO_VIEW)
        return;
    ViewRoom* rooms = (ViewRoom*)((uint8_t*)v + v->roomsAt);
    for (int32_t i = 0; i < ctx->jobCount; i++)
    {
        FaceRoom &job = ctx->jobs[i];
        for (uint32_t n = 0; n < v->rooms; n++)
        {
            ViewRoom &r = rooms[n];
            if (r.room != job.room)
                continue;
            const uint32_t id = ((const uint16_t*)((const uint8_t*)v + v->facesAt))[r.first];
            const RoomQuad* q = (id & VIEW_TRIANGLE ? job.triangles : job.quads) + (id & VIEW_PLACE);
            if (r.marked != (last << 8 | now) || !(uncached((const uint8_t*)q)[1] & FACE_MARKED)) {
                viewMark(v, &r, job, last, now);
            }
            if (r.some) {
                job.phase |= JOB_VIEWED;
            }
            break;
        }
    }
}
#else
#define jobsMake roomsJobsAsm
#endif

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
#ifdef WALK_CHECK
    walkCheck();
#else
    roomsSeenAsm(&gCtx);
#endif
    fadeAfter(set);
#ifndef RENDER_LAB
    underOnly(gUnderOnly[set]);
#endif
    streamStep(&gCtx);
    jobsMake(&gCtx);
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

// The test above says yes to a model and its shadow as one: a crocodile's nose in a pool's opening brought its
// shadow, metres off on the pool's bed, and VDP1's shadow lies over the floor on VDP2 that hides the bed. The
// shadow is asked for itself here. After all the other code (saturn.ld).
#define FACING_DOWN     0x84    // a portal's facing (roomsPortalsPrepare): its room lies under this one

extern "C" __attribute__((noinline, section(".itemsight")))
int32_t roomsModelSeen(const ItemRecord* item, const int16_t* frameA, const int16_t* frameB, CallRecord* call)
{
    if (!roomsItemSeen(item, frameA, frameB, call))
        return 0;
    const uint32_t room = item->room;
    CallRecord* next = call + 1;
    if (next->kind != CALL_SHADOW || next->index != call->index || next->args[0] == WALL)
        return 1;
    if (!gItemsTest || room == gCtx.cameraRoom || room >= MAX_LEVEL_ROOMS || gCtx.entryCount > ROOM_ENTRIES)
        return 1;
    // a floor in a room below this one is seen by other ways than this room's: kept
    const RoomLevel &level = gCtx.level[room];
    const uint8_t* portal = (const uint8_t*)gCtx.portals + level.first * 32;
    for (int32_t i = 0; i < level.portals; i++, portal += 32)
    {
        if (portal[2] == FACING_DOWN)
            return 1;
    }
    Box s;
    const uint32_t sc = gSines[uint16_t(item->item.angle[1]) >> 4];
    s.sin = int16_t(sc >> 16);
    s.cos = int16_t(sc);
    int32_t m[3];
    for (int32_t k = 0; k < 3; k += 2)
    {
        const int32_t lo = frameA[2 * k] < frameB[2 * k] ? frameA[2 * k] : frameB[2 * k];
        const int32_t hi = frameA[2 * k + 1] > frameB[2 * k + 1] ? frameA[2 * k + 1] : frameB[2 * k + 1];
        m[k] = (lo + hi) >> 1;
        s.h[k] = ((hi - lo + SEEN_MARGIN * 2) >> (BOX_SHIFT + 1)) + 2;
    }
    s.h[1] = (SEEN_MARGIN >> BOX_SHIFT) + 2;
    const int32_t c[3] = {
        item->item.pos[0] + ((m[0] * s.cos + m[2] * s.sin) >> 14) - gCtx.camera[0],
        next->args[0] - gCtx.camera[1],
        item->item.pos[2] + ((m[2] * s.cos - m[0] * s.sin) >> 14) - gCtx.camera[2],
    };
    for (int32_t k = 0; k < 3; k++)
    {
        if (c[k] >= BOX_FAR << BOX_SHIFT || c[k] <= -(BOX_FAR << BOX_SHIFT))
            return 1;
        s.c[k] = c[k] >> BOX_SHIFT;
    }
    if (!boxSeen(room, s))
        next->args[0] = WALL;
    return 1;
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
#ifdef PERF_SOAK
                (*uncached(&gRoomsMadeWay))++;
#endif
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
