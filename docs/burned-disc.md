# The PS1 videos from a burned disc

Studied 2026-12-29. The lower plan and the recovery below are a trial on branch video-burned-disc: the release waits for Alan's
choice.

## Where the release stands
- The drive hands over at most 340 KB/s from Form 2 sectors (300 from ordinary ones). `fmvplan.py` plans with all of it, so in the
  tight stretches nothing is left for a hiccup. Averages with sound: 226 (CAFE) to 329 KB/s (CORELOGO).
- The player holds about 1 MB, 3 s of reading, but the plan runs it down to nothing. A stall of 0.5 s makes the picture late at 0% of
  moments (PYRAMID) to 77% (VISION); of 1 s, up to 90%. CANYON can stay behind its sound for 116 s after one 1 s stall.
- One read error stops a video for good, on the green crash screen (seen in Mednafen on the full game). So does a damaged item header.
- `cdInit` asks for no error correction effort (ECC 0) and one retry. Sega's STN-5 example is 5 and 15.
- Form 2 sectors have no error correction: the CD block hands them over damaged, with no retry (from its disassembled ROM, not
  checked on a Saturn).
- How long a real drive takes to retry or find its place again on a burned disc: no measurement found. Sega's manual gives 0.5 to 0.7 s
  for a seek of a third of the disc.

## What a lower plan buys
Planned for 80% of the drive, with 1 s kept in reserve and a 2 s start: 208 to 283 KB/s. In the model every video takes any single stall
of 1.5 s, and a drive at 80% speed. In Mednafen VISION took a 1 s stall, and the drive at 85%, with no late frame.

## The trial
`fmvpack.py` plans with DRIVE at 80%, RESERVE 1 s and PREROLL 2 s; the sound's prediction starts afresh every 11 chunks (half a second).
The player (`fmvplay.cpp`):
- A drive that stops on an error, or is silent for 3 s, is sent back to the same sector, then 1, 2, 4... up to 32 sectors further on.
- A frame with damaged bytes is left out, and the picture stands until the next keyframe (0.8 s at most). Damaged sound is silence until
  the prediction starts afresh. After a lost item header the next item is found by its number.
- Sound that runs out is silence, not the ring played again.
- 6 s without a new picture ends the video, and the game goes on. The green crash screen is left for a player that hangs.

It takes 1.5 KB of the game's high work RAM, and 512 bytes more while a video plays. In Mednafen: a read error, two in a row, damaged
headers, pictures and sound, and a 1 s stall each played on with at most one frame late, the sound right again sample for sample. Forty
dead sectors in a row stood still for 1.2 s, then caught up. With the disc unreadable from there on, the game went on to its title.
A failed read of a level still halts the game (`loadOrHalt`); that is untouched.

The check disc's whole run in Mednafen, no faults (2026-12-29): the full track read with no pause, and ten videos with 0 late frames but
SNOW's 18 (4 vertical blanks at most) and CANYON's 2. SNOW's come from two bursts of decoding: the player before the recovery has the same 18.
The release's SNOW has 156 there, up to 0.7 s behind, on the same perfect disc.

## Tools
`mednafen_burn` (branch cd-faults of the emulator) reads faults from the file CDFAULT names: `speed PERCENT`, `stall FAD MS`,
`error FAD TIMES`, `bad FAD OFFSET BYTES`. The scripts are in `tools/burn`; they were written to run from `build/burn`.

`make playbench PLAY_VIDEO=DISCCHECK PLAYBENCH=build/disccheck` makes the check disc: it reads the video track once, counts damaged
sectors, read errors and pauses, plays the ten videos and ends on a page to photograph. It carries the videos of
FMVPACK, as the game does.
