# Judging speed without the Saturn

What Mednafen can say about the Saturn's speed, checked 2026-12-21 against the Saturn's own saved reports: 27 measuring
discs (`make MEASURE=1`, the release's exact layout), 9 builds from d073e9d to 7013d02, held scenes at 30 fps, the same
disc on both. No new Saturn run was made for this.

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

## What to trust

| number | trust |
|---|---|
| CPU work, slowed Mednafen, MEASURE disc, new build less old | 0.2 ms or more: yes. 0.1 to 0.2: likely, a Saturn run settles it. Under 0.1: call it nothing |
| the same at the Cistern | the difference only, never the total |
| CPU work, stock Mednafen | the difference, away from the Cistern (within 0.06 ms). At the Cistern no: one change read +0.64 where the Saturn had -0.34 |
| cache line fills | ranking layouts: about 0.47 ms a list for each 1,000 master fills at the ledge (8 builds, worst error 0.08) |
| one stage's time from a trace (HW_LOG) | about 10%, and another layout than the release's. The Saturn's own traces vary 0.06 ms run to run, 0.3 in one of ten |
| VDP1 time | no. Mednafen's calibrated VDP1 was 0.78 of the Saturn's over the whole game and 1.14 at the Colosseum |
| whether a scene holds 30 fps, or play with creatures about | no. Not checked with the slowed CPUs |

Not checked either: a change that moves much work from one CPU to the other, SCU DMA or DSP work, the flooded hall (room 16).
The Saturn is still the last word on anything that ships.

## How

    MEASURE=1 REMIX=1 sh tools/hwtest.sh SPOT                  one disc for each build
    python -I tools/satmodel.py run FOLDER NAME                its numbers from the slowed Mednafen
    python -I tools/satqueue.py add FOLDER TAG --why WHY       the same disc lined up for the Saturn
    python -I tools/satqueue.py play | done                    someone is playing on the Saturn | has finished
    python -I tools/satqueue.py run [--then FOLDER]            all of them, about 3 minutes each, FOLDER's disc back on the card after

VDP1's prices are 0 in satmodel.py: at the calibrated ones a list misses its vertical blank and the wait counts as
the master's work. Compare runs at one setting only.
