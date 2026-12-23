# Many Mednafens at once

What a script that starts Mednafens needs so that they run at full speed and don't crash. Measured on 2026-12-22 on a
13600K (14 cores, 20 threads, 32 GB).

## Hidden windows: Windows slows them down

Windows runs a program that shows no window at a low clock and ignores its 1 ms timer. A hidden Mednafen then plays two
to two and a half times slower and takes 45 to 60 s to start, not 11.

- `medguard.guard()` switches this off for every Mednafen it is given (`full_speed(proc)`), so whatever starts through
  `capture.Mednafen` has it already.
- A script that starts Mednafen itself calls `medguard.full_speed(proc)` right after its `Popen`. It works with any
  Mednafen, and on one that is already running, from the process that started it.
- In a tree without it, copy `full_speed` from this branch's `tools/medguard.py`. It needs nothing but `ctypes`.

## Crashes with code 3221226356 (C0000374, a damaged heap)

All five seen on 2026-12-22 were the everyday `mednafen.exe` with `-cd.image_memcache 0`, which reads the disc from the
drive as it goes. Its disc thread and its emulator thread then pass each other messages that held a `std::string`. The
compiler it is built with (gcc 4.9.4, thread model single) counts a string's owners without atomics, so two threads can
free the same one. That is read from the code; the crash itself was not caught in a debugger.

- Fixed in the emulator's branch `fast-soak` (`src/cdrom/CDInterface_MT.h`, `.cpp`): the message holds a plain `char`
  array. No crash of a fixed build has been seen.
- With the everyday emulator, leave `-cd.image_memcache` at 1. It costs about 500 MB for each emulator.
- To have the fix elsewhere, take those two files from commit `e9befbf` of the emulator and build.

## The emulator for soaks

The main checkout's `tools/mednafen/mednafen_pgo.exe`, built there by `build_fast_wsl.sh`, then `build_pgo_wsl.sh`.

- `draw last N` draws only the last N frames of each `frame_advance` or `run_to_frame`; `draw all` goes back. A third of
  a Mednafen's work was drawing frames nobody looked at. A screenshot of a frame that wasn't drawn answers an error.
- `capture.Mednafen(..., soak=True)` uses it, with the disc read from the drive (about 200 MB each, not 690) and at a
  priority below other work. `MEDNAFEN_SOAK` names another one.
- It plays the same as the everyday one: all RAM, video memory, cycle count and picture were equal at every look, on
  stretches of four levels and all of Qualopec (63,500 vertical blanks, a look every 500). States saved by the everyday emulator load in it and play on the same. A state still wants
  the `ss.dbg_cem` setting it was saved under.

## The whole game

`tools/perfsoak.py run DISC CHAIN.rpl NAME` plays all fifteen levels at once. Each saves itself every 7,200 vertical
blanks; `--resume` goes on with a run that was stopped, and a level whose Mednafen crashed goes on from its save by
itself. A level taken up again plays the same game: every frame at the same tick, none longer or shorter by a vertical
blank. Its times are not exact to the last digit: in a test of 4,009 frames, 1,540 after the save were off, on average
by nothing, at the most by 0.34 ms. For two runs to be compared to the hundredth of a ms, play both unbroken.

| at once | game ticks a second, all together |
|---:|---:|
| 2 | 123 |
| 4 | 232 |
| 8 | 384 |
| 15 | 484 |

Seven other Mednafens were running during these, each count timed for 12 s, with every core in use and the
instruction cache not modelled. The bot's chain is 1,215,004 ticks.

## Leaving the PC usable

The runs above took the PC from everything else, even at low priority. So `perfsoak.py run` keeps off the four fastest
cores altogether (`--free-cores`), starts a level only while 5 GB of memory would be left (`--free-memory`), and its
Mednafens give way to other work on the remaining cores. On the 13600K those are two fast cores and the eight slow ones.
With the instruction cache modelled and another project's seven workers on the same cores:

| at once | game ticks a second, all together |
|---:|---:|
| 8 | 205 |
| 12 | 186 |

So 8 is the default. The whole game took 1 hour 56 minutes on 2026-12-22 (175 ticks a second), with that other project
and one to three other Mednafens going; no level crashed or had to be taken up again. A normal program's waits and work took as long as
with nothing running.

    python -I tools/perfsoak.py stop NAME

saves every level and ends the run, in 7 s in the trial with 8 levels; `run ... NAME --resume` goes on.

A script of one's own that keeps to some cores must also call `medguard.full_speed()` for itself. Windows puts hidden
programs on the slow cores, and one behind other work there may not run at all while they are full.
