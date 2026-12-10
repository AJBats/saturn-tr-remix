// HW_LOG builds' debug pad on port 2: a menu of options to compare in game,
// and lines of frame statistics. The game as shipped has none of it.
#ifndef DEBUG_H
#define DEBUG_H

#include <stdint.h>

#ifdef HW_LOG
// Once a frame, before the game update: reads the debug pad.
void debugUpdate();

// The keys the game gets of the player's: none while the overlay's menu has the
// pad, only look while the view is frozen.
uint32_t debugGameKeys(uint32_t pressed);
#ifdef HW_LOOK
uint32_t debugLookTick(uint32_t pressed);    // a tick's keys, a test disc looking by itself
#endif

// Starts the measurement table's sampling profiler (debug.cpp).
void debugProfileInit();

// The overlay's playback page holds the game: the main loop skips the
// frame and gives the tick to tracePlayFrame.
bool debugHeld();
#if defined(HW_TRACE_AT) && defined(TICK_REPLAY)
extern bool gReplayTraced;      // saturn/main.cpp: the replay's samples done, the trace's playback to show
#endif
#ifdef TICK_REPLAY
extern bool gReplayLive;        // saturn/main.cpp: a replay's takeover done, the pad playing
#endif
void debugPlayFrame();

// Once a frame, after it is drawn and its plot asked for: notes its CPU time
// and where Lara stands, for the rows that show each frame's own numbers
// while that frame is on screen.
void debugFrameDone();

// The boot's test of how the CPUs can share work (synctest.cpp), shown on
// the stages page: counter adds lost by both CPUs without a lock (raw: must
// not be 0, or the test sees no race), with TAS.B and with a Peterson lock on
// uncached flags (both must be 0); messages read out of order (cached, after
// a line purge); tasks claimed twice or never under TAS, and how
// many each CPU took; GBR changing under a CPU. And the cycles each costs: an
// uncached access, an add under TAS alone, then under TAS and Peterson with
// both CPUs at it.
#ifdef SYNC_TEST
struct SyncResults
{
    uint32_t raw, tas, peterson, claim, claimMaster, claimSlave, order, gbr;
    uint32_t uncachedCycles, lockCycles, tasCycles, petersonCycles;
};
extern SyncResults gSync;
void debugSyncTest();
bool debugSyncKept();   // GBR still points at the master's CpuState
#endif

#endif

#endif
