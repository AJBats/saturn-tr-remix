// The frame (frame.h): the stages on both CPUs and the DSP at once.
#include "frame.h"
#include "draws.h"
#include "platform.h"
#include "bodies.h"
#include "pose.h"
#include "rooms.h"
#include "ring.h"
#include "vertices.h"
#include "dsp.h"
#include "hw.h"

#include <string.h>

namespace render {

#define FACE_WATER  (1u << 30)
#define FACE_ON_TOP (1u << 28)  // render.cpp's: a mesh drawn over what it lies on
#define FACE_GRID   (1u << 27)  // ... a push block's (faces.h MESH_GRID)
#define FACE_HIDDEN_SHIFT   18  // ... and what of it isn't drawn (faces.h MESH_HIDDEN_SHIFT's bits)
#define FACE_LINE_H (8u << 14)  // FaceType FACE_TYPE_LINE_H: renderRect's line, a fill's
#define X_MAX(a, b) ((a) > (b) ? (a) : (b))

ALIGN16 Command gFrameCmds[MAX_CMDS];
ALIGN16 uint32_t gFrameGrd[MAX_CMDS][2];
int32_t gFrameEnd;
int32_t gMeshFirst;
CommandList gRoomList, gMeshList;
FaceRoom* gFrameRooms;
uint32_t gFrameRoomCount;
RoomTextures gRoomTextures;
RoomMaterial gRoomMaterials[MAX_ROOM_TEXTURES];
TextureQueue gFrameTextures;
RoomSplit gSplit;
RoomRun gRoomRun;

static uint16_t gHeads[2][OT_BUCKETS + 1] __attribute__((aligned(4)));
static uint16_t gTails[2][OT_BUCKETS + 1] __attribute__((aligned(4)));
static FrameLevel gLevel;
static decltype(&facesJoinPairs) gJoin;     // the level's
static Command gClear;          // the list's first command, jumping to the first bucket's

#ifdef RENDER_LAB
// The rooms' vertices' top: the walk places them from MASTER_VERTICES up, a
// room's rounded up to 16 (rooms.cpp placeRooms' gBottom).
static int32_t roomsBottom()
{
    int32_t bottom = MASTER_VERTICES;
    for (uint32_t i = 0; i < gFrameRoomCount; i++)
    {
        const FaceRoom &room = gFrameRooms[i];
        int32_t top = int32_t(room.vertices - gSplit.vertices) + ((room.verticesCount + 15) & ~15);
        bottom = top > bottom ? top : bottom;
    }
    return bottom;
}
#endif

void frameClearLines(int32_t lines)
{
    gClear.w[5] = (gClear.w[5] & ~0xFFFFu) | uint32_t(lines - 1);  // corner C's y
}

#if defined(SLIVERS) && SLIVERS == 0
#define EDGE_ONE EDGE_ON
#else
#define EDGE_ONE EDGE_SLIVERS
#endif
LEVEL_START void frameInit(const FrameLevel &level)
{
    gLevel = level;
    gJoin = level.meshesByDepth ? facesJoinPairsByDepth : facesJoinPairs;
    gClear = level.clear;
    gClear.w[0] |= 0x1000 << 16;

    RoomTextures &t = gRoomTextures;
    t.textures = level.textures;
    t.palette = level.palette;
    t.keys = texturesKeys();
    t.slots = texturesSlots();
    t.frame = level.frame;
    t.lod = level.lod;
    t.edgeLines = level.edges == 2 ? EDGE_LINES : level.edges ? EDGE_ONE : EDGE_NONE;
    t.pmod = level.pmod;
    for (int32_t l = 0; l < 3; l++) {
        t.pools[l] = level.pools[l];
    }
    t.miss = frameTextureMiss;
    facesRoomMaterials(t, gRoomMaterials, level.roomTextures < MAX_ROOM_TEXTURES ? level.roomTextures
                                                                                  : MAX_ROOM_TEXTURES);
    t.materials = gRoomMaterials;
#ifdef RENDER_LAB
    gSplit.vertices = level.vertices;
#endif
    gSplit.divTable = divTable;
    gSplit.divScaled = gDivScaled;
    drawsDivide(gDivNear, gDivScaled);
    gMeshFirst = 1;
    frameLists();
}

void frameTexturesShifted(const uint16_t* ranges)
{
    int32_t count = *ranges++;
    for (int32_t i = 0; i < count; i++)
    {
        int32_t length = *ranges++;
        RoomMaterial first = gRoomMaterials[*ranges];
        for (; length > 0; length--, ranges++) {
            gRoomMaterials[ranges[0]] = gRoomMaterials[ranges[1]];
        }
        gRoomMaterials[*ranges++] = first;
    }
}

void frameLists()
{
    facesListInit(gRoomList, gFrameCmds, gFrameGrd, 1, gMeshFirst, gHeads[0], gTails[0], gLevel.materials,
                  gLevel.shadeGouraud, gLevel.shadeLevel, gLevel.shade[1], gLevel.sprites, OT_LEAD);
    facesListInit(gMeshList, gFrameCmds, gFrameGrd, gMeshFirst, MAX_CMDS - 1, gHeads[1], gTails[1], gLevel.materials,
                  gLevel.shadeGouraud, gLevel.shadeLevel, gLevel.shade[0], gLevel.sprites, OT_MESH_LEAD);
#ifdef RENDER_LAB
    gSplit.top = MAX_VERTICES;
    gSplit.bottom = roomsBottom();
#endif
}

void frameSplit(const DrawScene* draws, uint32_t count, int32_t fills)
{
    int32_t meshes = verticesFaces() + fills, rooms = verticesRoomFaces(), slots = MAX_CMDS - 2;
    for (uint32_t i = 0; i < count; i++) {
        meshes += draws[i].type == DRAW_COPY ? draws[i].count : 0;
    }
    gMeshFirst = rooms + meshes <= slots ? MAX_CMDS - 1 - meshes : 1 + int32_t(int64_t(slots) * rooms / (rooms + meshes));
}

static uint16_t gFillColour;

void frameFillColour(uint16_t colour)
{
    gFillColour = colour;
}

// What lies past the camera's room is drawn clipped to the windows it's seen through (frameUnionClip): VDP1's user
// clip, the list's second command, set to the box round every window smaller than the frame, and the commands of
// those rooms and of the draws that reach past their room's window drawn inside it. VDP1 leaves a line once it
// passes out of the clip, so a face's tail behind the walls round an opening costs nothing. Where VDP2's floor sets
// user clips of its own mid list (its masks, what's under it), each is followed by one setting this again
// (faces.cpp clipMoved); planes.txt says which plane levels have it (clips union).
static volatile bool gUnionClip;    // the master's to set; the slave reads it uncached
static int32_t gListClip[4];   // the list's user clip: x0 y0 x1 y1, inclusive
#define UNION_PMOD  (0x0400u << 16)     // hw.h PMOD_USER_CLIP, in a command's second longword

void frameUnionClip(bool on)
{
    gUnionClip = on;
}

static inline bool frameWindowed(const int32_t* clip)
{
    return clip[0] > 0 || clip[1] > 0 || clip[2] < 352 || clip[3] < gFrameHeight;    // faces.cpp FRAME_WIDTH, FRAME_HEIGHT
}

static inline void frameUnionMark(Command* c, Command* end)
{
    for (; c < end; c++) {
        c->w[1] |= UNION_PMOD;
    }
}

#ifdef HW_LOG
static int16_t gRoomSlots[MAX_FRAME_ROOMS][2];  // each room's first command's slot, and past its last
static volatile int32_t gPaintRoom = -1;

void framePaintRoom(int32_t room)
{
    gPaintRoom = room;
}

static void paintRoom()
{
    int32_t room = gPaintRoom;
    if (room < 0)
        return;
    for (uint32_t i = 0; i < gFrameRoomCount; i++)
    {
        if (gFrameRooms[i].room != room)
            continue;
        for (int32_t s = gRoomSlots[i][0]; s < gRoomSlots[i][1]; s++)
        {
            Command &c = gFrameCmds[s];
            if (c.w[0] & (0x4000u << 16))
                continue;               // skipped
            c.w[0] = (c.w[0] & 0xFFFF) | (0x1004u << 16);   // a polygon, jumping as it did
            c.w[1] = (0x00C0u << 16) | 0xFC1F;              // magenta, nothing else
        }
    }
}
#else
void framePaintRoom(int32_t) {}
#endif

// The rooms' list on to its slots, and the split corners free.
static void roomListStart()
{
    facesListStart(gRoomList, gFrameCmds, gFrameGrd, 1, gMeshFirst);
#ifdef RENDER_LAB
    gSplit.top = MAX_VERTICES;
    gSplit.bottom = roomsBottom();
#endif
}

void frameListsStart(bool rooms)
{
    if (rooms) {
        roomListStart();
    }
    facesListStart(gMeshList, gFrameCmds, gFrameGrd, gMeshFirst, MAX_CMDS - 1);
}

int32_t frameTextureMiss(uint32_t key, uint32_t texSize, uint32_t variant)
{
    return texturesMiss(gFrameTextures, gRoomTextures.frame, key, texSize, variant);
}

// --- the draw order hints ----------------------------------------------------

static HeldCommand gHeld[MAX_HELD];
static int32_t gHeldCount;
static bool gHintsWait;
static uint32_t gHintsWaited;
static HintedDraw gHinted[MAX_HELD];
static const HintedDraw* gHintedList;
static int32_t gHintedCount, gHintedNext;
static uint32_t gNextHinted;

void frameHintsBegin()
{
    static uint16_t rooms[MAX_FRAME_ROOMS];
    for (uint32_t i = 0; i < gFrameRoomCount; i++) {
        rooms[i] = gFrameRooms[i].room;
    }
    hintsBegin(rooms, gFrameRoomCount);
    gHeldCount = 0;
}

static bool hintRoom(uint32_t room, HintRoom &out)
{
    for (uint32_t i = 0; i < gFrameRoomCount; i++)
    {
        const FaceRoom &r = gFrameRooms[i];
        if (r.room != room)
            continue;
        if (gHintsWait) {
            verticesRoomWait(i, gHintsWaited);
        }
        out = { r.quads, r.triangles, r.quadsCount, r.trianglesCount, r.points, r.vertices, r.camera };
        return true;
    }
    return false;
}

void frameHintsPlace(bool wait, uint32_t &waited)
{
    gHintsWait = wait;
    gHintsWaited = 0;
    for (int32_t i = 0; i < gHeldCount; i++) {
        facesLinkHeld(gMeshList, gHeld[i], hintsPlace(gHeld[i].hint, gHeld[i].depth, hintRoom));
    }
    gHeldCount = 0;
    waited += gHintsWaited;
}

void frameHinted(const HintedDraw* hinted, int32_t count)
{
    gHintedList = hinted;
    gHintedCount = count;
    gHintedNext = 0;
    gNextHinted = count ? hinted[0].draw : ~0u;
}

// Whether draw i is the next the hints move. The draws come in order, but one can draw nothing (its vertices past its
// room's window, or past gMeshOut's end) and never reach frameMesh: the hints of those passed are let go.
static __attribute__((noinline)) void frameHintsPassed(uint32_t i)
{
    while (gNextHinted < i)
    {
        gHintedNext++;
        gNextHinted = gHintedNext < gHintedCount ? gHintedList[gHintedNext].draw : ~0u;
    }
}

static inline bool frameHintedAt(uint32_t i)
{
    if (gNextHinted < i) {
        frameHintsPassed(i);
    }
    return i == gNextHinted;
}

bool frameMeshHinted(uint32_t i, const FaceSet* set, const Vertex* vertices, uint32_t mode)
{
    if (!frameHintedAt(i))
        return false;
    HintFaces hints;
    hintsOf(gHintedList[gHintedNext++].thing, hints);
    gNextHinted = gHintedNext < gHintedCount ? gHintedList[gHintedNext].draw : ~0u;
    facesMeshHinted(set, vertices, mode, gMeshList, hints, gHeld, gHeldCount, MAX_HELD);
    return true;
}

// How near the camera a corner of a near cut mesh's quad can be (a poke away while it's being judged). VDP1 walks the
// whole of a quad, what's see-through and off the frame too, and a hanging vine's close by are the dearest there are.
int32_t gFaceNearCut = 700;

// Whether a vertex of count from v lies nearer than gFaceNearCut.
static bool frameNear(const Vertex* v, int32_t count)
{
    for (const Vertex* const end = v + count; v < end; v++)
    {
        if (v->z < gFaceNearCut)
            return true;
    }
    return false;
}

// A mesh of quads alone, those with a corner nearer than that left out: as a near plane would, but sooner. Drawn as
// it is when no vertex of draw i is that near (the garden's trees, a dozen at once and mostly far). Its cards (a
// tree's trunk) are placed first, and go as its other quads do. run: a tree's plane left out (DrawScene.bucket, its
// corners unprojected), or 0. A draw the frame's hints move (saturn/depth_hints.txt) goes through them with the
// quads kept.
static __attribute__((noinline)) void frameMeshNearCut(uint32_t i, const FaceSet* set, const Vertex* vertices,
                                                       uint32_t mode, uint32_t run)
{
    if (set->cards) {
        facesMeshCardsAsm(set, const_cast<Vertex*>(vertices), mode, gSplit.divTable, verticesCardShade(i));
    }
    const int32_t from = run >> 24, to = from + (run >> 16 & 0xFF);
    if (!frameHintedAt(i) && !frameNear(vertices, from) && !frameNear(vertices + to, verticesCountOf(i) - to))
    {
        // FaceSet.back's FACE_NEAR_CUT it doesn't read; the run's quads in mode's high half
        facesMeshAsm(set, vertices, mode | (run & 0xFFFF) << 16, &gMeshList);
        return;
    }
    struct
    {
        FaceSet set;
        FaceQuad quads[FACE_NEAR_QUADS];
    } kept;
    const FaceQuad* q = (const FaceQuad*)(set + 1);
    const uint8_t* const at = (const uint8_t*)vertices;
    const int32_t firstCard = set->quads - set->cards;
    const int32_t skip = run >> 8 & 0xFF, skipEnd = skip + (run & 0xFF);
    int32_t n = 0, cards = 0;
    for (int32_t k = 0; k < set->quads; k++, q++)
    {
        if (k >= skip && k < skipEnd)
            continue;
        if (((const Vertex*)(at + q->corners[0]))->z < gFaceNearCut || ((const Vertex*)(at + q->corners[1]))->z < gFaceNearCut ||
            ((const Vertex*)(at + q->corners[2]))->z < gFaceNearCut || ((const Vertex*)(at + q->corners[3]))->z < gFaceNearCut)
            continue;
        kept.quads[n++] = *q;
        cards += k >= firstCard;
    }
    kept.set.quads = uint16_t(n);
    kept.set.triangles = 0;
    kept.set.cards = uint16_t(cards);
    kept.set.back = 0;
    if (i < gNextHinted || !frameMeshHinted(i, &kept.set, vertices, mode)) {
        facesMeshAsm(&kept.set, vertices, mode, &gMeshList);
    }
}

// A draw seen through its room's window, smaller than the frame (draws.s .Ldraw: DrawScene.first x0 << 16 | x1, count
// y0 << 16 | y1; count 0 for none): its vertices flagged past the window's edges as the projection flags those past
// the frame's, so that a face wholly past one is left out as one wholly off the frame is. What lies past its room's
// window is behind the nearer rooms' faces that frame the window, so nothing seen goes. False when every vertex lies
// past one edge: the draw draws nothing; mode loses MESH_INSIDE once it crosses an edge.
#define WINDOW_LEFT     0x02    // faces.cpp CLIP_LEFT ..
#define WINDOW_RIGHT    0x04
#define WINDOW_TOP      0x08
#define WINDOW_BOTTOM   0x10
#define WINDOW_EDGES    0x1E

static __attribute__((noinline)) bool frameWindow(const DrawScene &d, uint32_t draw, const FaceSet* set, Vertex* v,
                                                  uint32_t &mode)
{
    const int32_t x0 = int32_t(d.first) >> 16, x1 = int16_t(d.first);
    const int32_t y0 = int32_t(d.count) >> 16, y1 = int16_t(d.count);
    const int32_t n = verticesCountOf(draw) - 4 * set->cards;    // a card's corners are made after (frameMesh)
    if (n <= 0)
        return true;
    uint32_t all = WINDOW_EDGES, any = 0;
    for (int32_t k = 0; k < n; k++, v++)
    {
        const int32_t x = v->x, y = v->y;
        uint32_t past = (x < x0 ? WINDOW_LEFT : x > x1 ? WINDOW_RIGHT : 0) |
                        (y < y0 ? WINDOW_TOP : y > y1 ? WINDOW_BOTTOM : 0);
        v->clip |= uint8_t(past);
        all &= past;
        any |= past;
    }
    if (all)
        return false;
    if (any)
        mode &= ~MESH_INSIDE;
    return true;
}

// Lara's draws, all of them nearer by one number: the list's heads moved on for the run of them that draw i is in, its
// end returned; moved back there (by: how far they are).
#define LEAD_FLAGS  (FACE_GRID | FACE_ON_TOP | MESH_SORTED_NEAR | MESH_SORTED_FAR | MESH_AS_ONE)
#define LEAD_ASKED  (FACE_GRID | MESH_SORTED_NEAR | MESH_AS_ONE)

// How many buckets nearer than the other meshes all of Lara is sorted, by one number so that her parts keep their order:
// what it takes for a boot (her model's joints 3 and 6) to come right after the floor she stands on (faces.h
// MESH_ON_PLACE), and no more, or she'd be drawn over a step she stands behind: the boot that needs the less, and the
// other goes the rest of its way alone (gBootLead), as in a stride one may hang behind a step that the other is past.
// But never level with the nearer leg, which it would be drawn over: no farther ahead than the boots lie apart, less
// LEG_ROOM for the shin, and all of her goes what that leaves.
// LARA_LEAST: the least she's nearer than the rooms' faces: one bucket beyond the other meshes' head start, or the
// keyholes she walks past, sorted nearer too, are drawn over her back. Never 0, which is no run of hers to frameStages.
// gFloorFarther: what a boot is short of it, on a steep slope near the camera, which her shadow, drawn next, goes
// farther by to stay under it.
#ifndef LARA_LEAST
#define LARA_LEAST  9
#endif
#define LEAD_CODE   __attribute__((section(".floorsquare"), noinline))
#define LEAD_KEPT   __attribute__((section(".blockbss,\"aw\",@nobits!")))    // after all the others: none moves
int32_t gFloorFarther LEAD_KEPT;
static int32_t gBootLead[2] LEAD_KEPT;
static uint32_t gLeadLast LEAD_KEPT;    // the draw after her run, once its numbers are made in this frame

// The draws made last (drawsMade), from gMadeFrom to gMadeTo, and those of her run past them made early, to gMadeEnd.
enum { EARLY = 16 };
static const Vertex** gMade LEAD_KEPT;
static const Vertex* gMadeEarly[EARLY] LEAD_KEPT;
static uint32_t gMadeFrom LEAD_KEPT, gMadeTo LEAD_KEPT, gMadeEnd LEAD_KEPT;
#ifdef RENDER_LAB
static const FrameDraws* gGiven;    // the draws given to frameDraws while it runs
#endif

// verticesDraws, and the rest of Lara's run too where these end within it: her boots are made when her first draw asks
// for them (frameLeadOf).
static LEAD_CODE void drawsMade(uint32_t from, uint32_t to, const Vertex** made, uint32_t &wait)
{
#ifdef RENDER_LAB
    const DrawScene* draws = gGiven ? gGiven->draws : drawsList().draws;
    const uint32_t count = gGiven ? gGiven->count : drawsList().drawCount;
#else
    const DrawScene* draws = drawsList().draws;
    const uint32_t count = drawsList().drawCount;
#endif
    if (!from) {
        gLeadLast = gMadeEnd = 0;
    }
    uint32_t k = from;
    for (; k < gMadeEnd && k < to; k++) {
        made[k - from] = gMadeEarly[k - from];
    }
    if (k < to) {
        verticesDraws(k, to, made + (k - from), wait);
    }
    uint32_t end = to;
    if (to < count && (draws[to - 1].flags & LEAD_FLAGS) == LEAD_ASKED)
    {
        while (end < count && end - to < EARLY && (draws[end].flags & LEAD_FLAGS) == LEAD_ASKED) {
            end++;
        }
        if (end > to) {
            verticesDraws(to, end, gMadeEarly, wait);
        }
    }
    gMade = made;
    gMadeFrom = from;
    gMadeTo = to;
    gMadeEnd = end;
}

static inline const Vertex* madeOf(uint32_t k)
{
    return k < gMadeFrom || k >= gMadeEnd ? nullptr : k < gMadeTo ? gMade[k - gMadeFrom] : gMadeEarly[k - gMadeTo];
}

static LEAD_CODE int32_t frameLeadOf(uint32_t flags, uint32_t i, uint32_t end)
{
    gFloorFarther = 0;
    int32_t least = flags & MESH_BEHIND ? -MESH_BEHIND_BUCKETS : LARA_LEAST - (OT_LEAD - OT_MESH_LEAD);
    if (!(flags & MESH_ON_PLACE) || i + 6 >= end)
    {
        least = flags & MESH_BEHIND ? least : MESH_SORTED_BUCKETS;
        gBootLead[0] = gBootLead[1] = least;
        return least;
    }
    const int32_t place = flags >> MESH_ON_FLOOR_SHIFT & MESH_PLACE_BITS;
    enum { LEG_ROOM = 3 };
    int32_t all = OT_MESH_LEAD + 1;
    int32_t nearest[2], farthest[2];    // the boots' corners' depths
    for (uint32_t foot = 0; foot < 2; foot++)
    {
        const Vertex* v = madeOf(i + 3 + 3 * foot);
        gBootLead[foot] = 0;
        if (!v)
            continue;
        int32_t x = 2 * v->x - OT_CENTRE, lo = v->z, hi = lo;
        x = x < -OT_CENTRE || x > OT_CENTRE ? OT_CENTRE : x;
        for (int32_t k = verticesCountOf(i + 3 + 3 * foot); k > 0; k--, v++)
        {
            const int32_t z = v->z;
            lo = z < lo ? z : lo;
            hi = z > hi ? z : hi;
        }
        nearest[foot] = lo;
        farthest[foot] = hi;
        // the middle of its farthest face, near enough; twice that, as facesFan has it
        int32_t nearer = (((3 * hi + lo) >> 1) * (OT_FAN + (x * x >> 8)) >> 16) + OT_MESH_LEAD - place;
        nearer = nearer > least ? nearer : least;
        if (nearer > OT_MESH_LEAD)
        {
            gFloorFarther = nearer - OT_MESH_LEAD > gFloorFarther ? nearer - OT_MESH_LEAD : gFloorFarther;
            nearer = OT_MESH_LEAD;
        }
        nearer = nearer ? nearer : 1;
        gBootLead[foot] = nearer;
        all = nearer < all ? nearer : all;
    }
    if (all > OT_MESH_LEAD) {
        all = least ? least : 1;
    }
    if (gBootLead[0] && gBootLead[1] && gBootLead[0] != gBootLead[1])
    {
        const uint32_t far = gBootLead[1] > gBootLead[0];
        int32_t ahead = ((nearest[far] - farthest[far ^ 1]) * (2 * OT_FAN) >> 16) - LEG_ROOM;
        ahead = ahead > 0 ? ahead : 0;
        if (gBootLead[far] - all > ahead)
        {
            all = gBootLead[far] - ahead;
            all = all ? all : 1;
            gBootLead[far ^ 1] = all;
        }
    }
    for (uint32_t foot = 0; foot < 2; foot++) {
        gBootLead[foot] = gBootLead[foot] ? gBootLead[foot] : all;
    }
    return all;
}

static __attribute__((section(".blockdraw"), noinline)) uint32_t frameLead(const DrawScene* draws, uint32_t count, uint32_t i, int32_t &by)
{
    // her run of draws, from first on (draw i is a later one where those before it are off the frame), and the number for
    // all of it but a boot
    static uint32_t first LEAD_KEPT;
    static int32_t all LEAD_KEPT;
    uint32_t end = i + 1;
    if (i >= gLeadLast)
    {
        first = i;
        while (first && (draws[first - 1].flags & LEAD_FLAGS) == LEAD_ASKED) {
            first--;
        }
        while (end < count && (draws[end].flags & LEAD_FLAGS) == LEAD_ASKED) {
            end++;
        }
        gLeadLast = end;
        all = frameLeadOf(draws[i].flags, first, end);
    }
    // a boot with a number of its own ends the run before it, and is one by itself
    const uint32_t joint = i - first;
    const bool left = gBootLead[0] != all, right = gBootLead[1] != all;
    by = joint == 3 ? gBootLead[0] : joint == 6 ? gBootLead[1] : all;
    end = left && joint < 3 ? first + 3 : left && joint == 3 ? first + 4
        : right && joint < 6 ? first + 6 : right && joint == 6 ? first + 7 : gLeadLast;
    gMeshList.heads -= by;
    gMeshList.tails -= by;
    return end;
}

static __attribute__((section(".blockdraw"), noinline)) void frameLeadBack(int32_t &by)
{
    gMeshList.heads += by;
    gMeshList.tails += by;
    by = 0;
}

void frameMesh(uint32_t i, const FaceSet* set, const Vertex* vertices, uint32_t mode, uint32_t run)
{
    if (set->back & FACE_NEAR_CUT)
    {
        frameMeshNearCut(i, set, vertices, mode, run);
        return;
    }
    vertices = (const Vertex*)((const uint8_t*)vertices - set->back);
    if (set->cards) {
        facesMeshCardsAsm(set, const_cast<Vertex*>(vertices), mode, gSplit.divTable, verticesCardShade(i));
    }
    if (mode & MESH_ON_TOP)
    {
        HintFaces nearer = {};
        nearer.buckets = -MESH_ON_TOP_BUCKETS;
        facesMeshHinted(set, vertices, mode & ~MESH_ON_TOP, gMeshList, nearer, gHeld, gHeldCount, MAX_HELD);
        return;
    }
    const uint32_t plain = mode & (MESH_GRID - 1);
    if (i >= gNextHinted && frameMeshHinted(i, set, vertices, plain))     // most draws: no call
        return;
    if (mode & MESH_GRID)
    {
        facesMeshSorted(set, vertices, plain, &gMeshList, verticesFlagsOf(i));
        return;
    }
    facesMeshAsm(set, vertices, plain, &gMeshList);
}

// --- the frame ---------------------------------------------------------------

// Between the CPUs (each read and written uncached, and volatile, so that
// a wait on it stays a wait): the slave's rooms done, the master's draws
// done; the near half's first chain (its head, for the far half's last
// command to link to) and the link field its last goes into; the slave's
// work and waits; the items it poses, done; the plan made and the master's
// chunks claimed; whether it walks the rooms (or takes the master's walk)
// and starts the DSP on them first, done; whether frameRoomsStart started
// it, and the last list gone from the commands; the master's draw list made,
// and its hints placed (or none to place); whether the slave joins the near
// half in a frame with next-frame work, and has.
#define JOIN_SPLIT  (JOIN_PAIRS / 2)    // the far half's nearest pair

struct SlaveStages
{
    volatile uint32_t roomsDone, drawsDone;
    uint16_t* volatile nearLast;
    volatile uint16_t nearHead;
    uint16_t pad;
    volatile uint32_t work, wait;
    volatile uint32_t poses;
    volatile uint32_t posed;
    volatile uint32_t roomsReady;
    volatile uint32_t walks;
    volatile uint32_t walked;
    volatile uint32_t early, listFree;
    volatile uint32_t drawListDone, hintsFree;
    volatile uint32_t slaveJoins, joined;
    volatile uint32_t fed;      // the draws' meshes fed and the DSP started on them: the slave may help (verticesHelp)
} __attribute__((aligned(16)));
static SlaveStages gSlaveStages;

// The next frame begun in this one (frameNextWork): the slave's work, whether
// it walked the next frame's rooms (the slave's own), whether the slave laid
// those out and started the DSP on them (uncached: the master's too) and the
// jobs it laid out, and the cycles the work took after the slave's rooms, the
// last time it ran (0: in them).
static void (*volatile gNextWork)();
static bool gNextWalked;
static volatile uint32_t gNextRooms;
static FaceRoom* gNextJobs;
static uint32_t gNextJobCount;
static volatile int32_t gNextAfter;

// The next frame's rooms projected ahead, on the slave, while the master ends this frame: whether it's at
// that, the word to stop, the rooms it finished and the chunks it did of the next.
static volatile uint32_t gAheadOn, gAheadStop;
static uint32_t gAheadRooms;
static int32_t gAheadFrom;

static void aheadStop()
{
    *uncached(&gAheadStop) = 1;
    slaveWait();
    *uncached(&gAheadStop) = 0;
    *uncached(&gAheadOn) = 0;
}

void frameNextWait()
{
    while (!slaveDone() && !*uncached(&gAheadOn)) {
        busPause();
    }
}

static int32_t gMeshesUsed = MAX_CMDS / 2;  // the draws' commands, the last frame's
static int32_t gRoomsUsed = MAX_CMDS / 2;   // the rooms' commands, the last scene frame's
static volatile int32_t gSlaveShimmers;     // the shimmers the slave made last frame: this frame's may be the master's

// The list built, as frameUpload takes it: the rooms' slots, the draws'
// first and the end's (the next frame's rooms may start before it goes).
static int32_t gListRooms, gListMeshFirst, gListEnd;
enum { WALK_NONE, WALK_SLAVE, WALK_MASTER };   // SlaveStages.walks

// The frame's split between the CPUs, beside the rooms' chunks: the items the
// slave poses.
static uint8_t gPoseSlave[MAX_DRAW_ITEMS];

// The frame's bodies at rest (bodies.h), each drawn as one job.
static BodyRun gBodies[MAX_DRAW_ITEMS];

// The next frame's rooms (walked ahead) laid out and the DSP started on them,
// this frame's rooms done (every chunk projected from the DSP's rotations)
// and the master's hints placed (they wait on this frame's chunks).
static void nextRoomsStart()
{
    SlaveStages* shared = uncached(&gSlaveStages);
    stageBegin(STAGE_JOBS);
    while (!shared->hintsFree || dspBusy()) {
        busPause();
    }
    gNextJobs = roomsJobsAhead(gNextJobCount);
    if (gNextJobCount > MAX_FRAME_ROOMS) {
        gNextJobCount = MAX_FRAME_ROOMS;
    }
    verticesRoomsSet(gNextJobs, gNextJobCount);
    verticesRoomsStart();
    *uncached(&gNextRooms) = 1;
    stageEnd(STAGE_JOBS);
}

void frameNextWork(void (*work)())
{
    *uncached(&gNextWork) = work;
}

void frameNextWalked()
{
    gNextWalked = true;
}

void frameNextDrop()
{
    if (!*uncached(&gNextRooms))
        return;
    aheadStop();
    gAheadRooms = 0;
    gAheadFrom = 0;
    while (dspBusy()) {
        busPause();
    }
    *uncached(&gNextRooms) = 0;
}

// The list's slots between the rooms and the draws (the draws' from gMeshFirst), for a frame whose rooms
// start before its draws are known. Each is guessed from the last frame's, as many and a quarter more and
// 32, the rooms no more than their faces (with, in both, the shimmers the slave made last frame and what
// facesUnderFloor adds), and gets half what's spare. The rooms get their faces' count instead if that is
// more and fits beside the draws' guess, as a sudden view of many rooms needs. That count is no bound:
// a room face near the camera is drawn in up to 16 pieces (facesRoomNear), so where it is close to what
// the rooms use, half the spare is theirs (issue 433). A full share ends its list: the rest isn't drawn.
#define UNDER_FLOOR_LEFT    32      // faces.cpp SHIMMER_ROOM_LEFT
static void listShare()
{
    const int32_t slots = MAX_CMDS - 2, shimmers = *uncached(&gSlaveShimmers);
    const int32_t usedMeshes = *uncached(&gMeshesUsed), usedRooms = *uncached(&gRoomsUsed);
    const int32_t meshes = usedMeshes + usedMeshes / 4 + 32 + shimmers;
    const int32_t faces = verticesRoomFaces() + shimmers + UNDER_FLOOR_LEFT;
    const int32_t guess = usedRooms + usedRooms / 4 + 32 + shimmers;
    int32_t rooms = guess < faces ? guess : faces;
    const int32_t spare = slots - rooms - meshes;
    rooms = spare >= 0 ? rooms + spare / 2 : int32_t(int64_t(slots) * rooms / (rooms + meshes));
    if (rooms < faces && faces + meshes <= slots) {
        rooms = faces;
    }
    gMeshFirst = 1 + rooms;
}

// The slave's: the draws' meshes projected from the last back, the master's draws taking them from the first on
// (verticesHelp), once fed and unless the master's draws are done; waiting to be fed (waitFed) or not. Whether it
// has (the cycles waiting added to wait).
static __attribute__((noinline)) bool slaveHelp(bool waitFed, uint32_t &wait)
{
    SlaveStages* shared = uncached(&gSlaveStages);
    if (waitFed)
    {
        uint32_t w0 = ticks();
        while (!shared->fed && !shared->drawsDone) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
    if (!shared->fed || shared->drawsDone)
        return false;
    stageBegin(STAGE_SLAVE_HELP);
    cachePurge();   // the draws and their jobs as the master fed them
    verticesHelp(drawsList().drawCount, wait);
    stageEnd(STAGE_SLAVE_HELP);
    return true;
}

static void slaveRooms(void*)
{
    uint32_t t0 = ticks(), wait = 0;
    SlaveStages* shared = uncached(&gSlaveStages);
    uint32_t projected = 0;     // rooms projected, ahead of their faces while the last list holds the commands
    int32_t partly = 0;         // chunks projected of the next, ahead
    if (shared->walks)
    {
        // the rooms seen, their jobs, laid out, the DSP started on them in order
        stageBegin(STAGE_JOBS);
        if (shared->walks == WALK_SLAVE) {
            roomsSeen();
        }
        if (*uncached(&gNextRooms))
        {
            // laid out and on the DSP since the frame before's rooms were done
            gFrameRooms = gNextJobs;
            gFrameRoomCount = gNextJobCount;
            *uncached(&gNextRooms) = 0;
            projected = gAheadRooms;
            partly = gAheadFrom;
            gAheadRooms = 0;
            gAheadFrom = 0;
        }
        else
        {
            gFrameRooms = roomsJobs(gFrameRoomCount);
            if (gFrameRoomCount > MAX_FRAME_ROOMS) {
                gFrameRoomCount = MAX_FRAME_ROOMS;
            }
            verticesRoomsSet(gFrameRooms, gFrameRoomCount);
            verticesRoomsStart();
        }
        if (shared->early)
        {
            listShare();
            roomListStart();
        }
        shared->walked = 1;
        stageEnd(STAGE_JOBS);
    }
    if (!shared->roomsReady)
    {
        stageBegin(STAGE_PLAN_WAIT);
        uint32_t w0 = ticks();
        while (!shared->roomsReady) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
        cachePurge();   // the master's draw list and plan
        stageEnd(STAGE_PLAN_WAIT);
    }
    if (shared->poses)
    {
        stageBegin(STAGE_SLAVE_POSE);
        poseShare(1, gPoseSlave);
        shared->posed = 1;
        stageEnd(STAGE_SLAVE_POSE);
    }
    bool helped = false;
    const auto help = [&](bool waitFed) {
        if (!helped) {
            helped = slaveHelp(waitFed, wait);
        }
    };
    stageBegin(STAGE_ROOMS);
    void (*work)() = *uncached(&gNextWork);
    // the next frame's work while the master projects a room's chunks
    auto workNow = [&]() {
        stageEnd(STAGE_ROOMS);
        work();
        work = nullptr;
        stageBegin(STAGE_ROOMS);
    };
    // room i's vertices; the master's claims, coming as it's begun, can leave
    // it chunks the master won't reach for a while: that work meanwhile, once
    // the draw list is made (the next frame's update moves the camera, and the
    // game places the rooms' objects from it while it makes the calls)
    auto project = [&](uint32_t i) {
        int32_t from = 0;
        if (work && i && !verticesRoomMine(i, wait, from) && shared->drawListDone) {
            workNow();
        }
        verticesRoom(i, wait, from);
    };
    const uint8_t* fades = roomsFadesOf(gFrameRooms);
    for (uint32_t i = 0; i < gFrameRoomCount; i++)
    {
        if (work && i >= projected && i && shared->drawListDone && verticesRoomMasters(i)) {
            workNow();
        }
        if (i >= projected)
        {
            if (partly)
            {
                verticesRoom(i, wait, partly);
                partly = 0;
            }
            else
            {
                project(i);
            }
            projected = i + 1;
        }
        if (!i)
        {
            // the last list still in the commands (VDP1 drawing the one
            // before it): the next rooms projected meanwhile, up to one the
            // master has chunks of; faces wait for the commands
            while (!shared->listFree && projected < gFrameRoomCount && !verticesRoomMasters(projected))
            {
                project(projected);
                projected++;
            }
            if (!shared->listFree)
            {
                // the last list still in the commands, VDP1 drawing the one
                // before it
                stageEnd(STAGE_ROOMS);
                stageBegin(STAGE_PLAN_WAIT);
                uint32_t w0 = ticks();
                while (!shared->listFree) {
                    busPause();
                }
                wait += ticksCycles(w0, ticks());
                cachePurge();   // the caches' frames, on as it left
                stageEnd(STAGE_PLAN_WAIT);
                stageBegin(STAGE_ROOMS);
            }
            facesRoomsBegin(gRoomRun, gRoomTextures, gSplit, gRoomList);
            gRoomRun.seen = roomsBoxes(gFrameRooms, gRoomRun.seenCount);
#ifndef RENDER_LAB
            facesFloorBegin(roomsUnderOnly(gFrameRooms));
#endif
        }
        const int32_t slot = facesSlot(gRoomList.link);
#ifdef HW_LOG
        gRoomSlots[i][0] = slot;
#endif
        if (fades && fades[gFrameRooms[i].room]) {
            roomsFadeAsm(const_cast<Vertex*>(gFrameRooms[i].vertices), gFrameRooms[i].verticesCount, fades[gFrameRooms[i].room]);
        }
        facesRoom(gFrameRooms[i], gRoomRun);
        if (*uncached(&gUnionClip) && frameWindowed(gFrameRooms[i].clip)) {
            frameUnionMark(gFrameCmds + slot, gFrameCmds + facesSlot(gRoomList.link));
        }
#ifndef RENDER_LAB
        facesFloorRoom(gFrameRooms[i], gFrameCmds, slot, facesSlot(gRoomList.link));
        const uint16_t* after = (const uint16_t*)roomsGeometryTable()[gFrameRooms[i].room].water;
        if (after && (after[0] | after[1]))
        {
            // a dip in the floor: its faces apart, to know where they were drawn
            FaceRoom part = gFrameRooms[i];
            for (int32_t k = 0; k < 6; k++) {
                part.facing[k] = 0;
            }
            part.quads += part.quadsCount;
            part.triangles += part.trianglesCount;
            part.quadsCount = after[0];
            part.trianglesCount = after[1];
            const int32_t dip = facesSlot(gRoomList.link);
            facesRoom(part, gRoomRun);
            facesFloorDipRoom(gFrameRooms[i], gFrameCmds, dip, facesSlot(gRoomList.link));
        }
#endif
#ifdef HW_LOG
        gRoomSlots[i][1] = facesSlot(gRoomList.link);
#endif
    }
#ifndef RENDER_LAB
    // with a dip's faces drawn, the plane's tiles round it, in whichever rooms they lie
    for (uint32_t i = 0; i < gFrameRoomCount && facesFloorDipDrawn(); i++)
    {
        const uint16_t* after = (const uint16_t*)roomsGeometryTable()[gFrameRooms[i].room].water;
        if (after && after[2])
        {
            const FaceRoom &room = gFrameRooms[i];
            const int32_t masks = facesSlot(gRoomList.link);
            facesFloorMasksFlat(room, room.quads + room.quadsCount + after[0], after[2], gRoomList);
            facesFloorMasks(masks, facesSlot(gRoomList.link));
        }
    }
#endif
    stageEnd(STAGE_ROOMS);
#ifndef RENDER_LAB
    // water's shimmers all at once: room by room, between the rooms' faces, the two would turn each other
    // out of the cache
    stageBegin(STAGE_SLAVE_SHIMMERS);
    *uncached(&gSlaveShimmers) = facesShimmersFrame(gFrameRooms, gFrameRoomCount, roomsLevelTable(), roomsGeometryTable(),
                                                    fades, gRoomList, gRoomRun.frame);
    stageEnd(STAGE_SLAVE_SHIMMERS);
#endif
    if (!dspBusy()) {
        help(false);    // the DSP done with the meshes (else the next frame's work first, while it ends them)
    }
    if (*uncached(&gNextWork))
    {
        // the frame's numbers before the next frame's work (the master reads
        // them as it joins); the near half the slave's if the work is done
        shared->work = ticksCycles(t0, ticks()) - wait;
        shared->wait = wait;
        shared->slaveJoins = !work;
        shared->roomsDone = 1;
        int32_t after = 0;
        if (work)
        {
            while (!shared->drawListDone) {
                busPause();
            }
            uint32_t a = ticks();
            work();
            after = ticksCycles(a, ticks());
        }
        *uncached(&gNextAfter) = after;
        help(true);
        // the near half the slave's: at once if the master's waiting on it, else after the next rooms'
        // start, which needn't wait for the master's draws
        const auto join = [&]() {
            stageBegin(STAGE_DRAWS_WAIT);
            while (!shared->drawsDone) {
                busPause();
            }
            cachePurge();       // the master's mesh list
            stageEnd(STAGE_DRAWS_WAIT);
            stageBegin(STAGE_SLAVE_JOIN);
            shared->nearLast = gJoin(&gRoomList, &gMeshList, facesLinkBase(gFrameCmds),
                                              (uint16_t*)&shared->nearHead, JOIN_SPLIT - 1);
            stageEnd(STAGE_SLAVE_JOIN);
            shared->joined = 1;
        };
        const bool joinFirst = !work && shared->drawsDone;
        if (joinFirst) {
            join();
        }
        if (gNextWalked)
        {
            gNextWalked = false;
            nextRoomsStart();
        }
        if (!work && !joinFirst) {
            join();
        }
        if (*uncached(&gNextRooms))
        {
            // nothing more of this frame's: the next one's rooms, as far as they get before it starts
            stageBegin(STAGE_AHEAD);
            cachePurge();       // the last rotations read from where these will come
            *uncached(&gAheadOn) = 1;
            verticesAhead(uncached(&gAheadStop), gAheadRooms, gAheadFrom);
            stageEnd(STAGE_AHEAD);
        }
        return;
    }
    *uncached(&gSlaveStages.roomsDone) = 1;
    help(true);
    stageBegin(STAGE_DRAWS_WAIT);
    uint32_t w0 = ticks();
    while (!*uncached(&gSlaveStages.drawsDone)) {
        busPause();
    }
    wait += ticksCycles(w0, ticks());
    cachePurge();       // the master's mesh list
    stageEnd(STAGE_DRAWS_WAIT);
    stageBegin(STAGE_SLAVE_JOIN);
    shared->nearLast = gJoin(&gRoomList, &gMeshList, facesLinkBase(gFrameCmds),
                                      (uint16_t*)&shared->nearHead, JOIN_SPLIT - 1);
    stageEnd(STAGE_SLAVE_JOIN);
    shared->work = ticksCycles(t0, ticks()) - wait;
    shared->wait = wait;
}

// The pose's share and the feed's: the slave's items (gPoseSlave), and the
// master's mesh jobs to feed before the slave's first.
static uint32_t slaveShare(int32_t &part)
{
    uint32_t items = poseCount(), slaveItems = 0;
    part = verticesJobs();
    for (uint32_t i = 0; i < items; i++)
    {
        slaveItems += gPoseSlave[i];
        if (gPoseSlave[i] && poseDraws(i) && part == verticesJobs() && verticesJobOfDraw(poseFirstDraw(i)) >= 0) {
            part = verticesJobOfDraw(poseFirstDraw(i));
        }
    }
    return slaveItems;
}

// The draws whose vertices are projected before their faces are made: each
// half's code then stays in the 4 KB cache from draw to draw, where a draw's
// two halves in turn put each other's out.
#ifndef DRAWS_AHEAD
#define DRAWS_AHEAD 32
#endif

// Stages 1, 2 and 3 together (calls: the draw list made and posed here, the
// slave walking meanwhile), or 2 and 3 on draws given.
static FrameTimes stagesTogether(const FrameCalls* calls, const FrameDraws* given, int32_t bias)
{
    bool posed = calls != nullptr;
    bool early = posed && calls->started;   // the slave on the rooms already
    FrameTimes s = {};
    SlaveStages* shared = uncached(&gSlaveStages);
    if (!early)
    {
        frameNextDrop();
#ifndef RENDER_LAB
        facesShimmersReset();
#endif
        shared->roomsDone = shared->drawsDone = shared->posed = shared->walked = 0;
        shared->drawListDone = shared->hintsFree = shared->slaveJoins = shared->joined = shared->fed = 0;
        shared->roomsReady = !posed;
        shared->walks = !posed ? WALK_NONE : calls->walked ? WALK_MASTER : WALK_SLAVE;
        shared->poses = 0;
        shared->early = 0;
        shared->listFree = 1;
        if (!*uncached(&gNextRooms)) {      // else the frame before's flush cleared them, read
            dspEndsClear();
        }
    }
    int32_t part = verticesJobs();
    uint32_t slaveItems = 0;
    const DrawList &list = drawsList();
    uint32_t t0 = ticks();
    if (posed)
    {
        poseMatrices((const PoseMatrix*)calls->matrices, calls->matrixLights);
        if (!early) {
            slaveRun(slaveRooms, nullptr);
        }
        stageBegin(STAGE_DRAW_LIST);
        roomsItemsTest(calls->walked && !gLevel.itemsAnywhere);    // the walk's entries there to test the items by
        draws(calls->calls, calls->count, calls->items, calls->base);
        int32_t bodyCount = bodiesFrame(calls->calls, calls->count, calls->items, list, gBodies);
        verticesDrawsSet(list.draws, list.drawCount, poseXforms(), gLevel.faceSets, gBodies, bodyCount);
        poseUseDoors(list);
        shared->drawListDone = 1;
        stageEnd(STAGE_DRAW_LIST);
        stageBegin(STAGE_WALK_WAIT);
        uint32_t w0 = ticks();
        while (!shared->walked) {
            busPause();
        }
        s.masterWait += ticksCycles(w0, ticks());
        cachePurge();   // the rooms the slave walked
        stageEnd(STAGE_WALK_WAIT);
        stageBegin(STAGE_PLAN);
        int32_t fills;
        roomsFills(fills);
        if (!early) {
            frameSplit(list.draws, list.drawCount, fills);
        }
        frameListsStart(!early);
        frameHintsBegin();
        framePlan(bias, !early, true);
        slaveItems = slaveShare(part);
        shared->poses = slaveItems;
        verticesClaimMasters();
        shared->roomsReady = 1;
        stageEnd(STAGE_PLAN);
    }
    else
    {
        shared->drawListDone = 1;
        frameHintsBegin();
        verticesRoomsBegin();
        verticesClaimMasters();
        slaveRun(slaveRooms, nullptr);
    }
    if (posed)
    {
        stageBegin(STAGE_POSE);
        poseShare(0, gPoseSlave);
        poseStatics();
        poseGiven();
        stageEnd(STAGE_POSE);
    }
    stageBegin(STAGE_FEED);
    verticesMeshesFeed(0, part);
    stageEnd(STAGE_FEED);
    if (slaveItems)
    {
        stageBegin(STAGE_POSE_WAIT);
        uint32_t w0 = ticks();
        while (!shared->posed) {
            busPause();
        }
        s.masterWait += ticksCycles(w0, ticks());
        poseDropShare(gPoseSlave);
        stageEnd(STAGE_POSE_WAIT);
        stageBegin(STAGE_FEED);
        verticesMeshesFeed(part);
        stageEnd(STAGE_FEED);
    }
    stageBegin(STAGE_CHUNKS);
    bool meshes = false;
    verticesMasterRooms(s.masterWait, meshes);
    if (!meshes) {
        verticesMeshesStart(s.masterWait);
    }
    stageEnd(STAGE_CHUNKS);
    if (posed && !calls->inventory) {
        shared->fed = 1;    // the slave may project the draws' meshes from the last back
    }
    stageBegin(STAGE_DRAWS);
    const uint8_t* sets = gLevel.faceSets;
    uint32_t slaveEnd = 0;
    const DrawScene* draws = posed ? list.draws : given->draws;
    uint32_t drawCount = posed ? list.drawCount : given->count;
    if (posed && calls->inventory)
    {
        gMeshList.shade = nullptr;
        if (gRingOrders)
        {
            ringDraws(list, calls->matrixLights, sets, s.masterWait);
            drawCount = 0;
        }
    }
    if (posed) {
        frameHinted(gHinted, hintsDraws(list.hinted, list.hintedCount, gHinted, MAX_HELD));
    } else {
        frameHinted(given->hinted, given->hintedCount);
    }
    shared->hintsFree = !gHintedCount;
    if (posed)
    {
        // the fills past the draw distance the walk found (render.cpp
        // renderVoid: a rectangle of colour 0 behind everything), before the
        // draws
        int32_t fills;
        const int32_t (*fill)[4] = roomsFills(fills);
        for (int32_t k = 0; k < fills && *uncached(&gFacesVoidWay) == FACE_VOIDS_DRAWN; k++)
        {
            Vertex v[2] = {};
            v[0].x = fill[k][0];
            v[0].y = fill[k][1];
            v[0].z = int16_t(gFillColour);
            v[1].x = fill[k][2] - fill[k][0];
            v[1].y = fill[k][3] - fill[k][1];
            const Face face = { FACE_LINE_H, nullptr, { 0 } };
#ifdef STEPWISE
            stepMark(1, gMeshList, STEP_FILL);
#endif
            facesOtherAsm(&face, v, OT_SIZE - 1, &gMeshList);
        }
    }
    const Vertex* made[DRAWS_AHEAD];    // the vertices of the draws up to madeEnd (verticesDraws)
    uint32_t madeEnd = 0;
    uint32_t leadEnd = 0;               // frameLead's
    int32_t lead = 0;
    uint32_t stop = 0;                  // the draw that either ends at, whichever's first
    for (uint32_t i = 0; i < drawCount; i++)
    {
        if (i == stop)
        {
            if (lead && i == leadEnd) {
                frameLeadBack(lead);
            }
            if (i == madeEnd)
            {
                madeEnd = i + DRAWS_AHEAD < drawCount ? i + DRAWS_AHEAD : drawCount;
                drawsMade(i, madeEnd, made, s.masterWait);
            }
            stop = lead && leadEnd < madeEnd ? leadEnd : madeEnd;
        }
        if (!slaveEnd && shared->roomsDone) {
            slaveEnd = ticksCycles(t0, ticks());
        }
        const DrawScene &d = draws[i];
#ifdef STEPWISE
        stepMark(1, gMeshList, STEP_DRAW | d.type << 16 | d.mesh);
#endif
        if (d.type == DRAW_COPY)
        {
            // a sprite's face or a run of rectangles: the draw list's made, or given
            if (posed) {
                for (int32_t f = d.first, end = d.first + d.count; f < end; f++) {
                    facesOtherFan(list.faces + f, list.vertices + 2 * f, d.bucket, &gMeshList);
                }
            } else {
                facesOtherFan(given->copies + d.first, given->copyVertices, d.bucket, &gMeshList);
            }
            continue;
        }
        const Vertex* vertices = made[i % DRAWS_AHEAD];
        if (!vertices)
            continue;
        const FaceSet* set = d.type == DRAW_SHADOW ? facesShadow()
                                                   : (const FaceSet*)(sets + ((const uint32_t*)sets)[d.mesh]);
        int32_t inside = posed ? verticesInsideOf(i) : d.inside;
        uint32_t mode = inside ? MESH_INSIDE : 0;
        if (d.flags & (FACE_WATER | FACE_ON_TOP | FACE_GRID))
        {
            mode |= (d.flags & FACE_WATER ? MESH_WATER : 0) | (d.flags & FACE_ON_TOP ? MESH_ON_TOP : 0);
            if (d.flags & FACE_GRID)
            {
                if ((d.flags & LEAD_FLAGS) != LEAD_ASKED) {
                    mode |= MESH_GRID | (d.flags >> FACE_HIDDEN_SHIFT & ((1 << MESH_HIDDEN_BITS) - 1)) << MESH_HIDDEN_SHIFT;
                }
                else if (!lead)
                {
                    leadEnd = frameLead(draws, drawCount, i, lead);
                    if (leadEnd < stop) {
                        stop = leadEnd;
                    }
                }
            }
        }
        const bool windowed = posed && d.count;     // draws.s .Ldraw gives none for the whole frame
        if (windowed && !frameWindow(d, i, set, const_cast<Vertex*>(vertices), mode))
            continue;
        Command* const first = (Command*)gMeshList.cmd;
        frameMesh(i, set, vertices, mode, d.type == DRAW_MESH ? d.bucket : 0);
        if (windowed && gUnionClip) {
            frameUnionMark(first, (Command*)gMeshList.cmd);
        }
    }
    if (lead) {
        frameLeadBack(lead);
    }
    frameHintsPlace(true, s.masterWait);
    shared->hintsFree = 1;
#ifndef RENDER_LAB
    if (posed)
    {
        stageBegin(STAGE_SHIMMERS);
        facesShimmersFrame(gFrameRooms, gFrameRoomCount, roomsLevelTable(), roomsGeometryTable(),
                           roomsFadesOf(gFrameRooms), gMeshList, gRoomTextures.frame);
        stageEnd(STAGE_SHIMMERS);
    }
#endif
    frameEnds(posed && calls->started);
    gMeshList.shade = gLevel.shade[0];
    shared->drawsDone = 1;
    stageEnd(STAGE_DRAWS);
    stageBegin(STAGE_SLAVE_WAIT);
    uint32_t w0 = ticks();
    uint32_t drawsEnd = ticksCycles(t0, w0);
    while (!shared->roomsDone) {
        busPause();
    }
    s.masterWait += ticksCycles(w0, ticks());
    s.late = int32_t(drawsEnd) - int32_t(slaveEnd ? slaveEnd : ticksCycles(t0, ticks()));
    uint32_t roomsSeen = ticks();
    cachePurge();       // the slave's room list
    stageEnd(STAGE_SLAVE_WAIT);
    stageBegin(STAGE_JOIN);
    uint16_t* farLast = gJoin(&gRoomList, &gMeshList, facesLinkBase(gFrameCmds),
                                       facesLinkField(gFrameCmds, 0), JOIN_SPLIT << 16 | (JOIN_PAIRS - 1));
    stageEnd(STAGE_JOIN);
    if (!*uncached(&gNextWork))
    {
        stageBegin(STAGE_SLAVE_WAIT);
        w0 = ticks();
        slaveWait();
        s.masterWait += ticksCycles(w0, ticks());
        stageEnd(STAGE_SLAVE_WAIT);
    }
    else if (shared->slaveJoins)
    {
        stageBegin(STAGE_SLAVE_WAIT);
        w0 = ticks();
        while (!shared->joined) {
            busPause();
        }
        s.masterWait += ticksCycles(w0, ticks());
        stageEnd(STAGE_SLAVE_WAIT);
    }
    else
    {
        // the near half too: the slave is on the next frame's work
        stageBegin(STAGE_JOIN);
        shared->nearLast = gJoin(&gRoomList, &gMeshList, facesLinkBase(gFrameCmds),
                                          (uint16_t*)&shared->nearHead, JOIN_SPLIT - 1);
        stageEnd(STAGE_JOIN);
    }
    cachePurge();       // the link fields the slave's half set, of commands this CPU made
    uint16_t* nearLast = shared->nearLast;
    if (nearLast == &uncached(&gSlaveStages)->nearHead || nearLast == &gSlaveStages.nearHead) {
        *farLast = facesLink(gFrameEnd);    // the near half had no commands
    }
    else
    {
        *farLast = shared->nearHead;
        *nearLast = facesLink(gFrameEnd);
    }
    gListClip[0] = gListClip[1] = 0;
    gListClip[2] = 352 - 1;
    gListClip[3] = gFrameHeight - 1;
    if (gUnionClip)
    {
        int32_t box[4] = { 0x7FFF, 0x7FFF, -0x7FFF, -0x7FFF };
        for (uint32_t i = 0; i < gFrameRoomCount; i++)
        {
            const int32_t* clip = gFrameRooms[i].clip;
            if (!frameWindowed(clip))
                continue;
            box[0] = clip[0] < box[0] ? clip[0] : box[0];
            box[1] = clip[1] < box[1] ? clip[1] : box[1];
            box[2] = clip[2] > box[2] ? clip[2] : box[2];
            box[3] = clip[3] > box[3] ? clip[3] : box[3];
        }
        if (box[0] <= box[2])
        {
            gListClip[0] = box[0] < 0 ? 0 : box[0];
            gListClip[1] = box[1] < 0 ? 0 : box[1];
            gListClip[2] = box[2];     // a window's right and bottom are past its last pixel: one more kept
            gListClip[3] = box[3];
        }
    }
#ifndef RENDER_LAB
    facesUnderFloor(gFrameRooms, gFrameRoomCount, roomsLevelTable(), gRoomList, gFrameCmds, gUnionClip ? gListClip : nullptr);
#endif
#ifdef HW_LOG
    paintRoom();
#endif
    verticesEnd(uncached(&gNextRooms));
    gListRooms = facesSlot(gRoomList.link);
    if (early) {
        gRoomsUsed = gListRooms - 1;
    }
    gListMeshFirst = gMeshFirst;
    gListEnd = gFrameEnd;
    // the slave's next-frame work after its rooms (the last time it ran) ends
    // the slave's part of the frame: the master's draws may end that much
    // later than the slave's rooms, less what the master does after them
    int32_t after = *uncached(&gNextAfter) - int32_t(ticksCycles(roomsSeen, ticks()));
    if (after > 0) {
        s.late -= after;
    }
    s.wall = ticksCycles(t0, ticks());
    uint32_t ends[2], roomsAt, meshesAt;
    if (dspEnds(ends, 2) == 2)
    {
        verticesDspStarts(roomsAt, meshesAt);
        if (posed) {
            roomsAt = slaveTickOnMaster(roomsAt);    // the slave started them
        }
        s.dsp = ticksCycles(roomsAt, ends[0]) + ticksCycles(meshesAt, ends[1]);
    }
    s.masterWork = s.wall - s.masterWait;
    s.slaveWork = *uncached(&gSlaveStages.work);
    s.slaveWait = *uncached(&gSlaveStages.wait);
    return s;
}

void frameFar(int32_t far)
{
    roomsFar(far);
    verticesFar(far);
    facesFar(far);
    drawsFar(far);
}

void frameRoomsStart(bool listFree)
{
    SlaveStages* shared = uncached(&gSlaveStages);
    shared->roomsDone = shared->drawsDone = shared->posed = shared->walked = 0;
    shared->drawListDone = shared->hintsFree = shared->slaveJoins = shared->joined = shared->fed = 0;
    shared->roomsReady = 1;
    shared->walks = WALK_MASTER;
    shared->poses = 0;
    shared->early = 1;
    shared->listFree = listFree;
    if (!*uncached(&gNextRooms)) {      // else the frame before's flush cleared them, read
        dspEndsClear();
    }
#ifndef RENDER_LAB
    facesShimmersReset();
#endif
    aheadStop();
    slaveRun(slaveRooms, nullptr);
}

void frameListFree()
{
    *uncached(&gSlaveStages.listFree) = 1;
}

static inline int32_t voidMin(int32_t a, int32_t b)
{
    return a < b ? a : b;
}

static inline int32_t voidMax(int32_t a, int32_t b)
{
    return a > b ? a : b;
}

FrameVoids frameVoids()
{
    const CommandList* rooms = uncached(&gRoomList);
    const CommandList* meshes = uncached(&gMeshList);
    FrameVoids v;
    v.x0 = voidMin(rooms->voidX0, meshes->voidX0);
    v.y0 = voidMin(rooms->voidY0, meshes->voidY0);
    v.x1 = voidMax(rooms->voidX1, meshes->voidX1);
    v.y1 = voidMax(rooms->voidY1, meshes->voidY1);
    v.area = rooms->voidArea + meshes->voidArea;
    int32_t fills;
    const int32_t (*fill)[4] = roomsFills(fills);
    for (int32_t k = 0; k < fills; k++)
    {
        if (fill[k][0] > fill[k][2] || fill[k][1] > fill[k][3])
            continue;
        v.x0 = voidMin(v.x0, fill[k][0]);
        v.y0 = voidMin(v.y0, fill[k][1]);
        v.x1 = voidMax(v.x1, fill[k][2]);
        v.y1 = voidMax(v.y1, fill[k][3]);
        v.area += (fill[k][2] - fill[k][0] + 1) * (fill[k][3] - fill[k][1] + 1);
    }
    return v;
}

void frameEnds(bool scene)
{
    gFrameEnd = facesSlot(gMeshList.link);
    // what the next scene frame keeps for its draws, from a frame of the
    // scene's: the inventory's few would leave the first frame after it
    // too little room, its objects cut off (issue 286)
    if (scene) {
        gMeshesUsed = gFrameEnd + 1 - gMeshFirst;
    }
    gFrameCmds[0] = gClear;
    gFrameCmds[gFrameEnd].w[0] = CMD_END << 16;
}

FrameTimes frameRun(const FrameCalls &calls, int32_t bias)
{
    return stagesTogether(&calls, nullptr, bias);
}

FrameTimes frameDraws(const FrameDraws &draws, int32_t bias)
{
#ifdef RENDER_LAB
    gGiven = &draws;
    const FrameTimes times = stagesTogether(nullptr, &draws, bias);
    gGiven = nullptr;
    return times;
#else
    return stagesTogether(nullptr, &draws, bias);
#endif
}

void framePlan(int32_t bias, bool posed, bool started)
{
    memset(gPoseSlave, 0, sizeof(gPoseSlave));
    if (!posed || poseCount() > MAX_DRAW_ITEMS)
    {
        verticesPlan(bias, 0, started);
        return;
    }
    int32_t master, slave, masterPose = 0, slavePose = 0, idle = verticesSlaveIdle();
    verticesPredicted(master, slave);
    master += bias;
    int32_t prices[MAX_DRAW_ITEMS];
    for (uint32_t i = 0; i < poseCount(); i++)
    {
        prices[i] = posePrice(i);
        masterPose += prices[i];
    }
    while (1)
    {
        int32_t best = -1, price = 0;
        for (uint32_t i = 0; i < poseCount(); i++)
        {
            int32_t p = prices[i];
            if (!gPoseSlave[i] && p > price && master + masterPose - p >= slave + X_MAX(slavePose + p - idle, 0) &&
                masterPose - p >= slavePose + p - idle)
            {
                best = i;
                price = p;
            }
        }
        if (best < 0)
            break;
        gPoseSlave[best] = 1;
        masterPose -= price;
        slavePose += price;
    }
    verticesPlan(bias + masterPose - X_MAX(slavePose - idle, 0), masterPose, started);
}

uint32_t frameUpload()
{
#ifdef STEPWISE
    gStepUploaded[0] = gStepHead[0];
    gStepUploaded[1] = gStepHead[1];
#endif
    texturesUpload(gFrameTextures);
    int32_t rooms = gListRooms, first = gListMeshFirst, meshes = gListEnd + 1 - first;
    volatile uint16_t* const userClip = (volatile uint16_t*)(VDP1_VRAM + 0x20);  // render.cpp: the list's second
    userClip[6] = uint16_t(gListClip[0]);
    userClip[7] = uint16_t(gListClip[1]);
    userClip[10] = uint16_t(gListClip[2]);
    userClip[11] = uint16_t(gListClip[3]);
    dmaToVdp1(gFrameCmds, VRAM_FRAME_CMDS, rooms * sizeof(Command));
    dmaToVdp1(gFrameCmds + first, VRAM_FRAME_CMDS + first * sizeof(Command), meshes * sizeof(Command));
    dmaToVdp1(gFrameGrd, VRAM_GOURAUD_BASE, rooms * sizeof(gFrameGrd[0]));
    if (meshes > 1)     // (a frame without draws has the end alone, which takes no table)
    {
        dmaToVdp1(gFrameGrd + first, VRAM_GOURAUD_BASE + first * sizeof(gFrameGrd[0]),
                  (meshes - 1) * sizeof(gFrameGrd[0]));
    }
    dmaWait();
#ifdef DEPTH_STUDY
    memset(gDepthStudy, 0, sizeof(gDepthStudy));    // the next list's faces alone, when it comes here
#endif
    return (rooms + meshes) * sizeof(Command) + (rooms + meshes - 1) * sizeof(gFrameGrd[0]);
}

}
