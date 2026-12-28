// The game's side of the renderer (renderer/): what draw.h, the inventory and
// the HUD call (common.h's render* and set* functions) becomes the frame's
// call records, which flush hands to the renderer with the view; the level's
// data become its tables at load.
#ifndef RENDER_H
#define RENDER_H

#include "common.h"

// The rooms the camera sees, walked by the renderer (render::roomsSeen,
// exactly room.h getVisibleRooms): NULL-ended, the camera's room last, each
// with its window in clip. The rooms' faces go to the frame with them.
Room** renderWalk(Room* cameraRoom);

// Work for the slave in this frame's render, begun as render/frame.h
// frameNextWork has it (main.cpp's next frame), or nullptr. In it, the next
// frame's walk from the camera as it stands, which renderWalk then takes if
// that frame's view is the same.
void renderNextWork(void (*work)());
void renderNextWait();
// Whether the 30 Hz tick should start a vertical blank later from now. A master waiting on VDP1 frame after frame, or
// the last list still drawing as the tick comes (the master then sends the next as VDP1 ends, mid-frame, hardly
// waiting), means lists are plotted out of step with the ticks.
// That stays till a frame comes a field later, which shows; in step, VDP1's done before the master has anything to
// wait for. So only when the waits leave a frame no time to spare.
bool renderTickSlip();
void renderTickCame();      // as the tick comes: notes whether VDP1 is still drawing the last list
void renderWalkAhead(Room* cameraRoom);
void renderWalkAheadSeen(Room* cameraRoom);   // from the room the eye is in, when that isn't the camera's
// The frame's lines (224 or 240, the Graphics item's Resolution) from the next frame, between frames: the
// renderer's code, VDP1's clips, VDP2's mode, the plane, the pads' read.
void renderLines(int32 lines);

// An item's model, posed and lit as drawModel would (the renderer tests its
// sphere), or as the inventory's drawNodesLerp under the matrix on top of the
// stack, lit by its intensity; its shadow, on the floor given (drawn if its
// model is); a room's static mesh (its room, its index there), with its
// room's origin from the camera.
void renderModel(const ItemObj* item);
void renderModelUnder(const ItemObj* item);
void renderShadowCall(const ItemObj* item, int32 floor, int32 size);
void renderStatic(const RoomMesh* mesh, int32 rx, int32 ry, int32 rz, int32 room, int32 index);
void renderObjectsRoom(int32 room);     // the room whose objects are drawn (-1 none): its sprites fade with it

// Memory to borrow while nothing is drawn: the frame's command buffer, at
// least size bytes. The list pending in it is dropped.
void* renderScratch(uint32 size);
#define RENDER_BORROW_BYTES (24 * 1024)
void* renderBorrow();   // that much of the rooms' vertices, between frames

// The renderer's buffers given up (a video takes them, saturn.ld's
// .levelbss): the slave's rooms ahead stopped, the DSP done with them, the
// list pending dropped.
void renderStop();

// After flipMap, at levelCommit: the rooms swapped with their alternates.
void renderRoomsFlipped();
#if defined(HW_LOG) || defined(TICK_REPLAY)
void renderStreamStats(uint32 out[6]);  // renderer/roomstream.h's StreamStats, in its order
#endif

// In animTexturesShift, at levelCommit: the animated ranges' textures shifted
// one along.
void renderTexturesShifted();


// A level's draw distance, in world units, with the lighting it loads with.
int32 renderDrawFar(LevelID level);
#ifdef HUE_ROWS
uint32 renderHueLoaded(uint32 texSize);     // the level's hue rows, a block at its textures' end, read and cut off
int32 renderHueFar(LevelID level);          // ... of a level on hue rows, once renderHueLoaded has said so
#define levelDrawFar    renderHueFar
#else
#define levelDrawFar    renderDrawFar
#endif

#if defined(HW_LOG) || defined(PERF_SOAK)
// Testing: the level's draw distance or retail's, from the next frame's top.
void renderDrawFarStep();
bool renderFogLineOn();
void renderFogLineSet(bool on);
#endif
#ifdef HW_LOG
// The debug page's stamps (renderer/rooms.h roomsHideWith, roomsListCopy, frame.h
// framePaintRoom).
typedef void (*RenderHide)(const int32_t camera[3], const int32_t view[12], uint32_t cameraRoom, uint8_t* hidden);
void renderHideWith(RenderHide hide);
bool renderRoomFilled(int32 room);      // the walk paints its window black: nothing in it to draw (ROOM_EMPTY)
int32 renderListCopy(uint16_t* out, int32 max);
void renderPaintRoom(int32 room);
// What nothing draws in the scene shows green, not the frames before: VDP1 pays for a
// polygon over the frame.
void renderHolesShown(bool shown);
#endif

#endif
