// What a copy from low work RAM to high work RAM costs on the Saturn: a program of its own (make
// copybench) that times the ways the master CPU can make one and shows the results as one page of
// text to photograph. For room geometry kept in high work RAM only near the view (tools/roomstream.py).
//
// The first table is the rate, in microseconds a KB (the game's 28.6 MHz clock), over 16 KB copied
// 4 KB at a time: alone, beside the slave writing high work RAM flat out, beside the DSP's DMA reading
// high work RAM flat out, and beside both. The second is a whole copy of each size, alone, which shows
// what a copy costs before its first byte.
//
// loop      four longwords a pass, read and written through the cache (copy.s)
// memcpy    the C library's, which the game copies rooms with at level load
// dma       the SH-2's own DMA a longword at a time, the CPU's bus taken a transfer at a time (steal)
//           or for the whole copy (burst)
// dma16     the same in its 16-byte unit
// high-high the loop from high work RAM to high work RAM, for scale
//
// The third table is what the master's copying costs the slave: the slave's own work timed alone and
// while the master copies without a pause. "faces" is about what the game's face loops do (100 cycles
// a face, 3 of them stores), "writes" nothing but stores.
//
// After a row, B: what arrived was not what was sent, or a DMA never ended; S: the DSP stopped before
// the copy beside it did. While measuring, the screen names the way being timed.

#include <string.h>

#include "platform.h"
#include "hw.h"
#include "dsp.h"
#include "dma_dsp.h"

extern "C" void kCopyLongs(const void* src, void* dst, uint32_t longs);
extern "C" void kWriteLongs(void* p, uint32_t n);
extern "C" void kRegisters(uint32_t n);
extern "C" void kFaces(void* p, uint32_t n);

#define LOW_SOURCE      ((uint32_t*)0x00200000)     // 256 KB of it, walked so no copy finds its source cached
#define LOW_BYTES       0x40000
#define DSP_BUFFER      ((uint32_t*)0x06080000)
#define TARGET          ((uint32_t*)0x06090000)
#define SLAVE_BUFFER    ((uint32_t*)0x060A0000)
#define HIGH_SOURCE     ((uint32_t*)0x060B0000)
#define SLAVE_BYTES     0x10000
#define TOTAL_BYTES     0x4000
#define RATE_CHUNK      0x1000

#define DMAC_SAR0       (*(volatile uint32_t*)0xFFFFFF80)
#define DMAC_DAR0       (*(volatile uint32_t*)0xFFFFFF84)
#define DMAC_TCR0       (*(volatile uint32_t*)0xFFFFFF88)
#define DMAC_CHCR0      (*(volatile uint32_t*)0xFFFFFF8C)
#define DMAC_DRCR0      (*(volatile uint8_t*)0xFFFFFE71)
#define DMAC_DMAOR      (*(volatile uint32_t*)0xFFFFFFB0)
#define CHCR_DEST_INC   0x4000
#define CHCR_SRC_INC    0x1000
#define CHCR_LONGS      0x0800
#define CHCR_16_BYTES   0x0C00
#define CHCR_AUTO       0x0200
#define CHCR_BURST      0x0010
#define CHCR_END        0x0002
#define CHCR_ENABLE     0x0001
#define DMAOR_ENABLE    0x0001

static bool gBad;

// --- the ways to copy --------------------------------------------------------

typedef void (*Copy)(const uint32_t* src, uint32_t* dst, uint32_t bytes);

static void copyLoop(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    kCopyLongs(src, dst, bytes / 4);
}

static void copyMemcpy(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    memcpy(dst, src, bytes);
}

static void dmac(const uint32_t* src, uint32_t* dst, uint32_t bytes, uint32_t mode)
{
    (void)DMAC_CHCR0;
    DMAC_CHCR0 = 0;                     // off, its end flag cleared
    DMAC_SAR0 = uintptr_t(src);
    DMAC_DAR0 = uintptr_t(dst);
    DMAC_TCR0 = bytes / 4;              // longwords in the 16-byte unit too
    DMAC_DRCR0 = 0;
    (void)DMAC_DMAOR;
    DMAC_DMAOR = DMAOR_ENABLE;          // its error flags cleared
    DMAC_CHCR0 = CHCR_DEST_INC | CHCR_SRC_INC | CHCR_AUTO | CHCR_ENABLE | mode;
    uint32_t polls = 0;
    while (!(DMAC_CHCR0 & CHCR_END))
    {
        if (++polls > 200000)
        {
            gBad = true;
            break;
        }
    }
    DMAC_CHCR0 = 0;
}

static void copyDmaSteal(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    dmac(src, dst, bytes, CHCR_LONGS);
}

static void copyDmaBurst(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    dmac(src, dst, bytes, CHCR_LONGS | CHCR_BURST);
}

static void copyDma16Steal(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    dmac(src, dst, bytes, CHCR_16_BYTES);
}

static void copyDma16Burst(const uint32_t* src, uint32_t* dst, uint32_t bytes)
{
    dmac(src, dst, bytes, CHCR_16_BYTES | CHCR_BURST);
}

// --- the others on the bus ---------------------------------------------------

static volatile uint32_t gSlaveStop;

static void slaveLoad(void*)
{
    while (!*uncached(&gSlaveStop)) {
        kWriteLongs(SLAVE_BUFFER, SLAVE_BYTES / 4);
    }
}

static void slaveLoadStart()
{
    *uncached(&gSlaveStop) = 0;
    slaveRun(slaveLoad, nullptr);
}

static void slaveLoadStop()
{
    *uncached(&gSlaveStop) = 1;
    slaveWait();
}

// The DSP reading 64 longwords at a time from high work RAM, for about 70 ms: longer than any copy
// timed beside it. It is left to end by itself, as a DSP stopped inside a transfer is untried.
static void dspStreamStart()
{
    const uint32_t md0[3] = { 16384, dspAddress(DSP_BUFFER), 64 };
    dspWrite(0, 0, md0, 3);
    dspStart(DMA_DSP_READ);
}

static bool gStreamShort;

// The stream's end waited for off the bus; one that ended before now was too short for its copy.
static void dspStreamEnd()
{
    if (!dspBusy()) {
        gStreamShort = true;
    }
    while (dspBusy())
    {
        kRegisters(64);
        cycles();
    }
}

// --- the timing --------------------------------------------------------------

static uint32_t gWalk;

// The next bytes of the low source no copy has read lately.
static const uint32_t* source(bool high, uint32_t bytes)
{
    if (high)
        return HIGH_SOURCE;
    if (gWalk + bytes > LOW_BYTES) {
        gWalk = 0;
    }
    const uint32_t* p = (const uint32_t*)((const uint8_t*)LOW_SOURCE + gWalk);
    gWalk += bytes;
    return p;
}

static void check(const uint32_t* src, uint32_t bytes)
{
    const uint32_t* dst = uncached(TARGET);
    for (uint32_t i = 0; i < bytes / 4; i++)
    {
        if (dst[i] != uncached(src)[i]) {
            gBad = true;
        }
    }
    for (uint32_t i = 0; i < bytes / 4; i++) {
        uncached(TARGET)[i] = 0;
    }
}

// Cycles for TOTAL_BYTES in copies of chunk bytes; timed over 32 bits with wraps counted between the
// copies (the rate table), or by the timer's 16 bits alone, nothing between the copies (the sizes).
static uint32_t timeCopies(Copy copy, bool high, uint32_t chunk, bool counted)
{
    const uint32_t* src = source(high, TOTAL_BYTES);
    uint32_t taken;
    if (counted)
    {
        uint32_t t0 = cycles();
        for (uint32_t o = 0; o < TOTAL_BYTES; o += chunk)
        {
            copy(src + o / 4, TARGET + o / 4, chunk);
            cycles();
        }
        taken = cycles() - t0;
    }
    else
    {
        uint32_t t0 = ticks();
        for (uint32_t o = 0; o < TOTAL_BYTES; o += chunk) {
            copy(src + o / 4, TARGET + o / 4, chunk);
        }
        taken = ((ticks() - t0) & 0xFFFF) * TICK_CYCLES;
    }
    check(src, TOTAL_BYTES);
    return taken;
}

// --- the page ----------------------------------------------------------------

static char gRows[TEXT_ROWS][TEXT_COLUMNS + 1];
static int32_t gRowCount;

static void add(const char* text)
{
    if (gRowCount >= TEXT_ROWS)
        return;
    char* row = gRows[gRowCount++];
    int32_t i = 0;
    for (; i < TEXT_COLUMNS && text[i]; i++) {
        row[i] = text[i];
    }
    row[i] = 0;
}

static char* put(char* p, const char* s)
{
    while (*s) {
        *p++ = *s++;
    }
    *p = 0;
    return p;
}

static char* pad(char* line, char* p, int32_t column)
{
    while (p < line + column) {
        *p++ = ' ';
    }
    *p = 0;
    return p;
}

// "12.3", right-aligned
static char* putTenths(char* p, uint32_t tenths, int32_t width)
{
    char digits[12];
    int32_t n = 0;
    digits[n++] = '0' + tenths % 10;
    digits[n++] = '.';
    uint32_t whole = tenths / 10;
    do
    {
        digits[n++] = '0' + whole % 10;
        whole /= 10;
    } while (whole);
    for (int32_t i = n; i < width; i++) {
        *p++ = ' ';
    }
    while (n) {
        *p++ = digits[--n];
    }
    *p = 0;
    return p;
}

// Cycles as tenths of a microsecond at 28.636 MHz.
static uint32_t microTenths(uint32_t cycles)
{
    return cycles * 1000 / 2864;
}

struct Way
{
    const char* name;
    Copy copy;
    bool high;
};

static const Way kWays[] = {
    { "loop", copyLoop, false },
    { "memcpy", copyMemcpy, false },
    { "dma steal", copyDmaSteal, false },
    { "dma burst", copyDmaBurst, false },
    { "dma16 steal", copyDma16Steal, false },
    { "dma16 burst", copyDma16Burst, false },
    { "high-high", copyLoop, true },
};

static void rateRows()
{
    add("us a KB, the master copying, beside");
    add("              alone  slave    dsp    all");
    for (const Way& way : kWays)
    {
        gBad = gStreamShort = false;
        textRow(2, way.name);
        uint32_t v[4];
        v[0] = timeCopies(way.copy, way.high, RATE_CHUNK, true);

        slaveLoadStart();
        v[1] = timeCopies(way.copy, way.high, RATE_CHUNK, true);
        slaveLoadStop();

        dspStreamStart();
        v[2] = timeCopies(way.copy, way.high, RATE_CHUNK, true);
        dspStreamEnd();

        slaveLoadStart();
        dspStreamStart();
        v[3] = timeCopies(way.copy, way.high, RATE_CHUNK, true);
        dspStreamEnd();
        slaveLoadStop();

        char line[64];
        char* p = pad(line, put(line, way.name), 12);
        for (uint32_t cycles : v) {
            p = putTenths(p, microTenths(cycles) / (TOTAL_BYTES / 1024), 7);
        }
        if (gBad || gStreamShort) {
            put(p, gBad ? " B" : " S");
        }
        add(line);
    }
}

static void sizeRows()
{
    static const uint32_t sizes[4] = { 256, 1024, 4096, 16384 };
    add("us a copy, alone, of");
    add("                256     1K     4K    16K");
    for (const Way& way : kWays)
    {
        if (way.copy == copyDmaSteal)
            continue;
        gBad = false;
        textRow(3, way.name);
        char line[64];
        char* p = pad(line, put(line, way.name), 12);
        for (uint32_t size : sizes) {
            p = putTenths(p, microTenths(timeCopies(way.copy, way.high, size, false)) / (TOTAL_BYTES / size), 7);
        }
        if (gBad) {
            put(p, " B");
        }
        add(line);
    }
}

// The slave's work, timed by its own timer.
struct SlaveWork
{
    bool writes;
    volatile uint32_t cycles;
    volatile uint32_t done;
};

static SlaveWork gWork;

static void slaveWork(void* arg)
{
    SlaveWork* work = (SlaveWork*)arg;
    uint32_t t0 = ticks();
    if (work->writes) {
        kWriteLongs(SLAVE_BUFFER, 2048);
    } else {
        kFaces(SLAVE_BUFFER, 150);
    }
    *uncached(&work->cycles) = ((ticks() - t0) & 0xFFFF) * TICK_CYCLES;
    *uncached(&work->done) = 1;
}

// Cycles the slave's work takes while the master copies by copy (nullptr: stays off the bus).
static uint32_t slaveBeside(bool writes, Copy copy)
{
    gWork.writes = writes;
    *uncached(&gWork.done) = 0;
    cachePurge();
    slaveRun(slaveWork, &gWork);
    while (!*uncached(&gWork.done))
    {
        if (copy) {
            copy(source(false, RATE_CHUNK), TARGET, RATE_CHUNK);
        } else {
            kRegisters(64);
        }
        cycles();
    }
    slaveWait();
    return *uncached(&gWork.cycles);
}

static void slaveRows()
{
    add("us of the slave's work, the master");
    add("              alone   loop  burst 16steal");
    static const Copy copies[4] = { nullptr, copyLoop, copyDmaBurst, copyDma16Steal };
    for (int32_t writes = 0; writes < 2; writes++)
    {
        textRow(4, writes ? "slave writes" : "slave faces");
        char line[64];
        char* p = pad(line, put(line, writes ? "writes" : "faces"), 12);
        for (Copy copy : copies) {
            p = putTenths(p, microTenths(slaveBeside(writes, copy)), 7);
        }
        add(line);
    }
}

int main()
{
    platformInit();
    textClear();
    textRow(0, "COPY BENCH  measuring...");

    for (uint32_t i = 0; i < LOW_BYTES / 4; i++) {
        LOW_SOURCE[i] = i * 0x9E3779B1u + 0x12345;
    }
    for (uint32_t i = 0; i < TOTAL_BYTES / 4; i++) {
        HIGH_SOURCE[i] = ~(i * 0x9E3779B1u);
    }
    dspLoad(dma_dsp, DMA_DSP_COUNT);

    add("COPY BENCH  low RAM to high RAM");
    add("(microseconds; B or S after a row = bad)");
    rateRows();
    add("");
    sizeRows();
    add("");
    slaveRows();

    textClear();
    for (int32_t r = 0; r < gRowCount; r++) {
        textRow(r, gRows[r]);
    }
    while (1);
}
