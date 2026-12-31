// Saturn system setup shared by the game and test programs.
#ifndef SYSTEM_H
#define SYSTEM_H

#include <stdint.h>

// Display mode: 352 dots, non-interlaced, 224 lines as the original shows
// (systemInit) or 240 (systemLines), the Graphics item's Resolution; on a PAL
// Saturn 256.
#define SCREEN_WIDTH    352
#define SCREEN_LINES_LOW    224
#define SCREEN_LINES_TALL   240
#define SCREEN_LINES_PAL    256     // a PAL Saturn's, always (gPal), as the original's PAL version shows
extern "C" int32_t gFrameHeight;    // the lines shown: 224, 240 or 256
#define SCREEN_HEIGHT   gFrameHeight

// Counts vblank-ins once systemInit has installed the interrupt.
extern volatile uint32_t gVblankCount;

// A PAL Saturn: 50 fields a second, not 60 (systemInit).
extern bool gPal;

// Per-frame performance counters, readable from the debugger (gStats).
struct FrameStats
{
    uint32_t fps;           // frames rendered in the last second
    uint32_t updateTicks;   // gameUpdate, FRT ticks (x128 = CPU cycles)
    uint32_t renderTicks;   // gameRender including flush
    uint32_t flushTicks;    // flush alone (VDP1 command build + DMA)
    uint32_t faces;         // polygons sent to VDP1
    uint32_t vdp1Late;      // vblanks where VDP1 had not finished drawing
    uint32_t frames;        // frames rendered since boot
    uint32_t drawTicks;     // drawing up to flush: rooms queued for the slave, meshes
    uint32_t vdp1EndLine;   // scanline where VDP1 last finished drawing
    uint32_t vertices;      // vertices transformed in the last frame
    uint32_t vdp1Ticks;     // VDP1 drawing time of the last frame
    uint32_t waitTicks;     // CPU time spent waiting for VDP1 to become idle
    uint32_t slaveWaitTicks;// flush waiting for the slave to finish the rooms
    uint32_t detailUploads; // room textures queued for the cache last frame
    uint32_t roomVertices;  // room vertices transformed
    uint32_t slaveWorkTicks;  // slave: its share of the frame (rooms, poses, jobs)
    uint32_t slaveIdleTicks;  // slave: waiting on the master
    uint32_t dmaTicks;      // flush: texture uploads and command DMA
    uint32_t rooms;         // rooms drawn
    uint32_t meshes;        // meshes drawn
};

extern FrameStats gStats;

#ifdef PERF_SOAK
#define PERF_TABLES     15
extern int32_t gPerfTablesLeft[PERF_TABLES];    // the last frame's: what it left of each fixed table (render.cpp)
#endif

void systemInit();
void waitVblank();

// The lines shown from the next field (224 or 240): VDP2's mode, written in
// the vertical blank's lines past both heights' last, and VDP1's erase.
void systemLines(int32_t lines);

#ifdef HW_LOG
// The display's health (the HW_LOG overlay's sync row), since last taken:
// FRT ticks between vblank-ins, the least and most (a 352-dot NTSC field is
// 3739), TVSTAT's bits ORed and ANDed at each vblank-in, and VDP1's EDSR at
// the last frame buffer change.
struct SyncStats
{
    uint32_t least, most, statOr, statAnd, edsr;
};
SyncStats syncStatsTake();
#endif

// Issues an SMPC command with no parameters and waits for it to finish.
void smpcCommand(uint8_t command);

// How many smpcCommand has issued: an INTBACK issued before the last of them
// had its results overwritten (input.cpp).
uint32_t smpcCommands();

// The clock: year (2 BCD bytes), day of the week << 4 | month, day, hour,
// minute, second (BCD), as the SMPC's status gives them.
void smpcClock(uint8_t out[7]);

// Calls fn from an interrupt at that line of every field (SCU timer 0's match, by the end of the DMA it starts:
// atLines).
void onLine(uint32_t line, void (*fn)());

// A change of the VDP2 plane's fog (plane.cpp): from line on, colour offset A as screen.cpp's
// screenPlaneFog sets it for these steps.
#ifdef HUE_ROWS
// ratio: the plane's ratio register (colours by multiplication, plane.cpp planeHue), 0 elsewhere.
struct LineFog { uint8_t line, red, greenBlue, ratio; };
#else
struct LineFog { uint8_t line, red, greenBlue; };
#endif

// Before onLine's, each field: each change written in the hblank before its line by the SCU's DMA, which
// the same timer's match starts (system.cpp fogTaken), the lines ascending and above onLine's (line 0's from
// onLine's call the field before). One late for its line comes at once. A list set mid-field starts at the
// next field; fog must stay as it is till then (count 0, nullptr: none, the field's changes left dropped).
void atLines(const LineFog* fog, uint32_t count);

// The fog's next words again, screen.cpp's offsets having changed; interrupts masked.
void fogOffsetsChanged();

// Calls fn from the vblank-in interrupt, each field (nullptr stops).
void onVblank(void (*fn)());

// Current scanline: 0 at the top of the display, counting on through vblank
// (vertical sync lines read as higher values still).
uint32_t vdp2Line();

// VDP1 draws one command list per displayed frame: wait until it has drawn
// the last list (vdp1WaitDrawn; or until that is on screen too, vdp1WaitIdle),
// upload the next, then plot, which starts once the last is on screen.
void vdp1WaitIdle();
void vdp1WaitDrawn();
bool vdp1Drawn();   // what vdp1WaitDrawn waits for
void vdp1Plot();

// The colour VDP2 shows where no layer and no VDP1 pixel is drawn (the
// transparent clear and void fills): black.
void vdp2SetBackColor(uint16_t color);

// Calls fn from an interrupt in the vertical blank the next frame VDP1 draws is to
// come on screen in (nullptr cancels). Call with VDP1 idle, so that frame is a new one.
void vdp1OnNextFrame(void (*fn)());

// The frame of the next vdp1Plot (not of a plot queued before it) stays in
// VDP1's draw buffer once drawn, off the screen, until vdp1Release (a plot
// after it waits meanwhile).
void vdp1Hold();
void vdp1Release();

// Plots asked for since boot, counting this one: vdp1Plot numbers each.
uint32_t vdp1Plots();

// Calls fn in the vertical blank a plot's frame is to come on screen in, as soon as
// that's certain, with its number; nullptr stops.
void vdp1OnChange(void (*fn)(uint32_t plot));

// Calls fn from the vblank-out interrupt each time a plot's frame comes on
// screen, with its number (vdp1Plots when it was asked for); nullptr stops.
void vdp1OnShown(void (*fn)(uint32_t plot));

// While on, each frame buffer change also erases the buffer the next list draws
// on: VDP1 sweeps it in the vertical blank, costing the list no time, and reaches
// 185 lines (105 at 240 lines, whose blank is shorter). A change the erase can't catch (the list ended inside the
// vertical blank, or the request reached VDP1 past its start) leaves the buffer
// as it was.
void vdp1EraseFrames(bool on);

// The next vdp1Plot's list opens with a colour 0 polygon over the frame: cut at
// plot time to the lines the sweep doesn't reach, or left whole if there was no
// sweep.
void vdp1OpeningPolygonNext();

#ifdef HW_LOG
// Since the last take: lists opening that way on a swept buffer, on one not swept,
// and sweeps whose request reached VDP1 too late.
struct EraseCounts
{
    uint32_t swept, unswept, tooLate;
};
EraseCounts vdp1EraseTake();
#endif

// The frame sequencing's state, for the crash screen (crash.cpp).
uint32_t vdp1DebugState();

// Free-running timer at Pphi/128, 16 bits; subtract readings modulo 0x10000.
uint32_t timerTicks();

// SCU level 0 DMA from high work RAM to VDP1/VDP2 memory, or from VDP1/VDP2
// memory to high work RAM, started once the previous transfer has finished.
void dmaCopy(const void* src, uint32_t dst, uint32_t size);
void dmaWait();

#endif
