// The game's side of the renderer (render.h): the frame's call records, the
// view, the level's tables, and the list's way to VDP1.

// The renderer's headers before the game's: common.h's viewport macro would
// rename their fields of that name.
#include "bodies.h"
#include "draws.h"
#include "frame.h"
#include "hints.h"
#include "platform.h"
#include "pose.h"
#include "rooms.h"
#include "ring.h"
#include "roomstream.h"
#include "textures.h"
#include "vertices.h"

#include "render.h"
#include "detail.h"
#include "dsp.h"
#include "plane.h"
#include "screen.h"
#include "crash.h"
#include "hw.h"
#include "input.h"
#include "slave.h"
#include "system.h"
#include "trace.h"
#include "tween.h"
#include "vram.h"

static_assert(FRAME_WIDTH == SCREEN_WIDTH, "OpenLara frame size must match the display mode");
static_assert(((VIEW_MAX_F >> (FIXED_SHIFT + OT_SHIFT)) + 1) == OT_SIZE && VRAM_MAX_CMDS == MAX_CMDS,
              "the renderer's limits are the game's");
static_assert(sizeof(ItemObj) == sizeof(render::GameItem) && sizeof(Texture) == sizeof(render::Texture) &&
              sizeof(Sprite) == sizeof(render::Sprite) && sizeof(Anim) == sizeof(render::GameAnim) &&
              sizeof(Model) == sizeof(render::GameModel) && sizeof(StaticMesh) == sizeof(render::GameStaticMesh) &&
              sizeof(Portal) == 32 && sizeof(Light) == 8 && sizeof(RoomQuad) == sizeof(render::RoomQuad) &&
              sizeof(RoomTriangle) == sizeof(render::RoomQuad) && sizeof(RoomVertex) == sizeof(render::RoomVertex),
              "the renderer reads the game's layouts");

#define FACE_WATER      (1u << 30)  // the faces' flags: under water
#define FACE_ON_TOP     (1u << 28)  // ... sorted nearer (renderer/frame.cpp)
#define FACE_GRID       (1u << 27)  // ... a push block's (renderer/faces.h MESH_GRID)
#define FACE_TYPE_FILL_S    7       // render::facesOther's 2D faces
#define FACE_TYPE_LINE_H    8
#define FACE_TYPE_LINE_V    9
#define BAR_HEIGHT      5
#define ROOM_TEXELS     6       // room faces' mip level: 4 x 1.5 texels a pixel along their lines
#define DRAW_FAR        (20 * 1024) // the draw distance: 20 sectors, retail's (drawFar)
#define TINY_WINDOW     256     // a portal's window under so many pixels isn't entered
#define MAX_CALLS       384         // a frame's: its draws, and a viewport for each room seen
#define NO_INDEX        0xFFFFFFFF

extern Lara* players[MAX_PLAYERS];

// --- the frame's calls --------------------------------------------------------

static render::CallRecord gCalls[MAX_CALLS];
static uint32 gCallCount;
static render::ItemRecord gItems[MAX_DRAW_ITEMS];
static uint32 gItemCount;
static bool gWalked;            // the rooms are walked this frame
#define MAX_GIVEN       48          // the inventory's items, or the meshes renderMesh draws, a frame
static int32_t gGiven[MAX_GIVEN][12];   // the matrices models are drawn under
static render::PoseLit gGivenLights[MAX_GIVEN];     // and the light each is lit by
static uint32 gGivenCount;
static uint32 gDrawStart;       // the frame's drawing began (clear)

// Meshes drawn while this is set get FACE_WATER (items in water rooms, or
// everything while the camera is under water), and FACE_WOBBLE across the
// water's surface from the camera (renderer/vertices.h).
#define gMeshFaceFlags  (cpuState()->meshFaceFlags)
static bool gCameraWater;
static bool gSceneClear;        // the scene's frame cleared all the same (setSceneClear)
static bool gSceneSwept;        // the scene's frames cleared by VDP1's vblank erase, its strip by the list
static bool gListOpening;       // the list built opens with the polygon for that

static render::CallRecord* call(uint8 kind, uint32 index)
{
    if (gCallCount == MAX_CALLS)
        return nullptr;
    render::CallRecord &c = gCalls[gCallCount++];
    c.kind = kind;
    c.room = 0;
    c.index = index;
    c.flags = gMeshFaceFlags;
    memset(c.args, 0, sizeof(c.args));
    return &c;
}

void setViewport(const RectMinMax &vp)
{
    viewport = vp;
    if (render::CallRecord* c = call(render::CALL_VIEWPORT, 0))
    {
        c->args[0] = vp.x0;
        c->args[1] = vp.y0;
        c->args[2] = vp.x1;
        c->args[3] = vp.y1;
    }
}

// OpenLara selects palette 1 for whatever is in a water room. Retail's water
// effects for the meshes drawn next (S_SetupBelowWater 0603944c,
// S_SetupAboveWater 0603947c): the red fade for a water room's or with the
// camera under water, the wobble when one of them is.
void setPaletteIndex(int32 index)
{
    gMeshFaceFlags = (index || gCameraWater ? FACE_WATER : 0) | ((index != 0) != gCameraWater ? FACE_WOBBLE : 0);
}

void setCameraWater(bool water)
{
    gCameraWater = water;
    planeWater(water);
}

void setSceneClear(bool clear)
{
    gSceneClear = clear;
}

uint32 blockFaces(const ItemObj* item);     // blocks.cpp
void blockMiddle(const ItemObj* item, const AABBs &box, int32 &x, int32 &z);

// --- things under the floor on VDP2, named by hand ------------------------------

// An item lying wholly under the floor on VDP2 that the floor hides from some views (saturn/depth_hints.txt
// "under"), and the ways into the rooms wholly under the floor joined to its room (tools/depth_hints.py, from
// the level as it starts): the portals from them to a room that isn't, each a rectangle on a plane across one
// axis. A line from a camera over the floor to the item comes in by one of them. Seen from the camera, where the
// item misses them all the floor hides it, and it isn't drawn: VDP1 would paint it over the floor, and the
// renderer keeps only room faces to the openings. Anywhere else it is drawn whole, a part of it past a rim too
// (the Colosseum's rims cover that).
#define UNDER_THINGS    8
#define UNDER_SLACK     64      // round the item's frame's box: the frames it lerps to, the reckoning's steps
struct UnderWay
{
    int32 axis;                 // across which the portal lies: 0 x, 1 y, 2 z
    int32 at;                   // where on it
    int32 lo[2], hi[2];         // its rectangle on the other two, in their order
};
struct UnderHint
{
    uint8 level;
    uint8 room;                 // the item's as the level starts
    uint8 first, count;         // its ways in gUnderWays
    uint16 item;
};
struct UnderSprites             // a room whose sprites (retail's plants) lie under it: the same for each of them
{
    uint8 level;
    uint8 room;
    uint8 first, count;
};
static const UnderHint* gUnderThings[UNDER_THINGS];     // the level's
static const UnderWay* gUnderWayTable;          // depth_hints.h's gUnderWays
static uint32 gUnderThingCount, gUnderMask;     // the mask: a bit for each item's index & 31
static int32 gUnderY = 0x7FFFFFFF;              // the floor on VDP2's height (none: past every room)

// a * b / c by the divider, its 64 bit dividend (renderer/faces.cpp mulDiv)
static inline int32 underMulDiv(int32 a, int32 b, int32 c)
{
    const int64_t n = int64_t(a) * b;
    volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
    divider[0] = c;                 // DVSR
    divider[4] = int32_t(n >> 32);  // DVDNTH
    divider[5] = int32_t(n);        // DVDNTL: divides
    return divider[5];
}

// a * b >> 16 (renderer/faces.cpp mulQ16)
static inline int32 underMulQ16(int32 a, int32 b)
{
    int32_t high, low;
    asm volatile("dmuls.l %2, %3\n\tsts mach, %0\n\tsts macl, %1\n\txtrct %0, %1"
                 : "=&r"(high), "=&r"(low) : "r"(a), "r"(b) : "macl", "mach");
    return low;
}

// Whether a box (from lo to hi, from the camera, which is over the floor) is seen through none of the count
// ways from first: the floor hides what is in it.
static inline __attribute__((always_inline)) bool underBox(const int32* lo, const int32* hi, uint32 first, uint32 count)
{
    const vec3i &c = gCameraViewPos;
    const int32 cam[3] = { c.x, c.y, c.z };
    static const uint8 kOther[3][2] = { { 1, 2 }, { 0, 2 }, { 0, 1 } };
    int32 planeAxis = -1, planeAt = 0, fNear = 0, fFar = 0;
    for (uint32 k = first; k < first + count; k++)
    {
        const UnderWay &w = gUnderWayTable[k];
        const int32 a = w.axis, p = w.at - cam[a];
        const int32 near = p < 0 ? hi[a] : lo[a], far = p < 0 ? lo[a] : hi[a];
        if (p < 0 ? far > p : far < p)
            continue;       // the box on the camera's side of its plane: no line from one to the other crosses it
        if (p < 0 ? near >= p : near <= p)
            return false;   // the box across its plane: can't tell
        // seen from the camera on the plane: the box's near side spreads it most, its far side least, so each
        // bound from the one its sign takes (the last way's, if it was on the same plane)
        if (a != planeAxis || p != planeAt)
        {
            planeAxis = a;
            planeAt = p;
            fNear = underMulDiv(p, 1 << 16, near);
            fFar = underMulDiv(p, 1 << 16, far);
        }
        bool seen = true;
        for (int32 o = 0; o < 2 && seen; o++)
        {
            const int32 j = kOther[a][o];
            seen = underMulQ16(hi[j], hi[j] > 0 ? fNear : fFar) + cam[j] >= w.lo[o] &&
                   underMulQ16(lo[j], lo[j] < 0 ? fNear : fFar) + cam[j] <= w.hi[o];
        }
        if (seen)
            return false;   // seen through it
    }
    return true;
}

// Whether the floor hides a hinted item this frame.
static __attribute__((noinline)) bool underThing(const ItemObj* item, const UnderHint &t)
{
    const vec3i &c = gCameraViewPos;
    if (item->room - rooms != t.room || c.y >= gUnderY - 2)
        return false;
    // its box in the world, as far round as it turns, from the camera
    const AABBs &box = item->getBoundingBox(false);
    const int32 across = X_MAX(X_MAX(abs(box.minX), abs(box.maxX)), X_MAX(abs(box.minZ), abs(box.maxZ)));
    const int32 up = item->angle.x || item->angle.z ? across + X_MAX(abs(box.minY), abs(box.maxY)) : 0;
    const int32 x = item->pos.x - c.x, y = item->pos.y - c.y, z = item->pos.z - c.z;
    const int32 lo[3] = { x - across - UNDER_SLACK, y + (up ? -up : box.minY) - UNDER_SLACK, z - across - UNDER_SLACK };
    const int32 hi[3] = { x + across + UNDER_SLACK, y + (up ? up : box.maxY) + UNDER_SLACK, z + across + UNDER_SLACK };
    return underBox(lo, hi, t.first, t.count);
}

// Whether a push block stands between the camera and Lara, by her: her head start would draw her over it.
static __attribute__((section(".blockdraw"), noinline)) bool behindBlock(const ItemObj* lara)
{
    int32 lx = lara->pos.x, lz = lara->pos.z;
    if (uint32(lara->state - 36) < 2) {     // lara.h STATE_BLOCK_PUSH, STATE_BLOCK_PULL
        blockMiddle(lara, lara->getBoundingBox(false), lx, lz);
    }
    const int32 cx = gCameraViewPos.x - lx, cz = gCameraViewPos.z - lz;
    for (const ItemObj* item = lara->room->firstItem; item; item = item->nextItem)
    {
        if (uint32(item->type - ITEM_BLOCK_1) > ITEM_BLOCK_4 - ITEM_BLOCK_1)
            continue;
        // from her: the block, near enough for the head start to matter
        int32 x, z;
        blockMiddle(item, item->getBoundingBox(false), x, z);
        x -= lx;
        z -= lz;
        if (uint32(x + 1400) > 2800 || uint32(z + 1400) > 2800)
            continue;
        // no side of it that shows has her before it (one seen edge on doesn't count), nor its top her on it. Her hands
        // are in the side she pushes
        if ((cx > x + 640 && x + 384 < 0) || (cx < x - 640 && x - 384 > 0) || (cz > z + 640 && z + 384 < 0) ||
            (cz < z - 640 && z - 384 > 0) || lara->pos.y <= item->pos.y - 1024 + 16)
            continue;
        // and it is as near the line of sight as half its width from there and half hers
        const int32 across = (abs(cx) + abs(cz)) * ((512 + 112) >> 4);
        if (abs(cx * (z >> 4) - cz * (x >> 4)) < across)
            return true;
    }
    return false;
}

// The flags of an item's kind: a push block's sides, or how the renderer sorts it beside the rooms (faces.h
// MESH_SORTED_NEAR). After the code every frame runs, which it doesn't move.
static __attribute__((section(".blockdraw"), noinline)) uint32 itemFlags(const ItemObj* item)
{
    switch (item->type)
    {
        case ITEM_BLOCK_1:
        case ITEM_BLOCK_2:
        case ITEM_BLOCK_3:
        case ITEM_BLOCK_4:
            return FACE_GRID | blockFaces(item);
        case ITEM_TRAP_DOOR_1:
        case ITEM_TRAP_DOOR_2:
            // shut, from above: the floor round it hides its sides, whatever their depths (object.h TrapDoor)
            if (item->animIndex == level.models[item->type].animIndex && gCameraViewPos.y < item->pos.y)
                return FACE_GRID | item->headOffset;
            // open, it hangs down the side of the floor it's hinged to, 512 behind its place: from over that floor, farther
            if (item->animIndex != level.models[item->type].animIndex && gCameraViewPos.y < item->pos.y &&
                (gCameraViewPos.x - item->pos.x) * sinRetail(item->angle.y) + (gCameraViewPos.z - item->pos.z) * cosRetail(item->angle.y) < -(512 << FIXED_SHIFT))
                return FACE_GRID | MESH_SORTED_FAR | MESH_BEHIND;
            break;
        case ITEM_LARA:
            return FACE_GRID | (behindBlock(item) ? MESH_SORTED_FAR | MESH_BEHIND : MESH_SORTED_NEAR | MESH_AS_ONE);
        case ITEM_KEYHOLE_1:
        case ITEM_KEYHOLE_2:
        case ITEM_KEYHOLE_3:
        case ITEM_KEYHOLE_4:
        case ITEM_PUZZLEHOLE_1:
        case ITEM_PUZZLEHOLE_2:
        case ITEM_PUZZLEHOLE_3:
        case ITEM_PUZZLEHOLE_4:
        case ITEM_PUZZLEHOLE_DONE_1:
        case ITEM_PUZZLEHOLE_DONE_2:
        case ITEM_PUZZLEHOLE_DONE_3:
        case ITEM_PUZZLEHOLE_DONE_4:
            // on its wall, as near as she stands to it: as Lara, or she shows over it from behind
            return FACE_GRID | MESH_SORTED_NEAR;
        case ITEM_TRAP_FLOOR:
        case ITEM_TRAP_FLOOR_LOD:
            // whole, from above: the floor round it hides its sides (object.h TrapFloor)
            return FACE_GRID | MESH_SORTED_NEAR |
                   (item->headOffset && item->animIndex == level.models[item->type].animIndex && gCameraViewPos.y < item->pos.y - 512 ? MESH_FLAT : 0);
        case ITEM_TRAP_SPIKES:
            // under a crumbling floor still whole, from above: not drawn (renderModel's call is the last). Through one
            // that lies there: before it, and it is sorted nearer than the floor
            for (const ItemObj* over = item->room->firstItem; over; over = over->nextItem)
            {
                if (over->type != ITEM_TRAP_FLOOR || ((over->pos.x ^ item->pos.x) >> 10) || ((over->pos.z ^ item->pos.z) >> 10))
                    continue;
                if (over->state >= 2)
                    return FACE_GRID | MESH_SORTED_NEAR | 2 * MESH_SORTED_BUCKETS << MESH_ON_FLOOR_SHIFT;
                if (over->headOffset && over->state == 0 && gCameraViewPos.y < over->pos.y - 512)
                {
                    gItemCount--;
                    gCallCount--;
                    break;
                }
            }
            break;
        case ITEM_TRAP_SLAM:
            // in the thickness of the wall beside its doorway, up to 352 behind the wall's face
            return FACE_GRID | MESH_SORTED_FAR | MESH_BEHIND;
        case ITEM_DOOR_1:
        case ITEM_DOOR_2:
        case ITEM_DOOR_3:
        case ITEM_DOOR_4:
        case ITEM_DOOR_5:
        case ITEM_DOOR_6:
        case ITEM_DOOR_7:
        case ITEM_DOOR_8:
            // sorted by their level's data alone (tools/pack_level.py nudge_parts)
            return 0;
    }
    extern bool isCutsceneLevel();      // level.h
    if (!isCutsceneLevel())
        return 0;
    // the actors, as near as Lara or the floor cuts off their boots; those with a body, exactly among their own faces
    enum { BODY_MESHES = 15 };
    return FACE_GRID | MESH_SORTED_NEAR |
           (item->type != ITEM_MUTANT_EGG_SMALL && level.models[item->type].count >= BODY_MESHES ? MESH_EXACT | uint32((item - items) & 0xFF) << MESH_ON_FLOOR_SHIFT : 0);
}

// The item as the renderer draws it. A mutant egg that waits holds its first frame: it is drawn whole in one mesh
// (tools/diet.py egg_still), where its own model takes ten, or in one of what can show from the camera's sector.
static __attribute__((noinline, section(".eggstill"))) void itemDrawn(render::GameItem* to, const ItemObj* item)
{
    memcpy(to, item, sizeof(*to));
    if (item->type != ITEM_MUTANT_EGG_SMALL || item->visibleMask != MUTANT_EGG_WHOLE)
        return;
    const int32_t camera[3] = { gCameraViewPos.x, gCameraViewPos.y, gCameraViewPos.z };
    const uint32 type = ITEM_MUTANT_EGG_STILL + render::viewEgg(uint32(item - items), camera);
    const Model &still = level.models[type];
    if (still.count > 0 && item->animIndex == level.models[ITEM_MUTANT_EGG_SMALL].animIndex &&
        item->frameIndex == level.anims[item->animIndex].frameBegin)
    {
        to->type = type;
        to->animIndex = still.animIndex;
        to->visibleMask = 1;
    }
}

void renderModel(const ItemObj* item)
{
    if (gItemCount == MAX_DRAW_ITEMS)
        return;
    const uint32 index = uint32(item - items);
    for (uint32 i = 0; gUnderMask >> (index & 31) & 1 && i < gUnderThingCount; i++)
    {
        if (gUnderThings[i]->item == index && underThing(item, *gUnderThings[i]))
            return;     // the floor hides it
    }
    render::CallRecord* c = call(render::CALL_MODEL, gItemCount);
    if (!c)
        return;
    render::ItemRecord &r = gItems[gItemCount++];
    itemDrawn(&r.item, item);
    r.room = uint16(item->room - rooms);
    r.index = uint16(item - items);
    c->args[0] = item - items;
    if (item == (const ItemObj*)(const void*)players[0] && item->waterState == WATER_STATE_SURFACE)
    {
        // treading water: what of her is under the surface wobbles seen from above it, what
        // is above it seen from under it (renderer/vertices.h FACE_WATERLINE)
        c->flags = (c->flags & ~FACE_WOBBLE) | (gCameraWater ? 0 : FACE_WOBBLE) | FACE_WATERLINE;
    }
    c->flags |= itemFlags(item);
}

#ifdef PAL_BLEND
// renderModel, between two ticks (tween.h)
__attribute__((noinline, section(".itemsight"))) void renderModelTween(const ItemObj* item)
{
    const int32 at = gItemCount;
    renderModel(item);
    if (gTweenOn && int32(gItemCount) > at) {
        tweenItem(gItems[at]);
    }
}
#endif

// The place in the level's orders (tools/ringorder.py section) of the one for the item under the matrix on top, or 0:
// by its frame once it opens, else by which eighth of a turn round it the camera is in.
static const uint16* gRingTable;    // with the ring's meshes: read here before they're copied (ringCopy)

static __attribute__((section(".lowcode"), noinline, optimize("Os"))) int32 ringOrder(const ItemObj* item)
{
    const uint16* at = gRingTable;
    for (int32 left = at ? *at++ : 0; left; left--)
    {
        const int32 opens = at[0] & 0xFF;
        const uint16* const open = at + 9;
        if (at[0] >> 8 != item->type)
        {
            at = open + 2 * opens;
            continue;
        }
        const int32 frame = item->frameIndex - level.anims[item->animIndex].frameBegin;
        for (int32 i = 0; frame && i < opens; i++)
        {
            if (frame <= open[2 * i])
                return open[2 * i + 1];
        }
        const Matrix &m = matrixGet();
        // its first two rows 0.82 long (the focal length's), so half as much again
        const int32 tx = (m.e03 + (m.e03 >> 1)) >> FIXED_SHIFT, ty = (m.e13 + (m.e13 >> 1)) >> FIXED_SHIFT, tz = m.e23 >> FIXED_SHIFT;
        const int32 x = -(m.e00 * tx + m.e10 * ty + m.e20 * tz), z = -(m.e02 * tx + m.e12 * ty + m.e22 * tz);
        return at[1 + ((x < 0) | (z < 0) << 1 | ((x < 0 ? -x : x) < (z < 0 ? -z : z)) << 2)];
    }
    return 0;
}

void renderModelUnder(const ItemObj* item)
{
    if (gItemCount == MAX_DRAW_ITEMS || gGivenCount == MAX_GIVEN)
        return;
    render::CallRecord* c = call(render::CALL_MODEL, gItemCount);
    if (!c)
        return;
    render::ItemRecord &r = gItems[gItemCount++];
    memcpy(&r.item, item, sizeof(r.item));
    r.room = 0;
    r.index = 0xFFFF;
    memcpy(gGiven[gGivenCount], &matrixGet(), sizeof(gGiven[0]));
    render::PoseLit &l = gGivenLights[gGivenCount];
    l.ambient = gLightAmbient;
    l.range = gLightRange;
    l.view[0] = int16(gLightView.x);
    l.view[1] = int16(gLightView.y);
    l.view[2] = int16(gLightView.z);
    l.pad = ringOrder(item);
    c->args[0] = -1;
    c->args[1] = ++gGivenCount;
}

// One of the level's meshes under the matrix on top, lit by ambient and
// range along gLightView (a body part's flat, object.h BodyPart; the
// compass needle as the ring's light, inventory.h drawSlot). On top: its faces
// sorted a bucket nearer than they lie (renderer/faces.h MESH_ON_TOP), over the face it lies on.
void renderMesh(int32 mesh, int32 ambient, int32 range, bool onTop)
{
    if (gGivenCount == MAX_GIVEN)
        return;
    render::CallRecord* c = call(render::CALL_MESH, gGivenCount);
    if (!c)
        return;
    memcpy(gGiven[gGivenCount], &matrixGet(), sizeof(gGiven[0]));
    render::PoseLit &l = gGivenLights[gGivenCount++];
    l.ambient = ambient;
    l.range = range;
    l.view[0] = int16(gLightView.x);
    l.view[1] = int16(gLightView.y);
    l.view[2] = int16(gLightView.z);
    l.pad = 0;
    c->args[0] = mesh;
    if (onTop) {
        c->flags |= FACE_ON_TOP;
    }
}

// The level's meshes a and b (level.meshes) trade places for drawing, as
// retail's LaraDrawRightGun swaps them in its mesh table; again, back.
static uint16* gMeshIndex;      // each level mesh's in the store, as draws.s takes them

void renderMeshSwap(int32 a, int32 b)
{
    uint16 t = gMeshIndex[a];
    gMeshIndex[a] = gMeshIndex[b];
    gMeshIndex[b] = t;
}

// Lara's floor square's code and numbers, after all the others': no address that every frame runs or reads moves
#define FLOOR_CODE  __attribute__((section(".floorsquare"), noinline, cold))
#define FLOOR_KEPT  __attribute__((section(".blockbss,\"aw\",@nobits!")))

// The floor at x, z round the item, seen from 'floor'.
static FLOOR_CODE int32 floorAt(const ItemObj* item, int32 floor, int32 x, int32 z)
{
    return item->room->getRoom(x, floor - 16, z)->getSector(x, z)->getFloor(x, floor - 16, z);
}

// The middle of the nearest to the camera of the floor's squares Lara's shadow, or a pickup, lies on,
// whole or in the four pieces a near one is drawn in (faces.h NEAR_SPLIT): sorted by it, that square would be drawn over
// the thing. Returns how much nearer to the camera along the floor it is, 0 if none is.
static FLOOR_CODE int32 floorNearest(const ItemObj* item, int32 floor, vec3i &to)
{
    enum { REACH = 170, STEP = 128 };
    int32 px = item->pos.x, pz = item->pos.z;
    if (item->type == ITEM_LARA && uint32(item->state - 36) < 2) {     // lara.h STATE_BLOCK_PUSH, STATE_BLOCK_PULL: her body's away from her place
        blockMiddle(item, item->getBoundingBox(false), px, pz);
    }
    const int32 cx = gCameraViewPos.x - px, cz = gCameraViewPos.z - pz;
    const int32 ax = abs(cx), az = abs(cz), length = X_MAX(ax, az) + (X_MIN(ax, az) * 3 >> 3);
    // where her floor slopes, a piece higher up it can be the nearer one
    int32 up = 0;
    if (item->type == ITEM_LARA)
    {
        floorAt(item, floor, px, pz);
        up = gLastFloorSlant ? gCameraViewPos.y - floor : 0;
    }
    int32 nearest = -0x7FFFFFFF;
    for (int32 size = 1024; size >= 512; size >>= 1)
    {
        // the middle of hers, and the ones beside it that the shadow reaches into on the camera's side
        const int32 half = size >> 1;
        const int32 mx = (px & -size) + half, mz = (pz & -size) + half;
        const int32 dx = cx > 0 ? (mx + half - px < REACH ? size : 0) : (px - mx + half < REACH ? -size : 0);
        const int32 dz = cz > 0 ? (mz + half - pz < REACH ? size : 0) : (pz - mz + half < REACH ? -size : 0);
        for (int32 i = 0; i < 4; i++)
        {
            const int32 x = mx + (i & 1 ? dx : 0), z = mz + (i & 2 ? dz : 0);
            int32 towards = (x - px) * cx + (z - pz) * cz;
            if (up) {
                towards += (floorAt(item, floor, x, z) - floor) * up;
            }
            if (towards <= nearest)
                continue;
            // a square her floor goes on into, not a step's: as high where it's nearest to her
            if (((x ^ px) | (z ^ pz)) >> 10 && abs(floorAt(item, floor, X_CLAMP(px, x & ~1023, x | 1023), X_CLAMP(pz, z & ~1023, z | 1023)) - floor) > STEP)
                continue;
            nearest = towards;
            to.x = x;
            to.z = z;
        }
    }
    return nearest / (length | 1);
}

// The bucket of the floor's face that Lara stands on, as the rooms' list has it (renderer/faces.h facesFan, MESH_ON_PLACE):
// from its middle, to. 0: behind the camera, or past what the flags hold.
static inline uint32 floorPlace(const vec3i &to)
{
    const int32 dx = to.x - gCameraViewPos.x, dy = to.y - gCameraViewPos.y, dz = to.z - gCameraViewPos.z;
    const int16* v = gViewRotation;
    const int32 depth = (v[6] * dx + v[7] * dy + v[8] * dz) >> FIXED_SHIFT;
    if (depth < 64)
        return 0;
    int32 x = 2 * (((v[0] * dx + v[1] * dy + v[2] * dz) >> FIXED_SHIFT) << 8) / depth;
    x = X_CLAMP(x, -OT_CENTRE, OT_CENTRE);
    const int32 place = (depth * (OT_FAN + (x * x >> 8)) >> 15) + OT_LEAD - 1;     // (1: the corners' own rounding)
    return place <= MESH_PLACE_BITS ? MESH_ON_PLACE | place << MESH_ON_FLOOR_SHIFT : 0;
}

// Lara's shadow's call c, and her model's before it, given her floor's bucket. Its square is looked up every other frame,
// its place every frame. Not for her boots when she's off the floor: they may hang behind a ledge between it and the camera.
static FLOOR_CODE void laraPlace(const ItemObj* item, int32 floor, render::CallRecord* c)
{
    enum { OFF_FLOOR = 192 };
    static uint32 turn FLOOR_KEPT;
    static vec3i to FLOOR_KEPT;
    if (++turn & 1)
    {
        floorNearest(item, floor, to);
        to.y = floorAt(item, floor, to.x, to.z);    // its middle, where it slopes
        if (abs(to.y - floor) > 512) {
            to.y = floor;
        }
    }
    const uint32 place = floorPlace(to);
    c->flags |= place;
    if (floor - item->pos.y < OFF_FLOOR && c[-1].flags & MESH_AS_ONE) {
        c[-1].flags |= place;
    }
}

// A pickup's sprite, the last call made: before the middle of its square of the floor as Lara's shadow is, or the
// near half of the square covers what of it hangs below its place. Seen from under that floor, which then isn't
// drawn, it goes farther instead: behind the front of the ledge it lies on.
__attribute__((section(".blockdraw"), noinline)) void renderPickupNear(const ItemObj* item)
{
    if (!gCallCount || gCalls[gCallCount - 1].kind != render::CALL_SPRITE)
        return;
    enum { UNDER_FARTHER = 120 };
    vec3i to;
    // 5 buckets of 20 for its own middle, less the head start every thing has
    const int32 nearer = floorNearest(item, item->pos.y, to) + 20 * (5 - (OT_LEAD - OT_MESH_LEAD));
    gCalls[gCallCount - 1].args[5] = gCameraViewPos.y > item->pos.y ? UNDER_FARTHER : nearer > 20 * MESH_SORTED_BUCKETS ? -nearer : 0;
}

void renderShadowCall(const ItemObj* item, int32 floor, int32 size)
{
    // its model's call is the last
    if (!gItemCount || gItems[gItemCount - 1].index != item - items)
        return;
    if (render::CallRecord* c = call(render::CALL_SHADOW, gItemCount - 1))
    {
        // sorted as what casts it
        c->flags |= c[-1].flags & (MESH_SORTED_NEAR | MESH_SORTED_FAR) ? c[-1].flags & (FACE_GRID | MESH_SORTED_NEAR | MESH_SORTED_FAR | MESH_BEHIND) : 0;
        if (item->type == ITEM_LARA && c->flags & MESH_SORTED_NEAR) {
            laraPlace(item, floor, c);
        }
        c->args[0] = floor;
        c->args[1] = size;
    }
}

void renderStatic(const RoomMesh* mesh, int32 rx, int32 ry, int32 rz, int32 room, int32 index)
{
    if (render::CallRecord* c = call(render::CALL_STATIC, room))
    {
        c->args[0] = int32(mesh->xy);
        c->args[1] = int32(mesh->zf);
        c->args[2] = rx;
        c->args[3] = ry;
        c->args[4] = rz;
        c->args[5] = index;
    }
}

static int32 gObjectsRoom = -1;       // renderObjectsRoom's
static render::PoseEased* gEased;       // renderLevelLow's

static_assert(BODY_STATUS == ITEM_FLAG_STATUS && BODY_INACTIVE == ITEM_FLAG_STATUS_INACTIVE, "bodies.h's status");

// Whether anim's commands at its end make its item inactive (ANIM_CMD_KILL: a death animation's).
static bool animKills(const Anim &anim)
{
    const int16* ptr = level.animCommands + anim.commandsStart;
    for (int32 i = 0; i < anim.commandsCount; i++)
    {
        switch (*ptr++)
        {
            case ANIM_CMD_KILL:
                return true;
            case ANIM_CMD_OFFSET:
                ptr += 3;
                break;
            case ANIM_CMD_JUMP:
            case ANIM_CMD_SOUND:
            case ANIM_CMD_EFFECT:
                ptr += 2;
                break;
        }
    }
    return false;
}

// The animations the level's creatures rest in once dead (renderer/bodies.h): of each creature model the level
// places, the animation after each of its death animations, its records in low work RAM.
static void bodiesLevelLow()
{
    render::BodyAnim anims[32];
    int32 count = 0;
    for (int32 type = ITEM_WOLF; type <= ITEM_NATLA; type++)
    {
        const Model &model = level.models[type];
        bool placed = false;
        for (int32 i = 0; i < level.itemsCount && !placed; i++) {
            placed = level.itemsInfo[i].type == type;
        }
        if (!placed || model.count <= 0)
            continue;
        // its animations: from its first to the next model's first (the last's, to the states, which the
        // pack (pack_level.py) lays right after the animations)
        int32 end = int32(((const uint8*)level.animStates - (const uint8*)level.anims) / sizeof(Anim));
        for (int32 m = 0; m < ITEM_MAX; m++)
        {
            if (level.models[m].count > 0 && level.models[m].animIndex > model.animIndex && level.models[m].animIndex < end) {
                end = level.models[m].animIndex;
            }
        }
        for (int32 a = model.animIndex; a < end && count < 32; a++)
        {
            if (!animKills(level.anims[a]))
                continue;
            uint16 rest = level.anims[a].nextAnimIndex;
            bool known = false;
            for (int32 k = 0; k < count; k++) {
                known = known || anims[k].anim == rest;
            }
            if (!known) {
                anims[count++] = { rest, uint16(model.count) };
            }
        }
    }
    render::bodiesLevel(anims, count, [](uint32_t bytes) { return osLowAlloc(bytes); });
}

void renderLevelLow()
{
    gEased = (render::PoseEased*)osLowAlloc(POSE_EASED_ITEMS * sizeof(render::PoseEased));
    bodiesLevelLow();
}

void renderObjectsRoom(int32 room)
{
    gObjectsRoom = room;
}

bool renderItemUnseen(int32 item)
{
    const int32_t camera[3] = { gCameraViewPos.x, gCameraViewPos.y, gCameraViewPos.z };
    return render::viewItemUnseen(item, camera);
}

void renderSprite(int32 vx, int32 vy, int32 vz, int32 vg, int32 index, bool room)
{
    if (render::CallRecord* c = call(render::CALL_SPRITE, index))
    {
        c->room = room;
        c->args[0] = vx;
        c->args[1] = vy;
        c->args[2] = vz;
        c->args[3] = vg;
        c->args[4] = gObjectsRoom + 1;
    }
}

void renderGlyph(int32 vx, int32 vy, int32 index)
{
    renderScreenSprite(vx, vy, 0x10000, index, true);
}

// The 2D's lines (LAYOUT_HEIGHT, the original's) centred on the frame's
#define LAYOUT_TOP  ((FRAME_HEIGHT - LAYOUT_HEIGHT) >> 1)

// A sprite on the screen at (vx, vy), its size scale / 65536 of its own, to
// its right and bottom (retail's S_DrawScreenSprite, 0603b3c8: the pickups);
// a glyph to a pixel short of them (retail's text, 0603abd0), its texels one
// to a pixel at its own size, where the other way repeats a row and a column.
void renderScreenSprite(int32 vx, int32 vy, int32 scale, int32 index, bool glyph)
{
    vy += LAYOUT_TOP;
    const Sprite* sprite = level.sprites + index;
    int32 l = vx + (sprite->l * scale >> 16);
    int32 r = vx + ((sprite->r - glyph) * scale >> 16);
    int32 t = vy + (sprite->t * scale >> 16);
    int32 b = vy + ((sprite->b - glyph) * scale >> 16);
    if (l == r || t == b || r < 0 || b < 0 || l >= FRAME_WIDTH || t >= FRAME_HEIGHT)
        return;
    if (render::CallRecord* c = call(render::CALL_GLYPH, index))
    {
        c->args[0] = l;
        c->args[1] = t;
        c->args[2] = r;
        c->args[3] = b;
    }
}

static void renderRect(int32 x, int32 y, int32 width, int32 height, uint32 type, uint16 color, int32 z)
{
    if (render::CallRecord* c = call(render::CALL_RECT, type))
    {
        c->args[0] = x;
        c->args[1] = y + LAYOUT_TOP;
        c->args[2] = width;
        c->args[3] = height;
        c->args[4] = color;
        c->args[5] = z;
    }
}

// A segment of a lightning bolt between two places in the view (the view's
// rows' units), width wide in the world: a band of blue, a line of white
// along its middle, at the farther end's depth (retail's 06039c9c). Nothing
// for an end outside the view's depths or a band off the frame.
void renderBolt(int32 x1, int32 y1, int32 z1, int32 x2, int32 y2, int32 z2, int32 width)
{
    if (z1 < 64 || z2 < 64 || z1 >= VIEW_MAX_F >> FIXED_SHIFT || z2 >= VIEW_MAX_F >> FIXED_SHIFT)
        return;
    const int32 sx1 = FRAME_WIDTH / 2 + (x1 << 8) / z1, sy1 = FRAME_HEIGHT / 2 + (y1 << 8) / z1;
    const int32 sx2 = FRAME_WIDTH / 2 + (x2 << 8) / z2, sy2 = FRAME_HEIGHT / 2 + (y2 << 8) / z2;
    const int32 w1 = (width * gFocalScale >> 6) / z1, w2 = (width * gFocalScale >> 6) / z2;
    if (X_MAX(sx1 + w1, sx2 + w2) < 0 || X_MIN(sx1, sx2) >= FRAME_WIDTH ||
        X_MAX(sy1, sy2) < 0 || X_MIN(sy1, sy2) >= FRAME_HEIGHT ||
        X_MAX(abs(sx1), abs(sx2)) + X_MAX(w1, w2) > 1000 || X_MAX(abs(sy1), abs(sy2)) > 1000)
        return;
    const int32 bucket = X_MIN(X_MAX(0, X_MAX(z1, z2) - 128) >> OT_SHIFT, OT_SIZE - 1);
    #define CORNER(x, y)    int32(uint32(x) << 16 | uint16(y))
    if (render::CallRecord* c = call(render::CALL_QUAD, RGB(0, 0, 31)))
    {
        c->args[0] = CORNER(sx1, sy1);
        c->args[1] = CORNER(sx1 + w1, sy1);
        c->args[2] = CORNER(sx2 + w2, sy2);
        c->args[3] = CORNER(sx2, sy2);
        c->args[5] = bucket;
    }
    // the line, a quad with no width
    if (render::CallRecord* c = call(render::CALL_QUAD, RGB(31, 31, 31)))
    {
        c->args[0] = c->args[3] = CORNER(sx1 + w1 / 2, sy1);
        c->args[1] = c->args[2] = CORNER(sx2 + w2 / 2, sy2);
        c->args[5] = bucket;
    }
    #undef CORNER
}

// Darkens the frame under the rectangle (VDP1 halves it; shade is ignored).
void renderFill(int32 x, int32 y, int32 width, int32 height, int32 shade, int32 z)
{
    renderRect(x, y, width, height, FACE_TYPE_FILL_S, 0, z);
}

// Border colours are grey levels 0..31.
void renderBorder(int32 x, int32 y, int32 width, int32 height, int32 color1, int32 color2, int32 z)
{
    uint16 c1 = RGB(color1, color1, color1);
    uint16 c2 = RGB(color2, color2, color2);
    renderRect(x + 1, y, width - 2, 1, FACE_TYPE_LINE_H, c1, z);
    renderRect(x + 1, y + height - 1, width - 2, 1, FACE_TYPE_LINE_H, c2, z);
    renderRect(x, y, 1, height, FACE_TYPE_LINE_V, c1, z);
    renderRect(x + width - 1, y, 1, height, FACE_TYPE_LINE_V, c2, z);
}

// A box or a line between two corners in the colours of the four at glow in facesother.s's kGlow: a box's
// go round from its top left; a line's first two are its ends'.
static void glowQuad(int32 x0, int32 y0, int32 x1, int32 y1, int32 glow, int32 z)
{
    if (render::CallRecord* c = call(render::CALL_QUAD, glow))
    {
        y0 += LAYOUT_TOP;
        y1 += LAYOUT_TOP;
        const bool line = x0 == x1 || y0 == y1;
        const int32 a = x0 << 16 | y0, b = x1 << 16 | y1;
        c->args[0] = a;
        c->args[1] = line ? b : x1 << 16 | y0;
        c->args[2] = b;
        c->args[3] = line ? a : x0 << 16 | y1;
        c->args[5] = z;
    }
}

// Retail's shaded box (0602edc0, 0603b25c): its four quarters, from the top left round.
void renderGlow(int32 x, int32 y, int32 width, int32 height, int32 glow, int32 z)
{
    const int32 w = width >> 1, h = height >> 1;
    glowQuad(x,     y,     x + w - 1, y + h - 1, glow,      z);
    glowQuad(x + w, y,     x + width - 1, y + h - 1, glow + 8,  z);
    glowQuad(x + w, y + h, x + width - 1, y + height - 1, glow + 16, z);
    glowQuad(x,     y + h, x + w - 1, y + height - 1, glow + 24, z);
}

// Retail's shaded outline (0602edc0, 0603b0f0): eight half sides from the top left round, a colour a corner and
// a middle.
void renderGlowEdge(int32 x, int32 y, int32 width, int32 height, int32 glow, int32 z)
{
    static const uint8 kRound[9][2] = { {0, 0}, {1, 0}, {2, 0}, {2, 1}, {2, 2}, {1, 2}, {0, 2}, {0, 1}, {0, 0} };
    for (int32 i = 0; i < 8; i++)
    {
        glowQuad(x + (kRound[i][0] * width >> 1), y + (kRound[i][1] * height >> 1),
                 x + (kRound[i + 1][0] * width >> 1), y + (kRound[i + 1][1] * height >> 1), glow + i * 2, z);
    }
}

// Bar rows top to bottom: health and air retail's (its base (15, 15, 15)
// through the gouraud tables at 0x06063abc and 0x06063ad8).
static const uint16 BAR_COLORS[BAR_MAX][BAR_HEIGHT] = {
    { RGB(14, 10,  3), RGB(19, 15,  6), RGB(14, 10,  3), RGB(11,  7,  1), RGB( 8,  4,  0) },
    { RGB( 6, 13, 14), RGB(11, 17, 18), RGB( 6, 13, 14), RGB( 2, 10, 12), RGB( 0,  8, 10) },
    { RGB( 4, 12,  0), RGB( 9, 18,  2), RGB( 4, 12,  0), RGB( 2,  8,  0), RGB( 0,  4,  0) },
    { RGB(14, 14, 14), RGB(20, 20, 20), RGB(14, 14, 14), RGB(10, 10, 10), RGB( 6,  6,  6) },
};

// Retail's bar (0603b524): a black box width + 4 by BAR_HEIGHT + 4 at (x, y)
// with a (5, 5, 5) outline, its rows filled pixels long from x + 2.
void renderBar(int32 x, int32 y, int32 width, int32 filled, BarType type)
{
    if (filled > 0)
    {
        for (int32 i = 0; i < BAR_HEIGHT; i++) {
            renderRect(x + 2, y + 2 + i, filled, 1, FACE_TYPE_LINE_H, BAR_COLORS[type][i], 0);
        }
    }

    if (filled < width)
    {
        renderRect(x + 2 + filled, y + 2, width - filled, BAR_HEIGHT, FACE_TYPE_LINE_V, RGB(0, 0, 0), 0);
    }

    renderBorder(x + 1, y + 1, width + 2, BAR_HEIGHT + 2, 0, 0, 0);
    renderBorder(x, y, width + 4, BAR_HEIGHT + 4, 5, 5, 0);
}

// --- the view -----------------------------------------------------------------

static render::RoomCaustics gRoomCaustics;

// The camera and the view's matrix (no translation), as matrixSetView left them.
static void view(int32_t camera[3], int32_t m[12])
{
    camera[0] = gCameraViewPos.x;
    camera[1] = gCameraViewPos.y;
    camera[2] = gCameraViewPos.z;
    for (int32 r = 0; r < 3; r++)
    {
        for (int32 c = 0; c < 3; c++) {
            m[r * 4 + c] = gViewRotation[r * 3 + c];
        }
        m[r * 4 + 3] = 0;
    }
}

// The view the frame's scene is drawn from: the walk's (the inventory sets up
// its own after the scene behind it).
static int32_t gSceneCamera[3], gSceneView[12];

// The store's panels drawn simpler far off (MeshMip); none: null.
static const uint8* gMips;

#define MIP_UNSEEN  0x7FFFFFFF

// World point p's x on the screen from its centre, in the scene's view; MIP_UNSEEN too near or behind it.
// In quarter units, so that no product overflows within 2^19 units of the camera.
static __attribute__((noinline)) int32 mipsScreenX(const int32_t* p)
{
    const int32 dx = (p[0] - gSceneCamera[0]) >> 2, dy = (p[1] - gSceneCamera[1]) >> 2;
    const int32 dz = (p[2] - gSceneCamera[2]) >> 2;
    const int32_t* m = gSceneView;
    const int32 z = (m[8] * dx + m[9] * dy + m[10] * dz) >> FIXED_SHIFT;
    if (z < 16)
        return MIP_UNSEEN;
    return (((m[0] * dx + m[1] * dy + m[2] * dz) >> FIXED_SHIFT) << 8) / z;    // the view's x row: a focal length of 256
}

// Each panel's record for the frame (MeshMip): the simplest whose width is
// still past how wide across the screen the panel's middle line is. The mesh
// stands in one placed static alone (the packer's check), so its slot in the
// mesh table is that static's.
static void mipsPick()
{
    const uint8* at = gMips + 4;
    for (uint32 n = *(const uint16*)gMips; n; n--)
    {
        const render::MeshMip* mip = (const render::MeshMip*)at;
        at += sizeof(render::MeshMip) + mip->levels * sizeof(render::MeshMipLevel);
        const int32 left = mipsScreenX(mip->left), right = mipsScreenX(mip->right);
        int32 k = 0;
        if (left != MIP_UNSEEN && right != MIP_UNSEEN)
        {
            while (k + 1 < mip->levels && abs(right - left) < mip->level[k + 1].below) {
                k++;
            }
        }
        gMeshIndex[mip->mesh] = mip->level[k].record;
    }
}

// The next frame's walk, what it walked from and that it has been: the
// slave's, in this frame's render (main.cpp nextFrame); renderWalk takes it
// if the frame's view is that.
static struct { int32_t camera[3], view[12], vp[4]; uint32_t room, phase; } gAhead;
static bool gAheadWalked;

void renderNextWork(void (*work)())
{
    render::frameNextWork(work);
}

void renderNextWait()
{
    render::frameNextWait();
}

void renderWalkAhead(Room* cameraRoom)
{
    view(gAhead.camera, gAhead.view);
    gAhead.vp[0] = 0;
    gAhead.vp[1] = 0;
    gAhead.vp[2] = FRAME_WIDTH;
    gAhead.vp[3] = FRAME_HEIGHT;
    gAhead.room = uint32(cameraRoom - rooms);
    gAhead.phase = uint32(gCausticsFrame);
    gRoomCaustics.phase = gCausticsFrame;
    render::roomsView(gAhead.camera, gAhead.view, gAhead.vp, gAhead.room);
    render::roomsSeen(false);
    render::frameNextWalked();
    gAheadWalked = true;
}

// While the camera is under water the dry rooms' faces take the colour tables of water's rooms, so that a wall
// going on above the surface keeps one colour (tools/pack_level.py wet_textures). A level texture's two tables
// trade places as the camera goes under or comes up, no list being made meanwhile.
static bool gTexturesWet;

static void texturesWater();

Room** renderWalk(Room* cameraRoom)
{
    static Room* visible[ROOMS_LISTED + 1];
    view(gSceneCamera, gSceneView);
    if (gMips) {
        mipsPick();
    }
    planeView(gSceneCamera, gSceneView, gSaveGame.flipped != 0);
    int32_t vp[4] = { viewport.x0, viewport.y0, viewport.x1, viewport.y1 };
    uint32_t room = uint32(cameraRoom - rooms);
    if (gAheadWalked && gAhead.room == room && gAhead.phase == uint32(gCausticsFrame) &&
        !memcmp(gAhead.camera, gSceneCamera, sizeof(gSceneCamera)) &&
        !memcmp(gAhead.view, gSceneView, sizeof(gSceneView)) && !memcmp(gAhead.vp, vp, sizeof(vp)))
    {
        render::roomsTake();
    }
    else
    {
        render::frameNextDrop();
        gRoomCaustics.phase = gCausticsFrame;
        render::roomsView(gSceneCamera, gSceneView, vp, room);
        render::roomsSeen();
    }
    gAheadWalked = false;
    gWalked = true;
    renderPoll();   // the last list up if VDP1 is done: the slave's faces may follow at once
    render::frameUnionClip(!planeLevel() || planeUnionClip());  // planes.txt says which plane levels keep it
    render::frameRoomsStart(!gListPending);  // the slave on them at once

    const render::RoomsContext &walk = render::roomsContext();
    int32 n = 0;
    for (int32 i = 0; i < walk.listed; i++)
    {
        const render::RoomSeen &s = walk.seen[i];
        if (s.dropped)
            continue;
        Room* room = rooms + s.room;
        room->clip = RectMinMax(s.window[0], s.window[1], s.window[2], s.window[3]);
        visible[n++] = room;
    }
    visible[n] = nullptr;
    return visible;
}

// The room the view is drawn from: the camera's, or if the eye is above or below that one, the room through one of its
// portals that holds the eye. The original looks the eye's room up from the one the camera makes for (moveRetail), so
// for a few ticks the eye can still be short of the room it is filed under: that room's portal faces away, and the
// room it is in wouldn't be drawn. The camera's own room stays the original's.
// A room's yTop and yBottom are its faces' (the packer's): one with a floor and no walls has no height by them, so
// what a room holds goes by its sectors.
__attribute__((noinline, section(".itemsight"))) static Room* roomSeenFrom(Room* room)
{
    const Camera &camera = playersExtra[0].camera;
    const int32 x = camera.view.pos.x, y = camera.view.pos.y + camera.shift, z = camera.view.pos.z;
    if (y >= room->info->yTop && y <= room->info->yBottom)
        return room;
    const Sector* own = room->getSector(x, z);
    if (own->floor != NO_FLOOR && y >= (own->ceiling << 8) && y <= (own->floor << 8))
        return room;
    const Portal* p = room->data.portals;
    for (const Portal* end = p + room->info->portalsCount; p < end; p++)
    {
        Room* next = rooms + p->roomIndex;
        const RoomInfo &info = *next->info;
        if (uint32(x - (info.x << 8)) >= uint32(info.xSectors << 10) ||
            uint32(z - (info.z << 8)) >= uint32(info.zSectors << 10))
            continue;
        const Sector* s = next->getSector(x, z);
        if (s->floor != NO_FLOOR && y >= (s->ceiling << 8) && y <= (s->floor << 8))
            return next;
    }
    return room;
}

// renderWalkAhead from the room the view will be drawn from.
__attribute__((noinline, section(".itemsight"))) void renderWalkAheadSeen(Room* cameraRoom)
{
    renderWalkAhead(roomSeenFrom(cameraRoom));
}

__attribute__((noinline, section(".unpause"))) static Room* roomSeenNext(Room* room);

// The walk, then the doors that swing into a room it lists while their own isn't, which would leave the picture with
// their room (MeshStore.reach): models of one node, which roomsItemSeen isn't asked about. A room's window is empty
// but between the walk and the draw of its things (Room::reset). No variable of its own: one would move the others.
__attribute__((noinline, section(".itemsight"))) Room** renderWalkDoors(Room* cameraRoom)
{
    if (gCameraWater != gTexturesWet) {
        texturesWater();
    }
    Room** visible = renderWalk(roomSeenNext(cameraRoom));
    const uint8* store = (const uint8*)osMeshStore();
    const uint32 reach = ((const render::MeshStore*)store)->reach;
    if (!reach)
        return visible;
    const uint16* d = (const uint16*)(store + reach);
    const uint32 count = d[1];
    int32 drawn = -1;
    d += 2 + 2 * d[0];
    for (const uint16* end = d + 2 * count; d < end; d += 2)
    {
        const Room &beyond = rooms[d[1]];
        ItemObj &item = items[d[0]];
        if (!beyond.clip.x1 || item.room->clip.x1 || d[0] == drawn || (item.flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE)
            continue;
        drawn = d[0];
        setViewport(beyond.clip);
        setPaletteIndex(ROOM_FLAG_WATER(item.room->info->flags) ? 1 : 0);
        item.draw();
    }
    return visible;
}

// The frame's items to pose. A door that swings into a room (MeshStore.reach) stands there while its own room, seen
// through a sliver of doorway, fades to black (rooms.h roomsFades): in view, the room beyond fades it if that is
// lighter. Only frames with a room fading look.
__attribute__((noinline, section(".itemsight"))) void render::poseUseDoors(const DrawList &list)
{
#ifdef PAL_BLEND
    for (uint32 i = 0; gTweenOn && i < list.itemCount; i++) {
        tweenPose(const_cast<PoseItem&>(list.items[i]));
    }
#endif
    poseUse(list);
    const uint8_t* fades = roomsFades();
    const uint8* store = (const uint8*)osMeshStore();
    const uint32 reach = ((const MeshStore*)store)->reach;
    if (!fades || !reach)
        return;
    const uint16* first = (const uint16*)(store + reach);
    const uint16* doors = first + 2 + 2 * first[0];
    const uint16* end = doors + 2 * first[1];
    uint32_t listed;
    const FaceRoom* jobs = roomsJobs(listed);
    for (uint32 i = 0; i < list.itemCount; i++)
    {
        PoseLight &light = list.lights[i];
        const uint32 own = fades[light.room];
        for (const uint16* d = doors; own && d < end; d += 2)
        {
            if (d[0] != list.items[i].item || fades[d[1]] >= fades[light.room])
                continue;
            for (uint32 k = 0; k < listed; k++)
            {
                if (jobs[k].room == d[1])
                {
                    light.room = uint8(d[1]);
                    break;
                }
            }
        }
    }
}

// --- the shaded copies of colour tables ----------------------------------------

// TR shade 0 (lit) .. 31 (dark) as a gouraud level (16 = colour unchanged:
// brighter from shade 15 down, darker from 16 up, in even steps to black, as
// the original), and as a VDP1 gouraud entry.
static uint8 gShadeLevel[32];
static uint16 gShadeGouraud[SHADE_PLAIN + 32];  // the meshes' and sprites' entries by quarter levels, then the plain
                                                // gouraud colours (faces.h CommandList.shadeGouraud)
#ifdef HUE_ROWS
static uint16* gHueMarks;       // on hue rows (faces.h HUE_MARK): the lists' in its place, its plain colours the same
#endif
static int32 gShadesFaded;      // the levels the ring's fade has them down (shadesFade)

// With the PlayStation's colours (gPs1Colours) the level's colour tables hold their colours as light
// PS1_BASE of 16 leaves them (tools/pack_level.py's BASE_LIGHT, 8 x that): that light adds nothing,
// each one above it a level more, and so below it down to PS1_KNEE. The lights under the knee share
// out what is left of the gouraud's dark half, so light 0 takes 16 off, as it does on the Saturn's
// colours: what stands in the dark goes to black.
#ifndef PS1_LIGHTING
#define PS1_LIGHTING 1      // the Makefile's: 0, the second set of levels has the Saturn's light
#endif
#define PS1_BASE    13
#define PS1_KNEE    4

static int32 shadeLevel(int32 shade)
{
    const int32 light = 31 - shade;
    if (!gPs1Colours || !PS1_LIGHTING)
        return light;
    if (light >= PS1_KNEE)
        return X_MIN(light + 16 - PS1_BASE, 31);
    return light * (PS1_KNEE + 16 - PS1_BASE) / PS1_KNEE;
}

// The objects' one curve with the PlayStation's light (tools/objectcurve.py --mean): the steps off at
// light 0 .. PS1_BASE whose mean brightness is the PlayStation's. One for them all, as a colour that two
// parts of a mesh share must be drawn alike on both.
static const uint8 kObjectCurve[PS1_BASE + 1] = { 22, 15, 13, 11, 9, 8, 6, 5, 4, 4, 3, 2, 1, 0 };

// Shade g's entry for a mesh or a sprite, now levels up.
static uint16 objectShade(int32 g, int32 now)
{
#if !defined(NO_REBASE) && !defined(NO_OBJECT_REBASE)
    if (gPs1Colours && PS1_LIGHTING)
    {
        const int32 light = 31 - g;
        int32 down = (light >= PS1_BASE ? -X_MIN(light - PS1_BASE, 15) : int32(kObjectCurve[light])) - now;
#ifdef OBJECT_CAP16
        down = X_MIN(down, 16);
#endif
        return down > 16 ? uint16(SHADE_DEEP | X_MIN(down, 31)) : uint16(X_MIN(16 - down, 31) * 1057);
    }
#endif
    return uint16(X_MAX(shadeLevel(g) + now, 0) * 1057);
}

// The object curve's steps off at a whole light (negative: brighter).
static int32 curveSteps(int32 light)
{
    return light >= PS1_BASE ? -X_MIN(light - PS1_BASE, 15) : int32(kObjectCurve[light]);
}

// Shade q's entry for a mesh or a sprite, by quarter levels (0 .. 127), now levels up. With the PlayStation's
// light a whole level's steps stand at its middle, shade 256 g + 128, and a quarter's middle, 64 q + 32, lies
// at g = q / 4 - 0.375 in those terms: its steps between its two nearest levels'. Else each level's own.
static uint16 objectShadeFine(int32 q, int32 now)
{
#if !defined(NO_REBASE) && !defined(NO_OBJECT_REBASE)
    if (gPs1Colours && PS1_LIGHTING)
    {
        const int32 eighths = X_CLAMP(2 * q - 3, 0, 31 * 8);
        const int32 g = eighths >> 3, part = eighths & 7;
        const int32 a = curveSteps(31 - g), b = curveSteps(31 - X_MIN(g + 1, 31));
        const int32 down = ((a * (8 - part) + b * part + 4) >> 3) - now;
        return down > 16 ? uint16(SHADE_DEEP | X_MIN(down, 31)) : uint16(X_MIN(16 - down, 31) * 1057);
    }
#endif
    return objectShade(q >> 2, now);
}

#ifdef HUE_ROWS
static void hueMarks()
{
    if (!gHueMarks)
        return;
    for (int32 q = 0; q < SHADE_PLAIN + 32; q++) {
        gHueMarks[q] = q < SHADE_PLAIN ? uint16(HUE_MARK | q) : gShadeGouraud[q];
    }
}

#endif
// Every shade's level and gouraud colour, now levels up (the ring's fade).
static void shadesBuild(int32 now)
{
    for (int32 g = 0; g < 32; g++)
    {
        const uint32 c = uint32(X_MAX(shadeLevel(g) + now, 0));
        gShadeLevel[g] = c;
        gShadeGouraud[SHADE_PLAIN + g] = (c << 10) | (c << 5) | c;
    }
    for (int32 q = 0; q < SHADE_PLAIN; q++) {
        gShadeGouraud[q] = objectShadeFine(q, now);
    }
#ifdef HUE_ROWS
    hueMarks();
#endif
}

static render::ShadeCache gShadeCaches[2] __attribute__((aligned(16)));    // the master's, the slave's

#ifdef VRAM_STUDY
// testing (issue 435, tools/vramstudy.py): each frame's use of VDP1 VRAM as its list was made, the last 256 kept
// for a driver to read (tools/perfsoak.py beside gPerfRing). Every level is given the shaded copies.
namespace render { extern uint32_t gTexturesRefused[4]; }
static uint32 gCopiesRefused[2];
static uint32 gDeepRefused[2];     // of them, darker than gouraud's 16 steps
struct VramFrame
{
    uint16 faces;               // commands in the list
    uint8 full, mip1, mip2;     // the room texture cache's slots drawn from, by pool
    uint8 uploads;              // textures sent to it
    uint8 refusedFull, refusedMip, refusedQueue;    // textures it had no slot for (all drawn from), or no upload room
    uint8 fullSlots;            // the full-res pool's slots this level
    uint16 copies[2];           // the master's and the slave's shaded copies drawn from
    uint16 deep[2];             // of them, darker than gouraud's 16 steps
    uint16 live[2];             // drawn from in this frame or the last: not to be replaced
    uint16 refused[2];          // copies wanted with both their slots live
    uint16 refusedDeep[2];      // of them, darker than gouraud's 16 steps: drawn 16 steps down at most that frame
};
extern VramFrame gVramRing[256] asm("_gVramRing");
extern uint32 gVramRingAt asm("_gVramRingAt");
VramFrame gVramRing[256];
uint32 gVramRingAt;

static void vramStudyFrame()
{
    VramFrame &f = gVramRing[gVramRingAt & 255];
    f.faces = uint16(gStats.faces);
    const render::DetailSlot* slots = render::texturesSlots();
    const uint32 frame = render::gRoomTextures.frame;
    uint32 used[3] = {};
    for (uint32 i = 0; i < DETAIL_SLOTS; i++)
    {
        if (slots[i].frame == frame)
            used[i < DETAIL_FULL_SLOTS ? 0 : i < DETAIL_FULL_SLOTS + DETAIL_MIP_SLOTS ? 1 : 2]++;
    }
    f.full = uint8(used[0]);
    f.mip1 = uint8(used[1]);
    f.mip2 = uint8(used[2]);
    f.uploads = uint8(render::gFrameTextures.count);
    f.refusedFull = uint8(X_MIN(render::gTexturesRefused[0], 255u));
    f.refusedMip = uint8(X_MIN(render::gTexturesRefused[1] + render::gTexturesRefused[2], 255u));
    f.refusedQueue = uint8(X_MIN(render::gTexturesRefused[3], 255u));
    memset(render::gTexturesRefused, 0, sizeof(render::gTexturesRefused));
    f.fullSlots = uint8(detailFullSlots());
    for (int32 c = 0; c < 2; c++)
    {
        const render::ShadeCache &cache = gShadeCaches[c];
        uint32 copies = 0, deep = 0, live = 0;
        for (int32 i = 0; i < 256; i++)
        {
            if (!cache.keys[i])
                continue;
            if (cache.frames[i] == cache.frame)
            {
                copies++;
                deep += cache.keys[i] >> 31;
            }
            live += cache.frames[i] + 1 >= cache.frame;
        }
        f.copies[c] = uint16(copies);
        f.deep[c] = uint16(deep);
        f.live[c] = uint16(live);
        f.refused[c] = uint16(X_MIN(gCopiesRefused[c], 0xFFFFu));
        f.refusedDeep[c] = uint16(X_MIN(gDeepRefused[c], 0xFFFFu));
        gCopiesRefused[c] = 0;
        gDeepRefused[c] = 0;
    }
    gVramRingAt++;
}
#endif

// A copy for the key, in the pair of slots holding index whose copy was drawn
// longest ago, unless both are drawn this frame or the last (VDP1 may be
// drawing that one): its table address / 8, or 0. The copies hold for the
// level: their tables come with it, and the inventory's item textures never
// reach them (tools/pack_level.py vram_check). Forgetting them in play would
// let this write over those VDP1 is drawing from.
#ifdef DEEP_STATS
namespace render { extern "C" { extern volatile uint32_t gDeepStats[2][8]; extern const ShadeCache* gStatMaster; } }
#endif
static uint32_t shadeTableMiss(render::ShadeCache* cache, uint32_t key, uint32_t index)
{
#ifdef DEEP_STATS
    render::gStatMaster = &gShadeCaches[0];
    render::gDeepStats[cache == &gShadeCaches[0] ? 0 : 1][4]++;
#endif
    uint32 a = index & ~1;
    uint32 drawnA = cache->frames[a];
    uint32 drawnB = cache->frames[a + 1];
    index = drawnB < drawnA ? a + 1 : a;
    if (X_MIN(drawnA, drawnB) + 2 > cache->frame)
    {
#ifdef DEEP_STATS
        render::gDeepStats[cache == &gShadeCaches[0] ? 0 : 1][5]++;
#endif
#ifdef VRAM_STUDY
        gCopiesRefused[cache == &gShadeCaches[0] ? 0 : 1]++;
        gDeepRefused[cache == &gShadeCaches[0] ? 0 : 1] += key >> 31;
#endif
        return 0;
    }
    cache->keys[index] = key;
    cache->frames[index] = cache->frame;

    uint32 g = key & 0x7FFF;
    int32 dr = int32(g & 31) - 16;
    int32 dg = int32((g >> 5) & 31) - 16;
    int32 db = int32((g >> 10) & 31) - 16;
    if (key & 0x80000000) {
        dr = dg = db = -int32(key & 31);    // faces.cpp darkenedCopy: past gouraud's 16 steps
    }
    const volatile uint16* src = (const volatile uint16*)(VDP1_VRAM + ((key >> 15) & 0xFFFF) * 8);
    uint32 table = cache->vram + index * SHADE_TABLE_SIZE;
    volatile uint16* dst = (volatile uint16*)(VDP1_VRAM + table);
    for (int32 i = 0; i < 16; i++)
    {
        uint32 c = src[i];
        int32 r = X_CLAMP(int32(c & 31) + dr, 0, 31);
        int32 gr = X_CLAMP(int32((c >> 5) & 31) + dg, 0, 31);
        int32 b = X_CLAMP(int32((c >> 10) & 31) + db, 0, 31);
        dst[i] = (c & 0x8000) | (b << 10) | (gr << 5) | r;
    }
    return table >> 3;
}

// --- the level --------------------------------------------------------------

// The draw order hints (saturn/depth_hints.txt), the level's in hints.h's
// layout.
typedef render::DepthHint DepthHint;
enum DepthHintKind { DEPTH_HINT_ITEM, DEPTH_HINT_STATIC };
#include "depth_hints.h"     // ... and its things under the floor on VDP2 (underThing)

// A room's sprite (retail's plants), left out where the floor on VDP2 hides it (depth_hints.txt "sprites"). After
// all the other code (saturn.ld), in renderSprite's place in drawRoomObjects: no code that runs each frame moved.
__attribute__((noinline, section(".itemsight")))
void renderRoomSprite(int32 vx, int32 vy, int32 vz, int32 vg, int32 index, bool room)
{
    const vec3i &c = gCameraViewPos;
    for (const UnderSprites* u = gUnderSprites; u < gUnderSprites + sizeof(gUnderSprites) / sizeof(gUnderSprites[0]); u++)
    {
        if (u->room != gObjectsRoom || u->level != gLevelID || gUnderY == 0x7FFFFFFF || c.y >= gUnderY - 2)
            continue;
        // it faces the camera, and leans as far as the camera looks up or down
        const Sprite &s = level.sprites[index];
        const int32 across = X_MAX(X_MAX(abs(s.l), abs(s.r)), X_MAX(abs(s.t), abs(s.b))) + UNDER_SLACK;
        const int32 x = vx - c.x, y = vy - c.y, z = vz - c.z;
        const int32 lo[3] = { x - across, y + X_MIN(s.t, 0) - UNDER_SLACK, z - across };
        const int32 hi[3] = { x + across, y + X_MAX(s.b, 0) + UNDER_SLACK, z + across };
        if (underBox(lo, hi, u->first, u->count))
            return;     // the floor hides it
    }
    renderSprite(vx, vy, vz, vg, index, room);
}

#define MAX_LEVEL_HINTS 32
static DepthHint gLevelHints[MAX_LEVEL_HINTS];

// The solid boxes (saturn/occluders.txt), the level's.
struct Occluder
{
    uint8 level;
    render::SolidBox box;
};
#include "occluders.h"

#define MAX_LEVEL_BOXES 32
static render::SolidBox gLevelBoxes[MAX_LEVEL_BOXES];

// The walk's and the pose's tables of the level's rooms, in high work RAM:
// each room as the walk reads it, the portals and lights gathered (each
// room's from its first), each room's geometry (its faces' and vertices'
// addresses: rgeo is none), each room's ambient and lights.
static render::RoomLevel* gRoomLevel;
static Portal* gPortals;
static Light* gLights;
static render::RoomGeometry* gGeometry;
static render::RoomLights* gRoomLights;
static uint32 gModelNodes[MAX_MODELS];
static uint32 gModelDrawn[MAX_MODELS];

static render::Vertex gVertices[MAX_VERTICES] __attribute__((aligned(16)));

#ifdef TICK_REPLAY
render::StreamStats gStreamPast[24];
int32 gStreamPastCount;
#endif

// High work RAM for the rooms' vertices and faces a view wants (renderer/roomstream.h)
#ifndef ROOM_STREAM_BYTES
#define ROOM_STREAM_BYTES   (48 * 1024)
#endif
static render::FrameLevel gFrameLevel;

static __attribute__((noinline, section(".itemsight"))) void texturesWater()
{
    gTexturesWet = gCameraWater;
#ifdef HUE_ROWS
    if (render::gHue.byShade)
        return;     // dry rooms' tables hold palette numbers there, water's colours
#endif
    render::frameNextDrop();
    slaveWait();
    gAheadWalked = false;
    const render::ShadeRebase &r = render::gShadeRebase;
    for (int32 i = 0; i < X_MIN(int32(gFrameLevel.roomTextures), MAX_ROOM_TEXTURES); i++)
    {
        Texture &t = level.textures[i];
        if (!t.pad)
            continue;
        const uint16 table = t.pad;
        t.pad = t.colr;
        t.colr = table;
        render::RoomMaterial &m = render::gRoomMaterials[i];
        m.w1 = (m.w1 & 0xFFFF0000) | table;
        const uint32 slot = (table - r.base8) / 4;
        if (slot < r.slots) {
            render::gRebaseShadeOf[i] = r.classes + r.classOf[slot] * ROOM_SHADES;
        }
    }
}

// The shadows' material in the level's mesh store (tools/facepack.py packs it a black polygon drawn
// every other pixel, VDP1's mesh): retail's is the polygon whole.
void renderShadows()
{
    render::Material* m = (render::Material*)gFrameLevel.materials;
    if (m) {
        m[MAT_SHADOW].w1 = gShadowsOriginal ? m[MAT_SHADOW].w1 & ~(uint32(PMOD_MESH) << 16)
                                            : m[MAT_SHADOW].w1 | uint32(PMOD_MESH) << 16;
    }
}

static void* highAlloc(uint32 bytes)
{
    void* p = osHighAlloc(bytes);
    if (!p)
    {
        crashLog("HIGHRAM", bytes);
        while (1);  // TODO error screen
    }
    return p;
}

static void* highAllocDsp(uint32_t bytes)
{
    return osHighAlloc(bytes);
}

// Whether a face of room texture t shows at the fog's floor, in any frame of its animation:
// shade 31 takes 16 off each channel, which leaves a bright texel grey (roomsDarkInit).
static bool seenAtFloor(uint32 t)
{
    if (t >= MAX_ROOM_TEXTURES || (render::gRoomMaterials[t].skip >> 2) > 31)
        return true;
    const uint16* ranges = level.animTexData;
    for (int32 n = *ranges++; n > 0; n--)
    {
        const int32 count = *ranges++ + 1;
        bool in = false, seen = false;
        for (int32 k = 0; k < count; k++)
        {
            in |= ranges[k] == t;
            seen |= ranges[k] >= MAX_ROOM_TEXTURES || (render::gRoomMaterials[ranges[k]].skip >> 2) > 31;
        }
        if (in && seen)
            return true;
        ranges += count;
    }
    return false;
}

// Where a room's brightest vertex has reached the fog's floor (shade 31, one
// step a 256 units from FOG_MIN), water's caustics lifting it up to 3 steps;
// no such place for a room with a face that shows there.
LEVEL_START static uint16 roomBlack(const Room &room)
{
    for (int32 k = 0; k < room.info->quadsCount; k++)
    {
        if (seenAtFloor(room.data.quads[k].flags & 0x3FFF))
            return 0;
    }
    for (int32 k = 0; k < room.info->trianglesCount; k++)
    {
        if (seenAtFloor(room.data.triangles[k].flags & 0x3FFF))
            return 0;
    }
    int32 brightest = 31 << SHADE_FINE;
    for (int32 i = 0; i < room.info->verticesCount; i++) {
        brightest = X_MIN(brightest, int32(room.data.vertices[i].g));
    }
    if (ROOM_FLAG_WATER(room.info->flags)) {
        brightest = X_MAX(brightest - (3 << SHADE_FINE), 0);
    }
    return uint16(FOG_MIN + (31 - (brightest >> SHADE_FINE)) * 256);
}

// What can't show from some boxes in the level (tools/viewfaces.py), null for none.
static render::ViewFaces* viewFaces()
{
    const render::MeshStore* store = (const render::MeshStore*)osMeshStore();
    return store->index < sizeof(render::MeshStore) || !store->view ? NULL : (render::ViewFaces*)((uint8*)store + store->view);
}

// Which room has the geometry of each room whose hidden faces are listed.
static void viewRooms()
{
    render::ViewFaces* v = viewFaces();
    for (uint32 k = 0; v && k < v->rooms; k++)
    {
        render::ViewRoom &r = uncached((render::ViewRoom*)((uint8*)v + v->roomsAt))[k];
        r.room = NO_VIEW_ROOM;
        for (int32 i = 0; i < level.roomsCount; i++)
        {
            if (rooms[i].info == level.roomsInfo + r.data) {
                r.room = i;
            }
        }
    }
}

// Whether the rooms stand swapped with their alternates: the file has a room's own geometry before the one it
// swaps with or after, so a pair's order says so.
static bool roomsSwapped()
{
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        if (rooms[i].alternateRoom != NO_ROOM)
            return rooms[i].info > rooms[rooms[i].alternateRoom].info;
    }
    return false;
}

static bool gTablesSwapped;     // as the rooms stood when the tables were made

// The rooms' tables from rooms[] as they stand.
LEVEL_START static void roomTables()
{
    gTablesSwapped = roomsSwapped();
    uint32 portals = 0, lights = 0;
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        const Room &room = rooms[i];
        const RoomInfo* info = room.info;
        render::RoomLevel &r = gRoomLevel[i];
        r.x = info->x;
        r.z = info->z;
        r.yTop = info->yTop;
        r.flags = info->flags;
        r.portals = info->portalsCount;
        r.vertices = info->verticesCount;
        r.black = roomBlack(room);
        r.first = portals;
        render::verticesRoomReach(i, (const render::RoomVertex*)room.data.vertices, info->verticesCount);
        memcpy(gPortals + portals, room.data.portals, info->portalsCount * sizeof(Portal));
        portals += info->portalsCount;

        render::RoomLights &l = gRoomLights[i];
        l.ambient = info->ambient;
        l.lights = info->lightsCount;
        l.pad = 0;
        l.first = lights;
        memcpy(gLights + lights, room.data.lights, info->lightsCount * sizeof(Light));
        lights += info->lightsCount;

        render::RoomGeometry &g = gGeometry[i];
        g.quads = uint32(room.data.quads);
        g.triangles = uint32(room.data.triangles);
        g.points = uint32(room.data.vertices);
        const uint16* after = (const uint16*)(room.data.sprites + info->spritesCount);
        g.quadsCount = info->quadsCount - after[0] - after[2];
        g.trianglesCount = info->trianglesCount - after[1];
        for (int32 k = 0; k < 6; k++) {
            g.facing[k] = info->facing[k];
        }
        g.water = after[0] | after[1] | after[2] | after[3] ? uint32(after) : 0;
    }
    render::roomsPortalsPrepare(gPortals, portals);

    viewRooms();
}

// A room's vertices and faces where the level's file holds them (low work RAM), for the copies kept in
// high work RAM while a view wants them (renderer/roomstream.h).
static void roomSource(uint32_t i, render::StreamSource &s)
{
    const Room &room = rooms[i];
    const RoomInfo* info = room.info;
    s.points = room.data.vertices;
    s.quads = room.data.quads;
    s.triangles = room.data.triangles;
    s.pointCount = info->verticesCount;
    s.quadCount = info->quadsCount;
    s.triangleCount = info->trianglesCount;
    s.yBottom = info->yBottom;
    s.xSectors = info->xSectors;
    s.zSectors = info->zSectors;
    s.pair = room.alternateRoom != NO_ROOM;
}

#if defined(HW_LOG) || defined(TICK_REPLAY)
void renderStreamStats(uint32 out[6])
{
    const render::StreamStats &s = *uncached(&render::gStreamStats);
    out[0] = s.held;
    out[1] = s.most;
    out[2] = s.copied;
    out[3] = s.waits;
    out[4] = s.over;
    out[5] = s.gaps;
}
#endif

static void __attribute__((noinline)) swapBytes(void* a, void* b, int32 bytes)
{
    uint8* p = (uint8*)a;
    uint8* q = (uint8*)b;
    while (bytes-- > 0) {
        X_SWAP(*p++, *q++);
    }
}

// What the tables hold of a room goes with its geometry, so two rooms that swapped swap theirs: making them
// again goes over every face of the level, seven vertical blanks in Natla's Mines (issue 485).
// (before the level's tables are made, they are made flipped)
void renderRoomsFlipped()
{
    if (gRoomLevel && gTablesSwapped != roomsSwapped())
    {
        gTablesSwapped = !gTablesSwapped;
        for (int32 i = 0; i < level.roomsCount; i++)
        {
            const int32 alt = rooms[i].alternateRoom;
            if (alt == NO_ROOM)
                continue;
            swapBytes(&gRoomLevel[i], &gRoomLevel[alt], sizeof(render::RoomLevel));
            swapBytes(&gRoomLights[i], &gRoomLights[alt], sizeof(render::RoomLights));
            swapBytes(&gGeometry[i], &gGeometry[alt], sizeof(render::RoomGeometry));
            swapBytes(render::gRoomReach[i], render::gRoomReach[alt], 3);
        }
        viewRooms();
        render::streamChanged();
    }
}

void renderTexturesShifted()
{
    render::frameTexturesShifted(level.animTexData);
}

#ifdef HW_LOG
void renderHideWith(RenderHide hide)
{
    render::roomsHideWith(hide);
}

bool renderRoomFilled(int32 room)
{
    return gRoomLevel[room].flags & ROOM_EMPTY;
}

int32 renderListCopy(uint16_t* out, int32 max)
{
    return render::roomsListCopy(out, max);
}

void renderPaintRoom(int32 room)
{
    render::framePaintRoom(room);
}

static bool gHolesShown;

void renderHolesShown(bool shown)
{
    gHolesShown = shown;
    render::frameFillColour(shown ? RGB(31, 0, 31) : 0);
}
#endif

// A face no brighter than this of 31 at its brightest can't be seen: a plain black polygon
// will do (faces.h RoomMaterial.skip), still hiding what it hides.
#define DARK_LIMIT  3
#ifdef HUE_ROWS
#define HUE_DARK_LIMIT 4       // on hue rows, where a wall keeps its picture further into the dark: of 248
#endif

// From the colour tables as VDP1's memory has them, every mip level's: the shade from
// which each room texture's faces are that dark. A half-transparent one darkens what's
// behind it however dark it is, so it stays.
// Each room texture's shades with the PlayStation's light (faces.h ShadeRebase, OPEN_ISSUES 398). Light
// PS1_BASE leaves a colour table as it is, each light above it is a level brighter; below it, the steps
// to take off every channel that put the texels nearest what the PlayStation's multiply and dither
// draw (rebaseCurve). Textures with the same shades share a table.
static int32 rebaseClasses;

// Levels whose room textures all fade by one curve, so a colour two of them share is drawn alike on
// both sides of a joint: the steps off at light 0 .. PS1_BASE (tools/planepack.py LEVEL_CURVES, the same).
static const struct { LevelID level; uint8 curve[PS1_BASE + 1]; } gLevelCurves[] = {
    { LVL_TR1_1, { 27, 22, 17, 13, 9, 6, 5, 4, 4, 3, 2, 1, 1, 0 } },
};

static const uint8* levelCurve()
{
#ifndef NO_HAND_CURVES
    for (uint32 i = 0; i < sizeof(gLevelCurves) / sizeof(gLevelCurves[0]); i++) {
        if (gLevelCurves[i].level == gLevelID)
            return gLevelCurves[i].curve;
    }
#endif
    return NULL;
}

// What the PlayStation draws a channel of v (of 31) as under light l of PS1_BASE, in 1/16 steps: the
// mean over its dither's 16 pixels.
static int32 ps1Channel(int32 v, int32 l)
{
    static const int8 dither[16] = { -4, 0, -3, 1, 2, -2, 3, -1, -3, 1, -4, 0, 3, -1, 2, -2 };
    const int32 lit = v * 8 * l / PS1_BASE;
    int32 sum = 0;
    for (int32 i = 0; i < 16; i++) {
        sum += X_MAX(lit + dither[i], 0) >> 3;
    }
    return sum;
}

// The steps off at light 0 .. PS1_BASE for a texture of these colours used counts[c] times: the least
// squared difference from the PlayStation's brightness as the eye sees it (luma, 77 150 29 of 256), texel
// by texel with its dither, never lighter as the light falls (tools/planepack.py rebase_curve, the same).
LEVEL_START static void rebaseCurve(const uint16 (*ps1)[32], const uint16* colours, const uint32* counts, uint8* curve)
{
    static const int32 luma[3] = { 77, 150, 29 };
    uint32 total = 0;
    for (int32 c = 0; c < 16; c++) {
        total += counts[c];
    }
    int32 rgb[16][3], weight[16], n = 0, top = 0;
    for (int32 c = 0; c < 16; c++)
    {
        if (!counts[c])
            continue;
        for (int32 k = 0; k < 3; k++)
        {
            rgb[n][k] = (colours[c] >> (5 * k)) & 31;
            top = X_MAX(top, rgb[n][k]);
        }
        weight[n++] = int32(counts[c] * 256 / total);
    }
    int32 last = 0;
    curve[PS1_BASE] = 0;
    for (int32 l = PS1_BASE - 1; l >= 0; l--)
    {
        int32 want[16];
        for (int32 i = 0; i < n; i++) {
            want[i] = luma[0] * ps1[l][rgb[i][0]] + luma[1] * ps1[l][rgb[i][1]] + luma[2] * ps1[l][rgb[i][2]];
        }
        uint32 least = 0xFFFFFFFF;
        for (int32 d = last, first = last; d <= X_MAX(top, first); d++)
        {
            uint32 err = 0;
            for (int32 i = 0; i < n; i++)
            {
                const int32 sat = (luma[0] * X_MAX(rgb[i][0] - d, 0) + luma[1] * X_MAX(rgb[i][1] - d, 0) +
                                   luma[2] * X_MAX(rgb[i][2] - d, 0)) * 16;
                const int32 diff = (sat - want[i]) >> 8;
                err += uint32(weight[i]) * uint32(diff * diff);
            }
            if (err < least)
            {
                least = err;
                last = d;
            }
        }
        curve[l] = uint8(last);
    }
}

// A dark rock's (tools/pack_level.py DARK_ROCK): its table holds its colours at light ROCK_BASE, and its steps
// off, below 0 a level brighter each, are fitted so at every light, as a level added to all of them past the
// base would turn its black grey (tools/planepack.py rock_adds, the same).
#define TEX_ATTR_DARK_ROCK  0x0800
#define ROCK_BASE           16

LEVEL_START static void rockCurve(const uint16* colours, const uint32* counts, int8* curve)
{
    static const int32 luma[3] = { 77, 150, 29 };
    static const int8 dither[16] = { -4, 0, -3, 1, 2, -2, 3, -1, -3, 1, -4, 0, 3, -1, 2, -2 };
    uint32 total = 0;
    for (int32 c = 0; c < 16; c++) {
        total += counts[c];
    }
    int32 last = -15;
    for (int32 l = 31; l >= 0; l--)
    {
        int32 want[16];
        for (int32 c = 0; c < 16; c++)
        {
            want[c] = 0;
            for (int32 k = 0; k < 3; k++)
            {
                const int32 lit = ((colours[c] >> (5 * k)) & 31) * 8 * l / ROCK_BASE;
                int32 sum = 0;
                for (int32 i = 0; i < 16; i++) {
                    sum += X_CLAMP(lit + dither[i], 0, 255) >> 3;
                }
                want[c] += luma[k] * sum;
            }
        }
        uint32 least = 0xFFFFFFFF;
        for (int32 d = last; d < 32; d++)
        {
            uint32 err = 0;
            for (int32 c = 0; c < 16; c++)
            {
                int32 seen = 0;
                for (int32 k = 0; k < 3; k++) {
                    seen += luma[k] * X_CLAMP(((colours[c] >> (5 * k)) & 31) - d, 0, 31);
                }
                const int32 diff = (seen * 16 - want[c]) >> 8;
                err += (counts[c] * 256 / total) * uint32(diff * diff);
            }
            if (err < least)
            {
                least = err;
                last = d;
            }
        }
        curve[l] = int8(last);
    }
    curve[32] = curve[31];
}

// What a table k steps down is off by over the texels: at a corner as lit as the texture, where the
// gouraud lifts the channels the table took to 0, and at one hi steps down, past what it can darken.
static uint32 pickLight(const uint32* counts, int32 k)
{
    uint32 err = 0;
    for (int32 v = 0; v < k; v++) {
        err += counts[v] * uint32(k - v);
    }
    return err;
}

static uint32 pickDark(const uint32* counts, int32 k, int32 hi)
{
    uint32 err = 0;
    for (int32 v = k + 17; v < 32; v++) {
        err += counts[v] * uint32(v - k - 16 - X_MAX(v - hi, 0));
    }
    return err;
}

// The table for each darkest corner: the larger of the two errors the least.
LEVEL_START static void rebasePicks(const uint32* counts, uint8* picks)
{
    int32 k = 0;
    for (int32 i = 0; i < REBASE_PICKS; i++)
    {
        const int32 hi = i + 17;
        while (k < hi - 16 && k < 15 && pickDark(counts, k, hi) > pickLight(counts, k + 1)) {
            k++;
        }
        picks[i] = uint8(k);
    }
}

#ifdef FINE_LIGHT
namespace render { void facesStepShades(); }
#endif
static_assert(REBASE_TEXTURES == MAX_ROOM_TEXTURES, "a room texture's shades by its material");
#ifdef VRAM_STUDY
// testing (issue 435): how the level's room textures came out of rebaseInit, for a driver to read
struct RebaseReport
{
    uint32 materials, rebased, noTexels, outOfTables, outOfRam, pastSlots, off, classes;
};
extern RebaseReport gRebaseReport asm("_gRebaseReport");
RebaseReport gRebaseReport;
#define REBASE_REPORT(field) (gRebaseReport.field++)
#else
#define REBASE_REPORT(field) ((void)0)
#endif
LEVEL_START static void rebaseInit(uint32 count)
{
#ifdef VRAM_STUDY
    memset(&gRebaseReport, 0, sizeof(gRebaseReport));
    gRebaseReport.materials = count;
#endif
    render::ShadeRebase &r = render::gShadeRebase;
    const render::Texture* textures = (const render::Texture*)level.textures;
    uint32 lo = 0xFFFF, hi = 0;
    for (uint32 i = 0; i < count; i++)
    {
        const render::RoomMaterial &m = render::gRoomMaterials[i];
        if (((m.w1 >> 16) & 0x3F) != (PMOD_LUT16 | PMOD_GOURAUD))
            continue;
        lo = X_MIN(lo, m.w1 & 0xFFFF);
        hi = X_MAX(hi, X_MAX(m.w1 & 0xFFFF, uint32(textures[i].pad)));
    }
#ifdef FINE_LIGHT
    render::facesStepShades();     // near pieces' shades, whichever lighting: rebased or not
#endif
    r.slots = 0;
#ifdef FINE_LIGHT
    // each level's tables in high work RAM, one after another as the level has them
    uint16* tables = (uint16*)osHighAlloc(ROOM_SHADES * 2);
    r.classes = tables;
#define CLASS(c) (tables + (c) * ROOM_SHADES)
#else
    r.classes = &render::gRebaseClasses[0][0];
#define CLASS(c) (render::gRebaseClasses[c])
#endif
    r.classOf = render::gRebaseClassOf;
    rebaseClasses = 0;
    for (uint32 i = 0; i < REBASE_TEXTURES; i++) {
        render::gRebaseShadeOf[i] = r.global;     // the level's, as without the rebase
    }
#ifdef NO_REBASE
    return;
#endif
#ifdef HUE_ROWS
    if (lo > hi || !gPs1Colours || !PS1_LIGHTING || render::gHue.byShade)
#else
    if (lo > hi || !gPs1Colours || !PS1_LIGHTING)
#endif
    {
        REBASE_REPORT(off);
        return;
    }
    static uint16 ps1[PS1_BASE][32];
    for (int32 l = 0; l < PS1_BASE; l++)
    {
        for (int32 v = 0; v < 32; v++) {
            ps1[l][v] = uint16(ps1Channel(v, l));
        }
    }
    r.base8 = lo;
    const uint32 slots = X_MIN((hi - lo) / 4 + 3, uint32(REBASE_SLOTS));
    memset(render::gRebaseClassOf, 0, sizeof(render::gRebaseClassOf));
    // class 0: the level's shades, for a slot no texture has
    for (int32 s = 0; s < ROOM_SHADES; s++) {
        CLASS(0)[s] = gShadeGouraud[SHADE_PLAIN + (s >> SHADE_FINE)];
    }
    rebaseClasses = 1;
    for (uint32 i = 0; i < count; i++)
    {
        const render::RoomMaterial &m = render::gRoomMaterials[i];
        if (((m.w1 >> 16) & 0x3F) != (PMOD_LUT16 | PMOD_GOURAUD))
            continue;
        if (!textures[i].reserved)
        {
            REBASE_REPORT(noTexels);
            continue;
        }
        uint16 colours[16];
        const volatile uint16* table = (const volatile uint16*)(VDP1_VRAM + (m.w1 & 0xFFFF) * 8);
        for (int32 c = 0; c < 16; c++) {
            colours[c] = table[c];
        }
        // the full-res texture's 4-bit texels: four quadrants of w x h
        const uint32 w = (textures[i].size >> 8) * 8, h = textures[i].size & 0xFF;
        const uint8* texels = detailTexels(textures[i].reserved - 1);
        uint32 counts[16] = {};
        for (uint32 b = 0; b < 2 * w * h; b++)
        {
            counts[texels[b] >> 4]++;
            counts[texels[b] & 15]++;
        }
        const uint8* curve = levelCurve();
        uint8 own[PS1_BASE + 1];
        uint32 channels[32] = {};
        for (int32 c = 0; c < 16; c++)
        {
            for (int32 k = 0; k < 15; k += 5) {
                channels[(colours[c] >> k) & 31] += counts[c];
            }
        }
        if (!curve)
        {
            rebaseCurve(ps1, colours, counts, own);
            curve = own;
        }
        const bool rock = textures[i].attr & TEX_ATTR_DARK_ROCK;
        int8 rocks[33];
        if (rock) {
            rockCurve(colours, counts, rocks);
        }
        uint16 shades[ROOM_SHADES];
        for (int32 s = 0; s < ROOM_SHADES; s++)
        {
#ifdef FINE_LIGHT
            const int32 q = 1 << SHADE_FINE, fine = X_MAX(31 * q - s, 0), light = fine >> SHADE_FINE, part = fine & (q - 1);
            const int32 d = rock ? (rocks[light] * (q - part) + rocks[light + 1] * part + q / 2) >> SHADE_FINE
                          : light >= PS1_BASE ? -X_MIN((fine - PS1_BASE * q + q / 2) >> SHADE_FINE, 15)
                                              : (curve[light] * (q - part) + curve[light + 1] * part + q / 2) >> SHADE_FINE;
#else
            const int32 light = 31 - s;
            const int32 d = rock ? rocks[light] : light >= PS1_BASE ? -X_MIN(light - PS1_BASE, 15) : int32(curve[light]);
#endif
            shades[s] = d > 16 ? uint16(SHADE_DEEP | d) : uint16((16 - d) * 1057);
        }
        int32 cls = 0;
        uint8 picks[REBASE_PICKS];
        rebasePicks(channels, picks);
        while (cls < rebaseClasses && (memcmp(CLASS(cls), shades, sizeof(shades)) ||
                                       memcmp(render::gRebasePicks[cls], picks, sizeof(picks)))) {
            cls++;
        }
        if (cls == rebaseClasses)
        {
            if (rebaseClasses == REBASE_CLASSES)
            {
                REBASE_REPORT(outOfTables);
                continue;       // out of tables: the level's shades
            }
#ifdef FINE_LIGHT
            if (!osHighAlloc(sizeof(shades)))
            {
                REBASE_REPORT(outOfRam);
                continue;       // out of high work RAM: the level's shades
            }
#endif
            memcpy(CLASS(cls), shades, sizeof(shades));
            memcpy(render::gRebasePicks[cls], picks, sizeof(picks));
            rebaseClasses++;
        }
        const uint32 slot = ((m.w1 & 0xFFFF) - lo) / 4;
        if (slot < slots) {
            REBASE_REPORT(rebased);
        } else {
            REBASE_REPORT(pastSlots);
        }
        for (int32 level = 0; level <= m.mips && slot + level < slots; level++) {
            render::gRebaseClassOf[slot + level] = uint8(cls);
        }
    }
#ifdef VRAM_STUDY
    gRebaseReport.classes = rebaseClasses;
#endif
#ifdef FINE_COMPACT
    render::facesCompactInit(rebaseClasses);
#endif
    crashLog("REBASE", (rebaseClasses << 16) | slots);
    // a table only the camera under water takes (texturesWater) goes by its texture's class: no more RAM for it
    for (uint32 i = 0; i < count; i++)
    {
        const uint32 slot = ((render::gRoomMaterials[i].w1 & 0xFFFF) - lo) / 4, under = (textures[i].pad - lo) / 4;
        for (uint32 level = 0; textures[i].pad && level < 3 && under + level < slots; level++)
        {
            if (!render::gRebaseClassOf[under + level]) {
                render::gRebaseClassOf[under + level] = render::gRebaseClassOf[slot + level];
            }
        }
    }
    // each texture's shades by its material, as its colour table's slot gives them (facesroom.s)
    for (uint32 i = 0; i < count; i++)
    {
        const uint32 slot = ((render::gRoomMaterials[i].w1 & 0xFFFF) - lo) / 4;
        if (slot < slots)
            render::gRebaseShadeOf[i] = CLASS(render::gRebaseClassOf[slot]);
    }
#undef CLASS
    r.slots = slots;
}

#ifdef HUE_ROWS
// Hue rows (faces.h HueShading, tools/huerows.py): a level whose room colour tables hold palette
// numbers. VDP2 reads them as sprite type 4 from colour RAM in its 1024-colour mode, 8 bits a channel,
// and darkens those pixels (priority register 1, at priority 5) by their ratio bits' strength: a mix with
// the line colour screen, black, inserted under the sprites. Other pixels, RGB ones among them, stay at
// priority 6 and aren't mixed. The rows, step codes and copies' distances come in a block at the
// end of the level's textures, which goes once read (os.cpp osLoadLevel).
struct HueBlock                             // tools/huerows.py block
{
    uint32 magic[4];
    uint32 rgb, fine;                       // the copies' distances, 8 bytes each
    uint8 codes[ROOM_SHADES];               // each room shade's step code
    uint32 rows[1024];                      // CRAM, 0x00BBGGRR
};
#define SPCTL_TYPE4         0x0004      // sprite type 4: PR 14-13, CC 12-10, DC 9-0
#define SPCTL_CALC_PRI5     0x1500      // colour calculation where the priority number is 5
#define CCCTL_SPCCEN        0x0040      // colour calculation on sprites, by ratio, the top image's
#define LNCLEN_SPLCEN       0x0020      // the line colour screen inserted under the sprites
#define LNCLEN_R0LCEN       0x0010      // ... and under the plane
#define CCCTL_R0CCEN        0x0010
#define LINE_COLOUR_ADDR    0x7FFFC     // its table, a word: CRAM 0, black; before the back screen's colour
#define VDP2_CCRS(n)        REG16(0x25F80100 + 2 * (n))

static struct { bool on; uint8 captured; uint32 rgb, fine; uint8 codes[ROOM_SHADES]; } gHueLoaded;   // the loaded level's, its colours in CRAM

uint32 renderHueLoaded(uint32 texSize)
{
    gHueLoaded.on = false;
    const volatile HueBlock* b = (const volatile HueBlock*)(VDP1_VRAM + VRAM_TEX_BASE + texSize - sizeof(HueBlock));
    if (texSize < sizeof(HueBlock) || b->magic[0] != 0x48554532 || b->magic[1] != 0x524F5753 ||
        b->magic[2] != 0x5A5A1234 || b->magic[3] != 0xC3C3A5A5)
        return texSize;
    gHueLoaded.on = true;
    gHueLoaded.rgb = b->rgb;
    gHueLoaded.fine = b->fine;
    for (int32 s = 0; s < ROOM_SHADES; s++) {
        gHueLoaded.codes[s] = b->codes[s];
    }
    screenSpriteCalc(true);     // the colours go in as they're read: 1024 longs
    volatile uint32* cram = (volatile uint32*)VDP2_CRAM;
    for (int32 n = 0; n < 1024; n++) {
        cram[n] = b->rows[n];
    }
    return texSize - sizeof(HueBlock);
}

// The scene behind the inventory (screen.cpp screenCapture) is the frame buffer's words in VDP2's
// RGB bitmap: its pixels on hue rows to the colours VDP2 shows for them (screen.cpp screenHueLines). Kept to its
// size of 168 bytes by what it steps over, so the code after it stays where the release measured it.
#define HUE_CAPTURE_PAD     132
static void hueCapture(uint16_t* pixels, uint32_t count)
{
    uint8_t (*lines)(uint16_t*, uint32_t, uint8_t) = screenHueLines;
    asm("" : "+r"(lines));     // a call the compiler doesn't see, which would put this function elsewhere
    gHueLoaded.captured = lines(pixels, count, gHueLoaded.captured);
    asm volatile("bra 1f\n\tnop\n\t.space %O0\n1:" : : "n"(HUE_CAPTURE_PAD));
}

LEVEL_START static void hueInit()
{
    const bool on = gHueLoaded.on && (!planeLevel() || planeHue());
    uint8* const memory = on ? (uint8*)highAlloc(((HUE_BYTES + 3) & ~3) + sizeof(gShadeGouraud)) : nullptr;
    render::facesHueInit(memory, gHueLoaded.codes, gHueLoaded.rgb, gHueLoaded.fine);
    render::gHue.greys = gShadeGouraud;
    render::gHue.levels = gShadeLevel;
    gHueMarks = on ? (uint16*)(memory + ((HUE_BYTES + 3) & ~3)) : nullptr;
    hueMarks();
    screenSpriteCalc(on);
    if (on)
    {
        REG16(VDP2_VRAM + LINE_COLOUR_ADDR) = 0;
        VDP2_LCTAU = (LINE_COLOUR_ADDR >> 17) & 7;
        VDP2_LCTAL = (LINE_COLOUR_ADDR >> 1) & 0xFFFF;
        VDP2_CRAOFB = 0;
        for (int32 n = 0; n < 4; n++) {
            // (strength 0 is never mixed: priority register 2)
            VDP2_CCRS(n) = uint16((31 - render::gHueStrengths[2 * n + 1]) << 8 | (31 - X_MIN(render::gHueStrengths[2 * n], 31)));
        }
        VDP2_LNCLEN = LNCLEN_SPLCEN | (planeLevel() ? LNCLEN_R0LCEN : 0);
        VDP2_CCCTL = CCCTL_SPCCEN | (planeLevel() ? CCCTL_R0CCEN : 0);     // the plane's fog, its ratio by line (plane.cpp)
    }
    else if (!planeLevel()) {
        VDP2_LNCLEN = VDP2_CCCTL = 0;
    }
    VDP2_SPCTL = SPCTL_SPCLMD | (on ? SPCTL_TYPE4 | SPCTL_CALC_PRI5 : 0);
    screenCaptureConvert(on ? hueCapture : nullptr);
    crashLog("HUE", on);
}

#endif
// The steps texture i's shade takes off, as the face stage will draw it.
static int32 shadeDarkness(uint32 i, int32 shade)
{
    const render::ShadeRebase &r = render::gShadeRebase;
    const uint32 slot = ((render::gRoomMaterials[i].w1 & 0xFFFF) - r.base8) / 4;
    if (slot >= r.slots)
        return 16 - shadeLevel(shade);
    const uint32 e = r.classes[ROOM_SHADES * r.classOf[slot] + (shade << SHADE_FINE)];
    return (e & SHADE_DEEP) ? int32(e & 31) : 16 - int32(e & 31);
}

#ifdef HUE_ROWS
// A colour's level at a shade on hue rows, in eighths, as the light multiplies: 1.1^(1/4) darker a step code
// (renderer/faces.h).
static int32 hueShaded(int32 level, int32 shade)
{
    int32 v = level << 13;
    for (int32 c = render::gHue.code[shade << SHADE_FINE]; c > 40; c--) {
        v = (v * 1000) >> 10;
    }
    return (v + 512) >> 10;
}

#endif
LEVEL_START static void roomsDarkInit(uint32 count)
{
    for (uint32 i = 0; i < count; i++)
    {
        render::RoomMaterial &m = render::gRoomMaterials[i];
        int32 from = 63;
#ifdef HUE_ROWS
        const uint32 rgb = render::gHue.byShade ? gHueLoaded.rgb : 0;      // hue rows: the colours are in their RGB copy
#endif
        if (((m.w1 >> 16) & 3) != 3)
        {
            int32 brightest = 0;
            for (int32 level = 0; level <= m.mips; level++)
            {
#ifdef HUE_ROWS
                const volatile uint16* table = (const volatile uint16*)(VDP1_VRAM + ((m.w1 & 0xFFFF) + rgb + 4 * level) * 8);
#else
                const volatile uint16* table = (const volatile uint16*)(VDP1_VRAM + ((m.w1 & 0xFFFF) + 4 * level) * 8);
#endif
                for (int32 c = 0; c < 16; c++)
                {
                    uint32 colour = table[c];
                    if (colour & 0x8000)
                    {
                        brightest = X_MAX(brightest, int32(colour & 31));
                        brightest = X_MAX(brightest, int32((colour >> 5) & 31));
                        brightest = X_MAX(brightest, int32((colour >> 10) & 31));
                    }
                }
            }
            // each shade's level as the game draws it, 31 - shade: not gShadeLevel, which the
            // ring's fade darkens on plane levels (shadesFade) when a load from it gets here
#ifdef HUE_ROWS
            for (int32 shade = 31; shade >= 0 && (rgb ? hueShaded(brightest, shade) <= HUE_DARK_LIMIT : brightest - shadeDarkness(i, shade) <= DARK_LIMIT); shade--) {
#else
            for (int32 shade = 31; shade >= 0 && brightest - shadeDarkness(i, shade) <= DARK_LIMIT; shade--) {
#endif
                from = shade;
            }
        }
        m.skip = (m.skip & 3) | (from << 2);
    }
}

// The clear: a scaled sprite of colour 0 over the frame, transparency off,
// which writes 0 (VDP2 shows the back colour); skipped where rooms cover the
// frame (what neither a face nor a portal of theirs would draw is filled
// transparent behind everything then).
static render::Command clearCommand()
{
    render::Command c = {};
    c.w[0] = CMD_SCALED_SPRITE << 16;
    c.w[1] = PMOD_SPD_OFF << 16;
    c.w[2] = ((VRAM_CLEAR_TEX >> 3) << 16) | (1 << 8) | 1;
    c.w[5] = ((FRAME_WIDTH - 1) << 16) | (FRAME_HEIGHT - 1);
    return c;
}

static void ringLevel(uint8* store);
static void crystalLevel(const uint8* store, uint32 offset);

// A level's draw distance with the PlayStation's light, whose fog ends in black, where that is short of DRAW_FAR: the
// rooms, what stands in them and the planes all end there, nothing past it left to show but a save crystal's speck.
// By half sectors, the farther of what the bot's play of the level needs to look as it does at DRAW_FAR
// (tools/picsoak.py) and what the light and the open space let be seen from anywhere she can stand (tools/fogsight.py,
// its worst places looked at). The Colosseum has none: from its stands the arena's sand and pillars show to DRAW_FAR.
// Nor does the PlayStation show anything past a line that would be missed, either way of lighting ours: its own pictures
// with the line moved (issue 494) set LEVEL1's, 4's and 10A's. The Cistern's is Alan's choice, a few pixels short.
// None is nearer than FOG_MIN (renderer/vertices.h VERTICES_FAR_FIRST).
static const struct { LevelID level; int32 far; } gFogLines[] = {
    { LVL_TR1_1,   19456 },
    { LVL_TR1_2,   17664 },
    { LVL_TR1_3A,  19968 },
    { LVL_TR1_3B,  17664 },
    { LVL_TR1_4,   16640 },
    { LVL_TR1_6,   18432 },
    { LVL_TR1_7A,  17408 },
    { LVL_TR1_7B,  17664 },
    { LVL_TR1_8A,  18944 },
    { LVL_TR1_8B,  17920 },
    { LVL_TR1_8C,  19968 },
    { LVL_TR1_10A, 18432 },
    { LVL_TR1_10B, 16896 },
    { LVL_TR1_10C, 17664 },
};

int32 renderDrawFar(LevelID level)
{
    if (!gPs1Colours || !PS1_LIGHTING)
        return DRAW_FAR;
#ifdef FOG_LINE     // testing: a word of the program's data, so that builds that differ in it alone lie alike
    static volatile int32 line = FOG_LINE;
    return line;
#endif
    for (uint32 i = 0; i < sizeof(gFogLines) / sizeof(gFogLines[0]); i++) {
        if (gFogLines[i].level == level)
            return gFogLines[i].far;
    }
    return DRAW_FAR;
}

#if defined(HW_LOG) || defined(PERF_SOAK)
static int32 gDrawFar;      // the frames' now

// Testing: the draw distance to change to at the next frame's top, 0 as it is (the debug menu, tools/picsoak.py).
extern "C" { volatile int32 gDrawFarWanted; }

void renderDrawFarStep()
{
    const int32 far = *uncached(&gDrawFarWanted);
    if (far && far != gDrawFar)
    {
        gDrawFar = far;
        render::frameFar(far);
        planeFar(far);
    }
}

bool renderFogLineOn()
{
    return gDrawFar != DRAW_FAR;
}

void renderFogLineSet(bool on)
{
    *uncached(&gDrawFarWanted) = on ? renderDrawFar(gLevelID) : DRAW_FAR;
}
#endif

LEVEL_START void renderLevelInit()
{
    // Lost Valley stands open to the sky, where no face covers the frame and the
    // buffer has to be clear, and a floor on VDP2 shows only where it's clear. So
    // those are erased, and the fills that keep old pixels from showing where planes
    // cut faces away have no work left.
    gSceneSwept = gLevelID == LVL_TR1_3A || planeLevel();
    render::facesFloorSet(planeFloorY());
    render::roomsFloorSet(planeFloorY());
    gUnderY = planeFloorY();
    int32_t dips;
    const PlaneDip* dip = planeDips(dips);
    static_assert(sizeof(PlaneDip) == sizeof(render::FloorDip), "faces.h FloorDip");
    render::facesFloorDips((const render::FloorDip*)dip, dips, planeCeilingY());
    vdp1EraseFrames(gSceneSwept);
    *uncached(&render::gFacesVoidWay) = gSceneSwept ? render::FACE_VOIDS_NONE : render::FACE_VOIDS_BOXED;

    render::facesShimmersInit(detailSpareBytes() >= SHIMMER_VRAM_BYTES ? detailReserveTop(SHIMMER_VRAM_BYTES) : 0, level.tiles);

    // the shaded copies, at the top of the cache, if it can spare them
    uint32 shadeBytes = 2 * 256 * SHADE_TABLE_SIZE;
#ifdef VRAM_STUDY
    uint32 vram = detailReserveTop(shadeBytes);     // in every level, to count what they use
#else
    uint32 vram = detailSpareBytes() >= shadeBytes ? detailReserveTop(shadeBytes) : 0;
#endif
    for (int32 i = 0; i < 2; i++)
    {
        render::ShadeCache &c = gShadeCaches[i];
        memset(&c, 0, sizeof(c));
        c.frame = 2;
        c.vram = vram ? vram + i * 256 * SHADE_TABLE_SIZE : 0;
        c.copies = c.vram >> 3;
        c.miss = shadeTableMiss;
    }

    // the rooms' tables
    uint32 portals = 0, lights = 0;
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        portals += rooms[i].info->portalsCount;
        lights += rooms[i].info->lightsCount;
    }
    gRoomLevel = (render::RoomLevel*)highAlloc(level.roomsCount * sizeof(render::RoomLevel));
    gPortals = (Portal*)highAlloc(X_MAX(portals, 1u) * sizeof(Portal));
    gLights = (Light*)highAlloc(X_MAX(lights, 1u) * sizeof(Light));
    gGeometry = (render::RoomGeometry*)highAlloc(level.roomsCount * sizeof(render::RoomGeometry));
    gRoomLights = (render::RoomLights*)highAlloc(level.roomsCount * sizeof(render::RoomLights));
    roomTables();

    for (int32 i = 0; i < 32; i++)
    {
        gRoomCaustics.wave[i] = int16(gCaustics[i]);
        gRoomCaustics.starts[i] = uint8(gRandTable[i] & 31);
    }

    // the models' nodes, each model's from its first
    for (int32 m = 0; m < MAX_MODELS; m++) {
        gModelNodes[m] = level.models[m].count > 0 ? level.models[m].nodeIndex * sizeof(ModelNode) : NO_INDEX;
    }
    render::drawsJointsDrawn((uint32_t*)gModelDrawn, (const render::GameModel*)level.models,
                             (const uint32_t*)gModelNodes, (const uint8_t*)level.nodes, MAX_MODELS);

    const render::MeshStore* store = (const render::MeshStore*)osMeshStore();
    if (!store || store->magic != MESH_STORE_MAGIC || store->meshCount != level.meshesCount)
    {
        crashLog("MSH", store ? store->meshCount : 0);
        while (1);  // TODO error screen
    }
    const uint8* storeBytes = (const uint8*)store;
    ringLevel((uint8*)store);
    crystalLevel(storeBytes, store->crystal);
    render::bodiesFar(store->bodies ? (const uint16_t*)(storeBytes + store->bodies) : nullptr);
    gMips = store->mips ? storeBytes + store->mips : nullptr;

    render::DrawsLevel d;
    d.anims = (const render::GameAnim*)level.anims;
    d.frames = (const uint8_t*)level.animFrames;
    d.models = (const render::GameModel*)level.models;
    d.meshIndex = (const uint16_t*)(storeBytes + store->index);
    gMeshIndex = (uint16*)d.meshIndex;
    d.modelNodes = (const uint32_t*)gModelNodes;
    d.modelDrawn = (const uint32_t*)gModelDrawn;
    d.nodes = (const uint8_t*)level.nodes;
    d.statics = (const render::GameStaticMesh*)level.staticMeshes;
    d.roomLights = gRoomLights;
    d.level = gRoomLevel;
    d.meshes = (const uint32_t*)(storeBytes + store->records);
    d.meshGeometry = storeBytes;
    d.sprites = (const render::Sprite*)level.sprites;
    const Model &flash = level.models[ITEM_MUZZLE_FLASH];
    d.flashMesh = flash.count > 0 ? d.meshIndex[flash.start] : NO_MESH;
    extern bool isCutsceneLevel();      // level.h
    d.actors = isCutsceneLevel();
    d.plants = store->plants ? (const uint16_t*)(storeBytes + store->plants) : nullptr;
    d.reach = store->reach ? (const uint16_t*)(storeBytes + store->reach) : nullptr;
    render::drawsInit(d);

    render::PoseLevel p;
    p.sines = (const uint32_t*)gSinCosTable;
    p.nodes = (const uint8_t*)level.nodes;
    p.lights = gLights;
    p.eased = gEased;
    render::poseInit(p);

    render::RoomsLevel r;
    r.level = gRoomLevel;
    r.count = level.roomsCount;
    r.portals = gPortals;
    r.geometry = gGeometry;
    r.rgeo = nullptr;
    r.caustics = &gRoomCaustics;
    r.vertices = gVertices;
    r.sines = (const uint32_t*)gSinCosTable;
    render::roomsInit(r);

    render::VerticesLevel v;
    v.store = store;
    v.alloc = highAllocDsp;
    if (const char* failed = render::verticesInit(v))
    {
        crashLog("VERTS", uint32(failed));
        while (1);  // TODO error screen
    }
    render::frameFar(renderDrawFar(gLevelID));      // (the planes' set as they loaded, os.cpp)
#if defined(HW_LOG) || defined(PERF_SOAK)
    gDrawFar = renderDrawFar(gLevelID);
    *uncached(&gDrawFarWanted) = 0;
#endif
    render::roomsTiny(TINY_WINDOW);

    uint32 hints = 0;
    for (uint32 i = 0; i < sizeof(gDepthHints) / sizeof(gDepthHints[0]) && hints < MAX_LEVEL_HINTS; i++)
    {
        if (gDepthHints[i].level == gLevelID) {
            gLevelHints[hints++] = gDepthHints[i];
        }
    }
    render::hintsInit(gLevelHints, hints);

    gUnderThingCount = gUnderMask = 0;
    gUnderWayTable = gUnderWays;
    for (uint32 i = 0; i < sizeof(gUnderHints) / sizeof(gUnderHints[0]) && gUnderThingCount < UNDER_THINGS; i++)
    {
        if (gUnderHints[i].level == gLevelID && gUnderY != 0x7FFFFFFF)
        {
            gUnderThings[gUnderThingCount++] = gUnderHints + i;
            gUnderMask |= 1u << (gUnderHints[i].item & 31);
        }
    }

    uint32 boxes = 0;
    for (uint32 i = 0; i < sizeof(gOccluders) / sizeof(gOccluders[0]) && boxes < MAX_LEVEL_BOXES; i++)
    {
        if (gOccluders[i].level == gLevelID) {
            gLevelBoxes[boxes++] = gOccluders[i].box;
        }
    }
    render::roomsSolidBoxes(gLevelBoxes, boxes);
    render::roomsViewFaces(viewFaces());

    // the room textures: those the rooms' faces take
    uint32 roomTextures = 0;
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        const Room &room = rooms[i];
        for (int32 k = 0; k < room.info->quadsCount; k++) {
            roomTextures = X_MAX(roomTextures, (room.data.quads[k].flags & 0x3FFF) + 1);
        }
        for (int32 k = 0; k < room.info->trianglesCount; k++) {
            roomTextures = X_MAX(roomTextures, (room.data.triangles[k].flags & 0x3FFF) + 1);
        }
    }
    crashLog("ROOMTEX", roomTextures);
    gTexturesWet = false;

#ifdef HUE_ROWS
    shadesBuild(gShadesFaded);  // the level's colours may not be the last one's
    hueInit();

#endif
    render::FrameLevel &f = gFrameLevel;
    f.faceSets = storeBytes + store->faceSets;
    f.materials = (const render::Material*)(storeBytes + store->materials);
    renderShadows();
    f.textures = (const render::Texture*)level.textures;
    f.palette = level.palette;
    f.sprites = (const render::Sprite*)level.sprites;
#ifdef HUE_ROWS
    f.shadeGouraud = gHueMarks ? gHueMarks : gShadeGouraud;
    f.shadeLevel = gHueMarks ? nullptr : gShadeLevel;
#else
    f.shadeGouraud = gShadeGouraud;
    f.shadeLevel = gShadeLevel;
#endif
    f.shade[0] = vram ? &gShadeCaches[0] : nullptr;     // none without VRAM for the copies
    f.shade[1] = vram ? &gShadeCaches[1] : nullptr;
    f.pmod = PMOD_LUT16 | PMOD_GOURAUD | PMOD_HSS;
    f.lod = ROOM_TEXELS;
    // room faces seen edge on, and thin strips VDP1 walks dear, left out (faces.h EDGE_LINES) where VDP1 needs it:
    // Palace Midas's garden (OPEN_ISSUES 437). Tihocan leaves out the faces edge on alone: a thin strip there is the
    // statues' platform's top. Every other level draws every face, and the test costs it nothing.
    // Tihocan's slivers are drawn as two triangles: the fight at its end, seen from the water
    // Atlantis as Tihocan: its first hall, the six eggs in view
#if defined(SLIVERS) && SLIVERS > 0
    f.edges = SLIVERS >> gLevelID & 1;      // testing
#else
    f.edges = gLevelID == LVL_TR1_6 ? 2 : gLevelID == LVL_TR1_7B || gLevelID == LVL_TR1_10B;
#endif
    for (int32 l = 0; l < 3; l++) {
        f.pools[l] = gDetailPoolVram[l];
    }
    f.frame = 1;
    f.roomTextures = roomTextures;
    f.clear = clearCommand();
    f.vertices = gVertices;
    extern bool isCutsceneLevel();      // level.h
    f.meshesByDepth = isCutsceneLevel();
    f.itemsAnywhere = isCutsceneLevel();    // retail draws every room's objects in a cutscene (draw.h drawCinematicRooms)
    render::frameInit(f);
#ifndef HUE_ROWS
    shadesBuild(gShadesFaded);  // the level's colours may not be the last one's
#endif
    rebaseInit(X_MIN(roomTextures, MAX_ROOM_TEXTURES));
    roomsDarkInit(X_MIN(roomTextures, MAX_ROOM_TEXTURES));

#ifdef TICK_REPLAY
    // a replay through several levels: each level's numbers kept as the next begins (read from a save state)
    if (gStreamPastCount < int32(sizeof(gStreamPast) / sizeof(gStreamPast[0]))) {
        gStreamPast[gStreamPastCount++] = *uncached(&render::gStreamStats);
    }
#endif
    // the rooms' vertices and faces come to high work RAM as views want them
    render::streamInit((uint8_t*)highAlloc(ROOM_STREAM_BYTES), ROOM_STREAM_BYTES, gGeometry, level.roomsCount, roomSource);
}

void renderLevelFree()
{
    gListPending = false;   // its textures are gone
#ifdef HUE_ROWS
    gHueMarks = nullptr;
#endif
    gRoomLevel = nullptr;
}

// --- the frame ----------------------------------------------------------------

// The inventory draws over the paused game: copyBackground returns this
// marker, and renderBackground draws the scene alone one frame, which goes
// behind the inventory on VDP2 (screen.cpp screenCapture), then the
// inventory's frames only the inventory. Its item textures replace the
// full-res room texture cache's first slots meanwhile.
static uint8 gSceneBackground;
static bool gCapture;           // this frame's scene goes behind the inventory
static bool gInventoryFrame;    // the inventory's frame
static bool gItemTextures;      // item textures are in VRAM

// roomSeenFrom for the frame to draw. The first since the inventory's takes the room textures' slots back from the
// items' now: its uploads wait for VDP1 to have drawn the inventory's last list (flush_c). Given back only as they
// went up, that frame had too few, and drew walls from smaller pictures.
__attribute__((noinline, section(".unpause"))) static Room* roomSeenNext(Room* room)
{
    if (gItemTextures) {
        detailResume();
    }
    return roomSeenFrom(room);
}

bool gListPending;
static bool gListResume;        // and the item textures leave the cache with it
static int32_t gBias;           // the frame plan's, from the frames before (frame.h frameRun)
#define BIAS_MAX    500000      // cycles: past what the plan can move, it would only take long to come back

// --- the save crystal's shine ------------------------------------------------

// PS1 TR draws the crystal with each vertex's normal, turned to the camera,
// picking a texel of the screen it is drawing (u = 128 + x, v = 128 + y, the
// normal 127 long), tinted blue. VDP1 reads no framebuffer and takes no texel
// per vertex: each face has a texture of its own here, filled every frame
// from a ring of the rooms seen from the crystal (tools/crystalart.py)
// through its vertices' normals as the PS1 takes the screen through them, the
// ring turned to the way the camera looks, and drawn unlit: from each side the
// faces show what lies beyond the crystal from there. Each crystal has its
// ring, kept two texels a byte with the level in low work RAM (or in the
// mesh store where the level needs that for changeable sectors); the nearest
// crystal drawn sets the faces (all the crystals share them), from its ring
// unpacked to high work RAM as it becomes the nearest.
#define CRYSTAL_FACES_MAX   8       // tools/pack_level.py's
#define CRYSTAL_VERTICES_MAX 16
#define CRYSTAL_SIDE        16      // a face texture's texels a side
#define CRYSTAL_RING_W      128     // the ring's texels: a turn round (a power of 2: it wraps)
#define CRYSTAL_RING_H      32      // ... and a quarter turn up and down
#define CRYSTAL_SPREAD      ((CRYSTAL_RING_H / 2 << 16) / 127)  // a normal's x or y of 127: an eighth of a turn
#define CRYSTAL_CLIP_PLANE  0x20    // a vertex behind the near plane (faces.cpp CLIP_PLANE)

static const render::CrystalArt* gCrystal;
static const render::CrystalPlace* gCrystalPlaces;
static const uint8* gCrystalRings;      // in the level's file
static uint8 gCrystalRing[CRYSTAL_RING_W * CRYSTAL_RING_H];  // the nearest's, a byte a texel
static int32 gCrystalNearest;           // its, -1: none yet
static bool gCrystalColours;            // its colours to VDP1 with the faces
static uint32 gCrystalFaces[CRYSTAL_FACES_MAX * CRYSTAL_SIDE * CRYSTAL_SIDE / 8];   // the list's, staged
static bool gCrystalStaged;

// --- the inventory ring's meshes ----------------------------------------------

// Those only the ring draws lie in VDP2's VRAM or low work RAM (os.cpp osRingMeshes), and are read in the rooms' rotations
// (verticesRoomsRoom), which the ring's frames don't use: copied there before the first of them, and again
// after any frame with rooms (the scene behind the ring drawn again).
static const void* gRing;       // none: with the level's others
static uint32 gRingBytes;
static bool gRingIn;            // they're in the rooms' rotations

static __attribute__((section(".lowcode"), noinline, optimize("Os"))) void ringCopy()
{
    uint32_t room;
    uint32* out = (uint32*)render::verticesRoomsRoom(room);
    const volatile uint32* in = (const volatile uint32*)gRing;
    for (uint32 i = 0; i < gRingBytes / 4; i += 4)
    {
        out[i] = in[i];
        out[i + 1] = in[i + 1];
        out[i + 2] = in[i + 2];
        out[i + 3] = in[i + 3];
    }
    gRingIn = true;
}

// The level's store with the ring's records where they're read, copied there for the renderer's tables (verticesInit).
static __attribute__((section(".lowcode"), noinline, optimize("Os"))) void ringLevel(uint8* store)
{
    const render::MeshStore* s = (const render::MeshStore*)store;
    gRing = osRingMeshes(gRingBytes);
    gRingIn = false;
    gRingTable = !s->ring ? nullptr : gRing ? (const uint16*)gRing : (const uint16*)(store + s->ring);
    render::gRingOrders = (const uint8*)gRingTable;
    if (!gRing)
        return;
    uint32_t room;
    const uint32 at = uint32(render::verticesRoomsRoom(room));
    if (gRingBytes > room)
    {
        crashLog("RING", gRingBytes);
        while (1);  // TODO error screen
    }
    ringCopy();
    render::gRingOrders = (const uint8*)at;
    // an offset from the store, past its end or before its start
    const uint32 move = at - (uint32(store) + s->ring);
    uint32* records = (uint32*)(store + s->records);
    uint32* sets = (uint32*)(store + s->faceSets);
    for (uint32 i = 0; i < s->recordCount; i++)
    {
        if (records[i] >= s->ring) {
            records[i] += move;
        }
        if (sets[i] + s->faceSets >= s->ring) {
            sets[i] += move;
        }
    }
}

static void crystalLevel(const uint8* store, uint32 offset)
{
    const render::CrystalArt* c = offset ? (const render::CrystalArt*)(store + offset) : nullptr;
    gCrystal = c && c->faces <= CRYSTAL_FACES_MAX && c->vertices <= CRYSTAL_VERTICES_MAX && c->side == CRYSTAL_SIDE &&
               c->crystals > 0 && c->width == CRYSTAL_RING_W && c->height == CRYSTAL_RING_H ? c : nullptr;
    if (gCrystal)
    {
        gCrystalPlaces = (const render::CrystalPlace*)((const uint8*)(c + 1) + 4 * c->faces + 4 * c->vertices);
        gCrystalRings = c->rings & CRYSTAL_RINGS_IN_STORE ? (const uint8*)c + (c->rings & ~CRYSTAL_RINGS_IN_STORE)
                                                          : osLevelFile() + c->rings;
    }
    gCrystalNearest = -1;
    gCrystalColours = false;
    gCrystalStaged = false;
}

// A row's texels, two a byte (crystal.s); uv and duv: v 9.7 high, u 7.9 low.
extern "C" void crystalRowAsm(uint8* out, const uint8* ring, uint32 uv, int32 duv, int32 count);

// The ring's texel at uv (crystalRowAsm's packing).
static inline uint32 crystalTexel(const uint8* ring, uint32 uv)
{
    return ring[((uv >> 16) & 0xFF80) | ((uv >> 9) & (CRYSTAL_RING_W - 1))];
}

// A ring place (texels << 16) packed as crystalRowAsm takes it, and a step.
static inline uint32 crystalUv(int32 u, int32 v)
{
    return uint32(v >> 9) << 16 | (uint32(u >> 7) & 0xFFFF);
}

static inline int32 crystalStep(int32 du, int32 dv)
{
    return (dv >> 9) * 0x10000 + (du >> 7);
}

// A face's texture: its texel (s, t) at A (1 - s)(1 - t) + B s (1 - t) + C t in the ring (ring
// texels << 16), as VDP1 lays it on the quad A B C C, its edges the triangle's own; from a sample
// every 1 << shift texels each way.
template <int32 shift>
static void crystalFace(uint8* out, const uint8* ring, const int32 (&a)[2], const int32 (&b)[2],
                        const int32 (&c)[2])
{
    const int32 n = CRYSTAL_SIDE >> shift;      // samples a side
    const int32 bu = b[0] - a[0], bv = b[1] - a[1], cu = c[0] - a[0], cv = c[1] - a[1];
    // row j's step along (B - A)(1 - t) / n and its first sample A + (C - A) t + step / 2, at t = (2j + 1) / 2n
    int32 du = (bu * (2 * n - 1)) >> (9 - 2 * shift);
    int32 dv = (bv * (2 * n - 1)) >> (9 - 2 * shift);
    const int32 ddu = bu >> (8 - 2 * shift), ddv = bv >> (8 - 2 * shift);
    int32 u0 = a[0] + (cu >> (5 - shift)), v0 = a[1] + (cv >> (5 - shift));
    const int32 tu = cu >> (4 - shift), tv = cv >> (4 - shift);
    for (int32 j = 0; j < n; j++, du -= ddu, dv -= ddv, u0 += tu, v0 += tv)
    {
        uint32 uv = crystalUv(u0 + (du >> 1), v0 + (dv >> 1));
        const int32 duv = crystalStep(du, dv);
        if (shift == 0)
        {
            crystalRowAsm(out, ring, uv, duv, CRYSTAL_SIDE / 2);
            out += CRYSTAL_SIDE / 2;
            continue;
        }
        uint8* row = out;
        for (int32 i = 0; i < n; i++, uv += duv)
        {
            const uint8 pair = uint8(crystalTexel(ring, uv) * 0x11);
            for (int32 k = 0; k < (1 << shift) / 2; k++) {
                *row++ = pair;
            }
        }
        for (int32 k = 1; k < (1 << shift); k++) {
            memcpy(out + k * (CRYSTAL_SIDE / 2), out, CRYSTAL_SIDE / 2);
        }
        out += (CRYSTAL_SIDE / 2) << shift;
    }
}

// The crystal at a draw's place (m: its transform, the view's rows r, d, f): the one nearest in
// the world, its ring unpacked if it wasn't the last.
static void crystalNearest(const int32_t* m, const int32_t* view)
{
    const int32 tx = m[3] >> FIXED_SHIFT, ty = m[7] >> FIXED_SHIFT, tz = m[11] >> FIXED_SHIFT;
    const int32 x = gSceneCamera[0] + ((view[0] * tx + view[4] * ty + view[8] * tz) >> FIXED_SHIFT);
    const int32 y = gSceneCamera[1] + ((view[1] * tx + view[5] * ty + view[9] * tz) >> FIXED_SHIFT);
    const int32 z = gSceneCamera[2] + ((view[2] * tx + view[6] * ty + view[10] * tz) >> FIXED_SHIFT);
    int32 nearest = 0;
    uint32 best = ~0u;
    for (int32 k = 0; k < gCrystal->crystals; k++)
    {
        const render::CrystalPlace &p = gCrystalPlaces[k];
        const int32 dx = (p.x - x) >> 6, dy = (p.y - y) >> 6, dz = (p.z - z) >> 6;     // a level's span squared fits
        const uint32 d = uint32(dx * dx + dy * dy + dz * dz);
        if (d < best) {
            best = d;
            nearest = k;
        }
    }
    if (nearest == gCrystalNearest)
        return;
    gCrystalNearest = nearest;
    gCrystalColours = true;
    const uint8* in = gCrystalRings + nearest * (CRYSTAL_RING_W * CRYSTAL_RING_H / 2);
    uint8* out = gCrystalRing;
    for (int32 k = 0; k < CRYSTAL_RING_W * CRYSTAL_RING_H / 2; k++, out += 2)
    {
        const uint32 b = in[k];
        out[0] = uint8(b >> 4);
        out[1] = uint8(b & 15);
    }
}

// The frame's crystal faces, from the nearest crystal drawn: those it shows, from a sample
// every texel, 2 or 4 as they cover more or fewer pixels; staged for the list's upload.
static void crystalShine()
{
    gCrystalStaged = false;
    if (!gCrystal || gInventoryFrame)
        return;
    const render::DrawList &list = render::drawsList();
    const render::DrawXform* xforms = render::poseXforms();
    const render::Vertex* drawn = nullptr;
    const int32_t* m = nullptr;
    int32 near = 0x7FFFFFFF;
    for (uint32 i = 0; i < list.drawCount; i++)
    {
        if (list.draws[i].type != render::DRAW_MESH || list.draws[i].mesh != gCrystal->record)
            continue;
        const render::Vertex* v = render::verticesOfDraw(i);
        const int32_t* t = uncached(&xforms[i])->m;
        const int32 d = abs(t[3] >> FIXED_SHIFT) + abs(t[7] >> FIXED_SHIFT) + abs(t[11] >> FIXED_SHIFT);
        if (v && d < near) {
            near = d;
            drawn = v;
            m = t;
        }
    }
    if (!drawn)
        return;
    crystalNearest(m, gSceneView);

    // the ring's column straight ahead of the camera, which way its columns run across the view, and its
    // row: the view's rows are the camera's right, down and forward in the world
    const int32_t* r = gSceneView;
    const int32_t* f = gSceneView + 8;
    const int32 ahead = (CRYSTAL_RING_W << 16) + (int32(uint16(phd_atan(f[2], f[0]))) << 7);
    const int32 spread = (r[0] * f[2] - r[2] * f[0]) > 0 ? CRYSTAL_SPREAD : -CRYSTAL_SPREAD;
    const int32 level = (CRYSTAL_RING_H / 2 << 16) + f[1] * ((CRYSTAL_RING_H / 2 << 16) / 11585);  // f[1] / sin 45

    const render::CrystalArt &c = *gCrystal;
    const uint8* faces = (const uint8*)(&c + 1);
    const int8* normals = (const int8*)(faces + 4 * c.faces);
    const uint8* picture = gCrystalRing;
    int32 at[CRYSTAL_VERTICES_MAX][2];       // each vertex's place in the ring, texels << 16
    for (int32 k = 0; k < c.vertices; k++)
    {
        const int32 x = normals[4 * k], y = normals[4 * k + 1], w = normals[4 * k + 2];
        const int32 nx = X_CLAMP((m[0] * x + m[1] * y + m[2] * w) >> FIXED_SHIFT, -127, 127);
        const int32 ny = X_CLAMP((m[4] * x + m[5] * y + m[6] * w) >> FIXED_SHIFT, -127, 127);
        at[k][0] = ahead + nx * spread;
        // half a row within the ring: crystal.s's wraps of u carry into v a little
        at[k][1] = X_CLAMP(level + ny * CRYSTAL_SPREAD, 1 << 15, (CRYSTAL_RING_H << 16) - (1 << 15));
    }
    uint32* out = gCrystalFaces;
    for (int32 f = 0; f < c.faces; f++, out += CRYSTAL_SIDE * CRYSTAL_SIDE / 8)
    {
        const uint8* v = faces + 4 * f;
        const render::Vertex &p = drawn[v[0]], &q = drawn[v[1]], &r = drawn[v[2]];
        // as the faces' stage leaves it out (faces.cpp backface, culled): its texture kept
        if ((p.clip | q.clip | r.clip) & CRYSTAL_CLIP_PLANE ||
            (q.x - p.x) * (r.y - p.y) <= (r.x - p.x) * (q.y - p.y))
            continue;
        const int32 across = X_MAX(X_MAX(X_MAX(p.x, q.x), r.x) - X_MIN(X_MIN(p.x, q.x), r.x),
                                   X_MAX(X_MAX(p.y, q.y), r.y) - X_MIN(X_MIN(p.y, q.y), r.y));
        if (across > CRYSTAL_SIDE * 3 / 4) {
            crystalFace<0>((uint8*)out, picture, at[v[0]], at[v[1]], at[v[2]]);
        } else if (across > CRYSTAL_SIDE * 3 / 8) {
            crystalFace<1>((uint8*)out, picture, at[v[0]], at[v[1]], at[v[2]]);
        } else {
            crystalFace<2>((uint8*)out, picture, at[v[0]], at[v[1]], at[v[2]]);
        }
    }
    gCrystalStaged = true;
}

static void crystalUpload()
{
    if (gCrystalColours)
    {
        dmaToVdp1(gCrystalPlaces[gCrystalNearest].colours, gCrystal->vram - 32, 32);
        gCrystalColours = false;
    }
    if (gCrystalStaged) {
        dmaToVdp1(gCrystalFaces, gCrystal->vram, gCrystal->faces * CRYSTAL_SIDE * CRYSTAL_SIDE / 2);
    }
}

// The list in gFrameCmds to VDP1 with the textures its faces queued, then
// its plot. VDP1 must have drawn the last list.
static void listUpload()
{
    uint32 start = timerTicks();
    traceBeginAt(TRACE_MASTER, start, TR_UPLOAD);
    detailItemUpload();
    crystalUpload();
    render::frameUpload();
    if (gListResume)
    {
        detailResume();
        gListResume = false;
    }
    if (gListOpening)
    {
        gListOpening = false;
        vdp1OpeningPolygonNext();
    }
    planeListPlot(vdp1Plots() + 1);
    vdp1Plot();
    gListPending = false;

    // the next frame's caches' frames on by one, its uploads from none: its
    // rooms' faces may go into the commands from now (frame.h)
    gShadeCaches[0].frame++;
    gShadeCaches[1].frame++;
    render::gRoomTextures.frame++;
    render::gFrameTextures.count = 0;
    render::frameListFree();

    uint32 end = timerTicks();
    gStats.dmaTicks = (end - start) & 0xFFFF;
    traceEndAt(TRACE_MASTER, end, TR_UPLOAD);
}

// Waits for VDP1 to draw the last list (adding to gStats.waitTicks), then
// uploads the pending one.
static void listUploadWaiting()
{
    uint32 waitStart = timerTicks();
    traceBeginAt(TRACE_MASTER, waitStart, TR_VDP1_WAIT);
    vdp1WaitDrawn();
    uint32 waitEnd = timerTicks();
    gStats.waitTicks += (waitEnd - waitStart) & 0xFFFF;
    traceEndAt(TRACE_MASTER, waitEnd, TR_VDP1_WAIT);
    listUpload();
}

#define SLIP_WAIT_TICKS     (28636 / 128)           // 1 ms: a master waiting more for VDP1, frame after frame
#define SLIP_VDP1_TICKS     (61 * 28636 / 256)      // a list longer than 30.5 ms wouldn't be done in time anyway
#define SLIP_TOOK_TICKS     (30 * 28636 / 128)      // 30 ms: a frame with more to spare loses nothing by waiting
#define PAL_FRAME(ticks)    ((ticks) + (ticks) / 5)     // a PAL Saturn's two fields: 40 ms, not 33.4
#define SLIP_FRAMES         8                       // ... for so many frames
#define SLIP_GAP            60                      // at most so often: each one costs a field, once

static bool gTickBehind;    // the last list was still drawing as this frame's tick came

void renderTickCame()
{
    gTickBehind = !vdp1Drawn();
}

bool renderTickSlip()
{
    static int32 waited, since;
    since++;
    const bool hurts = (gStats.waitTicks > SLIP_WAIT_TICKS || gTickBehind) && gStats.vdp1Ticks < (gPal ? PAL_FRAME(SLIP_VDP1_TICKS) : SLIP_VDP1_TICKS) &&
                       gStats.updateTicks + gStats.renderTicks > (gPal ? PAL_FRAME(SLIP_TOOK_TICKS) : SLIP_TOOK_TICKS);
    waited = hurts ? waited + 1 : 0;
    if (waited < SLIP_FRAMES || since < SLIP_GAP)
        return false;
    waited = 0;
    since = 0;
    return true;
}

void* renderScratch(uint32 size)
{
    ASSERT(size <= sizeof(render::gFrameCmds));
    gListPending = false;
    return render::gFrameCmds;
}

// The rooms' vertices, for what runs between two frames (the save library):
// the slave and the DSP done with them, no room projected ahead, and this
// CPU's cache without them. The next frame with rooms writes them anew.
static_assert(sizeof(gVertices) >= RENDER_BORROW_BYTES, "what the renderer lends");
void* renderBorrow()
{
    render::frameNextDrop();
    slaveWait();
    gAheadWalked = false;
    while (dspBusy()) {
        busPause();
    }
    cachePurge();
    return gVertices;
}

void renderStop()
{
    gRingIn = false;
    render::frameNextDrop();
    gAheadWalked = false;
    gListPending = false;
}

void renderUploadReady()
{
    if (vdp1Drawn()) {
        listUpload();
    }
}

// The frame's stages on the trace (renderer/frame.h FrameStage).
static const uint8 kStageIds[render::STAGE_COUNT] = {
    TR_DRAW_LIST, TR_WALK_WAIT, TR_PLAN, TR_POSE, TR_FEED, TR_POSE_WAIT, TR_CHUNKS, TR_DRAWS, TR_SLAVE_WAIT,
    TR_JOIN, TR_SHIMMERS, TR_JOBS, TR_PLAN_WAIT, TR_SLAVE_POSE, TR_ROOMS, TR_DRAWS_WAIT, TR_SLAVE_JOIN,
    TR_SLAVE_SHIMMERS, TR_AHEAD, TR_SLAVE_HELP
};

void stageBegin(uint32_t stage)
{
    traceBegin(stage < render::STAGE_JOBS ? TRACE_MASTER : TRACE_SLAVE, kStageIds[stage]);
}

void stageEnd(uint32_t stage)
{
    traceEnd(stage < render::STAGE_JOBS ? TRACE_MASTER : TRACE_SLAVE, kStageIds[stage]);
}

#ifdef DEPTH_STUDY
// tools/depthsee.py's views: while the first word is set, the game's frames are drawn from this room, place,
// tilt and turn in place of the camera's (game.h gameRender); 2: with the push blocks whole (blockFaces)
int32 gStudyView[7];
#endif

bool renderBackground(const void* background)
{
    ItemObj* lara = (ItemObj*)(void*)players[0];
    if (background == &gSceneBackground && lara && !screenCaptured())
    {
        Camera &camera = lara->extraL->camera;
        vec3i pos = camera.view.pos;
        pos.y += camera.shift;      // the last game frame's view, as updateRetail's
        cameraView(pos, camera.angle.x, camera.angle.y);
        drawRooms(&camera);
        drawHUD(players[0]);
        gCapture = true;
        return false;
    }

    // the cache is about to make room for the item textures: the scene's
    // last list and its uploads go first
    if (gListPending) {
        listUploadWaiting();
    }
    gInventoryFrame = true;
    if (!gItemTextures)
    {
        detailSuspend();
        gItemTextures = true;
    }
    return true;
}

void* copyBackground()
{
    return &gSceneBackground;
}

void closeBackground()
{
    screenClosing();
}

// VDP1's frames fade on VDP2's offset B, but on a plane level the offsets are the plane's
// and the picture's (screen.cpp): there the ring fades by its shades, in the same steps.
static void shadesFade()
{
    const int32 now = gInventoryFrame && planeLevel() ? screenFramesFade() / 8 : 0;
    if (now == gShadesFaded)
        return;
    gShadesFaded = now;
    shadesBuild(now);
}

void flush_c()
{
    uint32 start = timerTicks();
    traceBeginAt(TRACE_MASTER, start, TR_FLUSH);
    gStats.drawTicks = (start - gDrawStart) & 0xFFFF;
    gStats.waitTicks = 0;

    // the last list leaves gFrameCmds before this one is built there
    if (gListPending) {
        listUploadWaiting();
    }

    // a frame without rooms (the title, the inventory's own pages)
    render::RoomsContext &walk = render::roomsContext();
    if (!gWalked)
    {
        walk.listed = 0;
        render::roomsNone();
        render::frameNextDrop();
        gAheadWalked = false;
        if (gInventoryFrame && gRing && !gRingIn)
        {
            slaveWait();
            while (dspBusy()) {
                busPause();
            }
            ringCopy();
        }
    }
    else
    {
        gRingIn = false;    // the rooms' again
    }
    int32_t fills;
    render::roomsFills(fills);

    // the scene's view (none walked: the view as it stands), where Lara
    // stands for the draw order hints
    if (!gWalked) {
        view(gSceneCamera, gSceneView);
    }
    render::drawsView(gSceneCamera, gSceneView);
    render::poseView(gSceneCamera, gSceneView);
    const ItemObj* lara = (const ItemObj*)(const void*)players[0];
    if (lara) {
        render::hintsLara(int32(lara->room - rooms), lara->pos.x >> 10, lara->pos.z >> 10);
    } else {
        render::hintsLara(-1, 0, 0);
    }
    uint32_t masks[2];
    render::hintsMasks(masks);
    render::drawsHints(masks);

    render::FrameCalls calls;
    calls.calls = gCalls;
    calls.count = gCallCount;
    calls.items = gItems;
    calls.base = fills;
    calls.walked = true;
    calls.matrices = gGiven;
    calls.matrixLights = gGivenLights;
    calls.inventory = gInventoryFrame;
    calls.started = gWalked;
    shadesFade();
    render::verticesWobblePhase(uint32(gCausticsFrame));    // the rooms' ripple's
    render::FrameTimes s = render::frameRun(calls, gBias);
    gBias = X_MAX(X_MIN(gBias + s.late / 2, BIAS_MAX), -BIAS_MAX);
    traceBegin(TRACE_MASTER, TR_CRYSTAL);
    crystalShine();
    traceEnd(TRACE_MASTER, TR_CRYSTAL);
    gStats.detailUploads = render::gFrameTextures.count;
    dspEndsClear();     // read: from here the next frame's, whose rooms' run may be on already
    if (gWalked && !gSceneClear)
    {
        const render::FrameVoids voids = render::frameVoids();
#ifdef VOID_VIEW
        // magenta where nothing draws in the scene
        render::Command &c = render::gFrameCmds[0];
        c.w[0] = (c.w[0] & ~(0xFu << 16)) | (CMD_POLYGON << 16);
        c.w[1] = (PMOD_NO_ECD_SPD << 16) | RGB(31, 0, 31);
        c.w[4] = (FRAME_WIDTH - 1) << 16;
        c.w[6] = FRAME_HEIGHT - 1;
#else
#ifdef HW_LOG
        if (gHolesShown)
        {
            render::Command &c = render::gFrameCmds[0];
            c.w[0] = (c.w[0] & ~(0xFu << 16)) | (CMD_POLYGON << 16);
            c.w[1] = (PMOD_NO_ECD_SPD << 16) | RGB(31, 0, 31);
            c.w[4] = (FRAME_WIDTH - 1) << 16;
            c.w[6] = FRAME_HEIGHT - 1;
        }
        else
#endif
        if (gSceneSwept)
        {
            render::Command &c = render::gFrameCmds[0];
            c.w[0] = (c.w[0] & ~(0xFu << 16)) | (CMD_POLYGON << 16);
            c.w[1] = PMOD_NO_ECD_SPD << 16;
            c.w[4] = (FRAME_WIDTH - 1) << 16;
            c.w[6] = FRAME_HEIGHT - 1;
            gListOpening = true;
        }
        else if (*uncached(&render::gFacesVoidWay) == render::FACE_VOIDS_BOXED && voids.x0 <= voids.x1)
        {
            render::Command &c = render::gFrameCmds[0];
            c.w[0] = (c.w[0] & ~(0xFu << 16)) | (CMD_POLYGON << 16);
            c.w[1] = PMOD_NO_ECD_SPD << 16;
            c.w[3] = (voids.x0 << 16) | voids.y0;
            c.w[4] = (voids.x1 << 16) | voids.y0;
            c.w[5] = (voids.x1 << 16) | voids.y1;
            c.w[6] = (voids.x0 << 16) | voids.y1;
        }
        else
        {
            render::gFrameCmds[0].w[0] |= CMD_SKIP << 16;
        }
#endif

        // the next frame's fills: one rectangle while it costs less than theirs,
        // a small one's pixels costing about 3 times a big one's. Either way the
        // picture is right; a change of scene pays for at most a frame.
        if (!gSceneSwept)
        {
            const int32 box = (voids.x1 - voids.x0 + 1) * (voids.y1 - voids.y0 + 1);
            *uncached(&render::gFacesVoidWay) = voids.x0 > voids.x1 || 3 * voids.area > box
                ? render::FACE_VOIDS_BOXED : render::FACE_VOIDS_DRAWN;
#ifdef HW_LOG
            if (gHolesShown) {
                *uncached(&render::gFacesVoidWay) = render::FACE_VOIDS_DRAWN;   // to tell them from holes
            }
#endif
        }
    }

    gStats.faces = render::facesSlot(render::gRoomList.link) - 1 + render::gFrameEnd - render::gMeshFirst;
#ifdef VRAM_STUDY
    vramStudyFrame();
#endif
#ifdef PERF_SOAK
    {
        // what the frame left of each fixed table (tools/perfsoak.py TABLES): at none, things go undrawn in silence
        static uint32 madeWay, uncopied;
        const render::DrawList &d = render::drawsList();
        int32 vertices = 0;
        for (uint32 i = 0; i < render::gFrameRoomCount; i++) {
            vertices += (render::gFrameRooms[i].verticesCount + 15) & ~15;
        }
        const uint32 way = *uncached(&render::gRoomsMadeWay), copy = *uncached(&render::gRoomsUncopied);
        const int32 left[PERF_TABLES] = {
            int32(MAX_CALLS - gCallCount), int32(MAX_DRAW_ITEMS - gItemCount), int32(MAX_GIVEN - gGivenCount),
            int32(MAX_DRAWS - d.drawCount), int32(MAX_DRAW_STATICS - d.staticCount), int32(MAX_DRAW_SHADOWS - d.shadowCount),
            int32(MAX_DRAW_FACES - d.faceCount), int32(MAX_DRAW_FLASHES - d.flashCount),
            int32(MAX_DRAW_ITEMS + MAX_DRAW_STATICS - d.hintedCount), int32(MAX_FRAME_ROOMS - render::gFrameRoomCount),
            int32(MAX_VERTICES - vertices), render::gMeshFirst - render::facesSlot(render::gRoomList.link),
            MAX_CMDS - 1 - render::gFrameEnd, int32(madeWay - way), int32(uncopied - copy)
        };
        madeWay = way;
        uncopied = copy;
        memcpy(gPerfTablesLeft, left, sizeof(left));
    }
#endif
    gStats.rooms = render::gFrameRoomCount;
    gStats.meshes = render::drawsList().drawCount;
    gStats.roomVertices = 0;
    for (uint32 i = 0; i < render::gFrameRoomCount; i++) {
        gStats.roomVertices += render::gFrameRooms[i].verticesCount;
    }
    gStats.vertices = gStats.roomVertices + render::drawsContext().base - 2 * fills;
    gStats.slaveWorkTicks = s.slaveWork / 128;
    gStats.slaveIdleTicks = s.slaveWait / 128;
    gStats.slaveWaitTicks = s.masterWait / 128;

    // the game's frames alone from this one
    if (gWalked && screenCaptured()) {
        screenRelease(false);
    }

    gCallCount = 0;
    gItemCount = 0;
    gGivenCount = 0;
    gWalked = false;
    gSceneClear = false;
    gListResume = gItemTextures && !gInventoryFrame;
    if (gListResume) {
        gItemTextures = false;
    }

    // the inventory's frames and the one after go up at once, as the cache
    // changes hands; the scene to go behind it too, held till it's copied
    gListPending = true;
    planeListMade();
    if (gCapture) {
        vdp1Hold();
    }
    if (gInventoryFrame || gListResume || gCapture || vdp1Drawn()) {
        listUploadWaiting();
    }
    if (gCapture)
    {
#ifdef HUE_ROWS
        screenCapture(renderScratch(SCREEN_HUE_SCRATCH), SCREEN_HUE_SCRATCH);
#else
        screenCapture(renderScratch(sizeof(render::gFrameCmds)), sizeof(render::gFrameCmds));
#endif
        gCapture = false;
    }
    gInventoryFrame = false;

    uint32 end = timerTicks();
    gStats.flushTicks = ((end - start) & 0xFFFF) - gStats.waitTicks;
    traceEndAt(TRACE_MASTER, end, TR_FLUSH);
}

// The frame's drawing begins. Timers are read only around whole stages: a
// read costs a Saturn about 110 cycles.
void clear()
{
    gDrawStart = timerTicks();
}

// --- the frame's lines --------------------------------------------------------
// 224, as the original shows, or 240 (the Graphics item's Resolution); on a PAL Saturn 256. The
// assembly is built for 224: its places that hold the height, recorded with
// their kinds (renderer/resfix.inc), are rewritten for the other.

extern "C" const uint32 _resfix_start[], _resfix_end[];     // saturn.ld's __resfix_start, __resfix_end
enum { RES_HALF7, RES_HALF8, RES_QUARTER8, RES_LOW8, RES_HALF4_8, RES_LAST8, RES_WORD, RES_HALF_WORD, RES_HOLD_WORD,
       RES_EDGE, RES_HALF_HIGH, RES_CENTRE, RES_SIGN, RES_BRANCH, RES_SHIFT, RES_DOUBLED8 };

// what the instruction kinds change in one at 256 lines
static uint32 resFlip(uint32 kind)
{
    return kind == RES_SIGN ? 0x0004 : kind == RES_BRANCH ? 0x0200 : kind == RES_SHIFT ? 0x0018 : 0;
}

static uint32 resValue(uint32 kind, uint32 h)
{
    switch (kind)
    {
        case RES_HALF7:     return X_MIN(h / 2, 127);
        case RES_HALF8:     return h / 2;
        case RES_DOUBLED8:  return h < 256 ? h / 2 : 1;
        case RES_QUARTER8:  return h / 4;
        case RES_LOW8:      return h < 256 ? h : 1;
        case RES_HALF4_8:   return h / 2 - 4;
        case RES_LAST8:     return (h - 1) & 0xFF;
        case RES_WORD:      return h;
        case RES_HALF_WORD: return h / 2;
        case RES_HOLD_WORD: return h + 128;     // faces.cpp OFF_FRAME_MAX
        case RES_EDGE:      return ((h + 1) << 16) - 1;
        case RES_HALF_HIGH: return (h / 2) << 16;
        default:            return (FRAME_WIDTH / 2) << 16 | h / 2;    // RES_CENTRE
    }
}

// each place through the cache-through mirror, then the master's cache dropped (the slave drops its own as
// each task starts, slave.cpp)
static void codeLines(uint32 h)
{
    const bool flips = (h >= 256) != (FRAME_HEIGHT >= 256);
    for (const uint32* r = _resfix_start; r < _resfix_end; r++)
    {
        const uint32 kind = *r >> 28;
        uint8* at = uncached((uint8*)(*r & 0x0FFFFFFF));
        const uint32 v = resValue(kind, h);
        if (resFlip(kind)) {
            *(uint16*)at ^= flips ? resFlip(kind) : 0;
        } else if (kind <= RES_LAST8 || kind == RES_DOUBLED8) {
            at[1] = uint8(v);   // an instruction's immediate, its low byte
        } else if (kind <= RES_HOLD_WORD) {
            *(uint16*)at = uint16(v);
        } else {
            *(uint32*)at = v;
        }
    }
    cachePurge();
}

#ifdef HW_LOG
// testing: every place holds 224 lines' as built, or a record is out of place
static void codeLinesCheck()
{
    for (const uint32* r = _resfix_start; r < _resfix_end; r++)
    {
        const uint32 kind = *r >> 28;
        const uint8* at = (const uint8*)(*r & 0x0FFFFFFF);
        if (const uint32 flip = resFlip(kind))
        {
            const uint32 op = *(const uint16*)at;
            const bool ok = kind == RES_SIGN ? (op & 0xB) == 8 : kind == RES_BRANCH ? op >> 8 == 0x8D : (op & 0xF0FF) == 0x4000;
            if (!ok)
            {
                static const char* const labels[] = { "AT", "FLIP", "HOLDS" };
                const uint32_t values[] = { *r & 0x0FFFFFFF, flip, op };
                crashReport(RGB(12, 0, 0), "A FRAME HEIGHT RECORD", labels, values, 3);
            }
            continue;
        }
        const uint32 held = kind <= RES_LAST8 || kind == RES_DOUBLED8 ? at[1] : kind <= RES_HOLD_WORD ? *(const uint16*)at : *(const uint32*)at;
        if (held != resValue(kind, SCREEN_LINES_LOW))
        {
            static const char* const labels[] = { "AT", "KIND", "HOLDS" };
            const uint32_t values[] = { *r & 0x0FFFFFFF, kind, held };
            crashReport(RGB(12, 0, 0), "A FRAME HEIGHT RECORD", labels, values, 3);
        }
    }
}
#endif

// VDP1's system and user clips, every list's slots 0 and 1, to the frame
static void clipSlots()
{
    volatile vdp1_cmd_t* cmds = (volatile vdp1_cmd_t*)VDP1_VRAM;
    cmds[0].xc = cmds[1].xc = FRAME_WIDTH - 1;
    cmds[0].yc = cmds[1].yc = FRAME_HEIGHT - 1;
}

void renderInit()
{
    // The core's divide table holds 1 .. 1023 (its last entry is 0, past the
    // far plane there); the view reaches further here.
    for (int32 i = 1024; i < DIV_TABLE_SIZE; i++) {
        divTable[i] = (1 << 16) / i;
    }

    // shade g as a gouraud level, in even steps to black
    shadesBuild(0);

    // the clear's texture
    REG32(VDP1_VRAM + VRAM_CLEAR_TEX) = 0;
    REG32(VDP1_VRAM + VRAM_CLEAR_TEX + 4) = 0;

    // slots 0-2: system clip, user clip, local coordinates; frame commands follow
    volatile vdp1_cmd_t* cmds = (volatile vdp1_cmd_t*)VDP1_VRAM;
    for (int32 i = 0; i < 3; i++)
    {
        cmds[i].link = 0;
        cmds[i].pmod = 0;
    }
    cmds[0].ctrl = CMD_SYSTEM_CLIP;
    cmds[1].ctrl = CMD_USER_CLIP;
    cmds[1].xa = 0;
    cmds[1].ya = 0;
    clipSlots();
    cmds[2].ctrl = CMD_LOCAL_COORD;
    cmds[2].xa = 0;
    cmds[2].ya = 0;
    ((volatile vdp1_cmd_t*)(VDP1_VRAM + VRAM_FRAME_CMDS))->ctrl = CMD_END;
#ifdef HW_LOG
    codeLinesCheck();
#endif
}

// The frame's lines, 224, 240 or 256, between frames: the slave idle, no rooms
// projected ahead, the last list on screen; the paused scene behind the
// inventory drawn again at the new height.
void renderLines(int32 lines)
{
    const int32 from = FRAME_HEIGHT;
    if (lines == from)
        return;
    render::frameNextDrop();
    slaveWait();
    gAheadWalked = false;
    vdp1WaitIdle();
    codeLines(lines);
    systemLines(lines);
    clipSlots();
    render::frameClearLines(lines);
    planeLines();
    padInit();
    screenLines(from);
#ifdef HW_LOG
    // a plane level's trace in the bitmap's lines past those shown: the lines it leaves clear (a picture's
    // moved over them, screenLines), its rings started again there if they were running (a video between
    // levels has them stopped)
    if (planeLevel())
    {
        const bool running = traceText() != nullptr;
        traceStop();
        volatile uint32* tail = (volatile uint32*)VDP2_BITMAP_TAIL(SCREEN_LINES_LOW);
        for (int32 i = 0; screenOverlayFree() && i < ((gPal ? SCREEN_LINES_PAL : SCREEN_LINES_TALL) - SCREEN_LINES_LOW) * 1024 / 4; i++) {
            tail[i] = 0;
        }
        traceMove((const void*)VDP2_BITMAP_TAIL(lines), (const void*)VDP2_BANK_B);
        if (running) {
            traceResume();
        }
    }
#endif
}

void renderFree()
{
}

// flush() hands each frame to VDP1; frame buffers change in the vblank
// interrupts (system.cpp).
void renderSwap()
{
}
