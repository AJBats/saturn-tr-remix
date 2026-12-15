# Sound balance: the Saturn, the PlayStation and the PC

Issue 411's study, 2026-12-14. Nothing in the game was changed for it. The question: the user hears
our build louder than the PlayStation in Mednafen, "not wrong, just louder". How loud is each version's
sound against its music, and against each other, and where does the difference come from?

"Amplitude" here is what a sample is multiplied by on its way to the speaker: 1.0 plays it as
recorded, 0.5 is 6 dB down. Numbers are for one speaker.

## What was found

| | a sound in front of Lara, full volume | the CD music | sound over music |
|---|---|---|---|
| PlayStation, its default settings (200 of 255) | 0.488 | 0.391 | +1.9 dB |
| PlayStation, both settings at the top | 0.614 | 0.492 | +1.9 dB |
| Ours, and retail Saturn (no settings) | 0.992 | 0.250 | +12.0 dB |
| PC (TR1X 2.0, its defaults 8 and 8) | 0.682 | 0.804 | -1.4 dB |
| TRX, its defaults | 0.688 | 0.800 | -1.3 dB |

Ours plays sounds about as loud as the PC and twice as loud as the PlayStation, and the music at a
quarter, the lowest of all. So our sounds stand about 10 dB further above the music than the
PlayStation's do, and 13 dB further than the PC's. Retail Saturn does the same as ours: we copied
its levels.

**Measured in Mednafen** (scratchpad `rec411.py`, `mix411.py`): both consoles left idle play the same
attract demo, from the same input file (DEMODATA/LEVEL2.DEM is byte for byte the same on both
discs), so the same sounds come at the same moments. Over its 35 seconds, 87 sounds matched one to
one: ours is **6.4 dB louder** (median; the middle half +2.4 to +7.6). The title music, fitted to
the disc's own track 2: ours **2.9 dB quieter**. The engine rules below predict +7.2 dB and -2.9 dB
in Mednafen, which scales its Saturn output by 27/32 and its PlayStation output by 3/4 (+1.0 dB for
the Saturn). Clips: `build/ps1compare/411_demo_ours.wav`, `411_demo_ps1.wav` (the demo, aligned),
`411_ours_title.wav`, `411_ps1_title.wav`.

What the user hears as "louder" is the sounds: +6.4 dB. The music is quieter.

## The data is the same

- **Music.** The Saturn's and the PlayStation's CD tracks 2 to 56 are the same audio at the same
  level (each track's loudness envelope matches at correlation 1.000, 0.0 dB apart). The PC's title
  theme (its track 2) is mastered at the same level too (RMS -19.9 dB against -19.7).
- **Samples.** Ours are the PlayStation's (issue 380). The PC's are the same recordings at twice the
  rate (22,050 Hz); at their loudest 100 ms the PlayStation's are 1.3 dB quieter (median of 164
  sounds), the high end the lower rate drops.
- **Sound settings** (each sound's volume, chance and flags): the PC's equal the PlayStation's in all
  15 levels. The six that differ on the Saturn (issue 411's table: Lara's landing, the Uzis, the
  mummy's growl, thunder, the lava fountain, fire) are the Saturn's data alone.

## Where the difference comes from (read from code)

1. **The centre of the stereo picture.** The PlayStation plays a sound in front of Lara at 0.625 on
   each speaker (1.0 near and 0.25 far when it is to one side). Ours, retail Saturn and the PC keep a
   sound in front at full on both. +4.1 dB for ours.
2. **The PlayStation's settings.** Its effects and music both start at 200 of 255, which takes 2.1 dB
   off every sound. The Saturn has no settings: everything plays at the top.
3. **Sounds with no place** (the ring, menus, some global sounds): the PlayStation's sound library
   squares their level as they start and nothing updates it, so they play at 0.24 at full volume.
   Ours plays them at 0.99, or 0.5 for the eight retail Saturn halves when they have no place (issue
   177: the ring's turn, the controls, the medipack, the earthquake's rumble and others). Up to +12 dB
   for ours.
4. **Music.** The PlayStation's CD path ends at 0.391 at its default (its CD mixer at 100 of 128,
   times the sound chip's CD input at 0.5). Ours sends the CD in at the sound chip's send level 5,
   0.25, as retail Saturn does. -3.9 dB for ours.
5. **Distance.** The same rule on all of them: the sound's volume less 4 for each unit away, so a
   full-volume sound is gone at 8,192 units, a straight line in amplitude on the PlayStation and
   ours. The PC's level follows a 5/3 power of the same number (half the volume number is -10 dB, not
   -6). Ours never goes below 1/64 while the sound is audible at all; the PlayStation's 7-bit levels
   go silent a little sooner.

## In the code

- PlayStation (`build/ps1audit/systems/gh/out/decomp.c`): SoundEffect `8003a198`; the left and right
  levels and the effects setting `80058474`; the square law at a sound's start `80065520`, the
  straight line after `80069df8`; the music level `800590ac`; both settings 0xC8 at start-up
  (`main.s` 80053bc0); the sound chip's main volume 0x3FFF and CD input 0x3FFF set at start-up
  (`80061044`, `8006e780`).
- PC: TR1X 2.0 `game/sound.c` (Sound_Effect, the master volume `6 * setting + 3` of 64), `game/music.c`
  (`(25 * setting + 5) / 255`), defaults in `settings.c`.
- Retail Saturn (`build/ghidra/decomp.c`): the sound level `06046d60` (`TL = (0x10000 - level²) >> 9`),
  key-on `06046ba4` (direct send 7), the CD's level `06046d2c` (send 5). Inferred from the listing,
  not heard: its second CD write lands on the wrong register, so retail may play the CD's left
  channel alone, on both speakers.
- Ours: `openlara/item.h` soundVolume and soundLevel (`(vol >> 9) + 1`, 1 to 64), `saturn/sound.cpp`
  gVolumeTL (a straight line in amplitude, issue 423), the CD's send level 5 (sound.cpp's slots 16
  and 17), the master volume at its top.

## Not settled

- The original PC (DOS) program's own defaults and music gain; only TR1X 2.0's and TRX's are known.
- Whether a PlayStation memory card save brings back other settings than 200 and 200.
- Retail Saturn's CD routing (left channel only), read from code, not heard.
