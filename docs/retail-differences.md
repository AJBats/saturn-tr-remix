# Retail differences: the whole game against retail TR1

The playtest bot plays every level at 100% in one run from a new game (host/bot.h, host/routes). Retail Tomb Raider for the Saturn plays the same pad input in Mednafen, a tick at a time (tools/retailrun.py). Lara and the game's random seed are compared every tick. Each first difference was traced to the code, fixed to do what retail does, and the routes after it played again.

Every issue below is in OPEN_ISSUES.md under its number, with the retail code it follows.

## How far it goes

- **Tick for tick with retail:** the whole game, from a new game to the Great Pyramid's end, some 1,092,000 host ticks, in stretches resumed from saved states. The last stretch, the Pyramid's last 25,700 ticks with Natla's fight, matched on every tick; what still differs is known: retail's trigger for the Pyramid's third secret counts the first again, ours counts the third (the packer's fix, as TRX).
- **Deaths:** the bot never dies, so deaths were made for the test. Natla's shot in the Pyramid's last hall, GAME OVER with no button and with one held, then Restart Level; in the restarted level, a long fall and a swan dive into its lava shaft. Tick for tick after issues 390 and 391.
- **Moves the bot never makes:** at the Caves' start, sidesteps, look, standing and running rolls, the hop back, walking forward and back, back and side jumps; in Vilcabamba's pool, swimming sidesteps, swimming back, a dive, and drowning to GAME OVER. Tick for tick, with no fix needed.
- **What no run reaches:** the bot's run and both attract demos run 87% of the game logic's lines (the host built with gcov's counters). The rest is mostly saving and loading, the Midas, boulder, spike and creature kills, and rarer branches of creatures' attacks. The trap kills were read against retail's code (issue 391); the rest isn't checked.

Two switches let retail be followed where nothing can follow it exactly. They're used only from Natla's Mines' lava room on, and only for this check:

- **No bubbles.** How many bubbles Lara breathes out is retail's draw random numbers, which its renderer also takes every frame. No other program can follow that sequence. Where the effects fill up (the Mines' lava room), whether the next lava blob is made, and so the seed, depends on it. With `--no-bubbles`, neither retail nor ours makes bubbles (issue 367).
- **The earthquake's stomp on the control numbers.** The Great Pyramid's earthquake tests a draw random number for its stomp, which shakes the camera (three control random numbers a tick). Retail's renderer takes draw numbers as it draws the lightning and gun flashes. With `--no-bubbles` the stomp test takes a control number in both (issue 386); the game keeps retail's draw number.

The Saturn build played the bot's whole run tick for tick as the host did, all 1,130,455 ticks to the ending films (build 8ab0df3, with every fix above; tools/replaycheck.py).

## Tier 3: a playthrough goes differently (21)

Deaths, kills, ammunition, pickups, puzzles, a creature acting quite differently.

| # | What differed | Found in | Now |
|---|---|---|---|
| 391 | Deaths leave Lara's health off retail's: a fast dive's landing, long falls, lava and traps | The Great Pyramid (deaths made for the test) | fixed |
| 390 | GAME OVER comes up a tick before retail's, so after a death the seed parts from retail's | The Great Pyramid (a death made for the test) | fixed |
| 388 | Natla in flight finds her way's next spot every tick, so as she drops out of fly mode she turns off retail's line | The Great Pyramid | fixed |
| 385 | The Great Pyramid's Scion, shot, bursts every tick while Lara stands on a trigger, and at the end frees its level slot | The Great Pyramid | fixed |
| 384 | A lava blob, a shard, a body part, a bolt or a flame hits Lara up to 100 units below her feet | The Great Pyramid | fixed |
| 383 | The torso falls a quarter step a tick faster than retail's, so it lands 4 ticks early | The Great Pyramid | fixed |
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
| 374 | Effects share the 256 item slots, so Atlantis's lava stops at 30 blobs where retail's goes on to 100 effects | Atlantis | fixed |

## Tier 2: visible, but the run goes on the same (22)

A creature's path or lean, a body's resting place, a push of some units, a tick of timing you could see.

| # | What differed | Found in | Now |
|---|---|---|---|
| 386 | A lightning emitter can start with a strike on from the last level's item in its slot | The Great Pyramid | fixed |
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

## Tier 1: nothing seen (25)

Only the random numbers, a frame of an animation, or a creature's inner state differ. They show only by what they change later.

| # | What differed | Found in | Now |
|---|---|---|---|
| 387 | The swinging blade hurts Lara the tick it touches her, a tick before retail's | The Great Pyramid | fixed |
| 378 | A dart's smoke lasts 3 ticks in Atlantis, where retail's lasts 21 from an earlier level's sprite count | Atlantis | kept ours (your call) |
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
| 316 | Darts from an emitter facing +x start at the emitter, not 412 behind it | Caves | kept ours (your call) |

## Retail bugs we don't copy

- **99** (your call, as TRX): the gorilla's turn back after a sidestep tests its own flag.
- **316** (your call, as PC and TRX): darts from traps facing east come out of the hole, not half a square out in mid-air.
- **378** (your call): no dart smoke in Atlantis, which has no smoke pictures; retail draws its lava blobs on a count left from Tihocan.
- **336** (your call, as TRX): a creature with no AI slot turns no head sphere (retail reads the turns from address 0).
- **376** (as TRX): a door never shuts on the tile Lara stands on (retail shuts her inside the wall).

The retail check patches the first two into retail too, so they don't show as differences.

## Retail data we don't copy

- **380, 381**: the retail Saturn's level files lost sound data the PlayStation's keep. The packer takes it from the PlayStation's level: every level's sound sources (Lost Valley's rapids along the whole river and its waterfalls, the same in Natla's Mines, Atlantis and the Great Pyramid, where the Saturn's are all copies of the first), the animation sounds (the boulders' rumble, the doors', the falling floors', Lara's handstand climb) and the sounds the Saturn's sound maps left out. Sounds take no part in the game's logic.
