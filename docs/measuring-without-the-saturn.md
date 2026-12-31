# Judging speed without the Saturn

What Mednafen can say about the Saturn's speed, checked 2026-12-21 against the Saturn's own saved reports: 27 measuring
discs (`make MEASURE=1`, the release's exact layout), 9 builds from d073e9d to 7013d02, held scenes at 30 fps, the same
disc on both. The Saturn then ran fifteen new pairs of builds, priced in Mednafen first ("Put to the test" below).

## What was wrong with Mednafen

With both caches emulated in full (`ss.dbg_cem full`), its CPUs run about 8.7% (master) and 9.5% (slave) fast for this
game, nearly the same at the ledge, Midas's garden, the Colosseum and the Cistern's balcony. Why isn't known: a longer
line fill alone doesn't fit, the share needed at three spots being 0.60, 0.72 and 0.90 of one price.

The Cistern looked like an exception (slave work 15.8 ms, the Saturn's 24.3). It isn't one. The slave starts the next
frame's rooms in the time it has over, and that work isn't in the count; a CPU a little too fast has more time over, so it
leaves more out. With the CPUs slowed the count comes to 25.0.

The fork `mednafen_sat` (branch `sat-cost`) has `ss.sh2.cost.slow` and `slow_slave`. 1350 and 1380 were set from three
discs (main17's garden and arena, pin's ledge); the other 24 were not used in setting them.

## How near it comes

| | slowed Mednafen less the Saturn |
|---|---|
| ledge, garden, arena, balcony | master 0.01 to 0.07 ms low, slave within 0.06 |
| Cistern (`cistern`, room 99) | master 0.60 to 0.71 ms low, slave 0.64 to 0.69 high; the two together within 0.09 |
| one build to the next, 42 changes | middle error 0.02 ms, worst 0.11 (at the Cistern) |

The changes ran from -0.55 to +0.97 ms. Every one of 0.1 ms or more had the right sign.

## Put to the test

2026-12-21 and 22: each pair measured in the slowed Mednafen, then on the Saturn. New build less old, ms, Mednafen / Saturn:

| pair | view | master | slave |
|---|---|---|---|
| draw-halves, prediction written down first | ledge | -0.59 / -0.69 | -0.43 / -0.35 |
| | Cistern | -0.66 / -0.77 | -0.14 / -0.21 |
| draw-halves, its first step alone | ledge | -0.30 / -0.42 | -0.19 / -0.12 |
| | Cistern | -0.17 / -0.29 | -0.02 / -0.06 |
| draw-halves, its first two steps | ledge | -0.37 / -0.51 | -0.29 / -0.21 |
| | Cistern | -0.35 / -0.44 | -0.08 / -0.12 |
| ceiling-items | dry Cistern walkway | +0.29 / +0.18 | +0.10 / +0.15 |
| item-light | ledge | +0.20 / +0.21 | +0.21 / +0.22 |
| | Cistern | +0.09 / +0.06 | -0.05 / -0.06 |
| block-draw | Khamoon's block | -0.36 / -0.37 | +0.09 / +0.11 |
| | Khamoon's stack | +0.03 / -0.01 | +0.04 / +0.07 |
| | ledge | +0.07 / +0.11 | +0.02 / +0.05 |
| main aa2f69e less 4bae689 | ledge | -0.65 / -0.74 | -0.53 / -0.47 |
| | Cistern | -0.78 / -1.04 | -0.25 / -0.33 |
| block-draw | Atlantis alcove | +0.25 / +0.33 | **+0.60 / +0.02** |

The master is within 0.14 ms in fourteen pairs, and 0.26 out in one (the Cistern, one run each). The slave is within 0.09 in
fourteen. In the last, at the Atlantis alcove, the master waits 10 ms a frame
for VDP1 on the Saturn and none in satmodel.py, whose VDP1 is free, and the slave's count of work ahead goes with that wait.
Don't price the slave in Mednafen for a scene where the Saturn waits for VDP1.

**Totals don't carry to a view not checked on the Saturn.** At the dry walkway Mednafen's master was 0.93 ms high; at the
Atlantis alcove 0.74 low. Quote differences, never a total.

**A Saturn run can start out of step with VDP1.** One of the walkway's four runs of one disc read 1.2 ms more master work,
4 ms of waiting for VDP1 and 5.7 ms less to spare, and still held 30 fps. satqueue.py makes such a run again, and takes it
if the second is the same (the Atlantis alcove always is).

**The Cistern repeats to about 0.1 ms, not 0.01.** One disc's two runs there read 23.03 and 22.95. The other scenes' repeats
in step came within 0.01.

**Below 30 fps the MEASURE disc's master work is no measure of the CPU**: the wait for a late list is counted in it (Tihocan's
statue door: 47 ms, and 20 with VDP1's drawing left out).

## What to trust

| number | trust |
|---|---|
| CPU work, slowed Mednafen, MEASURE disc, new build less old | 0.2 ms or more: yes. 0.1 to 0.2: likely, a Saturn run settles it. Under 0.1: call it nothing |
| the same as a total | no, in any view: up to 0.9 ms out |
| CPU work, stock Mednafen | the difference, away from the Cistern (within 0.06 ms). At the Cistern no: one change read +0.64 where the Saturn had -0.34 |
| cache line fills | ranking layouts: about 0.47 ms a list for each 1,000 master fills at the ledge (8 builds, worst error 0.08) |
| one stage's time from a trace (HW_LOG) | about 10%, and another layout than the release's. The Saturn's own traces vary 0.06 ms run to run, 0.3 in one of ten |
| VDP1 time | no. Mednafen's calibrated VDP1 was 0.78 of the Saturn's over the whole game and 1.14 at the Colosseum; at Tihocan's statue ledge it said 41.4 ms, the Saturn 30.2 |
| whether a scene holds 30 fps, or play with creatures about | no. Not checked with the slowed CPUs |

Not checked either: a change that moves much work from one CPU to the other, SCU DMA or DSP work, the flooded hall (room 16).
The Saturn is still the last word on anything that ships.

## How

    MEASURE=1 REMIX=1 sh tools/hwtest.sh SPOT                  one disc for each build
    python -I tools/satmodel.py run FOLDER NAME                its numbers from the slowed Mednafen
    python -I tools/satqueue.py add FOLDER TAG --why WHY       the same disc lined up for the Saturn
    python -I tools/satqueue.py play | done                    someone is playing on the Saturn | has finished
    python -I tools/satqueue.py run [--then FOLDER]            all of them, about 3 minutes each, FOLDER's disc back on the card after

Runs of every project wait in one line for the Saturn (hw.py `lock_take`, `held`), first come, first served. Each run holds it for
itself alone, so between two of ours another project's run gets its turn. Every run copies its own disc and starts from power-off, so
what ran in between doesn't show in its numbers. `hw.py lock` says who has it and who waits; the record lies in the user's
own folder (`~/.saturn-rig-lock.json`), where every program sees the same one, and holds that older copies keep in %LOCALAPPDATA% count too. A Saturn that is on with nobody holding
it may be somebody's game: the line waits till it's off, unless the run that left it on is known to have died. A run that started a
game for somebody passes its hold on with `hw.lock_hand_over`. Tests, no Saturn needed: tools/test_turns.py, test_hw.py, test_satqueue.py.

VDP1's prices are 0 in satmodel.py: at the calibrated ones a list misses its vertical blank and the wait counts as
the master's work. Compare runs at one setting only.
