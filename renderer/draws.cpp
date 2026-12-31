// The draw list (draws.h): the frame's calls through draws.s.
#include "draws.h"
#include "rooms.h"

#include <stddef.h>
#include <string.h>

// What the game's view scales x and y by, 2^14 (camera.h cameraView): the
// sprites' and cards' sizes, in the game's units, go by it too. The y row's
// own: more at 240 lines, the 224 lines' view over them.
extern "C" { int32_t gFocalScale = 1 << 14, gFocalScaleY = 1 << 14; }

namespace render {

static_assert(offsetof(DrawsContext, camera) == 60 && offsetof(DrawsContext, view) == 72 &&
              offsetof(DrawsContext, viewport) == 80 && offsetof(DrawsContext, base) == 96 &&
              offsetof(DrawsContext, faceCount) == 144 && offsetof(DrawsContext, k20) == 148 &&
              offsetof(DrawsContext, frameA) == 156 && offsetof(DrawsContext, viewMin) == 176 &&
              offsetof(DrawsContext, drawCount) == 184 && offsetof(DrawsContext, hintOpen) == 204 &&
              offsetof(DrawsContext, shown) == 208 && offsetof(DrawsContext, flashMax) == 224 &&
              offsetof(DrawsContext, modelDrawn) == 228 && offsetof(DrawsContext, meshFar) == 232 &&
              offsetof(DrawsContext, given) == 236 && offsetof(DrawsContext, givenMax) == 244 &&
              offsetof(DrawsContext, divNear) == 248 && offsetof(DrawsContext, divScaled) == 252 &&
              offsetof(DrawsContext, bare) == 256 && offsetof(DrawsContext, actors) == 260 &&
              offsetof(DrawsContext, fades) == 264 && offsetof(DrawsContext, windowed) == 268 &&
              offsetof(DrawsContext, plants) == 272 && offsetof(DrawsContext, reach) == 276,
              "draws.s's DrawsContext");
static_assert(sizeof(DrawScene) == 24 && sizeof(PoseItem) == 104 && sizeof(PoseLight) == 12 &&
              offsetof(PoseItem, item) == 70 && offsetof(PoseLight, room) == 7 && offsetof(PoseStatic, room) == 3 &&
              sizeof(PoseStatic) == 20 && sizeof(PoseShadow) == 8 && sizeof(Face) == 16 && sizeof(Vertex) == 8 &&
              sizeof(Sprite) == 16 && sizeof(HintedCall) == 8 && offsetof(ItemRecord, index) == 78 && sizeof(ItemRecord) == 80 &&
              sizeof(PoseFlash) == 12 && sizeof(PoseMesh) == 4 && sizeof(MeshPlant) == 32 &&
              offsetof(MeshPlant, small) == 6 && offsetof(MeshPlant, plane) == 8 && offsetof(MeshPlant, run) == 20,
              "draws.s's records");

#define X_MAX(a, b)         ((a) > (b) ? (a) : (b))

static DrawsContext gCtx;

// The store's statics reaching through a portal of their room (types.h MeshStore.reach), or none: a room beyond
// in the frame's walk is flagged, its static drawn whole (draws.s .Lreach); else it's cut to its room's window.
#define REACH_SEEN  0x8000
static uint16_t* gReach;
static int32_t gView[12];
static DrawList gList;
static_assert(MAX_DRAWS == 256 && MAX_DRAW_ITEMS == 64 && MAX_DRAW_STATICS == 128 && MAX_DRAW_SHADOWS == 32 &&
              MAX_DRAW_FACES == 256, "draws.s's MAX_ for its ROOM checks");
static DrawScene gDraws[MAX_DRAWS];
static HintedCall gHinted[MAX_DRAW_ITEMS + MAX_DRAW_STATICS];
static PoseItem gItems[MAX_DRAW_ITEMS];
static PoseLight gLights[MAX_DRAW_ITEMS];
static PoseStatic gStatics[MAX_DRAW_STATICS];
static PoseShadow gShadows[MAX_DRAW_SHADOWS];
static Face gFaces[MAX_DRAW_FACES];
static Vertex gFaceVertices[2 * MAX_DRAW_FACES];
static PoseFlash gFlashes[MAX_DRAW_FLASHES];
static PoseMesh gGivenMeshes[MAX_DRAW_MESHES];

void drawsOn(DrawsContext &c, const DrawList &l)
{
    c.draws = l.draws;
    c.poses = l.items;
    c.lights = l.lights;
    c.placed = l.statics;
    c.floors = l.shadows;
    c.faces = l.faces;
    c.vertices = l.vertices;
    c.flashes = l.flashes;
    c.given = l.meshes;
}

void drawsRun(DrawsContext &c, DrawList &l, int32_t fills)
{
    c.base = 2 * fills;
    c.hinted = l.hinted;
    drawsAsm(&c);
    l.hintedCount = c.hintedCount;
    l.drawCount = c.drawsEnd - c.draws;
    l.itemCount = c.itemCount;
    l.staticCount = c.staticCount;
    l.shadowCount = c.shadowCount;
    l.faceCount = c.faceCount;
    l.flashCount = c.flashCount;
    l.meshCount = c.givenCount;
}

LEVEL_START void drawsInit(const DrawsLevel &level)
{
    gCtx.anims = level.anims;
    gCtx.frames = level.frames;
    gCtx.models = level.models;
    gCtx.meshIndex = level.meshIndex;
    gCtx.modelNodes = level.modelNodes;
    gCtx.modelDrawn = level.modelDrawn;
    gCtx.nodes = level.nodes;
    gCtx.statics = level.statics;
    gCtx.roomLights = level.roomLights;
    gCtx.level = level.level;
    gCtx.meshes = level.meshes;
    gCtx.meshGeometry = level.meshGeometry;
    gCtx.sprites = level.sprites;
    gCtx.flashMesh = level.flashMesh;
    gCtx.actors = level.actors;
    gCtx.plants = level.plants && level.plants[0] ? level.plants : nullptr;
    gCtx.reach = level.reach && level.reach[0] ? level.reach : nullptr;
    gReach = const_cast<uint16_t*>(gCtx.reach);
    gCtx.flashMax = MAX_DRAW_FLASHES;
    gCtx.givenMax = MAX_DRAW_MESHES;
    gCtx.view = gView;
    gCtx.divTable = divTable;
    gCtx.k20 = 1 << 20;
    gCtx.k18 = 1 << 18;
    gCtx.viewMin = 64 << 14;
    gCtx.viewMax = (1024 * 20) << 14;
    gCtx.meshFar = gCtx.viewMax;
    gList.draws = gDraws;
    gList.hinted = gHinted;
    gList.items = gItems;
    gList.lights = gLights;
    gList.statics = gStatics;
    gList.shadows = gShadows;
    gList.faces = gFaces;
    gList.vertices = gFaceVertices;
    gList.flashes = gFlashes;
    gList.meshes = gGivenMeshes;
    drawsOn(gCtx, gList);
}

void drawsView(const int32_t camera[3], const int32_t view[12])
{
    for (int32_t k = 0; k < 3; k++) {
        gCtx.camera[k] = camera[k];
    }
    for (int32_t k = 0; k < 12; k++) {
        gView[k] = view[k];
    }
}

void drawsJointsDrawn(uint32_t* drawn, const GameModel* models, const uint32_t* modelNodes, const uint8_t* nodes,
                      uint32_t count)
{
    for (uint32_t m = 0; m < count; m++)
    {
        drawn[m] = 0xFFFFFFFF;
        if (modelNodes[m] == 0xFFFFFFFF)
            continue;
        const uint16_t* node = (const uint16_t*)(nodes + modelNodes[m]);
        for (int32_t j = 1; j < models[m].count && j < 32; j++) {
            if (node[(j - 1) * 4 + 3] & NODE_FLAG_STILL) drawn[m] &= ~(1u << j);
        }
    }
}

void drawsHints(const uint32_t masks[2])
{
    gCtx.hintItems = masks[0];
    gCtx.hintStatics = masks[1];
}

void drawsFar(int32_t far)
{
    gCtx.viewMax = far << 14;
    gCtx.meshFar = gCtx.viewMax;
}

void drawsDivide(const uint16_t* divNear, const int16_t* divScaled)
{
    gCtx.divNear = divNear;
    gCtx.divScaled = divScaled;
}

void draws(const CallRecord* calls, uint32_t count, ItemRecord* items, int32_t fills)
{
    gCtx.calls = calls;
    gCtx.callCount = count;
    gCtx.items = items;
    gCtx.fades = roomsFades();
    if (gReach)
    {
        // each room a static reaches into flagged while the frame's walk lists it: only then is its draw whole
        uint32_t listed;
        const FaceRoom* jobs = roomsJobs(listed);
        for (uint16_t *r = gReach + 3, *end = r + 2 * gReach[0]; r < end; r += 2)
        {
            *r &= ~REACH_SEEN;
            for (uint32_t k = 0; k < listed; k++)
            {
                if (jobs[k].room == *r)
                {
                    *r |= REACH_SEEN;
                    break;
                }
            }
        }
    }
    drawsRun(gCtx, gList, fills);
}

const DrawList& drawsList()
{
    return gList;
}

DrawsContext& drawsContext()
{
    return gCtx;
}

}
