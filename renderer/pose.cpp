// Pose (pose.h): the items through pose.s.
#include "pose.h"
#include "bodies.h"
#include "draws.h"
#include "platform.h"
#include "rooms.h"

#include <stddef.h>
#include <string.h>

namespace render {

static_assert(offsetof(PoseContext, camera) == 16 && offsetof(PoseContext, op) == 36 &&
              offsetof(PoseContext, anglesA) == 48 && offsetof(PoseContext, left) == 64 &&
              offsetof(PoseContext, torso) == 68 && offsetof(PoseContext, armA) == 80 &&
              offsetof(PoseContext, armB) == 88 && offsetof(PoseContext, armLerp) == 96 &&
              offsetof(PoseContext, posLerp) == 104, "pose.s's PoseContext");
static_assert(offsetof(PoseContext, light) == 112 && offsetof(PoseContext, rooms) == 176 &&
              offsetof(PoseContext, lit) == 184 && sizeof(PoseLit) == 16 && sizeof(PoseLight) == 12,
              "pose.s's light");
static_assert(offsetof(PoseContext, items) == 192 && offsetof(PoseContext, matrices) == 196 &&
              sizeof(PoseStatic) == 20 && offsetof(PoseStatic, x) == 8 &&
              sizeof(PoseShadow) == 8 && sizeof(DrawXform) == 72 && offsetof(DrawXform, shadow) == 62,
              "pose.s's statics and shadows");
static_assert(sizeof(PoseItem) == 104 && offsetof(PoseItem, extraCount) == 46 && offsetof(PoseItem, torso) == 56 &&
              offsetof(PoseItem, weapon) == 68 && offsetof(PoseItem, matrix) == 69 &&
              offsetof(PoseItem, arms) == 72 && sizeof(PoseArm) == 16,
              "pose.s's PoseItem");
static_assert(offsetof(PoseContext, fades) == 200 && offsetof(PoseContext, eased) == 204 &&
              offsetof(PoseContext, tick) == 208 && offsetof(PoseItem, item) == 70 &&
              offsetof(PoseLight, room) == 7 && offsetof(PoseStatic, room) == 3 && sizeof(PoseEased) == 8,
              "pose.s's fades and eased light");

// The plan's prices, cycles at the ledge (Mednafen): an item's light, a drawn
// matrix.
#define PRICE_LIGHT     1150
#define PRICE_MATRIX    430

static PoseContext gCtx;
static PoseContext gSlaveCtx __attribute__((aligned(16)));
static PoseMatrix gStack[POSE_STACK] __attribute__((aligned(16)));
static PoseMatrix gSlaveStack[POSE_STACK] __attribute__((aligned(16)));
static DrawXform gOut[MAX_DRAWS];
static PoseLit gLit[MAX_DRAW_ITEMS];
static const PoseItem* gItems;
static uint32_t gCount;
static const PoseLight* gRooms;
static const PoseStatic* gStatics;
static uint32_t gStaticCount;
static const PoseShadow* gShadows;
static uint32_t gShadowCount;
static const PoseFlash* gFlashes;
static uint32_t gFlashCount;
static const PoseMesh* gGivenMeshes;
static uint32_t gGivenMeshCount;
static const PoseLit* gGivenLights;

int32_t poseDrawn(const PoseItem &item)
{
    int32_t drawn = 0;
    for (int32_t k = 0; k < item.count; k++) {
        drawn += item.lara || (item.visibleMask >> k & 1);
    }
    return drawn;
}

// The shadows of items first .. end - 1: their run in the shadows (in draw
// order, as their items are).
static void shadowsOf(uint32_t first, uint32_t end, uint32_t &from, uint32_t &to)
{
    from = 0;
    while (from < gShadowCount && gShadows[from].item < first) {
        from++;
    }
    to = from;
    while (to < gShadowCount && gShadows[to].item < end) {
        to++;
    }
}

LEVEL_START void poseInit(const PoseLevel &level)
{
    gCtx.sines = level.sines;
    gCtx.divTable = divTable;
    gCtx.nodes = level.nodes;
    gCtx.out = gOut;
    gCtx.stack = gStack;
    gCtx.lights = level.lights;
    gCtx.lit = gLit;
    // the slave's: its own stack and scratch
    gSlaveCtx = gCtx;
    gSlaveCtx.stack = gSlaveStack;
    // no light eased yet in the level; cache-through, as either CPU poses an item
    gCtx.eased = uncached(level.eased);
    for (uint32_t i = 0; i < POSE_EASED_ITEMS; i++) {
        gCtx.eased[i].w[0] = POSE_EASED_NONE;
    }
    gSlaveCtx.eased = gCtx.eased;
}

void poseMatrices(const PoseMatrix* matrices, const PoseLit* lights)
{
    gCtx.matrices = matrices;
    gSlaveCtx.matrices = matrices;
    gGivenLights = lights;
}

void poseView(const int32_t camera[3], const int32_t view[12])
{
    for (int32_t i = 0; i < 3; i++) {
        gCtx.camera[i] = gSlaveCtx.camera[i] = camera[i];
    }
    for (int32_t k = 0; k < 12; k++) {
        gStack[0].m[k] = gSlaveStack[0].m[k] = view[k];
    }
}

void poseSet(const PoseItem* items, uint32_t count, const PoseLight* rooms, const PoseStatic* statics,
             uint32_t staticCount, const PoseShadow* shadows, uint32_t shadowCount, const uint8_t* frames)
{
    gItems = items;
    gCount = count;
    gRooms = rooms;
    gStatics = statics;
    gStaticCount = staticCount;
    gShadows = shadows;
    gShadowCount = shadowCount;
    gFlashes = nullptr;
    gFlashCount = 0;
    gGivenMeshes = nullptr;
    gGivenMeshCount = 0;
    PoseContext* const contexts[2] = { &gCtx, &gSlaveCtx };
    for (PoseContext* ctx : contexts)
    {
        ctx->items = items;
        ctx->rooms = rooms;
        ctx->frames = frames;
    }
}

void poseUse(const DrawList &list)
{
    poseSet(list.items, list.itemCount, list.lights, list.statics, list.staticCount, list.shadows, list.shadowCount,
            nullptr);
    gFlashes = list.flashes;
    gFlashCount = list.flashCount;
    gGivenMeshes = list.meshes;
    gGivenMeshCount = list.meshCount;
    gCtx.fades = gSlaveCtx.fades = roomsFades();
    gCtx.tick = gSlaveCtx.tick = int32_t(roomsTick());
}

// common.cpp's arithmetic: mul16 multiplies the low halves (MULS.W), sar is
// C's >> on a signed value, sincos reads gSinCosTable.
static inline int32_t mul16(int32_t a, int32_t b)
{
    return int32_t(int16_t(a)) * int32_t(int16_t(b));
}

static inline void sincos(int32_t angle, int32_t &s, int32_t &c)
{
    uint32_t sc = gCtx.sines[uint32_t(angle << 16) >> 20];
    s = int32_t(sc) >> 16;
    c = int16_t(sc);
}

// MATRIX_ROTXY on the matrix's columns x and y.
static void rotXY(int32_t* m, int32_t x, int32_t y, int32_t angle)
{
    int32_t s, c;
    sincos(angle, s, c);
    for (int32_t r = 0; r < 12; r += 4)
    {
        int32_t a = (mul16(m[r + x], c) - mul16(m[r + y], s)) >> 14;
        int32_t b = (mul16(m[r + y], c) + mul16(m[r + x], s)) >> 14;
        m[r + x] = a;
        m[r + y] = b;
    }
}

#define FOG_MIN     (1024 * 12)     // draw.h calcLightingStatic

void poseFlash(DrawXform &out, const DrawXform &hand, const PoseFlash &flash)
{
    int32_t m[12];
    for (int32_t k = 0; k < 12; k++) {
        m[k] = hand.m[k];
    }
    // matrixTranslateRel(0, offset, 55)
    for (int32_t r = 0; r < 12; r += 4) {
        m[r + 3] += mul16(m[r], 0) + mul16(m[r + 1], flash.offset) + mul16(m[r + 2], 55);
    }
    // matrixRotateYXZ(-ANGLE_90, 0, angle): x, then z
    rotXY(m, 2, 1, -0x4000);
    if (flash.angle) {
        rotXY(m, 1, 0, flash.angle);
    }
    for (int32_t k = 0; k < 12; k++) {
        out.m[k] = m[k];
    }
    int32_t ambient = flash.intensity - 4096;
    int32_t fog = m[11] >> 14;
    if (fog > FOG_MIN)
    {
        ambient += fog - FOG_MIN;
        ambient = ambient < 8191 ? ambient : 8191;
    }
    out.ambient = ambient;
    out.range = 0;
    for (int32_t k = 0; k < 3; k++) {
        out.light[k] = hand.light[k];
    }
}

// The flashes of items first .. end - 1, placed.
static void flashesOf(uint32_t first, uint32_t end)
{
    for (uint32_t f = 0; f < gFlashCount; f++)
    {
        const PoseFlash &flash = gFlashes[f];
        if (flash.item >= first && flash.item < end) {
            poseFlash(gOut[flash.draw], gOut[flash.hand], flash);
        }
    }
}

DrawXform* poseXforms()
{
    return gOut;
}

void poseItems(int32_t cpu, uint32_t first, uint32_t count)
{
    if (!count)
        return;
    PoseContext* ctx = cpu ? &gSlaveCtx : &gCtx;
    ctx->lit = gLit + first;
    ctx->rooms = gRooms + first;
    poseLightAsm(gItems + first, count, ctx);
    if (gGivenLights)
    {
        for (uint32_t i = 0; i < count; i++)
        {
            uint32_t matrix = gItems[first + i].matrix;
            if (matrix) {
                ctx->lit[i] = gGivenLights[matrix - 1];
            }
        }
    }
    poseAsm(gItems + first, count, ctx);
    ctx->lit = gLit;
    ctx->rooms = gRooms;
    uint32_t from, to;
    shadowsOf(first, first + count, from, to);
    if (from < to) {
        poseShadowsAsm(gShadows + from, to - from, ctx);
    }
    flashesOf(first, first + count);
}

void poseShare(int32_t cpu, const uint8_t* slave)
{
    uint32_t first = 0;
    while (first < gCount)
    {
        uint32_t end = first + 1;
        while (end < gCount && slave[end] == slave[first]) {
            end++;
        }
        if ((slave[first] != 0) == (cpu != 0)) {
            poseItems(cpu, first, end - first);
        }
        first = end;
    }
}

void poseDropShare(const uint8_t* slave)
{
    for (uint32_t i = 0; i < gCount; i++) {
        if (slave[i]) poseDrop(i, 1);
    }
}

uint32_t poseCount()
{
    return gCount;
}

int32_t posePrice(uint32_t item)
{
    return PRICE_LIGHT + PRICE_MATRIX * poseDrawn(gItems[item]);
}

uint32_t poseFirstDraw(uint32_t item)
{
    return gItems[item].firstDraw;
}

int32_t poseDraws(uint32_t item)
{
    return poseDrawn(gItems[item]);
}

void poseDrop(uint32_t first, uint32_t count)
{
    for (uint32_t i = first; i < first + count; i++)
    {
        cacheDrop(gCtx.out + gItems[i].firstDraw, poseDrawn(gItems[i]) * sizeof(DrawXform));
        cacheDrop(gLit + i, sizeof(PoseLit));
    }
    uint32_t from, to;
    shadowsOf(first, first + count, from, to);
    for (uint32_t s = from; s < to; s++) {
        cacheDrop(gCtx.out + gShadows[s].draw, sizeof(DrawXform));
    }
    for (uint32_t f = 0; f < gFlashCount; f++)
    {
        if (gFlashes[f].item >= first && gFlashes[f].item < first + count) {
            cacheDrop(gCtx.out + gFlashes[f].draw, sizeof(DrawXform));
        }
    }
}

void poseStatics()
{
    poseStaticsAsm(gStatics, gStaticCount, &gCtx);
}

void poseGiven()
{
    for (uint32_t i = 0; i < gGivenMeshCount; i++)
    {
        const PoseMesh &mesh = gGivenMeshes[i];
        DrawXform &out = gOut[mesh.draw];
        const PoseLit &lit = gGivenLights[mesh.given];
        for (int32_t k = 0; k < 12; k++) {
            out.m[k] = gCtx.matrices[mesh.given].m[k];
        }
        out.ambient = lit.ambient;
        out.range = lit.range;
        for (int32_t k = 0; k < 3; k++) {
            out.light[k] = lit.view[k];
        }
    }
}

void poseShadows()
{
    poseShadowsAsm(gShadows, gShadowCount, &gCtx);
}

BODY_COLD void poseBodySpace(const PoseItem &item, DrawXform* out)
{
    PoseContext ctx __attribute__((aligned(16))) = gCtx;
    PoseMatrix stack[POSE_STACK] __attribute__((aligned(16)));
    PoseLit lit = {};
    memset(stack, 0, sizeof(stack));
    stack[0].m[0] = stack[0].m[5] = stack[0].m[10] = 1 << 14;
    ctx.stack = stack;
    ctx.out = out;
    ctx.frames = nullptr;
    ctx.lit = &lit;
    PoseItem it = item;
    it.firstDraw = 0;
    it.matrix = 0;
    it.angle[0] = it.angle[1] = it.angle[2] = 0;
    for (int32_t i = 0; i < 3; i++) {
        ctx.camera[i] = item.pos[i];
    }
    poseAsm(&it, 1, &ctx);
}

PoseContext& poseContext(int32_t cpu)
{
    return cpu ? gSlaveCtx : gCtx;
}

}
