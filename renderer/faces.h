// Faces: straight to VDP1 commands, in one pass.
//
// Each face a CPU keeps (facing the camera, not wholly off the frame) has its
// command and gouraud table written at once into the CPU's CommandList, and is
// chained into its depth bucket: its command's link (VDP1's jump) is the
// command added to that bucket before it, the order the game's ordering table
// gives. No face record is kept, and nothing is read again. Once both CPUs are
// done, facesJoin links the buckets far to near (inside each by the faces'
// own depths, to a unit), and the list is ready for VDP1 as it stands.
//
// What a face's command takes from the level is made ready by the packer
// (tools/facepack.py): its corners as byte offsets into its mesh's vertices,
// and a material, the command's first three words.
#ifndef RENDER_FACES_H
#define RENDER_FACES_H

#include <stdint.h>

#include "hints.h"
#include "types.h"

namespace render {

// A command's first three words as a face's material makes them, and what may
// be done to them.
struct Material
{
    uint32_t w0;            // the control word (the command, a texture's flip, a jump to
                            // CMDLINK) << 16
    uint32_t w1;            // draw mode << 16 | colour or colour table
    uint32_t w2;            // character << 16 | its size
    uint32_t flags;         // MAT_*
};

#define MAT_SHADEABLE   1   // a shaded copy of its colour table may stand in for gouraud
#ifdef HUE_ROWS
#define MAT_HUE         2   // its colour table on the hue rows, the coarse ones (HueShading): an object of the walls' stone
#define MAT_HUE_WET     4   // ... and its colours themselves for under water: w1 and the flags' upper half
#endif
#define MAT_SHADOW      0   // the shadows' material

// Room faces' shades by texture (OPEN_ISSUES 398, render.cpp rebaseInit): each texture's
// shade 0 .. 31 as its own gouraud entry, made so that below the light that leaves its colour
// table as it is, its texels' mean brightness falls in a straight line to black at light 0
// (the PlayStation's multiply, on average). An entry is a gouraud colour (a grey), or
// SHADE_DEEP | the steps to take off when that is more than gouraud's 16: such a face draws
// on a copy of its colour table darkened k steps, gouraud doing the rest (rebaseDeep). A
// face's texture goes by its colour table: slot (table / 8 - base8) / 4, a texture's three
// tables (full res and two mip levels) side by side. slots 0 turns it off: every face then
// takes global, the level's shades as they were.
#define SHADE_DEEP          0x8000
#define SHADE_PLAIN         128     // CommandList.shadeGouraud's plain colours, after the objects' quarter levels
#define REBASE_SLOTS        864     // frame.h MAX_ROOM_TEXTURES x 3
#define REBASE_TEXTURES     288     // frame.h MAX_ROOM_TEXTURES
#ifdef FINE_LIGHT
#ifdef FINE_EIGHTHS
#define ROOM_SHADES         256     // a room corner's shade is in eighths of a level
#define SHADE_FINE          3
#else
#define ROOM_SHADES         128     // ... in quarters
#define SHADE_FINE          2
#endif
#define REBASE_CLASSES      192     // each level's tables in high work RAM, as many as it has
#else
#define ROOM_SHADES         32
#define SHADE_FINE          0
#define REBASE_CLASSES      192
#endif

struct ShadeRebase
{
    uint32_t base8;             // +0  the first room colour table / 8
    uint32_t slots;             // +4  slots in classOf; 0 off
    const uint16_t* classes;    // +8  the shades' tables, 32 entries each
    const uint8_t* classOf;     // +12 each slot's table
    uint16_t global[ROOM_SHADES];        // +16 the level's shades (CommandList.shadeGouraud)
};

extern ShadeRebase gShadeRebase asm("_gShadeRebase");            // facesmesh.s reads it
#ifndef FINE_LIGHT
extern uint16_t gRebaseClasses[REBASE_CLASSES][ROOM_SHADES];
#endif
#if defined(FINE_COMPACT) && !defined(FINE_EIGHTHS)
#error FINE_COMPACT needs FINE_EIGHTHS
#endif
#ifdef FINE_COMPACT
// The face stage's room shades: by class, a byte of steps off for each shade from 128 (light 15 and
// darker, in eighths); a brighter shade s takes (s >> 3) - 18, the same for every texture. Class 0 the
// level's (CommandList.shadeGouraud).
extern int8_t gRebaseCompact[REBASE_CLASSES][128];
void facesCompactInit(int32_t classes);
#endif
extern uint8_t gRebaseClassOf[REBASE_SLOTS];
// Each room texture's shades by its material, as facesroom.s reads them: its class's table when its
// colour table has a slot, else global. Set at level load (render.cpp rebaseInit).
extern const uint16_t* gRebaseShadeOf[REBASE_TEXTURES];
// The steps a face's table takes when its darkest corner is hi = 17 .. 31 steps down
// and its lightest more than 16 above that, by class; the gouraud brightens the lightest corner again.
#define REBASE_PICKS        15
extern uint8_t gRebasePicks[REBASE_CLASSES][REBASE_PICKS] asm("_gRebasePicks");

#ifdef HUE_ROWS
// Hue rows (tools/huerows.py, render.cpp hueInit): a level whose room colour tables hold palette
// numbers on rows of a hue each, brighter by a fixed ratio an entry, which VDP2 darkens again by one of
// 8 strengths (its colour calculation, sprite type 4's ratio bits: the bottom of gouraud's blue field).
// A face takes the strength its brightest corner's light needs (the weakest no darker than it), and
// each corner's red moves its texels along their rows by the rest of its light: a gouraud word
// (16 + strength) << 10 | 16 << 5 | red; strength 0, the whole colour, adds 8 to the blue field instead
// (priority bit 14 for 13: priority register 2, which VDP2 doesn't mix). No deep tables.
//
// Two ladders: the coarse one, 10% an entry, reaches black; the fine one, 5.5%, on a copy of the colour
// tables, takes every face whose darkest corner lies within gouraud's 16 fine steps of its strength:
// light changes across it in steps half as big. Above the neutral light a colour goes on up its row, past
// full brightness too, each channel cut at full as the PlayStation cuts it. byShade nullptr: the level isn't
// on hue rows. No shaded copies but for a face of about one light, which needs no gouraud then.
//
// byShade and byCode each point past a header of a word: the RGB copies' distance from the colour tables, in 8 bytes
// (command word 1's colour table moved on by it), for faces under water. Each pointer is a
// HueRow with its gouraud words by shade or code after it, the coarse ones, then the fine ones.
#define HUE_STRENGTHS   8
#define HUE_ROWS_EACH   (HUE_STRENGTHS + 1)     // row 0: strength 0 for a face with a corner past the neutral light
#define HUE_CODES       256         // near pieces' step codes: 4 x coarse entries below the brightest light's
#define HUE_HEADER      1           // words before byShade's and byCode's pointers
struct HueRow
{
    uint32_t delta;                 // +0 the fine tables' distance from the coarse, in 8 bytes
    uint32_t next;                  // +4 the row of the next strength, from this (0: the last)
    uint32_t fine;                  // +8 the fine words, from this
    uint8_t limit[4];               // +12 by HUE_REACH: the darkest corner's shade or code still fine
};
// Texels a corner's red would take below their row's first entry stay on it: too bright, or black on a row that ends
// there. So a room texture's colour table address on a hue level holds in its low 2 bits, 0 otherwise, how low the red may
// go on the fine words: HUE_LEAST_RED(reach) (tools/pack_hue.py picks it, huerows.py face_words goes by these rules too).
// A face whose darkest corner's is lower takes darker strengths until it isn't, its brightest corner moving the
// texels up instead, to HUE_FINE_RED at most; if that isn't enough, the coarse words, where it takes darker strengths while
// the darkest corner's red is HUE_DARK_RED or less and the brightest's stays within HUE_COARSE_RED.
#define HUE_REACH       3
#define HUE_LEAST_RED(reach)    (1 + 4 * (reach))   // of gouraud's 16 for none
#define HUE_FINE_RED    28
#define HUE_COARSE_RED  24
#define HUE_DARK_RED    8
#define HUE_FINE_FLAT   2       // fine corners at most this many entries apart draw their mean through a copy of the
                                // colour table (coarse: 1)
#define HUE_ROW_BYTES(n)    (sizeof(render::HueRow) + (n) * 2 * 2)
#define HUE_BYTES       (HUE_ROWS_EACH * (HUE_ROW_BYTES(HUE_CODES) + HUE_ROW_BYTES(ROOM_SHADES)) + \
                         (HUE_CODES + ROOM_SHADES + 2 * HUE_HEADER) * 4 + ROOM_SHADES)
extern const uint8_t gHueStrengths[HUE_STRENGTHS];  // each strength in 32nds of the colour kept
struct HueShading
{
    const HueRow* const* byShade;       // +0 by a face's brightest corner's shade: its strength's row
    const uint8_t* code;                // +4 each shade's step code, for near pieces (they share the
                                        //    light between corners in entries, as VDP1 does)
    const HueRow* const* byCode;        // +8 as byShade, by step code
    const uint16_t* greys;              // +12 the objects' entries as on other levels, for what isn't on the rows:
                                        //     CommandList.shadeGouraud has marks there
    const uint8_t* levels;              // +16 CommandList.shadeLevel, which is none there
};
extern HueShading gHue asm("_gHue");
#define HUE_MARK        0xC000          // | a shade: the entries of CommandList.shadeGouraud on a level on hue rows, which
                                        // take every object's face out of the loops to facesmesh.s .LhueFace
// The tables in 'memory' (HUE_BYTES), gHue on them, from codes: each room shade's step code, the
// level's (tools/huerows.py step_codes), rgb and fine: the copies' distances (0: none).
// memory nullptr: off.
void facesHueInit(uint8_t* memory, const uint8_t* codes, uint32_t rgb, uint32_t fine);

#endif
// A face whose corners' entries e (A B C D) take more than gouraud's 16 steps:
// its colour table (cmd[1]) through a darkened copy in cache, its gouraud table (grd)
// the rest (facesroom.s .LdeepStub).
extern "C" void rebaseDeep(uint32_t* cmd, uint32_t* grd, const uint32_t* e, ShadeCache* cache);
extern "C" void rebaseDeepSteps(uint32_t* cmd, uint32_t* grd, const int32_t* steps, ShadeCache* cache);

// A mesh's faces: its quads, then its triangles, as the game adds them. The
// last 'cards' of its quads are cards (tools/diet.py): a quad down the line on
// the screen from one end to the other, half wide either side of it at each
// end's depth, so that it always faces the camera. Its corners A B C D are
// its first end, its second, and copies of the second and the first (the
// mesh's vertices, transformed and lit with the rest), which facesMeshCards
// places across the line before the faces go; its texture runs along it
// from its first end.
//
// A segment joined to its parent (tools/diet.py join_rings) has corners on its
// parent's vertices, whose job lies back bytes before its own: its corners
// count from there, its own vertices from back on.
//
// Lara's hips, a door and a mine cart are two sets, one after the other, both with SET_GROUP in triangles: SET_MORE
// where another follows, and SET_MOVED where its faces go nearer or farther than they lie, by back, there how many
// bytes of the list's heads on from the set before (tools/bodyorder.py; tools/pack_level.py nudge_parts). facesMeshAsm
// draws them all; what else reads a set's faces (a hinted mesh's, a near cut one's, a block's: none of these) sees the
// first alone.
struct FaceSet
{
    uint16_t quads, triangles;
    uint16_t cards, back;
};

#define SET_GROUP   0x8000
#define SET_MOVED   0x4000
#define SET_MORE    0x2000
#define SET_TRIANGLES 0x7F      // how many
#define MESH_NUDGE  1

// In FaceSet.back: a see-through mesh whose near quads are left out (frame.cpp), which has nothing back.
#define FACE_NEAR_CUT   0x8000
#define FACE_NEAR_QUADS 96      // the most quads such a mesh has

// What a card takes above its half width, in FaceQuad.half: a facing card's
// length / 2, in model units, its first end placed that far from its second on
// the screen whichever way the line between them points at the camera.
#define CARD_HALF(half)     ((half) & 0xFF)
#define CARD_LENGTH(half)   ((half) >> 8)
#define QUAD_UPRIGHT        1       // a quad that is no card: its plane stands upright in its mesh
#define QUAD_SIDE(half)     (((half) >> 1) & 7)     // ... on this side of the mesh's bounds: 1 -x, 2 +x, 3 -z, 4 +z (0 none)
#define QUAD_LOW            16      // ... such a quad wholly in the lower half of the mesh's height
#define QUAD_DEPTH_SHIFT    5       // ... or, of a cutscene's actor's, how much farther than its middle it is sorted, a signed
                                    // byte (facesMeshExact; a triangle's in FaceTriangle.spare)
#define QUAD_END(half, corner)  (((half) >> (5 + 2 * (corner))) & 3)    // ... and whether a corner is on the side's upright
                                    // edge at the low (1) or high (2) end of the mesh's bounds along the side

struct FaceQuad
{
    uint16_t corners[4];    // byte offsets from the mesh's vertices (FaceSet.back)
    uint16_t material;
    uint16_t half;          // a card's half width, in model units (1 .. 255), and
                            // CARD_LENGTH; else QUAD_UPRIGHT or 0
};

// Drawn as the parallelogram v0, x, x + y - v0, y (x, y: v1, v2, or v2, v1
// with TRI_SWAP), v0 at corner A or (TRI_V0_AT_D) D; without
// TRI_PARALLELOGRAM, as a quad v0 v1 v2 v2.
struct FaceTriangle
{
    uint16_t corners[3];
    uint16_t flags;         // TRI_*
    uint16_t material;
    uint16_t spare;
};

#define TRI_PARALLELOGRAM   1
#define TRI_V0_AT_D         2
#define TRI_SWAP            4

inline const FaceQuad* faceQuads(const FaceSet* set)
{
    return (const FaceQuad*)(set + 1);
}

inline const FaceTriangle* faceTriangles(const FaceSet* set)
{
    return (const FaceTriangle*)(faceQuads(set) + set->quads);
}

// A CPU's commands as its faces add them.
struct CommandList
{
    uint32_t* cmd;          // +0  the next command's words
    uint32_t* end;          // +4  where its commands must stop
    uint32_t* grd;          // +8  the next command's gouraud table
    uint32_t link;          // +12 the next command as VDP1 links to it (VRAM address / 8)
    uint32_t grdLink;       // +16 the next command's last word: its gouraud table's VRAM address / 8 << 16
    uint16_t* heads;        // +20 each bucket's last command added (link), 0 for none
    uint16_t* tails;        // +24 ... and its first, whose link the join sets
    const Material* materials;      // +28
    const uint16_t* shadeGouraud;   // +32 shade to its entry: 128 for meshes and sprites, by quarter levels, which
                                    // may be SHADE_DEEP (gouraud colours or past them), then from SHADE_PLAIN 32
                                    // plain gouraud colours by whole levels
    ShadeCache* shade;      // +36 the CPU's shaded colour tables, or none
    const uint8_t* shadeLevel;      // +40 shade 0 .. 31 to its gouraud level, for water
    const Sprite* sprites;  // +44 the level's, for a sprite's face
    int32_t voidX0, voidY0, voidX1, voidY1; // +48 the box round this frame's fills so far, x0 > x1 none
    int32_t voidArea;       // +64 ... and their areas added up
#ifdef DEPTH_STUDY
    uintptr_t study;        // +68 a command at address a has its corners' depths at study + (a >> 1)
#endif
};

#ifdef DEPTH_STUDY
// For tools/depthstudy.py: beside each room or mesh face's command, its corners A B C D as the command has
// them, each the vertex's z, shade and clip flags (its second longword); 0 for a command that isn't such a
// face. Cleared once a list is sent, so as frameUpload begins it holds that list's alone.
extern uint32_t gDepthStudy[MAX_CMDS][4];
#endif

// A command's place, as VDP1 links to it.
inline uint32_t facesLink(int32_t slot)
{
    return (VRAM_FRAME_CMDS >> 3) + slot * (sizeof(Command) >> 3);
}

inline int32_t facesSlot(uint32_t link)
{
    return (link - (VRAM_FRAME_CMDS >> 3)) / (sizeof(Command) >> 3);
}

#ifdef STEPWISE
// Who made which commands (tools/stepwise.py): a mark is the next command's
// place as a room or a draw begins, list 0 the rooms', 1 the draws'. A list's
// marks end at gStepUploaded when frameUpload sends it.
#define STEP_MARKS  512
#define STEP_ROOM   0x01000000      // | the room
#define STEP_DRAW   0x02000000      // | its type << 16 | its mesh
#define STEP_FILL   0x03000000

struct StepMark
{
    const uint32_t* cmd;
    uint32_t who;
};

extern StepMark gStepMarks[2][STEP_MARKS];
extern uint32_t gStepHead[2], gStepUploaded[2];

inline void stepMark(int32_t list, const CommandList &l, uint32_t who)
{
    StepMark &m = gStepMarks[list][gStepHead[list]++ % STEP_MARKS];
    m.cmd = l.cmd;
    m.who = who;
}
#endif

// A list taking the commands from slot first of cmds (and its gouraud
// tables) up to slot end, with heads of OT_SIZE + 1 buckets, emptied, and
// tails of OT_SIZE.
void facesListInit(CommandList &list, Command* cmds, uint32_t (*grd)[2], int32_t first, int32_t end,
                   uint16_t* heads, uint16_t* tails, const Material* materials, const uint16_t* shadeGouraud,
                   const uint8_t* shadeLevel, ShadeCache* shade, const Sprite* sprites, int32_t lead);

// A list on to slots first .. end for a frame, its buckets as the last
// join left them: empty.
void facesListStart(CommandList &list, Command* cmds, uint32_t (*grd)[2], int32_t first, int32_t end);

// A mesh's faces, with its vertices; mode MESH_INSIDE: none of them is off
// the frame or past a plane, so no face is culled for that; MESH_WATER: under
// water, its shades fading to teal with distance; MESH_ON_TOP: its faces sorted
// MESH_ON_TOP_BUCKETS nearer than they lie (frame.cpp frameMesh), the compass's needle
// over its dial; MESH_GRID: a push block's, the sides in
// MESH_HIDDEN (a bit each, QUAD_SIDE's - 1; MESH_HIDDEN_TOP: its quads that don't stand upright; from
// MESH_HIDDEN_LOW a bit each side: its QUAD_LOW quads) not drawn. mode's high half: a run of its quads left out,
// its first << 8 | its count (a tree's plane most nearly edge on, frame.cpp frameMeshNearCut), 0 for none.
#define MESH_INSIDE     1
#define MESH_WATER      2
#define MESH_ON_TOP     4
#define MESH_ON_TOP_BUCKETS 1
#define MESH_GRID       8
#define MESH_HIDDEN_SHIFT   4
#define MESH_HIDDEN_TOP     16
#define MESH_HIDDEN_LOW     5
#define MESH_HIDDEN_BITS    9
// ... and from MESH_BEHIND_SHIFT three bits a side: 0, or the side is sorted behind a room face that hides it though
// its corners are as far or farther: BEHIND_FOOT the slope before a side whose foot is under it; BEHIND_CUT is no
// order: a level floor hides the lower half of the lowest quads that show, which are drawn cut there; else past its low or high end (BEHIND_HIGH) a wall,
// BEHIND_BELOW from the block's foot down, with BEHIND_ABOVE from its top up too.
#define MESH_BEHIND_SHIFT   (MESH_HIDDEN_SHIFT + MESH_HIDDEN_BITS)
// ... and above those a bit a side, MESH_OVER: its top is sorted behind the taller ledge along that side, the camera
// out over it.
#define MESH_OVER           (MESH_HIDDEN_BITS + 12)
#define MESH_BLOCK_BITS     (MESH_OVER + 4)
// ... or none of a block's: a thing of a kind sorted MESH_SORTED_BUCKETS nearer than the others (Lara, or the
// floor cuts off her boots; a floor that falls, as it lies in the floor) or farther (a slamming door, as the walls hide its sides).
#define MESH_SORTED_NEAR    (1u << 25)
#define MESH_SORTED_FAR     (1u << 26)
#define MESH_SORTED_BUCKETS 5
#define MESH_BEHIND         2u      // ... with MESH_SORTED_FAR: MESH_BEHIND_BUCKETS farther in its place.
                                    // With MESH_AS_ONE: Lara, a push block before her, so much farther unless her boots need more
#define MESH_BEHIND_BUCKETS 12
#define MESH_FLAT           1u      // ... with one of those: only its faces that don't stand upright
#define MESH_ON_FLOOR_SHIFT 8       // ... and with MESH_SORTED_NEAR: if not 0, so many buckets nearer in its place, 8 bits (Lara's shadow)
#define MESH_AS_ONE         8u      // ... that for all her parts by one number, the list's heads moved once for the run
                                    // of them (frame.cpp frameLead)
#define MESH_ON_PLACE       4u      // ... with MESH_SORTED_NEAR, Lara and her shadow: from MESH_ON_FLOOR_SHIFT up, 10 bits, the bucket of the
                                    // floor's face she stands on, as the rooms' list has it (saturn/render.cpp floorPlace). The shadow goes
                                    // right after it, and all of her as much nearer as her boots need to come after the shadow (frame.cpp frameLeadOf)
#define MESH_PLACE_BITS     0x3FF
#define MESH_EXACT          16u     // ... a cutscene's actor, whose faces are sorted among themselves exactly (facesMeshExact): in the
                                    // 8 bits its item, for the faces half of what its place to the side adds to OT_FAN (verticesFlagsOf)
#define BEHIND_FOOT         1
#define BEHIND_HIGH         1
#define BEHIND_BELOW        2
#define BEHIND_ABOVE        4       // with BEHIND_BELOW
#define BEHIND_CUT          4
#define BEHIND_WEB          5       // ... and behind a web hung close over the whole side
extern "C" void facesMeshAsm(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list);

// A mesh's cards' corners placed in its projected vertices: each corner its
// end moved across the line between the ends by the card's half width at
// that end's depth (half * divTable[z >> 4] / 4096 pixels), the end's depth
// and shade kept but for shade added to each (within 0 .. 127: the side of the
// segment the camera sees, verticesCardShade). Off the frame, the corners are
// flagged and clamped as the projection does a vertex (unless the mesh lies
// inside the frame: MESH_INSIDE, whose bound takes its cards in). A card with
// an end past a plane is left: its quad's corners carry the plane's flag.
// vertices: as the mesh's corners count from (FaceSet.back).
extern "C" void facesMeshCardsAsm(const FaceSet* set, Vertex* vertices, uint32_t mode, const uint16_t* divTable,
                                  int32_t shade);

// A face's command made but held out of its bucket (a draw order hint's):
// where it is, its first word (unlinked), its place, its bucket, the hint.
struct HeldCommand
{
    uint32_t* cmd;
    uint32_t w0, link;
    int32_t depth;
    const DepthHint* hint;
};

// A hinted mesh's faces (hints.h hintsOf), as facesMeshAsm makes them: each
// moved by the hints' buckets, or (the faces they name, in their order,
// while held has room) taken back out of its bucket and held, into held from
// count; count on past them. Then a held face into bucket depth.
void facesMeshHinted(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList &list,
                     const HintFaces &hints, HeldCommand* held, int32_t &count, int32_t room);
void facesLinkHeld(CommandList &list, const HeldCommand &held, int32_t depth);

#define NEAR_SPLIT      3072    // a room quad every corner of which is nearer is split (facesroom.s .LnearSplitFar's too)
#ifdef DEPTH_STUDY
bool facesUnlink(CommandList &list, uint32_t link, int32_t depth);
#endif
// A push block's faces: hidden, its draw's flags (saturn/blocks.cpp blockFaces: MESH_BLOCK_BITS bits).
void facesMeshBlock(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t hidden);
// ... or a thing's sorted nearer or farther than the others (MESH_SORTED_NEAR), by its draw's flags.
extern int32_t gFloorFarther;   // frame.cpp frameLeadOf
void facesMeshSorted(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList* list, uint32_t flags);

// The shadows' faces: an octagon's three quads.
const FaceSet* facesShadow();

// A room texture as facesroom.s draws it (facesRoomMaterials): from the
// cache, or without it. Room textures have no character but in the cache
// (pack_level.py), so without it a face is a polygon in the texture's mean
// colour, or left out for one with see-through texels.
struct RoomMaterial
{
    uint32_t w0;                // +0  from the cache: the control word (a distorted sprite, the
                                // texture's flip, a jump to CMDLINK) << 16
    uint32_t w1;                // +4  ... draw mode << 16 | colour table (a mip level's is + 4
                                // a level: the texture's tables lie side by side)
    int16_t key;                // +8  in the cache, -1 none
    uint16_t colour;            // +10 its mean
    uint8_t mips;               // +12 the mip levels it takes: 0 .. 2
    uint8_t skip;               // +13 see-through texels: left out without the cache; bit 1
                                // sparse (TEX_ATTR_SPARSE); bits 2 .. 7 the shade from which, at every
                                // corner, a face of it can't be seen, so black will do (63 none:
                                // render.cpp)
    uint16_t lines[2];          // +14 4 x its texels along a face's lines, as it is and turned
    uint16_t sizes[6];          // +18 CMDSIZE by variant: mip level * 2 + turned
    uint16_t quadrant;          // +30 a quadrant's characters / 8
    uint32_t frame;             // +32 the frame w2 is of
    uint32_t w2[6];             // +36 by variant, from the cache that frame: character << 16 |
                                // size; 0 not looked up yet
    uint32_t quads;             // +60 ... in quadrants
};

// The room texture cache as the frame finds it, and what room faces take
// from the level besides their own data.
// A room face seen edge on, over EDGE_LINES lines and under half a pixel of area for each, is left out in the levels
// that ask (frame.h FrameLevel.edges): VDP1 walks a row of pixels over and over for it, and what lies either side
// covers where it lies. So is a thin strip VDP1 walks dear: under 2 pixels thick, its lines times their length over
// 24 times its area; with EDGE_ON (odd) the thin strips are drawn, and with EDGE_SLIVERS as two triangles where that is
// fewer lines (facesroom.s .LsliverTwo). EDGE_NONE elsewhere: no face has so many lines, every face is drawn whole.
#define EDGE_LINES      8
#define EDGE_ON         9
#define EDGE_SLIVERS    11
#define EDGE_NONE       0x7FFFFFFF

struct RoomTextures
{
    const Texture* textures;
    const RoomMaterial* materials;  // by texture, for facesroom.s
    const uint16_t* palette;    // coloured faces' colours
    uint8_t (*keys)[DETAIL_MAX_KEYS];  // a texture's slot + 1 in its level's pool, by variant; 0 none
    DetailSlot* slots;          // each pool's in turn
    uint32_t frame;             // the frame's: a slot drawn is marked with it
    int32_t lod;                // 4 x the texels a pixel along a face's lines past which it
                                // takes the next mip level; 0, full res only
    int32_t edgeLines;          // EDGE_LINES, EDGE_ON or EDGE_SLIVERS in a level whose faces seen edge on are left out, else EDGE_NONE
    uint32_t pmod;              // textured faces' draw mode
    uint32_t pools[3];          // each level's pool in VDP1 VRAM: full res, half, quarter
    int32_t (*miss)(uint32_t key, uint32_t size, uint32_t variant);  // a texture the cache
                                // hasn't, into it: its slot, or -1 (detail.cpp detailSlotMiss)
};

// The room materials of textures 0 .. count - 1.
void facesRoomMaterials(const RoomTextures &textures, RoomMaterial* materials, int32_t count);

// What quads split near the camera project their new corners with; the lab's old
// path puts them in the vertices from top down to bottom.
struct RoomSplit
{
#ifdef RENDER_LAB
    Vertex* vertices;
    int32_t top, bottom;
#endif
    const uint16_t* divTable;
    const int16_t* divScaled;   // vertices.h gDivScaled
};

struct RoomRun;

// A face's bucket: the middle of its corners A and C by its distance from the camera, about: its depth and
// what the square of how far it lies to the side adds, 19.5 units a bucket.
#define OT_FAN      1680
#define OT_CENTRE   352     // twice the frame's middle: FRAME_WIDTH
#define OT_FAN_LIMIT    1360
#define OT_UNDER    13      // a wall under a floor's, farther: a quarter of a square, 254 units (facesroom.s has it too)
#define OT_LID      105     // ... the black lid over a hall open to the sky, in faces four squares wide: half of that
inline int32_t facesFan(const Vertex* a, const Vertex* c)
{
    // To the bit what facesroom.s BUCKET and facesmesh.s DEPTH work out in 16 bits, as a hint finds a face by it. A
    // long face close by can lie past the sum's reach, and the table's: by its depth alone.
    const int32_t x = int16_t(a->x + c->x - OT_CENTRE);
    const uint32_t z = uint16_t(a->z + c->z), bucket = z * uint16_t(OT_FAN + (uint32_t(x * x) >> 8)) >> 16;
    return bucket > OT_FAN_LIMIT ? z >> 5 : bucket;
}
// ... a mesh's face's: no farther to the side than the frame's edge (facesmesh.s .Lmirror). A door or Lara right beside
// the camera reaches so far past the edge that its distance would put it behind what stands past it.
inline int32_t facesFanMesh(const Vertex* a, const Vertex* c)
{
    int32_t x = a->x + c->x - OT_CENTRE;
    x = x < 0 ? -x : x;
    x = x > OT_CENTRE ? OT_CENTRE : x;
    const uint32_t z = uint16_t(a->z + c->z), bucket = z * uint16_t(OT_FAN + (uint32_t(x * x) >> 8)) >> 16;
    return bucket > OT_FAN_LIMIT ? z >> 5 : bucket;
}
// ... a point's, x on the frame, its depth in 16ths
inline int32_t facesFanPoint(int32_t x, int32_t depth)
{
    x = 2 * x - OT_CENTRE;
    return depth * (OT_FAN + (x * x >> 8)) >> 11;
}

// A solid box over a room's window (facesRoom, from a BoxSeen): its rectangle, and where a
// face's corners must lie to be behind it, in the coordinates of the room's points:
// lo < p < hi on each axis.
struct RoomBox
{
    int16_t x0, y0, x1, y1;
    int16_t lo[3], hi[3];
};

// A room's faces: its quads in their runs, then its triangles, as the game
// adds them (faces.s, rooms.cpp roomFaces), each straight to its command,
// through facesroom.s, the run made for the frame's rooms by
// facesRoomsBegin.
void facesRoomsBegin(RoomRun &run, RoomTextures &textures, RoomSplit &split, CommandList &list);

// The rooms' far plane, in world units (frame.h frameFar): a room face wholly
// past it is a fill behind everything, as one a plane cuts.
void facesFar(int32_t far);

void facesRoom(const FaceRoom &room, RoomRun &run);

// A floor on VDP2 and what lies under it. VDP1 paints in front of VDP2, so a face past the floor
// would paint over it where a polygon floor used to hide it. From above the floor, a room wholly
// under it shows only through the openings at the floor's height, a room past a doorway with its foot
// at that height only through the doorway, and a dip in it only through its mouth. facesFloorRoom and
// facesFloorDipRoom note those commands as they're made; facesUnderFloor, the buckets joined, finds the
// openings, doorways and mouths each was seen through on the frame, as the rows they cover in each of
// its columns, and keeps those commands to them: a face that misses them is left out, one partly in
// them is drawn clipped to those rows.
#define FACES_NO_FLOOR  0x7FFFFFFF

// Water's sparkle as a few flat shimmers. The level has no quads for it: a room's table (RoomGeometry.water)
// says where its water lies: int16 sheets, each int16 y, uint8 seen from above, uint8 runs, each a run of
// sectors in the room: uint8 z, x, count, shade. Each sector in view that's owed some by its size on the
// frame places them, stuck to the water, flat on the frame, at the sector's depth; the far ones a pixel or a
// line, the near a piece of art, in half tones as they come and go. A frame's count follows the water's
// area on the frame, whatever the sectors'.
#define SHIMMER_VRAM_BYTES  1024
// their art, the level file's (pack_level.py water_art), and colour tables go here in VDP1 VRAM; 0, lines alone
void facesShimmersInit(uint32_t vram, const uint8_t* art);
struct ShimmerSide
{
    int32_t o, e, f;        // o + e * x + f * z: how far past this side of the clip a sector's middle is
    int32_t past;           // ... past by more than this, the sector is out
};
// What shimmers.s reads: the frame's, then a sheet of a room's water's.
struct ShimmerSheet
{
    CommandList* list;          // +0
    uint32_t* stop;             // +4   the list's commands stop here
    const uint16_t* divTable;   // +8
    const int32_t* depth;       // +12
    const uint8_t* bag;         // +16
    const void* pieces;         // +20
    const void* views;          // +24
    const uint8_t* seen;        // +28  by room: the frame's low byte if it's in this frame's walk
    uint32_t frame;             // +32
    int32_t spriteDd;           // +36
    int32_t limit;              // +40
    int32_t runs;               // +44  how many, of the generation being drawn
    void* lives;                // +48  the next shimmer born goes here
    void* livesEnd;             // +52
    uint32_t turn;              // +56
    const void* view;           // +60
    int32_t owed;               // +64
    int32_t oneZ;               // +68  past this a sector doesn't owe as many as this slot
    int32_t wx, wz;             // +72  its first sector's middle in the world, 8 to a unit
    int32_t x0, x1, y0, y1;     // +80  the room's clip, on the frame
    int32_t oz, ez, fz;         // +96  a sector's middle's z: o + e * x + f * z, 256 to a view unit
    int32_t nearZ;              // +108 its z below this, out
    int32_t reachZ;             // +112
    int32_t unused116, unused120;
    int32_t lineShift;          // +124 a line is half as long, this generation
    ShimmerSide right, left, bottom, top;   // +128
};
extern "C" int32_t facesShimmersBornAsm(ShimmerSheet* sheet, const uint8_t* sectors, int32_t count, int32_t first);
extern "C" int32_t facesShimmersDrawAsm(ShimmerSheet* sheet, const void* lives, const uint8_t* runs, const uint32_t* w1);
// Before either CPU comes to them; then, each CPU as its faces are done: this frame's new shimmers, and all that
// are alive into its list, a generation at a time, what the other hasn't taken. The master's draw after the rooms'
// faces in a bucket as the slave's do. None are born in a room fading (fades, by room: rooms.h roomsFadesOf), so
// its water goes still as it darkens. Returns the commands this CPU made.
void facesShimmersReset();
int32_t facesShimmersFrame(const FaceRoom* rooms, uint32_t count, const RoomLevel* level, const RoomGeometry* geometry,
                           const uint8_t* fades, CommandList &list, uint32_t frame);
void facesFloorSet(int32_t y);          // the level's floor, or FACES_NO_FLOOR
// Its dips' mouths (saturn/plane.h PlaneDip), the ceiling's height or FACES_NO_FLOOR.
struct FloorDip
{
    uint8_t room, ceiling;
    int16_t box[4];     // world x0 z0 x1 z1 / 8
};
void facesFloorDips(const FloorDip* dips, int32_t count, int32_t ceilingY);
void facesFloorBegin(const UnderOnly* under);    // rooms.h roomsUnderOnly's
void facesFloorRoom(const FaceRoom &room, const Command* cmds, int32_t first, int32_t end);
// A room's dip's commands, first to end: kept to its mouth, and the masks round it drawn there.
void facesFloorDipRoom(const FaceRoom &room, const Command* cmds, int32_t first, int32_t end);
// A dip's commands (and a room's under the floor, facesFloorRoom); then, if there were any this frame, the masks': they're drawn as colour 0 inside the box
// round the dips' (facesUnderFloor, when the buckets are joined).
void facesFloorDip(const Command* cmds, int32_t first, int32_t end);
bool facesFloorDipDrawn();
// A room's masks, its count of them from masks on, into the list as flat polygons where they fall in the dips'
// box this frame (none outside it, never split); then their commands, first to end, noted for masksDraw.
void facesFloorMasksFlat(const FaceRoom &room, const RoomQuad* masks, int32_t count, CommandList &list);
void facesFloorMasks(int32_t first, int32_t end);
// unionClip: the list's own user clip (frame.cpp frameUnionClip), x0 y0 x1 y1, set again after each of these; null, none.
void facesUnderFloor(const FaceRoom* rooms, uint32_t count, const RoomLevel* level, CommandList &list, Command* cmds,
                     const int32_t* unionClip);

// A face's shading in facesroom.s.
#ifdef HUE_ROWS
enum RoomShading { SHADING_HUE = -2, SHADING_WATER, SHADING_NEAR, SHADING_FAR, SHADING_PLAIN };
#else
enum RoomShading { SHADING_WATER = -1, SHADING_NEAR, SHADING_FAR, SHADING_PLAIN };
#endif

// A variant of a room texture in the cache (a mip level, turned or not) as
// facesroom.s draws it.
struct RoomVariant
{
    const uint8_t* keys;        // +0  the cache's slot + 1 by key
    uint32_t* frames;           // +4  its pool's first slot's frame (DetailSlot.frame)
    uint16_t pool;              // +8  the pool's place in VDP1 VRAM / 8
    uint16_t step;              // +10 a slot's size / 8
    uint8_t size;               // +12 the variant's CMDSIZE's offset in a RoomMaterial
    uint8_t turned;             // +13 drawn A D C B, the texture transposed
    int8_t shading;             // +14 RoomShading
    uint8_t variant;            // +15 the cache's (DetailVariant), for its miss
};

// What facesroom.s takes for a room, from the cache and the list
// (facesRoomsBegin) and the room (facesRoom), at GBR as its faces go.
struct RoomRun
{
    const Vertex* vertices;     // +0  the room's
    const RoomMaterial* materials;  // +4
    uint32_t frame;             // +8  RoomTextures'
    int32_t lod;                // +12 ...
    int32_t parity;             // +16 the run's quads', as facesRoomC's
    uint32_t* end;              // +20 the list's
    uint16_t* heads;            // +24 ...
    uint16_t* tails;            // +28
    const uint16_t* shadeGouraud;   // +32
    ShadeCache* shade;          // +36
    const uint8_t* shadeLevel;  // +40
    CommandList* list;          // +44 its cursors, kept in registers but for calls
    int32_t (*miss)(uint32_t key, uint32_t size, uint32_t variant);  // +48 RoomTextures'
    void (*careful)(RoomRun* run, const RoomQuad* quad);    // +52 a quad a plane cuts, or near
                                // the camera: split, filled or whole, in C
    int32_t plain;              // +56 the shading of faces drawn without the cache
    const RoomVariant* variants;    // +60 by mip level * 2 + turned: dry's or wet's
    const FaceRoom* room;       // +64 for careful
    RoomTextures* textures;     // +68
    RoomSplit* split;           // +72
    RoomVariant dry[6], wet[6]; // the variants in a room out of water and in it
    int32_t farBucket;          // +268 a corner at the far plane's (facesFar)
    void (*carefulTri)(RoomRun* run, const RoomQuad* triangle); // +272 a triangle the same, or
                                // none: filled where a plane cuts it, else on as it is
    RoomVariant quads;          // +276 the cache's quadrants, for faces split near the camera
    uint32_t pieceW0, pieceW1;  // +292 the face being split's command words
    const RoomMaterial* pieceMaterial;  // +300 ... its material
    const int8_t* wibble;       // +304 the room's ripple offsets (32), or none
    int32_t phase;              // +308 ... their phase
    int32_t window[4];          // +312 the room's portal window: x0 y0 x1 y1
    int32_t (*tiles)(RoomRun* run, uint32_t key, uint32_t size, uint32_t variant);  // +328 the texture's
                                // tiles' (DETAIL_TILES) or turned quadrants' (DETAIL_QUADS_TURNED) character / 8,
                                // 0 when the cache can't have them
    void (*near)();             // +332 facesRoomNear; the lab has none
    int32_t voidWay;            // +336 gFacesVoidWay, for the run
    int32_t boxNear;            // +340 a face with corner A nearer isn't behind any of the room's boxes
    int32_t boxCount;           // +344 those over the room's window
    const RoomBox* boxes;       // +348 ... roomBoxes
    const RoomVertex* points;   // +352 the room's
    uint32_t fullOut;           // +356 the frame the full-res pool last had no room
    const uint16_t* const* shadeOf;     // +360 gRebaseShadeOf
    int32_t edgeLines;          // +364 RoomTextures'
#ifdef HUE_ROWS
    const HueShading* hue;      // +368 &gHue on a level on hue rows, else none
    int32_t water;              // +372 below 0 under water
#endif
    int16_t centre;             // +368 (hue rows: +376) -OT_CENTRE: facesFan's
    int16_t fan;                // +370 (hue rows: +378) OT_FAN
    int16_t fanLimit;           // +372 (hue rows: +380) OT_FAN_LIMIT
    int16_t fanPad;
#ifdef FINE_COMPACT
    const int8_t* compact;      // +376 gRebaseCompact: by class, the steps off for shades 128 .. 255
    const uint16_t* conv;       // +380 a gouraud entry by steps off (-18 .. 47), at 0
#endif
#ifdef DEPTH_STUDY
    uintptr_t study;            // +376 the list's (+384 with FINE_COMPACT)
#endif
    const BoxSeen* seen;        // the frame's solid boxes (rooms.h roomsBoxes), for facesRoom
    int32_t seenCount;
    RoomBox roomBoxes[BOXES_SEEN];
};

// What room faces and the walk do where a plane cuts a face away, to keep old
// pixels from showing: each paints its own rectangle of colour 0 behind everything;
// or adds to the list's box, for one rectangle round them all, painted first; or, on a
// frame buffer already clear, nothing. Set between frames. Meshes' stay their own unless
// the buffer is clear: they're few.
enum FaceVoidWay { FACE_VOIDS_DRAWN, FACE_VOIDS_BOXED, FACE_VOIDS_NONE };
extern "C" volatile int32_t gFacesVoidWay;

extern "C" void facesRoomAsm(const FaceRoom* room, RoomRun* run);
extern "C" void facesRoomNear();    // facesroom.s's, as it calls it

// One face as the game made it whole (a sprite's, a rectangle's or line's,
// a fill's, a void's: render.cpp faceCommand), its corners in half, into
// bucket depth (facesother.s).
extern "C" void facesOtherAsm(const Face* face, const Vertex* half, int32_t depth, CommandList* list);
// ... its depth in 16ths, turned into its bucket by where it lies on the frame. Out of the draws' loop, whose code
// has to stay as small as it is to fit the cache.
void facesOtherFan(const Face* face, const Vertex* half, int32_t depth, CommandList* list);

// The rooms' list's buckets and the meshes' joined far to near (facesjoin.s), a range of
// their buckets' pairs (nearest << 16 | farthest) from the link field field
// on: the link field the next chain goes into. Inside a bucket the rooms' go before the meshes', each list's as made,
// the last made on top. linkBase: where the link field of the command VDP1 would link to as 0 lies.
#define JOIN_PAIRS  ((OT_BUCKETS + 1) / 2)
static_assert(JOIN_PAIRS % 4 == 0 && OT_LEAD == 22 && OT_MESH_LEAD == 14, "facesjoin.s: two pairs at a time in each half, and its leads");
// ... or, in a cutscene (FrameLevel.meshesByDepth), the meshes' faces of a bucket by their places in it, the low bits of
// their commands' last words (facesMeshExact).
extern "C" uint16_t* facesJoinPairsByDepth(CommandList* rooms, CommandList* meshes, uint8_t* linkBase, uint16_t* field,
                                           uint32_t pairs);
extern "C" uint16_t* facesJoinPairs(CommandList* rooms, CommandList* meshes, uint8_t* linkBase, uint16_t* field,
                                    uint32_t pairs);

inline uint8_t* facesLinkBase(Command* cmds)
{
    return (uint8_t*)(uintptr_t(cmds) - (VRAM_FRAME_CMDS >> 3) * 8 + 2);
}

inline uint16_t* facesLinkField(Command* cmds, int32_t slot)
{
    return (uint16_t*)(facesLinkBase(cmds) + facesLink(slot) * 8);
}

// Every bucket, from the command in slot first to the one in slot end.
inline void facesJoinRoomsMeshes(CommandList &rooms, CommandList &meshes, Command* cmds, int32_t first, int32_t end)
{
    uint16_t* last = facesJoinPairs(&rooms, &meshes, facesLinkBase(cmds), facesLinkField(cmds, first), JOIN_PAIRS - 1);
    *last = facesLink(end);
}

}

#endif
