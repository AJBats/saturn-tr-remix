// NBG0 is a 512x256 15-bit RGB bitmap in VRAM bank A; pictures load into
// bank B first and are copied into place line by line. During play, between
// pictures, the debug overlay draws into the same bitmap, shown over the
// frame: on a Saturn, layers read from bank B showed only garbage.
//
// VDP2's colour offsets darken the layers: A the bitmap, B VDP1's frames,
// each fading at the vblanks (0 as drawn, -255 black). A level with a plane
// (plane.h) has three layers to two offsets, and the plane's fog darkens one
// further line by line: there A is the plane, B the bitmap, each on the bitmap's fade.

#include "screen.h"
#include "cd.h"
#include "crash.h"
#include "faces.h"
#include "frame.h"
#include "hw.h"
#include "plane.h"
#include "platform.h"
#include "system.h"

#include <string.h>

#define BITMAP_WIDTH    512
#define BITMAP_HEIGHT   256
#define PICTURE_HEIGHT  224
#define STAGING         (VDP2_VRAM + 0x40000)
#define STAGING_SIZE    (BITMAP_WIDTH * PICTURE_HEIGHT * 2)

#define SPRITE_PRIORITY 0x0606  // as systemInit sets it
#define PICTURE_PRIORITY 2      // under the sprites, over the plane
#define OVERLAY_PRIORITY 7      // over them

#define PICTURE_DIM     -64     // the paused scene behind the inventory, as the original's

static volatile bool gPicture;  // NBG0 holds a picture, and shows
static volatile bool gOverlay;  // NBG0 is the overlay, and shows
static bool gCaptured;          // the picture is the frame screenCapture took, till released
static bool gRecapture;         // ... taken again at the frame's new height, the screen black till then
static bool gPlaneLevel;        // the level has a plane
static volatile bool gPlaneShown;
static uint32_t gPictures;
static const char* gShownName;  // the picture screenShow put in the bitmap, while it's there
static int32_t gShownWidth;     // ... its width

// Pictures held in work RAM (screenHoldPicture): shown with no CD read, which
// would stop the CD's music
#define HELD_PICTURES   2
static struct { const char* name; const void* data; } gHeld[HELD_PICTURES];

// The colour offsets' fades, the bitmap's and the frames': each one's offset
// << 16, its step a vblank, its target and the vblanks left.
enum { FADE_PICTURE, FADE_FRAMES };
static volatile int32_t gFadeValue[2];
static volatile int32_t gFadeStep[2];
static volatile int32_t gFadeTarget[2];
static volatile uint32_t gFadeLeft[2];

static int32_t gScreenGamma;    // the options' Gamma: every offset from it, black still black
// The plane's fog: colour offset A for each number of steps, as screenPlaneFog writes it (irq.s lineEntry's), and
// the steps on the lines being drawn, red's and green and blue's.
#define PLANE_STEPS     32
extern "C" { volatile uint16_t gPlaneOffsets[PLANE_STEPS]; volatile uint8_t gPlaneSteps[2]; }

static uint16_t offset(int32_t value)
{
    if (value > -255) {
        value = value + gScreenGamma < -255 ? -255 : value + gScreenGamma > 255 ? 255 : value + gScreenGamma;
    }
    return uint16_t(value) & 0x1FF;
}

#ifdef HUE_ROWS
// The registers the fog's DMA writes, as last written, by us or it: the plane's ratio, the line colour's,
// CLOFEN, CLOFSL (colour offsets A and B on, and which), A's red, green and blue and B's red.
static uint16_t gFogRegs[FOG_WORDS];
static uint16_t* const gOffsets = gFogRegs + 4;
#else
// Colour offset A's red, green, blue and B's red as last written, by us or the fog's DMA.
static uint16_t gOffsets[4];
#endif

// Held from the fog's DMA and interrupt (system.cpp fogTaken, screenPlaneFog), which write A too.
static void fadeWrite()
{
    for (int32_t s = 0; s < PLANE_STEPS; s++) {
        gPlaneOffsets[s] = offset((gFadeValue[FADE_PICTURE] >> 16) - s * 8);
    }
    uint32_t sr;
    asm volatile("stc sr, %0" : "=r"(sr));
    asm volatile("ldc %0, sr" : : "r"(sr | 0xF0));
    int32_t picture = gFadeValue[FADE_PICTURE] >> 16;
    int32_t red = gPlaneLevel ? gPlaneSteps[0] * -8 : 0, greenBlue = gPlaneLevel ? gPlaneSteps[1] * -8 : 0;
    uint16_t b = offset(gPlaneLevel ? picture : gFadeValue[FADE_FRAMES] >> 16);
    VDP2_COAR = gOffsets[0] = offset(picture + red);
    VDP2_COAG = VDP2_COAB = gOffsets[1] = gOffsets[2] = offset(picture + greenBlue);
    VDP2_COBR = VDP2_COBG = VDP2_COBB = gOffsets[3] = b;
    fogOffsetsChanged();
    asm volatile("ldc %0, sr" : : "r"(sr));
}

#ifdef HUE_ROWS
void screenPlaneFog(const LineFog &fog)
{
    VDP2_CCRR = fog.ratio;
    VDP2_COAR = gPlaneOffsets[fog.red];
    VDP2_COAG = VDP2_COAB = gPlaneOffsets[fog.greenBlue];
    screenFogShown(fog);
}

void screenFogShown(const LineFog &fog)
{
    gFogRegs[0] = fog.ratio;
    gOffsets[0] = gPlaneOffsets[fog.red];
    gOffsets[1] = gOffsets[2] = gPlaneOffsets[fog.greenBlue];
    gPlaneSteps[0] = fog.red;
    gPlaneSteps[1] = fog.greenBlue;
}

void screenFogWords(const LineFog* change, volatile uint16_t out[FOG_WORDS])
{
    for (uint32_t i = 0; i < FOG_WORDS; i++) {
        out[i] = gFogRegs[i];
    }
    if (change)
    {
        out[0] = change->ratio;
        out[4] = gPlaneOffsets[change->red];
        out[5] = out[6] = gPlaneOffsets[change->greenBlue];
    }
#else
void screenPlaneFog(uint32_t red, uint32_t greenBlue)
{
    VDP2_COAR = gPlaneOffsets[red];
    VDP2_COAG = VDP2_COAB = gPlaneOffsets[greenBlue];
    screenFogShown(red, greenBlue);
}

void screenFogShown(uint32_t red, uint32_t greenBlue)
{
    gOffsets[0] = gPlaneOffsets[red];
    gOffsets[1] = gOffsets[2] = gPlaneOffsets[greenBlue];
    gPlaneSteps[0] = uint8_t(red);
    gPlaneSteps[1] = uint8_t(greenBlue);
}

void screenFogWords(const LineFog* change, volatile uint16_t out[4])
{
    if (change)
    {
        out[0] = gPlaneOffsets[change->red];
        out[1] = out[2] = gPlaneOffsets[change->greenBlue];
    }
    else
    {
        out[0] = gOffsets[0];
        out[1] = gOffsets[1];
        out[2] = gOffsets[2];
    }
    out[3] = gOffsets[3];
#endif
}

static void fadeVblank()
{
    bool changed = false;
    for (uint32_t i = 0; i < 2; i++)
    {
        uint32_t left = gFadeLeft[i];
        if (left)
        {
            gFadeValue[i] = left == 1 ? gFadeTarget[i] << 16 : gFadeValue[i] + gFadeStep[i];
            gFadeLeft[i] = left - 1;
            changed = true;
        }
    }
    if (changed) {
        fadeWrite();
    }
}

// The layer's offset to target over that many vblanks (0: at once), by step
// a vblank. Interrupt code calls this one, with the step worked out: it must
// not divide, as the divider is the main line's (divide.s).
static void fadeBy(uint32_t layer, int32_t target, uint32_t vblanks, int32_t step)
{
    gFadeLeft[layer] = 0;
    gFadeTarget[layer] = target;
    if (vblanks)
    {
        gFadeStep[layer] = step;
        gFadeLeft[layer] = vblanks;
    }
    else
    {
        gFadeValue[layer] = target << 16;
        fadeWrite();
    }
}

// The layer's offset from where it stands to target, over that many vblanks
// (0: at once).
static void fade(uint32_t layer, int32_t target, uint32_t vblanks)
{
    fadeBy(layer, target, vblanks, vblanks ? ((target << 16) - gFadeValue[layer]) / int32_t(vblanks) : 0);
}

static void fadesClear()
{
    fade(FADE_PICTURE, 0, 0);
    fade(FADE_FRAMES, 0, 0);
}

static void showLayers()
{
    VDP2_PRINA = gPicture ? PICTURE_PRIORITY : OVERLAY_PRIORITY;
    VDP2_BGON = ((gPicture || gOverlay) ? BGON_N0ON : 0) | (gPlaneShown ? BGON_R0ON | BGON_R0TPON : 0);

    // the offsets the layers take: A the bitmap, B the frames; on a plane
    // level A the plane, B the bitmap and, while no picture shows, the frames
    // (over a picture the ring fades by its shades, render.cpp shadesFade)
#ifdef HUE_ROWS
    // held from the fog's DMA, which writes them again (gFogRegs)
    uint32_t sr;
    asm volatile("stc sr, %0" : "=r"(sr));
    asm volatile("ldc %0, sr" : : "r"(sr | 0xF0));
    if (gPlaneLevel)
    {
        gFogRegs[3] = gPicture ? CLOF_N0 : CLOF_N0 | CLOF_SP;
        gFogRegs[2] = gPicture ? CLOF_N0 | CLOF_R0 : CLOF_N0 | CLOF_R0 | CLOF_SP;
    }
    else
    {
        gFogRegs[3] = CLOF_SP;
        gFogRegs[2] = CLOF_N0 | CLOF_SP;
    }
    VDP2_CLOFSL = gFogRegs[3];
    VDP2_CLOFEN = gFogRegs[2];
    fogOffsetsChanged();
    asm volatile("ldc %0, sr" : : "r"(sr));
}

static uint16_t gColourRam;     // RAMCTL's colour RAM mode (screenSpriteCalc)
static uint16_t gSpritePriorityA = SPRITE_PRIORITY;  // registers 0 and 1 (screenSpriteCalc)
static void (*gCaptureConvert)(uint16_t* pixels, uint32_t count);

static void showFrames()
{
    VDP2_PRISA = gSpritePriorityA;
    VDP2_PRISB = VDP2_PRISC = VDP2_PRISD = SPRITE_PRIORITY;
}

void screenSpriteCalc(bool on)
{
    gColourRam = on ? 0x2000 : 0;       // colour RAM as 1024 colours of 8 bits a channel
    if (on && !gPlaneLevel) {     // (the plane's own: plane.cpp planeReady)
        VDP2_RAMCTL = RAMCTL_VRAMD | RAMCTL_VRBMD | gColourRam;
    }
    gSpritePriorityA = on ? (SPRITE_PRIORITY & 0x00FF) | 0x0500 : SPRITE_PRIORITY;
}

void screenCaptureConvert(void (*convert)(uint16_t* pixels, uint32_t count))
{
    gCaptureConvert = convert;
#else
    if (gPlaneLevel)
    {
        VDP2_CLOFSL = gPicture ? CLOF_N0 : CLOF_N0 | CLOF_SP;
        VDP2_CLOFEN = gPicture ? CLOF_N0 | CLOF_R0 : CLOF_N0 | CLOF_R0 | CLOF_SP;
    }
    else
    {
        VDP2_CLOFSL = CLOF_SP;
        VDP2_CLOFEN = CLOF_N0 | CLOF_SP;
    }
}

static void showFrames()
{
    VDP2_PRISA = VDP2_PRISB = VDP2_PRISC = VDP2_PRISD = SPRITE_PRIORITY;
#endif
}

static bool gFadeInDue;         // the next frames shown are a level's first

static void showFramesOnly()
{
    gPicture = false;
    gPlaneShown = gPlaneLevel;
    showLayers();
    showFrames();
    if (gFadeInDue)
    {
        // up from black over 30 vblanks (retail's level render init, 060373fc)
        gFadeInDue = false;
        fade(FADE_PICTURE, -255, 0);
        fade(FADE_FRAMES, -255, 0);
        fade(FADE_PICTURE, 0, 30);
        fade(FADE_FRAMES, 0, 30);
    }
    else
    {
        fadesClear();
    }
}

void screenFadeIn()
{
    gFadeInDue = true;
}

void screenFadeOut()
{
    fade(FADE_PICTURE, -255, 30);
    fade(FADE_FRAMES, -255, 30);
    while (gFadeLeft[FADE_PICTURE] || gFadeLeft[FADE_FRAMES]);
}

static void hideFrames()
{
    VDP2_PRISA = VDP2_PRISB = VDP2_PRISC = VDP2_PRISD = 0;
}

void screenFramesHidden(bool hidden)
{
    if (hidden) {
        hideFrames();
    } else {
        showFrames();
    }
    gPlaneShown = !hidden && gPlaneLevel;
    showLayers();
}

void screenPlaneLevel(bool on)
{
    gPlaneLevel = on;
    gPlaneSteps[0] = gPlaneSteps[1] = uint8_t(on ? planeLineSteps() : 0);
    showLayers();
    fadeWrite();
}

void screenGamma(int32_t gamma)
{
    gScreenGamma = gamma;
    fadeWrite();
}

// The Controls page's dim of the title's picture to -128, and back to the
// gamma, each over 30 vblanks (retail's Option_Control, 0602733c, 060274b8).
void screenDimPicture(bool dim)
{
    fade(FADE_PICTURE, dim ? -128 - gScreenGamma : 0, 30);
}

int32_t screenFramesFade()
{
    return gFadeValue[FADE_FRAMES] >> 16;
}

// The bitmap is about to take a picture: the layers at full, or as they are with keepFades.
static void takeBitmap(bool keepFades = false)
{
    gShownName = nullptr;
    gPicture = gOverlay = gCaptured = false;
    gPictures++;
    showLayers();
    if (!keepFades) {
        fadesClear();
    }
}

// ... that fills the screen, and may stage in bank B: no plane.
static void takeScreen()
{
    gPlaneShown = false;
    showLayers();
    planeOff();
    screenPlaneLevel(false);
    takeBitmap();
}

// NBG0 the 512 x 256 15-bit bitmap at VRAM 0, unscrolled, unwindowed.
void screenVdp2()
{
    // A 15-bit bitmap needs four reads per bank it spans; the CPU has the rest.
    uint16_t bitmap = (CYCP_N0CG << 12) | (CYCP_N0CG << 8) | (CYCP_N0CG << 4) | CYCP_N0CG;
    uint16_t cpu = (CYCP_CPU << 12) | (CYCP_CPU << 8) | (CYCP_CPU << 4) | CYCP_CPU;
#ifdef HUE_ROWS
    VDP2_RAMCTL = RAMCTL_VRAMD | RAMCTL_VRBMD | gColourRam;
#else
    VDP2_RAMCTL = RAMCTL_VRAMD | RAMCTL_VRBMD;
#endif
    VDP2_CYCA0L = VDP2_CYCA1L = bitmap;
    VDP2_CYCA0U = VDP2_CYCA1U = cpu;
    VDP2_CYCB0L = VDP2_CYCB0U = VDP2_CYCB1L = VDP2_CYCB1U = cpu;

    VDP2_CHCTLA = CHCTLA_N0_32K | CHCTLA_N0BMEN;
    VDP2_BMPNA = 0;
    VDP2_MPOFN = 0;     // bitmap at VRAM 0
    VDP2_MZCTL = 0;
    VDP2_SCRCTL = 0;
    VDP2_ZMCTL = 0;
    VDP2_WCTLA = 0;
    VDP2_SCXIN0 = VDP2_SCXDN0 = VDP2_SCYIN0 = VDP2_SCYDN0 = 0;
    VDP2_ZMXIN0 = VDP2_ZMYIN0 = 1;
    VDP2_ZMXDN0 = VDP2_ZMYDN0 = 0;
}

void screenInit()
{
    hideFrames();       // until the first frame is drawn
    gPicture = gOverlay = false;
    showLayers();
    screenVdp2();
    fadesClear();
    showLayers();
    onVblank(fadeVblank);
}

void screenAfterVideo()
{
    onVblank(fadeVblank);
    screenFadeOut();
    screenVdp2();
    screenBlank();
}

void screenHoldPicture(const char* name, const void* data)
{
    for (int32_t i = 0; i < HELD_PICTURES; i++)
    {
        if (!gHeld[i].name)
        {
            gHeld[i].name = name;
            gHeld[i].data = data;
            return;
        }
    }
}

void screenHeldForget()
{
    memset(gHeld, 0, sizeof(gHeld));
}

bool screenCopyShown(const char* name, int32_t width, void* data)
{
    if (!gPicture || !gShownName || strcmp(gShownName, name))
        return false;
    uint32_t left = (SCREEN_WIDTH - width) / 2;
    uint32_t top = (SCREEN_HEIGHT - PICTURE_HEIGHT) / 2;
    uint32_t* dst = (uint32_t*)data;
    for (uint32_t y = top; y < top + PICTURE_HEIGHT; y++)
    {
        const volatile uint32_t* src = (const volatile uint32_t*)(VDP2_VRAM + y * BITMAP_WIDTH * 2 + left * 2);
        for (uint32_t x = 0; x < uint32_t(width) / 2; x++) {
            *dst++ = src[x];
        }
    }
    return true;
}

void screenShow(const char* name, int32_t width)
{
    vdp1OnNextFrame(nullptr);
    hideFrames();

    // the picture already up stays, back up to full from a dim or a fade
    if (gPicture && gShownName && !strcmp(gShownName, name))
    {
        fade(FADE_PICTURE, 0, 30);
        return;
    }

    const void* from = nullptr;
    for (int32_t i = 0; i < HELD_PICTURES; i++)
    {
        if (gHeld[i].name && !strcmp(gHeld[i].name, name)) {
            from = gHeld[i].data;
        }
    }

    // centred on the 352x240 screen; 0 is transparent, showing the back colour
    uint32_t left = (SCREEN_WIDTH - width) / 2;
    uint32_t top = (SCREEN_HEIGHT - PICTURE_HEIGHT) / 2;

    // a held picture over one shown: straight over it from a vblank, ahead of
    // the beam down the screen, with no black between
    if (from && gPicture && gShownName && gShownWidth == width)
    {
        waitVblank();
        const uint32_t* src = (const uint32_t*)from;
        for (uint32_t y = top; y < top + PICTURE_HEIGHT; y++)
        {
            volatile uint32_t* dst = (volatile uint32_t*)(VDP2_VRAM + y * BITMAP_WIDTH * 2 + left * 2);
            for (uint32_t x = 0; x < uint32_t(width) / 2; x++) {
                dst[x] = *src++;
            }
        }
        gShownName = name;
        gPictures++;
        fade(FADE_PICTURE, 0, 0);
        crashLogShow();
        return;
    }

    takeScreen();
    if (!from)
    {
        char path[32] = "BINDATA/";
        strcat(path, name);
        strcat(path, ".BIN");
        if (cdLoadFile(path, (void*)STAGING, STAGING_SIZE) != width * PICTURE_HEIGHT * 2)
            return;
        from = (const void*)STAGING;
    }

    volatile uint32_t* dst = (volatile uint32_t*)VDP2_VRAM;
    const volatile uint32_t* src = (const volatile uint32_t*)from;

    for (uint32_t y = 0; y < BITMAP_HEIGHT; y++)
    {
        uint32_t x = 0;
        if (y >= top && y < top + PICTURE_HEIGHT)
        {
            for (; x < left / 2; x++) {
                *dst++ = 0;
            }
            for (; x < (left + width) / 2; x++) {
                *dst++ = *src++;
            }
        }
        for (; x < BITMAP_WIDTH / 2; x++) {
            *dst++ = 0;
        }
    }

    // up from black over 30 vblanks, as retail's pictures
    fade(FADE_PICTURE, -255, 0);
    gShownName = name;
    gShownWidth = width;
    gPicture = true;
    showLayers();
    fade(FADE_PICTURE, 0, 30);
    crashLogShow();
}

// The frames back over the picture, fading in.
// From an interrupt, in the vertical blank: the frames stand at PICTURE_DIM since screenCapture.
static void showCapturedFrames()
{
    showFrames();
    fadeBy(FADE_FRAMES, 0, 5, -PICTURE_DIM * 65536 / 5);
}

#ifdef HUE_ROWS
// Colour RAM is copied in a vertical blank before the first lines: the CPU reading it while the screen is drawn
// puts dots on the picture.
__attribute__((section(".unpause"), optimize("O2"))) uint8_t screenHueLines(uint16_t* pixels, uint32_t count, uint8_t done)
{
    uint32_t* colours = (uint32_t*)(uint32_t(render::gFrameCmds) + SCREEN_HUE_SCRATCH);
    if (!done)
    {
        waitVblank();
        dmaCopy((const void*)VDP2_CRAM, uint32_t(colours), 1024 * 4);
        dmaWait();
    }
    cachePurge();       // the DMA writes past the cache
    const uint32_t lines = count / BITMAP_WIDTH;
    uint32_t last = 0, out = 0;
    for (uint32_t y = 0; y < lines; y++, pixels += BITMAP_WIDTH)
    {
        for (uint32_t x = 0; x < SCREEN_WIDTH; x++)
        {
            const uint32_t w = pixels[x];
            if ((w & 0x8000) || !(w & 0x6000))
                continue;           // RGB, or nothing drawn
            if (w != last)
            {
                last = w;
                const uint32_t c = colours[w & 0x3FF], k = (w & 0x4000) ? 32 : render::gHueStrengths[(w >> 10) & 7];
                const uint32_t redBlue = (c & 0xFF00FF) * k, green = ((c >> 8) & 255) * k;
                out = 0x8000 | ((redBlue >> 14) & 0x7C00) | ((green >> 3) & 0x3E0) | ((redBlue >> 8) & 0x1F);
            }
            pixels[x] = uint16_t(out);
        }
    }
    return done + lines < uint32_t(SCREEN_HEIGHT) ? uint8_t(done + lines) : 0;
}

#endif
void screenCapture(void* scratch, uint32_t scratchSize)
{
    vdp1WaitDrawn();
    takeBitmap(gRecapture);     // taken again: black till it fades up
    gRecapture = false;

    // whole lines at a time (the frame buffer and the bitmap are both 512
    // pixels a line), through the scratch by the SCU's DMA
    uint32_t lineBytes = BITMAP_WIDTH * 2;
    uint32_t lines = scratchSize / lineBytes;
    const uint32_t height = SCREEN_HEIGHT;
    for (uint32_t y = 0; y < height; y += lines)
    {
        uint32_t size = (y + lines < height ? lines : height - y) * lineBytes;
        dmaCopy((const void*)(VDP1_FB + y * lineBytes), uint32_t(scratch), size);
#ifdef HUE_ROWS
        if (gCaptureConvert)
        {
            dmaWait();
            gCaptureConvert((uint16_t*)scratch, size / 2);
        }
#endif
        dmaCopy(scratch, VDP2_VRAM + y * lineBytes, size);
    }
    dmaWait();

    // the picture in place of the frame on the screen, which is the same,
    // till the frames come back over it
    gPicture = true;
    showLayers();
    hideFrames();
    fade(FADE_PICTURE, PICTURE_DIM, 15);
    fade(FADE_FRAMES, PICTURE_DIM, 0);
    vdp1Release();
    vdp1WaitIdle();
    vdp1OnNextFrame(showCapturedFrames);
    gCaptured = true;
}

bool screenCaptured()
{
    return gCaptured;
}

// The scene behind the inventory: the screen black at once, the mode
// changing under it, till the new picture comes up from black
// (screenCapture): the picture faded out, the frames hidden (over a picture
// on a plane level no offset dims them). Another picture (the title's, a
// loading one): its rows moved with the screen's centre under a moment of
// black, the lines it leaves black (0 shows the back colour).
void screenLines(int32_t from)
{
    if (gCaptured)
    {
        gCaptured = false;
        gRecapture = true;
        hideFrames();
        fade(FADE_PICTURE, -255, 0);
        fade(FADE_FRAMES, -255, 0);
        return;
    }
    if (!gPicture)
    {
        gPictures++;    // the debug overlay's rows drawn afresh at the new lines (overlay.cpp)
        return;
    }
    const int32_t back = gFadeTarget[FADE_PICTURE];
    fade(FADE_PICTURE, -255, 0);
    const int32_t words = BITMAP_WIDTH / 2, shift = (SCREEN_HEIGHT - from) / 2 * words;
    volatile uint32_t* bitmap = (volatile uint32_t*)VDP2_VRAM;
    if (shift > 0)
    {
        for (int32_t i = from * words - 1; i >= 0; i--) {
            bitmap[i + shift] = bitmap[i];
        }
        for (int32_t i = 0; i < shift; i++) {
            bitmap[i] = bitmap[from * words + shift + i] = 0;  // the lines above it and below
        }
    }
    else
    {
        for (int32_t i = 0; i < SCREEN_HEIGHT * words; i++) {
            bitmap[i] = bitmap[i - shift];
        }
    }
    fade(FADE_PICTURE, back, 15);
}

void screenClosing()
{
    if (!gPicture)
        return;
    // (the title's pages stay up over its picture, so nothing would bring their items back up)
    if (gCaptured) {
        fade(FADE_FRAMES, PICTURE_DIM, 30);
    }
    fade(FADE_PICTURE, 0, 30);
}

volatile uint16_t* screenBlank()
{
    vdp1OnNextFrame(nullptr);
    hideFrames();
    takeScreen();

    volatile uint32_t* dst = (volatile uint32_t*)VDP2_VRAM;
    for (uint32_t i = 0; i < BITMAP_WIDTH * BITMAP_HEIGHT / 2; i++) {
        dst[i] = 0;
    }

    gPicture = true;
    showLayers();
    return (volatile uint16_t*)VDP2_VRAM;
}

void screenRelease(bool keepPicture)
{
    gCaptured = false;
    vdp1WaitIdle();
    vdp1OnNextFrame(keepPicture ? showFrames : showFramesOnly);
}

bool screenOverlayFree()
{
    return !gPicture;
}

void screenOverlay(bool show)
{
    if (gPicture || gOverlay == show)
        return;
    gOverlay = show;
    showLayers();
}

uint32_t screenPictures()
{
    return gPictures;
}
