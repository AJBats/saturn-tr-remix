// The inventory ring's items, each face in the order a depth test would show them, as near as whole faces can: any two
// of an item's faces that overlap on the screen are compared where they do.
#ifndef RENDER_RINGSORT_H
#define RENDER_RINGSORT_H

#include <stdint.h>

#include "types.h"

namespace render {

#define RING_FACES      80      // an item's most facing the camera (the compass: 66)
#define RING_OVERLAPS   384     // ... and pairs of them that overlap (the compass: 284)
#define RING_NAMES      256     // an item's faces in all (the compass: 130)
#define RING_UNSEEN     0xFF
#define RING_KEPT       12      // the items whose order is kept from frame to frame

// A face as it is drawn.
struct RingFace
{
    Vertex v[4];                // its corners A B C D; D = C for a triangle
    uint16_t material, flags;   // FaceQuad's, or FaceTriangle's
    uint8_t count;              // its corners: 3 or 4
    uint8_t mode;               // MESH_*
    uint8_t nearer;             // sorted this much nearer than it lies
    uint8_t name;               // its number in the item, seen or not
};

// ... as it is sorted: what is read again and again, in few cache lines.
struct RingPoint
{
    int16_t x, y;
};

struct RingPlane
{
    RingPoint p[4];
    uint16_t w[4];              // RING_DEPTH / z at each corner
    uint16_t near, far;         // ... the most of them and the least
    int32_t depth;              // its mean z, times 4
    int32_t wx, wy;             // w's change a pixel, << RING_SLOPE
    uint8_t count;
    bool sloped;                // ... worked out
};

struct RingBox
{
    int16_t x0, x1, y0, y1;
};

struct RingOverlap
{
    uint16_t next;              // the next of the same face on top + 1, 0 none
    uint16_t cost;              // of the wrong one on top, in pixels: where their boxes meet; what is drawn once faces go round
    uint16_t under;
};

// An item's order when it was last sorted, by its faces' names: right while its corners are where they were, and all but
// right a few degrees on.
struct RingKept
{
    uint32_t item;              // whose
    uint32_t key;               // of its faces' corners then
    uint16_t bucket;
    uint16_t count;
    uint8_t order[RING_FACES];
};

struct RingSort
{
    RingBox boxes[RING_FACES];
    RingPlane planes[RING_FACES];
    RingOverlap overlaps[RING_OVERLAPS];
    int32_t covered[RING_FACES];    // how much of each lies under faces not placed yet
    uint16_t first[RING_FACES];     // each face's first overlap on top of another + 1
    uint8_t left[RING_FACES];       // the faces not placed yet, by their depth
    uint8_t state[RING_FACES];      // RingState
    RingFace faces[RING_FACES];
    uint8_t ranks[RING_FACES];      // each one's place in the item's last order, or RING_UNSEEN
    uint8_t seen[RING_NAMES];       // each name's place in faces, or RING_UNSEEN
    RingKept kept[RING_KEPT];
    uint32_t start;                 // ticks() as the ring's draws began
    uint32_t turn;                  // the first item round the back that may be sorted next
    bool fronted, backed;           // an item in front, one round the back sorted this frame
    uint32_t frame;                 // counts the ring's, from anything
};

// The order of sort.faces[0 .. count - 1], the nearest first; the item's middle depth, times 4. Once the time is up, faces
// of the item's last order keep their places in it (sort.ranks).
int32_t ringSort(RingSort &sort, int32_t count, uint8_t* order);

struct DrawList;

// The level's ring leaves room for the sort (render.cpp ringLevel); without it frameRun draws the ring as any other meshes.
extern bool gRingSorts;

// A ring's frame's draws to the meshes' list, in place of frameRun's own loop.
void ringDraws(const DrawList &list, const uint8_t* sets, uint32_t &wait);

}

#endif
