// The inventory ring's items, each drawn in an order of all its faces worked out ahead (tools/ringorder.py): whole
// items lie in a bucket of their own, so nothing is sorted.
#ifndef RENDER_RING_H
#define RENDER_RING_H

#include <stdint.h>

#include "types.h"

namespace render {

struct PoseLit;

// The level's orders (tools/ringorder.py section) where the ring's frames read them, before the ring's meshes; none:
// frameRun draws the ring as any other meshes.
extern const uint8_t* gRingOrders;

// A ring's frame's draws to the meshes' list, in place of frameRun's own loop. lights: the matrices' (PoseItem.matrix),
// whose pad is the place of the item's order in gRingOrders, 0: none.
void ringDraws(const DrawList &list, const PoseLit* lights, const uint8_t* sets, uint32_t &wait);

}

#endif
