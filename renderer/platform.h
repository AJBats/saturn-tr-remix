// What the renderer needs of the Saturn, which each program it runs in (the
// lab, the game) provides: the CPUs' timers, their caches, the SCU's DMA to
// VDP1 VRAM, the DSP's end interrupt, the slave CPU.
#ifndef RENDER_PLATFORM_H
#define RENDER_PLATFORM_H

#include <stdint.h>

// The frame's lines, 224 or 240: the program's display mode (the game's
// saturn/system.h). The assembly has them where renderer/resfix.inc records.
extern "C" int32_t gFrameHeight;

// This CPU's free-running timer, 16 bits at the program's rate, and the SH-2
// cycles between two of its readings (a span shorter than its wrap).
uint32_t ticks();
uint32_t ticksCycles(uint32_t t0, uint32_t t1);

// The same memory through the cache-through mirror.
template <typename T>
inline T* uncached(T* p)
{
    return (T*)(uintptr_t(p) | 0x20000000);
}

// Drops this CPU's cached copies of memory: all of it, or of size bytes from p.
void cachePurge();

inline void cacheDrop(const void* p, uint32_t size)
{
    for (uintptr_t a = uintptr_t(p) & ~15u; a < uintptr_t(p) + size; a += 16) {
        *(volatile uint32_t*)(a | 0x40000000) = 0;  // the cache's associative purge
    }
}

// size bytes (not 0: the SCU's count of 0 is its most) from src (high work
// RAM: the SCU's DMA can't read low) to VDP1 VRAM at offset vram by the SCU's
// level 0 DMA, once the copy before has ended; dmaWait waits for the last.
void dmaToVdp1(const void* src, uint32_t vram, uint32_t size);
void dmaWait();

// The DSP's ends: a program ending with ENDI raises the SCU's DSP end
// interrupt, whose handler on the master notes the master's tick.
// dspEndsClear forgets those noted; dspEnds copies up to max of them, the
// first first: how many there were.
void dspEndsClear();
uint32_t dspEnds(uint32_t* ends, uint32_t max);
// A DSP run just started on this CPU (0 the rooms', 1 the meshes'): its end
// interrupt puts the run on the trace (HW_LOG), the two ends together.
#ifdef HW_LOG
void dspRunBegun(uint32_t kind);
#else
inline void dspRunBegun(uint32_t) {}
#endif

// A stage of the frame (frame.h FrameStage) begun and ended, on the CPU that
// runs it: for a timeline of the frame (the game's HW_LOG trace).
void stageBegin(uint32_t stage);
void stageEnd(uint32_t stage);

// A tick of the slave's timer as the master's reads at that moment (both
// count the same clock, started apart: the gap measured at start-up).
uint32_t slaveTickOnMaster(uint32_t tick);

// Starts task(arg) on the slave; the previous one must have returned.
void slaveRun(void (*task)(void*), void* arg);
void slaveWait();
bool slaveDone();

// Between polls of what another unit writes (the other CPU, the DSP): a
// while off the bus they share. The count stays in a register: the SH-2's
// cache writes through, so a counter in memory would be on the bus all along.
inline void busPause()
{
    for (int32_t i = 0; i < 32; i++) {
        asm volatile("nop");
    }
}

// Claims *p (uncached) for this CPU: true if neither had (TAS.B, atomic
// between the two on the Saturn: saturn/synctest.cpp).
inline bool tasClaim(volatile uint8_t* p)
{
    uint32_t t;
    asm volatile("tas.b @%1\n\tmovt %0" : "=r"(t) : "r"(p) : "t", "memory");
    return t;
}

#endif
