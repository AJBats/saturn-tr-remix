// The rooms' geometry in high work RAM while a view wants it (roomstream.h).

#include "roomstream.h"
#ifdef PERF_SOAK
#include "platform.h"
#endif

#include <string.h>

namespace render {

#ifdef PERF_SOAK
uint32_t gRoomsUncopied;
#endif

#define UNIT        16          // the block is counted in these bytes
#define NOWHERE     0xFFFF

// A room: where its copy lies and how long, the last walk that listed it, whether the last walk drew
// from it, and what streamChanged read of its source.
struct StreamRoom
{
    uint16_t at;                // in units; NOWHERE: no copy
    uint16_t units;             // its geometry's length
    uint16_t seen;
    int16_t yBottom;
    uint8_t xSectors, zSectors;
    uint8_t drawn;
    uint8_t pair;
};

#ifndef ROOM_STREAM_STEP
#define ROOM_STREAM_STEP 4096
#define ROOM_STREAM_KEEP 30
#endif
int32_t gStreamStep = ROOM_STREAM_STEP;
int32_t gStreamKeep = ROOM_STREAM_KEEP;
#if defined(HW_LOG) || defined(TICK_REPLAY)
StreamStats gStreamStats;
#endif

static uint8_t* gBlock;
static uint32_t gBlockUnits;
static RoomGeometry* gGeometry;
static uint32_t gRoomCount;
static StreamSourceOf gSource;
static StreamRoom gRooms[MAX_LEVEL_ROOMS];
static uint8_t gByAt[MAX_LEVEL_ROOMS];      // the rooms with copies, in the block's order
static int32_t gHeld;
static uint32_t gUsed;                      // units
static uint16_t gWalk;
static int32_t gLeft;                       // bytes a waiting room has saved up

static void addresses(uint32_t room, const StreamSource &s)
{
    uint8_t* p = gBlock + gRooms[room].at * UNIT;
    RoomGeometry &g = gGeometry[room];
    g.points = uint32_t(p);
    g.quads = uint32_t(p) + s.pointCount * sizeof(RoomVertex);
    g.triangles = g.quads + s.quadCount * sizeof(RoomQuad);
}

static void letGo(uint32_t room)
{
    int32_t k = 0;
    while (gByAt[k] != room) {
        k++;
    }
    gHeld--;
    memmove(gByAt + k, gByAt + k + 1, gHeld - k);
    gUsed -= gRooms[room].units;
    gRooms[room].at = NOWHERE;
    gRooms[room].drawn = 0;
}

void streamInit(uint8_t* block, uint32_t bytes, RoomGeometry* geometry, uint32_t rooms, StreamSourceOf source)
{
    gBlock = bytes ? block : nullptr;
    gBlockUnits = bytes / UNIT;
    gGeometry = geometry;
    gRoomCount = rooms < MAX_LEVEL_ROOMS ? rooms : MAX_LEVEL_ROOMS;
    gSource = source;
    gHeld = 0;
    gUsed = 0;
    gLeft = 0;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        gRooms[i].at = NOWHERE;
        gRooms[i].drawn = 0;
    }
#if defined(HW_LOG) || defined(TICK_REPLAY)
    memset(&gStreamStats, 0, sizeof(gStreamStats));
#endif
    streamChanged();
}

void streamChanged()
{
    if (!gBlock)
        return;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        StreamRoom &r = gRooms[i];
        StreamSource s;
        gSource(i, s);
        if (r.at != NOWHERE)
        {
            if (r.pair || s.pair) {
                letGo(i);
            } else {
                addresses(i, s);
            }
        }
        r.units = (s.pointCount * sizeof(RoomVertex) + (s.quadCount + s.triangleCount) * sizeof(RoomQuad) + UNIT - 1) / UNIT;
        r.yBottom = s.yBottom;
        r.xSectors = s.xSectors;
        r.zSectors = s.zSectors;
        r.pair = s.pair;
    }
}

// The first gap of units in the block, the room put in the order there; NOWHERE: none long enough.
static uint32_t fit(uint32_t room, uint32_t units)
{
    uint32_t from = 0;
    int32_t k = 0;
    for (; k < gHeld; k++)
    {
        const StreamRoom &h = gRooms[gByAt[k]];
        if (h.at - from >= units)
            break;
        from = h.at + h.units;
    }
    if (k == gHeld && gBlockUnits - from < units)
        return NOWHERE;
    memmove(gByAt + k + 1, gByAt + k, gHeld - k);
    gByAt[k] = room;
    gHeld++;
    gUsed += units;
    return from;
}

// A walk's wanted room: its place in the walk's order (nearest first).
struct Wanted
{
    uint16_t room;
    uint16_t pad;
    uint32_t distance;
};

#define LISTED  1       // by this walk
#define TARGET  2       // ... and among the nearest that fit the block together

// A place for room made in the block: copies let go until it fits, those no walk lists now first (the one
// listed longest ago), then this walk's farthest that aren't among the nearest; never one the last walk
// drew from. NOWHERE: none to be had.
static uint32_t place(uint32_t room, const uint8_t* state, const Wanted* wanted, int32_t count)
{
    uint32_t units = gRooms[room].units;
    while (1)
    {
        if (gUsed + units <= gBlockUnits)
        {
            uint32_t at = fit(room, units);
            if (at != NOWHERE)
                return at;
#if defined(HW_LOG) || defined(TICK_REPLAY)
            gStreamStats.gaps++;
#endif
        }
        int32_t victim = -1;
        uint32_t oldest = 0;
        for (int32_t k = 0; k < gHeld; k++)
        {
            uint32_t r = gByAt[k];
            if (gRooms[r].drawn || state[r])
                continue;
            uint32_t age = uint16_t(gWalk - gRooms[r].seen);
            if (victim < 0 || age > oldest)
            {
                victim = r;
                oldest = age;
            }
        }
        for (int32_t k = count - 1; victim < 0 && k >= 0; k--)
        {
            uint32_t r = wanted[k].room;
            if (state[r] == LISTED && gRooms[r].at != NOWHERE && !gRooms[r].drawn) {
                victim = r;
            }
        }
        if (victim < 0)
            return NOWHERE;
        letGo(victim);
    }
}

void streamStep(RoomsContext* ctx)
{
    if (!gBlock)
        return;
    gWalk++;
    const RoomLevel* level = ctx->level;
    RoomSeen* seen = ctx->seen;
    const int32_t listed = ctx->listed < ROOMS_LISTED ? ctx->listed : ROOMS_LISTED;

    // the rooms the walk wants geometry of, each once, nearest the camera first (by their boxes, in 256
    // world units)
    static Wanted wanted[ROOMS_LISTED];
    uint8_t state[MAX_LEVEL_ROOMS];
    memset(state, 0, gRoomCount);
    int32_t count = 0;
    const int32_t cx = ctx->camera[0] >> 8, cy = ctx->camera[1] >> 8, cz = ctx->camera[2] >> 8;
    for (int32_t i = 0; i < listed; i++)
    {
        uint32_t room = seen[i].room;
        if (seen[i].dropped || !level[room].vertices || state[room])
            continue;
        state[room] = LISTED;
        StreamRoom &r = gRooms[room];
        r.seen = gWalk;
        int32_t x0 = level[room].x, z0 = level[room].z;
        int32_t y0 = level[room].yTop >> 8, y1 = r.yBottom >> 8;
        int32_t dx = cx < x0 ? x0 - cx : cx - (x0 + r.xSectors * 4);
        int32_t dy = cy < y0 ? y0 - cy : cy - y1;
        int32_t dz = cz < z0 ? z0 - cz : cz - (z0 + r.zSectors * 4);
        dx = dx > 0 ? dx : 0;
        dy = dy > 0 ? dy : 0;
        dz = dz > 0 ? dz : 0;
        uint32_t distance = room == ctx->cameraRoom ? 0 : uint32_t(dx * dx + dy * dy + dz * dz) + 1;
        int32_t k = count++;
        for (; k > 0 && wanted[k - 1].distance > distance; k--) {
            wanted[k] = wanted[k - 1];
        }
        wanted[k].room = room;
        wanted[k].distance = distance;
    }

    // the nearest that fit the block together
    int32_t target = 0;
    uint32_t total = 0;
    for (; target < count; target++)
    {
        total += gRooms[wanted[target].room].units;
        if (total > gBlockUnits)
            break;
        state[wanted[target].room] = TARGET;
    }

    // their copies made, as far as the walk's bytes go: all of them for a block with nothing in it (a
    // level's first walk, behind its loading screen)
    gLeft = gHeld ? gLeft + gStreamStep : 0x7FFFFFFF;
    bool waiting = false;
    for (int32_t k = 0; k < target; k++)
    {
        uint32_t room = wanted[k].room;
        StreamRoom &r = gRooms[room];
        if (r.at != NOWHERE)
            continue;
        int32_t bytes = r.units * UNIT;
        uint32_t at = bytes <= gLeft ? place(room, state, wanted, count) : NOWHERE;
        if (at == NOWHERE)
        {
            waiting = true;
            break;
        }
        r.at = at;
        StreamSource s;
        gSource(room, s);
        uint8_t* p = gBlock + at * UNIT;
        uint32_t points = s.pointCount * sizeof(RoomVertex), quads = s.quadCount * sizeof(RoomQuad);
        memcpy(p, s.points, points);
        memcpy(p + points, s.quads, quads);
        memcpy(p + points + quads, s.triangles, s.triangleCount * sizeof(RoomQuad));
        addresses(room, s);
        gLeft -= bytes;
#if defined(HW_LOG) || defined(TICK_REPLAY)
        gStreamStats.copied += bytes;
#endif
    }
    if (!waiting) {
        gLeft = 0;
    }

    // kept long enough: let go. And what this walk draws from, for the next
    const uint32_t keep = gStreamKeep > 1 ? gStreamKeep : 1;
    for (int32_t k = gHeld - 1; k >= 0; k--)
    {
        uint32_t room = gByAt[k];
        if (uint16_t(gWalk - gRooms[room].seen) > keep) {
            letGo(room);
        } else {
            gRooms[room].drawn = state[room] != 0;
        }
    }

    // the rooms without a copy leave the walk: nothing of them, their windows fills
    for (int32_t i = 0; i < listed; i++)
    {
        RoomSeen &s = seen[i];
        if (s.dropped || !level[s.room].vertices || gRooms[s.room].at != NOWHERE)
            continue;
        s.dropped = 1;
#ifdef PERF_SOAK
        (*uncached(&gRoomsUncopied))++;
#endif
        if (ctx->voids < ROOM_FILLS)
        {
            for (int32_t k = 0; k < 4; k++) {
                ctx->fills[ctx->voids][k] = s.window[k];
            }
        }
        ctx->voids++;
    }

#if defined(HW_LOG) || defined(TICK_REPLAY)
    gStreamStats.held = gUsed * UNIT;
    gStreamStats.most = gStreamStats.held > gStreamStats.most ? gStreamStats.held : gStreamStats.most;
    gStreamStats.waits += waiting;
    gStreamStats.over += target < count;
#endif
}

}
