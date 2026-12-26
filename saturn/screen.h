// Full-screen pictures from the original disc (BINDATA/*.BIN: the title and
// the loading screens) on VDP2's NBG0, behind the VDP1 frame.
#ifndef SCREEN_H
#define SCREEN_H

#include <stdint.h>

void screenInit();

// VDP2's NBG0 set back to the 15-bit bitmap the pictures use (after a video's modes, for a crash screen).
void screenVdp2();

// After fmvplay.cpp's video, which sets VDP2 up its own way and has the vertical blank's hook: its last
// picture faded to black, VDP2 set back, a blank picture up.
void screenAfterVideo();

// This level has a plane (plane.h): it shows under the frames, and the picture when
// there's one, from the next frame; VDP2's offsets are its and the picture's, and
// the frames fade by what screenFramesFade gives render.cpp.
void screenPlaneLevel(bool on);
int32_t screenFramesFade();

// The plane's fog from the next pixel drawn: its red and its green and blue darker by that many
// steps of 8 (of 255) than the picture's fade. From the fog's interrupt (system.cpp atLines), when its DMA
// couldn't.
#ifdef HUE_ROWS
struct LineFog;
void screenPlaneFog(const LineFog &fog);

// The fog's DMA (system.cpp fogTaken) has written those steps.
void screenFogShown(const LineFog &fog);

// What the fog's DMA writes at colour offset A's red on, four halfwords: A's red, green, blue and B's red,
// for that change's steps, or (nullptr) the registers as they stand. Interrupts masked.
#define FOG_WORDS   8
void screenFogWords(const LineFog* change, volatile uint16_t out[FOG_WORDS]);
#else
void screenPlaneFog(uint32_t red, uint32_t greenBlue);

// The fog's DMA (system.cpp fogTaken) has written those steps.
void screenFogShown(uint32_t red, uint32_t greenBlue);

// What the fog's DMA writes at colour offset A's red on, four halfwords: A's red, green, blue and B's red,
// for that change's steps, or (nullptr) the registers as they stand. Interrupts masked.
struct LineFog;
void screenFogWords(const LineFog* change, volatile uint16_t out[4]);
#endif

// The next level's first frames fade up from black; the frame shown fades
// to black (the level's end), returning when it's black: retail's 30 vblanks.
void screenFadeIn();
void screenFadeOut();
// (A picture screenShow shows fades up from black the same way.)

// The options' Gamma (-127..127): added to every colour offset but black.
void screenGamma(int32_t gamma);
// The title's picture dimmed (the Controls page) or back.
void screenDimPicture(bool dim);

// Shows BINDATA/<name>.BIN, a 15-bit RGB picture width x 224, centred, in
// place of the game's frame until screenRelease. The picture already shown
// stays, brought back up to full; one held is copied from work RAM, not read
// from the CD (a read stops the CD's music).
void screenShow(const char* name, int32_t width);

// <name>'s picture at data (width x 224 15-bit pixels) for screenShow, till
// screenHeldForget: at most 2.
void screenHoldPicture(const char* name, const void* data);
void screenHeldForget();

// <name>'s picture, if it's the one shown, copied out of the bitmap into data
// (width x 224 pixels).
bool screenCopyShown(const char* name, int32_t width, void* data);

// A black picture to draw into, in place of the game's frame until
// screenRelease: the bitmap, 512 pixels a line, its top left at the screen's.
volatile uint16_t* screenBlank();

// The frame VDP1 has drawn under vdp1Hold, still in its draw buffer, as the
// picture: the paused scene behind the inventory, as the original's
// (0603a9dc). It goes through scratch, in high work RAM (the SCU's DMA
// can't move from one B-bus device to another). It dims over 15 vblanks;
// VDP1's next frame (the ring, over a transparent clear) comes on that dim
// and brightens over 5.
void screenCapture(void* scratch, uint32_t scratchSize);
bool screenCaptured();  // till the picture is released or replaced
// The frame's lines changed from `from`: the scene behind the inventory is taken again (render.cpp
// renderBackground), another picture moved with the screen's centre.
void screenLines(int32_t from);

// VDP1's frames dim and the picture brightens again over 30 vblanks, as the
// original's inventory closes (0603aaf0); nothing without a picture.
void screenClosing();

// The game's frames show again from the next one VDP1 draws: over the picture
// with keepPicture (VDP1 clears to transparent), or on black.
void screenRelease(bool keepPicture);

// The debug overlay (overlay.cpp) draws into NBG0's bitmap during play, over
// the frame (0 clear): free while no picture holds it. screenPictures counts
// the pictures shown so far, each of which leaves the bitmap to clear again.
bool screenOverlayFree();
void screenOverlay(bool show);
uint32_t screenPictures();

// VDP1's frames hidden during play, the back colour showing round the
// overlay's text (the trace's playback page), and shown again.
void screenFramesHidden(bool hidden);

#ifdef HUE_ROWS
// A level on hue rows (render.cpp hueInit): the frames' pixels VDP2 darkens at priority register 1
// (priority 5, under the rest's 6), and the scene screenCapture takes turned to the colours shown by
// convert (none: as they are).
void screenSpriteCalc(bool on);
void screenCaptureConvert(void (*convert)(uint16_t* pixels, uint32_t count));

// The pixels, whole lines of 512, turned so: done: the picture's lines before them, back with these (0: the
// picture's last). screenCapture's scratch is the frame's commands but their end, which holds colour RAM's
// colours meanwhile: SCREEN_HUE_SCRATCH bytes.
#define SCREEN_HUE_SCRATCH  (sizeof(render::gFrameCmds) - 1024 * 4)
uint8_t screenHueLines(uint16_t* pixels, uint32_t count, uint8_t done);

#endif
#endif
