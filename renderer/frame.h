// The frame: the renderer's stages on both CPUs and the DSP at once, into
// the command list VDP1 draws.
//
// The slave walks the rooms and starts the DSP on them while the master
// makes the draw list and its meshes' jobs; the master plans the frame (the
// items the slave poses, the rooms' chunks of vertices the master projects)
// and claims its chunks; then the slave poses its items and takes the rooms
// in order, each projected as soon as the DSP has turned it and its faces
// added to the rooms' list, while the master poses its own items, feeds the
// meshes to the DSP and takes the draws in order, each mesh projected once
// the DSP has made it and its faces added to the draws' list. Both done,
// each joins half the lists' buckets, far to near. Room faces stay on the
// slave: they share the room texture cache and the materials' memo, and keep
// the game's order in the rooms' list.
#ifndef RENDER_FRAME_H
#define RENDER_FRAME_H

#include <stdint.h>

#include "draws.h"
#include "faces.h"
#include "hints.h"
#include "textures.h"
#include "types.h"

namespace render {

// The command list: the clear in slot 0, the rooms' commands from slot 1 to
// gMeshFirst, the draws' from there to the end's slot; their gouraud tables
// beside.
extern Command gFrameCmds[MAX_CMDS];
extern uint32_t gFrameGrd[MAX_CMDS][2];
extern int32_t gFrameEnd;
extern int32_t gMeshFirst;
extern CommandList gRoomList, gMeshList;

// A room's commands drawn flat and bright from the next list on, to see what it
// adds to the picture (-1 none): HW_LOG builds.
void framePaintRoom(int32_t room);

// This frame's fills, as faces.h FaceVoidWay has them: the box round them, x0 > x1
// none, and their areas added up. With all its faces done.
struct FrameVoids
{
    int32_t x0, y0, x1, y1, area;
};
FrameVoids frameVoids();

// The colour rooms' fills are drawn in, to see them: 0, transparent, as played.
void frameFillColour(uint16_t colour);

// Whether what lies past the camera's room is drawn clipped to the windows it's seen through (VDP1's user clip):
// a level with a floor on VDP2 only where planes.txt says (saturn/plane.h planeUnionClip).
void frameUnionClip(bool on);

// The frame's rooms (the walk's jobs), the room texture cache as their faces
// take it, the room textures' materials, the uploads the faces queued, where
// quads split near the camera put their corners, the room faces' run.
#define MAX_FRAME_ROOMS     64      // with vertices, a frame
#define MAX_ROOM_TEXTURES   288     // a level's (GYM has 279)
extern FaceRoom* gFrameRooms;
extern uint32_t gFrameRoomCount;
extern RoomTextures gRoomTextures;
extern RoomMaterial gRoomMaterials[MAX_ROOM_TEXTURES];
extern TextureQueue gFrameTextures;
extern RoomSplit gSplit;
extern RoomRun gRoomRun;

// The level's for the faces: the meshes' faces (an offset table, then each
// mesh's FaceSet), the materials, the textures, palette and sprites, the
// shades' gouraud colours (faces.h CommandList.shadeGouraud) and levels (0 .. 31), the CPUs' caches of shaded
// colour tables (the master's, the slave's), the room texture cache's look
// and pools, the room textures' count, the list's first command, the
// vertices the walk places the rooms' in (split corners from the top down),
// whether a bucket's mesh faces are drawn by their depths to a unit (a
// cutscene's level, its actors close and in each other's arms) or the last
// made first, and whether its items are drawn wherever they stand, not tested
// by the portals the walk saw their rooms by (rooms.h roomsItemSeen): a
// cutscene's, whose actors keep the rooms they start in as they walk.
struct FrameLevel
{
    const uint8_t* faceSets;
    const Material* materials;
    const Texture* textures;
    const uint16_t* palette;
    const Sprite* sprites;
    const uint16_t* shadeGouraud;
    const uint8_t* shadeLevel;
    ShadeCache* shade[2];
    uint32_t pmod;              // textured faces' draw mode
    int32_t lod;                // RoomTextures.lod
    uint32_t edges;             // its room faces seen edge on are left out: 0 none, 1 those alone, and slivers drawn as two triangles (faces.h EDGE_SLIVERS), 2 thin strips too (EDGE_LINES)
    uint32_t pools[3];
    uint32_t frame;             // the cache's frame now
    uint32_t roomTextures;
    Command clear;
    Vertex* vertices;
    uint32_t meshesByDepth;     // a cutscene: the meshes' faces of a bucket in the order of their depths
    uint32_t itemsAnywhere;
};
void frameInit(const FrameLevel &level);
void frameClearLines(int32_t lines);       // the level's clear to the frame's lines, which changed

// The level's animated ranges of room textures shifted one along (ranges:
// their count, then each one's length - 1 and its textures, as the level
// holds them): their materials with them.
void frameTexturesShifted(const uint16_t* ranges);

// The lists emptied (their buckets too) on the slots the split last gave.
void frameLists();

// The slots split between the lists for the frame's rooms and draws (the
// draws make a command a face at most: their meshes' and shadows' faces,
// their copies, the fills; the rooms about one a face, some split): when
// both fit, the draws' list as long as their commands at most, the rooms'
// the rest; else each as long as its share. Then the lists on to their
// slots, their buckets empty since the join before, the split corners free.
void frameSplit(const DrawScene* draws, uint32_t count, int32_t fills);
void frameListsStart(bool rooms = true);   // rooms: the rooms' list too

// The frame's stages for a timeline (platform.h stageBegin): the master's,
// then the slave's.
enum FrameStage
{
    STAGE_DRAW_LIST,    // the calls into the draw list
    STAGE_WALK_WAIT,    // waiting for the slave to lay out the rooms' jobs
    STAGE_PLAN,         // the lists split, the hints begun, the frame planned
    STAGE_POSE,         // the master's items lit and posed, the statics placed
    STAGE_FEED,         // the meshes fed to the DSP
    STAGE_POSE_WAIT,    // waiting for the items the slave poses
    STAGE_CHUNKS,       // the master's chunks of the rooms' vertices
    STAGE_DRAWS,        // the draws' vertices and faces
    STAGE_SLAVE_WAIT,   // waiting for the slave's rooms, then its half of the join
    STAGE_JOIN,         // the far half of the buckets joined
    STAGE_SHIMMERS,     // its share of the water's shimmers
    STAGE_JOBS,         // the slave: the rooms' jobs laid out, the DSP started on them
    STAGE_PLAN_WAIT,    // waiting for the master's plan
    STAGE_SLAVE_POSE,   // its items lit and posed
    STAGE_ROOMS,        // its rooms' vertices and faces
    STAGE_DRAWS_WAIT,   // waiting for the master's draws
    STAGE_SLAVE_JOIN,   // the near half of the buckets joined
    STAGE_SLAVE_SHIMMERS,   // its share of the water's shimmers
    STAGE_AHEAD,        // the next frame's rooms projected while the master ends this one
    STAGE_SLAVE_HELP,   // its share of the draws' projection (vertices.h verticesHelp)
    STAGE_COUNT
};

// The frame's times, SH-2 cycles: start to end, each CPU's work and waits,
// the DSP's runs (start to end each: rooms, then meshes), and how late the
// master's draws ended after the slave's rooms (< 0: before), which the next
// frame's plan takes half of (bias).
struct FrameTimes
{
    uint32_t wall, masterWork, masterWait, slaveWork, slaveWait, dsp;
    int32_t late;
};

// A frame of the game's: its calls (their models' items), the draws' first
// vertex (base: the lab's checks place them after the walk's fills, as the
// game does), whether the rooms are walked already (roomsSeen: the game
// walks them on the master to know whose objects to draw), else the slave
// walks them; the matrices models are drawn under (CallRecord's) and their
// lights as the game gave them (pose.h poseMatrices), or none;
// whether the frame draws the inventory: then the master's faces take no
// shaded copies of colour tables (the item textures' go up after the frame
// is built); whether frameRoomsStart has the slave on the rooms already.
struct FrameCalls
{
    const CallRecord* calls;
    uint32_t count;
    ItemRecord* items;
    int32_t base;
    bool walked;
    const int32_t (*matrices)[12];
    const struct PoseLit* matrixLights;
    bool inventory;
    bool started = false;
};
FrameTimes frameRun(const FrameCalls &calls, int32_t bias);

// The game's frame begins on its rooms as soon as the master has walked them
// (render.cpp renderWalk), before the draws are known: the slave lays out
// the rooms' jobs, starts the DSP on them and projects them, and adds their
// faces once the last list has left the command buffer (listFree, else
// frameListFree when it does). The rooms' commands take the slots below the
// draws' share of the frames before, a quarter more; the slave poses no
// items. frameRun goes on from there (FrameCalls.started).
void frameRoomsStart(bool listFree);
void frameListFree();

// The game's next frame begun in this one (saturn/main.cpp): work the slave
// runs once the master's draw list is made (what the frame draws of the game
// is recorded by then), in the middle of its rooms, at the first one the
// master has chunks of (which the master projects meanwhile), else after
// them. If the work walked the next frame's rooms (rooms.h roomsSeen, not
// taken, then frameNextWalked), the slave lays them out and starts the DSP on
// them as soon as this frame's rooms are done and its hints placed, a run
// that then overlaps this frame's end; frameNextDrop waits it out when the
// next frame walks its own rooms or has none. With work, the slave joins the
// near half of the buckets if the work came in its rooms (else the master
// joins both), and the master leaves the frame without waiting for the
// slave. nullptr: none. Set before the frame's rooms start.
void frameNextWork(void (*work)());
void frameNextWalked();
void frameNextDrop();
// At the frame's top: the slave done with the frame before, all but projecting this one's rooms ahead.
void frameNextWait();

// A frame of draws given (the rooms set, the draws posed, the plan made: the
// lab's scenes): the copies' faces and their vertices, the draws whose
// faces hints move.
struct FrameDraws
{
    const DrawScene* draws;
    uint32_t count;
    const Face* copies;
    const Vertex* copyVertices;
    const HintedDraw* hinted;
    int32_t hintedCount;
};
FrameTimes frameDraws(const FrameDraws &draws, int32_t bias);

// The plan for a frame (vertices.h verticesPlan), with the items' pose
// shared (posed): the heaviest first, each that leaves the master's
// predicted work no less than the slave's.
void framePlan(int32_t bias, bool posed, bool started = false);

// A texture the room faces miss, into the cache, its upload queued.
int32_t frameTextureMiss(uint32_t key, uint32_t texSize, uint32_t variant);

// The draw order hints of a frame: the faces held out of their buckets
// (facesMeshHinted) until the rooms' are projected (wait: waited for, the
// cycles added to waited; else as they stand); the draws whose faces hints
// move, from; mesh draw i's faces, hinted or not (run: a tree's plane left out, DrawScene.bucket, or 0).
#define MAX_HELD    32
void frameHintsBegin();
void frameHintsPlace(bool wait, uint32_t &waited);
void frameHinted(const HintedDraw* hinted, int32_t count);
void frameMesh(uint32_t i, const FaceSet* set, const Vertex* vertices, uint32_t mode, uint32_t run);

// Mesh draw i's faces if hints move them (else false: the caller adds them).
bool frameMeshHinted(uint32_t i, const FaceSet* set, const Vertex* vertices, uint32_t mode);

// The list's ends: the clear in slot 0, the end after the draws' last.
void frameEnds(bool scene = true);  // scene: a frame of the scene's, whose draws the next one plans by

// The draw distance for the rooms and the items, in world units: the game's
// is 20 sectors (VIEW_DIST). The fog stays the game's; the meshes keep their
// far plane.
void frameFar(int32_t far);

// The list and the textures its faces queued into VDP1 VRAM where the game
// keeps its own, by the SCU's DMA: the textures, the clear and the rooms'
// commands, then the draws' and the end, and their gouraud tables. The
// list's bytes.
uint32_t frameUpload();

}

#endif
