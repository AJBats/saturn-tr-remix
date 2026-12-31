// The inventory ring's frames' draws (ring.h). Placed after the code other frames run, which it doesn't move
// (saturn.ld .lowcode, in low work RAM).

#include "ring.h"

#include "draws.h"
#include "faces.h"
#include "frame.h"
#include "platform.h"
#include "pose.h"
#include "vertices.h"

namespace render {

#define RING_CODE       __attribute__((section(".lowcode"), noinline, optimize("Os")))
#define RING_BATCH      32      // draws whose vertices are asked for at once
#define RING_BEHIND     3       // no item's bucket is nearer: the pages' text and panels go there (openlara/inventory.h)
#define RING_PARTS      8       // an item's meshes at most (tools/ringorder.py)
#define RING_MESH       0x80    // in an order: a mesh's number or'ed, the faces after it are its
#define RING_END        0xFF
#define RING_RUN        24
#define FACE_ON_TOP     (1u << 28)      // render.cpp's

const uint8_t* gRingOrders;

struct RingPart
{
    const FaceSet* set;         // none: not drawn this frame
    Vertex* vertices;
    uint32_t mode;
#ifdef DEPTH_STUDY
    int16_t z[256];             // the corners' own depths, for the tools (faces.h gDepthStudy)
#endif
};

struct RingItem
{
    const uint8_t* order;       // none: its faces go in their own buckets
    uint32_t shown, hidden;     // its meshes still to come, a bit each: the model's own draws, then what is drawn
                                // apart after them (the compass's needle)
    int32_t left, right, near, far;
    RingPart parts[RING_PARTS];
};

#ifdef DEPTH_STUDY
static RingItem gItem;          // too big for the stack

RING_CODE static void ringStudy(const RingPart &part, const uint16_t* corners, bool quad, const uint32_t* cmd)
{
    if (gMeshList.cmd == cmd)
        return;
    int16_t* const study = (int16_t*)(gMeshList.study + (uintptr_t(cmd) >> 1));
    const Vertex &a = *(const Vertex*)((const uint8_t*)part.vertices + corners[0]);
    const int32_t swap = quad && cmd[3] != (uint32_t(a.x) << 16 | uint16_t(a.y)) ? 1 : 0;   // made as B A D C
    for (int32_t k = 0; k < 4; k++)
    {
        const int32_t c = k ^ swap;
        study[2 * k] = part.z[corners[!quad && c == 3 ? 2 : c] / sizeof(Vertex)];
    }
}
#endif

// An item whose meshes are all there: its faces in its order, the nearest made first (a bucket's chain draws the last
// made first), all in the bucket of the item's middle: their corners' depths are 0, and the list's heads moved.
RING_CODE static void ringItem(const RingItem &item)
{
    struct
    {
        FaceSet set;
        FaceQuad faces[RING_RUN];       // or triangles, as long
    } __attribute__((aligned(4))) run;
    if (!item.order)
        return;
    int32_t bucket = facesFanPoint((item.left + item.right) >> 1, (item.near + item.far) >> (1 + OT_SHIFT));
    bucket = bucket < RING_BEHIND ? RING_BEHIND : bucket > OT_SIZE - 2 ? OT_SIZE - 2 : bucket;
    CommandList &list = gMeshList;
    list.heads += bucket;
    list.tails += bucket;
    for (const uint8_t* at = item.order; *at != RING_END;)
    {
        const RingPart &part = item.parts[*at++ & (RING_PARTS - 1)];
        while (*at < RING_MESH)
        {
            if (!part.set)
            {
                at++;
                continue;
            }
            // a run as a mesh has them, quads then triangles
            int32_t quads = 0, n = 0;
#ifdef DEPTH_STUDY
            const uint32_t* const cmd = list.cmd;
            for (; n < 1; n++)
#else
            for (; n < RING_RUN && *at < RING_MESH; n++)
#endif
            {
                const bool quad = *at < part.set->quads;
                if (quad && quads < n)
                    break;
                quads += quad;
                run.faces[n] = faceQuads(part.set)[*at++];
            }
            run.set = { uint16_t(quads), uint16_t(n - quads), 0, 0 };
            facesMeshAsm(&run.set, part.vertices, part.mode, &list);
#ifdef DEPTH_STUDY
            ringStudy(part, run.faces[0].corners, quads, cmd);
#endif
        }
    }
    list.heads -= bucket;
    list.tails -= bucket;
}

RING_CODE void ringDraws(const DrawList &list, const PoseLit* lights, const uint8_t* sets, uint32_t &wait)
{
    const Vertex* made[RING_BATCH];
#ifndef DEPTH_STUDY
    RingItem gItem;
#endif
    RingItem &now = gItem;
    now.order = nullptr;
    uint32_t item = 0;          // the next to begin
    for (uint32_t i = 0; i < list.drawCount; i++)
    {
        if (!(i % RING_BATCH)) {
            verticesDraws(i, i + RING_BATCH < list.drawCount ? i + RING_BATCH : list.drawCount, made, wait);
        }
        while (item < list.itemCount && list.items[item].firstDraw <= i)
        {
            ringItem(now);
            const PoseItem &p = list.items[item++];
            const int32_t order = p.matrix ? lights[p.matrix - 1].pad : 0;
            now.order = order ? gRingOrders + order : nullptr;
            const uint32_t all = (1u << p.count) - 1;
            now.shown = p.visibleMask & all;
            now.hidden = ~p.visibleMask & all;
            now.left = now.near = 0x7FFF;
            now.right = now.far = -0x8000;
            for (int32_t k = 0; k < RING_PARTS; k++) {
                now.parts[k].set = nullptr;
            }
        }
        const DrawScene &d = list.draws[i];
#ifdef STEPWISE
        stepMark(1, gMeshList, STEP_DRAW | d.type << 16 | d.mesh);
#endif
        if (d.type == DRAW_COPY)
        {
            for (int32_t f = d.first, end = d.first + d.count; f < end; f++) {
                facesOtherFan(list.faces + f, list.vertices + 2 * f, d.bucket, &gMeshList);
            }
            continue;
        }
        uint32_t &left = now.shown ? now.shown : now.hidden;
        const uint32_t bit = left & -left;
        left -= bit;
        Vertex* const vertices = const_cast<Vertex*>(made[i % RING_BATCH]);
        if (!vertices || d.type != DRAW_MESH)
            continue;
        const FaceSet* const set = (const FaceSet*)(sets + ((const uint32_t*)sets)[d.mesh]);
        const uint32_t mode = verticesInsideOf(i) ? MESH_INSIDE : 0;
        if (!now.order || !bit)
        {
            frameMesh(i, set, vertices, mode | (d.flags & FACE_ON_TOP ? MESH_ON_TOP : 0), 0);
            continue;
        }
        RingPart* part = now.parts;
        for (uint32_t b = bit; b >>= 1;) {
            part++;
        }
        part->set = set;
        part->vertices = vertices;
        part->mode = mode;
        for (int32_t k = 0, count = verticesCountOf(i); k < count; k++)
        {
            Vertex &v = vertices[k];
            const int32_t x = v.x, z = v.z;
            now.left = x < now.left ? x : now.left;
            now.right = x > now.right ? x : now.right;
            now.near = z < now.near ? z : now.near;
            now.far = z > now.far ? z : now.far;
            v.z = 0;
#ifdef DEPTH_STUDY
            part->z[k] = z;
#endif
        }
    }
    ringItem(now);
}

}
