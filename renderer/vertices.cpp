// Vertices (vertices.h): the DSP's programs fed and started, the CPUs'
// projection of what they hand over.
#include "vertices.h"
#include "draws.h"
#include "rooms.h"
#include "platform.h"

#include "dsp.h"
#include "meshrot_dsp.h"
#include "roomrot_dsp.h"

#include <stddef.h>
#include <string.h>

namespace render {

#define FIXED_SHIFT     14
#define VIEW_DIST       (1024 * 20)
#define VIEW_MIN_F      (64 << FIXED_SHIFT)
#define VIEW_MAX_F      (VIEW_DIST << FIXED_SHIFT)
#define FRAME_WIDTH     352
#define FRAME_HEIGHT    224
#define P_MAX           0x007FF000  // projected 2047 << 12
#define XY_MAX          0x007FFF00  // view x, y whose >> 8 fits in 16 bits
#define DIV_ENTRIES     1281        // divTable's, z >> 4 of what's held to the far plane
#define DIV_SCALED_FROM 64          // z 1024: roomproject.s's Z_FAST
#define COORD_MAX       1023        // VDP1_COORD_MAX
#define FOG_MIN         12288
#define SHADE_MAX       8191        // shade << 8 at its darkest
#define CLIP_FRAME      0x01
#define CLIP_LEFT       0x02
#define CLIP_RIGHT      0x04
#define CLIP_TOP        0x08
#define CLIP_BOTTOM     0x10
#define CLIP_PLANE      0x20
#define MESH_LIGHT_NORMALS  1
#define MESH_LIGHT_SHADES   2
#define SHADOW_VERTICES 8
#define MAX_ROOMS       64
#define MAX_ROOM_VERTICES   (MAX_VERTICES - ROOMS_VERTICES_BOTTOM + 3 * MAX_ROOMS)
#define MAX_MESH_VERTICES   (MASTER_VERTICES + 3 * MAX_DRAWS)

static const int8_t kWibble[64] = {     // twice over: roomproject.s adds the phase to the base
    0, 0, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 0,
    0, 0, -1, -1, -1, -2, -2, -2, -2, -2, -2, -2, -1, -1, -1, 0,
    0, 0, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 0,
    0, 0, -1, -1, -1, -2, -2, -2, -2, -2, -2, -2, -1, -1, -1, 0
};

// A room's job for roomrot.dsp (renderer/gen_roomrot.py).
struct RoomDspJob
{
    uint32_t vertices;          // / 4
    uint32_t out;               // / 4
    int32_t groups;             // of 4 vertices: 0 ends the list
    int32_t m[12];              // t m0 m1 m2 a row, m times 1024 (and t times 256 there)
    uint32_t scale;             // s: z * s >> 16 within [16, 64) for the z it projects
    uint32_t scaleM;            // s << 6
};
static_assert(sizeof(RoomDspJob) == 17 * 4, "roomrot.dsp's job");
static_assert(sizeof(RoomProjected) == 12 && offsetof(RoomProject, room) == 92 && offsetof(RoomProject, zFirst) == 96 &&
              offsetof(RoomProject, base) == 104 && offsetof(RoomProject, zTable) == 116 &&
              offsetof(RoomProject, pointsEnd) == 120, "roomproject.s's RoomProject");

// roomrot.dsp's 1 / z: T << 16 for T = 2^18 / u to the nearest, u = 16 .. 63 (MD0 16 on), and the step to
// the next T (MD3 16 on).
#define ROOM_TABLE_FIRST    16
#define ROOM_TABLE_END      64
static uint32_t gRoomTable[2][ROOM_TABLE_END - ROOM_TABLE_FIRST];

// A mesh's job for meshrot.dsp (lab/gen_meshrot.py): its coefficients ready
// to use, its groups as the level keeps them.
struct MeshDspJob
{
    int32_t k[16];              // 4t 4m 4m 4m a row; ambient << 16 | 0xFFFF less 128 times the
                                // rest's sum, then l * range * -4
    uint32_t src;               // its groups / 4
    int32_t groups;             // of 4 vertices; 0 ends the list
    uint32_t entry;             // where the DSP begins a group: at its normals, or its coordinates
    uint32_t place;             // where a group lands in the DSP's data RAM: 0, or 4 without normals
    uint32_t longwords;         // a group's: 10, or 6
    uint32_t scale;             // its depths' s, the DSP's projection (JOB_PROJECTED), or 0: none
    uint32_t scale32;           // ... times 32
};

// The plan's prices, SH-2 cycles a unit (Mednafen, the ledge, each stage
// run alone): the work each CPU has as the counts predict it.
#define PLAN_ROOM_VERTEX    125     // projected
#define PLAN_ROOM_FACE      228     // a face given, to commands
#define PLAN_MESH_JOB       456     // fed
#define PLAN_MESH_VERTEX    63      // projected
#define PLAN_MESH_FACE      138     // a face given, to commands
#define PLAN_DSP_VERTEX     102     // a room's, turned and projected on the DSP (test_roomrot.py)

// A mesh's parts as its jobs take them, once for the level's mesh (a
// shadow's slot's, its groups made each frame).
struct MeshParts
{
    int32_t count;
    int32_t price;              // its job's, as the plan predicts it
    int32_t normals;            // its groups hold its normals
    const uint8_t* shades;      // MESH_SHADES'
    int32_t intensity;
    const uint32_t* packed;     // its groups (its record's, or a shadow's slot's)
    const int16_t* center;      // a mesh's bounding sphere, or none (a shadow)
    int32_t radius;
    int32_t faces;              // its quads and triangles: its commands at most
};

// A mesh's projection and shading, as feeding it to the DSP set them up.
struct MeshJob
{
    Vertex* out;                // its vertices: the DSP's output, projected in place (whole groups)
    const MeshParts* parts;
    const DrawXform* xform;
    int32_t inside;             // JOB_INSIDE, JOB_PROJECTED, or 0
    int32_t shading;            // MeshShading
    int32_t far;                // might reach past 1 << 29 in z: the DSP's z >> 14 would wrap, so
                                // the vertices are worked out here (meshExact)
};

// A job's mesh lies wholly inside the frame and between the planes; and its
// depths within 63 : 31 of each other, so the DSP projects it too: its
// vertices come back finished (meshrot.dsp).
enum { JOB_INSIDE = 1, JOB_PROJECTED = 2 };

// meshrot.dsp's 1 / z: T << 16 for T = 2^35 / u at u = (31 + j) << 16 (MD0
// 31 on), and the step to the next T (MD3 31 on).
static uint32_t gProjectTable[2][32];

// meshfeed.s's offsets
static_assert(offsetof(MeshJob, parts) == 4 && offsetof(MeshJob, xform) == 8 &&
              offsetof(MeshJob, inside) == 12 && offsetof(MeshJob, shading) == 16 &&
              offsetof(MeshJob, far) == 20 && sizeof(MeshJob) == 24, "meshfeed.s's MeshJob");
static_assert(offsetof(MeshParts, count) == 0 && offsetof(MeshParts, normals) == 8 &&
              offsetof(MeshParts, shades) == 12 && offsetof(MeshParts, intensity) == 16 &&
              offsetof(MeshParts, packed) == 20 && offsetof(MeshParts, center) == 24 &&
              offsetof(MeshParts, radius) == 28, "meshfeed.s's MeshParts");
static_assert(offsetof(MeshDspJob, src) == 64 && offsetof(MeshDspJob, scale) == 84 && sizeof(MeshDspJob) == 92,
              "meshfeed.s's MeshDspJob");
static_assert(offsetof(DrawXform, ambient) == 48 && offsetof(DrawXform, light) == 56 &&
              offsetof(DrawXform, shadow) == 62, "meshfeed.s's DrawXform");

extern "C" void verticesFeedAsm(MeshJob* jobs, int32_t count, MeshDspJob* dsp, const uint32_t* tails);

// A job's last three longwords, without normals then with: where a group
// begins, where it lands in MD2, its longwords.
static const uint32_t kTails[6] = { MESHROT_DSP_COORDS, 4, 6, MESHROT_DSP_NORMALS, 0, 10 };

static const FaceRoom* gRooms;     // the frame's (verticesRoomsSet)
static uint32_t gRoomCount;
static const DrawScene* gDraws;     // ... and its draws (verticesDrawsSet)
static uint32_t gDrawCount;
static const uint8_t* gStore;       // the level's meshes (MeshStore)
static uint32_t gMeshCount;         // ... its records

// The rooms' vertices as the DSP leaves them, a room's at its own place
// (whole groups of 4), and their jobs; each room's scale, the z << 16 the
// DSP projects (from, how far on: 0, none), its bases (vertices.h
// RoomProject).
static RoomProjected gRoomProjected[MAX_ROOM_VERTICES] __attribute__((aligned(16)));
static int32_t gRotatedAt[MAX_ROOMS];
static uint8_t gRoomSafe[MAX_ROOMS];        // RoomSafe
static uint32_t gRoomScale[MAX_ROOMS];
static int32_t gRoomFirst[MAX_ROOMS], gRoomSpan[MAX_ROOMS];
static int32_t gRoomBase[MAX_ROOMS][3];
static uint8_t gRoomReach[MAX_LEVEL_ROOMS][3];  // the largest x y z byte among a level room's vertices
uint16_t* gDivNear;
int16_t* gDivScaled;
static int16_t* gDivFar;                    // RoomProject's farTable
static int32_t gRoomsPredicted;     // the plan's prediction of their projection and faces
static int32_t gRoomsFaces;         // their quads and triangles
static RoomDspJob gRoomJobs[MAX_ROOMS + 1];

// The shadows' groups, made each frame (then 10 longwords meshrot.dsp reads
// past the last; a mesh's are its record's); each mesh's parts, then the
// shadows' slots'; the frame's jobs and the plan's prediction of them, the
// DSP's of each; their vertices, a job's after another, whole groups, after
// a group's room for meshrot.dsp's first output, of nothing.
static uint32_t* gMeshPacked;
static MeshParts* gParts;
static const MeshParts* gShadowParts;
static const MeshParts* gShadowPartsEnd;
static MeshJob gJobs[MAX_DRAWS];
static int32_t gJobsPredicted;
static int32_t gJobsFaces;      // the jobs' faces: their commands at most
static MeshDspJob gDspJobs[MAX_DRAWS + 1];
static int32_t gJobCount;
static int32_t gJobOfDraw[MAX_DRAWS];      // a draw's job, or -1
static Vertex gMeshOut[4 + MAX_MESH_VERTICES] __attribute__((aligned(16)));
static Vertex* const gMeshVertices = gMeshOut + 4;

static inline Vertex* roomVertices(const FaceRoom &room)
{
    return (Vertex*)room.vertices;
}

static inline int32_t clamp(int32_t v, int32_t lo, int32_t hi)
{
    return v < lo ? lo : v > hi ? hi : v;
}

// A row times a vertex plus the translation, wrapping as the
// multiply-accumulate unit does.
static inline int32_t row(const int32_t* m, int32_t t, int32_t x, int32_t y, int32_t z)
{
    return int32_t(uint32_t(t) + uint32_t(m[0]) * uint32_t(x) + uint32_t(m[1]) * uint32_t(y) +
                   uint32_t(m[2]) * uint32_t(z));
}

// The order the DSP turns the rooms in (its k-th job's room), and each
// room's place in it: the rooms done counts in that order.
static uint8_t gRoomOrder[MAX_ROOMS];
static uint8_t gRoomTurn[MAX_ROOMS];

static void roomOrder(const uint8_t* order)
{
    for (uint32_t k = 0; k < gRoomCount; k++)
    {
        gRoomOrder[k] = order[k];
        gRoomTurn[order[k]] = k;
    }
}

static void chunksLay();
static int32_t gFar = VIEW_DIST;

void verticesRoomReach(uint32_t room, const RoomVertex* points, int32_t count)
{
    uint8_t* reach = gRoomReach[room];
    reach[0] = reach[1] = reach[2] = 0;
    for (int32_t k = 0; k < count; k++)
    {
        const RoomVertex &p = points[k];
        reach[0] = p.x > reach[0] ? p.x : reach[0];
        reach[1] = p.y > reach[1] ? p.y : reach[1];
        reach[2] = p.z > reach[2] ? p.z : reach[2];
    }
}

// n / d, both positive
static inline int32_t divide(int32_t n, int32_t d)
{
#ifdef RENDER_LAB
    return n / d;
#else
    volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
    divider[0] = d;     // DVSR
    divider[1] = n;     // DVDNT: divides
    return divider[1];
#endif
}

// v >> 8 to the floor, without the library's call for a shift of a signed value by 8 (-Os)
static inline int32_t floor8(int32_t v)
{
    return int32_t(uint32_t(v) >> 8) | (v < 0 ? int32_t(0xFF000000) : 0);
}

// A room's row over its box: its sum at its least and its most (reach the largest x y z byte among its vertices).
static inline void roomRow(const int16_t* m, int32_t t, const uint8_t* reach, int32_t &lo, int32_t &hi)
{
    lo = hi = t;
    for (int32_t k = 0; k < 3; k++)
    {
        const int32_t v = 4 * (int32_t(m[k]) * reach[k]);
        if (v < 0) {
            lo += v;
        } else {
            hi += v;
        }
    }
}

// Room i's box: what its vertices are sure of (RoomSafe), and the DSP's scale for them: z * s >> 16 within
// [16, 64) for the z within the room's box between VIEW_EXACT and the far plane, as many as a scale holds,
// the farthest first; and the bases its odd vertices' x y z come back from.
static void roomScale(uint32_t i, const FaceRoom &r, const uint8_t* reach)
{
    int32_t xlo, xhi, ylo, yhi, zlo, zhi;
    roomRow(r.m, r.t[0], reach, xlo, xhi);
    roomRow(r.m + 3, r.t[1], reach, ylo, yhi);
    roomRow(r.m + 6, r.t[2], reach, zlo, zhi);
    uint32_t safe = 0;
    const int32_t bound = 0x7FFF00;     // view x, y whose >> 8 fits in 16 bits
    if (xhi <= bound && xlo >= -bound && yhi <= bound && ylo >= -bound) {
        safe = ROOM_SAFE_XY;
    }
    // in world units: the bases, the least of each, and z's most
    xlo = floor8(xlo);
    ylo = floor8(ylo);
    zlo = floor8(zlo);
    zhi = floor8(zhi);
    gRoomBase[i][0] = xlo;
    gRoomBase[i][1] = ylo;
    gRoomBase[i][2] = zlo;
    if (floor8(xhi) - xlo < 0x10000 && floor8(yhi) - ylo < 0x10000 && zhi - zlo < 0x10000) {
        safe |= ROOM_SAFE_VIEW;
    }
    const int32_t a = zlo > VIEW_EXACT ? zlo : VIEW_EXACT;
    const int32_t b = zhi < gFar ? zhi + 1 : gFar;
    int32_t s = (ROOM_TABLE_FIRST << 16) / VIEW_EXACT, first = 0, end = 0;
    if (b > a && (safe & ROOM_SAFE_XY))
    {
        if (b <= 4 * a)
        {
            s = divide((ROOM_TABLE_FIRST << 16) + a - 1, a);
            first = a;
            end = divide((ROOM_TABLE_END << 16) + s - 1, s);
            end = end < b ? end : b;
        }
        else
        {
            s = divide((ROOM_TABLE_END << 16) - 1, b - 1);
            first = divide((ROOM_TABLE_FIRST << 16) + s - 1, s);
            first = first > VIEW_EXACT ? first : VIEW_EXACT;
            end = b;
        }
        // the DSP's z in 16 bits: none of the room's elsewhere may look as if within
        if (first >= end || zhi >= first + 0x10000 || zlo <= end - 0x10000) {
            first = end = 0;
        }
    }
    if (end && zlo >= first && zhi < end) {
        safe |= ROOM_SAFE_Z;
    }
    gRoomSafe[i] = safe;
    gRoomScale[i] = s;
    gRoomFirst[i] = first << 16;
    gRoomSpan[i] = (end - first) << 16;
}

void verticesRoomsSet(const FaceRoom* rooms, uint32_t count)
{
    gRooms = rooms;
    gRoomCount = count < MAX_ROOMS ? count : MAX_ROOMS;
    int32_t at = 0, predicted = 0, faces = 0;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        const FaceRoom &r = gRooms[i];
        gRotatedAt[i] = at;
        roomScale(i, r, gRoomReach[r.room]);
        at += (r.verticesCount + 3) & ~3;
        predicted += PLAN_ROOM_VERTEX * r.verticesCount + PLAN_ROOM_FACE * (r.quadsCount + r.trianglesCount);
        faces += r.quadsCount + r.trianglesCount;
    }
    gRoomsPredicted = predicted;
    gRoomsFaces = faces;
    chunksLay();
}

void verticesDrawsSet(const DrawScene* draws, uint32_t count, const DrawXform* xforms)
{
    gDraws = draws;
    gDrawCount = count;
    // the draws' jobs: where each one's vertices go, its mesh's parts or its
    // shadow's slot's; a draw whose vertices don't fit in what's left of
    // gMeshOut gets none, and is left out of the frame (a scene of many
    // meshes: 256 draws can hold more vertices than the master's)
    int32_t jobs = 0, predicted = 0, faces = 0;
    Vertex* out = gMeshVertices;
    Vertex* const end = gMeshVertices + MAX_MESH_VERTICES;
    const MeshParts* shadow = gShadowParts;
    for (uint32_t i = 0; i < count && jobs < MAX_DRAWS; i++)
    {
        const DrawScene &d = draws[i];
        gJobOfDraw[i] = -1;
        const MeshParts* parts;
        if (d.type == DRAW_MESH) {
            parts = gParts + d.mesh;
        } else if (d.type == DRAW_SHADOW && shadow < gShadowPartsEnd) {
            parts = shadow++;
        } else {
            continue;
        }
        int32_t vertices = (parts->count + 3) & ~3;
        if (vertices > end - out)
            continue;
        gJobOfDraw[i] = jobs;
        MeshJob &job = gJobs[jobs++];
        job.out = out;
        job.parts = parts;
        job.xform = xforms + i;
        out += vertices;
        predicted += parts->price;
        faces += parts->faces;
    }
    gJobCount = jobs;
    gJobsPredicted = predicted;
    gJobsFaces = faces;
}

int32_t verticesFaces()
{
    return gJobsFaces;
}

int32_t verticesRoomFaces()
{
    return gRoomsFaces;
}

int32_t verticesInsideOf(uint32_t draw)
{
    return gJobs[gJobOfDraw[draw]].inside;
}

int32_t verticesCardShade(uint32_t draw)
{
    const DrawXform &x = *gJobs[gJobOfDraw[draw]].xform;
    return (((x.range * x.light[2]) >> 14) * 23) >> 14;     // 23 / 64 of the range, in shades (<< 8)
}

const char* verticesInit(const VerticesLevel &level)
{
    gStore = (const uint8_t*)level.store;
    gMeshCount = level.store->recordCount;
    const uint32_t* records = (const uint32_t*)(gStore + level.store->records);

    // each mesh's parts from its record; the shadows' slots, their groups
    // made each frame (and room for what meshrot.dsp reads past the last)
    uint32_t packedLongwords = MAX_DRAW_SHADOWS * SHADOW_VERTICES / 4 * 6 + 10;
    gMeshPacked = (uint32_t*)level.alloc(packedLongwords * 4);
    gParts = (MeshParts*)level.alloc((gMeshCount + MAX_DRAW_SHADOWS) * sizeof(MeshParts));
    if (!gMeshPacked || !gParts)
        return "no room for the meshes' parts";
    memset(gMeshPacked, 0, packedLongwords * 4);
    for (uint32_t m = 0; m < gMeshCount; m++)
    {
        const uint8_t* mesh = gStore + records[m];
        int32_t count = mesh[10];
        bool normals = mesh[11] == MESH_LIGHT_NORMALS;
        MeshParts &p = gParts[m];
        p.count = count;
        p.price = PLAN_MESH_JOB + PLAN_MESH_VERTEX * count +
                  PLAN_MESH_FACE * (*(const int16_t*)(mesh + 12) + *(const int16_t*)(mesh + 14));
        p.normals = normals;
        p.packed = (const uint32_t*)(mesh + 20);
        p.shades = mesh[11] == MESH_LIGHT_SHADES ? mesh + 20 + ((count + 3) >> 2) * 24 : nullptr;
        p.intensity = *(const uint16_t*)(mesh + 8);
        p.center = (const int16_t*)mesh;
        p.radius = *(const int16_t*)(mesh + 16);
        p.faces = *(const int16_t*)(mesh + 12) + *(const int16_t*)(mesh + 14);
    }
    // a shadow's: 8 vertices, 3 faces given
    uint32_t* packed = gMeshPacked;
    for (uint32_t s = 0; s < MAX_DRAW_SHADOWS; s++)
    {
        MeshParts &p = gParts[gMeshCount + s];
        p = {};
        p.count = SHADOW_VERTICES;
        p.price = PLAN_MESH_JOB + PLAN_MESH_VERTEX * SHADOW_VERTICES + PLAN_MESH_FACE * 3;
        p.faces = 3;
        p.packed = packed;
        packed += SHADOW_VERTICES / 4 * 6;
    }
    gShadowParts = gParts + gMeshCount;
    gShadowPartsEnd = gShadowParts + MAX_DRAW_SHADOWS;

    gDivNear = (uint16_t*)level.alloc((VIEW_EXACT + 1) * sizeof(uint16_t));
    int16_t* scaled = (int16_t*)level.alloc((DIV_ENTRIES - DIV_SCALED_FROM) * sizeof(int16_t));
    int16_t* farTable = (int16_t*)level.alloc((VERTICES_FAR_LAST + 1 - VERTICES_FAR_FIRST) * sizeof(int16_t));
    if (!gDivNear || !scaled || !farTable)
        return "no room for the divide tables";
    // exact by z up close; past that by z >> 4, 2^24 over the middle of each step rounded, so that a
    // vertex is out by at most half a step (0.4% at z 2048), and not by the fraction divTable's whole
    // numbers drop (2% at the far plane).
    // The lab projects as the game it captured did: divTable by z >> 4.
    for (int32_t z = 0; z <= VIEW_EXACT; z++)
    {
#ifdef RENDER_LAB
        gDivNear[z] = z < VIEW_MIN_F >> FIXED_SHIFT ? 0 : divTable[z >> 4];
#else
        gDivNear[z] = z < VIEW_MIN_F >> FIXED_SHIFT ? 0 : 0x100000 / z;
#endif
    }
    gDivScaled = scaled - DIV_SCALED_FROM;
    for (int32_t i = DIV_SCALED_FROM; i < DIV_ENTRIES; i++)
    {
#ifdef RENDER_LAB
        gDivScaled[i] = divTable[i] << 4;
#else
        gDivScaled[i] = ((1 << 24) + 8 * i + 4) / (16 * i + 8);
#endif
    }
    gDivFar = farTable - VERTICES_FAR_FIRST;
    for (int32_t i = VERTICES_FAR_FIRST; i <= VERTICES_FAR_LAST; i++) {
        gDivFar[i] = 0x1000000 / (i * 256 + 128);
    }
    return nullptr;
}

// --- rooms ---------------------------------------------------------------

// The rooms the DSP has turned so far, which roomrot.dsp sends after each
// room's output (a cache line of its own); what the slave's part of stage 2
// together measured.
struct RoomsDone
{
    uint32_t rooms;
    uint32_t work, wait;
    uint32_t pad;
} __attribute__((aligned(16)));
static RoomsDone gRoomsDone;

// Room i turned by the DSP (the cycles waiting added to wait).
static void roomTurned(uint32_t i, uint32_t &wait)
{
    volatile uint32_t* done = uncached(&gRoomsDone.rooms);
    if (*done > gRoomTurn[i])
        return;
    uint32_t w0 = ticks();
    while (*done <= gRoomTurn[i]) {
        busPause();
    }
    wait += ticksCycles(w0, ticks());
}

// The rooms' jobs, roomrot.dsp loaded and started on them: the tick it
// started at.
// The ticks the last runs started at (verticesDspStarts).
static uint32_t gRoomsDspAt, gMeshesDspAt;

static uint32_t roomsDspStart()
{
    for (uint32_t k = 0; k < gRoomCount; k++)
    {
        uint32_t i = gRoomOrder[k];
        const FaceRoom &room = gRooms[i];
        RoomDspJob &job = gRoomJobs[k];
        job.vertices = dspAddress(room.points);
        job.out = dspAddress(gRoomProjected + gRotatedAt[i]);
        job.groups = (room.verticesCount + 3) >> 2;
        for (int32_t r = 0; r < 3; r++)
        {
            job.m[4 * r] = room.t[r];
            for (int32_t k = 0; k < 3; k++) {
                job.m[4 * r + 1 + k] = 1024 * room.m[3 * r + k];
            }
        }
        job.scale = gRoomScale[i];
        job.scaleM = gRoomScale[i] << 6;
    }
    memset(gRoomJobs + gRoomCount, 0, sizeof(RoomDspJob));

    if (!gRoomTable[0][0])
    {
        for (uint32_t u = ROOM_TABLE_FIRST; u < ROOM_TABLE_END; u++)
        {
            const uint32_t t = ((1 << 19) / u + 1) >> 1, next = ((1 << 19) / (u + 1) + 1) >> 1;
            gRoomTable[0][u - ROOM_TABLE_FIRST] = t << 16;
            gRoomTable[1][u - ROOM_TABLE_FIRST] = next - t;
        }
    }
    const uint32_t c256 = 256;
    const uint32_t md1[6] = { 0xFFFF, 0, 176 << 16, 112 << 16, 1 << 16, 0xFF };
    const uint32_t md2[3] = { dspAddress(gRoomJobs), dspAddress(&gRoomsDone.rooms), 0 };
    *uncached(&gRoomsDone.rooms) = 0;
    dspLoad(roomrot_dsp, ROOMROT_DSP_COUNT);
    dspWrite(0, 12, &c256, 1);
    dspWrite(0, ROOM_TABLE_FIRST, gRoomTable[0], ROOM_TABLE_END - ROOM_TABLE_FIRST);
    dspWrite(1, 17, md1, 6);
    dspWrite(2, 17, md2, 3);
    dspWrite(3, ROOM_TABLE_FIRST, gRoomTable[1], ROOM_TABLE_END - ROOM_TABLE_FIRST);
    uint32_t t0 = ticks();
    dspStart(ROOMROT_DSP_JOB);
    dspRunBegun(0);
    *uncached(&gRoomsDspAt) = t0;
    return t0;
}

static bool gFarScaled = true;

void verticesFarScaled(bool on)
{
    gFarScaled = on;
}

void verticesFar(int32_t far)
{
    gFar = far;
}

// What projecting room i takes, all but what goes by the chunk.
static void roomProjectSet(RoomProject &rp, uint32_t i)
{
    const FaceRoom &room = gRooms[i];
    rp.divScaled = gDivScaled;
    rp.divide = divTable;
    rp.zMin = VIEW_MIN_F >> (FIXED_SHIFT - 8);
    rp.zMax = gFar << 8;
    rp.x0 = room.clip[0];
    rp.y0 = room.clip[1];
    rp.x1 = room.clip[2];
    rp.y1 = room.clip[3];
    rp.wibble = room.ripple ? kWibble : nullptr;
    rp.phase = room.phase;
    rp.caustics = room.caustics;
    rp.farScaled = gFarScaled;
    rp.nearTable = gDivNear;
    rp.safe = gRoomSafe[i];
    rp.room = &room;
    rp.zFirst = gRoomFirst[i];
    rp.zSpan = gRoomSpan[i];
    for (int32_t k = 0; k < 3; k++) {
        rp.base[k] = gRoomBase[i][k];
    }
#ifdef RENDER_LAB
    rp.zExact = rp.zMin;    // as the captured game projected it
    rp.farTable = nullptr;
#else
    rp.zExact = VIEW_EXACT << 8;
    rp.farTable = gDivFar;
#endif
    roomProjectReady(rp);
}

#ifdef PROJECT_CHECK
volatile uint32_t gProjectCheck[5];
volatile uint32_t gProjectCpu;      // poked: the CPU's x and y kept over the DSP's, for a picture of each
volatile uint32_t gRoomCheck[7];    // the rooms' (projectChunkCheck)

// The DSP's pixels of room i's vertices from .. to, those its scale holds, against the CPU's arithmetic (as
// roomproject.s had it, by the divide table): the vertices checked, the same, a pixel off, more (on the frame,
// then off it); with gProjectCpu, the CPU's in their place. The others, its odd vertices: those checked, and
// those whose x y z as roomproject.s takes them from the DSP's 16 bits aren't the rows' sums >> 8.
static void projectChunkCheck(const RoomProject &rp, uint32_t i, int32_t from, int32_t to)
{
    const FaceRoom &room = gRooms[i];
    RoomProjected* out = gRoomProjected + gRotatedAt[i];
    for (int32_t k = from; k < to && rp.zSpan; k++)
    {
        const RoomVertex &p = room.points[k];
        int32_t sum[3];
        for (int32_t r = 0; r < 3; r++) {
            sum[r] = int32_t(uint32_t(room.t[r]) + uint32_t(4 * (room.m[3 * r] * p.x + room.m[3 * r + 1] * p.y +
                                                                 room.m[3 * r + 2] * p.z)));
        }
        const int32_t z = sum[2] >> 8;
        volatile uint32_t* c = uncached(gRoomCheck);
        if (uint32_t((z << 16) - rp.zFirst) >= uint32_t(rp.zSpan))
        {
            if (rp.safe & ROOM_SAFE_VIEW)
            {
                const uint32_t view = out[k].view, zg = out[k].zg;
                const int32_t vx = int32_t(((view >> 16) - rp.base[0]) & 0xFFFF) + rp.base[0];
                const int32_t vy = int32_t((view - rp.base[1]) & 0xFFFF) + rp.base[1];
                const int32_t vz = int32_t(((zg >> 16) - rp.base[2]) & 0xFFFF) + rp.base[2];
                c[4]++;
                c[5] += vx != sum[0] >> 8 || vy != sum[1] >> 8 || vz != z;
            }
            continue;
        }
        const int32_t d = gDivScaled[z >> 4];
        const int32_t x = (int16_t(sum[0] >> 8) * d + (176 << 16)) >> 16;
        const int32_t y = (int16_t(sum[1] >> 8) * d + (112 << 16)) >> 16;
        const int32_t dx = int16_t(out[k].xy >> 16) - x, dy = int16_t(out[k].xy) - y;
        const int32_t far = (dx < 0 ? -dx : dx) > (dy < 0 ? -dy : dy) ? (dx < 0 ? -dx : dx) : (dy < 0 ? -dy : dy);
        c[0]++;
        c[far == 0 ? 1 : far == 1 ? 2 : uint32_t(x) <= 352 && uint32_t(y) <= 224 ? 3 : 6]++;
        if (*uncached(&gProjectCpu)) {
            out[k].xy = uint32_t(x) << 16 | (y & 0xFFFF);
        }
    }
}
#endif

// Room i's vertices from .. to finished from what the DSP made of them.
static inline void roomProjectChunk(RoomProject &rp, uint32_t i, int32_t from, int32_t to)
{
    const FaceRoom &room = gRooms[i];
    rp.points = room.points + from;
    rp.pointsEnd = room.points + to;
    rp.count = to;      // the caustics' index, count - vertices left: from on
#ifdef PROJECT_CHECK
    projectChunkCheck(rp, i, from, to);
#endif
    roomProjectAsm(gRoomProjected + gRotatedAt[i] + from, to - from, roomVertices(room) + from, &rp);
}

// What each CPU last set up projecting (the master's [0], the slave's [1]), and for which of the frame's rooms.
static RoomProject gChunkProject[2];
static int32_t gChunkProjectRoom[2];

static void roomProject(uint32_t i)
{
    RoomProject rp;
    roomProjectSet(rp, i);
    roomProjectChunk(rp, i, 0, gRooms[i].verticesCount);
}

// --- meshes --------------------------------------------------------------

// A vertex of the job's in mesh space, and its normal, from its groups.
static MeshVertex jobVertex(const MeshJob &job, int32_t k)
{
    int32_t longwords = job.parts->normals ? 10 : 6;
    const int16_t* c = (const int16_t*)(job.parts->packed + (k >> 2) * longwords + longwords - 6) + 3 * (k & 3);
    return { c[0], c[1], c[2] };
}

static void jobNormal(const MeshJob &job, int32_t k, int32_t n[3])
{
    const uint8_t* b = (const uint8_t*)(job.parts->packed + (k >> 2) * 10 + (k & 3));
    n[0] = b[0] - 128;
    n[1] = b[1] - 128;
    n[2] = b[2] - 128;
}

// The light's direction in the mesh's space (meshXformSetup).
static void meshLight(const DrawXform &x, int32_t &lx, int32_t &ly, int32_t &lz)
{
    const int32_t* m = x.m;
    const int16_t* l = x.light;
    const int32_t c0[3] = { m[0], m[4], m[8] }, c1[3] = { m[1], m[5], m[9] }, c2[3] = { m[2], m[6], m[10] };
    lx = row(c0, 0, l[0], l[1], l[2]) >> (FIXED_SHIFT + 7);
    ly = row(c1, 0, l[0], l[1], l[2]) >> (FIXED_SHIFT + 7);
    lz = row(c2, 0, l[0], l[1], l[2]) >> (FIXED_SHIFT + 7);
}

// The game's arithmetic for one mesh vertex but its shade (meshxform.s
// .Lloop), from the job's mesh.
static void meshExact(MeshProject* mp, int32_t index, Vertex* v)
{
    const MeshJob &job = *mp->job;
    const int32_t* m = job.xform->m;
    MeshVertex p = jobVertex(job, index);
    int32_t z = row(m + 8, m[11], p.x, p.y, p.z);
    uint32_t clip = 0;
    if (!(z > VIEW_MIN_F))
    {
        z = VIEW_MIN_F;
        clip = CLIP_PLANE;
    }
    int32_t far = 0;    // past the far plane: its depth, to scale x and y to the plane by
    if (z >= VIEW_MAX_F)
    {
        far = z >> FIXED_SHIFT;
        z = VIEW_MAX_F;
        clip = CLIP_PLANE;
    }
    int32_t x = int16_t(uint32_t(row(m, m[3], p.x, p.y, p.z)) >> FIXED_SHIFT);
    int32_t y = int16_t(uint32_t(row(m + 4, m[7], p.x, p.y, p.z)) >> FIXED_SHIFT);
    if (far && mp->farScaled)
    {
        x = x * VIEW_DIST / far;
        y = y * VIEW_DIST / far;
    }
    // as meshproject.s: exact nearer than z 1024, else d << 4 by z >> 4, the product >> 4 first
    int32_t px, py;
    const uint32_t zw = uint32_t(z) >> FIXED_SHIFT;
    if (zw < DIV_SCALED_FROM << 4)
    {
        px = x * mp->nearTable[zw];
        py = y * mp->nearTable[zw];
    }
    else
    {
        px = (x * mp->divScaled[zw >> 4]) >> 4;
        py = (y * mp->divScaled[zw >> 4]) >> 4;
    }
    int32_t sx = int16_t(uint32_t(clamp(px, -P_MAX, P_MAX)) >> 12) + (FRAME_WIDTH >> 1);
    int32_t sy = int16_t(uint32_t(clamp(py, -P_MAX, P_MAX)) >> 12) + (FRAME_HEIGHT >> 1);
    if (uint32_t(sx) > FRAME_WIDTH || uint32_t(sy) > FRAME_HEIGHT)
    {
        clip += CLIP_FRAME;
        sx = clamp(sx, -1024, 1023);
        sy = clamp(sy, -1024, 1023);
        clip += (sx < 0 ? CLIP_LEFT : 0) + (sx > FRAME_WIDTH ? CLIP_RIGHT : 0);
        clip += (sy < 0 ? CLIP_TOP : 0) + (sy > FRAME_HEIGHT ? CLIP_BOTTOM : 0);
    }
    v->x = sx;
    v->y = sy;
    v->z = uint32_t(z) >> FIXED_SHIFT;
    v->clip = clip;
}

// meshrot.dsp loaded and started on the jobs fed: the tick it started at.
static uint32_t meshesDspStart()
{
    static const uint32_t md1[10] = { 65536, 0xFFFF, 0x1F00, 0xFF, 0, 0xFFFF, 0, 0, 176 << 16, 112 << 16 };
    static const uint32_t one = 1;
    const uint32_t md3[2] = { dspAddress(gDspJobs), dspAddress(gMeshVertices) - 8 };
    if (!gProjectTable[0][0])
    {
        for (uint32_t j = 0; j < 32; j++)
        {
            uint32_t t = ((1 << 20) / (31 + j) + 1) >> 1, next = ((1 << 20) / (32 + j) + 1) >> 1;
            gProjectTable[0][j] = t << 16;
            gProjectTable[1][j] = next - t;
        }
    }
    dspLoad(meshrot_dsp, MESHROT_DSP_COUNT);
    dspWrite(0, 31, gProjectTable[0], 32);
    dspWrite(1, 24, md1, 10);
    dspWrite(2, 10, &one, 1);
    dspWrite(3, 20, md3, 2);
    dspWrite(3, 31, gProjectTable[1], 32);
    uint32_t t0 = ticks();
    dspStart(MESHROT_DSP_START);
    dspRunBegun(1);
    *uncached(&gMeshesDspAt) = t0;
    return t0;
}

void verticesDspStarts(uint32_t &rooms, uint32_t &meshes)
{
    rooms = *uncached(&gRoomsDspAt);
    meshes = *uncached(&gMeshesDspAt);
}

// A mesh's shades by its normals, the game's arithmetic (meshxform.s
// .Lnormal), where the DSP's might leave 0 .. 31.
static void meshNormals(const MeshJob &job)
{
    int32_t lx, ly, lz;
    meshLight(*job.xform, lx, ly, lz);
    for (int32_t k = 0; k < job.parts->count; k++)
    {
        int32_t n[3];
        jobNormal(job, k, n);
        int32_t dot = int16_t(n[0] * lx + n[1] * ly + n[2] * lz) * int16_t(job.xform->range);
        job.out[k].g = clamp(int16_t(uint32_t(job.xform->ambient - int16_t(uint32_t(dot) >> 14)) >> 8), 0, 31);
    }
}

// Job i's vertices projected in place and shaded (mp's divide table and
// exact set).
static inline __attribute__((always_inline)) void meshProject(MeshProject &mp, int32_t i)
{
    const MeshJob &job = gJobs[i];
    mp.inside = job.inside;
    mp.job = &job;
    if (job.far)
    {
        for (int32_t k = 0; k < job.parts->count; k++) {
            meshExact(&mp, k, job.out + k);
        }
    }
    else if (job.inside != JOB_PROJECTED)
    {
        meshProjectAsm(job.out, job.parts->count, &mp);
    }
#ifdef PROJECT_CHECK
    else
    {
        // the DSP's pixels against the CPU's arithmetic (meshExact, as meshproject.s): the vertices checked,
        // the same, x or y a pixel off, more, z or the clip flags different
        for (int32_t k = 0; k < job.parts->count; k++)
        {
            Vertex v;
            meshExact(&mp, k, &v);
            const Vertex &d = job.out[k];
            int32_t dx = d.x - v.x, dy = d.y - v.y;
            dx = dx < 0 ? -dx : dx;
            dy = dy < 0 ? -dy : dy;
            volatile uint32_t* c = uncached(gProjectCheck);
            c[0]++;
            if (d.z != v.z || d.clip != v.clip) {
                c[4]++;
            } else if (!dx && !dy) {
                c[1]++;
            } else if (dx <= 1 && dy <= 1) {
                c[2]++;
            } else {
                c[3]++;
            }
            if (*uncached(&gProjectCpu))
            {
                job.out[k].x = v.x;
                job.out[k].y = v.y;
            }
        }
    }
#endif
    if (job.shading == MESH_SHADES) {
        meshShadesAsm(job.out, job.parts->count, job.parts->shades, job.xform->ambient);
    } else if (job.shading == MESH_NORMALS) {
        meshNormals(job);
    }
}

// --- stage 2 in pieces, for a frame's stages run together -----------------

// A job's last output longword (its last vertex's z, shade and clip flags),
// marked before the DSP runs with what its output never holds: a clip byte
// the DSP leaves 0. The mark gone, the job's output is all there.
#define DSP_UNWRITTEN   0xFF

static volatile uint32_t* jobLast(const MeshJob &job)
{
    Vertex* last = job.out + ((job.parts->count + 3) & ~3) - 1;
    return uncached((volatile uint32_t*)last + 1);
}

static MeshProject gPiecesProject;

// The rooms' projection in chunks of CHUNK vertices, each room's after the
// one before: each chunk's room, which CPU has it (tasClaim), whether it's
// done, and whether the plan gives it to the master.
#define CHUNK           64
#define MAX_CHUNKS      (MAX_ROOM_VERTICES / CHUNK + MAX_ROOMS)
static int32_t gChunkAt[MAX_ROOMS + 1];     // a room's first chunk
static uint8_t gChunkRoom[MAX_CHUNKS];
static uint8_t gChunkClaims[MAX_CHUNKS] __attribute__((aligned(16)));
static uint8_t gChunkProjected[MAX_CHUNKS] __attribute__((aligned(16)));
static bool gChunkMaster[MAX_CHUNKS];

static int32_t chunkSize(int32_t c)
{
    const FaceRoom &room = gRooms[gChunkRoom[c]];
    int32_t from = (c - gChunkAt[gChunkRoom[c]]) * CHUNK;
    return room.verticesCount - from < CHUNK ? room.verticesCount - from : CHUNK;
}

void verticesPredicted(int32_t &master, int32_t &slave)
{
    master = gJobsPredicted;
    slave = gRoomsPredicted;
}

int32_t verticesSlaveIdle()
{
    return PLAN_DSP_VERTEX * gRooms[0].verticesCount;
}

int32_t verticesJobOfDraw(uint32_t draw)
{
    return gJobOfDraw[draw];
}

const Vertex* verticesOfDraw(uint32_t draw)
{
    return gJobOfDraw[draw] < 0 ? nullptr : gJobs[gJobOfDraw[draw]].out;
}

int32_t verticesJobs()
{
    return gJobCount;
}

// The rooms' chunks: each room's first, each chunk's room.
static void chunksLay()
{
    gChunkAt[0] = 0;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        gChunkAt[i + 1] = gChunkAt[i] + (gRooms[i].verticesCount + CHUNK - 1) / CHUNK;
        for (int32_t c = gChunkAt[i]; c < gChunkAt[i + 1]; c++) {
            gChunkRoom[c] = i;
        }
    }
}

void verticesPlan(int32_t bias, int32_t ahead, bool started)
{
    // the slave's rooms, the master's draws (its join comes after both), and
    // the bias the frames before found
    int32_t master, slave;
    verticesPredicted(master, slave);
    master += bias;
    // from the last chunk back, each that leaves the master's share no
    // greater than the slave's
    for (int32_t c = gChunkAt[gRoomCount] - 1; c >= 0; c--)
    {
        int32_t p = PLAN_ROOM_VERTEX * chunkSize(c);
        gChunkMaster[c] = master + p <= slave - p;
        if (gChunkMaster[c])
        {
            master += p;
            slave -= p;
        }
    }

    // the DSP turns the slave's first room, then those the master has
    // chunks of (it takes them once fed), then the rest in order; or every
    // room in order, when the master comes to its chunks only after the DSP
    // has turned them all (or the DSP has them already, started)
    if (started)
        return;
    uint8_t order[MAX_ROOMS];
    bool masters[MAX_ROOMS] = {};
    int32_t dsp = 0;
    for (uint32_t i = 0; i < gRoomCount; i++) {
        dsp += PLAN_DSP_VERTEX * gRooms[i].verticesCount;
    }
    bool late = ahead + PLAN_MESH_JOB * gJobCount >= dsp;
    for (int32_t c = 0; c < gChunkAt[gRoomCount] && !late; c++) {
        masters[gChunkRoom[c]] = masters[gChunkRoom[c]] || gChunkMaster[c];
    }
    uint32_t k = 0;
    order[k++] = 0;
    for (uint32_t pass = 0; pass < 2; pass++)
    {
        for (uint32_t i = 1; i < gRoomCount; i++)
        {
            if (masters[i] == !pass) {
                order[k++] = i;
            }
        }
    }
    roomOrder(order);
}

void verticesRoomsStart()
{
    uint8_t order[MAX_ROOMS];
    for (uint32_t i = 0; i < gRoomCount; i++) {
        order[i] = i;
    }
    roomOrder(order);
    verticesRoomsBegin();
}

void verticesRoomsBegin()
{
    for (int32_t c = 0; c < gChunkAt[gRoomCount]; c++)
    {
        *uncached(gChunkClaims + c) = 0;
        *uncached(gChunkProjected + c) = 0;
    }
    gChunkProjectRoom[1] = -1;
    roomsDspStart();
}

// uncached: every chunk of the frame's rooms projected (verticesRoomsProjected), till the next frame's plan
static uint32_t gRoomsAllProjected;

void verticesRoomsProjected()
{
    *uncached(&gRoomsAllProjected) = 1;
}

void verticesClaimMasters()
{
    *uncached(&gRoomsAllProjected) = 0;
    gChunkProjectRoom[0] = -1;
    for (int32_t c = 0; c < gChunkAt[gRoomCount]; c++)
    {
        if (gChunkMaster[c]) {
            gChunkMaster[c] = tasClaim(uncached(gChunkClaims + c));    // the slave's if it came first
        }
    }
}

// Chunk c projected by this CPU, its room waited for on the DSP; marked done.
static void chunkProject(int32_t c, uint32_t &wait, int32_t cpu)
{
    int32_t room = gChunkRoom[c];
    roomTurned(room, wait);
    int32_t from = (c - gChunkAt[room]) * CHUNK;
    RoomProject &rp = gChunkProject[cpu];
    if (gChunkProjectRoom[cpu] != room)
    {
        gChunkProjectRoom[cpu] = room;
        roomProjectSet(rp, room);
    }
    roomProjectChunk(rp, room, from, from + chunkSize(c));
    *uncached(gChunkProjected + c) = 1;
}

void verticesAhead(const volatile uint32_t* stop, uint32_t &rooms, int32_t &from)
{
    uint32_t wait = 0;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        for (int32_t c = gChunkAt[i]; c < gChunkAt[i + 1]; c++)
        {
            if (*stop)
            {
                rooms = i;
                from = c - gChunkAt[i];
                return;
            }
            tasClaim(uncached(gChunkClaims + c));
            chunkProject(c, wait, 1);
        }
    }
    rooms = gRoomCount;
    from = 0;
}

void verticesMasterRooms(uint32_t &wait, bool &meshes)
{
    for (int32_t c = 0; c < gChunkAt[gRoomCount]; c++)
    {
        if (gChunkMaster[c])
        {
            meshes = meshes || verticesMeshesTryStart();
            chunkProject(c, wait, 0);
        }
    }
}

bool verticesRoomMasters(uint32_t i)
{
    for (int32_t c = gChunkAt[i]; c < gChunkAt[i + 1]; c++)
    {
        if (*uncached(gChunkClaims + c)) {
            return true;
        }
    }
    return false;
}

bool verticesRoomMine(uint32_t i, uint32_t &wait, int32_t &from)
{
    for (int32_t c = gChunkAt[i]; c < gChunkAt[i + 1]; c++)
    {
        if (!tasClaim(uncached(gChunkClaims + c)))
        {
            from = c - gChunkAt[i];
            return false;
        }
        chunkProject(c, wait, 1);
    }
    from = gChunkAt[i + 1] - gChunkAt[i];
    return true;
}

void verticesRoom(uint32_t i, uint32_t &wait, int32_t from)
{
    for (int32_t c = gChunkAt[i] + from; c < gChunkAt[i + 1]; c++)
    {
        if (tasClaim(uncached(gChunkClaims + c)))
        {
            chunkProject(c, wait, 1);
            continue;
        }
        volatile uint8_t* projected = uncached(gChunkProjected + c);
        if (!*projected)
        {
            uint32_t w0 = ticks();
            while (!*projected) {
                busPause();
            }
            wait += ticksCycles(w0, ticks());
        }
        cacheDrop(roomVertices(gRooms[i]) + (c - gChunkAt[i]) * CHUNK, chunkSize(c) * sizeof(Vertex));
    }
}

void verticesRoomWait(uint32_t i, const FaceRoom &room, uint32_t &wait)
{
    // the chunks' marks are the next frame's once all are projected: none waited on from then
    volatile uint32_t* all = uncached(&gRoomsAllProjected);
    const int32_t first = gChunkAt[i], end = gChunkAt[i + 1];
    for (int32_t c = first; c < end && !*all; c++)
    {
        volatile uint8_t* projected = uncached(gChunkProjected + c);
        if (*projected)
            continue;
        uint32_t w0 = ticks();
        while (!*projected && !*all) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
    cacheDrop(roomVertices(room), room.verticesCount * sizeof(Vertex));
}

void verticesMeshesFeed(int32_t from, int32_t to)
{
    if (to < 0) {
        to = gJobCount;
    }
    if (from < to) {
        verticesFeedAsm(gJobs + from, to - from, gDspJobs + from, kTails);
    }
    for (int32_t i = from; i < to; i++) {
        *jobLast(gJobs[i]) = DSP_UNWRITTEN;
    }
    gPiecesProject.nearTable = gDivNear;
    gPiecesProject.exact = meshExact;
    gPiecesProject.divScaled = gDivScaled;
    gPiecesProject.farScaled = gFarScaled;
}

bool verticesMeshesTryStart()
{
    if (dspBusy())
        return false;
    meshesDspStart();
    return true;
}

void verticesMeshesStart(uint32_t &wait)
{
    uint32_t w0 = ticks();
    while (dspBusy()) {
        busPause();
    }
    wait += ticksCycles(w0, ticks());
    meshesDspStart();
}

const Vertex* verticesDraw(uint32_t draw, uint32_t &wait)
{
    int32_t j = gJobOfDraw[draw];
    volatile uint32_t* last = jobLast(gJobs[j]);
    if ((*last & 0xFF) == DSP_UNWRITTEN)
    {
        uint32_t w0 = ticks();
        while ((*last & 0xFF) == DSP_UNWRITTEN) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
    meshProject(gPiecesProject, j);
    return gJobs[j].out;
}

void verticesEnd(const volatile uint32_t* nextRooms)
{
    while (dspBusy() && !(nextRooms && *nextRooms)) {
        busPause();
    }
}

}

#ifdef RENDER_LAB
#include "labvertices.inc"
#endif
