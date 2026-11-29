# Retail differences: the whole game against retail TR1

The playtest bot plays every level at 100% in one run from a new game (host/bot.h, host/routes). Retail Tomb Raider for the Saturn plays the same pad input in Mednafen, a tick at a time (tools/retailrun.py). Lara and the game's random seed are compared every tick. Each first difference was traced to the code, fixed to do what retail does, and the routes after it played again.

Every issue below is in OPEN_ISSUES.md under its number, with the retail code it follows.

## How far it goes

- **Tick for tick with retail:** from a new game to Atlantis, host tick 1,014,446 of some 1,092,000: the Caves through Natla's Mines, and about three quarters of Atlantis.
- **Not compared yet:** the rest of Atlantis (some 23,000 ticks) and the Great Pyramid (some 55,000). The run stops at a dart's smoke that lives on retail's stale sprite count (issue 378). The next step patches retail's object 160 there, as the bubbles are, and plays on.

Two switches let retail be followed where nothing can follow it exactly. They're used only from Natla's Mines' lava room on, and only for this check:

- **No bubbles.** How many bubbles Lara breathes out is retail's draw random numbers, which its renderer also takes every frame. No other program can follow that sequence. Where the effects fill up (the Mines' lava room), whether the next lava blob is made, and so the seed, depends on it. With `--no-bubbles`, neither retail nor ours makes bubbles (issue 367).
- **400 item slots.** Our effects share the item slots, so Atlantis (210 items and its drops) has room for fewer effects than retail's 100, and OpenLara's lava emitter keeps 16 slots spare on top. A host with 400 slots stands in for retail's room until you decide on issue 374.

The Saturn build played the bot's whole run tick for tick as the host did, all 1,090,828 ticks to the ending films (build faf2ced; tools/replaycheck.py). The final build's run on the final chain was still going.

## Tier 3: a playthrough goes differently (15)

Deaths, kills, ammunition, pickups, puzzles, a creature acting quite differently.

| # | What differed | Found in | Now |
|---|---|---|---|
| 370 | A landing takes the collision's floor, so Lara dropping under a shut trapdoor over lava lands on it alive | Natla's Mines | fixed |
| 339 | The shooting and the ground mutants were a one-mesh stand-in that never moved (Egypt's mummies, Atlantis) | Obelisk of Khamoon (the bot) | fixed |
| 315 | Darts hit Lara at once and never push her | Caves | fixed |
| 361 | A centaur's torso doesn't tilt to its rocket's pitch, so Lara's shots miss where retail's hit | Tomb of Tihocan | fixed |
| 371 | A wall push leans Larson, Pierre, the cowboy and Mr T further, where retail's straightens them | Natla's Mines | fixed |
| 363 | Picking up a gun she already has gives a box of rounds, where retail's gives none | Tomb of Tihocan | fixed |
| 365 | A flyer flies on into a box of another zone, where retail's is put back at the sector's edge | Sanctuary of the Scion | fixed |
| 357 | A creature far from Lara reads her as far, where retail's squared distance wraps and reads her as near | Palace Midas | fixed |
| 362 | The last sector of a level's floor data can take a ceiling slope from the first mesh's bytes | City of Khamoon | fixed |
| 352 | Two pickups on one spot take two pick-ups, where retail's one takes both | The Colosseum | fixed |
| 358 | The ring takes the lead bar as it comes forward, where retail's waits for a second Action | Palace Midas | fixed |
| 341 | A creature taken out of the game stays Lara's target (Pierre vanishing, the exploding mutants) | St. Francis' Folly | fixed |
| 356 | A dead water rat keeps its AI slot, where retail's frees it as its death plays out | Palace Midas | fixed |
| 349 | Pierre's nerve counts his hits, where retail's counts ticks | St. Francis' Folly | fixed |
| 374 | Effects share the 256 item slots, so Atlantis's lava stops at 30 blobs where retail's goes on to 100 effects | Atlantis | open: 4 to 5 KB of high RAM? (your call) |

## Tier 2: visible, but the run goes on the same (21)

A creature's path or lean, a body's resting place, a push of some units, a tick of timing you could see.

| # | What differed | Found in | Now |
|---|---|---|---|
| 377 | An exploding creature's parts start without its head and neck turns | Atlantis | fixed |
| 373 | A winged mutant just taken off finds its way in the air, where retail's still takes the ground's | Atlantis | fixed |
| 376 | A closed door leaves its sectors open while Lara is within 2 sectors of it, where retail's shuts them | Atlantis | fixed |
| 366 | A static mesh's push past Lara's radius isn't always a hit in front, so she isn't deflected as retail's is | Natla's Mines | fixed |
| 359 | A flying or swimming creature can change rooms twice a tick, where retail's changes once, by its top | The Cistern | fixed |
| 360 | A save crystal beside a keyhole turns to Lara as she uses the key, so it pushes her farther off | Tomb of Tihocan | fixed |
| 355 | The gorilla's zone list reads the normal and flipped ground zones, where retail's reads the flipped twice | Palace Midas | fixed |
| 354 | A level that starts Lara in water drops her in, where retail starts her treading | Palace Midas | fixed |
| 353 | The water crocodile's top is zeroed for its own climb only, where retail's zeroing stays in the level's frames | The Colosseum | fixed |
| 351 | A creature's push makes Lara skip the creatures in the rooms after it | The Colosseum | fixed |
| 350 | The gorilla's and the torso's 45 degrees are 8192, where retail's are 8190 | The Colosseum | fixed |
| 348 | A Damocles sword's spin is rounded down, where retail rounds toward zero | St. Francis' Folly | fixed |
| 347 | A water current's sink trigger always takes the new sink, where retail keeps the first for the same box | St. Francis' Folly | fixed |
| 344 | A flyer's attack aims at Lara's head even when she's in water | St. Francis' Folly | fixed |
| 343 | The water crocodile turns twice when a wall pushes it | St. Francis' Folly | fixed |
| 340 | Pierre running off draws random numbers retail doesn't (his mood) | St. Francis' Folly | fixed |
| 369 | Dead Lara's collision takes slopes as walls, so her body is pushed off a slope retail's lies on | Sanctuary of the Scion | fixed |
| 334 | A bear shot dead while running stops turning at once | Vilcabamba | fixed |
| 330 | In Lost Valley's west tunnel the camera stands 1,200 units nearer Lara than retail's | Lost Valley | fixed |
| 319 | A new level's first tick sees the press that shut the last menu | Caves | fixed |
| 336 | A creature with no AI slot is solid where retail's isn't (its head turned by the BIOS) | Lost Valley | kept TRX's way (your call) |

## Tier 1: nothing seen (24)

Only the random numbers, a frame of an animation, or a creature's inner state differ. They show only by what they change later.

| # | What differed | Found in | Now |
|---|---|---|---|
| 378 | A dart's smoke lasts 3 ticks in Atlantis, where retail's lasts 21 from an earlier level's sprite count | Atlantis | open: keep ours? (your call) |
| 375 | An exploding creature draws a random number for a body part the full effects can't make | Atlantis | fixed |
| 372 | Lara's double draws a random number as Atlantis starts, where retail's draws none | Atlantis | fixed |
| 368 | The Saturn's drawing takes the draw random numbers, so with the effect limit its game parts from the host's | Natla's Mines | fixed |
| 367 | Effects have no limit of their own, and the lava emitter draws a random number even when it makes nothing | Natla's Mines | fixed |
| 364 | An empty gun's click doesn't recoil the arm, so the switch to the pistols comes a tick early | Obelisk of Khamoon | fixed |
| 346 | A wall the water current pushes Lara at doesn't tip her past the swim's pitch limit | St. Francis' Folly | fixed |
| 345 | Lara's health stops at 0 when she dies, where retail's is -1 | St. Francis' Folly | fixed |
| 338 | A random number drawn twice where retail draws it once (Larson's hit, the lightning) | Tomb of Qualopec | fixed |
| 337 | An effect a creature makes runs a tick late (gun flashes) | Tomb of Qualopec | fixed |
| 335 | A water current pulls Lara before its path has reached her | Lost Valley | fixed |
| 329 | A fall collides along the angle Lara last collided at, not the way she moves | Lost Valley | fixed |
| 328 | A creature that's stopped or dead never checks for a creature it overlaps | Vilcabamba | fixed |
| 327 | A forward jump that smashes into a wall as it lands skips the smash | Vilcabamba | fixed |
| 326 | A key chosen at the keyhole that opened the ring goes in a tick late | Vilcabamba | fixed |
| 325 | Lara aims at the middle of a target's box rounded down, where retail rounds toward zero |  | fixed |
| 324 | A creature crossing into a room reads the floors round it from the room it left | Vilcabamba | fixed |
| 323 | A creature given an AI slot keeps whatever its mood field held | Vilcabamba | fixed |
| 322 | A creature moving backwards never halves its turn near its target | Vilcabamba | fixed |
| 321 | Creatures test "farther than" on a rounded-down distance | Caves | fixed |
| 320 | A creature exactly a quarter turn off its way turns at half its rate | Caves | fixed |
| 318 | Running into a wall, Lara answers the pad a tick early | Caves | fixed |
| 317 | Pulling a switch, Lara's animation starts a frame on, and the switch a step behind | Caves | fixed |
| 316 | Darts from an emitter facing +x start at the emitter, not 412 behind it | Caves | open: keep ours? (your call) |

## Left for you

- **374:** room for retail's 100 effects in Atlantis: the lava emitter's 16-slot guard dropped and about 4 to 5 KB more of high work RAM. Without it Atlantis's lava stops at 30 blobs while the effects are full.
- **378:** a dart's smoke lives 3 ticks in ours; retail's lives 21 in Atlantis on a sprite count left from an earlier level. Suggested: keep ours.
- **316:** darts from an emitter facing +x start 412 behind it in ours (PC's way), at the emitter in retail Saturn's. Suggested: keep ours.

## Retail bugs we don't copy

- **99** (your call, as TRX): the gorilla's turn back after a sidestep tests its own flag.
- **336** (your call, as TRX): a creature with no AI slot turns no head sphere (retail reads the turns from address 0).
- **376** (as TRX): a door never shuts on the tile Lara stands on (retail shuts her inside the wall).

The retail check patches the first two into retail too, so they don't show as differences.
