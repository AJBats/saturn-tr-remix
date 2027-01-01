// The new renderer's data: what it reads of the level and the frame, in the
// game's own layouts where it reads the game's, and what it hands between its
// stages. The level's own layouts are kept: the packer and the game write
// them as they are. The limits the game's headers define too are defined
// once, theirs first where both are included (the same values).
//
// Comments name the code a part reproduces exactly: the game's before step 8
// (openlara draw.h, saturn/render.cpp and rooms.cpp, the assembly faces.s,
// flush.s, xform.s and meshxform.s; d10edc4 is its last), which the lab
// keeps as the game's way it checks against (lab/game*.s, lab/game.cpp).
#ifndef RENDER_TYPES_H
#define RENDER_TYPES_H

#include <stdint.h>

#ifndef ALIGN16
#define ALIGN16 __attribute__((aligned(16)))
#endif

// The game's divide table (common.cpp): the projection's and the pose's.
extern uint16_t divTable[];

// What runs once as a level starts, for size: high work RAM it leaves is the level's
#define LEVEL_START __attribute__((optimize("Os")))

namespace render {

struct Vertex
{
    union
    {
        struct
        {
            int16_t x;
            int16_t y;
        };
        uint32_t xy;
    };
    int16_t z;
    uint8_t g;
    uint8_t clip;
};

struct Face
{
    uint32_t flags;
    Face* next;
    int16_t indices[4];     // corners: byte offsets in their CPU's half of gVertices
};

// A frame's rooms' vertices as the walk places them, from ROOMS_VERTICES_BOTTOM; the captures the lab replays
// kept the master's below them.
#undef MAX_VERTICES     // openlara/common.h's, for its other platforms
#ifdef RENDER_LAB
#define MAX_VERTICES    (5 * 1024)      // tools/labscene.py's, the captures'
#define ROOMS_VERTICES_BOTTOM   MASTER_VERTICES
#else
#define MAX_VERTICES    3328
#define ROOMS_VERTICES_BOTTOM   0
#endif
#define MAX_DRAWS       256     // a frame's: the master's 2048 vertices hold about that many of the smallest meshes
#ifndef MASTER_VERTICES
#define MASTER_VERTICES 2048
#endif
// Nearer than this a room vertex is divided exactly, not by the table: its steps
// (z >> 4) move a corner up close by an eighth of its distance from the centre.
#define VIEW_EXACT      2048

#ifndef MAX_CMDS
#define MAX_CMDS        1792    // VRAM_MAX_CMDS
#endif

#ifndef OT_SHIFT
#define OT_SHIFT        4
#endif
#ifndef OT_SIZE
#define OT_SIZE         1281
#endif
// A face's bucket is its middle's distance (faces.h facesFan), and the meshes' lie OT_LEAD - OT_MESH_LEAD
// nearer than the rooms': the lists' heads start that many into theirs. OT_BUCKETS in all, some for a middle
// off the frame's side at the far plane.
#define OT_LEAD         22
#define OT_MESH_LEAD    14
#define OT_BUCKETS      (OT_SIZE + OT_LEAD + 96)

struct RoomQuad
{
    uint32_t flags;
    uint16_t indices[4];    // byte offsets into the room's vertices
};

struct RoomVertex
{
    uint8_t x, y, z, g;
};

struct MeshVertex
{
    int16_t x, y, z;
};

struct Texture
{
    uint16_t srca, colr, size, attr, color, reserved, pad, contrast;
};

struct Sprite
{
    uint16_t srca, colr, size, attr;
    int16_t l, t, r, b;
};

// The room texture cache (saturn/detail.h): slots in VDP1 VRAM holding the
// room textures in use, whole, in quadrants for a split quad, in tiles for a
// quadrant split again, transposed, or at half or a quarter of their size; a
// texture's key is Texture.reserved - 1.
#ifndef DETAIL_MAX_KEYS
#define DETAIL_MAX_KEYS     1088
#endif
#ifndef DETAIL_SLOT_SIZE
#define DETAIL_SLOT_SIZE    2048
#endif
#ifndef DETAIL_FULL_SLOTS
#define DETAIL_FULL_SLOTS   128
#endif
#ifndef DETAIL_MIP_SLOTS
#define DETAIL_MIP_SLOTS    64
#endif
enum DetailVariant { DETAIL_WHOLE, DETAIL_QUADS, DETAIL_TURNED, DETAIL_MIP1, DETAIL_MIP1_TURNED, DETAIL_MIP2,
                     DETAIL_MIP2_TURNED,
#ifndef RENDER_LAB
                     DETAIL_TILES,  // the lab's captures hold the others'
                     DETAIL_QUADS_TURNED,   // the transposed texture's quadrants: a near quad split along its other side
#endif
                     DETAIL_VARIANTS };

struct DetailSlot
{
    uint16_t key;           // the texture's key, its variant << 12
    uint32_t frame;         // last drawn
};

// The CPUs' caches of shaded copies of colour tables (render.cpp): a copy of
// a face's table with a gouraud value added to its colours draws as gouraud
// would, all corners taking that value, without its cost. Two-way set
// associative by table and value, in VDP1 VRAM. A key 0 holds nothing: the
// keys and frames are cleared as a level starts, and only then.
struct ShadeCache
{
    uint32_t frame;         // the frame being built
    uint32_t copies;        // vram / 8, as a command's colour table takes it
    uint32_t vram;          // the copies' VDP1 VRAM offset; 0: none
    uint32_t (*miss)(ShadeCache* cache, uint32_t key, uint32_t index);
    uint32_t keys[256];     // table address / 8 << 15 | gouraud value
    uint32_t frames[256];   // last drawn
};

#ifndef SHADE_TABLE_SIZE
#define SHADE_TABLE_SIZE 32
#endif

// Command words: ctrl|link, pmod|colr, srca|size, A, B, C, D, grda|0.
union Command
{
    uint32_t w[8];
};

#ifndef VRAM_FRAME_CMDS
#define VRAM_FRAME_CMDS     0x00060
#endif
#ifndef VRAM_GOURAUD_BASE
#define VRAM_GOURAUD_BASE   (VRAM_FRAME_CMDS + MAX_CMDS * 32)
#endif

// A draw of the master's.
enum DrawType
{
    DRAW_MESH = 1,          // a mesh or static mesh: its faces by faces.s
    DRAW_SHADOW,            // a shadow's: its quads
    DRAW_COPY               // a face as the game made it (a sprite's, a
                            // portal's fill), into its bucket
};

struct DrawScene
{
    uint8_t type;           // DrawType
    uint8_t inside;         // MeshFaces.inside
    uint16_t mesh;          // MESH's
    uint32_t flags;         // MeshFaces.flags
    int32_t base;           // its first vertex
    int32_t first, count;   // its faces in MPOL
    int32_t bucket;         // DRAW_COPY's; a body piece's first vertex in its job; a tree's plane left out, its
                            // run (MeshPlant.run: first corner << 24 | corners << 16 | first quad << 8 | quads)
};

// A draw's thing (render.cpp depthHintObject's: an item, or a room's static)
// and its mesh, from the thing's first drawn: what the draw order hints name
// (DTHG, the scene's draws'; a draw list's hinted calls' draws).
#define NO_THING    0xFF        // kind: a draw of no thing (a shadow's, a copy)

struct DrawThing
{
    uint8_t kind;           // 0 an item, 1 a static
    uint8_t owner;          // a static's room
    uint8_t node;
    uint8_t pad;
    uint16_t index;         // the item's in the level, or the static's in its room
    uint16_t pad2;
};

// A call whose thing may have a draw order hint (the bit of its index & 31
// in the frame's mask of its kind: hints.h hintsMasks), and its draws: a
// draw list's.
struct HintedCall
{
    uint8_t kind;           // DrawThing's
    uint8_t owner;
    uint16_t index;
    uint16_t first, count;  // its draws
};

// A draw's transform as the game set it up (the capture's record).
struct DrawXform
{
    int32_t m[12];          // the matrix's rows: m00 m01 m02 tx, m10 m11 m12 ty, m20 m21 m22 tz
    int32_t ambient, range; // the light: gLightAmbient, gLightRange
    int16_t light[3];       // ... gLightView
    int16_t shadow[4];      // a shadow's x, z, half sizes x, z (render.cpp shadowVertices)
    int16_t pad;
};

struct PoseArm
{
    uint32_t frame;         // in PFRM, or ~0: the arm moves with the body
    int32_t frameRate;
    int16_t angle[3];
    uint8_t useBasis, pad;
};

// A node's flag (int16 x y z, then the flags): a joint the diet holds still
// (tools/diet.py), merged into its parent's mesh, neither turned nor drawn
// (pose.s; draws.h drawsJointsDrawn).
#define NODE_FLAG_STILL     32

struct PoseItem
{
    uint8_t lara;           // Lara's nodes (draw.h drawLaraNodesLerp), else drawNodesLerp's
    uint8_t count;          // its model's nodes, a mesh each
    uint16_t firstDraw;     // its first mesh's draw (DRAW, XFRM); the rest follow
    uint32_t nodes;         // in PNOD
    uint32_t frameA, frameB;    // in PFRM
    int32_t frameDelta, frameRate;  // ItemObj::getFrames's
    uint32_t visibleMask;
    int32_t pos[3];
    int16_t angle[3];
    int16_t extraCount;     // an enemy's extra angles (head, neck), as many as its nodes' ROT flags take
    int16_t extra[4];
    int16_t torso[3], head[3];  // Lara's
    uint8_t weapon;
    uint8_t matrix;         // the frame's matrix it is drawn under, + 1 (draw.h drawNodesLerp's); 0: placed
                            // and turned by its pos and angle (drawModel's)
    uint16_t item;          // its index in the level (0xFFFF: none), what its light eases by (pose.h PoseEased)
    PoseArm arms[2];        // Lara's right and left
};

struct PoseLight
{
    int16_t roomX, roomZ;   // its room's place, in sectors
    uint8_t intensity;      // the item's own (0: lit by its room)
    uint8_t ambient;        // its room's
    uint8_t lights;         // its room's lights, from first in LGHT
    uint8_t room;           // the room, what it fades with (rooms.h roomsFades)
    uint32_t first;
};

struct PoseStatic
{
    uint16_t draw;          // DRAW's
    uint8_t quadrant;       // its quarter turn (STATIC_MESH_QUADRANT)
    uint8_t room;           // its room, what it fades with (rooms.h roomsFades)
    int32_t intensity;      // STATIC_MESH_INTENSITY
    int32_t x, y, z;        // its place in the world
};

// A muzzle flash of Lara's guns (draw.h drawFlash): its draw, the draw of
// the hand it shows at, its turn, its place along the hand and its light
// (ExtraInfoLara::Arm::Flash), the item (POSE's) it is of.
struct PoseFlash
{
    uint16_t draw, hand;
    int16_t angle, offset, intensity;
    uint16_t item;
};

// A mesh drawn under a matrix given (render.cpp renderMesh): its draw, and
// the matrix and light it takes (FrameCalls.matrices, matrixLights).
struct PoseMesh
{
    uint16_t draw;
    uint16_t given;
};

struct PoseShadow
{
    uint16_t draw;          // DRAW's
    uint16_t item;          // POSE's
    int16_t floor;          // the floor's height under the item
    uint16_t size;          // the shadow's, its half sizes the box's times size >> 10
};

struct RoomLevel
{
    int16_t x, z;           // its place, in steps of 256
    int16_t yTop;
    uint8_t flags;          // ROOM_FLAG_WATER
    uint8_t portals;
    uint16_t vertices;
    uint16_t black;         // past this z the whole room is at the fog's floor (0: no such test)
    uint32_t first;         // its first portal in RPRT
};

// RoomLevel.flags: entered from a room with tiles of a floor on VDP2 by a doorway with its foot at the floor's
// height, it goes on under the floor: a tunnel's mouth (pack_level.py take_floor_rooms).
#define ROOM_DOORWAY    2
// ... wholly under that floor: the walk enters it through any window, however small, as nothing would
// show in its stead but the floor (rooms.s ROOM_PAST_FLOOR)
#define ROOM_UNDER      4
// ... nothing in it to draw, in a level whose frame isn't erased (a skylight's shaft, pack_level.py
// mark_empty): its window is painted black, as retail's cleared frame shows it (rooms.cpp roomsInit)
#define ROOM_EMPTY      8

// The rooms a walk saw only through a floor's openings and doorways (rooms.h roomsUnderOnly), each with the
// openings it was seen through, and those openings: each a room over the floor and a portal of it.
#define UNDER_LISTED    8
#define UNDER_OPENINGS  8
struct UnderOnly
{
    uint8_t count, openings;
    uint8_t rooms[UNDER_LISTED];
    uint8_t through[UNDER_LISTED];          // a bit for each of the openings
    uint8_t from[UNDER_OPENINGS];
    const int16_t* portal[UNDER_OPENINGS];  // as rooms.s reads it: to, normal, corners
};

// A portal (as rooms.s reads it: to, normal, corners, int16_t each) out of room 'from' over a floor on VDP2 at
// height y, that what lies past it shows only through: an opening at the floor's height into a room wholly
// under it, or a doorway with its foot at that height into a room that goes on under it.
static inline bool floorOpening(const int16_t* p, const RoomLevel* level, uint32_t from, int32_t y)
{
    const RoomLevel &to = level[uint16_t(p[0])];
    if (level[from].yTop >= y - 2)
        return false;
    if ((((const uint8_t*)p)[2] & 12) == 4)     // its normal's on y
        return uint32_t(p[5] - (y - 2)) <= 4 && to.yTop >= y - 2;
    const int32_t a = p[5] > p[8] ? p[5] : p[8], b = p[11] > p[14] ? p[11] : p[14];
    return (to.flags & ROOM_DOORWAY) && uint32_t((a > b ? a : b) - (y - 2)) <= 4;
}

// A room queued: its window (x0 y0 x1 y1) and matrix (the view placed at the
// room, Matrix's 12 int32).
struct RoomSeen
{
    uint16_t room;
    uint16_t dropped;       // listed, not drawn: nothing of it, its window filled
    int32_t window[4];
    int32_t m[12];
};

// A shape nothing can be seen through (saturn/occluders.txt), lo <= hi, world units: a solid
// box, or a flat rectangle (lo = hi on one axis) with side k + 1 above its plane on axis k, or
// -(k + 1) below, the side it can be seen from. above: only looked at with the camera above its top
// (over the body of a Sphinx with a tunnel in it, which is no solid thing to a camera inside).
struct SolidBox
{
    int32_t lo[3], hi[3];
    int16_t side, above;
};

// One on the frame (rooms.s roomsBoxesAsm): a rectangle wholly inside its outline, its nearest
// corner's depth, and where a point lies if it's behind it, from the camera: lo < p < hi on
// each axis, past each side of a box that faces the camera, or past a flat one's plane. A ray
// through the rectangle has met the shape by the time it's past them.
#define BOXES_SEEN  6
struct BoxSeen
{
    int16_t x0, y0, x1, y1;
    int32_t near;
    int32_t lo[3], hi[3];
    int32_t area;
};

struct RoomGeometry
{
    uint32_t quads, triangles, points;  // offsets in RGEO; NO_GEOMETRY: none in the scene
    uint16_t quadsCount, trianglesCount;
    uint16_t facing[6];     // RoomInfo.facing
    uint32_t water;         // 0 for none, or 3 uint16: at the ends of its lists a dip's quads and triangles, then
                            // the masks round it (faces.h facesFloorMasks); then its water (facesShimmers)
};

#define NO_GEOMETRY     0xFFFFFFFF

// The faces that can't show from where the camera is, by the square sector it is in, for some of a level's sectors
// (saturn/view_faces/, tools/viewfaces.py), in its mesh store: each face with the rectangles of sectors it can't show
// from. The rooms' copies of their faces (roomstream.h) are marked by it, FACE_UNSEEN, and facesroom.s passes the
// marked over in a job with JOB_VIEWED.
struct ViewRoom
{
    uint16_t data;          // the room whose geometry this is, by its place in the file; VIEW_ITEM | an item on its
                            // spot, after the rooms: first and count are its rectangles alone
    uint16_t room;          // the room that has that geometry now (a flip map swaps it), or NO_VIEW_ROOM
    uint16_t first, count;  // its faces: where the first's words are, and how many
    uint16_t marked;        // the two sectors its copy is marked for, one << 8 | the other
    uint16_t some;          // faces that marked
};
struct ViewFaces
{
    uint16_t rooms;
    uint16_t roomsAt, sectorsAt, facesAt;   // bytes from here
    uint8_t x0, z0, nx, nz; // the sectors' bounds, at most 15 by 16
    int8_t y0, y1;          // the camera's heights, in 256 world units
    uint16_t eggsAt;        // 0: none; else an egg after another, 0xFFFF the last's: its item, then for each x of the
                            // bounds and each z, 16 of them, 4 bits: which of its models shows what can be seen of it
                            // from there (openlara/common.h MUTANT_EGG_STILL on)
                            // sectors: a uint16 for each x, bit z set if the camera's sector there is one of them
                            // faces: VIEW_TRIANGLE | rectangles << VIEW_RECTS | its place in its room's quads or
                            // triangles, then as many rectangles, x0 << 12 | 15 - x1 << 8 | z0 << 4 | 15 - z1 from the
                            // bounds' corner, x1 and z1 in it; no rectangles: it can't show from any of the sectors
};
#define VIEW_TRIANGLE   0x8000
#define VIEW_ITEM       0x8000  // in ViewRoom.data
#define VIEW_RECTS      12
#define VIEW_PLACE      0xFFF
#define JOB_VIEWED      (1u << 31)      // in FaceRoom.phase, which is read by its low 5 bits
#define FACE_UNSEEN     0x40    // in a room face's flags' byte 1: can't show from here (facesroom.s .Lbehind)
#define FACE_MARKED     0x20    // ... in the room's first of the ids: this copy has been marked
#define NO_VIEW_ROOM    0xFFFF

// The caustics under water: a vertex's shade offset is the wave at its start
// (its index's) plus the frame's phase.
struct RoomCaustics
{
    int32_t phase;          // gCausticsFrame
    int16_t wave[32];       // gCaustics
    uint8_t starts[32];     // gRandTable, & 31
};

struct PoseCamera
{
    int32_t pos[3];         // gCameraViewPos
    int16_t rotation[9];    // gViewRotation
    int16_t pad;
};

enum CallKind { CALL_VIEWPORT = 1, CALL_MODEL, CALL_STATIC, CALL_SHADOW, CALL_SPRITE, CALL_RECT, CALL_GLYPH, CALL_MESH, CALL_QUAD };

struct CallRecord
{
    uint8_t kind;
    uint8_t room;           // a sprite: a room's (fogged, and none within 640 of the camera)
    uint16_t index;         // a model's or shadow's ItemRecord, a static's room, a sprite's, a rectangle's type,
                            // a glyph's sprite, a mesh's matrix (FrameCalls.matrices), a quad's colour
    uint32_t flags;         // the faces' at the call (FACE_WATER)
    int32_t args[6];        // a viewport's x0 y0 x1 y1; a model's item's index in the level; a static's
                            // RoomMesh (xy, zf), place from the camera and index in its room; a
                            // model's matrix + 1 after (FrameCalls.matrices: drawn under it, as
                            // drawNodesLerp is, no sphere tested; 0 none); a shadow's floor; a sprite's x y z and shade; a rectangle's x y width
                            // height, colour and bucket; a glyph's left top right bottom on the frame; a
                            // mesh's index in level.meshes; a quad's corners (x << 16 | y each) and
                            // bucket (args[5])
};

#define AFRM_BASE   0x10000

// The game's own layouts, as the renderer reads them.
struct GameItem             // ItemObj
{
    uint32_t vtable;
    uint32_t room;          // +4 (the lab's none: its room is its record's)
    int32_t pos[3];         // +8
    int16_t angle[3];       // +20
    uint16_t flags;         // +26
    uint8_t pad0[4];
    uint16_t animIndex;     // +32
    uint16_t frameIndex;    // +34
    uint8_t pad1[16];
    uint8_t type;           // +52
    uint8_t intensity;      // +53
    uint8_t pad2[6];
    uint32_t visibleMask;   // +60
    const uint8_t* extra;   // +64 (the lab's: its scene's copy, OEXT)
    uint32_t nextItem;      // +68
    uint8_t pad3[4];
};

struct GameArm              // ExtraInfoLara::Arm
{
    int16_t angle[3];
    uint8_t pad0[6];
    uint16_t animIndex;     // +12
    uint16_t frameIndex;    // +14
    int16_t flash[4];       // +16 its muzzle flash: timer (0: none), turn, place along the hand, light
    uint8_t pad1[5];
    uint8_t useBasis;       // +29
    uint8_t pad2[2];
};

struct GameLara            // ExtraInfoLara, its first bytes
{
    uint8_t pad0[10];
    uint8_t weapon;         // +10
    uint8_t pad1;
    int16_t head[3];        // +12
    int16_t torso[3];       // +18
    GameArm arms[2];        // +24: right, left
    uint8_t pad2[108];
    uint16_t meshes[15];    // +196: each joint's mesh (level.meshes), in the order drawn
    uint16_t pad3;
};

struct ItemRecord
{
    GameItem item;
    uint16_t room;          // its room's index
    uint16_t index;         // the item's in the level
};

struct GameAnim             // Anim
{
    uint32_t frameOffset;   // bytes
    uint8_t frameRate;      // +4
    uint8_t frameSize;
    uint8_t pad0[10];
    uint16_t frameBegin;    // +16
    uint16_t frameEnd;      // +18
    uint8_t pad1[12];
};

struct GameModel            // Model
{
    uint8_t type;
    int8_t count;           // its nodes, a mesh each
    uint16_t start;         // its first mesh in level.meshes
    uint16_t nodeIndex;
    uint16_t animIndex;
};

struct GameStaticMesh       // StaticMesh
{
    uint16_t id;
    uint16_t meshIndex;     // +2
    uint32_t flags;         // +4: STATIC_MESH_FLAG_VISIBLE
    int32_t vsXY, vsZR;     // +8: its visible sphere, x y, z r (int16 each)
    uint8_t boxes[24];
};

struct RoomLights
{
    uint8_t ambient, lights;
    uint16_t pad;
    uint32_t first;         // in LGHT
};

// A room as its faces take it: a job of the walk's, for the vertices and
// the faces.
struct FaceRoom
{
    RoomQuad* quads;            // the runs square to an axis, then the rest; a quad keeps its
                                // turn and mip level in its flags' top byte
    const RoomQuad* triangles;
    const RoomVertex* points;   // its vertices in room space
    const Vertex* vertices;     // ... as drawn
    uint16_t quadsCount, trianglesCount;
    uint16_t facing[6];         // the runs square to an axis, facing +x, -x, +y, -y, +z, -z
    int32_t camera[3];          // the camera from the room's origin
    int16_t m[9];               // its matrix's rows (room vertex units times 4)
    int32_t t[3];               // ... and translation
    int32_t clip[4];            // its portal window: x0 y0 x1 y1
    uint32_t flags;             // FACE_WATER for a wet room
    int32_t ripple;             // across the water's surface from the camera: its corners wibble
    int32_t phase;              // ... by this phase
    uint16_t verticesCount;
    uint16_t room;              // its index in the level
    const int16_t* caustics;    // a wet room's: each vertex's shade offset, by its index (32); else none
};

// The level's meshes as the renderer reads them (tools/meshstore.py): each
// level mesh's record (NO_MESH: none), each record's offset in the store,
// each record's faces' offset from that table's start (a FaceSet), the
// materials; a record is the mesh's 20-byte header as the game keeps it
// (Mesh: center, radius, intensity, vertices, lighting, quads, triangles,
// bound), its groups for meshrot.dsp (4 vertices each: lit by normals, the 4
// normals' bytes + 128 then the vertices' int16 x y z, 10 longwords; else
// the vertices alone, 6), its shades (a byte a vertex, to a longword), its
// faces; then the save crystal's (CrystalArt).
#define MESH_STORE_MAGIC    0x4D53483B  // 'MSH;'
#define NO_MESH             0xFFFF

struct MeshStore
{
    uint32_t magic;
    uint32_t meshCount;         // the level's
    uint32_t recordCount;
    uint32_t materialCount;
    uint32_t index;             // the uint16 records of the level's meshes
    uint32_t records;           // the uint32 offsets of the records
    uint32_t faceSets;          // the uint32 offsets of the records' faces from here
    uint32_t materials;
    uint32_t crystal;           // the CrystalArt's offset; 0: none
    uint32_t bodies;            // the distant dead bodies' table's offset (bodies.h BodyFar); 0: none
    uint32_t waterline;         // the MeshWaterline's offset; 0: none
    uint32_t mips;              // the MeshMips' offset; 0: none
    uint32_t plants;            // the trees' MeshPlants' offset; 0: none
    uint32_t reach;             // the statics reaching through a portal of their room (tools/pack_level.py
                                // static_reaches_out): their count and the doors', then for each room beyond, the static's
                                // room << 8 | its index there and that room (REACH_SEEN while in view, draws.cpp),
                                // uint16 pairs in order; then each door's item and the room it swings into
                                // (doors_reach_out; saturn/render.cpp renderWalkDoors), in order; 0: none
    uint32_t view;              // the ViewFaces' offset; 0: none
    uint32_t ring;              // the orders of the ring's items' faces (tools/ringorder.py section), then the records and
                                // faces only the ring draws, to the store's end
                                // (saturn/render.cpp ringLevel); 0: none
};

// A tree (tools/diet.py tree_diet: upright planes through its trunk, the trunk a card): its level mesh; the radius
// of its sphere on the screen in pixels it's drawn small below; its record, and the one drawn small (half its texels
// across, plant_far; the same corners); its planes' normals in the mesh (x, z; 16384 = 1), and each plane's run of
// corners and of quads (first, count). Each placement leaves out the run of the plane most nearly edge on to the
// camera (draws.s .Lplant: DrawScene.bucket). The section: their count and a pad, then these.
#define PLANT_PLANES 3

struct MeshPlant
{
    uint16_t mesh;
    uint16_t px;
    uint16_t record, small;
    int16_t plane[PLANT_PLANES][2];
    uint8_t run[PLANT_PLANES][4];
};

// A static's panel drawn simpler far off (saturn/mips/<level>.txt, tools/
// pack_level.py mip_records): its level mesh, its levels, its panel's side
// points in the world (the middles of its left and right edges, as its one
// static places them), then each level's record and the width on screen in
// pixels it is drawn below, the mesh's own first. The section: their count
// and a pad, then these.
struct MeshMipLevel
{
    uint16_t record;
    uint16_t below;
};

struct MeshMip
{
    uint16_t mesh;
    uint16_t levels;
    int32_t left[3], right[3];
    MeshMipLevel level[];
};

// Lara's points above the water while she treads (tools/waterline.py, worked
// out from her surface animations as the level is packed): the records that
// have them, each with its first word; then the words, bit k of word k >> 5
// for the record's vertex k.
struct MeshWaterline
{
    uint32_t count;
    struct { uint16_t record, first; } entries[1];  // count of them, then the words
};

// The save crystal's shine (tools/crystalart.py): its record, faces and
// vertices, its face textures' side, its crystals, its rings' width and height
// (each a ring of the rooms round a crystal), its face textures' VDP1 VRAM
// offset (their colour table 32 bytes before; each side * side 4-bit texels,
// one after another, drawn as quads v0 v1 v2 v2, no light), its rings' offset in
// the level's file, or with CRYSTAL_RINGS_IN_STORE from the section's start
// (each crystal's, width * height 4-bit texels, rows from the top, colours
// 0 .. 14); then each face's vertices (v0 v1 v2, pad), each
// vertex's normal (int8 x y z, pad; 127 long), and each crystal's
// CrystalPlace, in its ring's order.
#define CRYSTAL_RINGS_IN_STORE 0x80000000

struct CrystalArt
{
    uint16_t record;
    uint8_t faces, vertices;
    uint8_t side, crystals;
    uint8_t width, height;
    uint32_t vram;
    uint32_t rings;
};

struct CrystalPlace
{
    int32_t x, y, z;            // the item's, in the world
    uint16_t colours[16];       // its ring's colour table
};

// The frame's draw list: the draws in order (meshes', shadows', and sprites'
// and rectangles' faces, made, two vertices each), the items posed (frames,
// extras, light), each static's place, each shadow's floor, the calls whose
// thing may have a draw order hint, and Lara's muzzle flashes.
struct DrawList
{
    DrawScene* draws;
    uint32_t drawCount;
    PoseItem* items;
    PoseLight* lights;
    uint32_t itemCount;
    PoseStatic* statics;
    uint32_t staticCount;
    PoseShadow* shadows;
    uint32_t shadowCount;
    Face* faces;
    Vertex* vertices;
    uint32_t faceCount;
    HintedCall* hinted;
    uint32_t hintedCount;
    PoseFlash* flashes;
    uint32_t flashCount;
    PoseMesh* meshes;
    uint32_t meshCount;
};

}

#endif
