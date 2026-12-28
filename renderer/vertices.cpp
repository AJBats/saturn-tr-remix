// Vertices (vertices.h): the DSP's programs fed and started, the CPUs'
// projection of what they hand over.
#include "vertices.h"
#include "draws.h"
#include "rooms.h"
#include "faces.h"
#include "platform.h"

#include "bodies.h"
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
#define FRAME_HEIGHT    gFrameHeight    // 224 or 240 lines (saturn/system.h)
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

// A room's job for roomrot.dsp (lab/gen_roomrot.py).
struct RoomDspJob
{
    uint32_t vertices;          // / 4
    uint32_t out;               // / 4
    int32_t groups;             // of 4 vertices: 0 ends the list
    int32_t m[12];              // t m0 m1 m2 a row, m times 4
};

// A mesh's job for meshrot.dsp (lab/gen_meshrot.py): its coefficients ready
// to use, its groups as the level keeps them.
struct MeshDspJob
{
    int32_t k[16];              // 4t 4m 4m 4m a row; ambient << 16 | 0xFFFF less 128 times the
                                // rest's sum / 4, then l * range * -16 (the DSP takes the first by 4)
    uint32_t src;               // its groups / 4
    int32_t groups;             // of 4 vertices; 0 ends the list
    uint32_t entry;             // where the DSP begins a group: at its normals, or its coordinates
    uint32_t place;             // where a group lands in the DSP's data RAM: 0, or 4 without normals
    uint32_t longwords;         // a group's: 10, or 6
};

// The plan's prices, SH-2 cycles a unit (Mednafen, the ledge, each stage
// run alone): the work each CPU has as the counts predict it.
#define PLAN_ROOM_VERTEX    125     // projected
#define PLAN_ROOM_FACE      228     // a face given, to commands
#define PLAN_MESH_JOB       456     // fed
#define PLAN_MESH_VERTEX    63      // projected
#define PLAN_MESH_FACE      138     // a face given, to commands
#define PLAN_DSP_VERTEX     46      // a room's, turned on the DSP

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
    int32_t inside;
    int32_t shading;            // MeshShading
    int32_t far;                // might reach past 1 << 29 in z: the DSP's z >> 14 would wrap, so
                                // the vertices are worked out here (meshExact)
};

// meshfeed.s's offsets
static_assert(offsetof(MeshJob, parts) == 4 && offsetof(MeshJob, xform) == 8 &&
              offsetof(MeshJob, inside) == 12 && offsetof(MeshJob, shading) == 16 &&
              offsetof(MeshJob, far) == 20 && sizeof(MeshJob) == 24, "meshfeed.s's MeshJob");
static_assert(offsetof(MeshParts, count) == 0 && offsetof(MeshParts, normals) == 8 &&
              offsetof(MeshParts, shades) == 12 && offsetof(MeshParts, intensity) == 16 &&
              offsetof(MeshParts, packed) == 20 && offsetof(MeshParts, center) == 24 &&
              offsetof(MeshParts, radius) == 28, "meshfeed.s's MeshParts");
static_assert(offsetof(MeshDspJob, src) == 64 && sizeof(MeshDspJob) == 84, "meshfeed.s's MeshDspJob");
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
static const MeshWaterline* gWaterline;     // the store's, or none
static uint32_t gMeshCount;         // ... its records

// The rooms' rotations, the DSP's, a room's at its own place (whole groups
// of 4), and their jobs.
static RoomRotated gRoomRotated[MAX_ROOM_VERTICES] __attribute__((aligned(16)));
static int32_t gRotatedAt[MAX_ROOMS];
static uint8_t gRoomSafe[MAX_ROOMS];        // RoomSafe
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
static int32_t gJobOfDraw[MAX_DRAWS];      // a draw's job, or -1; a body's pieces after its first, BODY_PIECE more
#define BODY_PIECE      0x10000
static int16_t gBodyJobs[MAX_DRAW_ITEMS];  // the bodies' jobs, in order
static int32_t gBodyJobCount;

// A body at rest's job (bodies.h), in the matrices' slots its pieces but the
// root free (verticesDrawsSet's xforms): its pieces' records for the DSP from
// the slot after the root's, BODY_RECORD longwords each, the body's ambient
// after the first's (gen_meshrot.py), then this. The records stay as they are
// from frame to frame: written again only when the body's draws, or its
// record, have moved since the frame before (stamp), whatever drew there in
// between overwriting this too. A piece's vertices lie at its draw's bucket
// (DRAW_COPY's alone) from the job's.
#define BODY_RECORD     14      // gen_meshrot.py RECORD
struct BodyJob
{
    MeshParts parts;            // the body's: its pieces' vertices, all lit by their normals
    const BodyPose* pose;
    uint16_t first, pieces;     // its draws
    uint32_t stamp;             // the frame it was laid out for
    uint32_t written;           // its records are this frame's
};
static_assert((BODY_PIECES_MIN * BODY_RECORD + 1) * 4 + sizeof(BodyJob) <= (BODY_PIECES_MIN - 1) * sizeof(DrawXform),
              "a body's records and job in its pieces' matrices' slots");
static uint32_t gBodyStamp;         // verticesDrawsSet's frames

static inline uint32_t* bodyRecords(const DrawXform* root)
{
    return (uint32_t*)(root + 1);
}
static const DrawXform* gXforms;    // the frame's (verticesDrawsSet)

static inline bool jobBody(const MeshJob &job)
{
    return (const void*)job.parts > (const void*)gXforms && (const void*)job.parts < (const void*)(gXforms + MAX_DRAWS);
}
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

void verticesRoomsSet(const FaceRoom* rooms, uint32_t count)
{
    gRooms = rooms;
    gRoomCount = count < MAX_ROOMS ? count : MAX_ROOMS;
    int32_t at = 0, predicted = 0, faces = 0;
    for (uint32_t i = 0; i < gRoomCount; i++)
    {
        const FaceRoom &r = gRooms[i];
        gRotatedAt[i] = at;
        gRoomSafe[i] = roomSafeAsm(&r, gRoomReach[r.room], gFar << 8);
        at += (r.verticesCount + 3) & ~3;
        predicted += PLAN_ROOM_VERTEX * r.verticesCount + PLAN_ROOM_FACE * (r.quadsCount + r.trianglesCount);
        faces += r.quadsCount + r.trianglesCount;
    }
    gRoomsPredicted = predicted;
    gRoomsFaces = faces;
    chunksLay();
}

// verticesDrawsSet's counts, given to a body's job as a copy, so that its
// loop keeps its own in registers.
struct BodyLay
{
    int32_t jobs;
    Vertex* out;
    int32_t predicted, faces;
};

// Body b's draws as one job: its pieces' vertices one after another, as
// their own jobs' would lie. Too many for what's left of gMeshOut, it is
// posed whole again and its pieces take jobs of their own, as many as fit.
BODY_COLD static bool bodyJob(const DrawScene* draws, const BodyRun &b, Vertex* end, BodyLay &lay)
{
    int32_t &jobs = lay.jobs;
    Vertex* &out = lay.out;
    DrawScene* d = const_cast<DrawScene*>(draws) + b.first;
    int32_t vertices = 0, price = 0, given = 0;
    for (int32_t k = 0; k < b.count; k++)
    {
        const MeshParts &p = gParts[d[k].mesh];
        d[k].bucket = vertices;
        vertices += (p.count + 3) & ~3;
        price += p.price - PLAN_MESH_JOB;
        given += p.faces;
    }
    if (vertices > end - out)
    {
        b.item->count = b.nodes;
        return false;
    }
    gJobOfDraw[b.first] = jobs;
    for (int32_t k = 1; k < b.count; k++) {
        gJobOfDraw[b.first + k] = jobs + BODY_PIECE;
    }
    gBodyJobs[gBodyJobCount++] = int16_t(jobs);
    BodyJob* body = (BodyJob*)(bodyRecords(gXforms + b.first) + BODY_RECORD * b.count + 1);
    body->written = body->stamp + 1 == gBodyStamp && body->pose == b.pose && body->first == b.first &&
                    body->pieces == b.count;
    body->stamp = gBodyStamp;
    body->parts = {};
    body->parts.count = vertices;
    body->parts.price = price + PLAN_MESH_JOB;
    body->parts.normals = 1;
    body->parts.center = b.pose->center;
    body->parts.radius = b.pose->radius;
    body->parts.faces = given;
    body->pose = b.pose;
    body->first = b.first;
    body->pieces = b.count;
    MeshJob &job = gJobs[jobs++];
    job.out = out;
    job.parts = &body->parts;
    job.xform = gXforms + b.first;
    out += vertices;
    lay.predicted += body->parts.price;
    lay.faces += given;
    return true;
}

void verticesDrawsSet(const DrawScene* draws, uint32_t count, const DrawXform* xforms, const uint8_t* sets,
                      const BodyRun* bodies, int32_t bodyCount)
{
    gDraws = draws;
    gDrawCount = count;
    gXforms = xforms;
    gBodyStamp++;
    gBodyJobCount = 0;
    // the draws' jobs: where each one's vertices go, its mesh's parts or its
    // shadow's slot's; a draw whose vertices don't fit in what's left of
    // gMeshOut gets none, and is left out of the frame (a scene of many
    // meshes: 256 draws can hold more vertices than the master's). A segment
    // joined to its parent (FaceSet.back) takes its seam's corners from the
    // vertices just before its own, so it's left out too unless all of them
    // are this frame's, jobs since the last draw left out: else its seam
    // reaches into another mesh's, or a group's padding the projection never
    // touched, and stretches across the screen.
    int32_t jobs = 0, predicted = 0, faces = 0;
    Vertex* out = gMeshVertices;
    const Vertex* run = out;     // where the jobs since the last draw left out begin
    Vertex* const end = gMeshVertices + MAX_MESH_VERTICES;
    const MeshParts* shadow = gShadowParts;
    // the draws up to the next body's first, then the body's job: the loop
    // over the draws between bodies is the one a frame with none runs
    uint32_t i = 0;
    for (int32_t body = 0; ; body++)
    {
        const uint32_t stop = body < bodyCount ? bodies[body].first : count;
        for (; i < stop && jobs < MAX_DRAWS; i++)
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
            uint32_t back = 0;
            if (d.type == DRAW_MESH)
            {
                back = ((const FaceSet*)(sets + ((const uint32_t*)sets)[d.mesh]))->back;
                back = back & FACE_NEAR_CUT ? 0 : back;
            }
            if (vertices > end - out || (const uint8_t*)out - back < (const uint8_t*)run)
            {
                run = out;
                continue;
            }
            gJobOfDraw[i] = jobs;
            MeshJob &job = gJobs[jobs++];
            job.out = out;
            job.parts = parts;
            job.xform = xforms + i;
            out += vertices;
            predicted += parts->price;
            faces += parts->faces;
        }
        if (body == bodyCount || jobs >= MAX_DRAWS)
            break;
        // too big for what's left, its pieces are laid out as any draws' with the next run's
        const BodyRun &b = bodies[body];
        BodyLay lay = { jobs, out, predicted, faces };
        if (bodyJob(draws, b, end, lay))
        {
            jobs = lay.jobs;
            out = lay.out;
            predicted = lay.predicted;
            faces = lay.faces;
            i += b.count;
        }
    }
    gJobCount = jobs;
    gJobsPredicted = predicted;
    gJobsFaces = faces;
}

BODY_COLD bool verticesMeshLit(uint32_t mesh)
{
    return gParts[mesh].normals && !gParts[mesh].shades;
}

BODY_COLD void verticesMeshSphere(uint32_t mesh, const int16_t* &center, int32_t &radius)
{
    center = gParts[mesh].center;
    radius = gParts[mesh].radius;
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
    return gJobs[gJobOfDraw[draw] & (BODY_PIECE - 1)].inside;
}

uint16_t gFeetMeshes[5];

// Whether one of Lara's shins is seen behind the rest of her: farther than her hips and little below them on the frame.
// Ahead of her for the shadow's sake it would be drawn over her, so all of her goes ahead then. hips: her first draw.
static __attribute__((section(".blockdraw"), noinline)) bool shinBehind(uint32_t hips)
{
    enum { BELOW = 250, FARTHER = -50, SHIN_LEFT = 2, SHIN_RIGHT = 5 };
    const int32_t* root = gXforms[hips].m;
    for (uint32_t leg = SHIN_LEFT; leg <= SHIN_RIGHT; leg += SHIN_RIGHT - SHIN_LEFT)
    {
        // the middle of knee and ankle, the shin's place and the foot's
        const int32_t* knee = gXforms[hips + leg].m;
        const int32_t* ankle = gXforms[hips + leg + 1].m;
        if (((knee[11] + ankle[11]) >> 1) - root[11] > FARTHER * (1 << FIXED_SHIFT) &&
            ((knee[7] + ankle[7]) >> 1) - root[7] < BELOW << FIXED_SHIFT)
            return true;
    }
    return false;
}

// How many buckets all of Lara may go ahead: as far as the lists reach before her nearest part. Each part held at
// their start on its own (facesMeshSorted) would go another way than the rest, and she'd show through herself.
static __attribute__((section(".blockdraw"), noinline)) uint32_t bodyLead(uint32_t hips, uint32_t lead)
{
    enum { PARTS = 15, REACH = 250, WIDE = 200, FAR_MIDDLE = 512, BUCKET = 20 };     // REACH: of a part from its joint
    int32_t nearest = 0x7FFFFFFF;
    for (uint32_t i = 0; i < PARTS; i++) {
        const int32_t z = gXforms[hips + i].m[11];
        nearest = z < nearest ? z : nearest;
    }
    nearest = (nearest >> FIXED_SHIFT) - REACH;
    uint32_t most = nearest > 0 ? (nearest * OT_FAN >> 15) + OT_MESH_LEAD - MESH_NUDGE : 0;
    // no nearer than a thing that stands before her: an animal, a crystal, a trap
    const int32_t* root = gXforms[hips].m;
    const int32_t at = root[11] >> FIXED_SHIFT, from = at - int32_t(lead * BUCKET);
    for (int32_t i = 0; i < gJobCount; i++)
    {
        const MeshJob &job = gJobs[i];
        const int32_t* m = job.xform->m;
        const int32_t place = m[11] >> FIXED_SHIFT;
        if (place > at + FAR_MIDDLE || place < from - FAR_MIDDLE || uint32_t(job.xform - gXforms - hips) < PARTS ||
            (job.parts >= gShadowParts && job.parts < gShadowPartsEnd))
            continue;
        const int16_t* c = job.parts->center;
        const int32_t z = (m[11] + m[8] * c[0] + m[9] * c[1] + m[10] * c[2]) >> FIXED_SHIFT;
        if (z >= at || z <= from || z <= 0)
            continue;
        // over her on the frame, to the side: she's as wide as WIDE from her hips
        const int32_t x = (m[3] + m[0] * c[0] + m[1] * c[1] + m[2] * c[2]) >> FIXED_SHIFT;
        const int32_t aside = x - (root[3] >> FIXED_SHIFT) * z / at;
        const int32_t reach = job.parts->radius + WIDE;
        if (aside > reach || aside < -reach)
            continue;
        const uint32_t before = (at - z) / BUCKET;
        most = before < most ? before : most;
    }
    return lead < most ? lead : most > MESH_SORTED_BUCKETS ? most : MESH_SORTED_BUCKETS;
}

__attribute__((section(".blockdraw"))) uint32_t verticesFlagsOf(uint32_t draw)      // what a push block, a door or Lara asks
{
    const uint32_t flags = gDraws[draw].flags;
    if ((flags & (MESH_SORTED_NEAR | MESH_SORTED_FAR | MESH_FEET)) != (MESH_SORTED_NEAR | MESH_FEET))
        return flags;
    static uint32_t behind;     // all of her ahead by so many buckets, or 0: her shins and feet alone
    if (gDraws[draw].mesh == gFeetMeshes[4]) {
        behind = gJobOfDraw[draw] >= 0 && !jobBody(gJobs[gJobOfDraw[draw] & (BODY_PIECE - 1)]) && shinBehind(draw)
            ? bodyLead(draw, flags >> MESH_ON_FLOOR_SHIFT & 0xFF) : 0;
    }
    if (behind)
        return (flags & ~(0xFFu << MESH_ON_FLOOR_SHIFT)) | behind << MESH_ON_FLOOR_SHIFT;
    for (uint32_t i = 0; i < 4; i++)
    {
        if (gDraws[draw].mesh == gFeetMeshes[i])
            return flags;
    }
    return flags & ~(0xFFu << MESH_ON_FLOOR_SHIFT);
}

int32_t verticesCountOf(uint32_t draw)
{
    const int32_t j = gJobOfDraw[draw];
    if (j < 0)
        return 0;
    // a body's pieces share its job: each its own mesh's
    return j >= BODY_PIECE || jobBody(gJobs[j]) ? gParts[gDraws[draw].mesh].count : gJobs[j].parts->count;
}

int32_t verticesCardShade(uint32_t draw)
{
    const DrawXform &x = *gJobs[gJobOfDraw[draw] & (BODY_PIECE - 1)].xform;
    return (((x.range * x.light[2]) >> 14) * 23) >> 12;     // 23 / 64 of the range, in quarter levels (<< 6)
}

void* verticesRoomsRoom(uint32_t &bytes)
{
    bytes = sizeof(gRoomRotated);
    return gRoomRotated;
}

const char* verticesInit(const VerticesLevel &level)
{
    gStore = (const uint8_t*)level.store;
    gMeshCount = level.store->recordCount;
    gWaterline = level.store->waterline ? (const MeshWaterline*)(gStore + level.store->waterline) : nullptr;
    gBodyStamp += 2;    // no body's records last frame's: the level's meshes lie elsewhere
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
        job.out = dspAddress(gRoomRotated + gRotatedAt[i]);
        job.groups = (room.verticesCount + 3) >> 2;
        for (int32_t r = 0; r < 3; r++)
        {
            job.m[4 * r] = room.t[r];
            for (int32_t k = 0; k < 3; k++) {
                job.m[4 * r + 1 + k] = 4 * room.m[3 * r + k];
            }
        }
    }
    memset(gRoomJobs + gRoomCount, 0, sizeof(RoomDspJob));

    const uint32_t md0[3] = { dspAddress(gRoomJobs), dspAddress(&gRoomsDone.rooms), 0 };
    const uint32_t mask = 0xFF;
    *uncached(&gRoomsDone.rooms) = 0;
    dspLoad(roomrot_dsp, ROOMROT_DSP_COUNT);
    dspWrite(0, 16, md0, 3);
    dspWrite(3, 12, &mask, 1);
    uint32_t t0 = ticks();
    dspStart(0);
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
#ifdef RENDER_LAB
    rp.zExact = rp.zMin;    // as the captured game projected it
    rp.farTable = nullptr;
#else
    rp.zExact = VIEW_EXACT << 8;
    rp.farTable = gDivFar;
#endif
    rp.farGone = *uncached(&gFacesVoidWay) == FACE_VOIDS_NONE;
    roomProjectReady(rp);
}

// Room i's vertices from .. to projected from the DSP's rotations.
static inline void roomProjectChunk(RoomProject &rp, uint32_t i, int32_t from, int32_t to)
{
    const FaceRoom &room = gRooms[i];
    rp.points = room.points + from;
    rp.count = to;      // the caustics' index, count - vertices left: from on
    roomProjectAsm(gRoomRotated + gRotatedAt[i] + from, to - from, roomVertices(room) + from, &rp);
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

BODY_COLD static void bodyExact(MeshProject* mp, int32_t index, Vertex* v);

// The game's arithmetic for one mesh vertex but its shade (meshxform.s
// .Lloop), from the job's mesh.
static void meshExact(MeshProject* mp, int32_t index, Vertex* v)
{
    const MeshJob &job = *mp->job;
    if (jobBody(job))
    {
        bodyExact(mp, index, v);
        return;
    }
    const int32_t* m = job.xform->m;
    MeshVertex p = jobVertex(job, v - job.out);     // the vertex's own: a run of them projects from its first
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
    if (uint32_t(sx) > FRAME_WIDTH || uint32_t(sy) > uint32_t(FRAME_HEIGHT))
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

// A body's vertex at the near plane (meshProjectAsm's exact): its piece's,
// worked out from the root's matrix times the piece's record.
BODY_COLD static void bodyExact(MeshProject* mp, int32_t index, Vertex* v)
{
    const MeshJob &job = *mp->job;
    const BodyJob &body = *(const BodyJob*)job.parts;
    int32_t k = body.pieces - 1;
    while (k > 0 && gDraws[body.first + k].bucket > index) {
        k--;
    }
    const DrawScene &d = gDraws[body.first + k];
    const BodyPiece &p = body.pose->piece[k];
    const int32_t* m = job.xform->m;
    DrawXform x = *job.xform;
    for (int32_t r = 0; r < 3; r++)
    {
        const int32_t* row = m + 4 * r;
        for (int32_t j = 0; j < 3; j++) {
            x.m[4 * r + j] = (row[0] * p.r[j] + row[1] * p.r[3 + j] + row[2] * p.r[6 + j]) >> FIXED_SHIFT;
        }
        x.m[4 * r + 3] = row[3] + row[0] * p.d[0] + row[1] * p.d[1] + row[2] * p.d[2];
    }
    const MeshJob piece = { job.out + d.bucket, gParts + d.mesh, &x, job.inside, job.shading, 0 };
    MeshProject pm = *mp;
    pm.job = &piece;
    meshExact(&pm, index - d.bucket, v);
}

// meshrot.dsp loaded and started on the jobs fed: the tick it started at.
static uint32_t meshesDspStart()
{
    static const uint32_t md1[4] = { 65536, 0xFFFF, 0x7F00, 0xFF };
    static const uint32_t one = 1;
    static const uint8_t places[4] = { 28, 29, 29, 29 };    // a row's, as gen_meshrot.py's compose takes them
    uint32_t md3[24] = { dspAddress(gDspJobs), dspAddress(gMeshVertices) - 8, 0 };
    for (int32_t i = 0; i < 16; i++) {
        md3[8 + i] = places[i & 3] + 4 * (i >> 2);
    }
    dspLoad(meshrot_dsp, MESHROT_DSP_COUNT);
    dspWrite(1, 24, md1, 4);
    dspWrite(2, 10, &one, 1);
    dspWrite(3, 20, md3, 3);
    dspWrite(3, 40, md3 + 8, 16);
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

// A mesh's shades by its normals in quarter levels, the DSP's arithmetic (gen_meshrot.py: 4 ambient + 3
// less the light's product >> 12, >> 8), where the DSP's might leave 0 .. 127: lit along lx ly lz in its
// space.
static inline __attribute__((always_inline)) void meshNormalsLit(const MeshJob &job, int32_t lx, int32_t ly, int32_t lz)
{
    const int32_t ambient = 4 * job.xform->ambient + 3;
    for (int32_t k = 0; k < job.parts->count; k++)
    {
        int32_t n[3];
        jobNormal(job, k, n);
        int32_t dot = int16_t(n[0] * lx + n[1] * ly + n[2] * lz) * int16_t(job.xform->range);
        job.out[k].g = clamp((ambient - (dot >> 12)) >> 8, 0, 127);
    }
}

// A body's: each piece by its own mesh, the light turned into its space by its record.
BODY_COLD static void meshNormalsBody(const MeshJob &job, int32_t lx, int32_t ly, int32_t lz)
{
    const BodyJob &body = *(const BodyJob*)job.parts;
    for (int32_t k = 0; k < body.pieces; k++)
    {
        const int16_t* r = body.pose->piece[k].r;
        const DrawScene &d = gDraws[body.first + k];
        const MeshJob piece = { job.out + d.bucket, gParts + d.mesh, job.xform, 0, 0, 0 };
        meshNormalsLit(piece, (r[0] * lx + r[3] * ly + r[6] * lz) >> 14, (r[1] * lx + r[4] * ly + r[7] * lz) >> 14,
                       (r[2] * lx + r[5] * ly + r[8] * lz) >> 14);
    }
}

static void meshNormals(const MeshJob &job)
{
    int32_t lx, ly, lz;
    meshLight(*job.xform, lx, ly, lz);
    if (jobBody(job)) {
        meshNormalsBody(job, lx, ly, lz);
    } else {
        meshNormalsLit(job, lx, ly, lz);
    }
}

// Retail's ripple table (0608930c: phd_sin(i * 2048) * 2 >> 14, so the lower
// half floors to -2), and as the frame's phase turns it: its entry at a
// coordinate's low 5 bits, the rooms' ripple's phase in.
static const int8_t kWobble[32] = {
    0, 0, 0, 1, 1, 1, 1, 1, 2, 1, 1, 1, 1, 1, 0, 0,
    0, -1, -1, -2, -2, -2, -2, -2, -2, -2, -2, -2, -2, -2, -1, -1
};
static int8_t gWobble[32];

void verticesWobblePhase(uint32_t phase)
{
    for (uint32_t i = 0; i < 32; i++) {
        gWobble[i] = kWobble[(i + phase) & 31];
    }
}

// A mesh seen across the water's surface (meshproject.s).
extern "C" void meshWobbleAsm(Vertex* v, int32_t count, const int8_t* table, int32_t inside);
extern "C" void meshWobbleSplitAsm(Vertex* v, int32_t count, const int8_t* table, const uint32_t* bits);

// Record's waterline words, or none.
static const uint32_t* waterlineOf(uint32_t record)
{
    if (!gWaterline)
        return nullptr;
    const uint32_t n = gWaterline->count;
    for (uint32_t i = 0; i < n; i++)
    {
        if (gWaterline->entries[i].record == record) {
            return (const uint32_t*)(gWaterline->entries + n) + gWaterline->entries[i].first;
        }
    }
    return nullptr;
}

// A job's vertices first .. first + count projected in place and shaded by their own (mp's divide table and exact
// set).
static inline __attribute__((always_inline)) void meshProjectRun(MeshProject &mp, const MeshJob &job, int32_t first, int32_t count)
{
    if (job.far)
    {
        for (int32_t k = first; k < first + count; k++) {
            meshExact(&mp, k, job.out + k);
        }
    }
    else
    {
        meshProjectAsm(job.out + first, count, &mp);
    }
    if (job.shading == MESH_SHADES) {
        meshShadesAsm(job.out + first, count, job.parts->shades + first, job.xform->ambient);
    }
}

// ... as a call: a tree's runs, and the slave's projection.
static __attribute__((noinline)) void meshProjectSpan(MeshProject &mp, const MeshJob &job, int32_t first, int32_t count)
{
    meshProjectRun(mp, job, first, count);
}

// A tree's vertices projected and shaded but its plane's run (DrawScene.bucket's: its first corner << 24 | its corners
// << 16; draws.s .Lplant), which no face of the draw names.
static __attribute__((noinline)) void meshProjectPlant(MeshProject &mp, const MeshJob &job, uint32_t run)
{
    const int32_t from = run >> 24, to = from + (run >> 16 & 0xFF);
    meshProjectSpan(mp, job, 0, from);
    meshProjectSpan(mp, job, to, job.parts->count - to);
}

// Job i's vertices projected in place and shaded, a tree's plane left out (draw's DrawScene.bucket, 0 but for a
// tree). Most of the master's draws do it in verticesDraws' own loop.
static void meshProject(MeshProject &mp, int32_t i, uint32_t draw)
{
    const MeshJob &job = gJobs[i];
    mp.inside = job.inside;
    mp.job = &job;
    const uint32_t run = gDraws[draw].bucket;
    if (run) {
        meshProjectPlant(mp, job, run);
    } else {
        meshProjectSpan(mp, job, 0, job.parts->count);
    }
    if (job.shading == MESH_NORMALS) {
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

// Each job's claim (tasClaim's bit 7) by the CPU that projects it, the slave's marked projected once it has
// (verticesHelp): cleared as the job is fed.
static uint8_t gJobClaims[MAX_DRAWS] __attribute__((aligned(16)));
#define JOB_PROJECTED   0x81
#define JOB_MASTERS     (FACE_WOBBLE | FACE_WATERLINE)  // a draw's flags that keep its job on the master

static inline uint32_t jobBytes(const MeshJob &job)
{
    return ((job.parts->count + 3) & ~3) * sizeof(Vertex);
}

// The jobs from the first the master knows the DSP has written. The DSP takes them in order and each one's output
// follows the last's, so a job written has those before it written too.
static int32_t gJobsWritten;

// Job j's output all there from the DSP (the cycles waiting added to wait).
static __attribute__((noinline)) void jobWritten(int32_t j, uint32_t &wait)
{
    volatile uint32_t* last = jobLast(gJobs[j]);
    if ((*last & 0xFF) == DSP_UNWRITTEN)
    {
        uint32_t w0 = ticks();
        while ((*last & 0xFF) == DSP_UNWRITTEN) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
}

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
    int32_t j = gJobOfDraw[draw];
    if (j < 0)
        return nullptr;
    return j < BODY_PIECE ? gJobs[j].out : gJobs[j - BODY_PIECE].out + gDraws[draw].bucket;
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

void verticesClaimMasters()
{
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

void verticesRoomWait(uint32_t i, uint32_t &wait)
{
    for (int32_t c = gChunkAt[i]; c < gChunkAt[i + 1]; c++)
    {
        volatile uint8_t* projected = uncached(gChunkProjected + c);
        if (*projected)
            continue;
        uint32_t w0 = ticks();
        while (!*projected) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
}

// Body job i, fed as its root's mesh: its pieces' records (each one's
// offset, rotation's columns times 4, groups, the ambient's coefficient)
// and its job's tail (gen_meshrot.py). A light the DSP's arithmetic can't
// hold (MESH_NORMALS) leaves the DSP the ambient alone, the shades worked
// out here, piece by piece (meshNormals). Else each piece's light holds as
// its root's: each of its coefficients is at most the light's length times
// range * 16, and its first, though it may wrap in 32 bits, wraps the row's
// sum by a multiple of 2^34, which leaves the shade's bits (t4 & 0x7F00) as
// they are.
BODY_COLD static void bodyFeed(int32_t i)
{
    MeshJob &job = gJobs[i];
    const BodyJob &body = *(const BodyJob*)job.parts;
    MeshDspJob &d = gDspJobs[i];
    uint32_t* const records = bodyRecords(job.xform);
    records[BODY_RECORD] = ((job.xform->ambient + 1) << 16) - 1;
    const BodyPiece* piece = body.pose->piece;
    for (int32_t k = 0; k < body.pieces && !body.written; k++, piece++)
    {
        uint32_t* rec = records + BODY_RECORD * k + (k > 0);
        const MeshParts &p = gParts[gDraws[body.first + k].mesh];
        rec[0] = piece->d[0];
        rec[1] = piece->d[1];
        rec[2] = piece->d[2];
        for (int32_t j = 0; j < 3; j++)
        {
            rec[3 + 3 * j] = 4 * piece->r[j];
            rec[4 + 3 * j] = 4 * piece->r[3 + j];
            rec[5 + 3 * j] = 4 * piece->r[6 + j];
        }
        rec[12] = dspAddress(p.packed);
        rec[13] = (p.count + 3) >> 2;
    }
    d.src = dspAddress(job.xform + 1);
    d.groups = body.pieces;
    d.entry = MESHROT_DSP_BODY;
    d.place = 24;
    d.longwords = BODY_RECORD + 1;
}

void verticesMeshesFeed(int32_t from, int32_t to)
{
    if (to < 0) {
        to = gJobCount;
    }
    if (!from) {
        gJobsWritten = 0;
    }
    if (from < to) {
        verticesFeedAsm(gJobs + from, to - from, gDspJobs + from, kTails);
    }
    for (int32_t b = 0; b < gBodyJobCount; b++)
    {
        if (gBodyJobs[b] >= from && gBodyJobs[b] < to) {
            bodyFeed(gBodyJobs[b]);
        }
    }
    for (int32_t i = from; i < to; i++)
    {
        *jobLast(gJobs[i]) = DSP_UNWRITTEN;
        *uncached(gJobClaims + i) = 0;
    }
    gPiecesProject.nearTable = gDivNear;
    gPiecesProject.exact = meshExact;
    gPiecesProject.divScaled = gDivScaled;
    gPiecesProject.farScaled = gFarScaled;
    gPiecesProject.wobble = nullptr;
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

// What verticesDraws has for few draws or few frames, apart from it: the loop every draw runs stays small in the cache.

// Job j, the slave's: projected there.
static __attribute__((noinline)) void drawSlaves(int32_t j, uint32_t &wait)
{
    volatile uint8_t* claim = uncached(gJobClaims + j);
    if (*claim != JOB_PROJECTED)
    {
        uint32_t w0 = ticks();
        while (*claim != JOB_PROJECTED) {
            busPause();
        }
        wait += ticksCycles(w0, ticks());
    }
    cacheDrop(gJobs[j].out, jobBytes(gJobs[j]));
}

// Job j written by the DSP: one look for every job up to last, unless the DSP is still on them.
static __attribute__((noinline)) void drawWritten(int32_t j, int32_t last, uint32_t &wait)
{
    if ((*jobLast(gJobs[last]) & 0xFF) != DSP_UNWRITTEN)
    {
        gJobsWritten = last + 1;
        return;
    }
    jobWritten(j, wait);
    gJobsWritten = j + 1;
}

// A draw's mesh seen across the water's surface or split by it, a tree's, one lit by its normals or one too far off
// for the DSP.
static __attribute__((noinline)) void drawOther(uint32_t draw, int32_t j)
{
    // a mesh wholly inside the frame wobbles as it's projected; any other, and
    // Lara's split by her waterline, after (a shadow's draw names no record)
    const DrawScene &d = gDraws[draw];
    const uint32_t flags = d.flags;
    const MeshJob &job = gJobs[j];
    const uint32_t* dry = flags & FACE_WATERLINE && d.type == DRAW_MESH ? waterlineOf(d.mesh) : nullptr;
    const bool projected = flags & FACE_WOBBLE && !dry && job.inside && !job.far;
    gPiecesProject.wobble = projected ? gWobble : nullptr;
    meshProject(gPiecesProject, j, draw);
    gPiecesProject.wobble = nullptr;    // as verticesDraws takes it
    if (projected)
        return;
    if (dry)
    {
        // the points on the other side of the surface from the camera: with
        // it above, those under the water (dry's clear), else those above
        const uint32_t flip = flags & FACE_WOBBLE ? ~0u : 0;
        uint32_t bits[8];       // a mesh's 255 vertices at most
        for (int32_t k = 0; k < (job.parts->count + 31) >> 5; k++) {
            bits[k] = dry[k] ^ flip;
        }
        meshWobbleSplitAsm(job.out, job.parts->count, gWobble, bits);
    }
    else if (flags & FACE_WOBBLE && job.parts->count)
    {
        meshWobbleAsm(job.out, job.parts->count, gWobble, job.inside);   // across the frame's edge
    }
}

void verticesDraws(uint32_t from, uint32_t to, const Vertex** made, uint32_t &wait)
{
    int32_t last = -1;
    for (uint32_t k = to; k > from && last < 0; ) {
        last = gJobOfDraw[--k];
    }
    last &= BODY_PIECE - 1;
    MeshProject &mp = gPiecesProject;
    for (uint32_t k = from; k < to; k++, made++)
    {
        const int32_t j = gJobOfDraw[k];
        const DrawScene &d = gDraws[k];
        if (uint32_t(j) >= BODY_PIECE)
        {
            // none, or a body's later piece, projected at its first
            *made = j < 0 ? nullptr : gJobs[j - BODY_PIECE].out + d.bucket;
            continue;
        }
        const MeshJob &job = gJobs[j];
        *made = job.out;
        const uint32_t masters = d.flags & JOB_MASTERS;
        if (!masters && !tasClaim(uncached(gJobClaims + j)))
        {
            drawSlaves(j, wait);
            continue;
        }
        if (j >= gJobsWritten) {
            drawWritten(j, last, wait);
        }
        if (masters | d.bucket | uint32_t(job.far) || job.shading == MESH_NORMALS)
        {
            drawOther(k, j);
            continue;
        }
        mp.inside = job.inside;
        mp.job = &job;
        meshProjectAsm(job.out, job.parts->count, &mp);
        if (job.shading == MESH_SHADES) {
            meshShadesAsm(job.out, job.parts->count, job.parts->shades, job.xform->ambient);
        }
    }
}

void verticesHelp(uint32_t count, uint32_t &wait)
{
    bool written = false;   // the first job it takes is the last of them: that one there, they all are (gJobsWritten)
    MeshProject mp = gPiecesProject;
    mp.wobble = nullptr;
    for (int32_t i = int32_t(count) - 1; i >= 0; i--)
    {
        const int32_t j = gJobOfDraw[i];
        if (j < 0 || j >= BODY_PIECE || gDraws[i].flags & JOB_MASTERS)
            continue;
        if (!tasClaim(uncached(gJobClaims + j)))
            return;     // the master's, and those before it
        if (!written)
        {
            jobWritten(j, wait);
            written = true;
        }
        const MeshJob &job = gJobs[j];
        cacheDrop(job.out, jobBytes(job));     // as the DSP left them
        meshProject(mp, j, i);
        *uncached(gJobClaims + j) = JOB_PROJECTED;
    }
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
