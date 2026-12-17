// The frame timeline (see trace.h).

#include "trace.h"
#include "crash.h"
#include "hw.h"
#include "overlay.h"
#include "slave.h"

#include <string.h>

#ifdef HW_LOG

#define TRACE_HEADER    0x002FFF00  // the top of low work RAM, where tools/trace.py looks
#define TRACE_MAGIC     0x54524331  // "TRC1"

// The rings and the rest (TraceArea, the profile's blocks): VDP2's VRAM past
// the bitmap (hw.h VDP2_BANK_B), to the level's item textures (traceLevel's
// end).
// Writes there cross the B-bus, against low work RAM's.
#define TRACE_AREA      VDP2_BANK_B
#define TRACE_DEPTH     8           // spans open at once on a lane
#define FRAME_TICKS     7457        // FRT ticks in a 30 fps frame

// Events each lane's ring holds, powers of two: some 120 frames with the
// detail spans. Halved together till they fit the area (they do whole).
static const uint32_t kRingSize[TRACE_LANES] = { 16384, 2048, 16384, 1024 };
#define TRACE_RING_MIN  64

struct TraceHeader
{
    uint32_t magic;         // TRACE_MAGIC while the lanes record
    uint32_t slaveOffset;   // the slave's FRT count less the master's
    // next: events written; vblank: gVblankCount at the last, which places
    // a lane that has stopped (its 16-bit times alone can't)
    struct { uint32_t ring, size, next, vblank; } lanes[TRACE_LANES];
    uint32_t profile, profileBlocks;    // the profile's blocks, how many (tools/profile_map.py)
    uint32_t places, placeCount;        // the places (TracePlace), how many
};

// Where Lara was in a frame: the master's events written before it was
// recorded, plus 1 (0: none), which places it among the frames.
struct TracePlace
{
    uint32_t event;
    int32_t x, y, z;
    uint16_t room, heading;
};
#define TRACE_PLACES    256     // more than the rings' frames
#define TRACE_PLACES_FEW 64     // ... in a plane level's 16 KB at 240 lines

// The lanes the slave writes, which the master reads past its cache.
static bool slaveLane(int32_t lane)
{
    return lane == TRACE_SLAVE || lane == TRACE_DSP;
}

// The playback (tracePlay...): a lane's place in its ring, and that event's
// time on one timeline (master ticks, 0 at the master's last event).
struct Cursor
{
    uint32_t n;
    int32_t t;
};

// An event on the page: its begin and end in tenths of a millisecond from the
// frame's start, and its lane's place on the page (kGroup).
struct Shown
{
    uint16_t begin, end;
    uint8_t letter, group;
};

#define PLAY_EVENTS     256     // a frame's, before the page's room
#define PLAY_CELLS      5       // events a row
#define PLAY_ROWS       (OVERLAY_ROWS - 2)  // under the header, above the place
#define PLAY_HOLD       3       // ticks a page stays up once whole
#define PLAY_PLOTS      8

struct TracePlay
{
    uint32_t floor[TRACE_LANES];    // events written when the rings last started
    uint32_t written[TRACE_LANES];  // and when they stopped
    Cursor first[TRACE_LANES];      // each lane's oldest event
    Cursor at[TRACE_LANES];         // its first in the frame shown
    Cursor frame;                   // which starts at the master's end of TR_TICK_WAIT
    int32_t start;                  // the first frame's start
    uint32_t index, frames;         // the frame shown, of how many
    uint32_t phase;                 // ticks it has been up
    int32_t tag;                    // tracePlayStart's
    uint32_t count, dropped;        // its events
    Shown shown[PLAY_EVENTS];
    char rows[OVERLAY_ROWS][OVERLAY_COLUMNS + 1];
};

// Above the level, then the places (TRACE_PLACES, or TRACE_PLACES_FEW in
// less than 32 KB), the profile's blocks (traceProfileCount) and the rings.
struct TraceArea
{
    TracePlay play;
    char text[TRACE_TEXT_BYTES];
};

static TraceHeader* const gHeader = (TraceHeader*)TRACE_HEADER;
static TraceArea* gArea;        // NULL without room
static TracePlace* gPlaces;     // past it
static uint32_t gPlaceCount;
static bool gProfileRoom;       // the profile's blocks have room there too

// The writers' copies, in high work RAM: each lane is written by one CPU only
struct Lane
{
    uint32_t* ring;
    uint32_t mask, next;
    uint32_t last;      // the last event's time
};

static Lane gLanes[TRACE_LANES];
static uint32_t gPlaceNext;
static uint32_t gSlaveOffset;
static int32_t gMode = TRACE_DETAIL;
bool gTraceOn;
bool gTraceDetail;

void traceSetMode(int32_t mode)
{
    gMode = mode;
    gTraceOn = gArea && mode != TRACE_OFF;
    gTraceDetail = gTraceOn && mode == TRACE_DETAIL;
}

int32_t traceMode()
{
    return gMode;
}

void traceAt(int32_t lane, uint32_t ticks, uint32_t code)
{
    if (!gTraceOn)
        return;

    // an interrupt may interrupt another, both writing their lane
    uint32_t sr;
    asm volatile("stc sr, %0" : "=r"(sr));
    asm volatile("ldc %0, sr" : : "r"(sr | 0xF0));
    Lane &l = gLanes[lane];
    // an interrupt between the caller's reading of the time and here may
    // have written a later event: this one goes no earlier (by under a
    // millisecond; farther back is a gap of more than half the count's turn)
    int32_t back = int16_t(ticks - l.last);
    if (back < 0 && back > -256) {
        ticks = l.last;
    }
    l.last = ticks;
    uint32_t n = l.next;
    l.ring[n & l.mask] = (ticks << 16) | code;
    l.next = n + 1;
    gHeader->lanes[lane].next = n + 1;
    gHeader->lanes[lane].vblank = *uncached(&gVblankCount);
    asm volatile("ldc %0, sr" : : "r"(sr));
}

// Master cycles a traceBegin takes, 256 of them into ring.
static uint32_t eventCycles(uint32_t* ring)
{
    Lane saved = gLanes[TRACE_MASTER];
    bool on = gTraceOn;
    gLanes[TRACE_MASTER].ring = ring;
    gLanes[TRACE_MASTER].mask = 255;
    gLanes[TRACE_MASTER].next = 0;
    gTraceOn = true;
    uint32_t t0 = timerTicks();
    for (int32_t i = 0; i < 256; i++) {
        traceBegin(TRACE_MASTER, TR_UPDATE);
    }
    uint32_t ticks = (timerTicks() - t0) & 0xFFFF;
    gLanes[TRACE_MASTER] = saved;
    gTraceOn = on;
    memset(gHeader, 0, sizeof(TraceHeader));
    return ticks * 128 / 256;
}

static volatile uint32_t gSyncGo, gSyncSlave;

static void syncTask()
{
    while (!*uncached(&gSyncGo));
    *uncached(&gSyncSlave) = timerTicks();
}

// The slave reads its count as soon as it sees that the master has read its
// own: the least difference of a few tries is the offset, to a tick.
void traceInit()
{
    uint32_t first = 0;
    int32_t least = 0x7FFF;
    for (int32_t i = 0; i < 8; i++)
    {
        *uncached(&gSyncGo) = 0;
        slaveRun(syncTask);
        for (volatile int32_t d = 0; d < 1000; d++);   // until it polls
        uint32_t master = timerTicks();
        *uncached(&gSyncGo) = 1;
        slaveWait();
        uint32_t offset = (*uncached(&gSyncSlave) - master) & 0xFFFF;
        if (i == 0) {
            first = offset;
        }
        int32_t lag = int16_t(offset - first);
        if (lag < least) {
            least = lag;
        }
    }
    gSlaveOffset = (first + least) & 0xFFFF;
    crashLog("TRSYNC", gSlaveOffset);

    // what an event costs the master, its time read and stores (traceBegin):
    // into a ring in low work RAM (empty at boot), then in the area
    crashLog("TRLW", eventCycles((uint32_t*)0x00280000));
    crashLog("TRV2", eventCycles((uint32_t*)TRACE_AREA));
}

static uint32_t gAreaStart, gAreaEnd;  // traceLevel's; 0 before a level
static uint32_t gGeneration;    // traceGeneration's

void traceLevel(const void* start, const void* end)
{
    gAreaStart = uintptr_t(start);
    gAreaEnd = uintptr_t(end);
    traceStop();
    uint32_t base = gAreaStart;
    const uint32_t placeCount = gAreaEnd - base >= 0x8000 ? TRACE_PLACES : TRACE_PLACES_FEW;
    const uint32_t placeBytes = placeCount * sizeof(TracePlace);
    uint32_t total = 0;
    for (int32_t i = 0; i < TRACE_LANES; i++) {
        total += kRingSize[i];
    }
    // the rings with the profile's blocks, else without them
    uint32_t profileBytes = 0;
    int32_t room = 0, shift = 0;
    for (int32_t withProfile = 1; withProfile >= 0; withProfile--)
    {
        profileBytes = withProfile ? (traceProfileCount() * sizeof(uint16_t) + 3) & ~3 : 0;
        room = int32_t(gAreaEnd - base - sizeof(TraceArea) - placeBytes - profileBytes) / 4;  // ring events
        shift = 0;
        while (room >= 0 && total >> shift > uint32_t(room)) {
            shift++;
        }
        gProfileRoom = withProfile;
        if (room >= 0 && (kRingSize[TRACE_DSP] >> shift) >= TRACE_RING_MIN)
            break;
    }
    if (room < 0 || (kRingSize[TRACE_DSP] >> shift) < TRACE_RING_MIN)
    {
        crashLog("TRACE", 0);
        return;
    }

    TraceArea* area = (TraceArea*)base;
    memset(area, 0, sizeof(TraceArea) + placeBytes + profileBytes);
    gPlaces = (TracePlace*)(area + 1);
    gPlaceCount = placeCount;
    memset(gHeader, 0, sizeof(TraceHeader));
    gHeader->slaveOffset = gSlaveOffset;
    gHeader->profile = uint32_t(gPlaces + placeCount);
    gHeader->profileBlocks = gProfileRoom ? traceProfileCount() : 0;
    gHeader->places = uint32_t(gPlaces);
    gHeader->placeCount = placeCount;
    gPlaceNext = 0;
    uint32_t* ring = (uint32_t*)(uintptr_t(gPlaces + placeCount) + profileBytes);
    for (int32_t i = 0; i < TRACE_LANES; i++)
    {
        uint32_t size = kRingSize[i] >> shift;
        gLanes[i].ring = ring;
        gLanes[i].mask = size - 1;
        gLanes[i].next = 0;
        gHeader->lanes[i].ring = uint32_t(ring);
        gHeader->lanes[i].size = size;
        ring += size;
    }
    gHeader->magic = TRACE_MAGIC;
    crashLog("TRACE", kRingSize[0] >> shift);
    gArea = area;
    gGeneration++;
    traceSetMode(gMode);
}

void traceStop()
{
    gArea = nullptr;
    traceSetMode(gMode);
}

void traceMove(const void* start, const void* end)
{
    gAreaStart = uintptr_t(start);
    gAreaEnd = uintptr_t(end);
}

void traceResume()
{
    if (gAreaEnd) {
        traceLevel((const void*)gAreaStart, (const void*)gAreaEnd);
    }
}

uint16_t* traceProfileBlocks()
{
    return gArea && gProfileRoom ? (uint16_t*)(gPlaces + gPlaceCount) : nullptr;
}

char* traceText()
{
    return gArea ? gArea->text : nullptr;
}

uint32_t traceGeneration()
{
    return gGeneration;
}

static const char kLetters[] = TRACE_LETTERS;
static_assert(sizeof(kLetters) == TR_ID_COUNT + 1, "a letter for each id");

// The page's lanes in order: the master, the slave, the DSP's runs for each,
// then the interrupts' (VDP1's and the vblanks).
static const uint8_t kGroup[TRACE_LANES] = { 0, 3, 1, 2 };

#define PLAY_LOOKAHEAD  (FRAME_TICKS * 2)   // past the frame's end, for the ends of its spans

static bool detailId(uint32_t id)
{
    return id == TR_OBJECTS || id == TR_ITEM;
}

static uint32_t laneEvent(int32_t lane, uint32_t n)
{
    const uint32_t* ring = gLanes[lane].ring;
    if (slaveLane(lane)) {
        ring = uncached(ring);
    }
    return ring[n & gLanes[lane].mask];
}

// An event's 16-bit time on the master's clock.
static uint32_t laneTicks(int32_t lane, uint32_t e)
{
    uint32_t t = e >> 16;
    return slaveLane(lane) ? (t - gSlaveOffset) & 0xFFFF : t;
}

static void advance(int32_t lane, Cursor &c)
{
    uint32_t was = laneTicks(lane, laneEvent(lane, c.n));
    c.n++;
    c.t += (laneTicks(lane, laneEvent(lane, c.n)) - was) & 0xFFFF;
}

// The lane's first event at or after t, from c (its end if none).
static Cursor seek(int32_t lane, Cursor c, int32_t t)
{
    uint32_t written = gArea->play.written[lane];
    while (c.n < written && c.t < t)
    {
        if (c.n + 1 == written)
        {
            c.n = written;
            break;
        }
        advance(lane, c);
    }
    return c;
}

static bool frameStart(uint32_t n)
{
    return ((laneEvent(TRACE_MASTER, n) >> 8) & 0xFF) == (TR_TICK_WAIT | TRACE_END);
}

// The master's next frame start (its end of TR_TICK_WAIT) after c, or false.
static bool nextFrame(Cursor &c)
{
    uint32_t written = gArea->play.written[TRACE_MASTER];
    while (c.n + 1 < written)
    {
        advance(TRACE_MASTER, c);
        if (frameStart(c.n))
            return true;
    }
    return false;
}

// Ticks of 128 cycles at 28.636 MHz in tenths of a millisecond, to 7 parts
// in a million: frames seconds apart line up to the tenth.
static uint32_t tenthsOf(uint32_t ticks)
{
    return uint32_t((uint64_t(ticks) * 46870 + (1 << 19)) >> 20);
}

// ... from a frame's start, at most 999.
static uint32_t tenths(int32_t ticks)
{
    if (ticks <= 0)
        return 0;
    uint32_t v = tenthsOf(ticks);
    return v < 999 ? v : 999;
}

static void show(TracePlay &p, int32_t start, uint32_t id, uint8_t group, int32_t begin, int32_t end, bool open)
{
    if (p.count == PLAY_EVENTS)
    {
        p.dropped++;
        return;
    }
    Shown &s = p.shown[p.count++];
    s.begin = tenths(begin - start);
    s.end = open ? 999 : tenths(end - start);
    s.letter = kLetters[id];
    s.group = group;
}

// The spans of a lane that begin in the frame from start to end, with their
// ends (later, perhaps), and its moments; VDP1's plots and ends gathered.
static void collect(TracePlay &p, int32_t lane, int32_t start, int32_t end, int32_t* plots, int32_t &plotCount,
                    int32_t* drawn, int32_t &drawnCount)
{
    struct { uint32_t id; int32_t t; } open[TRACE_DEPTH];
    int32_t depth = 0;
    uint32_t written = p.written[lane];
    Cursor c = p.at[lane];
    Cursor next = c;
    bool nextFound = false;
    while (c.n < written)
    {
        int32_t t = c.t;
        if (t >= end)
        {
            if (!nextFound)
            {
                next = c;
                nextFound = true;
            }
            // VDP1 may finish the frame's list well into the next
            if ((depth == 0 && lane != TRACE_IRQ) || t >= end + PLAY_LOOKAHEAD)
                break;
        }

        uint32_t code = (laneEvent(lane, c.n) >> 8) & 0xFF;
        uint32_t id = code & ~TRACE_END;
        if (id >= TR_FIRST_MOMENT)
        {
            if (id == TR_PLOT && t < end && plotCount < PLAY_PLOTS) {
                plots[plotCount++] = t;
            } else if (id == TR_DRAWN && drawnCount < PLAY_PLOTS) {
                drawn[drawnCount++] = t;
            } else if (id == TR_SHOWN && t < end) {
                show(p, start, id, kGroup[TRACE_IRQ], t, t, false);
            }
        }
        else if (code & TRACE_END)
        {
            int32_t found = depth - 1;
            while (found >= 0 && open[found].id != id) {
                found--;
            }
            while (found >= 0 && depth > found)
            {
                depth--;
                if (kLetters[open[depth].id] != '.') {
                    show(p, start, open[depth].id, kGroup[lane], open[depth].t, t, false);
                }
            }
        }
        else if (t < end && depth < TRACE_DEPTH)
        {
            open[depth].id = id;
            open[depth].t = t;
            depth++;
        }

        if (c.n + 1 == written)
        {
            c.n = written;
            break;
        }
        advance(lane, c);
    }
    while (depth > 0)
    {
        depth--;
        if (kLetters[open[depth].id] != '.') {
            show(p, start, open[depth].id, kGroup[lane], open[depth].t, 0, true);
        }
    }
    p.at[lane] = nextFound ? next : c;
}

// Fixed-width decimal digits.
static char* digits(char* p, uint32_t value, int32_t width)
{
    for (int32_t i = width - 1; i >= 0; i--)
    {
        p[i] = '0' + value % 10;
        value /= 10;
    }
    return p + width;
}

// The row padded with spaces, and its last character checks it: the sum of
// each character's code times its column (from 1), mod 36, as 0-9 A-Z.
static void rowCheck(char* row)
{
    uint32_t sum = 0;
    bool end = false;
    for (int32_t i = 0; i < OVERLAY_COLUMNS - 1; i++)
    {
        end = end || !row[i];
        if (end) {
            row[i] = ' ';
        }
        sum += uint8_t(row[i]) * uint32_t(i + 1);
    }
    row[OVERLAY_COLUMNS - 1] = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[sum % 36];
    row[OVERLAY_COLUMNS] = 0;
}

// The shown frame's events, as many as the page holds (the master's detail
// spans are left out first, the last first), and its rows.
void tracePlace(uint32_t room, int32_t x, int32_t y, int32_t z, uint16_t heading)
{
    if (!gTraceOn)
        return;
    TracePlace &e = gPlaces[gPlaceNext++ & (gPlaceCount - 1)];
    e.event = gLanes[TRACE_MASTER].next + 1;
    e.x = x;
    e.y = y;
    e.z = z;
    e.room = uint16_t(room);
    e.heading = heading;
}

// The place recorded in the frame from master event first to end, or NULL.
static const TracePlace* placeIn(uint32_t first, uint32_t end)
{
    for (uint32_t i = 0; i < gPlaceCount; i++)
    {
        const TracePlace &e = gPlaces[i];
        if (e.event && e.event - 1 >= first && e.event - 1 < end)
            return &e;
    }
    return nullptr;
}

static char* hexDigits(char* q, uint32_t value, int32_t width)
{
    for (int32_t d = width - 1; d >= 0; d--) {
        *q++ = "0123456789ABCDEF"[(value >> (d * 4)) & 15];
    }
    return q;
}

// The place row: P, the room, then X, Y, Z (Y signed, right-aligned) and the
// heading in hex.
static void placeRow(char* row, const TracePlace* place)
{
    memset(row, 0, OVERLAY_COLUMNS + 1);
    char* q = row;
    if (place)
    {
        *q++ = 'P';
        q = digits(q, place->room, 3);
        *q++ = ' ';
        *q++ = 'X';
        q = digits(q, uint32_t(place->x), 6);
        *q++ = ' ';
        *q++ = 'Y';
        uint32_t y = uint32_t(place->y < 0 ? -place->y : place->y);
        char field[7];
        digits(field, y, 6);
        int32_t lead = 0;
        while (lead < 5 && field[lead] == '0') {
            field[lead++] = ' ';
        }
        if (place->y < 0) {
            field[lead - 1] = '-';
        }
        memcpy(q, field, 6);
        q += 6;
        *q++ = ' ';
        *q++ = 'Z';
        q = digits(q, uint32_t(place->z), 6);
        *q++ = ' ';
        *q++ = 'H';
        hexDigits(q, place->heading, 4);
    }
    rowCheck(row);
}

static void composeFrame(TracePlay &p, int32_t start, int32_t end, const TracePlace* place)
{
    p.count = p.dropped = 0;
    int32_t plots[PLAY_PLOTS], drawn[PLAY_PLOTS];
    int32_t plotCount = 0, drawnCount = 0;
    for (int32_t lane = 0; lane < TRACE_LANES; lane++) {
        collect(p, lane, start, end, plots, plotCount, drawn, drawnCount);
    }
    for (int32_t i = 1; i < plotCount; i++)  // the master's and the interrupts' in time order
    {
        int32_t t = plots[i], k = i - 1;
        for (; k >= 0 && plots[k] > t; k--) {
            plots[k + 1] = plots[k];
        }
        plots[k + 1] = t;
    }
    for (int32_t i = 0, d = 0; i < plotCount; i++, d++)
    {
        while (d < drawnCount && drawn[d] <= plots[i]) {
            d++;
        }
        show(p, start, TR_PLOT, kGroup[TRACE_IRQ], plots[i], d < drawnCount ? drawn[d] : 0, d >= drawnCount);
    }

    int32_t room = PLAY_CELLS * PLAY_ROWS;
    for (int32_t pass = 0; pass < 2; pass++)
    {
        for (int32_t i = p.count - 1; i >= 0 && int32_t(p.count) > room; i--)
        {
            if (pass == 0 && !(p.shown[i].group == kGroup[TRACE_MASTER] &&
                               detailId(strchr(kLetters, p.shown[i].letter) - kLetters)))
                continue;
            memmove(p.shown + i, p.shown + i + 1, (p.count - i - 1) * sizeof(Shown));
            p.count--;
            p.dropped++;
        }
    }

    // by lane, then begin, a span before those inside it
    for (uint32_t i = 1; i < p.count; i++)
    {
        Shown s = p.shown[i];
        int32_t k = i - 1;
        while (k >= 0 && (p.shown[k].group > s.group ||
                          (p.shown[k].group == s.group && (p.shown[k].begin > s.begin ||
                                                           (p.shown[k].begin == s.begin && p.shown[k].end < s.end)))))
        {
            p.shown[k + 1] = p.shown[k];
            k--;
        }
        p.shown[k + 1] = s;
    }

    char* row = p.rows[0];
    memset(row, 0, sizeof(p.rows[0]));
    char* q = row;
    *q++ = 'F';
    q = digits(q, p.index, 3);
    *q++ = '/';
    q = digits(q, p.frames, 3);
    *q++ = ' ';
    *q++ = 'S';
    q = digits(q, tenthsOf(start - p.start), 7);
    *q++ = ' ';
    *q++ = 'L';
    q = digits(q, tenths(end - start), 3);
    *q++ = ' ';
    *q++ = 'E';
    q = digits(q, p.count, 3);
    *q++ = ' ';
    *q++ = 'D';
    q = digits(q, p.dropped, 3);
    if (p.tag)
    {
        *q++ = ' ';
        *q++ = 'C';
        digits(q, p.tag, 2);
    }
    rowCheck(row);

    for (int32_t r = 0; r < PLAY_ROWS; r++)
    {
        row = p.rows[r + 1];
        memset(row, 0, sizeof(p.rows[0]));
        q = row;
        for (int32_t c = 0; c < PLAY_CELLS; c++)
        {
            uint32_t i = r * PLAY_CELLS + c;
            if (i >= p.count)
                break;
            const Shown &s = p.shown[i];
            *q++ = s.letter;
            q = digits(q, s.begin, 3);
            q = digits(q, s.end, 3);
            *q++ = ' ';
        }
        rowCheck(row);
    }
    placeRow(p.rows[OVERLAY_ROWS - 1], place);
}

// From the first frame: the master's first end of TR_TICK_WAIT once every
// lane has events.
static void playFirst(TracePlay &p)
{
    p.frames = p.index = p.phase = 0;
    int32_t from = INT32_MIN;
    for (int32_t lane = 0; lane < TRACE_LANES; lane++) {
        if (p.first[lane].n < p.written[lane] && p.first[lane].t > from) {
            from = p.first[lane].t;
        }
    }
    p.frame = p.first[TRACE_MASTER];
    if (p.frame.n >= p.written[TRACE_MASTER])
        return;
    while (!frameStart(p.frame.n) || p.frame.t < from)
    {
        if (!nextFrame(p.frame))
            return;
    }
    p.start = p.frame.t;
    for (int32_t lane = 0; lane < TRACE_LANES; lane++) {
        p.at[lane] = seek(lane, p.first[lane], p.start);
    }
    for (Cursor c = p.frame; nextFrame(c);) {
        p.frames++;
    }
}

void tracePlayStart(int32_t tag)
{
    if (!gArea)
        return;
    gTraceOn = gTraceDetail = false;
    gArea->play.tag = tag;

    // each lane's events on the master's timeline: its last placed against
    // the master's last by the vblanks between them (a lane may have stopped
    // long before), then to the tick by its 16-bit time, then back by the
    // differences
    TracePlay &p = gArea->play;
    const TraceHeader* header = uncached(gHeader);
    uint32_t masterVblank = header->lanes[TRACE_MASTER].vblank;
    uint32_t ref = 0;
    for (int32_t lane = 0; lane < TRACE_LANES; lane++)
    {
        uint32_t written = slaveLane(lane) ? uncached(gLanes + lane)->next : gLanes[lane].next;
        uint32_t oldest = written - p.floor[lane] > gLanes[lane].mask ? written - gLanes[lane].mask : p.floor[lane];
        p.written[lane] = written;
        p.first[lane].n = oldest;
        p.first[lane].t = 0;
        if (oldest == written)
            continue;

        uint32_t last = laneTicks(lane, laneEvent(lane, written - 1));
        int32_t t = 0;
        if (lane == TRACE_MASTER) {
            ref = last;
        } else {
            int32_t guess = -int32_t((masterVblank - header->lanes[lane].vblank) * FRAME_TICKS / 2);
            t = guess + int16_t(last - ref - guess);
        }
        for (uint32_t n = written - 1; n > oldest; n--) {
            t -= (laneTicks(lane, laneEvent(lane, n)) - laneTicks(lane, laneEvent(lane, n - 1))) & 0xFFFF;
        }
        p.first[lane].t = t;
    }
    playFirst(p);
}

bool tracePlayFrame()
{
    if (!gArea)
        return true;
    TracePlay &p = gArea->play;
    if (!p.frames)
    {
        overlayRow(0, "trace: no frames (Trace off in the menu?)");
        overlayFrame();
        return true;
    }

    if (p.phase == 0)
    {
        Cursor end = p.frame;
        nextFrame(end);
        composeFrame(p, p.frame.t, end.t, placeIn(p.frame.n, end.n));
        p.frame = end;
    }

    // the header last, once the rest is up: a picture with it holds the
    // whole page
    for (int32_t r = 0; r < OVERLAY_ROWS; r++) {
        overlayRow(r, r == 0 && p.phase == 0 ? "" : p.rows[r]);
    }
    overlayFrame();

    if (++p.phase > PLAY_HOLD)
    {
        p.phase = 0;
        if (++p.index == p.frames)
        {
            playFirst(p);
            return true;
        }
    }
    return false;
}

void traceRestart()
{
    if (!gArea)
        return;
    TracePlay &p = gArea->play;
    for (int32_t lane = 0; lane < TRACE_LANES; lane++) {
        p.floor[lane] = slaveLane(lane) ? uncached(gLanes + lane)->next : gLanes[lane].next;
    }
}

void tracePlayStop()
{
    traceRestart();
    traceSetMode(gMode);
}

#endif
