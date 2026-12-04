// The rooms' vertices and faces kept in high work RAM only while a view wants them: copied from the level's
// file (low work RAM, where they stay) into one block when a walk first lists their room, the nearest rooms
// first and so many bytes a walk; kept a while after the last walk that listed them; never more than the
// block holds. A listed room whose copy isn't there is dropped from the walk (not drawn, its window a fill)
// until it is. The DSP reads vertices from high work RAM only, and the CPUs read faces from there much
// faster.
//
// A walk runs while the frame before is still drawn from its rooms (frame.h frameNextWork), so the rooms the
// last walk drew from are never moved or let go by this one.
#ifndef RENDER_ROOMSTREAM_H
#define RENDER_ROOMSTREAM_H

#include <stdint.h>

#include "rooms.h"
#include "types.h"

namespace render {

// A room's geometry where the level holds it, and the rest of its box (RoomLevel has its x, z and top).
struct StreamSource
{
    const void* points;
    const void* quads;
    const void* triangles;
    uint16_t pointCount, quadCount, triangleCount;
    int16_t yBottom;
    uint8_t xSectors, zSectors;
    bool pair;              // a flip map swaps it for another
};
typedef void (*StreamSourceOf)(uint32_t room, StreamSource &source);

// The block (bytes of it, a multiple of 16; 0: every room drawn from where geometry says, as without this),
// the level's geometry table, whose addresses follow the copies, and its rooms.
void streamInit(uint8_t* block, uint32_t bytes, RoomGeometry* geometry, uint32_t rooms, StreamSourceOf source);

// The sources changed (a flip map, after the geometry table was made again): the copies of rooms with a
// pair are let go. At a frame's top only, the frame before drawn.
void streamChanged();

// After the walk has listed its rooms (roomsSeenAsm), before their jobs.
void streamStep(RoomsContext* ctx);

// Bytes copied a walk, walks a room is kept after the last that listed it.
extern int32_t gStreamStep, gStreamKeep;

#if defined(HW_LOG) || defined(TICK_REPLAY)
struct StreamStats
{
    uint32_t held, most;        // bytes in the block now, the most
    uint32_t copied;            // bytes, in all
    uint32_t waits;             // walks with a room waiting for its copy
    uint32_t over;              // walks with a room left out for the block's size
    uint32_t gaps;              // rooms let go to make a gap long enough, the bytes being free
};
extern StreamStats gStreamStats;
#endif

}

#endif
