// Bodies at rest (bodies.h): the level's death animations' records, made
// from the game's own pose of the first body of each; the frame's bodies.
#include "bodies.h"
#include "draws.h"
#include "pose.h"
#include "vertices.h"

#include <string.h>

namespace render {

static BodyPose** gPoses;       // the level's records, in low work RAM
static int32_t gPoseCount;

BODY_COLD void bodiesLevel(const BodyAnim* anims, int32_t count, void* (*alloc)(uint32_t))
{
    gPoses = nullptr;
    gPoseCount = 0;
    uint32_t bytes = count * sizeof(BodyPose*);
    for (int32_t k = 0; k < count; k++) {
        bytes += (sizeof(BodyPose) + anims[k].nodes * sizeof(BodyPiece) + 3) & ~3u;
    }
    uint8_t* at = count ? (uint8_t*)alloc(bytes) : nullptr;
    if (!at)
        return;
    gPoses = (BodyPose**)at;
    at += count * sizeof(BodyPose*);
    for (int32_t k = 0; k < count; k++)
    {
        BodyPose* p = (BodyPose*)at;
        memset(p, 0, sizeof(BodyPose));
        p->anim = anims[k].anim;
        p->usable = 1;
        p->far = BODY_NO_FAR;
        gPoses[k] = p;
        at += (sizeof(BodyPose) + anims[k].nodes * sizeof(BodyPiece) + 3) & ~3u;
    }
    gPoseCount = count;
}

BODY_COLD void bodiesFar(const uint16_t* table)
{
    for (int32_t k = 0; k < gPoseCount; k++) {
        gPoses[k]->far = BODY_NO_FAR;
    }
    if (!table)
        return;
    const BodyFar* far = (const BodyFar*)(table + 1);
    for (uint32_t i = 0; i < table[0]; i++)
    {
        for (int32_t k = 0; k < gPoseCount; k++)
        {
            if (gPoses[k]->anim == far[i].anim)
            {
                gPoses[k]->far = far[i].record;
                gPoses[k]->farFrom = far[i].from;
            }
        }
    }
}

BODY_COLD static BodyPose* poseOf(uint32_t anim)
{
    for (int32_t k = 0; k < gPoseCount; k++)
    {
        if (gPoses[k]->anim == anim) {
            return gPoses[k];
        }
    }
    return nullptr;
}

BODY_COLD static int32_t isqrt(int64_t v)
{
    int64_t r = 0, bit = int64_t(1) << 62;
    while (bit > v) {
        bit >>= 2;
    }
    while (bit)
    {
        if (v >= r + bit)
        {
            v -= r + bit;
            r = (r >> 1) + bit;
        }
        else
        {
            r >>= 1;
        }
        bit >>= 2;
    }
    return int32_t(r);
}

// Body p's record: the item posed by the game's pose at the origin, its root
// unturned, into its own matrices' slots (free until the frame's pose); each
// piece's rotation and offset in the root's space, rounded; the sphere round
// the pieces' spheres. Unusable if a piece's mesh isn't lit by its normals.
BODY_COLD static void poseMake(const PoseItem &p, const DrawScene* draws, BodyPose &pose)
{
    int32_t drawn = poseDrawn(p);
    pose.usable = drawn >= BODY_PIECES_MIN;
    for (int32_t k = 0; k < drawn && pose.usable; k++) {
        pose.usable = draws[k].type == DRAW_MESH && verticesMeshLit(draws[k].mesh);
    }
    if (!pose.usable)
        return;
    DrawXform* out = poseXforms() + p.firstDraw;
    poseBodySpace(p, out);
    const int32_t* r0 = out[0].m;
    int32_t c[3 * 32], lo[3] = { 0x7FFFFFFF, 0x7FFFFFFF, 0x7FFFFFFF }, hi[3] = { -0x7FFFFFFF, -0x7FFFFFFF, -0x7FFFFFFF };
    for (int32_t k = 0; k < drawn; k++)
    {
        const int32_t* m = out[k].m;
        BodyPiece &piece = pose.piece[k];
        for (int32_t i = 0; i < 3; i++)
        {
            for (int32_t j = 0; j < 3; j++)
            {
                int32_t s = r0[i] * m[j] + r0[4 + i] * m[4 + j] + r0[8 + i] * m[8 + j];
                piece.r[3 * i + j] = int16_t((s + (1 << 13)) >> 14);
            }
            int64_t t = int64_t(r0[i]) * (m[3] - r0[3]) + int64_t(r0[4 + i]) * (m[7] - r0[7]) +
                        int64_t(r0[8 + i]) * (m[11] - r0[11]);
            piece.d[i] = int16_t((t + (int64_t(1) << 27)) >> 28);
        }
        // the piece's sphere's centre in the root's space
        const int16_t* mc;
        int32_t radius;
        verticesMeshSphere(draws[k].mesh, mc, radius);
        for (int32_t i = 0; i < 3 && k < 32; i++)
        {
            int32_t v = ((piece.r[3 * i] * mc[0] + piece.r[3 * i + 1] * mc[1] + piece.r[3 * i + 2] * mc[2]) >> 14) +
                        piece.d[i];
            c[3 * k + i] = v;
            lo[i] = v - radius < lo[i] ? v - radius : lo[i];
            hi[i] = v + radius > hi[i] ? v + radius : hi[i];
        }
    }
    int32_t centre[3], far = 0;
    for (int32_t i = 0; i < 3; i++) {
        centre[i] = (lo[i] + hi[i]) >> 1;
    }
    for (int32_t k = 0; k < drawn && k < 32; k++)
    {
        const int16_t* mc;
        int32_t radius;
        verticesMeshSphere(draws[k].mesh, mc, radius);
        int64_t dx = c[3 * k] - centre[0], dy = c[3 * k + 1] - centre[1], dz = c[3 * k + 2] - centre[2];
        int32_t reach = isqrt(dx * dx + dy * dy + dz * dz) + radius + 2;
        far = reach > far ? reach : far;
    }
    pose.usable = drawn <= 32 && far < 0x7FFF;
    for (int32_t i = 0; i < 3; i++) {
        pose.center[i] = int16_t(centre[i]);
    }
    pose.radius = int16_t(far);
    pose.pieces = uint8_t(drawn);
}

BODY_COLD int32_t bodiesFrame(const CallRecord* calls, uint32_t count, const ItemRecord* items, const DrawList &list,
                    BodyRun* runs)
{
    if (!gPoseCount)
        return 0;
    // the calls' items at rest in a death animation: their index in the level and record
    struct Rest
    {
        uint16_t index;
        BodyPose* pose;
    } rest[MAX_DRAW_ITEMS];
    int32_t rests = 0;
    for (uint32_t i = 0; i < count && rests < MAX_DRAW_ITEMS; i++)
    {
        const CallRecord &c = calls[i];
        if (c.kind != CALL_MODEL || c.args[0] < 0)
            continue;
        const ItemRecord &r = items[c.index];
        if ((r.item.flags & BODY_STATUS) != BODY_INACTIVE)
            continue;
        BodyPose* pose = poseOf(r.item.animIndex);
        if (pose && (pose->usable || pose->far != BODY_NO_FAR)) {
            rest[rests++] = { r.index, pose };
        }
    }
    if (!rests)
        return 0;
    const int32_t* camera = poseContext(0).camera;
    int32_t n = 0;
    for (uint32_t k = 0; k < list.itemCount; k++)
    {
        PoseItem &p = list.items[k];
        if (p.lara || p.matrix || p.item == 0xFFFF)
            continue;
        BodyPose* pose = nullptr;
        for (int32_t r = 0; r < rests && !pose; r++) {
            pose = rest[r].index == p.item ? rest[r].pose : nullptr;
        }
        if (!pose)
            continue;
        if (pose->far != BODY_NO_FAR)
        {
            // far enough off: its distant version, one mesh under its root's matrix, its other draws none
            int64_t d2 = 0;
            for (int32_t i = 0; i < 3; i++) {
                d2 += int64_t(p.pos[i] - camera[i]) * (p.pos[i] - camera[i]);
            }
            if (d2 >= int64_t(pose->farFrom) * pose->farFrom)
            {
                DrawScene* d = list.draws + p.firstDraw;
                int32_t drawn = poseDrawn(p);
                d[0].mesh = pose->far;
                for (int32_t k = 1; k < drawn; k++) {
                    d[k].type = 0;
                }
                p.count = 1;
                continue;
            }
        }
        if (!pose->usable)
            continue;
        if (!pose->pieces)
        {
            poseMake(p, list.draws + p.firstDraw, *pose);
            if (!pose->usable)
                continue;
        }
        // the feed's far test, from the item's place: the sphere can't reach past it
        int32_t reach = 2 * pose->radius;
        for (int32_t i = 0; i < 3; i++)
        {
            reach += p.pos[i] > camera[i] ? p.pos[i] - camera[i] : camera[i] - p.pos[i];
            reach += pose->center[i] < 0 ? -pose->center[i] : pose->center[i];
        }
        if (reach >= BODY_FAR || poseDrawn(p) != pose->pieces)
            continue;
        runs[n++] = { p.firstDraw, pose->pieces, pose, &p, p.count };
        p.count = 1;
    }
    return n;
}

}
