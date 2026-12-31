// The inventory ring's frames' draws (ringsort.h). Placed after the code other frames run, which
// it doesn't move (saturn.ld .blockdraw).

#include "ringsort.h"

#include "draws.h"
#include "faces.h"
#include "frame.h"
#include "platform.h"
#include "vertices.h"

namespace render {

#define RING_CODE       __attribute__((section(".blockdraw"), noinline))
#define RING_BATCH      32      // draws whose vertices are asked for at once
#define RING_BEHIND     3       // no item's bucket is nearer: the pages' text and panels go there (openlara/inventory.h)
#define RING_FRONT      36      // the item in front lies in this bucket or a nearer one, and is sorted every frame
#define RING_CYCLES_FRONT   450000  // into the ring's draws (16 ms) nothing more is sorted: the frame has two fields for all
#define RING_CYCLES_BACK    250000  // ... nor from here (9 ms) an item round the back, while the one in front is to come
#define RING_ITEM       0x52494E47      // ^ its first mesh: whose order is kept, and no other data
#define RING_ON_TOP     (MESH_ON_TOP_BUCKETS << OT_SHIFT)
#define FACE_ON_TOP     (1u << 28)      // render.cpp's
#define CLIP_EDGES      0x1E    // facesmesh.s's

bool gRingSorts;

// An item's faces so far: those seen, those in all, and what tells them from another frame's.
struct RingItem
{
    int32_t count, names;
    uint32_t key, item;
};

// The faces of set the camera sees, after the item's others; false: no room for them.
RING_CODE static bool ringFaces(RingSort &sort, RingItem &item, const FaceSet* set, const Vertex* vertices, uint32_t mode,
                                int32_t nearer)
{
    const uint8_t* const from = (const uint8_t*)vertices;
    const FaceQuad* const quads = faceQuads(set);
    const FaceTriangle* const triangles = faceTriangles(set);
    const int32_t faces = set->quads + set->triangles, cards = set->quads - set->cards;
    RingFace* f = sort.faces + item.count;
    uint32_t key = item.key;
    if (item.names + faces > RING_NAMES)
        return false;
    uint8_t* seen = sort.seen + item.names;
    item.names += faces;
    for (int32_t i = 0; i < faces; i++, seen++)
    {
        *seen = RING_UNSEEN;
        const int32_t t = i - set->quads;
        const uint16_t* const corners = t < 0 ? quads[i].corners : triangles[t].corners;
        const Vertex &a = *(const Vertex*)(from + corners[0]);
        const Vertex &b = *(const Vertex*)(from + corners[1]);
        const Vertex &c = *(const Vertex*)(from + corners[2]);
        const int16_t ax = a.x, ay = a.y;
        if (int16_t(b.x - ax) * int16_t(c.y - ay) <= int16_t(c.x - ax) * int16_t(b.y - ay) && (i < cards || t >= 0))
            continue;
        const Vertex &d = t < 0 ? *(const Vertex*)(from + corners[3]) : c;
        if (a.clip & b.clip & c.clip & d.clip & CLIP_EDGES)
            continue;
        if (f == sort.faces + RING_FACES)
            return false;
        const Vertex* const v[4] = { &a, &b, &c, &d };
        for (int32_t k = 0; k < 4; k++)
        {
            typedef uint32_t __attribute__((may_alias)) Longword;
            const Longword* const in = (const Longword*)v[k];
            Longword* const out = (Longword*)(f->v + k);
            const uint32_t xy = in[0], zg = in[1];
            out[0] = xy;
            out[1] = zg;
            key = (key << 1 | key >> 31) + xy;
            key = (key << 1 | key >> 31) + zg;
        }
        f->material = t < 0 ? quads[i].material : triangles[t].material;
        f->flags = t < 0 ? 0 : triangles[t].flags;
        f->count = t < 0 ? 4 : 3;
        f->mode = mode;
        f->nearer = nearer;
        f->name = seen - sort.seen;
        *seen = f - sort.faces;
        f++;
    }
    item.count = f - sort.faces;
    item.key = key;
    return true;
}

// Faces by their names in the order given, all in the bucket the list's heads are moved to: runs of quads then triangles, as a mesh has
// them, of corners at depth 0.
#define RING_RUN        16
RING_CODE static void ringRuns(RingSort &sort, int32_t count, const uint8_t* names)
{
    struct
    {
        FaceSet set;
        FaceQuad faces[RING_RUN];       // a triangle's its longwords too
    } __attribute__((aligned(4))) run;
    CommandList &list = gMeshList;
    for (int32_t i = 0; i < count;)
    {
        const uint32_t mode = sort.faces[sort.seen[names[i]]].mode;
        int32_t quads = 0, n = 0;
        for (; i < count && n < RING_RUN; i++, n++)
        {
            RingFace &f = sort.faces[sort.seen[names[i]]];
            const bool quad = f.count == 4;
            if (f.mode != mode || (quad && quads < n))
                break;
            quads += quad;
            FaceQuad &q = run.faces[n];
            uint32_t at = uint32_t((uint8_t*)f.v - (uint8_t*)sort.faces);
            for (int32_t k = 0; k < 4; k++, at += sizeof(Vertex))
            {
#ifndef DEPTH_STUDY
                f.v[k].z = 0;
#endif
                q.corners[k] = at;
            }
            if (!quad) {
                q.corners[3] = f.flags;
            }
            q.material = f.material;
            q.half = 0;
        }
        run.set = { uint16_t(quads), uint16_t(n - quads), 0, 0 };
        facesMeshAsm(&run.set, sort.faces[0].v, mode, &list);
    }
}

#ifdef DEPTH_STUDY
// ... a face at a time, the corners' own depths kept for the tools (faces.h gDepthStudy).
RING_CODE static void ringStudy(RingSort &sort, int32_t count, const uint8_t* names)
{
    for (int32_t i = 0; i < count; i++)
    {
        RingFace &f = sort.faces[sort.seen[names[i]]];
        const uint32_t* const cmd = gMeshList.cmd;
        int16_t z[4];
        for (int32_t k = 0; k < 4; k++)
        {
            z[k] = f.v[k].z;
            f.v[k].z = 0;
        }
        ringRuns(sort, 1, names + i);
        if (gMeshList.cmd == cmd)
            continue;
        int16_t* const study = (int16_t*)(gMeshList.study + (uintptr_t(cmd) >> 1));
        const uint32_t a = uint32_t(f.v[0].x) << 16 | uint16_t(f.v[0].y);
        const int32_t swap = f.count == 4 && cmd[3] != a ? 1 : 0;       // made as B A D C (facesmesh.s MIRROR)
        for (int32_t k = 0; k < 4; k++) {
            study[2 * k] = z[k ^ swap];
        }
    }
}
#endif

// The order an item had a few frames ago, for its faces now: those no longer seen left out, those newly seen (all but edge
// on) by their depth. Returns the item's middle depth, times 4.
RING_CODE static int32_t ringAgain(RingSort &sort, int32_t count, RingKept &kept)
{
    int32_t* const depths = sort.covered;       // the sort's, which isn't run
    int32_t near = 0x7FFFFFFF, far = 0, n = 0;
    for (int32_t i = 0; i < count; i++)
    {
        const RingFace &f = sort.faces[i];
        const int32_t depth = f.v[0].z + f.v[1].z + f.v[2].z + f.v[3].z;
        near = depth < near ? depth : near;
        far = depth > far ? depth : far;
        depths[i] = depth;
        sort.left[i] = 0;
    }
    for (int32_t i = 0; i < kept.count; i++)
    {
        const uint32_t face = sort.seen[kept.order[i]];
        if (face < uint32_t(count) && !sort.left[face])
        {
            sort.left[face] = 1;
            kept.order[n++] = kept.order[i];
        }
    }
    for (int32_t i = 0; i < count; i++)
    {
        if (sort.left[i])
            continue;
        int32_t at = 0;
        while (at < n && depths[sort.seen[kept.order[at]]] <= depths[i]) {
            at++;
        }
        for (int32_t k = n++; k > at; k--) {
            kept.order[k] = kept.order[k - 1];
        }
        kept.order[at] = sort.faces[i].name;
    }
    kept.count = n;
    return (near + far) >> 1;
}

RING_CODE static void ringItem(RingSort &sort, RingItem &item, uint32_t number)
{
    const int32_t count = item.count;
    if (!count)
    {
        item.names = 0;
        return;
    }
    RingKept &kept = sort.kept[number < RING_KEPT ? number : RING_KEPT - 1];
    if (kept.item != item.item)
    {
        kept.item = item.item;
        kept.key = ~item.key;
        kept.bucket = 0;
        kept.count = 0;         // no order yet: by the faces' depths, if there isn't the time
    }
    if (kept.key != item.key)
    {
        // as the ring turns there isn't the time to sort every item each frame: those round its back take turns, one a frame
        const bool back = kept.bucket > RING_FRONT;
        const uint32_t spent = ticksCycles(sort.start, ticks());
        int32_t depth;
        if (spent > (back && !sort.fronted ? RING_CYCLES_BACK : RING_CYCLES_FRONT) ||
            (back && (sort.backed || number < sort.turn)))
        {
            depth = ringAgain(sort, count, kept);
        }
        else
        {
            if (back)
            {
                sort.backed = true;
                sort.turn = number + 1;
            }
            else {
                sort.fronted = true;
            }
            for (int32_t i = 0; i < count; i++) {
                sort.ranks[i] = RING_UNSEEN;
            }
            for (int32_t i = 0; i < kept.count; i++)
            {
                const uint32_t face = sort.seen[kept.order[i]];
                if (face < uint32_t(count)) {
                    sort.ranks[face] = i;
                }
            }
            depth = ringSort(sort, count, kept.order);
            for (int32_t i = 0; i < count; i++) {
                kept.order[i] = sort.faces[kept.order[i]].name;
            }
            kept.count = count;
            kept.key = item.key;
        }
        // by its middle's distance, as every face's bucket
        int32_t left = 0x7FFF, right = -0x8000;
        for (int32_t i = 0; i < count; i++)
        {
            const int32_t x = sort.faces[i].v[0].x;
            left = x < left ? x : left;
            right = x > right ? x : right;
        }
        const int32_t bucket = facesFanPoint((left + right) >> 1, depth >> (2 + OT_SHIFT));
        kept.bucket = bucket < RING_BEHIND ? RING_BEHIND : bucket > OT_SIZE - 2 ? OT_SIZE - 2 : bucket;
    }
    // the nearest made first: a bucket's chain draws the last made first
#ifdef STEPWISE
    stepMark(1, gMeshList, STEP_DRAW | DRAW_MESH << 16 | (item.item ^ RING_ITEM));     // the item's first mesh for all
#endif
    CommandList &list = gMeshList;
    list.heads += kept.bucket;
    list.tails += kept.bucket;
#ifdef DEPTH_STUDY
    const uint32_t study = ticks();
    ringStudy(sort, count, kept.order);
    sort.start += ticks() - study;      // no part of the game's own time
#else
    ringRuns(sort, count, kept.order);
#endif
    list.heads -= kept.bucket;
    list.tails -= kept.bucket;
    item.count = item.names = 0;
    item.key = 0;
}

RING_CODE void ringDraws(const DrawList &list, const uint8_t* sets, uint32_t &wait)
{
    uint32_t bytes;
    uint8_t* const room = (uint8_t*)verticesRoomsRoom(bytes);
    RingSort &sort = *(RingSort*)(room + bytes - sizeof(RingSort));     // past the ring's meshes (render.cpp ringLevel)
    const Vertex* made[RING_BATCH];
    RingItem now = { 0, 0, 0, 0 };
    sort.frame++;
    sort.start = ticks();
    sort.fronted = sort.backed = false;
    uint32_t item = 0;          // the next to begin
    for (uint32_t i = 0; i < list.drawCount; i++)
    {
        if (!(i % RING_BATCH)) {
            verticesDraws(i, i + RING_BATCH < list.drawCount ? i + RING_BATCH : list.drawCount, made, wait);
        }
        while (item < list.itemCount && list.items[item].firstDraw <= i)
        {
            ringItem(sort, now, item);
            item++;
        }
        const DrawScene &d = list.draws[i];
        if (d.type == DRAW_COPY)
        {
#ifdef STEPWISE
            stepMark(1, gMeshList, STEP_DRAW | d.type << 16 | d.mesh);
#endif
            for (int32_t f = d.first, end = d.first + d.count; f < end; f++) {
                facesOtherFan(list.faces + f, list.vertices + 2 * f, d.bucket, &gMeshList);
            }
            continue;
        }
        const Vertex* const vertices = made[i % RING_BATCH];
        if (!vertices || d.type != DRAW_MESH)
            continue;
        const FaceSet* const set = (const FaceSet*)(sets + ((const uint32_t*)sets)[d.mesh]);
        const uint32_t mode = verticesInsideOf(i) ? MESH_INSIDE : 0;
        const bool onTop = d.flags & FACE_ON_TOP;
        if (!now.names) {
            now.item = RING_ITEM ^ d.mesh;
        }
        bool room = false;
        if (!(set->back & FACE_NEAR_CUT))
        {
            const Vertex* const from = (const Vertex*)((const uint8_t*)vertices - set->back);
            if (set->cards) {
                facesMeshCardsAsm(set, const_cast<Vertex*>(from), mode, gSplit.divTable, verticesCardShade(i));
            }
            room = ringFaces(sort, now, set, from, mode, onTop ? RING_ON_TOP : 0);
        }
        if (!room) {
            frameMesh(i, set, vertices, mode | (onTop ? MESH_ON_TOP : 0), 0);   // in the faces' own buckets
        }
    }
    ringItem(sort, now, item);
    if (!sort.backed) {
        sort.turn = 0;      // round again
    }
}

}
