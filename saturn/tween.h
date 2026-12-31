// Even motion on a PAL Saturn (PAL_BLEND). The game takes 30 ticks a second there and shows 25 frames, so every fifth
// frame is two ticks from the last. Each is drawn between the last two ticks instead, all of them 1.2 ticks apart: the
// camera, the items' places and turns, their animations and Lara's joints. Nothing the game's logic reads changes.
#ifndef TWEEN_H
#define TWEEN_H

#ifdef PAL_BLEND
namespace render { struct ItemRecord; struct PoseItem; }

// A level's notes, in the low work RAM; none on a 60 Hz Saturn.
void tweenLevel();
// The updates' frame is drawn at fifths (0 .. 5) of the way from the tick before the last to the last.
void tweenSet(int32 fifths);
// The updates begin: the camera gets its own place back.
void tweenBegin();
// Before the last tick of a frame: the camera, Lara and the active items noted.
void tweenNote();
// The updates done: the camera put between its places, and the view with it.
void tweenView();
// An item's place and turn as it is recorded to draw, then its animation's frames as it is to be posed.
void tweenItem(render::ItemRecord &record);
void tweenPose(render::PoseItem &pose);
// Whether frames are drawn between ticks now.
extern bool gTweenOn;
#endif

#endif
