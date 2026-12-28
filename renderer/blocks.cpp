// A push block's faces (faces.h facesMeshBlock). Compiled for size, as only a frame with a block in view runs it
// (Makefile O2_SRC).

#include "faces.h"

#include <string.h>

namespace render {

#define BLOCK_CODE      __attribute__((section(".blockdraw"), noinline))
#define CLIP_DISCARD    0x3E    // facesmesh.s's
#define CLIP_PLANE      0x20

static inline int32_t min(int32_t a, int32_t b)
{
    return a < b ? a : b;
}

static inline int32_t max(int32_t a, int32_t b)
{
    return a > b ? a : b;
}

static inline const Vertex* corner(const Vertex* vertices, uint32_t offset)
{
    return (const Vertex*)((const uint8_t*)vertices + offset);
}

#ifdef DEPTH_STUDY
int32_t gStudyKey[4] = { 1, 8, 0, 0 };
#endif
// The bucket of a point at x on the frame, z deep, as a room's face with its middle there has it.
static int32_t away(int32_t x, int32_t z)
{
    Vertex p;
    p.x = int16_t(x);
    p.z = int16_t(z);
    return facesFan(&p, &p);
}

// A push block's mesh (faces.h MESH_GRID): a set of the quads that show, made in one go; then, from copies of their
// corners, the quads a level floor hides the lower half of, cut there, and the quads of a side sorted behind a room's
// face, as far as that face's farthest, a bucket on.
#define BLOCK_QUADS     48      // Atlantis's block, both ways round
#define BLOCK_APART     16      // of a side
#define ASIDE_DRAWN     0x80
#define CMD_FLIP_V      (0x20u << 16)   // Material.w0: the texture's last row first

struct BlockQuads
{
    FaceSet set;
    FaceQuad quads[BLOCK_QUADS];
};

// Its lower half left out: corners C and D (its lower ones, tools/facepack.py sees to it) brought to the middle of
// its sides, its texture's rows to match.
#ifdef DEPTH_STUDY
BLOCK_CODE      // this build's blockFaces is longer: no room by it
#else
__attribute__((section(".blockfaces"), noinline))
#endif
static void blockQuadCut(Vertex* v, Material &m)
{
    for (uint32_t c = 0; c < 2; c++)
    {
        const Vertex &t = v[c];
        Vertex &b = v[3 - c];
        const int32_t zt = t.z, zb = b.z, sum = zt + zb;
        b.x = int16_t((t.x * zt + b.x * zb) / sum);
        b.y = int16_t((t.y * zt + b.y * zb) / sum + 1);     // a row over the floor's edge: no gap
        b.z = int16_t(sum >> 1);
        b.g = uint8_t((t.g + b.g) >> 1);
        b.clip = uint8_t((t.clip & b.clip) | ((t.clip | b.clip) & ~CLIP_DISCARD));
    }
    const uint32_t rows = m.w2 & 0xFF, eighths = m.w2 >> 8 & 0x3F;
    if (m.w0 & CMD_FLIP_V) {
        m.w2 += eighths * rows >> 2 << 16;      // its last rows: the first ones are its foot's
    }
    m.w2 -= rows >> 1;
}

BLOCK_CODE
void facesMeshBlock(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t hidden)
{
    BlockQuads __attribute__((aligned(4))) kept;
    const uint32_t behind = hidden >> MESH_HIDDEN_BITS & 0xFFF, over = hidden & MESH_HIDDEN_TOP ? 0 : hidden >> MESH_OVER & 15;
    // the sides not drawn, or made apart, by QUAD_SIDE - 1, and the top past them; their lower halves
    const uint32_t whole = hidden & (MESH_HIDDEN_TOP | 15), low = whole | (hidden >> MESH_HIDDEN_LOW & 15);
    uint32_t apart = over ? 16 : 0, cut = 0;
    for (uint32_t side = 0; side < 4; side++)
    {
        const uint32_t why = behind >> 3 * side & 7;
        apart |= why ? 1u << side : 0;
        cut |= why == BEHIND_CUT ? 1u << side : 0;
    }
    apart &= ~whole;
    // the quads made apart of a side: all, or the lowest that show, cut
    const uint32_t apartHigh = apart & ~(cut & ~low);
    const FaceQuad* const quads = faceQuads(set);
    const uint32_t count = set->quads < BLOCK_QUADS ? set->quads : BLOCK_QUADS;
    uint8_t aside[BLOCK_QUADS];     // the quads of the sides made apart that face the camera (facesmesh.s BACKFACE), and
    // 1 << (side - 1), 0 for none, a byte each: a shift by a variable is a call, and data of its own would move others'
    const uint32_t sideBits[2] = { 0x00010204, 0x08100000 };
    uint32_t n = 0, asides = 0, facing = 0;     // ASIDE_DRAWN where they're made apart themselves
    for (uint32_t i = 0; i < count; i++)
    {
        const FaceQuad &q = quads[i];
        const uint32_t half = q.half;
        const uint32_t side = half & QUAD_UPRIGHT ? QUAD_SIDE(half) : 5;
        const uint32_t bit = ((const uint8_t*)sideBits)[side];
        const uint32_t left = (half & QUAD_LOW ? low : whole) & bit, gone = (half & QUAD_LOW ? apart : apartHigh) & bit;
        if (apart & bit)
        {
            const Vertex* a = corner(vertices, q.corners[0]);
            const Vertex* b = corner(vertices, q.corners[1]);
            const Vertex* c = corner(vertices, q.corners[2]);
            if ((b->x - a->x) * (c->y - a->y) > (c->x - a->x) * (b->y - a->y))
            {
                aside[asides++] = uint8_t(i | (gone && !left ? ASIDE_DRAWN : 0));
                facing |= bit;
            }
        }
        if (left | gone)
            continue;
        // its three longwords (a FaceQuad's fields are words: copied whole it's a call to memcpy)
        typedef uint32_t __attribute__((may_alias)) Longword;
        const Longword* const from = (const Longword*)&q;
        Longword* const to = (Longword*)&kept.quads[n++];
        to[0] = from[0];
        to[1] = from[1];
        to[2] = from[2];
    }
    kept.set = { uint16_t(n), 0, 0, 0 };
    facesMeshAsm(&kept.set, vertices, mode, list);

    const Material* const materials = list->materials;
    for (uint32_t side = 1; facing; side++, facing >>= 1)
    {
        if (!(facing & 1))
            continue;
        const bool isTop = side == 5;
        const uint32_t why = behind >> 3 * (side - 1) & 7;     // the top's 0
        const bool isCut = why == BEHIND_CUT;
        const uint32_t end = 1 + (why & BEHIND_HIGH);
        Vertex corners[4 * BLOCK_APART];
        Material cuts[BLOCK_APART];
        const Vertex* foot = nullptr;       // of the side's edge at that end: its lowest corner on the frame, its highest
        const Vertex* top = nullptr;
        int32_t far = 0, near = 0x7FFF, left = 0x7FFF, right = -0x8000;
        int32_t bucket = 0;     // what it is sorted behind, in the rooms' buckets
        n = 0;
        for (uint32_t i = 0; i < asides && n < BLOCK_APART; i++)
        {
            const FaceQuad &q = quads[aside[i] & ~ASIDE_DRAWN];
            if (q.half & QUAD_UPRIGHT ? QUAD_SIDE(q.half) != side : !isTop)
                continue;
            FaceQuad &k = kept.quads[n];
            k.material = q.material;
            k.half = q.half;
            Vertex* const own = corners + 4 * n;
            uint32_t clip = 0;
            uint32_t ends = q.half;     // QUAD_END's bits, two a corner
            for (uint32_t c = 0; c < 4; c++, ends >>= 2)
            {
                const Vertex* v = corner(vertices, q.corners[c]);
                own[c] = *v;
                k.corners[c] = uint16_t((4 * n + c) * sizeof(Vertex));
                clip |= v->clip;
                if (isCut)
                    continue;       // sorted as it lies
                far = max(far, v->z);
                near = v->z < near ? v->z : near;
                left = v->x < left ? v->x : left;
                right = max(right, v->x);
                bucket = max(bucket, facesFan(v, v));
                if (QUAD_END(ends, 0) == end)
                {
                    foot = !foot || v->y > foot->y ? v : foot;
                    top = !top || v->y < top->y ? v : top;
                }
            }
            if (aside[i] & ASIDE_DRAWN)
            {
                if (isCut)
                {
                    cuts[n] = materials[q.material];
                    k.material = uint16_t(n);
                    if (!(clip & CLIP_PLANE)) {
                        blockQuadCut(own, cuts[n]);
                    }
                }
                n++;
            }
        }
        if (why > BEHIND_FOOT && foot)
        {
            const int32_t zf = foot->z, zt = top->z, up = zt - zf;
            if (why == BEHIND_WEB) {
                // the web's own middle: three quarters of a side over this one's, and up to 98 along it
                bucket = away((left + right) >> 1, ((far + near) >> 1) + (3 * up >> 2) + 96);
            }
            else
            {
                // the wall's farthest corner lies on the edge's line, as far past the block as the block is tall
                bucket = away(foot->x, max(zf, zf - up));
                if (why & BEHIND_ABOVE) {
                    bucket = max(bucket, away(top->x, max(zt, zt + up)));
                }
            }
        }
        // the ledge's farthest corner is one of the edge it shares with the top: the upper corners of the side there
        bucket = isTop ? 0 : bucket;
        for (uint32_t i = 0; isTop && i < count; i++)
        {
            const FaceQuad &q = quads[i];
            const uint32_t s = q.half & QUAD_UPRIGHT ? QUAD_SIDE(q.half) : 0;
            if (!(over << 1 >> s & 1) || q.half & QUAD_LOW)
                continue;
            // an upper quad's A and B are its upper corners, in every level's block
            for (uint32_t c = 0; c < 2; c++)
            {
                const Vertex* v = corner(vertices, q.corners[c]);
                bucket = max(bucket, facesFan(v, v));
            }
        }
        // a bucket on, past the head start the meshes have. The slope before a side near enough is in pieces as wide
        // as the side's quads (NEAR_SPLIT), each sorted by its own middle: the quads by their own farthest corner too
        const bool pieces = why == BEHIND_FOOT && far < NEAR_SPLIT;
        const auto push = [&](Vertex* v)
        {
#ifdef DEPTH_STUDY
            if (*(volatile int32_t*)(uintptr_t(gStudyKey + 1) | 0x20000000) == 0)
                return;
#endif
            int32_t to = pieces ? max(max(facesFan(v, v), facesFan(v + 1, v + 1)), max(facesFan(v + 2, v + 2), facesFan(v + 3, v + 3))) : bucket;
            to = to + OT_LEAD - OT_MESH_LEAD + 1;
            // the depth that facesFanMesh makes that bucket of, at the quad's place on the frame
            int32_t x = max(-OT_CENTRE, int32_t(v[0].x + v[2].x - OT_CENTRE));
            x = x > OT_CENTRE ? OT_CENTRE : x;
            const uint32_t fan = uint16_t(OT_FAN + (uint32_t(x * x) >> 8));
            const int32_t z = int32_t(((uint32_t(to < OT_FAN_LIMIT ? to : OT_FAN_LIMIT) << 16) / fan >> 1) + 1);
            for (uint32_t c = 0; c < 4 && !isCut; c++) {
                v[c].z = int16_t(max(int32_t(v[c].z), z));
            }
        };
        list->materials = isCut ? cuts : materials;
#ifdef DEPTH_STUDY
        // the corners' own depths for the tools, not those the side is sorted by: each quad made with its own first
        for (uint32_t i = 0; i < n; i++)
        {
            struct { FaceSet set; FaceQuad quad; } one = { { 1, 0, 0, 0 }, kept.quads[i] };
            const CommandList before = *list;
            facesMeshAsm(&one.set, corners, mode, list);
            const bool drawn = list->cmd != before.cmd;
            uint32_t own[4];
            uint32_t* const at = (uint32_t*)(list->study + (uintptr_t(before.cmd) >> 1));
            memcpy(own, at, sizeof(own));
            const Vertex* v = corners + 4 * i;
            if (drawn && !facesUnlink(*list, before.link, facesFanMesh(v, v + 2)))
                continue;       // a plane's fill: left as it is
            *list = before;
            push(corners + 4 * i);
            facesMeshAsm(&one.set, corners, mode, list);
            if (list->cmd != before.cmd) {
                memcpy(at, own, sizeof(own));
            }
        }
        list->materials = materials;
        continue;
#endif
        for (uint32_t i = 0; i < n; i++) {
            push(corners + 4 * i);
        }
        kept.set = { uint16_t(n), 0, 0, 0 };
        facesMeshAsm(&kept.set, corners, mode, list);
        list->materials = materials;
    }
}

// The quads that don't stand upright and the triangles, which a crumbling floor's flat faces are (its sides are quads).
BLOCK_CODE
static void facesMeshFlat(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list)
{
    struct { FaceSet set; uint32_t faces[3 * 16]; } __attribute__((aligned(4))) kept;
    static_assert(sizeof(FaceQuad) == 12 && sizeof(FaceTriangle) == 12, "copied as longwords");
    typedef uint32_t __attribute__((may_alias)) Longword;
    const FaceQuad* const quads = faceQuads(set);
    const Longword* from = (const Longword*)quads;
    Longword* to = kept.faces;
    uint32_t n = 0, flat = 0;
    for (uint32_t i = 0; i < uint32_t(set->quads) + set->triangles && n < 16; i++, from += 3)
    {
        if (i < set->quads)
        {
            if (quads[i].half & QUAD_UPRIGHT)
                continue;
            flat++;
        }
        to[0] = from[0];
        to[1] = from[1];
        to[2] = from[2];
        to += 3;
        n++;
    }
    kept.set = { uint16_t(flat), uint16_t(n - flat), 0, 0 };
    facesMeshAsm(&kept.set, vertices, mode, list);
}

// A mesh's quads with a mark of theirs (QUAD_THIN, QUAD_ON_TOP) sorted so many buckets farther, the rest in their
// place: two sets in one array, the marked quads' from its end down. One too big for it all in its place.
BLOCK_CODE
static void facesMeshMarked(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t mark, int32_t by)
{
    enum { FACES = 32, HEADER = sizeof(FaceSet) / 4 };
    typedef uint32_t __attribute__((may_alias)) Longword;
    Longword kept[HEADER + 3 * FACES + HEADER];
    const uint32_t count = uint32_t(set->quads) + set->triangles;
    if (count > FACES)
    {
        facesMeshAsm(set, vertices, mode, list);
        return;
    }
    const FaceQuad* const quads = faceQuads(set);
    const Longword* from = (const Longword*)quads;
    Longword* rest = kept + HEADER;
    Longword* edge = kept + HEADER + 3 * FACES + HEADER;
    uint32_t edges = 0;
    for (uint32_t i = 0; i < count; i++, from += 3)
    {
        Longword* to = rest;
        if (i < set->quads && (quads[i].half & mark))
        {
            to = edge -= 3;
            edges++;
        }
        else {
            rest += 3;
        }
        to[0] = from[0];
        to[1] = from[1];
        to[2] = from[2];
    }
    FaceSet* const first = (FaceSet*)kept;
    *first = { uint16_t(set->quads - edges), set->triangles, 0, 0 };
    facesMeshAsm(first, vertices, mode, list);
    if (!edges)
        return;
    FaceSet* const second = (FaceSet*)(edge - HEADER);
    *second = { uint16_t(edges), 0, 0, 0 };
    if (by < 0)
    {
        // as far as the lists reach: the first bucket a face of theirs can have, by its nearest corner (facesFan, x aside)
        int32_t nearest = 0x7FFF;
        for (uint32_t i = 0; i < edges; i++)
        {
            for (uint32_t k = 0; k < 4; k++) {
                nearest = min(nearest, int32_t(((const Vertex*)((const uint8_t*)vertices + faceQuads(second)[i].corners[k]))->z));
            }
        }
        by = max(by, -((max(nearest, 0) * 1680 >> 15) + OT_MESH_LEAD));
    }
    list->heads += by;
    list->tails += by;
    facesMeshAsm(second, vertices, mode, list);
    list->heads -= by;
    list->tails -= by;
}

// A cutscene's actor's mesh (MESH_EXACT): each face sorted by the middle of all its corners' depths, not of two, with
// one place to the side for the whole actor, and its place within the bucket kept for the join (facesjoin.s byDepth):
// so the actor's own faces go strictly by depth. A call a face: up to 5 ms with three actors on screen, where 20 are spare.
BLOCK_CODE
static void facesMeshExact(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t side)
{
    typedef uint32_t __attribute__((may_alias)) Longword;
    struct { FaceSet set; Longword face[3]; } one;
    static_assert(sizeof(FaceQuad) == 12 && sizeof(FaceTriangle) == 12, "copied as longwords");
    const uint32_t count = uint32_t(set->quads) + set->triangles, rate = OT_FAN + 2 * side;
    const Longword* from = (const Longword*)faceQuads(set);
    for (uint32_t i = 0; i < count; i++, from += 3)
    {
        const bool quad = i < set->quads;
        const bool card = quad && i >= uint32_t(set->quads - set->cards);
        const uint16_t* c = (const uint16_t*)from;
        const Vertex* a = corner(vertices, c[0]);
        const Vertex* b = corner(vertices, c[1]);
        const Vertex* to = corner(vertices, c[2]);
        // facesmesh.s BACKFACE, first: half the faces go here, before the call
        if (!card && int16_t(b->x - a->x) * int16_t(to->y - a->y) <= int16_t(b->y - a->y) * int16_t(to->x - a->x))
            continue;
        one.set = { uint16_t(quad), uint16_t(!quad), uint16_t(card), 0 };
        one.face[0] = from[0];
        one.face[1] = from[1];
        one.face[2] = from[2];
        // A and C as facesmesh.s DEPTH takes them; a triangle's last corner counts twice, as retail's
        if (!quad && (c[3] & TRI_PARALLELOGRAM) && (c[3] & TRI_SWAP))
        {
            const Vertex* swap = b;
            b = to;
            to = swap;
        }
        const Vertex* d = quad ? corner(vertices, c[3]) : to;
        // ... and what tools/facepack.py read_face_depths adds
        const int32_t farther = card ? 0 : quad ? int8_t(c[5] >> QUAD_DEPTH_SHIFT) : int8_t(c[5]);
        const uint32_t depth = max(((a->z + b->z + to->z + d->z) >> 1) + 2 * farther, 0), sum = depth * rate;
        const bool past = (sum >> 16) > OT_FAN_LIMIT;
        const int32_t by = int32_t(past ? depth >> 5 : sum >> 16) - facesFanMesh(a, to) - MESH_SORTED_BUCKETS;
        uint8_t* const cmd = (uint8_t*)list->cmd;
        list->heads += by;
        list->tails += by;
        facesMeshAsm(&one.set, vertices, mode, list);
        list->heads -= by;
        list->tails -= by;
        if ((uint8_t*)list->cmd != cmd) {
            *(uint16_t*)(cmd + 30) = uint16_t((past ? 0 : sum >> 12 & 15) << 1
#ifdef DEPTH_STUDY
                                              | (i + 1) << 5    // which face, for the tools
#endif
                                              );
        }
    }
}

// Lara's parts come here each frame, so apart from the block's work and its stack.
BLOCK_CODE
void facesMeshSorted(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t flags)
{
    if (!(flags & (MESH_SORTED_NEAR | MESH_SORTED_FAR)))
    {
        facesMeshBlock(set, vertices, mode, list, flags);
        return;
    }
    if (flags & MESH_EXACT)
    {
        facesMeshExact(set, vertices, mode, list, flags >> MESH_ON_FLOOR_SHIFT & 0xFF);
        return;
    }
    if (flags & MESH_EDGES)
    {
        const bool far = flags & MESH_SORTED_FAR;
        facesMeshMarked(set, vertices, mode, list, far ? QUAD_THIN : QUAD_ON_TOP, far ? MESH_EDGE_BUCKETS : -MESH_TOP_BUCKETS);
        return;
    }
    int32_t by = flags & MESH_SORTED_NEAR ? -MESH_SORTED_BUCKETS : flags & MESH_BEHIND ? MESH_BEHIND_BUCKETS : MESH_SORTED_BUCKETS;
    if (const int32_t on = flags >> MESH_ON_FLOOR_SHIFT & 0xFF)
    {
        // as far as the lists reach: a shadow's eight corners' nearest bucket on from their start
        int32_t first = on;
        for (uint32_t i = 0; i < 8; i++) {
            const int32_t to = facesFan(vertices + i, vertices + i) + OT_MESH_LEAD;
            first = to < first ? to : first;
        }
        by = -max(first, MESH_SORTED_BUCKETS);
    }
    list->heads += by;
    list->tails += by;
    (flags & MESH_FLAT ? facesMeshFlat : facesMeshAsm)(set, vertices, mode, list);
    list->heads -= by;
    list->tails -= by;
}

}
