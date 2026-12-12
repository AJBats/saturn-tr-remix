// Pose (pose.h): the items through pose.s.
#include "pose.h"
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

// The frame's fades by room (rooms.h roomsFades) and game tick, cache-through: the slave poses too.
static const uint16_t* gFrameFades;
static uint32_t gFrameTick;

// Each item's light as last eased (poseEase), by its index in the level, cache-through: either CPU
// poses an item. Its light's ambient, and its direction in the world times its range.
#define EASED_ITEMS     320     // openlara MAX_ITEMS
#define EASED_GAP       8       // ticks since an item was last lit past which it isn't eased
struct Eased
{
    int16_t ambient;
    int16_t w[3];
    uint16_t tick;              // the tick it was lit at | 0x8000; 0: never
    uint16_t pad;
};
static Eased gEased[EASED_ITEMS];
static int32_t gEase;           // poseEase's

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

void poseInit(const PoseLevel &level)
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
    // no light eased yet in the level
    for (uint32_t i = 0; i < EASED_ITEMS; i++) {
        uncached(&gEased[i])->tick = 0;
    }
}

void poseEase(int32_t ease)
{
    gEase = ease;
}

static uint32_t isqrt(uint32_t v)
{
    uint32_t r = 0;
    for (uint32_t bit = 1u << 30; bit; bit >>= 2)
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
    }
    return r;
}

// The view's rows (with the focal scale on x and y) times a world direction u (2^14 long), each
// over the row's length squared: the direction pose.s gives the light (lightToView), and back.
static void lightToView(const int32_t* m, const int32_t u[3], int16_t view[3])
{
    for (int32_t j = 0; j < 3; j++)
    {
        const int32_t* row = m + 4 * j;
        int32_t dot = row[0] * u[0] + row[1] * u[1] + row[2] * u[2];
        uint32_t length = 0;
        for (int32_t k = 0; k < 3; k++) {
            length += uint32_t((row[k] >> 2) * (row[k] >> 2));
        }
        length >>= 10;
        int32_t v = length ? dot / int32_t(length) : 0;
        view[j] = int16_t(v > 32767 ? 32767 : v < -32767 ? -32767 : v);
    }
}

static void lightToWorld(const int32_t* m, const int16_t view[3], int32_t u[3])
{
    for (int32_t k = 0; k < 3; k++) {
        u[k] = (view[0] * m[k] + view[1] * m[4 + k] + view[2] * m[8 + k]) >> 14;
    }
}

// An item's light eased toward the game's for it this frame (lit): each tick since it was last lit
// a 1/gEase of the way, the rest of it once that comes to nothing. Lit as the game's once there.
static void lightEase(PoseLit &lit, uint32_t item, uint32_t tick, const int32_t* m)
{
    Eased* e = uncached(&gEased[item]);
    int32_t u[3];
    lightToWorld(m, lit.view, u);
    int32_t target[4] = { lit.ambient, (u[0] * lit.range) >> 14, (u[1] * lit.range) >> 14, (u[2] * lit.range) >> 14 };
    const uint32_t was = e->tick;
    const uint32_t elapsed = (tick - was) & 0x7FFF;
    e->tick = uint16_t(tick | 0x8000);
    int32_t s[4] = { e->ambient, e->w[0], e->w[1], e->w[2] };
    if (!was || elapsed > EASED_GAP)
    {
        for (int32_t k = 0; k < 4; k++) {
            s[k] = target[k];
        }
    }
    for (uint32_t t = 0; t < elapsed; t++)
    {
        for (int32_t k = 0; k < 4; k++)
        {
            const int32_t d = target[k] - s[k];
            const int32_t step = d / gEase;
            s[k] += step ? step : d;
        }
    }
    e->ambient = int16_t(s[0]);
    e->w[0] = int16_t(s[1]);
    e->w[1] = int16_t(s[2]);
    e->w[2] = int16_t(s[3]);
    if (s[0] == target[0] && s[1] == target[1] && s[2] == target[2] && s[3] == target[3])
        return;
    lit.ambient = s[0];
    const int32_t range = int32_t(isqrt(uint32_t(s[1] * s[1] + s[2] * s[2] + s[3] * s[3])));
    lit.range = range;
    if (range)
    {
        for (int32_t k = 0; k < 3; k++) {
            u[k] = (s[1 + k] << 14) / range;
        }
        lightToView(m, u, lit.view);
    }
}

// An item's light darkened as its room fades: shade added, its range no more than leaves every
// side within 8191.
static void lightFade(PoseLit &lit, int32_t shade)
{
    int32_t ambient = lit.ambient + shade;
    ambient = ambient < 8191 ? ambient : 8191;
    lit.ambient = ambient;
    if (lit.range > 8191 - ambient) {
        lit.range = 8191 - ambient;
    }
}

// Items first .. first + count - 1's light as poseLightAsm left it in ctx->lit: eased, and faded with
// their rooms (Lara never).
static void lightsAdjust(PoseContext* ctx, uint32_t first, uint32_t count)
{
    const uint16_t* fades = *uncached(&gFrameFades);
    const uint32_t tick = *uncached(&gFrameTick);
    for (uint32_t i = 0; i < count; i++)
    {
        const PoseItem &item = gItems[first + i];
        if (item.matrix)
            continue;
        PoseLit &lit = ctx->lit[i];
        if (gEase && item.item < EASED_ITEMS) {
            lightEase(lit, item.item, tick, ctx->stack[0].m);
        }
        if (fades && !item.lara)
        {
            const int32_t shade = fades[gRooms[first + i].room];
            if (shade) {
                lightFade(lit, shade);
            }
        }
    }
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
    *uncached(&gFrameFades) = roomsFades();
    *uncached(&gFrameTick) = roomsTick();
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
    lightsAdjust(ctx, first, count);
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
    if (const uint16_t* fades = *uncached(&gFrameFades))
    {
        for (uint32_t i = 0; i < gStaticCount; i++)
        {
            const int32_t shade = fades[gStatics[i].room];
            if (shade)
            {
                DrawXform &out = gOut[gStatics[i].draw];
                out.ambient = out.ambient + shade < 8191 ? out.ambient + shade : 8191;
            }
        }
    }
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

PoseContext& poseContext(int32_t cpu)
{
    return cpu ? gSlaveCtx : gCtx;
}

}
