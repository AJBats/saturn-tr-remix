// One player to a build (the Makefile's FMV_PS1). A disc built with the
// PlayStation's videos (FMV/INDEX.BIN and its Form 2 track, tools/fmvpack.py)
// has fmvplay.cpp play them, this file its host. Otherwise the retail disc's
// own play:
//
// A Sega FILM file is a header (FDSC: the formats, STAB: a table of chunks,
// each with its offset, size and time) followed by the chunks: Cinepak frames
// and blocks of 16-bit audio, the left channel's samples then the right's.
//
// The file streams from the CD into a ring in low work RAM. Audio chunks go
// to two looping SCSP slots, one per channel, as far ahead of where they play
// as the slots' rings allow, whatever the pictures are doing; the sound's play
// position, from the sound CPU's count of the SCSP's own samples, is the clock.
// Each frame is decoded over the last in high work RAM (Cinepak keeps blocks
// from frame to frame), sent to the hidden one of two pictures in the VDP2
// bitmap, and shown from the vertical blank its time comes in. A frame decoded
// when the next is already due isn't shown, so the pictures catch up.

#include "fmv.h"
#include "common.h"
#include "fmvplay.h"
#include "crash.h"
#include "slave.h"
#include "render.h"
#include "cd.h"
#include "hw.h"
#include "input.h"
#include "screen.h"
#include "sound.h"
#include "system.h"
#include "render.h"

#include <string.h>

void sndStop(); // OpenLara's (sound.cpp)

#define SCSP_REG(x)     (*(volatile uint16_t*)(0x25B00000 + (x)))

#ifndef FMV_PS1

// low work RAM, free between levels
#define RING            ((uint8_t*)0x00200000)
#define RING_SIZE       (768 * 1024)
#define HEADER          ((uint8_t*)0x002C0000)
#define HEADER_MAX      (64 * 1024)
#define SCRATCH         ((uint8_t*)0x002D0000)  // a chunk that wraps the ring
#define SCRATCH_MAX     (64 * 1024)
static_assert(0x002D0000 + SCRATCH_MAX <= LOW_LEVEL_TOP, "the video runs into the save area");
#define PREROLL         (128 * 1024)    // in the ring before the sound starts

#define SCSP_SLOT(slot, reg) SCSP_REG((slot) * 0x20 + (reg) * 2)
#define KYONEX          0x1000
#define KYONB           0x0800
#define LPCTL_LOOP      0x0020

// A channel's ring of samples in sound RAM, played by a looping slot at
// 22265 Hz (octave -1 + 10/1024), as near as the SCSP gets to the files' 22254;
// the left's slot and the right's after it, clear of the sound CPU's voices
// (sound.68k) and the CD audio's. The slot steps (1024 + FNS) / 2048 samples
// for each of the SCSP's own.
#define AUDIO_SLOT      24
#define AUDIO_RING      32768
#define AUDIO_LEFT      0x10000
#define AUDIO_RIGHT     0x20000
#define AUDIO_FNS       10
#define AUDIO_PITCH     ((0xF << 11) | AUDIO_FNS)
#define AUDIO_MARGIN    2048    // samples kept clear of the play position
#define FILE_RATE       22254
#define TIME_BASE       30      // chunk times are in 1/30 s

#define AUDIO_CHUNK     0xFFFFFFFF  // a chunk's time field when it holds sound

static uint32_t be16(const uint8_t* p) { return (p[0] << 8) | p[1]; }
static uint32_t be24(const uint8_t* p) { return (p[0] << 16) | (p[1] << 8) | p[2]; }
static uint32_t be32(const uint8_t* p) { return (p[0] << 24) | (p[1] << 16) | (p[2] << 8) | p[3]; }

// --- Cinepak -------------------------------------------------------------

#define MAX_STRIPS 4

// Codebooks as the 15-bit pixels they draw: a V1 entry fills a 4x4 block from
// its 2x2 pixels doubled (one pixel pair per quarter), a V4 entry one 2x2
// quarter of a block (its top and bottom pair).
struct Codebooks
{
    uint32_t v1[256][4];
    uint32_t v4[256][2];
};

static Codebooks gBooks[MAX_STRIPS] FMV_TABLE;

static uint32_t rgb(int32_t r, int32_t g, int32_t b)
{
    r = (r < 0) ? 0 : (r > 255) ? 255 : r;
    g = (g < 0) ? 0 : (g > 255) ? 255 : g;
    b = (b < 0) ? 0 : (b > 255) ? 255 : b;
    return 0x8000 | ((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3);
}

// Chunks 0x20-0x27: full (even) or partial (odd, with a bit per entry)
// updates, of 6-byte YUV entries or 4-byte greyscale ones (bit 2).
static void decodeCodebook(Codebooks* books, uint32_t id, const uint8_t* data, const uint8_t* end)
{
    bool v4 = (id & 0x02) == 0;
    uint32_t n = (id & 0x04) ? 4 : 6;
    uint32_t flag = 0, mask = 0;

    for (uint32_t i = 0; i < 256; i++)
    {
        if ((id & 0x01) && !(mask >>= 1))
        {
            if (data + 4 > end)
                return;
            flag = be32(data);
            data += 4;
            mask = 0x80000000;
        }

        if ((id & 0x01) && !(flag & mask))
            continue;

        if (data + n > end)
            return;

        uint32_t p[4];
        if (n == 6)
        {
            int32_t u = int8_t(data[4]);
            int32_t v = int8_t(data[5]);
            for (int32_t k = 0; k < 4; k++)
            {
                int32_t y = data[k];
                p[k] = rgb(y + v * 2, y - u / 2 - v, y + u * 2);
            }
        }
        else
        {
            for (int32_t k = 0; k < 4; k++) {
                p[k] = rgb(data[k], data[k], data[k]);
            }
        }
        data += n;

        if (v4)
        {
            books->v4[i][0] = (p[0] << 16) | p[1];
            books->v4[i][1] = (p[2] << 16) | p[3];
        }
        else
        {
            for (int32_t k = 0; k < 4; k++) {
                books->v1[i][k] = p[k] | (p[k] << 16);
            }
        }
    }
}

// Chunks 0x30 (every block coded, a bit each for V1 or V4), 0x31 (a bit for
// coded or kept first) and 0x32 (V1 only). dst is the strip's top left in
// the picture, stride its pixel pairs a line.
static void decodeVectors(const Codebooks* books, uint32_t id, const uint8_t* data, const uint8_t* end,
                          uint32_t* dst, int32_t stride, int32_t width, int32_t height)
{
    uint32_t flag = 0, mask = 0;

    for (int32_t y = 0; y < height; y += 4, dst += stride * 4)
    {
        uint32_t* row = dst;

        for (int32_t x = 0; x < width; x += 4, row += 2)
        {
            if ((id & 0x01) && !(mask >>= 1))
            {
                if (data + 4 > end)
                    return;
                flag = be32(data);
                data += 4;
                mask = 0x80000000;
            }

            if ((id & 0x01) && !(flag & mask))
                continue; // kept from the last frame

            if (!(id & 0x02) && !(mask >>= 1))
            {
                if (data + 4 > end)
                    return;
                flag = be32(data);
                data += 4;
                mask = 0x80000000;
            }

            if ((id & 0x02) || !(flag & mask))
            {
                if (data >= end)
                    return;
                const uint32_t* e = books->v1[*data++];
                row[0] = e[0]; row[1] = e[1];
                row[stride] = e[0]; row[stride + 1] = e[1];
                row[stride * 2] = e[2]; row[stride * 2 + 1] = e[3];
                row[stride * 3] = e[2]; row[stride * 3 + 1] = e[3];
            }
            else
            {
                if (data + 4 > end)
                    return;
                const uint32_t* a = books->v4[data[0]];
                const uint32_t* b = books->v4[data[1]];
                const uint32_t* c = books->v4[data[2]];
                const uint32_t* d = books->v4[data[3]];
                data += 4;
                row[0] = a[0]; row[1] = b[0];
                row[stride] = a[1]; row[stride + 1] = b[1];
                row[stride * 2] = c[0]; row[stride * 2 + 1] = d[0];
                row[stride * 3] = c[1]; row[stride * 3 + 1] = d[1];
            }
        }
    }
}

static void decodeFrame(const uint8_t* data, uint32_t size, uint32_t* dst, int32_t stride)
{
    if (size < 12)
        return;

    const uint8_t* end = data + size;
    uint32_t flags = data[0];
    uint32_t strips = be16(data + 8);

    // Sega's Cinepak has extra bytes after the frame header: 6 in a couple of
    // files, 2 in the rest.
    data += (data[10] == 0xFE && data[11] == 0x00) ? 16 : 12;

    int32_t y0 = 0;
    for (uint32_t i = 0; i < strips && i < MAX_STRIPS && data + 12 <= end; i++)
    {
        const uint8_t* stripEnd = data + be24(data + 1);
        if (stripEnd > end) {
            stripEnd = end;
        }

        int32_t top = be16(data + 4);
        int32_t bottom = be16(data + 8);
        int32_t left = be16(data + 6);
        int32_t right = be16(data + 10);
        if (!top)
        {
            top = y0;
            bottom += y0;
        }
        y0 = bottom;

        // strips start from the one before's codebooks unless told otherwise
        if (i > 0 && !(flags & 1)) {
            gBooks[i] = gBooks[i - 1];
        }

        const uint8_t* chunk = data + 12;
        while (chunk + 4 <= stripEnd)
        {
            uint32_t id = chunk[0];
            const uint8_t* body = chunk + 4;
            const uint8_t* bodyEnd = chunk + be24(chunk + 1);
            if (bodyEnd > stripEnd || bodyEnd < body) {
                bodyEnd = stripEnd;
            }

            if (id >= 0x20 && id <= 0x27) {
                decodeCodebook(gBooks + i, id, body, bodyEnd);
            } else if (id >= 0x30 && id <= 0x32) {
                decodeVectors(gBooks + i, id, body, bodyEnd, dst + top * stride + (left >> 1), stride, right - left,
                              bottom - top);
                break;
            }
            chunk = bodyEnd;
        }

        data = stripEnd;
    }
}

#endif

// --- Playback -------------------------------------------------------------

static uint16_t gPad;
#ifdef FMV_SKIP_AT
static uint32_t gSkipAt;    // testing: the vertical blank a START is made up at, 0 none
#endif

static bool gSkippable;     // the video playing may be skipped

// START newly pressed, where it skips
static bool skipPressed()
{
    uint16_t old = gPad;
    gPad = padButtons();
    if (!gSkippable)
        return false;
#ifdef FMV_SKIP_AT
    if (gSkipAt && int32_t(gVblankCount - gSkipAt) >= 0)
    {
        gSkipAt = 0;
        return true;
    }
#endif
    return (gPad & PAD_START) && !(old & PAD_START);
}

// --- Crash screens ----------------------------------------------------------

// A video that stands still for 4 s (a retail one's picture; the player of the
// PlayStation's its main loop, as it gets over a bad disc itself) stops on a crash
// screen of the player's, the CD block's and the sound's state, for the player to
// report.
#define VIDEO_STILL_BLANKS  240
#define CD_HIRQ_REG         0x25890008
#define SCSP_MASTER         SCSP_REG(0x400)

static const char* gVideoName;
#ifndef FMV_PS1
static int32_t gStillShown;
static uint32_t gStillSince;
#endif

// A video's tables (saturn.ld's .fmvbss), then its picture as it's decoded, go over the renderer's buffers
// (.levelbss) and the high work RAM the level takes past them, all free while a video plays, after the player's code (videoCodeStore)
#define MASTER_STACK        (8 * 1024)      // as os.cpp keeps
extern "C" uint8_t _levelbss_start[], _bss_end[], _fmvbss_end[], _stack_top[];     // saturn.ld's

// A video that can't play: the disc lacks it, high work RAM can't hold it, the
// drive failed at its start or the file isn't one. A crash screen, as for a
// video that stands still.
static void videoFailed(const char* name, uint32_t why)
{
    static const char* const labels[] = { "WHY", "VBLANK" };
    const uint32_t values[] = { why, gVblankCount };
    static char title[44] = "A video wouldn't play: ";
    strncpy(title + 23, name, 20);
    crashReport(RGB(0, 12, 0), title, labels, values, 2);
}

#define WHY_NOT_ON_DISC     1
#define WHY_NO_ROOM         2
#define WHY_NOT_STARTED     3
#define WHY_BAD_FILE        4

#ifndef FMV_PS1
// --- The retail videos: sound -----------------------------------------------

static volatile bool gAudioOn;      // the slots keyed on
static uint32_t gClock0;            // the sound CPU's clock then

static void audioStart()
{
    static const uint32_t addr[2] = { AUDIO_LEFT, AUDIO_RIGHT };
    static const uint16_t pan[2] = { 0x1F << 8, 0x0F << 8 }; // left only, right only

    for (int32_t c = 0; c < 2; c++)
    {
        int32_t s = AUDIO_SLOT + c;
        SCSP_SLOT(s, 0) = LPCTL_LOOP | ((addr[c] >> 16) & 15);
        SCSP_SLOT(s, 1) = addr[c];
        SCSP_SLOT(s, 2) = 0;
        SCSP_SLOT(s, 3) = AUDIO_RING - 1;
        SCSP_SLOT(s, 4) = 0x001F;
        SCSP_SLOT(s, 5) = 0x001F;
        SCSP_SLOT(s, 6) = 0;
        SCSP_SLOT(s, 7) = 0;
        SCSP_SLOT(s, 8) = AUDIO_PITCH;
        SCSP_SLOT(s, 9) = 0;
        SCSP_SLOT(s, 10) = 0;
        SCSP_SLOT(s, 11) = (7 << 13) | pan[c];
    }
    SCSP_SLOT(AUDIO_SLOT, 0) = SCSP_SLOT(AUDIO_SLOT, 0) | KYONB;
    SCSP_SLOT(AUDIO_SLOT + 1, 0) = SCSP_SLOT(AUDIO_SLOT + 1, 0) | KYONB | KYONEX;
    gClock0 = sndClock();
    gAudioOn = true;
}

static void audioStop()
{
    SCSP_SLOT(AUDIO_SLOT, 0) = SCSP_SLOT(AUDIO_SLOT, 0) & ~(KYONB | KYONEX);
    SCSP_SLOT(AUDIO_SLOT + 1, 0) = (SCSP_SLOT(AUDIO_SLOT + 1, 0) & ~KYONB) | KYONEX;
    gAudioOn = false;
}

// The samples a channel the slots have played since they were keyed on
static uint32_t audioPlayed()
{
    return uint32_t((uint64_t(sndClock() - gClock0) * (1024 + AUDIO_FNS)) >> 11);
}

// copies count samples of one channel into its ring from sample pos
static void audioWrite(uint32_t ring, uint32_t pos, const uint8_t* src, uint32_t count)
{
    volatile uint16_t* dst = (volatile uint16_t*)(SOUND_RAM + ring);
    const uint16_t* s = (const uint16_t*)src;

    for (uint32_t i = 0; i < count; i++) {
        dst[(pos + i) & (AUDIO_RING - 1)] = s[i];
    }
}

// --- The retail videos: pictures ----------------------------------------------

// A 512 x 512 15-bit bitmap holding two pictures, at lines 0 (banks A0, A1) and
// 256 (B0, B1). The shown one's banks have their lower slots reading for the
// bitmap; the hidden one's banks are all the CPU's (and the SCU DMA's), and the
// next frame goes there, to show from the vertical blank it's due in.
#define BITMAP_PITCH    512             // pixels a bitmap line
#define HALF_LINES      256             // the second picture's first line
#define CHCTLA_N0_512   0x0004          // NBG0's bitmap 512 x 512

#define SCU_D1R         REG32(0x25FE0020)
#define SCU_D1W         REG32(0x25FE0024)
#define SCU_D1C         REG32(0x25FE0028)
#define SCU_D1AD        REG32(0x25FE002C)
#define SCU_D1EN        REG32(0x25FE0030)
#define SCU_D1MD        REG32(0x25FE0034)
#define DSTA_D1_BUSY    0x00020300  // level 1 waiting, moving, or put aside for level 0

static const uint16_t kSlotsBitmap = (CYCP_N0CG << 12) | (CYCP_N0CG << 8) | (CYCP_N0CG << 4) | CYCP_N0CG;
static const uint16_t kSlotsCpu = (CYCP_CPU << 12) | (CYCP_CPU << 8) | (CYCP_CPU << 4) | CYCP_CPU;

static int32_t gTop;                    // the picture's first screen line
static volatile int32_t gShownHalf;     // the picture on screen: 0 the first, 1 the second
static volatile bool gReady;            // the hidden picture holds the next frame,
static volatile uint32_t gReadyDue;     // due once the sound has played this many samples
static volatile int32_t gShown;         // frames shown

static void showHalf(int32_t half)
{
    VDP2_CYCA0L = VDP2_CYCA1L = half ? kSlotsCpu : kSlotsBitmap;
    VDP2_CYCB0L = VDP2_CYCB1L = half ? kSlotsBitmap : kSlotsCpu;
    VDP2_SCYIN0 = (half * HALF_LINES - gTop) & (2 * HALF_LINES - 1);
    gShownHalf = half;
}

// Both pictures black, the first on screen, width x height centred
static void pictureStart(int32_t width, int32_t height)
{
    gTop = (SCREEN_HEIGHT - height) / 2;
    gReady = false;
    gShown = 0;
    volatile uint32_t* bitmap = (volatile uint32_t*)VDP2_VRAM;
    for (int32_t i = 0; i < BITMAP_PITCH * HALF_LINES; i++) {
        bitmap[i] = 0x80008000;
    }
    VDP2_CYCA0U = VDP2_CYCA1U = VDP2_CYCB0U = VDP2_CYCB1U = kSlotsCpu;
    VDP2_CHCTLA = CHCTLA_N0_32K | CHCTLA_N0_512 | CHCTLA_N0BMEN;
    VDP2_SCXIN0 = (BITMAP_PITCH - (SCREEN_WIDTH - width) / 2) & (BITMAP_PITCH - 1);
    showHalf(0);
}

// The decoded picture into the hidden one, a line at a time by SCU level 1 DMA
// (at most 4 KB a move; level 0 is system.cpp's)
static void pictureSend(const uint32_t* picture, int32_t width, int32_t height)
{
    volatile uint32_t* dst = (volatile uint32_t*)VDP2_VRAM + (gShownHalf ^ 1) * HALF_LINES * (BITMAP_PITCH / 2);
    for (int32_t y = 0; y < height; y++)
    {
        while (SCU_DSTA & DSTA_D1_BUSY);
        SCU_D1R = uintptr_t(picture + y * (width / 2));
        SCU_D1W = uintptr_t(dst + y * (BITMAP_PITCH / 2));
        SCU_D1C = width * 2;
        SCU_D1AD = 0x101;
        SCU_D1MD = 0x07;
        SCU_D1EN = 0x101;
    }
    while (SCU_DSTA & DSTA_D1_BUSY);
}

// --- The retail videos: playing -------------------------------------------------

static const uint8_t* gTable;   // the chunk table: offset, size, time, and a word not used here
static uint32_t gCount;

// what the crash screen of a video that stands still shows
static struct
{
    uint32_t audioAt, videoAt;  // the next chunks the sound and the pictures take
    uint32_t received;          // bytes come into the ring since the first chunk's sector
    uint32_t sectorsLeft;       // still to come
    uint32_t written;           // samples a channel sent to the slots' rings
    uint32_t late;              // samples come too late to play (dropped, so what follows plays on time)
    uint32_t dropped;           // frames decoded too late to show
} gFilm;


static void filmStood()
{
    SCSP_MASTER = 1 << 9;       // silent: the slots loop what's left in their rings
    static const char* const labels[] = {
        "SHOWN", "VIDEO AT", "AUDIO AT", "RECEIVED", "SECTORS LEFT", "WRITTEN", "PLAYED", "LATE",
        "DROPPED", "READY", "HIRQ", "CR1", "CR2", "CR3", "CR4", "VBLANK",
    };
    const uint32_t values[] = {
        uint32_t(gShown), gFilm.videoAt, gFilm.audioAt, gFilm.received, gFilm.sectorsLeft, gFilm.written,
        gAudioOn ? audioPlayed() : 0, gFilm.late, gFilm.dropped, gReady, REG16(CD_HIRQ_REG),
        REG16(CD_HIRQ_REG + 0x10), REG16(CD_HIRQ_REG + 0x14), REG16(CD_HIRQ_REG + 0x18), REG16(CD_HIRQ_REG + 0x1C),
        gVblankCount,
    };
    static_assert(sizeof(labels) / sizeof(labels[0]) == sizeof(values) / sizeof(values[0]), "a label each");
    static char title[44] = "The video stopped: ";
    strncpy(title + 19, gVideoName, 20);
    crashReport(RGB(0, 12, 0), title, labels, values, int32_t(sizeof(values) / sizeof(values[0])));
}

// The vertical blank: the hidden picture shown once its frame is due.
static void filmVblank()
{
    if (gAudioOn && gReady && int32_t(audioPlayed() - gReadyDue) >= 0)
    {
        showHalf(gShownHalf ^ 1);
        gReady = false;
        gShown++;
    }
    if (gShown != gStillShown)
    {
        gStillShown = gShown;
        gStillSince = gVblankCount;
    }
    else if (gVblankCount - gStillSince >= VIDEO_STILL_BLANKS)
    {
        filmStood();
    }
}

// the next chunk from index on that holds sound (or a frame); the count if none
static uint32_t nextChunk(uint32_t index, bool sound)
{
    while (index < gCount && (be32(gTable + index * 16 + 8) == AUDIO_CHUNK) != sound) {
        index++;
    }
    return index;
}

// the sound sample a frame is due at
static uint32_t frameDue(uint32_t index)
{
    return (be32(gTable + index * 16 + 8) & 0x7FFFFFFF) * FILE_RATE / TIME_BASE;
}

// A chunk whole: in the ring, or put together in SCRATCH if it wraps the ring's end
static const uint8_t* chunkAt(uint32_t offset, uint32_t size)
{
    const uint8_t* data = RING + offset % RING_SIZE;
    if (offset % RING_SIZE + size > RING_SIZE)
    {
        uint32_t first = RING_SIZE - offset % RING_SIZE;
        memcpy(SCRATCH, data, first);
        memcpy(SCRATCH + first, RING, size - first);
        data = SCRATCH;
    }
    return data;
}

// FMV/name.CPK from the disc
static void playFilm(const char* name)
{
    char path[32] = "FMV/";
    strcat(path, name);
    strcat(path, ".CPK");
    uint32_t lba, fileSize;
    if (cdFind(path, &lba, &fileSize) != 0)
        videoFailed(name, WHY_NOT_ON_DISC);
    if (cdRead(lba, CD_SECTOR_SIZE, HEADER) != 0)
        videoFailed(name, WHY_NOT_STARTED);
    const uint32_t headerSize = be32(HEADER + 4);
    if (memcmp(HEADER, "FILM", 4) != 0 || headerSize > HEADER_MAX)
        videoFailed(name, WHY_BAD_FILE);
    if (cdRead(lba, headerSize, HEADER) != 0)
        videoFailed(name, WHY_NOT_STARTED);

    const uint8_t* fdsc = HEADER + 16;
    const uint8_t* stab = fdsc + be32(fdsc + 4);
    const int32_t height = be32(fdsc + 12);
    const int32_t width = be32(fdsc + 16);
    if (memcmp(fdsc, "FDSC", 4) != 0 || memcmp(fdsc + 8, "cvid", 4) != 0 || memcmp(stab, "STAB", 4) != 0 ||
        width > SCREEN_WIDTH || height > SCREEN_HEIGHT)
        videoFailed(name, WHY_BAD_FILE);
    gTable = stab + 16;
    gCount = be32(stab + 12);

    uint32_t* picture = (uint32_t*)((uintptr_t(_fmvbss_end) + 15) & ~15u);
    if (uintptr_t(picture) + width * height * 2 > uintptr_t(_stack_top) - MASTER_STACK)
        videoFailed(name, WHY_NO_ROOM);
    memset(picture, 0, width * height * 2);

    gVideoName = name;
    crashLog(name, 0);
    screenBlank();
    sndStop();
    for (uint32_t i = 0; i < AUDIO_RING; i++)
    {
        ((volatile uint16_t*)(SOUND_RAM + AUDIO_LEFT))[i] = 0;
        ((volatile uint16_t*)(SOUND_RAM + AUDIO_RIGHT))[i] = 0;
    }
    pictureStart(width, height);

    // streamed from the sector holding the first chunk; ring offsets count from its start
    const uint32_t firstSector = headerSize / CD_SECTOR_SIZE;
    const uint32_t base = firstSector * CD_SECTOR_SIZE;
    const uint32_t fileEnd = fileSize - base;
    gFilm = {};
    gFilm.sectorsLeft = (fileSize + CD_SECTOR_SIZE - 1) / CD_SECTOR_SIZE - firstSector;
    if (cdStreamStart(lba + firstSector, gFilm.sectorsLeft) != 0)
        videoFailed(name, WHY_NOT_STARTED);
    auto offsetOf = [&](uint32_t index) { return index < gCount ? headerSize + be32(gTable + index * 16) - base : fileEnd; };

    gAudioOn = false;
    gStillShown = gShown;
    gStillSince = gVblankCount;
    onVblank(filmVblank);

    gFilm.audioAt = nextChunk(0, true);
    gFilm.videoAt = nextChunk(0, false);
    bool decoded = false;       // the picture holds a frame not yet sent
    uint32_t decodedDue = 0;    // its time
    uint32_t nextDue = 0;       // the frame after's
    bool started = false;
    bool skipped = false;
    for (;;)
    {
        if (skipPressed())
        {
            skipped = true;
            break;
        }
        if (gFilm.audioAt == gCount && gFilm.videoAt == gCount && !decoded && !gReady)
            break;

        // the ring kept filled, from the first chunk still wanted
        const uint32_t audioOffset = offsetOf(gFilm.audioAt);
        const uint32_t videoOffset = offsetOf(gFilm.videoAt);
        const uint32_t keep = (audioOffset < videoOffset ? audioOffset : videoOffset) & ~(CD_SECTOR_SIZE - 1);
        while (gFilm.sectorsLeft > 0)
        {
            uint32_t pos = gFilm.received % RING_SIZE;
            uint32_t space = (RING_SIZE - (gFilm.received - keep)) / CD_SECTOR_SIZE;
            uint32_t untilEnd = (RING_SIZE - pos) / CD_SECTOR_SIZE;
            uint32_t want = space < untilEnd ? space : untilEnd;
            if (want > gFilm.sectorsLeft) {
                want = gFilm.sectorsLeft;
            }
            if (!want)
                break;

            int32_t got = cdStreamRead(RING + pos, want);
            if (got <= 0)
                break;
            gFilm.received += got * CD_SECTOR_SIZE;
            gFilm.sectorsLeft -= got;
        }

        // a start the sound won't outrun
        if (!started && gFilm.received < PREROLL && gFilm.sectorsLeft > 0)
            continue;
        started = true;

        // the sound: every chunk that has come, as far ahead as the slots' rings take
        const uint32_t played = gAudioOn ? audioPlayed() : 0;
        while (gFilm.audioAt < gCount)
        {
            const uint32_t offset = offsetOf(gFilm.audioAt);
            const uint32_t size = be32(gTable + gFilm.audioAt * 16 + 4);
            const uint32_t samples = size / 4;
            if (offset + size > gFilm.received || gFilm.written + samples > played + AUDIO_RING - AUDIO_MARGIN)
                break;
            if (size > SCRATCH_MAX)
                videoFailed(name, WHY_BAD_FILE);
            const uint8_t* data = chunkAt(offset, size);
            uint32_t late = played > gFilm.written ? played - gFilm.written : 0;
            if (late > samples) {
                late = samples;
            }
            audioWrite(AUDIO_LEFT, gFilm.written + late, data + late * 2, samples - late);
            audioWrite(AUDIO_RIGHT, gFilm.written + late, data + (samples + late) * 2, samples - late);
            gFilm.written += samples;
            gFilm.late += late;
            gFilm.audioAt = nextChunk(gFilm.audioAt + 1, true);
        }

        // the pictures: the next frame decoded once it has come, then sent to the
        // hidden picture once that's free, unless the frame after is due by then
        // (decoded only, as the next builds on it)
        if (!decoded && gFilm.videoAt < gCount)
        {
            const uint32_t offset = offsetOf(gFilm.videoAt);
            const uint32_t size = be32(gTable + gFilm.videoAt * 16 + 4);
            if (offset + size <= gFilm.received)
            {
                if (size > SCRATCH_MAX)
                    videoFailed(name, WHY_BAD_FILE);
                decodeFrame(chunkAt(offset, size), size, picture, width / 2);
                decodedDue = frameDue(gFilm.videoAt);
                gFilm.videoAt = nextChunk(gFilm.videoAt + 1, false);
                nextDue = gFilm.videoAt < gCount ? frameDue(gFilm.videoAt) : 0xFFFFFFFF;
                decoded = true;
            }
        }
        if (decoded && !gReady)
        {
            if (gAudioOn && audioPlayed() >= nextDue)
            {
                gFilm.dropped++;
            }
            else
            {
                pictureSend(picture, width, height);
                gReadyDue = decodedDue;
                gReady = true;
            }
            decoded = false;
        }

        // the sound started with the first picture ready
        if (!gAudioOn && gReady) {
            audioStart();
        }
    }

    // the sound played out, unless skipped
    while (gAudioOn && !skipped && audioPlayed() < gFilm.written && !skipPressed());
    onVblank(nullptr);

    if (gAudioOn) {
        audioStop();
    }
    cdStreamStop();
    screenAfterVideo();     // the last picture to black (retail's 0603a480), VDP2 back
}
#endif

#ifdef FMV_PS1
// --- The PlayStation's videos (fmvplay.cpp) ---------------------------------

// low work RAM, free between levels: the ring of the drive's sectors (filled by
// the SH-2's DMA controller) and the frame buffer (the largest frame is 50 KB)
#define STREAM_LOW          0x00200000
#define STREAM_RING_BYTES   (256 * 2336)
#define STREAM_FRAME_BYTES  (128 * 1024)
static_assert(STREAM_LOW + STREAM_RING_BYTES + STREAM_FRAME_BYTES <= LOW_LEVEL_TOP, "the stream runs into the save area");
// the picture, CORELOGO's 320 x 208 in 24-bit, past the tables; the link
// checks it fits (saturn.ld)
#define STREAM_PICTURE_BYTES (320 * 208 * 4)
asm(".global __fmv_picture_bytes\n.set __fmv_picture_bytes, 320 * 208 * 4");
static uint8_t gStreamBooks[2 * FMV_BOOK_BYTES] FMV_TABLE __attribute__((aligned(16)));    // the CPUs' codebooks

// The player's code (fmvplay.cpp, cinepak.cpp and VIDEO_CODE's) is linked over the renderer's buffers (saturn.ld
// .fmvcode) and waits in low work RAM, for a level has none of it in high work RAM: put there from where the BIOS
// loaded it, over the start of .bss, before main and every other constructor, and copied up for each video.
#define VIDEO_CODE  __attribute__((noinline, section(".fmvcode")))
#define VIDEO_STORE ((volatile uint32_t*)LOW_RAM_TOP)
#define VIDEO_STR2(x) #x
#define VIDEO_STR(x) VIDEO_STR2(x)
asm(".global __fmv_store_bytes\n.set __fmv_store_bytes, " VIDEO_STR(VIDEO_CODE_BYTES));
extern "C" uint32_t _fmv_code_start[], _fmv_code_end[], _fmv_code_load[];

__attribute__((constructor(101), optimize("Os"))) static void videoCodeStore()
{
    volatile uint32_t* to = VIDEO_STORE;
    for (volatile uint32_t* from = _fmv_code_load; to != VIDEO_STORE + (_fmv_code_end - _fmv_code_start); from++)
    {
        *to++ = *from;
        *from = 0;
    }
}

#define SMPC_SNDON          0x06
#define SMPC_SNDOFF         0x07
#define SOUND_SHARED        0x25A0F000      // fmvsound.68k's shared words

VIDEO_CODE uint32_t fmvHostVblanks() { return gVblankCount; }
VIDEO_CODE void fmvHostSlaveRun(void (*fn)(void*), void* arg) { slaveRun(fn, arg); }
VIDEO_CODE void fmvHostSlaveWait() { slaveWait(); }
VIDEO_CODE void fmvHostSoundCpu(bool run) { smpcCommand(run ? SMPC_SNDON : SMPC_SNDOFF); }
VIDEO_CODE bool fmvHostSkip() { return skipPressed(); }
VIDEO_CODE uint32_t fmvHostCycles() { return timerTicks() * 128; }

// CORELOGO's picture goes in a half at a time behind the beam, from the line
// interrupt the pads otherwise read in (it can't be skipped)
VIDEO_CODE void fmvHostOnLine(void (*fn)(), int32_t line)
{
    if (fn) {
        onLine(uint32_t(line - 1), fn);     // onLine counts from the display's first line
    } else {
        padInit();
    }
}

static void (*volatile gVideoVblank)();

VIDEO_CODE static void videoStood()
{
    SCSP_MASTER = 1 << 9;       // silent: the slots loop what's left in their rings
    const volatile FmvLive* l = (const volatile FmvLive*)(uintptr_t(fmvLive()) | 0x20000000);
    const volatile uint32_t* shared = (const volatile uint32_t*)SOUND_SHARED;
    static const char* const labels[] = {
        "FRAME", "WHERE", "SECTORS IN", "PARSE AT", "DONE TO", "QUEUE HEAD", "QUEUE TAIL", "SOUND WR",
        "CD READY", "CD RETURN", "CD REFUSED", "HIRQ", "CR1", "CR2", "CR3",
        "CR4", "68K STATE", "68K RD", "68K WR", "68K PLAY", "68K DECODED", "68K LOW", "SLAVE IN",
        "SLAVE OUT", "BAD SECTORS", "FIRST BAD", "LAST BAD", "VBLANK",
    };
    const uint32_t values[] = {
        uint32_t(l->shown), l->where, l->arrived, l->parse, l->doneTo, l->queueHead, l->queueTail, l->soundWr,
        l->lastReady, uint32_t(l->lastRet), l->cdFailed, REG16(CD_HIRQ_REG), REG16(CD_HIRQ_REG + 0x10),
        REG16(CD_HIRQ_REG + 0x14), REG16(CD_HIRQ_REG + 0x18),
        REG16(CD_HIRQ_REG + 0x1C), *(volatile uint16_t*)(SOUND_SHARED + 0x06), shared[0x0C / 4], shared[0x10 / 4],
        shared[0x14 / 4], shared[0x18 / 4], shared[0x1C / 4], l->slaveIn,
        l->slaveOut, l->edcBad, l->edcFirst, l->edcLast, gVblankCount,
    };
    static_assert(sizeof(labels) / sizeof(labels[0]) == sizeof(values) / sizeof(values[0]), "a label each");
    static char title[44] = "The video stopped: ";
    strncpy(title + 19, gVideoName, 20);
    crashReport(RGB(0, 12, 0), title, labels, values, int32_t(sizeof(values) / sizeof(values[0])));
}

VIDEO_CODE static void videoVblank()
{
    gVideoVblank();
    if (gVblankCount - fmvLive()->loop >= VIDEO_STILL_BLANKS) {
        videoStood();
    }
}

VIDEO_CODE void fmvHostOnVblank(void (*fn)())
{
    gVideoVblank = fn;
    onVblank(fn ? videoVblank : nullptr);
}

// The PlayStation's video name, from its Form 2 track.
VIDEO_CODE static void playStream(const char* name)
{
    if (!fmvHas(name))
        videoFailed(name, WHY_NOT_ON_DISC);
    uint8_t* high = (uint8_t*)((uintptr_t(_fmvbss_end) + 15) & ~15u);
    FmvMemory mem;
    mem.ring = (uint8_t*)STREAM_LOW;
    mem.ringBytes = STREAM_RING_BYTES;
    mem.frame = (uint8_t*)(STREAM_LOW + STREAM_RING_BYTES);
    mem.frameBytes = STREAM_FRAME_BYTES;
    mem.picture = (uint32_t*)high;
    mem.books = gStreamBooks;
    if (uintptr_t(high) + STREAM_PICTURE_BYTES > uintptr_t(_stack_top) - MASTER_STACK)
        videoFailed(name, WHY_NO_ROOM);

    gVideoName = name;
    crashLog(name, 0);
    screenBlank();
    sndStop();
    FmvStats stats;
    if (!fmvPlayStream(name, mem, gSkippable, FMV_TALL_24, &stats))
        videoFailed(name, WHY_NOT_STARTED);
    screenAfterVideo();     // the last picture to black (retail's 0603a480), VDP2 back
    sndInit();              // the game's sound program back on the sound CPU
}
#endif

void fmvPlay(const char* name, bool skippable)
{
    gSkippable = skippable;
    gPad = 0xFFFF;  // a START still held from before doesn't skip
#ifdef FMV_SKIP_AT
    gSkipAt = gVblankCount + FMV_SKIP_AT;
#endif
    // the players' timing is 224 lines' (fmvplay.cpp's blank from line 224 on)
    const int32_t lines = SCREEN_HEIGHT;
    renderLines(SCREEN_LINES_LOW);
    renderStop();       // the renderer's buffers are the video's
#ifdef FMV_PS1
    for (int32_t i = 0; i < _fmv_code_end - _fmv_code_start; i++) {
        _fmv_code_start[i] = VIDEO_STORE[i];
    }
    playStream(name);
#else
    playFilm(name);
#endif
    memset(_levelbss_start, 0, _bss_end - _levelbss_start);     // and zeroed, as at power-on, for the level after
    renderLines(lines);
}

void fmvPicture(const char* name, int width, int frames)
{
    char path[32] = "BINDATA/";
    strcat(path, name);
    strcat(path, ".BIN");
    uint32_t lba, size;
    if (cdFind(path, &lba, &size))
        return;

    gSkippable = true;
    screenShow(name, width);

    gPad = 0xFFFF;
    uint32_t start = gVblankCount;
    while (int32_t(gVblankCount - start) < frames && !skipPressed());
    screenFadeOut();
}
