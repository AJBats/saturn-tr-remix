# Builds and Mednafen tests on Prime

Prime is the testing PC in the basement, and all heavy work runs there, builds too: Alan plays on this PC whenever he likes
(his rule, 2027-01-01). A build, or a test that needs no person, no real Saturn and no WSL, goes there with one command, and its results land in this checkout as if it had run here:

    python -I tools/onprime.py --why "what for" -- SCRIPT ARGS

Builds (`tools/primebuild.py`) go by the same command, from the checkout as it is, committed or not:

    python -I tools/onprime.py --why "what for" --make "BUILD=build/NAME DEPTH_STUDY=1 START_LEVEL=LVL_TR1_2"         a disc, brought back to build/NAME
    python -I tools/onprime.py --why "what for" --make "BUILD=build/NAME ..." -- SCRIPT build/NAME                    built and tested in one job, the disc left there (--keep brings it)
    python -I tools/onprime.py --why "what for" --make "build/data/LEVEL2.made build/data_ps1/LEVEL2.made"           levels packed, into the main checkout's store
    python -I tools/onprime.py --why "what for" --source -- tools/viewfaces.py make LEVEL8B                           a script that packs by itself; what it changes in saturn/ comes back

`viewfaces.py` for a large level (Atlantis, Tihocan) goes in parts that fit the fast lane, then once more with what they made:

    python -I tools/onprime.py --fast --why "what for" --source --each 0-3,4-7,8-11,12-15,16-19,20-23 -- tools/viewfaces.py make LEVEL10B 24 {each}
    python -I tools/onprime.py --fast --why "what for" --source --with build/viewfaces/LEVEL10B -- tools/viewfaces.py make LEVEL10B 24

`--fast` puts a build ahead of the waiting tests: at most 30 minutes, 4 places and 4 GB, for what somebody waits for.
make's own words are in the job's `build/onprime_make.log`. Levels packed before go along, so only what changed is packed.
The disc's audio and video tracks are not sent back but linked to this PC's own.

Its files, whatever its arguments name in the checkout, and the emulators are found and sent by themselves; `--with` adds
others, `--each A,B` sends a job for each name, `--env MEDNAFEN_EXE=...` picks another
emulator. `--dry` shows the job. The script and every file it reads must lie in the checkout (put a scratch script in `build/`).
Prime's queue and its limits are in `prime.py` in its share. Where that share is, `~/.saturn-rig.json` says, which is on this PC only
and never in the repository (`tools/homerig.py` shows how it is written).

- **Joysticks:** under Prime's background account Windows' own DirectInput ends any program that opens it, so a stand-in that
  says there is none goes beside the emulators there (`tools/prime_dinput/dinput.c`). Never put it beside an emulator here:
  Alan's pad would stop working.
- **Memory** is set aside too, for the whole job: 500 MB an emulator where the script starts `mednafen_pgo.exe`, else 1000,
  times `--places`. Give `--places` as many as the script runs at once; `--ram` (MB in all) only where a run is known to
  need another size.
- **What a script loads** goes by itself: the tools and what they read (lists, pages, mesh edits), the source, the disc's
  level files, both `vdp1lib.dll`, the emulator settings, `satmodel.py`'s own Mednafen. Anything else a script opens has to be
  named with `--with`: a saved state, another run's results.
- **Ended well with nothing to show** counts as failed: no file made under `build/`, an empty one, or notes that name a file
  it could not find. A script that only prints takes `--prints` (`itemcheck.py`).
- **Results space** (`--results`, MB) is set aside as the job is queued; more than is left ends the job with code 75.
- **The same as here?** 2026-12-29: 6,000 vertical blanks of the replay from power-on, both emulators, the same cycle counts,
  memory and pictures. Again after a new emulator, or anything changed on Prime:

      python -I tools/onprime.py --why "same as here?" --with build/prime_ref --with build/prime_ref/home -- tools/emucheck.py \
          tools/mednafen/mednafen_pgo.exe build/prime_ref/home build/prime_ref/disc/tomb.cue build/prime_ref/ref_pgo.json

  (the everyday emulator: `src/mednafen.exe`, `ref_everyday.json --everyday`; a new emulator needs the
  reference made anew here first, `--write`).

## What runs there

| test | scripts | emulator | beside the disc | memory |
|---|---|---|---|---|
| long playthroughs, frame times | `perfsoak.py` | soak | replay, its carries file | 0.4 GB a level |
| playthroughs judged frame by frame | `depthsoak.py`, `picsoak.py`, a thread's own (`lvcmp.py`) | either | replay, carries | 0.4 to 1 GB a level |
| calibrated timing at a spot | `satmodel.py`, `relmeasure.py`, `frameprof.py` | `mednafen_sat2.exe`, everyday | none | 1 GB |
| short captures and pictures | `inputshot.py`, `motion.py`, `itemcheck.py`, `levelsmoke.py`, `clip.py`, `capture.py`, `stepwise.py` | everyday | saved states, `--with` | 1 GB |
| memory left in each level | `ramaudit.py --build build/NAME`, with `--make "BUILD=build/NAME START_LEVEL=LVL_TR1_GYM"` | everyday | none | 1 GB |
| random play in the menus | `menumonkey.py` | everyday | none | 1 GB |
| side by side pictures | two jobs, the pictures set beside each other here (`replaypics.py`) | either | the same replay and ticks | as above |

- One job a level for a whole game: `--each LEVEL1,... -- tools/perfsoak.py run DISC CHAIN NAME --levels {each} --workers 1
  --free-cores 0 --free-memory 1`. A level that takes over the time limit must have it raised first.
- A carries file is made through WSL, so it has to be made here once for a new replay: `perfsoak.py` does as it runs here.
- Times the emulator gives are the emulated Saturn's and don't depend on the PC. How long a run takes does.

## What stays here

- **A window for Alan to play or judge** (`view.py`, the Mednafen MCP tools): it needs this screen and pad.
- **The real Saturn** (`hw.py`, `hwtrace.py`, `satsample.py sat`, `relmeasure.py sat`): it is wired to this PC.
- **What compares with the PC build of the game in WSL as it plays**: `replaycheck.py`, `saturnmonkey.py`, `savesweep.py`,
  `botreport.py`, `retailrun.py`, `sounddiff.py`. Prime has no WSL.
- `psoak_near.py` and `psoak_pics.py` run nowhere now: they read another worktree's results (`trs_fastsoak`), which is gone.
