// A level's flat floor and ceiling on VDP2, under VDP1's frame (docs/vdp2-production.md):
// RBG0 in VRAM bank B, set A of its rotation parameters the floor, set B the ceiling, a
// window choosing by line. tools/planepack.py took those faces out of the level, and wrote
// the tiles and colours this loads.
//
// A level has a plane if the disc has its .PLC.
#ifndef PLANE_H
#define PLANE_H

#include <stdint.h>

// In VRAM: where the level's .PLC and .PLN go, loaded before planeLoaded.
void* planeCellsAt();
void* planeNamesAt();

// What was loaded (0 bytes of cells: no plane). Bank B must be the CPU's (planeOff).
void planeLoaded(uint32_t cellBytes, uint32_t nameBytes);

// Whether this level has a plane.
bool planeLevel();

// Whether the level keeps the union clip (renderer/frame.h frameUnionClip): planes.txt's clips union.
bool planeUnionClip();
#ifdef HUE_ROWS
bool planeHue();            // its colours beside the hue rows' in CRAM (render.cpp hueInit)
#endif

// The steps of 8 (of 255) colour offset A holds off the plane, its line colour screen giving them back as the fog
// leaves them; 0, the fog by line (atLines) or no plane.
int32_t planeLineSteps();

// Its floor's height; 0x7FFFFFFF, it has none. Its ceiling's likewise.
int32_t planeFloorY();
int32_t planeCeilingY();

// Its dips, a room's each (tools/pack_level.py take_masks): their faces past the plane show only through
// the mouth, a box in world units / 8 at the plane's height.
#define PLANE_DIPS      8
struct PlaneDip
{
    uint8_t room, ceiling;
    int16_t box[4];     // x0 z0 x1 z1
};
const PlaneDip* planeDips(int32_t &count);

// Where the level's item textures go in bank B, read by the CPU alone: its top, past the
// names, or between the cells and the table in B0, whichever holds them. Null: neither does.
uint8_t* planeItemsAt(uint32_t bytes);

// Room for bytes more there, beside the textures at items or in the other place. Null: none.
uint8_t* planeRingAt(const uint8_t* items, uint32_t bytes);

// Bank B RBG0's, from the coming vertical blank: for the level once its files are in. BGON
// stays the screen's (screen.cpp).
void planeReady();

// The far cut, in world units: the planes end there as the rooms do (renderer/frame.h frameFar). Before
// planeLoaded, which writes it to the table while bank B is the CPU's.
void planeFar(int32_t far);

// Bank B the CPU's again: for pictures, videos and the next level. Safe in a crash.
void planeOff();

// The frame's lines changed (224 or 240): the screen's centre.
void planeLines();

// The view of the frame being made: the camera's place, the matrix's rows as
// render.cpp view has them. As it has them, the x row narrowed by gFocalScale, the y row by gFocalScaleY.
// flipped: the level's flip map is on, which floods a floor that goes under.
void planeView(const int32_t camera[3], const int32_t view[12], bool flipped);

// The camera under water or not, for the views to come.
void planeWater(bool under);

// The list just made goes with the last view; and its plot is this one.
void planeListMade();
void planeListPlot(uint32_t plot);

#endif
