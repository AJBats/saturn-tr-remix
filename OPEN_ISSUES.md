# Open issues

Every known place where our build plays, looks or sounds different from retail
Saturn Tomb Raider (T-7910H). Retail is the source of truth. The rendering
section (219 on) is the exception: the new renderer's own open work, measured
against the game rather than retail.

Most of these come from the retail audit of 2026-10-29 (code at a98d9fa).
Its terse summary is [docs/retail-audit.md](docs/retail-audit.md); each issue
here carries its audit ID. The retail addresses quoted (`FUN_` names without
the prefix, e.g. `0600d128`) are named in
[docs/retail-anchors.md](docs/retail-anchors.md). TR1X references are to
`external_resources/TR1X_2.0/src/game/`.

**Each issue has these fields:**
- **Severity**:
  - *gameplay*: changes what the player can do or what happens.
  - *visible* or *audible*: looks or sounds different.
  - *subtle*: numbers differ and it's rarely noticed.
- **Confidence**:
  - *confirmed*: both sides were read.
  - *likely*: the code is certain but the effect was inferred.
  - *suspected*: not verified.
- **Fix**: small / medium / large.

Nothing here has been checked in an emulator yet. Check *likely* and
*suspected* issues in Mednafen before fixing them.

**Keeping it up to date:** numbers are permanent. A new issue takes the next
free number. A fixed issue moves to "Closed" at the bottom, with its commit.

## Contents

| Issues | Area |
|---|---|
| 1-7 | Progression blockers |
| 8-28, 330 | Camera |
| 29-51, 248-250 | Lara: movement, collision, water, controls |
| 52-73 | Weapons and combat |
| 74-112 | Creatures and AI |
| 113-139 | Level logic, traps and objects |
| 140-173, 331-333, 393-394, 396-397, 493 | Inventory, HUD, saves and game flow |
| 174-195 | Audio |
| 196-204 | Numeric primitives and timing |
| 380-382 | Audio (2026-11-29) |
| 205-218, 389, 392, 395, 426-428, 439, 441, 446, 448, 462, 464, 466, 473, 490 | Scene look: lighting and effects |
| 219-247, 251-255, 342, 379, 399, 429, 440 | Rendering: the new renderer's open work |
| 273-279 | Production code: clean-up |
| 402-422 | PS1 gaps (PlayStation release differences; older issues tagged too) |

The section at the very end lists the issues that need a decision first.

## Burn-down order

Set 2026-11-17: the order we fix them in, the biggest difference from retail
first. Within a tier, the bigger effect on play goes first, and between equals,
the smaller fix. An issue another needs goes before it. The rendering section's
speed and memory work isn't a difference from retail and stays out of this
order; the few of its bugs a player runs into are listed at the end.

### Tier 1: the game can't be finished

| Order | Issue | Fix |
|---|---|---|
| 1 | 1. Items that start hidden never appear (Mines fuse, pistols, boat...) | small (closed) |
| 2 | 3. Thor's hammer tests the wrong sector (Folly) | small (closed) |
| 3 | 4. Pushed and falling blocks never fall (Folly) | small (closed) |
| 4 | 7. Trapdoors support the wrong second sector | small (closed) |
| 5 | 5. Pierre drops only the scion; Tihocan's second key is missing | small (closed) |
| 6 | 6. Atlantis doppelganger: wrong mirror point, no triggers, no death | small to medium (closed) |
| 7 | 84. Enemy projectiles and the explosion effect (the Scion needs the explosion) | large (closed) |
| 8 | 2. The Great Pyramid's Scion can't be destroyed | medium (closed) |

### Tier 2: the rules of the game differ everywhere

| Order | Issue | Fix |
|---|---|---|
| 9 | 53. Starting inventory from the GBA demo: fully armed in the Caves, keys carry over | medium (closed) |
| 10 | 52. Unlimited ammo, no empty click | medium (closed) |
| 11 | 144, 159. Ammo counts in the ring and on the HUD (after 52) | medium, small (closed) |
| 12 | 113. Save crystals are disabled | medium (closed) |
| 13 | 152. The passport and save model are the GBA ones | large (closed) |
| 14 | 153. Saving asks nothing and confirms nothing | medium (closed) |
| 15 | 154. You can save while dead | small (closed) |
| 16 | 157. No automatic GAME OVER | small to medium (closed) |
| 17 | 49. Jump+Draw while dead revives Lara at full health | small (closed) |
| 18 | 24, 75. Twelve creature types run the timid mood (24 first: the flag they share) | small (closed) |
| 19 | 74. Every triggered creature's collision radius becomes 0 | small (closed) |
| 20 | 85. Natla's fight: no flight, rockets, sounds or music | large (closed) |
| 21 | 86. Mutants: no burst (flight done c2af101) | medium, with 213 (closed) |
| 22 | 87. Centaurs don't burst (with 213) | medium (closed) |
| 23 | 29. Button layout and control model | medium (closed) |
| 24 | 30. Look works in every state and freezes Lara | small (closed) |
| 25 | 133. A key chosen away from a keyhole auto-inserts later | small (closed) |
| 26 | 51. Switches, keyholes and blocks work with Lara's back turned | small (closed) |
| 27 | 58. Shot hit test: targets 15% smaller | small (closed) |
| 28 | 112. AI distances approximate; enemy gunfire's hit chance off | small (closed) |
| 29 | 76. Wolf pounce inverted | small (closed) |
| 30 | 77. "Lara is facing me" doesn't wrap the angle | small (closed) |
| 31 | 54. Target dropped at death; retargets while Action held | small (closed) |
| 32 | 120. Lara never catches fire | medium (closed) |
| 33 | 119. Lava emitters throw nothing | medium (closed) |
| 34 | 117. Lightning: nothing drawn, wrong radius, no flinch | medium (closed) |
| 35 | 37. Currents don't pull at the surface | small (closed) |
| 36 | 38, 39. Lava edge doesn't stop a walk; lava floors kill off the lava | small (closed) |
| 37 | 42. Slide direction bugs | small (closed) |
| 38 | 35. Surface swimming and climbing out are looser | small to medium (closed) |
| 39 | 32. Underwater turning is slower and ramps up | small (closed) |
| 40 | 122. Closed doors don't block in flipped rooms | medium (closed) |
| 41 | 114. Boulders never reset | small (closed) |
| 42 | 115. Centaur statues don't shatter (wake done 345a620) | medium, with 213 (closed) |
| 43 | 80, 78, 79. Crocodiles and rats: land and water forms, depth, pool bottom | medium (closed) |
| 44 | 88. The torso boss: no grab kill, wrong steering | medium (closed) |
| 45 | 89. The T-rex walks without stopping | small (closed) |
| 46 | 82. T-rex, centaurs, winged mutant ignore blockable boxes | small (closed) |
| 47 | 83. Natla never re-aims her path | small (closed) |
| 48 | 81. Fleeing creatures don't turn back | small (closed) |
| 49 | 62. Low creatures never stagger Lara | small (closed) |
| 50 | 55. The shotgun's own animation scheme | medium (closed) |
| 51 | 90, 92. Kold's long-range hit chance; the puma's hit points | small (closed) |
| 52 | 102. Blocking isn't implemented | medium (closed) |
| 53 | 201. 10 ticks run at once after every load | small (closed) |
| 54 | 163. No level statistics; the level timer never counts | medium (closed) |
| 55 | 156. The bonus game after finishing is missing | medium (closed) |

### Tier 3: looks or sounds different all through

In this order, by group:

- **Sound:** 183 looped sounds never stop (reported in play: the Cistern's
  flood) with 127's flood effect, then the rest of 127; 184 room sound sources
  silent (waterfalls, lava); 178 underwater gating; 189 music after death; 188
  inventory doesn't pause sound; 187 the Caves' track 5; 185 missing calls; 179
  pan; 180 volume curve; 181 pitch wobble; 190, 191, 192, 193.
- **Screens and HUD:** 158 health and air bars; 160 pickup notification; 215
  fades; 161 FPS counter; 162 title screen; 145 options ring; 141 item poses;
  142 compass; 143 medipack bar; 146, 147 labels; 164 FMV order; 165 ending;
  167 cutscenes can't be skipped; 166 FMV skipping and fades; 168 soft reset.
- **Camera:** 16 look-ats; 17 shake; 18 lava death; 22 camera after a load; 19
  cutscene field of view; 21 CUT3's flip; 263 near faces; 262 near plane.
- **Creatures and combat:** 213 exploding deaths (after 84); 116 egg shells;
  212 doppelganger drawing; 65 gunmen's blood, sound and flash; 61 stagger
  length; 64 blood; 67 gun flash; 71 rats chirp; 93-101 creature animation.
- **Scene and objects:** 196 projection divide jitter; 210 flat-lit creatures;
  208 shadows; 206 sprites in fog; 207 room sprites near the camera; 214 Midas
  twinkles; 118 waterfall mist; 121 doors push Lara; 124, 125, 126 scion and
  Midas cinematics; 129 draw right gun; 130 the Pyramid's earthquake.
- **Lara:** 31 look treading water; 33 underwater pitch; 40 handstand; 43
  step-down animation.

### Tier 4: subtle numbers

By area: camera 20, 24, 25, 27, 28; Lara 36, 41, 44-48, 50; weapons 57, 60,
63, 66, 68, 72, 73; creatures 103-111; level 123, 128, 131, 132, 134-139;
inventory and flow 148, 149, 151, 155, 169-173; audio 177, 182, 186, 194 (380, 381 retail Saturn data, awaiting the decision);
numbers and timing 197-200, 202-204; scene 209, 211, 216-218.

### Alongside: bugs a player runs into that aren't retail differences

309 faces missing after a load (reported in play); 312 a triangle across an Atlantis corridor; 287 the T-rex's music on
the Saturn; 310 the Cistern's spout; 292 Khamoon room 14 at 15 fps; 293 and
255 the Cistern's slow spots; 280 the flooded Cistern from above; 296
shimmers shrink; 286 low detail for a frame after the inventory; 379 the Folly gorilla room looking down; 382 CUT1's last line.

---

## Progression blockers

## Camera

### 262. The near plane is 64 where retail's is 80
*Kind: visible · Size: small · Fix: decide with the near-face work*

- Retail's phd_InitWindow (`0603cf1c`) sets near 80; ours is `VIEW_MIN_F` 64. Left at 64 when retail's
  camera became the default (issue 8): moving it changes which near faces are cut, near the work
  of issues 251-252.

### 263. Near the camera retail splits faces in 3D, two levels deep; ours warps and leaves holes
*Kind: visible · Size: medium · Fix: port from retail (`0603fce0`..`06040ec0`)*

- **Retail:**
  - A room quad goes to the split path (`06040038`) when any corner is near the camera or over
    128 px off the frame, or when its farthest corner is within 4096 units. Triangles go the same
    way as quads with C = D.
  - It takes each edge's midpoint and the centre in view space, projects them (`06040d58`) and
    draws 4 quadrants, each 32x32 of the full texture, from a cached 2 KB slot.
  - A quadrant with a corner near or over 128 px off, or that came out facing away, is split the
    same way into 4 tiles of 16x16 texels (`0604011c`).
  - Near is 80. A corner between 0 and 80 is projected held at 80 and still draws; only a tile with
    a corner behind the camera is dropped. Coordinates are clamped to 128 px off the frame.
- **Ours:** a quad is drawn whole unless a corner is within 64, so the texture warps across all
  1024 units of it. Then one split; a quarter with a corner within 64 is left out, a triangle
  filled. A quad 256 px off the frame is cut on the screen, which doesn't change the warp.
- Retail while walking in the Cistern's room 31: 54-92 quadrants, 0-3 tiles, 214-282 commands a
  frame, 11-13 of 69 slots in use (Mednafen).
- **Draw order:** each piece keeps its own depth key, its farthest corner (a mesh face its mean).
  The slave sorts by the whole key, a radix sort of two passes (`06008fdc` by high byte, `06008a7a`
  by low byte), one unit of depth wide; ours is 16 wide. The pieces are what shows: at the
  `cistern-warp` spot a wall drew over the floor, a whole quad sorted by its far corner.
- **Built (the game's only near path since 2026-11-03: the old one and its menu row are gone, the lab
  keeps its copy for its captures; figures below are from before):** in `facesroom.s`, with quads a plane cuts
  or with a corner past the frame's coordinates in C. Mednafen, Lara standing, against Ours: ROOMS +0.2 ms
  at room 31, +1.2 at the ledge, +1.5 at room 103; VDP1 +0.6 to +0.8 ms at those, +1.9 at `cistern-mirror`,
  +3.5 at `cistern-steps`.
- **Not done:** the pieces' turned lines (offline, Mednafen: 30.86 to 26.67 ms at `cistern-steps`, 30.28 to
  27.36 at `cistern-mirror`, below Ours at the four spots tried; 16-30 more 2 KB slots). Meshes' near plane 64.
  A quad over 128 px off the frame with a corner past 4096 stays whole. The lab doesn't cover Retail mode.
- Takes in issues 252 and 262.

### 264. Room vertices could be freed room by room
*Kind: memory, speed · Size: maybe tens of KB of high work RAM · Fix: to be costed*

- `gRoomRotated` (12 bytes each, what the DSP rotates, 43.8 KB) and `gVertices` (8 bytes each, what the
  faces read, 44 KB with the meshes') hold every listed room's vertices for the frame, and a view
  past 3,328 loses its deepest rooms (issue 254).
- Retail has one buffer, 48,000 bytes at `06094564` (1,500 of 32 bytes): a room is transformed, drawn,
  and the next overwrites it, so a view has no limit (`06037ae8`).
- The idea: a ring, a room's vertices freed once its faces are made. It would also end issue 254's
  limit, and what it frees goes to the rooms' faces (issue 244).
- **What it lacks that today's has:** the DSP rotating the frame's rooms ahead of both CPUs. It could
  run only as far ahead as the ring is long, which may cost back what the frame gains by it.
  Not costed.

### 265. The backup library sits in high work RAM, 24 KB used only to save or load
*Kind: memory · Size: 24 KB of high work RAM · Fix: small, one thing to test*

- `saturn/backup.cpp`: `gLibrary` 16 KB, where the BIOS copies its backup code and runs it from, and
  `gWork` 8 KB, its scratch. Neither is touched in play. Moved out, they would take a test disc's
  room faces at LEVEL7A from 21.8 to about 46 KB and a shipping build's from 41.4 to about 65 KB (issue 244).
- Low work RAM can hold them at most levels (free: LEVEL7A 51.7 KB, LEVEL6 69, LEVEL10B 124), not at
  LEVEL7B (1.4 KB), so they would go low when the level leaves room and stay high when it doesn't.
- **To test:** a level load overwrites low work RAM, so the library would be set up again each time
  (`BUP_INIT`, today once, `gStub` keeps it). Calling it twice is untested, in Mednafen and on the Saturn.

### 266. The saved game's buffer is bigger than any level's save
*Kind: memory · Size: about 3 KB of high work RAM · Fix: small*

- `gSaveFile` is 8 KB (`SAVEGAME_SIZE`, from OpenLara's GBA build). The Cistern's save is 2,750 bytes
  for its 109 items; the largest level, LEVEL10B, has 192, about 5 KB by scale.
- The exact worst case isn't worked out: the item data's size goes by each item's kind (`ItemSave`, plus
  `EnemySave` or `LaraSave`), over `level.itemsCount`. Size it from the levels, checked by the packer.

### 268. A mesh's face near the camera can walk thousands of lines off the frame
*Kind: speed (VDP1) · Size: 9.97 ms of one list, Mednafen, one face that drew nothing · Fix: to be costed*

- `tools/hwtest.sh valley-trex`, frame 1960: static 26, a tree: corners (319,-404) (998,-1024) (896,1023)
  (315,301), 2,048 lines, 103,395 pixels walked, 0 written. Coordinates are clamped at +-1024.
  The next dearest in that list is 2.04 ms. Room faces got retail's near pieces (issue 263); meshes didn't.
- Only when a near mesh face reaches far off the frame, so this is a spike and not the level's steady cost.

### 270. Plants walk far more pixels than they write
*Kind: speed (VDP1) · Size: among the plants, statics 12.7 of 42.7 ms for 17% of the frame's pixels · Fix: assets*

- `tools/stepwise.py`, `valley-plants`, Mednafen: statics walk 68,897 pixels to write 26,727, 0.47 ms a 1000 px
  written against the rooms' 0.24. VDP1 walks see-through texels as it does the rest. Static 21's 40x56 face walks
  5,356 for 1,884.
- For the asset study: crop see-through borders from plant textures and their quads, fewer overlapping leaves.

### 437. Palace Midas: looking into the garden of small trees, 20 fps (VDP1)
*Kind: speed (VDP1) · Size: Mednafen 45.6 ms a list at the gate, about 35.6 on the Saturn by its 0.78 (line ~33) · Fix: to be costed*

- Reported in play 2026-12-14, the user on the Saturn: the garden behind the gate that the switch in room 78
  opens (item 132 opens door 124; camera 6 shows it). The garden is room 69 (42 statics), seen from the passage,
  room 68. Spot `midas-garden` (`tools/hwtest.sh`: Lara 68@56832:256:53760 heading 4000, the gate open by
  `trigger=124`); the bot's run stood there too and read the same list (45.7 ms).
- **Mednafen, branch `midas-garden` (main ebb9ab0), HW_LOG, Remix, frame 2400** (`trace.py capture`, 93 frames):
  20.0 fps, every frame 50.1 ms. VDP1's list 45.6 ms every frame. The master 22.5 ms of work (mesh draws 14.1, draw
  list 2.2, pose 1.7, feed 1.5) and 27.3 waiting on VDP1; the slave 13.7 ms of work. Only VDP1 is over.
  Trace, picture and ELF in the main checkout's `build/issue437/`.
- **Who VDP1 draws for** (`tools/stepwise.py`, a STEPWISE build of the spot, `build/stepwise/garden.html` in the
  main checkout): 976 commands, 2.24 screens written, 60% of the time on pixels covered later.
  Room 68 (the passage, near) 16.9 ms, 68% of its pixels seen; static 24 (the small trees by the gate, 8 of
  them) 9.2 ms for 16,429 pixels written of 46,853 walked, 17% seen (issue 270's kind: the lower half of each
  tree, 64x56, writes about a tenth of what it walks); room 69 8.8 ms, 24% seen; room 70 2.7; the other statics
  2.9; Lara 1.7; the gate 1.1; a gorilla out of sight 0.7 (9 pixels seen).
- Statics wholly outside room 69's window (the gate's opening, x 71-282): 83 commands, 2.3 ms, nothing seen;
  30 more cross the opening's edge, 2.8 ms. Commands that end wholly covered: 467, 12.6 ms.
- Deeper in, among the trees by the gate, the bot's run reads worse (Mednafen soak `poses`, Lara in room 69 at
  about 59000-60700, 51900-56200): lists 49-57 ms on average over a second, up to 75-90 ms.
- **Saturn, 2026-12-14 (main ebb9ab0, HW_LOG Remix trace):** midas-garden 19.7 fps, VDP1 38.5 ms a list, the
  master's work 28.7 ms; `midas-garden-in` (two steps into the garden between the trees, Lara 69@59904:512:53760)
  19.7 fps, VDP1 37.3.
- **Worked on overnight, branch `midas-garden` (../trs_garden), Saturn traces at the gate as each went in:**
  1. Objects cut to their room's window: a draw whose sphere reaches past its room's window has its vertices
     flagged past the window's edges (renderer/frame.cpp frameWindow), so faces wholly past one are left out.
  2. The trees' trunk halves as strips round what's filled, 64 wide, trimmed (tools/diet.py PLANT_STATICS);
     1 and 2: VDP1 38.5 -> 35.7 ms, the master +0.7.
  3. One VDP1 user clip a list, round every window smaller than the frame, on levels without a VDP2 floor: the
     commands of those rooms and of the draws reaching past their window are drawn inside it, and VDP1 leaves a
     line as it passes out of the clip: 35.7 -> 34.6 (Mednafen said -3.0; the Saturn -1.1).
  4. The trees drawn at half their texels across while their sphere is under 64 pixels on the frame (a second
     record, renderer/types.h MeshPlant, draws.s .Lplant): 34.6 -> 33.4.
  5. Near quads split in quadrants drawn along their shorter side, through the transposed texture's quadrants
     (DETAIL_QUADS_TURNED, faces.cpp nearTurned): VDP1 steps a line for each pixel of a quad's AD and BC sides,
     and a near floor seen low had its lines far closer than a pixel. 33.4 -> 30.3: 19.7 -> 29.8 fps. The slave's
     rooms 10.0 -> 13.7 ms (such quads go to C's near path), 11.9 ms of it idle.
  6. The trees' upright panels drawn along their sides (transposed textures, Packer.diet_quad): 30.3 -> 29.8.
  Now: midas-garden 29.9 fps, VDP1 29.8 ms, the master's work 30.1 with 3.3 of tick wait; midas-garden-in 29.9
  fps, VDP1 30.9, the master 26.3. The Cistern spot on the Saturn: 29.9 fps both, the slave's rooms +0.3 ms,
  VDP1 -0.6. Mednafen elsewhere: Vilcabamba's houses VDP1 26.2 -> 25.1, Khamoon's panther pit 20.6 -> 18.4;
  pictures differ only by texels landing a pixel apart on turned quads and strips. Release build: code +2.4 KB,
  bss +1.1 KB (Tihocan 31.0 -> 27.9 KB free), Midas's mesh store +1.2 KB.
- Not done, for the user: the trees' top (the canopy disc, static 24's horizontal face) seen edge on walks about
  8 times its pixels (in-garden 1.5 ms Mednafen for 400 seen): leaving it out seen edge on is a look change;
  turned quads' C path is slow on the Saturn (3.6 ms of slave at the gate for about a dozen quads): an asm path
  would take it back; the two gorillas behind the hedges and four kinds of small plant there draw nothing seen
  at the gate (master's mesh work), with no test for objects hidden.
- **2026-12-15, the user on the Saturn with the branch:** two more views under 30. `midas-garden-path` (Lara
  69@59737:512:53783 heading 4358, just through the gate, the camera still in the passage; Saturn VDP1 102%):
  Mednafen 46.2 ms, the open gate leaf (DOOR_7) beside the camera 8.2 of it for 9,600 pixels written: two of its
  faces reach far off the frame's left, 600 and 623 lines, most of them never on the frame. Not done: meshes have
  no near split, as rooms do. `midas-garden-tree` (69@60653:512:53302 heading 28e4, the camera in a tree's leaves;
  Saturn VDP1 136%): Mednafen 64.3 ms, the trees 37.5 of it, the top of one seen edge on 11.4 ms for 876 pixels
  seen. The trees now leave out a quad with a corner within 700 of the camera, as the Caves vines do
  (FACE_NEAR_CUT, tools/diet.py PLANT_STATICS): 35.2 ms, the Saturn showing 30; on trial, the user judging the look.
- The turned near quads moved into facesroom.s (.LnearTurn): no trip to C for them. C keeps its own for the quads
  it gets anyway (a corner at the near plane). Mednafen at the gate: the slave's rooms 8.00 -> 7.14 ms (7.03 before
  any turning), VDP1 33.41 -> 33.04. Saturn not yet measured.
- The user on the Saturn, 2026-12-15: the open gate went in part, seen from the garden (spot `midas-gate-leaf`):
  its leaves (item 124, room 68's) swing into room 69, past room 68's window, and objects were cut to it. Fixed
  1041077: models are never cut to their room's window; statics only when their box doesn't reach through a portal
  of their room (the mesh store's reach table). Kept: the trees' near cut (the user, "looks good").
- The user's run through the gate (video, 2026-12-15, overlay read every half second): standing in the passage
  (`midas-passage`, 68@56323:256:53598, looking through the gate) the master is at 97-102% and fps 28-30, VDP1
  89-92%; running through the gate (x 57,900-59,700) VDP1 100-103%, fps 20-22; in the garden cpu 50, VDP1 70.
  Not work done only in motion: no uploads in a Mednafen profile of the run. The master there (Mednafen, a list):
  mesh faces 4.2 ms, mesh projection 4.2, feed 1.4, shades about 3, for 94-96 meshes, a fifth of whose commands
  draw nothing seen (two gorillas, small plants behind the hedges, static 30). Near cut's copy for far trees:
  0.49 -> 0.14 (a0d9429).
- **Saturn, 2026-12-15, branch at a0d9429 (HW_LOG Remix traces, standing, build/night/g2_*):**
  `midas-passage` 29.9 fps, VDP1 29.8 ms, the master 30.4 ms of work (its mesh draws 19.7) + 2.9 waiting for the
  tick, the slave 19.2 of work and 14.2 idle, DSP 6.8. `midas-garden-path` 19.7 fps, VDP1 34.8 (over), the master
  28.1, the slave 18.2. `midas-garden` 29.8 fps, VDP1 30.6 (29.8 the night before: the gate fix draws more whole),
  the master 30.0 + 3.4 waiting on VDP1, the slave 18.0 with 10.2 idle. The user: the gorillas move or aren't
  there, so they're the scene's load, not something to tune for.
- The slave helps with the objects (the user's ask): the master's draws ran 8.5 to 28.2 ms of the passage's frame,
  the slave idle from 19.8. f66cdec: the slave projects the draws' meshes from the last back as the master's draws
  take them from the first on (verticesHelp); faces stay the master's, the lists the same. Saturn: midas-passage
  the master's draws 19.67 -> 16.65 ms, its spare 2.9 -> 5.9, the slave helping 4.2 (15.5 to 19.7) and idle 9.4 at
  the end; midas-garden draws 19.56 -> 17.62. Release code +904 bytes, bss +256 (the claim table). The next step,
  the slave making its draws' faces too, is parked for its RAM: issue 438.
- **The user on the Saturn, 2026-12-15 (3957c4b):** Lara 69@58530:512:53643 heading 4163, a step through the gate,
  the camera back in the passage (68@57006:-55:53684) between the gate's leaves and the passage's railings:
  20 fps, VDP1 102-103%, CPU 85, slave 27. VDP1 alone. No spot for it: started on the gate's square, Lara is
  pushed off it to 59413 by the shut gate before the start's trigger opens it. Reached in Mednafen by walking:
  `midas-passage`, UP held 87 vblanks from frame 2400, 150 more (Lara 58532:512:53634, camera 56986:-74:53586).
  Stepwise (`g4_bars_walk`), Mednafen 41.37 ms: room 69 14.43 (40% of its pixels seen), trees 6.35 (36%),
  room 70 4.10, room 68 4.09 (six railing faces beside the camera 2.4 of it: their gaps' texels read too),
  the gate 2.41, sprites 1.83, Lara 1.74. 57% of VDP1's time goes on pixels painted over; 422 commands leave
  nothing, 7.14 ms: room 69 2.49 (50 faces), hidden small objects 2.56 (statics 12, 21, 25-30: static 30 0.69, the
  gate fix's leftover), the gorilla 0.76. What-ifs (the list replotted, scratchpad edgeon_whatif.py): faces seen
  edge on left out, those under half a pixel of area for each line VDP1 walks, -1.11 ms for 13 pixels changed;
  under one pixel, -1.97 ms for 235 pixels; no pixel left unwritten. Most are room 69's hedge tops and ledges at
  the camera's height. The same at the gate spot's start (59413): -0.85 / -1.71. Not built; not yet checked
  elsewhere for holes (a far floor at the horizon is thin too).
- **Edge-on faces, the user's ask (2026-12-15), what-ifs only, nothing built.** Every face under half a pixel of
  area for each line VDP1 walks left out, over 33 stepwise captures from other levels (Cistern, Lost Valley,
  Colosseum, Caves ledge, wolves, zoo, Khamoon, Natla's mines; scratchpad edgeon_sweep.py): -7.0 ms of 900.5, 403
  pixels changed in all, no hole anywhere; the Cistern views -0.76 to -0.90 ms each, most others -0.03 to -0.3.
  Under one pixel: -16.2 ms, 1,874 pixels, and holes (Lost Valley's sky view 71 px, its cave 13): half a pixel is
  the safe line. Most of what goes is room faces; Lara gives up 2-9 pixels a view.
  The garden's tree (static 24, a star of crossed panels, each cut into strips) on its own rule, the user's idea:
  a tree face out when it's seen at a slant, its width on the frame over its height under T times its texture's
  (face on reads 0.8-1.0; scratchpad tree_whatif.py), with the half-pixel rule for everything:

  | View | as now | edge-on only | + trees T 0.3 | + trees T 0.5 |
  |---|---|---|---|---|
  | gate square (`g4_bars_walk`) | 41.37 | -1.11 (13 px) | -1.86 (254 px) | -2.34 (973 px) |
  | in the garden (`midas-garden-in`) | 40.85 | -1.51 (10 px) | -2.95 (553 px) | -4.06 (1,182 px) |
  | path (`midas-garden-path`, before the gate fix) | 46.21 | -1.07 (11 px) | -2.26 (438 px) | -3.43 (1,017 px) |
  | camera in a tree (`midas-garden-tree`) | 35.31 | -0.53 (10 px) | -0.87 (182 px) | -3.00 (2,578 px) |
  | gate leaf (`midas-gate-leaf`) | 32.29 | -0.54 (9 px) | -0.70 (158 px) | -1.38 (953 px) |

  Mednafen ms of VDP1's list; no holes in any. Pictures (as now, each cut, where it changed): scratchpad
  treecut2/sheet_*.png. In the game: room quads already count their lines (facesroom.s DECIDE) and already drop
  one kind of face there (sparse textures), so the half-pixel test is a few instructions there; the tree's test
  about 16 instructions a face, for its own faces only (a flag from tools/diet.py, as the near cut's). Cards
  (faces too thin to have a side, drawn as a line edge on by design) would keep their line. Stills can't show a
  panel going as it turns past T while the camera moves: that needs the game.
- **The trees rebuilt, the user's plan (2026-12-15, 9c4fe78; tools/diet.py tree_diet).** Static 24 was three upright
  planes 60 degrees apart through the trunk, each a canopy half and a trunk half either side, each drawn both ways,
  and a flat leaf disc. Now: the trunk is one card that turns to face the camera (the animals' limb cards), in three
  bands of one plane's trunk picture, 8, 16 and 32 rows, 65, 33 and 17 texels across (1,592 texels a tree, 11,328
  before; 21 filled texels of the top band's far tips past a card's widest, 255 units either side, left out); each
  canopy plane's halves are strips 16 texels across round what's filled, as the Caves vines' sides (86% of the
  plane's texels: its dome is 64% filled); each placement draws the two planes most face on to the camera, leaving
  out the one most nearly edge on (draws.s .Lplant, a record for each plane left out and the same drawn small;
  types.h MeshPlant holds the planes' normals; no hysteresis yet: the planes swap where two are both 30 degrees off
  edge on, mirror images of each other). The near cut places the cards first and lets them go near the camera as
  the strips do. Mednafen VDP1's list: in the garden 40.85 -> 36.08 ms, the user's gate square 41.37 -> 38.70, the
  path 46.21 -> 42.61 (that before predates the gate fix), camera in a tree 35.31 -> 33.59, gate leaf 32.29 -> 29.52,
  passage gate 34.37 -> 32.99. Saturn (HW_LOG Remix traces, standing, build/night/g4_*): `midas-garden-path` 19.7
  -> 23.7 fps, VDP1 34.8 -> 33.1 (on the line: the gate leaf by the camera), the master 28.1 -> 27.1;
  `midas-garden-in` 29.9 fps, VDP1 30.9 -> 29.2, the master 25.8 + 7.4 waiting; `midas-passage` 29.9 fps, VDP1
  29.8 -> 28.8, the master 27.4 -> 28.7 (its draws 16.65 -> 17.95: a dozen trees, more corners and commands each),
  4.5 ms of the frame spare, the slave 9.2 idle. RAM: Midas's high work RAM 4.5 KB more (six tree records for two),
  50.4 KB left; Tihocan 26.6 KB.
- **The tree as one record (c970084), the user: the 4.5 KB was an implementation mistake.** It was six records (a
  plane left out each, and each drawn small), each its own corners and faces: 5,632 bytes for 1,496 before. Now one
  record and its small one, sharing their corners (the store keeps a record's header and corners once when another
  has the same: across the game too). Each plane's corners and quads are a run of their own; draws.s .Lplant puts
  the run of the plane most nearly edge on into the draw (DrawScene.bucket), its corners aren't projected and its
  quads skipped in facesmesh.s (mode's high half). Same lists (Mednafen, gate spot). High work RAM: Midas 56.7 KB
  left (54.9 before the trees' rebuild, 50.4 with six records), Tihocan 29.8 (26.6). The price: the DSP turns the
  plane left out too (Saturn 7.0 -> 7.4 ms) and the master waits on it, 1.0 ms more than with six records at
  `midas-gate-bars` (31.2) and `midas-passage` (29.7, 3.5 spare). Every level loads (levelsmoke).
- **The user at the open gate (2026-12-15, after the rebuild): `midas-gate-bars`, 68@58200:512:53687 heading 3e4a,
  the camera back in the passage (56677:-55:53635).** Saturn: 19.8 fps, VDP1 33.8 ms (0.5 over), the master 31.2.
  Mednafen VDP1 39.05: the garden (room 69) 13.6 (37% of its pixels seen; 2.7 ms of its faces wholly hidden), the
  passage by the camera (room 68, its railings) 5.9 (87% seen), the trees 5.5, room 70 past the arcade 4.1, the gate
  itself (DOOR_7) 2.0, Lara 1.7; small objects behind the hedges (statics 12, 21, 27-30) and the gorilla 3.1 ms of
  commands that leave nothing, static 30 0.74 of it (the gate fix's). 57% of VDP1's time goes on pixels painted over.
  The gate's bars hide little: what's behind them is drawn as it would be without them. Edge-on faces (half a pixel
  a line) -1.14 ms for 9 px here.
- **The tree's variants on the Saturn (2026-12-15, the user: Mednafen is no measuring stick for differences this
  thin; HW_LOG Remix traces, standing, build/night/sv_*).** VDP1 ms / the master's work ms / DSP ms:

  | Spot | strips 16, 2 planes (c970084) | strips, all 3 | whole halves, all 3 | whole halves, 2 planes |
  |---|---|---|---|---|
  | `midas-gate-bars` | 33.8 / 31.1 / 7.4 | 34.4 / 32.2 / 7.4 | 33.8 / 29.4 / 6.5 | 33.5 / 29.2 / 6.5 |
  | `midas-passage` | 28.8 / 29.8 / 7.5 | 29.4 / 30.5 / 7.5 | 28.8 / 28.1 / 6.6 | 28.5 / 27.9 / 6.6 |
  | `midas-garden-in` | 29.2 / 26.7 / 6.7 | | | 29.2 / 25.4 / 6.1 |
  | `midas-garden-tree` | 27.2 / 24.7 / 6.1 | | | 27.1 / 23.4 / 5.4 |

  The canopy's strips save VDP1 nothing on the Saturn (0 to 0.3 ms worse) and cost the master 1.3 to 1.9 ms and the
  DSP 0.6 to 0.9: each half was one face, so its strips are four times the faces and three times the corners (the
  vines' strips went the other way: a tube's 96 tiles became 32). Leaving the plane most nearly edge on out pays:
  VDP1 -0.3 to -0.6, the master -0.2 to -1.1. Mednafen had the strips 0.1 to 0.3 ms ahead on VDP1.
- **Whole halves (d21324d), then the edge-on rule (40cd59f), then static 30 (72c9747), the user's go-ahead; Saturn,
  standing (build/night/sv_v3_*, sv2_*):** VDP1 / the master's work, ms:

  | Spot | whole halves | + edge-on room faces | + static 30 cut to its room's window |
  |---|---|---|---|
  | `midas-gate-bars` | 33.5 / 29.2, 19.7 fps | 32.9 / 28.6, 25.6 fps | **32.1 / 28.0, 29.8 fps** |
  | `midas-passage` | 28.5 / 27.9 | 28.5 / 27.7 | **27.8 / 27.0** |

  The edge-on rule: a room face over 8 lines with under half a pixel of area for each (its diagonals' cross product
  under its lines) is left out, in facesroom.s DECIDE and faces.cpp's near path; every level. Static 30 (room 73)
  reaches up into room 74 through its ceiling: the reach table now names the room beyond (MSH9) and draws.cpp flags
  those the frame's walk lists, so a reaching static goes uncut only while a room it reaches into is in view.
- **The gate's lowest step on VDP2 (1b0aee5), the user's idea:** y 512 over x 56-58 z 50-54, everything draws over
  it. Saturn, union clip off then: the gate 32.1 -> 28.4 ms, a step before it 32.6 -> 29.1, the path 31.7 -> 29.7. The
  union clip now shares VDP1's user clip with a plane's own clips (96f5fa1: each clipped face goes on through a
  command setting the union clip again, faces.cpp clipMoved); planes.txt `clips union` keeps it on a plane level.
- **The garden's far end (the user's, 2026-12-15, spot `midas-arcade`, 69@67813:0:50277 heading c038): 20 fps, VDP1
  102%.** The camera there sits 3 units over the north walkway's top (y -768); a test build holds it at the overlay's
  cam row (`CAMERA_AT`, d41b1f9). Mednafen at that view, 39.6 ms of VDP1: the garden floor (y 0) 7.5, walls 3.6, the
  walkway's top seen edge on 3.0 for about 1,000 pixels, Lara 3.3, the urn 2.9, pillars 2.7, trees behind the urn and
  hedge 2.2 (15% seen), the hedge 2.0, room 70's high ceiling 1.8. Every option built and traced on the Saturn
  (HW_LOG Remix, standing, build/night/vs_*), VDP1 ms a list (two figures: lists alternating swept and unswept):

  | Option | far end | gate | a step before | in the garden |
  |---|---|---|---|---|
  | as the user had it (d41b1f9) | 34.0, 20 fps | 28.4 | 29.0 | 26.0 |
  | edge-on rule on split pieces (96f5fa1) | 33.2 / 36.0 | 28.4 | 29.0 | 26.0 |
  | + the high ceiling (y -2304) on VDP2 | 31.7 / 34.6 | 26.7 | 27.4 | 24.8 |
  | floor at y 0 instead + the ceiling | 27.6 | 30.0 | 30.6 | 25.0 |
  | **ceiling + thin strips left out (346f132, 19dd6c1)** | **30.3** | **26.5** | **27.2** | **23.5** |

  All but the far end held 29.9 fps throughout. The floor at y 0 loses the gate's step and its masks don't fit
  (the steps down to the gate are over the 16 sectors a dip may be), so the steps under it would show through.
  Thin strips: a face under 2 pixels thick that VDP1 walks over 24 times over; at the far end they were the
  walkway's top, among them a dark line drawn across the whole frame over Lara; priced on 35 stepwise captures
  across the game, no pixel left unwritten. Now the far end is 0.6 ms inside the erase's line (about 30.9), and the
  master works 29.3 ms a step before the gate.
- The user on the Saturn (2026-12-15, spot `midas-gate-through`, Lara 69@58477:512:53669 heading 5144, the camera
  back in the passage): black flickering under the far end of the ceiling. Room 73 (the hall past the garden's east
  wall, seen through room 70's high window) and the giant statue in it (static 30) are drawn past that window; the
  polygon ceiling painted over them, VDP2's can't. The ceiling now stops at x 63, the strip by the window polygons
  (40 tiles of 53): no black at that view (Mednafen); Saturn: the far end 30.5 ms (30.3 with the whole ceiling),
  steady 30 fps; the user's gate view 22.9 ms.
- Not done: at the held camera Mednafen leaves the walkway under the camera undrawn (a black wedge bottom left,
  about 6,000 pixels; the user's photo shows floor there).
- The Cistern, before merging (2026-12-16): the user felt it slower than main in a playthrough. Both spots are CPU
  bound on the Saturn. Two of the branch's costs fixed: every mesh's projection on the master had become calls and
  two runs (the slave's help f66cdec, the tree's record c970084), about 120 instructions a mesh, now inline again
  (ba4e407); the edge-on and thin-strip test ran on every room face of every level, now Palace Midas alone (3e1963c,
  the user's call), which also takes the Cistern's 1-pixel crack (bot chain tick 12000, room 3) away. Saturn,
  standing, two traces each (build/night/sl_*, sv_*):

  | | main | branch before | branch now |
  |---|---|---|---|
  | hall (`cistern`): spare a frame | 4.1 | 3.1 | 3.7 |
  | hall: the master's draws | 7.5 | 8.5 | 7.9 |
  | look-down (`cistern-flood-down`): frame | 35.2 | 38.0 | 36.4 |
  | look-down: the master's draws | 9.7 | 11.5 | 10.6 |

  With jobWritten inline too the look-down's draws were 10.4, but the code then crossed .rodata's 1 KB step and
  every level lost 1 KB of arena: it stays a call.

  What's left is small pieces the Saturn shows and Mednafen doesn't: the slave's rooms +0.15 (hall) / +0.6
  (look-down), the master's draws +0.4 / +0.75 (the window cut about 0.3-0.45 of it), and their knock-on: the slave
  gets less of the next frame's rooms done ahead, so the master projects more of them (+0.5) and the slave's update
  runs beside the master's chunks on the bus (+0.25). Tried off on the Saturn at the look-down, none of which
  shortened its frame: the slave's help, the turned near quads, the window cut (each saving shifts the shared water
  shimmers between the CPUs). Mednafen soak of the Cistern (the bot's route, 101,549 frames), the CPUs' margin at
  the 1st percentile: main 5.5 ms, branch before 3.5, now 4.0.

### 438. The slave could build the faces of the objects it projects
*Kind: speed · Size: estimated 3-4 ms of the master at Midas's garden passage, not built; +5.1 KB of RAM ·
Fix: medium, parked*

- Parked 2026-12-15, the user's call: RAM is tight. Kept as a speedup for later.
- Where things stand (branch `midas-garden`, f66cdec, issue 437): the slave projects the objects' vertices from
  the draw list's last draw back while the master works from the first on; whichever CPU gets to a draw first
  claims it (TAS on `gJobClaims`). The master still builds every face, so VDP1's list is the same command for
  command. Saturn at `midas-passage`: the master's draws 16.65 ms, 5.9 ms of the frame spare; the slave idle the
  last 9.4 ms of the frame.
- The step: the slave builds the faces of the draws it claims too. Faces are the larger part of a draw's cost on
  the master, so most of the slave's idle time could go to them: estimated 3-4 ms more off the master at the
  passage, not measured.
- What it needs:
  - An ordering table of the slave's own for its objects: heads and tails, `OT_SIZE + 1` = 1,282 two-byte
    entries each, 5,128 bytes of bss. The way around the RAM, the slave's faces linked into the master's table
    afterwards, costs the master time; not costed.
  - A range of command slots of its own in `gFrameCmds`, split from the master's, so neither writes over the
    other.
  - `facesJoinPairs` joining a third chain in each bucket, its place sort (`CommandList.byDepth`) taking both
    objects' chains together.
- What it changes: inside one depth bucket (or one place in it, where a level sorts by place) two objects' faces
  could draw in the other order, since the order made changes. The lists stop matching command for command, so
  the check is by eye and with the depth tools (`tools/depthsoak.py`), not a byte compare.
- RAM: Tihocan (LEVEL7B, the tightest level) has 26.7 KB of high work RAM left on the branch at 3957c4b
  (`tools/ramaudit.py --ps1 LEVEL7B`); the table alone would leave 21.7 KB, less the step's own code.

## Lara: movement, collision, water, controls

## Weapons and combat

## Creatures and AI

## Level logic, traps and objects

### 434. A shut door doesn't block the flipped copy of the room beyond it (122's fix half done)
*Closed 2026-12-13: branch `ps1-gaps`, the room beyond's flipped copy shut too (retail's d2flip); Atlantis' start keeps the camera behind Lara in the dark (seen in Mednafen, the user agreed). Door sectors copied at most 88 more (Great Pyramid), of 40,000-60,000 the levels leave.*

*Severity: visible / gameplay · Confidence: confirmed (overlay, code) · Fix: small (object.h Door::setDoorState)*

- **Retail:** InitialiseDoor (TR1X door.c) shuts four sectors: the door's own
  room's and its flipped copy's (d1, d1flip), and the room beyond's and its
  flipped copy's (d2, d2flip).
- **Ours:** `Door::action` shuts d1, d1flip and d2; the room beyond's flipped
  copy (d2flip) is left open. Flips swap the rooms' sector arrays, so with the
  map flipped the room beyond has no shut sector.
- **Seen:** Atlantis' start. Lara starts on the square that flips rooms 12, 9
  and 7 to their dark copies. With room 12's copy open at the shut doors behind
  her (room 63's two DOOR_3, 128 and 129), the camera backs through the
  doorway into room 63 (overlay: cam 63 at z 9250) and shows the doors close
  up, Lara out of sight, until the lights come back (main: when she walks
  five squares on; with 406, after the flicker's 3 s). The PS1 shows her in
  the dark corridor.
- **Also:** with the map flipped Lara could walk into such a doorway; every
  level with a door whose far room has a flipped copy (122's list).


## Inventory, HUD, saves and game flow

### 497. The inventory's items sorted wrong as they turn, the guns worst
*Severity: visible · Confidence: confirmed · Fix: on main (2026-12-31, Alan's OK), timed on the Saturn*

- Reported 2026-12-28 (playtest): "As the guns rotate they have very bad depth failures."
- **Cause:** each face went into a bucket by its own depth. A gun's faces are long and thin and lie within a few buckets of
  one another, so what lay behind was drawn over what lay before.
- **Now:** each item has one to three orders of all its faces, by the side it is seen from, and up to two for its opening,
  worked out on the PC against a depth test (`tools/ringorder.py`, kept in `tools/ringorder.txt`, packed with the ring's
  meshes). The game follows the list, the whole item in one bucket (`renderer/ring.cpp`): nothing is compared as it runs.
- **Wrong pixels a frame** against the nearest face at each pixel, the item in front spinning, new orders (the game's own
  frames, Mednafen, Caves; mean of 8, the most): pistols 1.4, 9; shotgun 1.0, 5; magnums 5.9, 25; uzis 1.4, 4; large
  medipack 1.0, 8; small 0.2, 2; compass 0.2, 2. As items open, by the PC's sums only: uzis 19.5 a view and the compass 8.1
  (102 at the most), the rest under 8.
- **Memory:** no high work RAM, to the byte, in every build: the ring's code (1.6 KB) runs from low work RAM (saturn.ld
  .lowcode), which has 2 KB less for it. The orders take 2.2 to 2.7 KB a level in VDP2's memory, beside the ring's meshes. The Caves
  at Remix with Multiply Light off have no room there for either, and keep both in low work RAM (26 KB, of 190 to spare): they
  were in high work RAM, which has 26 KB more for it. The first frame of the ring is about 5 ms longer there for the copy
  (91 to 96), which every other level makes from VDP2's memory.
- **Time**, on the Saturn, the ring turning in the Caves with seven items: 15.1 ms of 33.4 a frame, 15.7 at the most, against
  10.9 with the faces' own buckets; no frame dropped (MEASURE_PAD=8, MEASURE_RING=0 for the old order).
- Opened, turned round and closed in all 16 levels in all five sets of levels, with every gun, medipack and key (Mednafen).
- Before it a sort that compared each pair of faces as the game ran: 7 KB of high work RAM and 17 to 26 ms, as good to a
  pixel or two. Kept in `lab/ringsort`.

### 396. A load puts back the Lighting and Shadows choices the game was saved with
*Severity: usability · Confidence: confirmed · Fix: small, the user's call on the rule*

- Reported 2026-11-30 (playtest): change Lighting, load a save, and the save's choice comes back, so a reload can never change it.
- **Ours:** there is no settings file: `osSaveGame` writes `gPs1ColoursWanted` and `gShadowsOriginal` into the saved progress and `osLoadGame` puts them back (586a122, 9bc4eaa).

### 198. Animation interpolation lerps relative matrices, not two full stacks
*Severity: subtle (drawing only) · Confidence: confirmed · Fix: medium · Audit:
MATH-4*

- **Retail:** keeps two matrix stacks, one for keyframe A and one for B, built
  with phd_TranslateRel_I (`060148e0`), phd_RotYXZpack_I (`060149dc`) and
  phd_PushMatrix_I/PopMatrix_I (`060147dc`/`060147bc`). Each node's absolute
  matrix is lerped exactly: averaged for rate 2, (b − a)·frac/rate otherwise
  (InterpolateMatrix `06014a60`).
- **Ours:** `matrixFrameLerp` (`openlara/common.cpp:1428`) rotates A and B on the
  already-lerped parent, then lerps. The result is lerp(P·RA, P·RB) instead of
  lerp(PA·RA, PB·RB).
- **Error:** second order, t(1 − t)(PA − PB)(RA − RB). That is roughly 1% of bone
  length when both the parent and the child move about 11° per keyframe: about 3
  units on a 300-unit limb. Retail's shrinking of limb ends on fast mid-frames
  isn't reproduced either.
- **Fix:** add a second stack. It costs roughly the same, since we already rotate
  twice per node.

## Audio

Differences the user found in play, 2026-11-29. Issues 380 and 381 are retail
Saturn's own data: its level files lost sound data that the PlayStation's
files (and PC TR1, which TRX plays) still have.

### 382. CUT1 may end before its last line ("thank you, I will")
*Severity: audible · Confidence: likely (one cause found, not yet heard fixed) · Fix: small*

- Reported in play: the cutscene after Qualopec cuts Lara off after "thank you".
- Retail's StartSyncedAudio (`0603c794`) waits for the drive to report PLAY however long that takes, then starts the pictures; the cutscene ends with its 1600th camera frame (53.3 s), and track 23's speech runs to about 53.0 s, so the margin is tight.
- Ours gave up waiting after 20,000 status reads: 20 vblanks in Mednafen, where the seek to track 23 took 33. So the pictures started about 0.2 s ahead of the audio and ended that much before its end. A slower seek on the Saturn would cut more.
- Fix committed with this entry: wait up to about 15 s of reads (`saturn/cd.cpp` `cdWaitPlaying`). Not yet heard in play; if the line is still cut, look for more lead between PLAY and the audio.
- 2026-12-23: the larger cause is likely issue 459, the scene's camera starting 60 frames in, which ends it 2 s early.

### 493. The attract demos go wrong once the game is finished (a retail bug)
*Severity: visible · Confidence: confirmed (ours and retail Saturn, in Mednafen) · Fix: done on branch `demo-sync`; on main 2026-12-28, Alan's OK; run on the Saturn*

- Alan, 2026-12-27, New Order 5 on the Saturn: the attract demo with the wolf fight (Vilcabamba) always parts from its recording. His game was in the bonus game (issue 156) that evening: every gun in level 2, no ammo counts.
- **Cause:** in the bonus game every creature has twice its hit points (`ItemObj::init`, retail's InitialiseItem), in the demos too. The wolves outlive what the recorded input knows, and the random numbers and then Lara's path part.
- **Retail does it:** StartDemo (`06011d48`) puts by the level's start alone and leaves the bonus flag (`06092491`). A retail disc left at Press START matches the demo on record; with the flag poked to 1 there, it parts at tick 203 of 1,020, and New Order 5's disc with our flag poked parts at the same tick with the same random seeds after.
- **Fix, TRX's way** (its issue 2904): no doubling while a demo plays (`gDemo`). The flag and the bonus game are untouched.
- **Checked on the host:** with the fix both demos match retail on every tick, flag on or off (without it, flag on: Vilcabamba parts at tick 203, Lost Valley at 736 of 921).
- **No other cause found:** with the flag off both demos match retail on the host, also with 2, 3 and 5 ticks a frame, low work RAM filled with 0x55 or 0xFF at the start, and on all four sets of level data; Vilcabamba also after play in 8B, 8C, 10B and 10C. New Order 5's disc in Mednafen plays Vilcabamba as retail to its end, also with both caches modelled and the CPUs slowed to the Saturn's pace. Its Lost Valley plays as retail to its end too (caches not modelled). A disc of this branch with the flag poked plays Vilcabamba as retail to its end.
- **Read on the Saturn, 2026-12-28:** no second cause. Alan saw the wolf fight go wrong on New Order 5 after a power-on, and had likely loaded his finished save first; a finished save has no effect until it is loaded (`readSaveProgress` puts the progress back, and .bss is zeroed at boot). New Order 6's code with `make disc DEMO_CHECK=1` (branch `demo-check`: each tick held against the original's, shown over the demo), nobody at the pad: from a cold start with no save, two plays of each demo the same as the original to the last tick (1019, 920); with the game marked finished (`DEMO_CHECK=2` sets the flag as the demo starts, no save loaded), one play of each the same too. Before that, in Mednafen, garbage in all unloaded RAM at power-on, modelled caches and slowed CPUs changed nothing, nor did 200 host runs of each at 1 to 5 ticks a frame at random.
- **Host switches:** `BONUS=1`, `DEMO_AFTER=TICK` (starts a demo as the title does; `DEMO=1` with `BONUS=1` hands Lara the uzis, which a real demo doesn't), `DELTA=N` ticks a frame, `POISON=BYTE`.

### 492. Great Pyramid: squares of lava across the screen in the corridor where it flows in
*Severity: visible - Confidence: confirmed (Mednafen; the original Saturn and the PlayStation at the same spot) - Fix: on branch `lava-triangles` (2026-12-27), in the level data; on main 2026-12-29, Alan's OK; not run on the Saturn*

- Alan, 2026-12-27, on the Saturn (New Order 5), with a video: a big quad warps across the screen running through the corridor (LEVEL10C room 19, items 15 to 18). On main too, so not the drawing order.
- **Cause:** the lava's two sides are each one big textured triangle. The game draws such a triangle as a parallelogram whose texture ends each line at the long edge, and these two textures (643, 644) have no version cut so. The whole square showed beside the lava, and filled the screen as the camera passed it.
- **A second fault in the same faces:** with the camera close to the side's plane its corners land far off the screen, each is held to VDP1's range by itself, and the long edge's slope changes enough to bring it across the screen for one frame.
- **The original Saturn** draws the same square and the same sweep. The PlayStation has no square; a flash like the second fault was seen there in one picture.
- **Fix:** `tools/mesh_edits/LEVEL10B/lava.json` and `LEVEL10C/lava.json`: each side two plain triangles, split at the front's own corner (no new vertices), which both draws them as triangles and keeps a near one off the screen. Two faces more for each block of lava. Of all the levels' packed files only those two levels' .PKD and .MSH change; .MSH 48 bytes more in LEVEL10C, 112 in LEVEL10B, the textures the same.
- Seen, Mednafen: Lara running the whole corridor, every vertical blank, main beside this: no square, no sweep. Atlantis's lava (LEVEL10B room 71) looks the same before and after from the front, its sides being against the walls.
- Not touched: ADAM's meshes 183, 187 and 189 have triangles with the same missing cut, 16 x 16. Not looked at in the game.
### 491. Atlantis: Lara slides off a shut trap door as off a slope
*Severity: gameplay - Confidence: confirmed (ours, retail Saturn and PlayStation) - Fix: on main (2026-12-31, Alan's OK); not run on the Saturn*

- Alan, 2026-12-27, playing on the Saturn: LEVEL10B's throne room (47) has two wall switches with a trap door before each. Lara can't stand on the left one (item 102), so its switch can't be thrown. The right one (item 103) is fine, and both ways lead to the same place.
- **Cause:** ours. The floor of the shaft 2,816 under trap door 102 slopes by 3, a steep one, and Lara was given that slope on the lid. Under 103 it slopes by 2.
- **Retail:** GetTiltType (`0600e8f0`) answers no tilt when the floor is more than 512 below her, and TestLaraSlide (`0601e404`) and LaraSlideSlope (`0601d658`) read that. The same walk in Mednafen: retail Saturn and the PlayStation's stand on 102, ours stopped at its edge.
- **Where else:** no other trap door in the game has a steep floor under it.
- **Fix:** `collideRoom` (`openlara/item.h`) has retail's test, and both slide checks (`openlara/lara.h`) read the tilt.
- Mednafen: she stands on both, throws both switches, both open under her, and she slides on the steep floor below 102.
- The rest of the game, host builds with and without the fix: the bot's 15 levels played to their ends (1,215,004 ticks) and 492 random players of up to 1,500 ticks let loose along them all came out the same.

### 489. Atlantis: pulling an underwater lever plays its sound twice
*Severity: audible · Confidence: confirmed (ours, retail Saturn and PlayStation) · Fix: done on branch `atlantis-lever`, the lever's own sounds dropped as issue 400's were; on main 2026-12-26, Alan's OK; not run on the Saturn*

- Alan, 2026-12-26, playing on the Saturn: the pull sound came twice at an underwater lever of Atlantis after a save crystal. The photo's red panel is behind item 62 (room 29).
- **Cause:** issue 400's fault in another object. Atlantis is the one level whose underwater lever (object 56) plays the pull, sound 61, itself: at frames 59 and 60 of its two pull animations. Lara's underwater pull (her animation 129) plays it at frame 58 in every level. Both discs' files have the same. The two play from different places, so neither the original's slots nor ours take them for one sound.
- **Retail Saturn does it:** at item 55 (room 21) and item 62, Sound_Effect (`060236e0`) is asked for 61 by Lara (`060206f8`) and by the lever (`0600fa82`) 2 vblanks apart. The PlayStation's recorded sound at item 55 has the sample twice, 35 ms apart, the second match weak. Ours at item 55, from `gSlots`: two voices 2 vblanks apart.
- **Other levers:** over the bot's runs of the levels with underwater levers (2, 4, 7A, 7B, 8A, 8C, 10B) and Natla's Mines, only Atlantis' two play twice; wall switches play once.
- **Fix:** the packer's `switch_sounds` takes the underwater lever too. Only LEVEL10B's animation commands change by it. A disc started at item 62: one 61 on the pull, Lara's, then the door's 64. The bot's Atlantis run on the fixed level: one 61 at each of the two pulls.
- **What goes with it:** item 55 is on a timer and springs back after about 49 s; the lever played 61 then as well, heard only with the camera under water and within 8,192 units. It is now silent, as every other lever's return is.

### 400. A switch pull plays its sound twice
*PS1 gap (2026-12-05): the Saturn data plays the switch's own sounds at frame 0 of its animations, the PS1 at 20 and 17; Lara's play at 22 and 14. Both use a mode that ignores a repeat only from the same spot, so the Saturn's land about 22 frames (0.7 s) apart and the PS1's about 2. `psx-sounds` keeps the Saturn's frames.*
*Severity: audible · Confidence: confirmed (retail Saturn, PlayStation and ours) · Fix: done on branch `mines-switch-falls`, the switch's own sounds dropped (the user's call, 2026-12-13)*

- The user, 2026-12-05, in Mednafen at Natla's Mines, the switch in room 12 (item 10, at 55808, -5376, 31232; a test disc with Lara started beside it, built from f371f56): pulling it gives two switch sounds, not one.
- **Only this switch.** In every level both discs have, the switch object (55) has no sound of its own and Lara's switch animations (63 down, 64 up) play 38 at frame 22 and 57 at frame 14. Natla's Mines is the one level whose switch object plays them too: the Saturn's file on its animations' first frame, the PlayStation's at 20 and 17. No other sound in the game is played at other frames on the two discs (`build/ps1audit/data/out/anim_commands.txt`).
- **Retail Saturn plays both, 2026-12-13.** A retail disc with Lara started in the switch's sector (`tools/retail_start.py ... LEVEL10A 12:3:1:180`), walked to the wall, B pressed; log breakpoints on Sound_Effect (`060236e0`) and the one-shot sample start (`0603c478`): down, 38 from the switch (`0600fa82`, the item animation's sound command) and 38 from Lara (`060206f8`, flags 2) 44 vblanks apart, each starting a sample; up, 57 twice 28 vblanks apart, each starting a sample. Retail's slot search (`06023af4`) keys a slot by sound and position, so the switch's and Lara's never merge. (Pushed up while the switch's trigger camera still showed the far door, both 57s were out of hearing: Sound_Effect's 8,192-unit box round the listener, which sat at the fixed camera 17,408 away. Waiting for the camera back, both played.) Scripts and results in `build/retail_spots/switch400/` (main checkout: `retail400.py`, and `retail400b.py`, which steps Sound_Effect for one sound).
- **Ours did the same:** the same data and the same slot rule (`soundPlay`, item.h). Counted from the sound slot table (`gSlots`, read every frame: the logic runs on the slave, where Mednafen's breakpoints don't fire), a spot disc with Lara at the switch (`AT_START=12@55808:-5376:30820 AT_YAW=0x8000 tools/hwtest.sh at`; `build/scripts400/ours400.py` in `../trs_mines`): down 44 vblanks apart, up 28.
- **First fix tried (f9a6c7d, reverted):** the PlayStation's frames for the switch's sounds. Counted the same way: down 4 vblanks apart (2 ticks, 67 ms), up 6 (3 ticks, 100 ms). The user listened to the retail PlayStation at the switch (`build/ps1/mines_switch`, `tools/ps1spot.py ... 12@55808:-5376:31232 0x8000 LEVEL10A 13`, its state after the level's videos `build/ps1/mines_switch_check/at_switch.mc0`; play.py `ps1-mines-switch`): two switch sounds there too, nearly on top of each other. So the double is a bug on both discs.
- **The fix:** our version plays each once. The packer's `switch_sounds` drops every sound command of the wall switch's (object 55) animations, leaving Lara's switch animations (63 down, 64 up) to play 38 and 57, as at every other switch; Natla's Mines is the only level it changes ("the switch's own sounds [38, 57] dropped"). Counted from gSlots on a spot disc (`build/disc_switch_fixed` in `../trs_mines`): one 38 on the pull down, one 57 on the push up, both from Lara's position.
- TRX: its Mines injections leave the switch's sound commands alone (`mines_door_sfx.bin` adds door sounds to another object), so TRX plays whatever the PC level has; the PC data isn't here to check.

## Scene look: lighting and effects

### 389. Many more depth errors than retail: faces drawn over what stands in front of them
*Severity: visible everywhere · Confidence: confirmed in CUT1 (side by side), suspected in play · Fix: unknown*

- Reported 2026-11-30: the user watched CUT1 (the cutscene after Qualopec) in our build and retail Saturn side by side in Mednafen. Ours shows far more faces drawn in the wrong order than retail, and in last night's playtest many depth errors looked like part of an old 3D game, but retail draws the same scenes better.
- What is known of retail's order (issue 263's notes): every piece keeps its own depth key, a room face its farthest corner, a mesh face its mean depth; the slave sorts them by the whole key, a two-pass radix sort (`06008fdc` high byte, `06008a7a` low byte), one depth unit wide. Ours sorts in buckets 16 units wide, plus the column and stamp hints (`saturn/depth_hints.txt`), the near splits, VDP2 planes and occlusion shapes, any of which can differ.
- Read from retail's code, 2026-11-30: a mesh quad's key is the mean of its four corners' depths, a triangle's ((A + B) / 2 + C) / 2 (`0603e2de`, `0603e4f6`), kept in the command's last word in whole units. The flush (`06008a7a`) leaves faces of one key in the order they were made: the later one on top. Nothing else: no layers, no bias, no per-object order. Ours has the same two rules (farthest corner, mean), but 16 units to a bucket, faces of one bucket in the reverse of the order made (the first made on top), and in a bucket every room face before every mesh face.
- Tried in retail, 2026-11-30: its flush's second pass masked to 16 units (one instruction, `06008a7e` 600c to c9f0, poked from a save state, the same frame drawn both ways). 8 frames of CUT1: 126 to 470 pixels change a frame, all on Lara and Larson (limbs against bodies); masked to 64 units, 650 to 1,686. Ours at the same camera frames shows the same kind: Lara's upper arm behind her chest at frame 600, Larson's forearm at 1001. Pictures and scripts in `build/depthstudy`; our CUT1 disc is `build/depth_cut1`. Not yet shown: that the key's width and the order inside a bucket are the whole difference (the diet's merged faces could add).
- Built on branch `fine-keys`, 2026-11-30: room and mesh faces keep the low 4 bits of their depth in the command's last word, and the join (`facesjoin.s`) orders each bucket by them, ties as made. CUT1: 660 to 1,170 pixels change a frame; Lara's shoulder (frame 261) and upper arm (600) come out as retail's. Join, Mednafen `frameprof`, both CPUs: ledge 0.92 to 2.73 ms, Cistern diagonal 0.84 to 2.64 ms (a first trial in C: 4.16 and 4.00; that trial on the Saturn at the Cistern diagonal: 1.01 to 4.77 ms, 29.9 fps both). Sprites, shimmers and hinted faces carry no bits yet. Not on main: how many errors it removes isn't counted yet.
- Larson gone at CUT1's end was not the order: the cull sphere was turned by the item's quarter turn, 38 degrees from his body. Fixed for cutscene levels (06a7e25); in play the true angle let 25 more meshes through at the Cistern diagonal for the same picture, issue 218's trade.
- Measured, 2026-11-30, `tools/depthstudy.py` (a `DEPTH_STUDY` build keeps each face's corners' depths; the tool draws the captured list with the fork's VDP1 code and counts pixels where the face painted last lies behind the nearest one written there, a pixel of slack either way, 1% + 4 units allowed; its own 'today' order is the order drawn in every frame checked). CUT1, 161 frames, one every 20 vertical blanks: 84.3 wrong pixels a frame as drawn, 60.2 in retail's order (one unit of depth); frames with 200 or more wrong, 9 and 1. Nearly all of it either way is an item's faces against its own (81.8 and 57.7): Lara's and Larson's limbs against their bodies. So the finer order takes away 29% there and the rest is the mean-depth rule itself, retail's too.
- A soak over the whole 100% run (`build/bot/CHAIN_ab8a.rpl` on a `DEPTH_STUDY` replay disc, `capture --replay`, a frame every 600 vertical blanks, into `build/depthstudy/soak`) runs at about 50 vertical blanks a second in Mednafen: about 12 hours for the run.
- The soak stopped drawing after CUT1 (vertical blank 309,000 of the run), cause not found: a study disc started at LEVEL4 draws, and one started at CUT1 with no replay reaches the save prompt and keeps drawing, so it is the video after the cutscene or the replay's input at that prompt. 511 frames of the first four levels were captured before it. Wrong pixels a frame, as drawn and in retail's order: Caves 62.1 and 56.7, Vilcabamba 64.9 and 52.7, Lost Valley 158.5 and 124.7, Qualopec 110.1 and 87.6; all 104.0 and 83.3. The tool's 'today' order was the order drawn in 501 of the 511 (the 10 not looked into).
- Retail's order went on to main 2026-12-01 (ed73782), at the user's word, for now.
- Which part of retail's order does the work, scored on those 511 frames and CUT1's 161 (`build/depthstudy/variants.py`): for room faces it is the order made, not the finer depth (room over room 44.8 with the last made first, 26.8 as made at 16 units, 29.6 at one unit); for mesh faces in play the last made first is as good as the depth to a unit (an item's own faces 29.2 and 28.9, and sorting helps a frame as often as it hurts one), and as made is bad (45.1); in CUT1 the depth to a unit is what takes an item's own faces from 81.8 to 57.7. What retail's order has and rooms as made lacks: a mesh face drawn before a room face of the same bucket that lies nearer (object over room 22.1 against 17.4).
- Branch `mesh-keys` (worktree `../trs_finekeys`, af4be03 and 0577351), 2026-12-01: room faces are added at their bucket's end (`facesroom.s` LINK, `faces.cpp` linked), so the join takes the rooms' chain as it stands and reads no room command; mesh commands are shared out by place only in cutscene levels (`FrameLevel.meshesByDepth`), and go the last made first elsewhere. Mednafen `frameprof`, cycles a list, old order / retail's on main / the branch: join, both CPUs, ledge 0.92 / 2.72 / 1.01 ms, Cistern diagonal 0.89 / 2.64 / 0.99 ms; `facesRoomAsm` ledge 9.14 / 9.25 / 9.28 ms, Cistern 8.87 / 8.90 / 8.98 ms. With the meshes by depth everywhere the join is 1.51 and 1.39 ms. Study discs of the branch: CUT1, 138 frames, 87.5 wrong pixels a frame in the old order, 65.1 drawn, 64.0 in retail's; Caves and Vilcabamba by the replay, 241 frames, meshes by depth everywhere, 67.1 old, 57.5 drawn, 56.1 retail's (58.8 with the meshes the last made first). The tool's order was the one drawn in 138 of 138 and 35 of 38. Not on main: the user's call.
- On the Saturn, 2026-12-01, self-tracing discs (`HW_TRACE_AT=240 tools/hwtest.sh`, `tools/hwtrace.py`) of the old order (b0f30ba), retail's (ed73782) and the branch (0577351) from one checkout, 7 frames each, one run each, all 29.9 fps; ms a frame, old / retail's / branch. Cistern diagonal: join 1.03 / 1.89 + the slave's 1.20 / 1.17; rooms 15.21 / 15.19 / 15.34; the master's wait for the tick (its spare time) 14.43 / 7.03 / 14.21, retail's frames also waiting 4.79 on the slave. Ledge: join 1.61 / 3.69 / 1.81; rooms 14.24 / 14.24 / 14.37; wait for the tick 8.76 / 6.90 / 8.69.
- The draw order hints against the three orders, 2026-12-01, `DEPTH_STUDY` discs of the branch built with `saturn/depth_hints.txt` as it is and emptied, 2 frames a spot. The icicle (Lara at 13@29184:4352:48640, heading 4000): without its hint 66 pixels of it show through room 13's floor in the old order, the branch's and retail's alike; with the hint none. So no order of the three does a hint's work: the thing lies behind the face's plane but nearer than the face's farthest corner, issue 299's door again. The two plank hints changed nothing at `caves-planks` or at 14@25088:4608:56832: not shown at work, their own view not found.
- Next: capture matched frames of CUT1 (the cutscene's camera frames are the same in both: `build/cutcmp`'s method) where the user sees errors, name each wrong pair (which faces, which keys, ours and retail's), and find which difference in the ordering causes them; then the same at spots in play. Tools: `tools/depthcheck.py`, `tools/stepwise.py`.

### 401. Natla's Mines: a waterfall seen from under water shows green where it should be see-through
*Severity: visible · Confidence: confirmed (ours striped, retail not, same view) · Fix: done on branch `mines-switch-falls`*

- The user, 2026-12-05, in Mednafen (a test disc from f371f56 or 75aebff, Lara swimming, her air bar up): the waterfall has upright green-teal bands in it where the texture should be see-through. Their picture is in the session's notes only; the spot was not recorded (near the level's start: they had swum from the corridor of room 12).
- **The waterfall** (found 2026-12-13): one sheet at x 54272, z 26624..27648, y -8960 down to the water at -5120, drawn on the portal between rooms 3 and 5 from both sides (room 3's quad textured 32, room 5's 33; animated textures 32..35, see-through texels on). It falls into the water of rooms 4 and 8; its sound source is at 54016, -7040, 27136 (the PlayStation's sound sources, 380).
- **Looked at, 2026-12-13, branch `mines-switch-falls`:** Lara under water in room 4 at 52736, -3584, 27136 facing east (`AT_START=4@52736:-3584:27136 AT_YAW=0x4000`), looking up through the surface at the sheet, and retail at the same spot (`build/retail_spots/retail_spot.py falls401 13 LEVEL10A 4:6:6:90 52736 -3584 27136 4000`). Both show the sheet with dark teal upright streaks where its see-through texels let room 5's rock through, tinted as everything is under water; side by side they look alike (`build/falls401/ours_vs_retail.png` in the worktree `../trs_mines`). So that view isn't the defect, or not a difference from retail. A try from room 8 (55040, -3840, 27136) put the camera in a narrow shaft against Lara, no use.
- **The user's view, 2026-12-13:** Lara in room 5 at 55604, -5376, 27030 heading b6cc, looking at the sheet through the doorway (state `build/falls401/user/now.mc0` in `../trs_mines`, saved from their window; retail at the same spot `build/retail_spots/falls401b/standing.png`, no green). Stepped a frame at a time: the bands come and go, about 20 frames on and 18 off, so pictures can miss them (the under-water look above did).
- **Cause:** the sheet's animated range is textures 32-35, and the game turns a range's texture entries round, attribute and all. Faces mark a texture see-through only when they draw it: rooms 3 and 5 draw 32 and 33, so 34 and 35 stayed opaque, and while they were up the sheet was drawn with VDP1's transparent pixels on (`stepwise` capture: the same face pmod 008c in a clean frame, 00cc in a green one), its see-through texels in colour 0's table entry, green.
- **Fix:** the packer's `share_see_through` marks every texture of an animated range see-through when any is. Five other levels' raw data has such mixed ranges (Khamoon, Obelisk, Sanctuary, CUT3, CUT4), but no packed face draws their see-through members (water textures, taken as shimmers), so only Natla's Mines changes. A fresh spot disc at the user's view (`build/disc_falls_fixed`), 90 frames one at a time: no green.

### 427. Distance sort trial: vines flicker in depth as the camera turns on the spot
*Severity: visible, branch `sort-distance` only · Confidence: suspected (the cause is reasoned, not measured) · Fix: small to medium, the per-face code timed again*

- The user, 2026-12-06, Mednafen, branch `sort-distance` at 8f67537 (a face's distance = its mean depth times the factor of the 8 x 8 pixel cell of the frame its middle lies in): in the Caves the vines just ahead of the spot of `build/depth_cases/distance/vines_noshadow.mc0` (static 8, 65 faces) flicker against what is behind them, only while looking around; still, they hold.
- Not reproduced: `tools/depthsee.py state` on that state finds 14 wrong pixels a frame standing still (room 26 over static 6, 12 of them), and 14 to 17 a frame over 40 frames with LEFT held and 50 with Y and LEFT held. The frames' lists do change, so the camera moved; the vines never came out wrong in them.
- The suspected cause: the factor changes in steps from cell to cell, by up to 12 parts in 512 between neighbours at the frame's edge, about 1.8% of the distance. At a distance of 2,000 that is about 36 units, two buckets. A face whose middle crosses a cell line as the view turns jumps that far at once, past faces a bucket or two from it. True straight-line distance does not change at all when the camera turns on the spot.
- To settle it: a state saved with the vines in the wrong order (the user stops turning mid-flicker), then the two faces' numbers read in `tools/depth3d.py --trial factor`: a cell line between them or not.
- If it is the steps: a factor that changes smoothly, from a finer table, or worked out from how far the face's middle is from the frame's centre (two multiplies and a short table). Either changes the per-face code of `facesmesh.s` and `facesroom.s`.

### 435. Seven levels can't take rooms or objects past 16 steps dark: no VDP1 room for the darkened colour tables
*Severity: visible (dark doorways and the fog's last stretch step into black, the Colosseum's old pop-in look) · Confidence: confirmed at Midas in Mednafen; the other six worked out from their texture sizes · Fix: small to medium, the user's call between the options below*

- Reported 2026-12-13, the user on the Saturn (a release build) and in Mednafen (main f6f02f8, HW_LOG): Palace Midas, room 29 (the hub: tall pillars, three gorillas), facing the dark doorway ahead. The ceiling's last textured row ends on a dim texture and the faces past it are solid black: a hard edge that reads as pop-in, as the Colosseum's fog did before 398's rebase. Spot `midas-hub` (`tools/hwtest.sh`: Lara 29@26554:-4352:36646 heading 09fb); the user's state `build/midas_hub/user.mc0` in the main checkout, made on `build/disc_midas_main` (f6f02f8, HW_LOG, Remix).
- The frame (`tools/stepwise.py capture` from that state, VDP1's list read back): all 504 textured faces draw on their texture's own colour table, none on a darkened copy. The ceiling texture (7eca0, its table's brightest 20 of 31) is on 38 faces; the last row's far corners sit at gouraud -16, and the faces past them are flat black polygons (every corner past the texture's black). So the row keeps texels up to 4 of 31 and its neighbour is 0.
- The shades ask for more: the texture's class (38) ends 16 steps (0x0000), then deep 18, 19, 20, 20, 20, 20 (`SHADE_DEEP`), so the dark corners go to `rebaseDeep` for a darkened copy. None can be made: `gShadeCaches[0]` and `[1]` hold `vram = 0`. `renderLevelInit` gives the shaded copies 16 KB of VDP1 VRAM (2 x 256 tables of 32 bytes) only when the full-res texture pool can spare it above `DETAIL_MIN_FULL_SLOTS` (40 slots of 2 KB; the inventory's items take 36). Midas's pool is 47 slots, 46 after the shimmers' 1 KB: 12 KB spare. `darkenedCopy` returns 0 and each deep face falls back to gouraud alone, which stops at 16 steps.
- Every level, the spare worked out from its .TEX size as `detailInit` places the pool (Midas's figure matches the game's `gSet.pools[0]` = 46), both Lighting choices alike: Lost Valley 4 KB, Qualopec 10, Midas 12, Tihocan 12, Obelisk 2, Natla's Mines 14, Atlantis 0 have no copies; Gym 104, Caves 62, Vilcabamba 28, Folly 22, Colosseum 40, Cistern 66, Khamoon 24, Sanctuary 36, Pyramid 28 have them.
- What those seven lose: no room face darker than 16 steps off its own table, so nothing brighter than 16 of 31 reaches black (very dark rooms, and the fog's last stretch: 398's fade-out is off there); objects alike (their 17 to 22 steps ride the same copies); and the copies' own saving, one-shade faces drawn without gouraud.
- Ways to make room, none chosen: (a) a smaller cache where space is short, 128 tables a CPU in 8 KB (Midas, Tihocan, Qualopec and the Mines fit; more misses, so more faces back on gouraud alone in a busy frame); (b) `DETAIL_MIN_FULL_SLOTS` 40 to 36, the inventory's floor (8 KB more in every level; fewer slots for near full-res textures); (c) part of the mip pools (64 + 64 slots, 40 KB in all); (d) less of the level's own textures in VRAM. Lost Valley, Obelisk and Atlantis need more than (a) or (b) alone.
- **The study, 2026-12-13** (`tools/vramstudy.py`; the user's page of Sanctuary's blob, owner by owner): VDP1's 512 KB are 70 KB of command list and gouraud tables, the level's blob (objects' textures 133-238 KB, sprites 50-84, room colour tables 8-26, turned copies 0-20, the diet's cards 0-20), then the room texture cache. Sanctuary and the Great Pyramid had no far pools at all (768 bytes and 9.8 KB short), their far faces drawn from full-res slots. In the blob: Lara's special model (`LARA_SPEC`, 19-32 KB) in every level though only the Gym, Midas and Lost Valley swap it onto her; and texel blocks stored twice (19-71 KB a level: Lara's skin among her weapon models, the centaur's among the winged mutant's, door 6's among door 5's).
- **Fixed on branch `deep-copies`, the user's call** (they also named streaming objects' textures as a later candidate): the packer packs Lara's special model without faces where the game never draws it (`Packer.undrawn_meshes`; a mesh sharing data with a drawn one stays), and `drop_unread` reads each identical texel block and colour table once. Every texture of every level (cutscenes and the title too) draws the same pixels and colours by the key that made it (old and new packs compared); the blob is 21-74 KB smaller, the mesh store up to 4 KB. Every level now has the shaded copies AND the far pools, 18 KB spare above the floor at the tightest (Obelisk), 108 KB at most. Mednafen: the user's Midas doorway fades to black (`build/midas_hub/ab` in the main checkout); the Colosseum's arena-fog frames are pixel-identical, the level loading 16 frames sooner; Sanctuary and Atlantis start and draw, Sanctuary's pools read back 64 full-res + 64 + 64 with the copies in. Saturn not run yet.
- **What the game uses a frame** (a `VRAM_STUDY` soak of the bot's chain from `../trs_gaps`, Caves to Atlantis, every frame; that build gave every level the copies off its full-res pool, so the seven above ran 8 slots short there): commands at most 1,726 of 1,792 (Sanctuary), so the list stays; full-res slots at most 41-50; far pools at most 64 of 64 in the Cistern, the Folly and Khamoon, so they stay too. The shaded copies were refused (both slots of a pair live) in 4-40% of frames (the Colosseum 40%, the Caves 39%, Midas 32%): such a face falls back to gouraud alone that frame, a step back on a deep face. Not yet split into deep and plain refusals; a bigger cache (16 KB more fits every level now) is the open question.
- **Checked in the game, every level, 2026-12-13:** a `VRAM_STUDY` build reports how rebaseInit left each room texture (`gRebaseReport`); each level of the chain loaded from its carry (`build/ps_check`), the Gym and the Pyramid from spot discs, Remix lighting. All 16: every room texture its own curve (none left on the level's shades for want of tables, high RAM or slots; the most tables 144 of 192, Khamoon), the copies in VRAM, the far pools 64 + 64. With Original lighting the rebase is off by design (rebaseInit returns: the Saturn's own shading).

### 439. The Cistern's last rooms: the light doesn't look good, a hand tweak could help
*Severity: visible · Confidence: reported (the user, by eye), not looked at yet · Fix: small (hand-set lights)*

- Reported 2026-12-17, the user: the lighting at the very end of the Cistern "doesn't look super great and we could probably hand tweak this a little". No spot, picture or Lighting choice recorded with it.
- Where the level ends (retail's data, `python -I tools/triggers.py external_resources/disc/files/DATA LEVEL7A`): the level-end trigger is in room 70 (70:1:1). The way there is the tall hall of rooms 60-67 (x 26624-48128, z 18432-37888, in storeys from y -5120 up to -14336; no flipped copies, so it is the same drained or flooded), then room 60 -> 69 -> 68, a shaft down, -> 70. Which of these rooms the user means isn't known yet.
- The tool for it: hand-placed lights and a room's `darken` in `saturn/lights/LEVEL7A.json` (no such file yet; `tools/lightfix.py`, the curve tool's Lights row, issue 398), as Khamoon room 55 has (tag `khamoon-lights-2`). The packer applies them to the Remix set only (`PS1_LIGHTING=1`); Original keeps retail's light.
- Next: the user saves a state at the spot in a Remix window; a PlayStation picture of the same view (`tools/ps1spot.py`) for what the artists meant; any change shown room by room before it is written, and the agreed set tagged `cistern-lights-1`.

### 441. The Cistern: depth errors a stamp would fix, in many places
*Severity: visible · Confidence: reported (the user, by eye), the places not recorded · Fix: small each (`saturn/depth_hints.txt`)*

- Reported 2026-12-17, the user: "there are also stamp opportunities throughout the Cistern": things drawn over what should hide them, of the kind a draw order hint fixes. No views recorded yet. The Cistern has no hints today (`saturn/depth_hints.txt`: the Caves 3, the Colosseum 4, Midas 8, Tihocan 2, Atlantis 4).
- The way that worked at Midas (2026-12-16, branch `midas-stamps`, merged): a window built with `HW_LOG=1 DEPTH_STUDY=1` at the level; the user flies to each error; a state taken from their window goes to `depthsee.py state` (branch `depth-see`, not on main), which names what was painted over what. Stamp only the faces that show through: a stamp on a whole object can push it behind its own room's floor and walls. At most 32 held faces a frame (`MAX_HELD`). That window needed a smaller room block to boot at Midas (`STREAM=36864,4096,30`); check whether the Cistern needs the same.
- **The last hall, under the balcony (2026-12-18, the user's, spot `cistern-end-balcony`, branch `cistern-stamps`):** a row of wall bottoms shows through the balcony as the camera swings. Room 67's walls standing on the balcony (retail q56 q73 q77 q81 q86 q90 q98 q100 q102 q105, y -8704 to -9472) are drawn over room 66's ceiling under it (q53 q59 q61 q63 q65 q69 q73 q86, y -8448). 340 views from Lara's spot, judged by depthsee: 205 show it, up to 1,500 px; nothing else is wrong there. Both are room faces and share the far edge (x 33792): with the camera level the farthest-corner keys tie, and as it turns the next square's ceiling has the farther corner, so it comes and goes with the camera. Not a stamp: stamps move only item and static faces. Room 67 lies wholly above the plane of room 66's ceiling, so from room 66 every face of 67 is behind every face of 66. The whole-game hunt (game3) has this family, a room over a stacked room, at about 30,000 of its 1.32 M wrong px, in 11 levels (Khamoon 19 over 18 the worst, then the Obelisk, the Folly, the Valley, here, Midas, Tihocan; the Cistern's 65 over 63 too). A `HW_LOG=1 DEPTH_STUDY=1` disc here needs `STREAM=36864,4096,30` as Midas did (HIGHRAM at boot without it).
- **Fixed in the level data (2026-12-18, branch `cistern-splits`):** the nine underside squares cut in two along x (`saturn/face_splits/LEVEL7A.txt`, `tools/pack_level.py` split_faces): each half sorts by its own far corner. The halves draw two textures cut from texture 44 (64 x 64 into 32 x 64), which the packer makes and keeps in step with it through the PS1 art, the crunch lab and the mip levels; their near split draws 16 x 32 quadrants and 8 x 16 tiles, found as they should be in texture 44's texels. No code changed. Mednafen, 340 views round the spot: 205 with a patch to see -> 0. Saturn, release layout (MEASURE, the same program, the level packed with and without, `FACE_SPLITS=0`), ms a frame: at the balcony master 9.23 -> 9.28, slave 6.94 -> 7.09, 30 fps; the Cistern spot 23.59 -> 23.55, 24.40 -> 24.37. The Cistern's level files +3 KB (low work RAM spare 45.4 KB left, Remix). Other levels pack byte for byte as before.
- **The hall's arches by the stairs (2026-12-18, the user's, branch `cistern-hall-splits`):** the sloped underside of each arch (room 95 q26, room 94 q37; the same faces in flip rooms 125 and 119) drops 768 over 1024 to the walls beside it, which stand on its low edge; measured by its farthest corner it lay past the wall's whenever the camera turned a little sideways (1024 x the sine of the turn), and the wall painted over it. Cuts along x don't help, cuts across land off the 256 grid; triangles worked offline but need stretched textures. **Fixed by one bit in the face's record** (`room quad near` in `saturn/face_splits/LEVEL7A.txt`): the game measures a marked face by its nearest corner (`renderer/facesroom.s` FACES, the run of faces square to no axis only, the packer refuses others; the dark-face path; within 4096 C's `roomQuadNear` and `nearSplit`). Mednafen, the game's own frames: the user's four views 1,031 px -> 0; 570 views round the hall, room 95 over room 95 12,979 -> 3,822 (the rest is the stair risers over the stairs' side walls, seen and skipped), room 94 over room 94 3,802 -> 0, no view worse; six close views along the user's sight lines (C's path) 353 -> 0. Saturn, release layout (MEASURE, 30.0 fps), ms a frame master / slave: the Cistern spot 23.63 / 24.42 -> 23.58 / 24.43, the ledge 25.43 / 18.74 -> 25.18 / 18.72 (the hot code after the room loop 44 bytes later; the Caves mark nothing). +192 bytes of code.
- **The stair railings coming off the balcony (2026-12-18, the user's):** each railing slab (static 36, two to a step, rooms 95 and its flip room 125, statics 0 to 5) stands with its up-stair end against the step above, whose floor is 256 above the slab's; the end's lower 259 lie behind that floor, yet the end sorts by its mean depth into the floor's far edge's bucket, after it, and two posts showed through the top step. **Fixed in the level data** (`saturn/static_trims/LEVEL7A.txt`, `tools/pack_level.py` trim_statics): those placements draw a copy of the mesh whose end is cut at the floor's height, with the end texture's top 12 rows of 40 (the same texels, no new ones); a static of its own for each turn (ids 0 and 1). Mednafen, the game's own frames: the user's two views 1,873 px -> 0; 240 views coming off the balcony down the stairs, at the balcony's camera height 15,335 px -> 0, no view worse. Left: with the camera low over the top step (130 above it, 200 below the user's), the balcony's own railings (rooms 8 and 84) show over the kerbs beside the top step, about 11,700 px over 24 of 120 such views; not reported, not touched. The Cistern's level +112 bytes, the meshes for the renderer +508, one texture entry more.
- How it was chosen: a rule drawing every room wholly above (or below) the camera room before it fixed the balcony but, over the whole game's 9,595 captured frames repainted, made room over room worse (28,800 px fixed, 110,700 made). A room face stamp (branch `cistern-stamps`, not merged) fixed it too, at 0.57 ms of the slave and 2.9 KB of code. Cut in four, rather than two, repainted worse (1,983 px against 896).
- Each stamp costs a wait: the slave can't start the next frame's rooms until the master has placed the stamped faces (`renderer/frame.cpp`, the slave waits on `hintsFree`). Saturn: at the ledge the slave's jobs 0.36 -> 2.13 ms with its stamps on; at the Midas walkway the master 11.12 -> 12.43 ms with six pillar stamps. The Cistern is short of CPU (440), so price its stamps on the Saturn, the slave's wait beside the master's work. An idea not built, which would remove the wait: work out each stamp's room-face depth as soon as that room is projected.

### 446. Items brighter than the room round them, more than on the PlayStation; a keyhole past the fog
*Severity: visible · Confidence: confirmed (the PlayStation at the same spots) · Fix: on branch `item-light` (2026-12-22), in the level data, on main; far items left to the levels' draw distance*

- Reported 2026-12-21, the user, after playing Tihocan: items generally a lot brighter than what is round them, and a keyhole drawn far beyond the fog line.
- **The keyhole:** most likely item 48 (KEYHOLE_1, room 75, the end of the flooded corridor), seen from room 77 up to 19,486 away (the other KEYHOLE_1, item 87, room 111: 14,599). An item has a shade of its own, here 4096 (its texture's own colours), where the wall it hangs on is dark. Both darken by the same fog, so the wall is black well before the keyhole, on the PlayStation too: 15,360 off, the wall 0, the keyhole 30 of 255 there. Ours was 53, and never went black.
- **`tools/itemlight.py` finds the class:** every item of every level (1,406) as bright as the game draws it and as the PlayStation does, against the room's faces round it on each, near and at three distances past the fog's start (only those it can be seen from). With Remix lighting.
- **Cause, near:** the game darkens or brightens an object by the same steps on every colour, where the PlayStation multiplies: a bright texture in dim light comes out too bright, one lit past its own colours too pale.
- **Fix, in the level data (the user, 2026-12-22: offline, not in the game; bytes, not KB):** `saturn/item_lights/<level>.txt`, written by `tools/itemlight.py --fit`, read by the packer (`tools/itemtables.py`). An item with a shade of its own gets the one that brings its colours, texel by texel, nearest the PlayStation's: a byte it already has. A kind that takes its room's light (switches, keyholes, blocks, some doors and traps) and still stood out has its colour tables stored for the light it stands in. No change to the game's code. At most 32 bytes more in a level (the Colosseum), most none. Original lighting is untouched.
- **Counts,** items standing out from their room by more than 8 of 255 more than on the PlayStation, main -> this: near 235 -> 29 (16 of them Atlantis's eggs and the Great Pyramid's, which are creatures; then switches that stand in several lights, magnum clips); `tools/itemlight_known.txt`.
- **Not fixed here, far:** pickups don't darken with distance (retail Saturn's S_DrawSprite, as 206 made ours; the PlayStation's do, `8004f548`): 91 at 15,360, 67 at 17,408, 47 at 19,456, as on main. The user's choice is to cut objects at each level's fog distance (the fog line work), not to darken them.
- **Tomb of Tihocan's flooded alligator pit** (rooms 35 dry, 10 flooded), the user's worst: its magnum clips 139 of 255 on main, 75 on the PlayStation, now 74 (35 @ 42850, -256, 71000, heading F400; START_TRIGGER=flip0 floods it). The PlayStation tints an item under water with the room, ours doesn't: not touched.
- Matching the mean brightness alone was wrong: it turned a keyhole's dark hole and bright rim into one grey, and another's hue green. Hence the texels' colours.
- Seen in Mednafen beside the PlayStation (`tools/ps1spot.py`), before and after: the four keyholes of St. Francis' Folly (room 42 @ 33500, 23296, 42000, heading C000), Vilcabamba's switch in room 67, the Caves' big medipack in room 33 (less washed out, still paler than the PlayStation's: adding steps fades a colour, multiplying doesn't).
- Tried and dropped (commits 0f670dd to 57bcfcb): pickups fogged in draws.s and a new `kObjectCurve`; +0.21 ms of the master at the ledge on the Saturn, nearly all cache misses in code not changed.

### 499. Vilcabamba: a strip of wall painted over an open door
*Severity: visible - Confidence: confirmed (Mednafen, the PlayStation beside it) - Fix: on branch vilca-door, not merged; not run on the Saturn*

- Alan, 2027-01-01, New Order 8 on the Saturn, with a photo: LEVEL2 item 22 (DOOR_2, 70144, -768, 23040), open.
- **Cause:** ours, from the new order (a7ad686). The open door lies along its doorway's side wall, one quad as long as the door's two halves. The wall's middle counts as nearer than the door's far half, so the wall was painted over it. The order before had none of this strip.
- **Fix:** LEVEL2's 12 such walls cut in two (`saturn/face_splits/LEVEL2.txt`), so halves compare with halves. A door's thin edges are pushed back 12 buckets, not 14 (`DOOR_EDGE_BUCKETS`, every level): at 14 they went behind the near half of a cut wall.
- This door from 72 places with it open and 48 with it shut: up to 3,957 pixels wrong over a set of views before, 0 after (the build with the edges at 14; worked out on the same frames, 0 at 12 too).
- All LEVEL2's doors held open, 131 views: 9,144 pixels wrong before, 7,700 after; 14 views better, 4 worse (three at item 94's double door, up to 889 pixels of the door's edge; one at item 22 from the far side, 104 to 339).
- The edges at 12: nothing changed at the 16 door moments known from the earlier work (LEVEL2, 3B, 4, 7A, 8A, 8C, 10A, 10C). Held-open doors, worked out on frames of the old build: LEVEL1 and 7A the same, LEVEL5 9,727 to 9,495. At 10 or 11, LEVEL10C's 1184812 and 1185237 go wrong (1,931 and 954).
- The PlayStation draws the open door whole, from three places.
- Cost, Mednafen slowed to the Saturn, by the door, walls cut: 30 fps, second CPU +0.08 ms, main CPU +0.01, VDP1 the same. 16.2 KB of LEVEL2's low work RAM, 127.5 KB left at its start (ramaudit --ps1): 15.75 KB is six wall textures stored a second time in halves, with their mips, 2.6 KB each however many walls draw it. Uploading the halves out of the whole texture would save that; not built.
- Left: 157 more such walls in the other levels (`LEVEL10B` 33, `LEVEL5` 17, `LEVEL7B` 15), by the geometry; not looked at in the game. The RAM goes by the textures, not the walls: LEVEL7B's 15 walls draw 11, 25.3 KB where it has 24.2 left, so it can't be done there this way. LEVEL4 and 10B's doors weren't held open.

### 494. With Multiply Light, the tunnel out of the Caves' first cave pops in piece by piece
*Severity: visible - Confidence: confirmed (Mednafen, the PlayStation beside it) - Fix: merged (hue-fog-line, 2026-12-28) with Alan's OK; not run on the Saturn*

- Alan, 2026-12-27, with a video, New Order 5 on the Saturn: LEVEL1 room 2, walking from 77312, 0, 45568 towards the tunnel (heading 0).
- **Cause:** ours, on main too: the level's fog line (`gFogLines`, 17,408). The tunnel's ceiling is lit at 232 of 255, black on the PlayStation only at 19,712. Multiply Light darkens as the PlayStation does and keeps that picture; Remix takes the light off, which leaves a dim sliver there (it pops too, 62 pixels against 79). The PlayStation draws on and fades it in.
- **Why the line's search missed it:** `tools/fogsight.py` put the camera over her, not up to 1.5 squares behind, and looked at the middle of each face, not its bright corner. It does both now.
- **Fix:** the lines of `gFogLines`, one for both ways of lighting: LEVEL1 19,456; LEVEL2, 3B, 7B, 10C 17,664; LEVEL4 16,640; LEVEL10A 18,432.
- **Against the PlayStation (2026-12-28, Alan's bar: as far as the PS1 to the eye, in every level):** 125 long views and 31 places picked for what a line could hide, each drawn by the PS1 game itself (its five `slti 0x5001` moved), additive and Multiply Light, at lines from 13,312 to 20,480. Pixels of 16 of 255 or more that the PS1 shows past main's old lines: up to 190 at the Caves tunnel; elsewhere at most 18 (Cistern), 15 (Mines), 13 (Folly).
- How far the same number of pixels stays visible, against the PS1: Multiply Light 0.35 squares nearer to 0.3 farther by level; additive 0.05 to 0.75 nearer, since taking light off loses the dark texels first. That is the lighting, not the line. Tihocan additive not compared (the HW_LOG build ran out of high RAM there).
- Seen, final build, Mednafen, both lightings: the three Caves tunnel places are the same to the pixel as at 20,480; Folly 13 pixels off in additive (16 of 255 at most), Mines 6.
- Cost, slowed Mednafen, the line alone changed, 30 fps in all: ledge master 25.58 to 25.78 ms, slave +0.15, VDP1 +0.52; Mines two places +0.01; Folly 0 (16,896 there costs 4.6 ms: a room of statics). LEVEL2, 3B, 7B and 10C, one spot each: 0, 30 fps (at the 7B and 10C spots the farther line drew nothing more).
- Left: the Cistern stays at 17,408 (17 squares, the PS1 20): beside the PS1, 2026-12-28, both lightings, Alan saw no difference in distance; 17,920 costs its room 99 0.8 ms of master work for those 18 pixels. Places in flipped rooms weren't looked at. The Saturn not run.

### 490. Items too dark with Multiply Light, and Atlantis's red pyramid door in Remix too
*Severity: visible - Confidence: confirmed (Mednafen beside the PlayStation) - Fix: on main (2026-12-31, Alan's OK), in the level data; not run on the Saturn*

- Alan, 2026-12-27, from a picture of the shut red door by the pyramid pool (LEVEL10B item 46): its texture looks different in ours; the tan swirls at the lower right are almost black.
- **Cause:** 446's lights (`saturn/item_lights/`) make an item darker or brighter so that the steps the additive light takes off bring it near the PlayStation's colours. The door's went from 216 to 226, darker; its mesh is darkest at that corner, so the dim swirls fell to black. Multiply Light's levels took the same lights, though the light multiplies there as on the PlayStation.
- **Fix:** the door keeps 216 in Remix, by hand (`tools/itemlight.py --fit` keeps lines marked "by hand"). Multiply Light's levels leave 446's lights out (`tools/pack_hue.py`). No game code changed.
- **Multiply Light over the 656 items with a light of their own** (worked out from the level data, near, mean brightness against the PlayStation's): 117 were more than 8 of 255 off, the worst 33 (the red door's line already at 216); now none, 1.0 off on average, the worst 5.4. The same door in pictures at four lights is within 2.2 of the PlayStation's.
- Retail Saturn draws this door brighter than the PlayStation does; not looked into.
### 495. With Multiply Light, single walls and floors shaded wrong: a speckled bright strip of floor in the Caves
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: on main (2026-12-31, Alan's OK); not run on the Saturn*

- Alan, 2026-12-27, New Order 5 on the Saturn, with a video: LEVEL1 room 21 (the pillared hall), Lara about 7680, 3840, 57177 facing 0x8000. The far floor tiles are speckled and lighter, with a hard edge to the next ones.
- **Cause:** a dark corner moves its texels down their colour row, and those that reach the row's first entry stay there: too bright, or black on a row that ends in black. 488's and 498's fixes were for the coarse rows only; most faces are on the fine ones, whose steps are half as long.
- **Fix (faces.h HUE_REACH):** the packer gives each room texture one of four limits, how low a corner's red may go on the fine rows, by the least error over the texture's own faces in the level (`huerows.reaches`). A face past its limit takes a darker strength instead. This replaces 488's HUE_ROOM and 498's ROOM_LOSS. The levels must be packed again.
- Every dry quad of the 16 levels, modelled (94317): off by more than 15% at a corner, 6.9% before, 3.0% after; by more than 25%, 1.1% and 0.5%; 0.7% of them more than 8 points worse than before.
- Seen, Mednafen, New Order 5 against the same with the fix: the strip gone in three views; 508 views in 15 levels, the area of texels run out to black 46% less, more of it in 52 views, nothing wrong to see in the eight of those looked at; the lava room of 498, 756 views, less black than with 498's own fix.
- Cost, Mednafen with the caches modelled, 9 spots in the Caves and Atlantis: no lower frame rate; the slave -0.5 to +0.5 ms, +1.0 ms at one (LEVEL10B room 9 at 60928, 10240, 36352, facing 0x4000, the master +0.9 ms there).

### 498. With Multiply Light, a black jagged strip on a wall in Atlantis's lava room
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: on main (2026-12-31, Alan's OK); not run on the Saturn*

- Alan, 2026-12-27, New Order 5 on the Saturn, with a video: LEVEL10B room 87 with the pillars out (room 88's switch pulled), Lara at 50308, -5120, 44544 looking at the wall by the pillar. The strip comes and goes as the camera tilts.
- **Cause:** what 488's fix left. The wall's texture was given room for 1 strength, as 24% of its texels are past full at 2 and 12% was the most allowed; the face needs 2.
- **Fix (ROOM_LOSS, `tools/pack_hue.py`):** the room goes by the light lost, no more than one entry (a tenth) a texel on average at the brightest corner. Data only: the levels must be packed again, no code changed.
- Seen, Mednafen, New Order 5 against the same with the fix: the strip gone; 756 views from the ledge and a pillar, black added on the turning crystal alone in the worst four; 508 views in 15 levels, 456 the same to the pixel, no face with more black, 62 views with less.

### 488. With Multiply Light, black jagged parts on dark walls that come and go with her distance
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: merged (black-squares, 2026-12-26) with Alan's OK; not run on the Saturn*

- Alan, 2026-12-26, with a video of LEVEL10B room 7 (the bookshelves): the textures look crushed, depending how far Lara is.
- **Cause:** ours, on main too. A face takes one darkening strength, its brightest corner's, and the corners differ by moving along the colour rows, 16 entries at most. With one bright corner and dark others the dark ones ran off the rows' end, to black. Near, the wall is cut in four and each part takes its own strength, so it was whole again.
- **Fix (HUE_ROOM):** such a face takes a darker strength and its bright corner moves up its texture's row instead, as far as the texture has room: `tools/pack_hue.py` puts that room, 0 to 3 strengths, in the low 2 bits of a room texture's `colr` (at most 12% of its texels cut at full). `faces.cpp` and `facesroom.s` alike.
- Seen, Mednafen, before and after: four distances in room 7, clean. The 14 other levels of the list at up to 6 places, two ways each: small dark patches filled in at some, nothing worse found, and no colour table address carried the 2 bits to VDP1. Without Multiply Light seven places of LEVEL10B are the same to the pixel.
- Cost, Mednafen with both caches, three places in LEVEL10B: master +0.02 ms at most, slave +0.09, VDP1 none.

### 487. With Multiply Light, whole wall squares too dark
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: merged (black-squares, 2026-12-26) with Alan's OK; not run on the Saturn*

- Alan, 2026-12-26, with a video of LEVEL10B room 9 (the egg hall's door), on the New Order build.
- **Cause:** ours. In a face's flags FACE_STEPS (a near piece, its corners' shades are step codes) is a bit of the cached slot's number, which a face drawn whole by the C path carries there. With that bit set in its slot, its shades were read as step codes. In since ea400f6 (December 3).
- **Where:** main has the same code, but no square was seen there at three places by the door; New Order sends every wall under a floor down the C path, so it shows. Read from the code, not from the egg hall's fix.
- **Fix:** `FACE_STEPPED` (`renderer/faces.cpp`) asks that the face isn't a whole one. Both ways of lighting use it.
- Seen, Mednafen, New Order: two views with dark squares before, none after.

### 486. A level chosen from Load Game's list starts without the save's Graphics choices
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: merged (save-settings, 2026-12-26) with Alan's OK; the Saturn not run*

- Alan, 2026-12-26, on the Saturn: a save from the start of Atlantis came up in 224p with additive light, not in the 240p with Multiply Light it was played in. Both had loaded right before.
- **Cause:** the file holds the choices (`Progress.ps1Colours`, `shadows`), but only `osLoadGame`, the way to "Current Position", took them. A level's row in the list, the only way into a save made at a level's end, copied the progress and left the choices as at power-on. The next save then wrote those over the player's. Lighting, Anti-Crunch and Shadows were lost the same way.
- **Fix:** `progressGraphics` (`openlara/game.h`) takes them on both ways. A choice changed since power-on still wins over the file's. The file's layout is the same.
- Mednafen, a save made at "Save Game?" before Atlantis by the disc without the fix, with 240p and Multiply Light, loaded after a power cycle: without the fix 224 lines and PS1DATA, with it 240 lines and HUEDATA. "Current Position" gives both too, and a Resolution marked as changed since power-on is kept.

### 485. The game stands still for a moment when a flip map swaps rooms: past the mine car in Natla's Mines, both ways
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: merged (flip-hitch, 2026-12-26) with Alan's OK, who played it on the Saturn the same day: "looked good"*

- Alan, 2026-12-26, in play on the Saturn: about half a second's freeze walking past the machine that backs up to show a push block, and another walking back out.
- **Cause:** ours. The floor there (LEVEL10A room 13) turns flip map 2 on one way and off the other, once room 44's switch has filled it. At each flip `renderRoomsFlipped` (`saturn/render.cpp`) made every room's tables again from every face of the level. In one frame, Mednafen: 137.5 ms, with Multiply Light 236.6; LEVEL10B 191 ms. Three quarters of it is `seenAtFloor`, which came on November 5 (cbf3339, 153b7d9).
- Not a disc read, and not the day's drawing changes: the same frames are in the bot's recordings of December 16 and 22. The original Saturn game wasn't timed; its flip (060112a8) only swaps the rooms' data.
- **Where else:** 12 of the 15 levels flip on the bot's route, longest frames 68 to 219 ms without Multiply Light: LEVEL3A 146, 3B 88, 4 68, 6 122, 7A 101, 7B 90, 8A 93, 8B 102, 8C 83, 10A 143, 10B 219, 10C 130. LEVEL10C's lightning flips the map there and back at each strike, about 650 flips on the route.
- **Fix:** the two rooms of a pair swap their entries in the tables. 137.46 -> 1.20 ms, the same tick.
- Walking past the mine car and back three times at 30 fps with Multiply Light (Mednafen, a disc starting there): without the fix each crossing holds one picture 16 vertical blanks, 0.27 s; with it none is over 3.
- The bot's play from room 44's switch past the car, 1,050 ticks, pictures every 30 ticks with and without the fix: 36 of 36 the same to the pixel.
- The tables after a flip, all 108 rooms, against those made again: portals, lights, faces and reach are equal. `RoomLevel.black` isn't in 36 rooms, by the fault below.
- **Found on the way, not fixed:** at a level's load the tables are made before `rebaseInit` and `roomsDarkInit`, so the distance from which a whole room is at the fog's floor comes out from materials not yet set. Up to now the first flip put it right; with the fix it stays as at the load, as in all play before a flip.

### 484. The hanging cabin of Natla's Mines pops in and out
*Severity: visible - Confidence: confirmed (Mednafen, and retail Saturn does it in part) - Fix: on main; a change from retail the user asked for; not run on the Saturn*

- Reported in play on the Saturn, 2026-12-26, with a video, by the medipack of LEVEL10A room 94. Not from 483's fix or the distance order: the build used here has main's order and does it.
- **Cause:** as 470, an item is drawn with its own room alone. The cabin (item 84) is filed in room 94, the floor under it, but hangs wholly in room 30 over it, 1,400 above their portal. Two ways to lose it: 94 isn't listed (its floor out of the picture as the view goes up), as in retail; or 94 is listed, but the cabin can't show through the portals 94 was seen by (`roomsItemSeen`), a test of ours that retail doesn't have.
- **Retail:** her at 69120 -7168 26500, heading 0: the cabin is missing, and there as the look moves. At 71500 -7168 29184, heading C000, retail draws it and ours didn't.
- **Fix:** the packer files it in room 30 (`tools/pack_level.py` ITEM_ROOMS): 3 bytes of LEVEL10A, no program byte.
- Seen, Mednafen, 32 places and headings round the medipack, 4 pictures each, before and after: it comes back in both views above and in others, and goes from none. At four stages of its fall from three places it stands as before where it was drawn.
- The bot's run of the level, 101,400 ticks on the host: she and the cabin are alike at every 30th tick but for its room's number; it falls and goes as before.
- **Games saved before the fix** hold the cabin's room and put it back in 94: it pops in and out as before, and still falls (a save of the old level loaded with the fix in, Mednafen; its fall on the host). The level started again has it in 30. Left so: no code for old saves.
- **The fuses' shakes** (reported in play too: it flickers in and out at each fuse): in the fuse camera's 3 seconds without the fix it is missing in 64 of 90 frames after the first, coming and going three times, in the first 7 after the second, in none after the third. With the fix it is there in every frame of the three, and of the shakes, the fall and the landing from four places round it (it is out of the top of the picture for some at one). Its room stays 30 throughout. Mednafen, every frame.
- **Not this, still open:** as it lands the level's rooms flip, and most of the rock round it is black for one or two frames, seen only by someone in sight of it then; the same without the fix. The fuse camera has cut back to her by then.
- **Its light changes:** it takes room 30's lights in place of 94's: about 4 to 12 of 255 lighter where it hangs, a little darker near the ground.
- Others: of the items the bot's run ever finds beside their room (`GONE=1`), and of every item's box at rest, no other model hangs wholly in the open air of a neighbouring room. Doors are 470's.
- Cost, slowed Mednafen, four views: 30 fps before and after; master up to +1.2 ms and VDP1 up to +4.8 ms where it is now drawn. Not run on the Saturn.

### 483. Hall of mirrors by the medipack in Natla's Mines, and black in the Cistern's main hall
*Severity: visible - Confidence: confirmed (Mednafen) - Fix: on main (2026-12-26, 3d65629 and 7d9957c, Alan's OK)*

- Reported in play on the Saturn, 2026-12-26, with a video: LEVEL10A room 94, by the medipack at the foot of the building.
- **Cause:** ours, from 475's fix. `roomSeenFrom` (`saturn/render.cpp`) asked whether the eye is inside its room by the room's yTop and yBottom, which the packer takes from the room's faces. Room 94 has a floor and no walls, so its height was nothing; the walk started in a neighbour (87 or 92) and much of what the camera's room sees wasn't drawn.
- **Fix:** if the faces' height says no, the camera's own sector is asked, and a neighbour is asked by its sector alone.
- **Where else:** the bot's 1,125,191 camera positions start in another room than before in 651 at LEVEL10A room 94 and 88 at LEVEL7A room 101. Asked at each sector's centre in every level, the other rooms it can touch are LEVEL7A 93 and 126 (101's alternate), and LEVEL1 27, LEVEL3A 10, 46, 72, LEVEL4 20, LEVEL6 50, 76, LEVEL8B 52, LEVEL8C 1 and LEVEL10A 72. Of this last group only LEVEL6's were pictured: nothing missing before or after.
- Seen, Mednafen: of 96 views round the medipack 45 had undrawn pixels, most of them tens of thousands; now 15, 8 to 147 pixels each, the same size without the fix where compared. Main has the hole too: 44,371 to 51,772 pixels in three of four views, none in any with the fix on today's main (6dde2c7). LEVEL7A at the bot's ticks 554696 and 554740: 55,221 and 3,712 undrawn pixels, now 1,329 and 26. 475's fix still holds at 14 of its places in LEVEL10A, 3A and 7B.
- The original Saturn at 68096, -7168, 31232 and the PlayStation at 67900, -7168, 31000 in room 93, heading 0: the wall and ground are whole, as with the fix.
- Cost: 32 bytes of program after all other code; where the eye is within its room's faces, the same first test answers. Slowed Mednafen, five views by the medipack: 30 fps before and after. Where the picture was nearly whole before, master 13.02 -> 13.21 ms; where much was missing, up to +2.5 ms for what is now drawn. Not run on the Saturn.

### 482. Save crystals nearly black, hard to spot in dark places
*Severity: visible - Confidence: confirmed (Mednafen beside the PlayStation at the same spots) - Fix: merged (crystal-glow, 2026-12-26) with Alan's OK, without a minimum glow for the darkest; not run on the Saturn*

- Alan, 2026-12-26, in play on the Saturn: some crystals are hard to spot as they reflect their dark surroundings, the worst the Sanctuary's.
- The PlayStation's crystal shows the screen itself, tinted: also the lit floor and walls between the camera and it. Ours shows a picture baked at the crystal, which left those out: one in a dark corner saw the corner alone.
- **Fix:** `tools/crystalart.py` bakes each column of the picture from a camera 2,048 behind the crystal and 384 above, nearer where a wall is in the way. Same size, no game code changed. It is in every lighting's data, Original's too.
- 67 of the 68 crystals from up to 8 sides, 275 views, computed: against the PlayStation's way, contrast with what is behind them off by 4.5 before, 3.1 after; in the 77 darkest views 3.3 before, 2.0 after.
- In the game beside the PlayStation: LEVEL8C rooms 40, 15 and 21, LEVEL6 room 7, LEVEL5 room 27, and LEVEL8B room 59 for a bright one.
- Still dark: LEVEL8C room 21, as on the PlayStation, and room 15, where the PlayStation's has brighter glints.
### 496. The last cutscene with Natla: her clothes flicker
*Severity: visible - Confidence: confirmed (Mednafen; Alan saw it on the Saturn) - Fix: on main (2026-12-31, Alan's OK); not run on the Saturn*

- Alan, 2026-12-28, New Order 5 on the Saturn: the cutscene after Atlantis (CUT4), "a flickering mess on her clothing".
- **Cause:** the new order's. It sorts a face by two of its corners, into buckets 19.5 units deep, and had dropped main's order by depth inside a bucket: her skirt's, sleeves' and fringe's faces swapped from frame to frame.
- **Fix:** in cutscenes, characters with a body (15 meshes or more; not the egg or the altars) have their own faces sorted exactly, by the middle of all corners (`facesMeshExact`, `renderer/blocks.cpp`), and each face up to 96 units farther or nearer than that, as fitted offline to the scene's own frames (`tools/facedepths.py`, `saturn/face_depths/`). It sits in unused bits of the face records.
- Pixels off a frame, Natla, her two worst shots: the new order 286 and 404, main's rule on the same frames 146 and 295, now 123 and 156. Lara and Natla over the whole scene: 259 to 131. The other cutscenes' characters: CUT1 585 to 321, CUT2 57 to 30, CUT3 99 to 70, against the new order's rule worked out on the same frames.
- What is left: the skirt and her thighs run through each other, which no order of whole faces draws right.
- Cost, Mednafen slowed to the Saturn: at most some 5 ms of the slave in CUT4 (camera frame 1191), 30 fps, with 12 ms or more idle on both; CUT1, the heaviest, 30 fps at four places. The other levels' data doesn't change; their speed wasn't measured.

### 481. Red shadows under water
*Merged b784896 (2026-12-26), Alan chose the milder strength: water's rooms draw their stone with its red held to 16 of 31 (tools/pack_level.py WET_CAP)*

- Alan, 2026-12-25, on the Saturn: the Sanctuary's flooded statues (rooms 4, 5, 22) have dark red shadows, Multiply Light on or off. The original Saturn game has them too, and so had ours on December 4; the PlayStation goes to black.
- Cause: VDP1's gouraud takes at most 16 of 31 steps off a colour, so stone with more red than that stays red where water's fade is at its floor.
- Not covered: objects and statics (a statue's near underside keeps a brownish red), animated textures, floors on VDP2, and Original lighting, which is left as the original game.
- WET_RED=128 WET_CAP=31 instead is the PlayStation's own multiply: it turns stone near Lara green as well.
- 2026-12-26, merged with Alan's OK (surface-edge): from under water, the dry rooms a doorway from it take the same tables (Texture.pad, saturn/render.cpp texturesWater), so stone going on above the surface keeps one colour. Swapped only as the camera goes under or comes up, both ways exact (City of Khamoon, St. Francis' Folly). Up to 6 KB of the texture cache, 0.4 KB of code. Left out: Multiply Light, most of Tihocan and some of the gym (288 textures at most), animated textures, push blocks. Mednafen only.

### 470. A thing reaching out of its room goes with the room: doors and trap doors at the picture's edge
*Severity: visible · Confidence: confirmed (Mednafen, and retail Saturn does the same) · Fix: on main (2026-12-23), a change from retail the user asked for*

- Found by the bot's run, 2026-12-23: LEVEL8A, her at 31358 0 37321 in room 12, turning. The golden door beside her (item 70) isn't drawn for one picture (3 blanks) and the wall behind it shows.
- **Cause:** an item is drawn with its own room only. The open door stands out into room 12 but is room 47's; the camera at z 37887, in the doorway's plane, sees that doorway edge-on, its window has no width, and room 47 isn't listed. The same when the doorway is off the frame and the leaf isn't. As with the Sphinx's beard, by a static's room; not issue 461, not a full table.
- **Retail does it:** LEVEL8A's two trap doors (items 34, 35, room 26) hang open into room 24. Her at 44534 -5888 28097, yaw 7D5A, camera level: neither is drawn, in ours and in retail Saturn (Lara put there from a retail state); at 44533 -5888 27828, yaw 00E0, retail's camera still sees the edge of the hole and draws both. TR1X draws items by the same rule.
- **Count:** `GONE=1` (host/gonetest.h) walks the rooms from the camera after each tick and tells the items on the frame, not behind a wall, whose room isn't listed but has a portal from one that is, with their boxes' corners on the frame. Over the bot's 15 levels, doors and trap doors with a third or more of the box showing within 6000: 81 times, 47 doors, 35 s in all; half under 0.2 s, 13 a second or more, the longest 4 s. LEVEL8A has 20 of them. 33 moments of LEVEL7A, 7B, 8A and 10A were looked at in pictures with the box drawn over: doors missing there, at the frame's edge mostly. The rest is the test's word. Left out as false or unsure: camera targets, a boulder in a room lying over another, crocodiles under a pool's floor, a cabin.
- The user met it in play first, 2026-12-22: the trap doors in the ceiling of LEVEL8A's water room, flickering as the camera moves.
- **Fix:** the packer lists each door and trap door whose leaf, open, shut or between, stands more than 128 past a portal of its room (`tools/pack_level.py` doors_reach_out): 139 in the game, 4 bytes each, after the statics' in MeshStore.reach. After the walk, one whose room isn't listed is drawn with the room it reaches into (`saturn/render.cpp` renderWalkDoors). All of them are models of one node, which roomsItemSeen isn't asked about; the packer refuses another. The list covers every door the test found.
- Seen, Mednafen, one state run with the list off and on: the golden door's picture is whole and no other changes; the two trap doors come back in 211 of 400 pictures of a stretch.
- Cost: 272 bytes of program after all other code, no variable, nothing that runs each frame moved. Saturn, release layout, Caves ledge, twice each: master 24.53 -> 24.56 ms, slave 18.43 -> 18.44, 29.97 fps both. Uncommitted builds read 24.60: their longer build name ("-dirty") moves the data by 16 bytes.
- At the trap doors, slowed Mednafen, 292 frames with a door brought back: master +0.6 ms, VDP1's list +1.7, 30 fps held.
- Long cases seen in Mednafen with the fix, in LEVEL2, 4, 7A, 7B, 8A, 10A and 10B: the doors stand in place. LEVEL2's door 27 and LEVEL4's door 86 with the list off and on from one state: off, 27 goes twice in the stretch and 86 once; on, neither does.
- Left as it was: LEVEL2's door 27 (her swimming toward it, ticks 10,000 to 10,050 of the level) turned black for a few pictures and back to its own teal, the list off or on: issue 474.
- **What it costs in sight:** an open door between the camera and her hides her, as it always has while its room is listed. `GONE=1`'s "hide" lines, four or more of six sight lines crossed, the bot's 15 levels: 83 times, 101 s, as it was; 31 more by the fix, 9 s, the longest 1.3 s (LEVEL10B's start). LEVEL7A item 70: 0.4 s.

### 469. Looking under a steep ceiling, the camera sticks at Lara's feet
*Severity: visible · Confidence: confirmed (in play, and in retail to the unit) · Fix: on main (2026-12-23), a change from retail; the user is still trying it in play; not run on the Saturn*

- Reported in play, 2026-12-23: LEVEL8C room 12, 34304 -8704 49800, by the large medipack: look held shows her feet. Retail Saturn puts eye and target in the same places, 18 looks of 18.
- Cause, retail's: while the camera looks for its place, slopes steeper than 2 are read flat (ChunkyFlag). In a nook whose ceiling comes down to the floor that leaves no room, and LookCamera puts its target halfway between the two, at her feet.
- **Fix:** `LOOK_SLOPES` 2 in `openlara/camera.h`, LookCamera only: where the flat reading leaves less than her height at the target, the slopes are read as they are.
- Against retail's way, `LOOKCOMPARE=1` (host/looktest.h), 2,078,064 looks at 57,724 places in all 15 levels: 99.2% settle in the same place; at her feet 14,400 -> 0; no change away from steep slopes. Worse where retail was fine: 447 looks. The worst of the Caves: room 3 @ 71168, 0, 44144, heading 0, look and down, the camera right behind her head.
- Dropped: slopes as they are in every look (`LOOK_SLOPES` 1): 9% of the looks changed, 48 still at her feet.
- The bot's runs of the last five levels are alike tick for tick, but none presses look. Not tried: doors, moving blocks, flipped rooms, speed. 116 bytes of the program.

### 479. With Multiply Light, the far wall blurred for one frame on unpausing, and white dots as the menu opens
*Severity: visible (short) - Confidence: the wall confirmed (the user's video of the Saturn, and Mednafen), the dots' cause read in the code - Fix: merged 2026-12-26 on Alan's OK, who checked the wall in Mednafen ("looks good"); not run on the Saturn. Open until a Saturn shows the menu open without the dots*

- Reported in play on main caf412e, LEVEL8C, the ankh's pedestal in room 40 (28160 -2560 31232), Multiply Light on. The video has both at all three pauses in it.
- **The wall:** the inventory's item textures take the first slots of the room texture cache. They were given back only as the first frame back went to VDP1, after its faces had chosen their textures, so that frame had those slots missing and drew walls from the half-size pictures. So since 370b554 (2026-10-25); Multiply Light (5753a18) made it show here: its colours leave 50 full-size slots in this level, 64 without.
- **Fix:** they are given back before that frame's rooms are walked (`saturn/render.cpp` roomSeenNext). Its uploads wait for VDP1 to have drawn the inventory's last list, as before.
- Mednafen, release build, that place, every field compared: blurred at both unpauses before, sharp at every one after; with Multiply Light off, sharp before and after. The scene behind the menu is the same to the pixel but for the turning compass.
- **The dots:** seen in the video for the third of a second before the menu opens, which is when the picture behind it is turned to plain colours (hueCapture). That read VDP2's colour RAM for each pixel while the screen was drawn, which Sega's documentation says not to do. Mednafen doesn't show such dots, so only a Saturn can confirm it.
- **Fix:** the 1,024 colours are copied once in a vertical blank (2,176 cycles in Mednafen, 1.2 lines), and the picture made from the copy (`saturn/screen.cpp` screenHueLines).
- The menu now opens 10 fields sooner with Multiply Light on: 15 from the press where it took 25; 7 with it off, unchanged.
- Also looked at: the Cistern (a level with planes), and the resolution changed with the menu open.
- Cost: 388 bytes after all other code; no existing code moved. The data after it moves by 1 KB.
- The patch at her feet that turns from green to purple is her shadow, drawn as black on every other pixel (Shadows: Mesh, the default). What the game draws there is the same before, on the first frames back and after (Mednafen, the black pixels on the same half of the checkerboard). In the video it turns once in three pauses, between two frames (79 and 80 of 255), about 6 before the still picture is taken down, and fine detail on the wall changes colour in the same frame: so the whole signal, not the shadow.
- Read, not proven: composite video's false colour. At 352 pixels a line, one pixel on, one off is the colour carrier's own frequency (7.16 MHz / 2 = 3.58), so a decoder sees a colour. A field has 455 x 263 pixels, an odd number, so the colour should swap to its opposite every field; a phone at 30 frames a second sees every other field, and slips by one field about every 5.8 s. The video fits (purple for its last 175 frames, 5.8 s) but one swap doesn't prove it. RGB or S-Video would show plain grey.
- Multiply Light on or off, the shadow is the same checkerboard (Mednafen). Retail's shadow is solid black (Shadows: Original in our Graphics menu), so it can't take a colour this way. Retail not run for this. No code changed.

### 480. The sound effects differ from the PlayStation's: noise, five other recordings, and the pitch
*Severity: audible, in every level - Confidence: confirmed (every sound of all 15 levels compared with the PlayStation's data; its pitch heard in a recording of the PS1 game) - Fix: on main (2026-12-26, Alan's OK)*

- Alan: swimming, the bubbles and the push block sound worse. The coding of issue 478 added noise, which a smooth sound doesn't hide: the check then took the noise's whole power, where what counts is how far it stands out of the sound in each band (tools/sfx.py `audible`; those three are near the top of it).
- Alan: the PS1 is the reference, not the Saturn's original.
- **Recordings:** 14, 64, 99, 117 and 136 (the bear, doors, a rock, raising blocks) played another sound's sample, retail Saturn's aliases (issue 176), where the PlayStation has a recording of its own for each: its own now.
- **Pitch:** the PlayStation's bank tunes every sound to key 84, and its game plays key 59, fine 100: 10,864 Hz (its table; the PS1 demo's recording fits best at 10,820 to 10,860), where ours played 11,025. saturn/sound.cpp gRates. Its wobble of a sixteenth of a semitone isn't taken.
- The pitch goes with the choice of 2026-10-31 (the PC's and the PlayStation's pitch, not retail Saturn's). Issue 411's calls of 2026-12-15 are about volume, which is as it was: the mix (openlara/item.h soundMix, gVolumeTL) and each sound's settings aren't touched.
- **Noise:** the sounds playing most when the sound CPU can't keep up (sfx.py LOAD, measured) are PCM, the others keep the PlayStation's own blocks, and four with no treble (70, 136, 147, 148) are 8-bit at half the rate where room is short, which costs the sound CPU nothing (SOUND_RATE_HALF). Only the Great Pyramid needs the coding of 478, for 46 or so of its sounds.
- Of 1,409 sounds, a level's each counted: the PlayStation's exactly 856 (20 before), noise under the sound in every band 522 (1,023), over it 30 (344), 25 of them in the Great Pyramid; another recording 0 (21).
- Dropped sounds over the bot's 15 levels: 205 refused or cut (222 before).
- **Settings:** volume, chance and mode are the PlayStation's in 1,165 of 1,200; the rest are issue 411's, kept as Alan chose. Every tone of its bank is at full level with a flat envelope.
- **Not taken:** five of its seven loops (81, 118, 148, 154, 155) have no repeat mark, so by its code they play once each time their source comes into hearing; ours repeat. Its sound chip softens treble more than the SCSP (1.8 dB at 3 kHz, 5 at 5 kHz).
- Heard in Mednafen, the PlayStation's own samples found in the recording at its pitch: bubbles 0.99, swimming 0.98, pistols 0.99, a half rate sound 0.97 (0.15 to 0.45 backwards).
- Cost: 16 bytes of program, nothing on the SH-2s. The Saturn not run.

### 478. Sounds dropped or cut short when several play: the whinny of a dying centaur among them
*Severity: audible, in every level - Confidence: confirmed (Mednafen: the voices read every other vblank; the bot's run of all 15 levels counted) - Fix: on main (2026-12-25, Alan's OK)*

- Alan: the centaur's whinny isn't there at all. Its sound (144) was asked for and refused: the sound CPU decodes the PlayStation's ADPCM as it plays, about three voices of its costliest blocks (DECODE_BUDGET, saturn/sound.cpp), and an explosion with Lara's shots took that. Three of the 8 voices were in use.
- Counted on the host with the same rule (`SHED=1`, host/host.cpp) over the bot's 15 levels: 54,512 sounds refused and 6,378 cut short, 40,056 of them in Atlantis (10B).
- **Fix:** tools/sfx.py only. The ADPCM is coded again with filter 0 alone, 2.2 times cheaper to decode, and the room left takes 8-bit samples in place of 16-bit ones, 4 to 65 a level: the lasting ones, the explosion, then the noisiest coded. The same count then: 140 refused, 82 cut, and 694 with all 8 voices taken, mostly by explosions.
- Retail plays the whinny there: recorded at the same death (bot replay, game tick 52549), its own sample found in the sound with the explosions taken off (match 0.68, 0.17 for the sample backwards). Ours: 0.03 before, 0.46 with the fix (0.15 backwards).
- On the Saturn (0451, SOUND_BENCH's sndCrowd: the driver decoding for a second, the fewest samples any voice was ahead): filter 0, 7 voices 203, 7 and an 8-bit one 203, 8 voices 183; filter 3, the costliest, 2 voices 203, 3 voices fall behind.
- Price: noise. The coded samples are 19 dB or more under their sound's own power (the 8-bit ones 28 to 46). None in the program (the same byte for byte), in memory or on the SH-2s.

### 477. Tomb of Tihocan's centaurs burst without their death sound
*Severity: audible - Confidence: confirmed (retail run in Mednafen; both levels' sound tables read) - Fix: on main (2026-12-25, Alan's OK)*

- Found 2026-12-25 by comparing every sound retail asks for with ours over the bot's run of all 15 levels (`tools/retailrun.py --sounds`, `tools/sounddiff.py`): at the level's two centaurs retail plays 172, ours 171.
- **Cause:** the game asks for 171 (SND_MUTANT_DEATH) for every winged mutant, centaur and torso, retail for 172. Tihocan's data, the Saturn's and the PlayStation's, has 172 and no 171, so ours was silent. The other levels' data has 171 and no 172, so there ours is heard and retail isn't: kept.
- **Fix, in the level data:** the packer (`burst_sound`) points 171 at 172's entry where only 172 is. Two bytes of LEVEL7B.PKD, nothing in the program.
- The PlayStation asks for 171 (its centaur's code by 8004b4fc) and its Tihocan has only 172, so it should be silent there (code and data read, not run). The fix is the Saturn's way.
- Checked on the host: the sample plays at both deaths, where none did.
- No other sound our game asks for in those runs is missing from its level's data, but for four retail asks for in vain too (61, 104, 150, and 173 in Tihocan).

### 476. The inventory plays its "put away" sound once too often
*Severity: audible - Confidence: confirmed (retail run in Mednafen) - Fix: on main (2026-12-25, Alan's OK)*

- Found by comparing every sound retail asks for with ours over the bot's run of all 15 levels. Backing out of an item played 112 twice (as B is pressed, and as the item goes back), using one played it once. Retail plays it once as the item goes back (RNG_DESELECT, 06018188) and never on use.
- **Fix:** `openlara/inventory.h`: only as the item goes back to the ring.
- The PlayStation plays it as retail Saturn does (its code read: in the ring's deselect step, none on the way out after a use).
- Checked on the host with the same presses given to retail: 113, 112, and 112 as the ring shuts. The 15 levels play as before, 1,215,004 ticks, every record alike.
- Cost: none. Saturn, release layout, Caves ledge, twice: master 24.72 ms, slave 18.56, 29.97 fps; main b418d48 the same day 24.72, 18.56, 29.97. The program's size and memory are the same.

### 475. The picture goes mostly black for a few frames as the camera swings up or down through an opening
*Severity: visible (short) - Confidence: confirmed (Mednafen) - Fix: on main (2026-12-24, Alan's OK); the black corner that stayed: on main (2026-12-25, Alan's OK)*

- Found 2026-12-24 following leads from the bot's pictures, not reported in play: LEVEL7B chain tick 663444 (camera room 92) and LEVEL7A 595499 (room 15). LEVEL10C 31908, the third lead, is fine.
- **Cause:** the camera's room is looked up from the room it is heading for (moveRetail, line for line the original's), so for a few ticks the eye is still above or below the room it is filed under. The walk starts there: its opening faces away, and the room the eye is in isn't drawn.
- **The original does it too** (retail Saturn, 2026-12-24): put at LEVEL7A's tick 84490 with the bot's keys and our camera, its camera is ours to the unit; black for ticks 84516-84519, then the same black corner (build/cisret2.py).
- **How often:** 90 times in 14 of the bot's 15 levels (not 3B), 360 ticks, the camera filed so. An upper limit: it counts the state, not the black. Of five places pictured with the fix off and on (170 pictures each, one state), two show a difference.
- **Fix:** the walk starts from the room the eye is in (`saturn/render.cpp` roomSeenFrom): the camera's, or if the eye is above or below it, the one through its openings that holds the eye. The camera's own room, which sound and logic read, stays the original's.
- Seen: LEVEL7B 4 pictures change, the black gone. LEVEL7A 4 change, the room back; a black corner stays in 6 pictures (0.2 s) (up to 23% of the picture), the same off and on in the last three: the camera passes 2 to 60 units from room 15's wall (z 40960, side on), under VIEW_MIN's 64, where a near wall's pieces are dropped (read from the camera's log and the level's faces, not traced; with 251, 252 and 263). LEVEL1 20311, LEVEL8B 801459, LEVEL10A 998989: no picture changes.
- Cost: 272 bytes of program after all other code, the same memory. Saturn, release layout, Caves ledge, twice: master 24.57 ms (24.56 before), slave 18.45 (18.45), 29.97 fps.
- **The corner that stayed:** that wall's tiles with a corner behind the camera are left out, as the original leaves them. `renderer/faces.cpp` nearCut, which cut the black hole-closing pieces at the camera and the frame's sides, now cuts such a tile too, and one with a corner held at the near plane in sight, and draws it behind everything else, so it shows only where the picture was bare. At its own depth it covered Lara in 3 pictures at Atlantis.
- Seen, Mednafen, one state each, nearCut poked off and on, 170 pictures each: LEVEL7A 595370 8 change, no black corner left (the same with main a2176c9 in); LEVEL10B 1119050 2, old pixels gone from the left side of one; LEVEL7B 663310 3, small patches at the right edge. Multiply Light on, LEVEL7A: the same 8 pictures, the corner filled in that light's colours.
- Cost: 16 bytes of program and of memory (before main's merge). Saturn, release layout, Caves ledge, twice: master 24.56 ms (24.57 before), slave 18.43 (18.45), VDP1 the same, 29.97 fps. The Cistern's jump itself not timed on the Saturn.

### 474. A door standing in the next room flashes black
*Severity: visible (short) - Confidence: confirmed (Mednafen) - Fix: on main (2026-12-24)*

- Seen 2026-12-23 checking 470: LEVEL2 item 27 (room 21), open, hanging into the flooded room 26, her swimming toward it: solid black for 18 of 169 pictures in three stretches, else its own teal.
- **Cause:** ours. A room seen through windows of under 256 pixels alone fades to black (renderer/rooms.h ROOM_FADE_DARK), and what stands in it with it. The door is room 21's, but its leaf is in room 26, in plain sight. With the tiny window test poked off, the same 18 pictures change and no other.
- **Retail Saturn and the PlayStation don't:** her on the bot's line in both, the door's own colour in every picture till it goes with its room (470).
- **Which doors:** `GONE=1`'s "dark" lines (host/gonetest.h), the bot's 15 levels, within 8192 and three points of 27 showing: 25 doors in 11 levels, 60 times, 16 s in all at the most: it counts a door that could be black, and the pictures show far less (LEVEL10C item 19: 87 ticks counted, 14 pictures black or darkened; LEVEL4 item 90: 57, 15; LEVEL8B item 75: 41, 16). LEVEL8A's trap doors 34 and 35 are among them. All are on 470's list.
- **Fix:** a door on that list takes the fade of the room it swings into, if that one is in the frame's walk and fades less (`saturn/render.cpp` poseUseDoors, in place of the frame's call of poseUse). Only a frame with a room fading looks.
- Seen, Mednafen, a state of each build: those 18 pictures change, in the door's own pixels alone.
- The longest others, one build with the fix's branch poked off and on from one state: LEVEL10C 14 pictures of 240 change, LEVEL8A's trap doors 9 of 150, LEVEL8B 16 of 200, LEVEL8A items 57 and 58 30 of 170, LEVEL4 15 of 230; the door has its own colour in each. Plainest at the Obelisk (LEVEL8B), a whole leaf; in LEVEL10C and LEVEL4 a dark sliver.
- Cost: 312 bytes of program after all other code, no variable, no code that runs each frame moved; the release's memory is the same (they fit before the data's 1 KB boundary). Saturn, release layout, Caves ledge, twice: master 24.56 ms, slave 18.45, 29.97 fps; main 24.56, 18.44, 29.97.

### 472. The great Sphinx's beard vanishes while its tip still shows
*Severity: visible · Confidence: confirmed (retail Saturn and the PlayStation do it too, checked in Mednafen) · Fix: on main (2026-12-23, Alan's OK after playing it in Mednafen); not run on the Saturn*

- Reported in play, 2026-12-22, a recording: LEVEL8C room 13, 44032 -1280 38400, heading 0, looking down with Look and Up. The beard goes in one frame with some 30 lines of it still on the screen.
- **Cause:** the head is one static of room 3, and its jaw and beard hang 4,600 units below that room, into rooms 1 and 0. A static is drawn only while its own room is listed, and room 3's opening leaves the frame first.
- **Fix, in the level data:** `saturn/static_parts/LEVEL8C.txt` makes 29 of the head's 56 faces (jaw and beard) a static of room 1, at the same place. The packer (`part_statics`) refuses a static with a collision box or one placed twice.
- Cost: 208 bytes in this level, no new faces, nothing in the program. Slowed Mednafen, 240p, four views: master within 0.3 ms, slave within 0.03, VDP1 the same.
- 37 other statics reach past an opening; three of them, simulated from 400 views each, lost a visible part in at most 3. Left alone.

### 473. The Obelisk's green pool flashes: its floors paint over its walls
*Severity: visible · Confidence: confirmed · Fix: the walls cut, on main (2026-12-23); not run on the Saturn yet*

- Reported in play, 2026-12-22, "really bad Z fighting in this spot": LEVEL8B rooms 70 and 72, the pool inside the big hall's walkway. Its walls stand 1792 to 3072 high, one quad each, so each sorted by its farthest corner, down on the pool's floor, before the floors of the pockets behind it.
- **Fix, in the level data:** `saturn/wall_cuts/LEVEL8B.txt` cuts 12 of them, 20 faces more. Wrong pixels over 20 views from above the water and under it 28,046 -> 4,580; over 16 more 1,600 -> 281. No view worse by 30.
- The heights meet the corners the neighbours have, where they can. A corner inside a neighbour's edge opens a slit as the water ripples: pixels with nothing drawn on them, the same 20 views, 482 before, 425 cut every 1024, 110 as it is.
- Cost: 368 bytes of the Obelisk's data, nothing in the program. Mednafen at the Saturn's speed, cut every 1024: master +0.14 ms, slave +0.15, VDP1 +0.27, 30 fps.
- **Left:** what still flashes there is ledges over the walls they stand on.

### 466. Stretched walls in the Sanctuary: sphinx hall, secret water room, two-statue hall, room 52
*Severity: visible · Confidence: confirmed (retail Saturn and the PlayStation have the same tall quads) · Fix: these rooms done, on main (2026-12-23, Alan's pick); the rest of the level open*

- Reported in play, 2026-12-23: climbing the outer wall before the Sphinx's left paw (LEVEL8C), and behind the secret door to its right. One texture is pulled over a wall 1.45 to 4.25 times too tall.
- **Fix, in the level data:** `saturn/wall_cuts/LEVEL8C.txt` cuts the walls into pieces, each with the whole texture. A line may now name its cut heights (`room quad at Y ...`), for walls with a sloped top or foot. Sphinx hall (rooms 0, 1, 3, 6 to 15): version A, 55 walls, 65 faces more, about half of the stretch seen; the walls chosen by picture gained a face. Secret room (33 to 37): 70 walls, 93 faces, 99%.
- Cost: about 2.8 KB of low RAM in this level, nothing in the program. Saturn, 240p, the hall's heaviest view (room 13), master / slave / VDP1 ms: 21.3 / 26.3 / 23.2 before, 22.5 / 27.0 / 23.8 with A, 30.0 fps both. The secret room only in slowed Mednafen: 30 fps in all 9 views.
- The hall's black ceiling (462) looks the same after it.
- Fuller versions of the hall: 126 walls (about 85%; the rock repeats in rows from afar) and 235 (99%). Alan took A.
- **Two-statue hall and room 52, on main too (Alan played both beside the old walls):** the hall full of water (4, 5, 21, 22) and drained (51, 55, 53, 54) has a list each, 110 faces more a state; room 52 with its passage (48, 49) 105 faces, every stretched wall. 5.9 KB of low RAM. Slowed Mednafen, 240p: no view slower than before; the slow ones were so already (drained, from the west ledge at 28160 12544 50688, heading 4000: 20 fps both). Not run on the Saturn.
- **The carved wall left of the west ledge in the drained hall (54/18, 54/56, 22/18), on main too (Alan's OK by a picture):** 8 faces, 160 bytes, 30 fps there in slowed Mednafen; its rows of signs repeat well.
- **Left as they are:** the other carved walls round the niche, and rooms 18, 19, 38, 39, 45/50, 46, 47, 56, 57, 61, 62. Other levels have such walls too (12,600 in all, 266 KB to cut); Alan calls them out while playtesting, and only those are cut.
- **The statues themselves, 2026-12-26, branch `statue-stretch`, merged 2026-12-26 with the heads below (Alan: "the statues still stretch really badly despite our work to sub divide").** The first split was still in; it covered the heads and shoulders and about half of the bodies. Left were the leaning chests and arms (no wall cut could take them), the carved panels by the heads and most of the legs, 2 to 4.5 times too tall; same corners on the PS1 and the retail Saturn. 184 faces cut in both states of the hall, 306 faces more, 5,328 bytes. New line form `room quad slope N` in saturn/wall_cuts (`cut_slopes` in tools/pack_level.py). Slowed Mednafen, 240p: 17 views round the statues and all drained views keep their fps, but at 7 of 9 spots near the top of the flooded hall, looking west over the heads, it falls (30 to 22 at sector 38,47 height 24*256; main is at 24 one sector nearer): the VDP1 list goes from 32.2 to 33.3 ms there. The Saturn's VDP1 took 0.76-0.82 of Mednafen's time elsewhere (issue 297), so it may hold 30; not measured. Left alone: the narrow strips between chest and arm and along the ledges.
- **The heads, 2026-12-26, same branch, merged 2026-12-26 on Alan's "yes looks good" after playing it in Mednafen (Alan before: "Its the head pieces that still stretch like crazy and look awful").** The split of 4 December gave each piece its own quarter of the texture, so the bricks stayed as long as before. Cut again so the texture repeats at about 20 units a texel (a wall: 16): meshes 242/243/244 68/68/34 -> 110/130/38 faces. Near the top of the flooded hall, slowed Mednafen, 240p: VDP1 up to 34.7 ms (main 33.0), 20 fps; with VDP1's prices at 0 both CPUs fit, master up to 19.2 ms (main 16.9), slave 16.7 (14.3). Saturn estimate for VDP1 25-28.5 ms (0.73-0.82 of Mednafen's), not measured. A list of faces hidden from there is worked out but left out unless the Saturn misses 30. **STILL TO DO when the Saturn is hooked up: time the view near the top of the flooded hall there** (room 22 at sector 38,47 and 37,47, height 24*256, looking west over the heads); it should hold 30.

### 467. The Obelisk's ledge with three pillars is slow looking down
*Severity: speed · Confidence: measured on the Saturn · Fix: on main (2026-12-23); Alan played it on the Saturn*

- Reported in play at 240p, 2026-12-22, with a photo: LEVEL8B room 49, 46400 -8448 61445, heading 1C00, look held and down. Worst straight down: 47950, z 61800, heading 3000. The whole height of the shaft and the rooms at its foot are drawn.
- **Fix, two commits:** 5b5f8a5, `saturn/view_faces/LEVEL8B.txt`: 237 faces of 15 rooms that can't show from some of the ledge's 10 camera squares aren't drawn from there. e8a2588: a list can hold an item (`still 66` in the file), and the wrapped creature at the hall's end (item 66, a mutant, 22 meshes) isn't drawn from the 6 squares it can't show from. Only its drawing is skipped, and only while it is wrapped: once it wakes it is drawn as before, so the view can drop below 30 again.
- Saturn, 240p, a run each, before, with the list, with both: straight down 28.41, 28.73, 29.97 fps, master work 33.5, 33.8, 26.4 ms, slave 31.7, 31.6, 24.9, VDP1 31.3, 30.0, 29.4. The photo's view 30 fps before and with the list, VDP1 31.6 to 28.3 ms.
- Cost: 1.1 KB of the Obelisk's data; 0.5 KB of the program in every level, 1.0 KB of high RAM as it rounds.
- Checked in Mednafen with the list off and on from the same moment: no hole, normal and flipped level. The list names faces by number: a change to one of its rooms' faces stops the packer until `python -I tools/viewfaces.py make LEVEL8B` is run again.

### 465. The Sanctuary's sphinx hall is slow from the Sphinx's back
*Severity: speed · Confidence: measured on the Saturn · Fix: on main (2026-12-23); Alan played it on the Saturn*

- Reported in play at 240p, 2026-12-22: LEVEL8C room 1, 39450 -6912 48640, heading 4000, on the Sphinx's back facing its head: 20 fps. The hall behind the head and under the back was drawn and then covered: 725 of 943 VDP1 commands left no pixel.
- **Fix:** four flat solid shapes in `saturn/occluders.txt`, the first ones the game uses, and a new word there, `above`: a shape that counts only with the camera above its top, as a tunnel runs inside the Sphinx's body.
- Saturn, 240p, a run each: 20 to 30 fps there (slave work 39.5 to 24.9 ms, VDP1 34.8 to 23.6); 30 fps further back (38400) too.
- Checked: random sight lines from the hall's air meet a drawn face before each shape; pictures with and without the shapes at 20 places in Mednafen, nothing missing.
- Cost: 108 bytes of the program, in every level. Where the Sphinx hides nothing, 0 to 0.2 ms of slave work in 8 of 9 views, 0.7 at the ninth (38400, z 57000, heading 8000; 30 fps), Mednafen. No other level has shapes.
- Still slow, Mednafen: falling past the face, 15 to 20 fps while the camera is pressed to it (a shape inside the face gained 1 to 2 ms, left out), and the shoulders (39450, z 46400 and 51000, turned to the head), about 20.

### 464. A common wall in Khamoon, the Mines, Atlantis and the Pyramid shows its darker twin's picture in Remix
*Severity: visible · Confidence: confirmed in Mednafen (the PlayStation in the Obelisk and the Great Pyramid) · Fix: on main; not looked at on the Saturn*

- Found looking for 462's fault elsewhere. The PlayStation has these walls twice, once darker; the Saturn's colours are a tenth darker than their own, so `tools/ps1art.py`'s nearest match took the wrong twin. In Khamoon the wall came out orange and speckled where the PlayStation's is yellow sand with streaks.
- Which: LEVEL8A texture 14 (265 quads), LEVEL8B 13 (790), LEVEL10A 54 (268), LEVEL10B 25 (122), LEVEL10C 25 (424). Read from the faces on the same corners in both levels' data; all 16 levels compared so.
- **Fix, in the level data:** those five name their PlayStation texture (`PS1_PICTURES` in tools/pack_level.py). Original lighting's data is unchanged.
- Cost: none found. LEVEL8A's and 8B's files packed with and without it are the same sizes, the other three the same as main's. Mednafen, 240p, LEVEL8B under water (room 70), the same program with either data, seven visits each: main CPU 21.6 to 21.9 ms both, second CPU 5.3 to 5.4, VDP1 27.4; 30 fps. The first visit with the new data read 33.1 ms for its first seconds, at 30 fps: taken for a wait the counters miss (it fills the two fields exactly), not proven.
- **462's other candidates, looked into:** Mines 80 and Atlantis 94 get the same rock at a slightly different scale, not worth a change. The near-black textures of LEVEL2, 6, 7A and 7B are water flecks, their black see-through. The Colosseum's two underwater grilles (LEVEL5 texture 44, rooms 31 and 39) show dark grey between the bars; left.
- **Pictures by place (on main, c507c88, 2026-12-23; Alan's question why the packer guesses at all):** Remix takes each solid room texture's picture from the PlayStation's face on the same corners (`faces_there`, `picture` in tools/ps1art.py), brought to the Saturn's size where the PlayStation's is narrower (16 for 32, 48 for 64: colour matching never considered those, so about 1,500 faces had another picture, and some 500 kept the Saturn's colours). All 112,428 solid faces with a counterpart in the 16 levels read back as the PlayStation's; colour matching is left for textures with no face there and for see-through ones, unchanged. PS1_PICTURES and OWN_PICTURES are gone. Files the same sizes, program unchanged; Mednafen, 17 spots in 11 levels: main CPU -0.16 to +0.32 ms, VDP1 the same within 0.2 ms. Not run on the Saturn. Replaces the branch picture-check. Still the Saturn's colours: 1,462 see-through faces (the same drawings and holes on both). Objects keep the Saturn's drawings and take only colours: no wrong pictures, 475 of about 68,000 faces compared more than 1 of 31 off, most visibly Natla's Mines' skater's skin and lava boulder.
- **The see-through faces (on main, 2026-12-23, Alan's OK by the pictures):** 1,462 faces drawn see-through kept the Saturn's colours: 1,299 as the bright colour that marks the Saturn's holes was counted when the pictures were compared, 163 as the PlayStation's picture has no holes. They take the PlayStation's picture by place too, holes as they were; 4,733 see-through faces read back exact, 125 with 0.3 to 3.1% of texels a neighbouring colour (two colours made one, to free the see-through index). 958 of the 1,462 are water's sparkle, which never reaches the screen: `take_water` has every one of its 3,820 faces out of the rooms for our own flecks. The flecks keep the colour of the Saturn's texture (`water_art`), as they were: the PlayStation's, 2 to 4 of 31 lighter, was tried and left out. No size or program change. Mednafen, 14 spots in 11 levels: main CPU within 0.1 ms but for 0.4 ms less at one in the Mines. Khamoon's room 66 reads 18 ms more a frame but draws more frames (23 against 20 in the same time): VDP1 takes 49.8 ms there against 50.5, on either side of three fields, so some frames wait elsewhere than in the counted wait. Not run on the Saturn.
- **Objects and enemies by place (on main, 2026-12-23, Alan's OK by the pictures, the Mines block included):** their colour tables were matched by looks; now each texture's PlayStation picture is the one on the same face of the same mesh (`object_faces_there`). The same drawing: its colours. Another drawing: the picture itself, brought to the Saturn's size (309 textures in 16 levels), but not where a trimmed triangle draws it, as colour 15 ends its lines. Of some 68,000 compared faces 475 were more than 1 of 31 off, 147 are; the rest are mostly triangles and pictures of another size. Most seen: the push block of the Mines loses the Saturn's grey letters and orange marks for the PlayStation's blue NATLA, so it looks like the walls round it, as there; the lava boulders and the skater's skin. Level files within 16 bytes, no program byte. Mednafen, 31 spots in 9 levels: CPU and VDP1 within 0.3 ms. Not run on the Saturn.
- **What the Lighting choice changes, counted for Alan (2026-12-23):** 115,293 of 117,287 room faces changed palette before pictures by place, 1,507 of them to another picture than the PlayStation's. Remix's light still adds or subtracts away from its base light (13), where the PlayStation multiplies: about 15% less blue over the solid walls by the plain rule (no fog, no rebase), seen in the game on LEVEL8B room 24's wall. Not worked on.
- **The dark rock, on main too (Alan has seen the pictures):** the dark rock of the Mines, Atlantis and the Pyramid turned grey in its cracks where brightly lit; the PlayStation's stays black. Same cause as 462's grey: a level added to every channel past the base light, where the PlayStation multiplies. Those textures (9 to 12 a level, a fifth black or more) now keep the PlayStation's own colours (light 128 of 128, not 104) and the game fits their steps at every light, not only below the base (`DARK_ROCK` in tools/pack_level.py, `rockCurve` in saturn/render.cpp, `rock_adds` in tools/planepack.py). Reckoned for the two main rocks over their faces' lights past the base, the brightness is off by 0.6 to 0.9 of 31, 2.9 to 3.8 before. Seen next to the PlayStation at LEVEL10A room 33 (96768, -7168, 28160, heading 0) and LEVEL10B room 98 (59904, 11520, 38400, heading 4000); the Pyramid's brightly lit rock not seen in the game.
- Its cost: the level files are the same sizes, the program 684 bytes more. Mednafen, 240p, 8 spots in the three levels: CPU work within 0.3 ms either way, VDP1 the same or up to 1.3 ms less. A first build read 10 ms more of the main CPU at LEVEL10C room 46, at 30 fps: a trace showed the CPU in vdp1Drawn, waiting for VDP1 outside the counted wait; the final build reads as before. The odd reading of LEVEL8B above looks like the same. Not run on the Saturn.

### 462. Grey squares and pale streaks on the ceiling of the Sanctuary's sphinx hall
*Severity: visible · Confidence: confirmed in Mednafen (retail Saturn and the PlayStation in the same place) · Fix: done, on main (2026-12-23); not looked at on the Saturn*

- Reported in play on the Saturn at 240p, 2026-12-22, with a photo: from the top of the sphinx (LEVEL8C room 3, 43520, -11876, 47500, heading 7000), square tiles at the edge of the open black over the hall. Remix lighting.
- Not the black faces that plug the holes up there (issue 447): those are the black round the tiles.
- **The streaks:** room texture 66 is 32x16 on the Saturn and 16x16 on the PlayStation, so `tools/ps1art.py`'s match took another texture's picture for it, 3.16 of 31 off and under its limit of 3.5.
- **The grey:** textures 26, 33 and 66 are rock running out into black, lit 14 to 17 there. Remix lights past 13 add a step to every texel where the PlayStation multiplies, so black turned grey (446's and 448's cause).
- **Fix, in the level data:** texture 66 keeps the Saturn's picture (`OWN_PICTURES`), and 80 corners of those three are held at 13 (`SKY_EDGES`, both in tools/pack_level.py). LEVEL8C's files keep their sizes, and no other level's change (LEVEL10A, 10B and GYM packed both ways; neither table names another level).
- Cost: none. The same program size; Mednafen at 240p, release discs without and with it, 240 fields a spot, medians: main CPU 23.27 and 22.94 ms at the reported view (it swings by frame), 14.03 and 13.99, 8.22 and 8.23 at two more; second CPU 25.27 and 25.49, 22.96 and 22.99, 12.13 and 12.15; VDP1 32.99 and 32.97, 30.11 and 29.97, 24.10 and 24.12. Before and after pictures from four spots.
- The other levels: issue 464.

### 456. The Load Game list fills the screen late in the game, over "GAME OVER" and "Load Game"
*Severity: visible · Confidence: confirmed in Mednafen · Fix: done, on main (2026-12-23)*

- Reported 2026-12-22, the user, on the Saturn at 240 lines: dead in the Obelisk of Khamoon, the list's 12 rows ran from the top of the screen over GAME OVER at one end and the page's name at the other, with the passport behind the text. All 15 levels and Current Position would be 16 rows, 292 lines tall.
- Retail's requester (`06028198`, its record at `06062484`) shows five rows of 18, scrolled to the chosen one, with a mark at the top or bottom where there is more. Its panel is a black rectangle with a blue glow drawn half-transparent three times (`0603b25c`): the passport shows through very faintly, the room, which is VDP2's, not at all.
- **Fix:** the list is retail's (the user's choice, 2026-12-22): its place, five rows, panel, "Select Level" heading, chosen row's glow and outline, marks for more above and below, and its colours. As there, A on the passport's page opens it, only up and down work in it, B goes back to the page, and GAME OVER and the page's name are hidden while it is up. In play, after dying and for the title's Start Game list of levels.
- Current Position comes chosen, as there. Differs from retail: up from the first row goes to the last, down from the last to the first (retail stops); the heading, the chosen row and the marks are drawn once, not blended several times; the page before the list keeps our plain name and GAME OVER.
- 1,036 bytes of code and data, 1,056 less for a level. The drawing code whose place in the cache is chosen hasn't moved.
- Mednafen, a game saved at the Obelisk's crystal: after dying and in play, at 240 lines with 3, 11 and 15 levels reached, at 224 with 11; at the title, 224 lines, both lists, where a level picked from the scrolled one (City of Khamoon) is the one that loaded. Lightning, the other user of the changed quad code, in Thor's room (Folly): 36 pictures, the same before and after. Not run on the Saturn.

### 454. The health bar loses its frame and background when the scene is full
*Severity: small, a few frames · Confidence: confirmed in Mednafen · Fix: done, on main (2026-12-22)*

- The draw list holds 256 draws, and a bar asked for 14, one a rectangle, last of all: with the list full its rectangles were left out.
- Found by PERF_SOAK's count of the tables (`tools/perfsoak.py tables`) on the bot's route: only the Colosseum (from tick 319270) and Palace Midas (443816). On 2026-12-21's main the list was full for 457 and 28 vertical blanks. On fdcb26d's the Colosseum asks for 259 draws at most, over 256 for 8 vertical blanks, and Midas for 246.
- **Fix:** a rectangle straight after another in the same bucket is one more face of its draw, so a bar takes 1 place. The most at the two fights: 246 and 233. The bar whole in every picture taken of both. 88 bytes of code (draws.s 48, frame.cpp 40).
- Speed, slowed Mednafen, 120 frames, release builds without and with it (not measured on the Saturn; differences under 0.2 ms are not to be trusted). Main CPU: Caves ledge with the bar on screen 24.28 and 24.08 ms, without the bar 24.48 and 24.41, Cistern with the bar 30.01 and 29.90. Second CPU: 17.74 and 17.68, 18.26 and 18.20, 26.78 and 26.74. VDP1 the same within 0.03.

### 463. The game runs faster than the clock for a moment
*Severity: play and look, now and then · Confidence: confirmed (the user's recording of the Saturn, and Mednafen) · Fix: done, on main (2026-12-23), counted on the Saturn*

- Reported in play in the Sanctuary of the Scion: Lara climbs a corner of the big hall faster than elsewhere. In the recording the same climb is played three times at a steady 30 pictures a second; the first gains 3 ticks on the others, 10 ticks in 7 pictures as she pulls herself up.
- Cause, since 33102ae (2026-11-01): the slave reads the clock partway through the frame before the one it updates, and runs one tick at least. Two frames that read the same tick ran one each, and the next still caught up its own: a tick more than the time that passed. It takes a reading near a tick's edge, which moves with the load of the view and with `renderTickSlip`'s slips of a vertical blank. Items, creatures, effects and the level's time all run fast; the CD's music doesn't.
- Retail can't: its ControlPhase (`0600f66c`) adds up the vertical blanks and keeps the rest.
- **Fix:** a tick run ahead of the clock is taken off the next frame's. The cap of 5 ticks a frame is as it was.
- Mednafen, Sanctuary room 6 at 55190, 54784, 240 lines, up and action, one slip asked for: 144 ticks in 140 frames of 2 vertical blanks before, 140 after. With no slip, or the reading 1.3 ms later: 140 in both.
- The same with nothing forced: on the Sphinx's back (room 3 at 39450, -6912, 48640), turning on the spot, 900 frames at 27 pictures a second in slowed Mednafen: 1,034 ticks where the clock allows 996 before, 995 after.
- On the Saturn, the same spot and turning, 3,600 frames (about 129 s), two runs each: 4,089 and 4,073 ticks where the clock allows 3,869 before (5.7 and 5.3% fast); 3,856 and 3,855 after, the clock's own count. 27.9 pictures a second before, 28.0 after.
- A second one beside it: the menu's closing (and any hand-over back to play) gave the slave the master's clock, which has `renderTickSlip`'s slips taken off, and the slave compared it with the clock as it is: up to 5 ticks at once in the first frame back. Ten slips forced: 5 ticks before, 1 after. The slave now gets the clock it reads.
- Not touched: cutscenes, the menu and the title update on the master, whose count was right. The level's time counts the ticks run, so it now keeps to the clock too. The CD's music plays by itself.
- The bot's routes and the soaks run one tick a frame (`TICK_REPLAY`), so they never showed this, and nothing in that build reads what the fix changes: their game code compiles the same, only main() reads the clock once more. 12 bytes more in the object file. Its cost in ms is not priced: all four Saturn runs were out of step with VDP1. The code is a few instructions a frame.

### 458. The top lines dark for one field as the game comes back from the inventory
*Severity: visible · Confidence: confirmed (the user's recording of the Saturn, and Mednafen) · Fix: done, on main (2026-12-22), not run on the Saturn*

- Reported in play in the Sanctuary of the Scion at 240 lines. The recording shows it at both unpauses in it: the top four or so lines dark for one field. Not 453, whose fix was in that build.
- Cause, since 7ac9e3f (2026-10-25): what VDP2 shows changed with the first frame back (the picture off, the frames' dim of 64 lifted) in the vblank-out interrupt, after its wait for the screen's first line, and after the start of a plot if one was queued. Until then that frame showed through the inventory's dim.
- Now in the vertical blank before it, as soon as the buffer change is certain, where the planes' own registers change. The menu's opening and a level's first frame go the same way.
- Mednafen, release builds, every field compared with the next. Sanctuary's start, three unpauses at 224 lines and three at 240: 3 or 4 dark lines at all six before, none after. Fixed build at the starts of the Cistern and the Colosseum (planes), both heights: menu opened and closed twice each and the level's start, no such lines. 88 bytes of high RAM; a frame's work is the same but for one test a vertical blank.

### 453. Wrong quads for one frame as the game comes back from the inventory
*Severity: visible · Confidence: confirmed in Mednafen and on the Saturn · Fix: done, on main (2026-12-22)*

- Reported in play, long standing: on unpausing, some quads drawn wrong for one frame, once or twice, then never again.
- Cause, since b1c990c (2026-10-26): the shaded copies of colour tables were all forgotten as the first list back went to VDP1, their slots free as if never drawn. The next frame's faces then built their copies over the ones VDP1 was drawing that list from. Each slot pair fills in the order the view asks, so after an unpause or two from one view nearly every copy lands where it already was, and little or nothing shows.
- They were forgotten in case the inventory's item textures covered them. Those can't reach them: `tools/pack_level.py` `vram_check` stops a level whose items pass the 40 slots the copies lie above. In every level at 86100bc, all three sets of data, 58,048 bytes or more lie between them (Lost Valley the closest). So they now hold for the level.
- Mednafen, release builds, the tables the first list back draws from compared as it is plotted and once drawn. Caves ledge, four views: overwritten on the first unpause in all four (32 to 73 faces of the 478 to 1,011 drawn), 0 to 3 faces by the fourth. The same saved moments with only the clearing taken out of the running program: none, and the wrong quads gone from the picture. Rebuilt with the fix, three of the views: none. Tihocan by the last statues, three views: up to 18 faces before, none after; under water no face takes a copy, so nothing shows there.
- The Saturn, by discs that pause and unpause themselves and count (Caves ledge, six unpauses): 51, 24, 0, 0, 0, 0 overwritten before, none at any of the six with the fix.

### 449. Push blocks: sides missing beside ramps, and sides drawn over what stands before them
*Severity: visible · Confidence: confirmed in Mednafen (the PlayStation at Atlantis's cases and Midas's ramp) · Fix: done, on main (2026-12-22); two small patches left*

- A side beside a ramp was left out as hidden (a sector's floor is its slope's highest corner): City of Khamoon's block by the small sphinx, Palace Midas room 42, Natla's Mines. Since c9e6bbb (2026-12-05).
- Sides sorted by their own depths came out over the wall, ledge or web in front: St. Francis' Folly, the Mines, the three glass cases in Atlantis room 47.
- **Fix:** saturn/blocks.cpp reads what stands round a block (at rest every fourth frame), renderer/blocks.cpp sorts each such side past what hides it, and cuts off the strip a level ledge hides. Only for push blocks in rooms being drawn; a frame without one runs none of it.
- Seen in Mednafen, 256 views of the blocks in six levels (`tools/depthsee.py rings --walk`). Main CPU on the Saturn, before and after: ledge 24.50 and 24.50 ms, Khamoon room 3 8.82 and 8.58, Atlantis's alcove 16.56 and 16.82. Slowed Mednafen: the Obelisk's four blocks 16.63 and 15.94, Atlantis's three cases 16.48 and 16.90. 3.2 KB of high RAM.
- **Left:** in Midas room 42, close and low, a triangle of about 80 pixels at the far end of the side: the ramp before it and the wall behind it share their farthest corner, so nothing sorts between them (wrong before too). In Atlantis the web on one side of a case is modelled 11 units inside the block; it is drawn over the block, as on the other side.

### 448. The title's items and text 64 of 255 too dark; the sunglasses black or pink in both menus
*Severity: visible · Confidence: confirmed in Mednafen (the retail Saturn and the PlayStation on the same screen) · Fix: done, on main (2026-12-22); not looked at on the Saturn*

- Seen 2026-12-21 on a release disc: the passport nearly black on the title's ring, its opened pages too. The black cover is the art's (both originals); the missing brightness is not.
- **Cause:** `screenClosing` (saturn/screen.cpp) dims VDP1's frames to `PICTURE_DIM` as the inventory closes over the paused scene; the scene's next frame clears it. The title's backup memory and Press START pages call `closeBackground()` too and open the next page over the same picture, so colour offset B stayed at -64 on everything VDP1 draws there, the text included. Since those pages came in (3ccc2ed, e9bafec, 2026-11-18, by reading; main da1dc42 and 4bae689 both show it).
- **Fix:** the frames are dimmed only when the picture is the paused scene (`gCaptured`). No work a frame.
- Checked in Mednafen, main against this: the title's offset -64 -> 0, on the first boot and after the soft reset from the Caves; the Caves' inventory opening and closing with the same offsets as main's at every step.
- **The sunglasses, in the title's ring and the game's alike:** the same model, colours and light in both, and drawn alike at the same angle. Two dark colours, which the game lights by adding and taking steps where the PlayStation multiplies (446's cause): black away from the ring's light, pale pink towards it. The boost of their light (4f12700, 586a122), put in when 448's dimming hid them on the title, traded black for pink.
- **Fix, in the level data (`GLASSES_NORMALS`, `GLASSES_COLOURS` in tools/pack_level.py), the boost gone:** normals 0.4 as long and the two colours held as given, fitted over every side the ring shows. By calculation off the PlayStation's by 20 of 255 (root mean square) where the boost was 64 off and no boost at all 37. No byte more in any level, less code. Both lighting choices. Seen in Mednafen in both menus beside the PlayStation.

## Rendering: the new renderer's open work

Not differences from retail: open work on the renderer being rebuilt in the
render lab (`lab/`, `make lab`, `tools/lab.py`), measured or known and left
for later. Times are Mednafen at the ledge with the master alone, unless the
issue says otherwise.

**Each issue has these fields:**
- **Kind**: *speed*, *look*, *correctness* (the new way not yet doing what
  the game does), or *coverage* (not yet measured or checked somewhere).
- **Size**: what it is worth or costs, and whether that was measured or
  estimated.
- **Fix**: small / medium / large.

### 471. Looking down by the Sphinx's keyhole is slow
*Kind: speed · Size: 20 fps in that look, 30 standing, in Mednafen · Fix: done, on main; not run on the Saturn*

- Reported 2026-12-23, the user, on the 39 ms of issue 468. 460 of the look's 483 pieces of the room leave no pixel: they lie under the Sphinx's head, which its solid shapes didn't cover from above.
- **Fix:** one more solid shape in `saturn/occluders.txt`, the top of the head from above. 40 bytes.
- VDP1, Mednafen, release build, 240p: at the keyhole 35.9 -> 27.5 ms (20 -> 30 fps), on top of the head 39.4 -> 24.5 and 36.0 -> 23.9 (20 -> 30 fps), looking down and right at the keyhole 30.9 -> 25.0. Retail does 20 fps at the keyhole. The other looks of the 36 cost the same.
- Checked: with issue 472's beard too, 48 views; no hole in 35,916 sight lines from the hall; 48 more places in the hall and the 36 looks round the Sphinx show the same picture with and without it, apart from the turning crystal, Lara's breathing and finer or coarser textures.
- **Not checked:** the Saturn.

### 468. Looking down by the Sphinx's keyhole, black covers the view
*Kind: picture · Size: up to the whole view, one spot measured · Fix: done, on main; not run on the Saturn*

- Reported 2026-12-23, the user on the Saturn. LEVEL8C room 3, Lara at 42496, -12032, 48640 facing the block with the keyhole, Look held with Up.
- **Cause:** the black lid that closes the hole over the hall (`sky_lid`, `plug-holes`). A quad with a corner behind the camera is cut into tiles, but the black texture is too small to cut, so it was drawn whole with its corners held at the near plane, over what stands in front.
- **Fix:** such a piece is cut at the frame's sides and drawn in its place in the order (`nearBlack`). Behind everything instead, rooms past it showed through in Khamoon and Atlantis. Retail and the PlayStation show the floor and the block there, and so do we now.
- The jump at the block is the same as in retail: Lara rises 154 units in both, and room 3's ceiling is at -13056 in retail and PlayStation data, the height of our lid.
- Checked by the Sphinx, Mednafen, 240p, six looks from each of six places: five looks uncovered, no new black. VDP1 at the keyhole 42.3 -> 35.9 ms. 736 bytes.
- Checked at the black pieces of the 8 levels that have them, 435 views, 44 of them from the game's own camera and the rest made up right against a piece. Views with over 30 undrawn pixels: 61 before, 21 after; from the game's own camera 2 before, none after.
- **Left:** six made-up views gained cracks 1 to 3 pixels wide beside a piece (LEVEL8B, LEVEL7B, LEVEL8C, up to 326 pixels in all); a more exact cut didn't change them. LEVEL8C room 15 leaves up to 8,000 pixels undrawn from right under its ceiling, before and after.

### 461. A large face close to the camera goes undrawn: a hall of mirrors by the Sanctuary's large medipack
*Kind: picture � Size: a face at a time, a few frames, up to 14,368 px seen � Fix: done, on main (2026-12-23); not run on the Saturn*

- Reported 2026-12-22, the user's recording. LEVEL8C room 12, the medipack at 34304, -8704, 49664; the face is the steep ceiling over it, (34816,-12288,50176) to (33792,-8704,49152). Lara at 34550, 49500 facing 0xC000: gone while the camera closes from x 35007 to 34906, about 20 vertical blanks.
- **Cause:** the projection holds screen coordinates to -1024..1023. Two corners of the ceiling lie far past that; held, the quad winds the other way on the frame and `facesroom.s` drops it as seen from behind. The test in room space that saves such faces ran only with a corner at the near plane.
- **Fix:** a face wound the wrong way with one of its first three corners at a limit is tested in room space too (`.Lheld`, `roomQuadNear`). No level data.
- Why `tools/voidsweep.py` missed it: it casts rays at the level's own faces, and this one is there and faces the camera.
- Checked, Mednafen, Holes view: the closing camera 13,288 px undrawn -> 0 at all 30 steps. 61 random places and headings round the medipack: three holes (13,288 to 14,368 px) -> none; two slivers of 21 and 64 px at the frame's edge are there before and after, not looked into.
- Cost, Mednafen slowed to the Saturn's speed, HW_LOG build, 240p: 0.02 to 0.24 ms of the slave in six views from the spot, the master and VDP1 the same. Where the hole was, the ceiling is drawn now: 5 or 6 commands, VDP1 14.4 -> 16.8 ms, the slave 2.9 -> 3.9, 30 fps. The program file is 16 bytes longer.
- **Elsewhere:** by calculation over the bot's run (every 100th view, the camera's room and its neighbours, what stands in front ignored, so upper bounds) every level loses a face this way at times. Over 1000 px: LEVEL1 room 15, LEVEL4 47 62 19, LEVEL5 29 8, LEVEL6 56 24 45, LEVEL7B 111, LEVEL8A 5 52 41, LEVEL8C 1, LEVEL10C 59. None looked at in the game.
- **Not checked:** the same winding test in `facesmesh.s` (objects); the PlayStation at this spot.

### 447. City of Khamoon: a hall of mirrors behind the sand room's ceiling trapdoors
*Kind: picture · Size: one shaft, four trapdoors · Fix: done, the trapdoors (d2cbc88) and the other holes (branch `plug-holes`), on main*

- Reported 2026-12-21, the user: the big box room sand floods into; a trapdoor in the ceiling opens and there is a hall of mirrors behind it.
- Where: LEVEL8A room 34, trapdoors 40-43 at y -1280, each opened by its own sector (1:7, 1:8, 2:7, 2:8). The shaft over them goes up to y -1536 and has sides but no top in retail's data. Khamoon isn't an erase level, so the last frame shows there (267). Flooded, room 62 takes the room's place and has a portal up, so there is no hole then.
- Colour: black. PS1 disc in Mednafen at `34@40448:2304:44544`, trapdoor open, looking up: solid black.
- Why 442's check missed it: `mark_empty` marks rooms with nothing in them at all. Room 34 has about 200 faces; only one is missing.
- Fix: `BLACK_GAPS` in `tools/pack_level.py`, one quad over the shaft with four corners at no light and an all-black texture of its own, so `.Ldark` draws it as a plain black polygon in Original and in Remix. (With the room's own sand texture, Original's darkest shade would by calculation still leave it dimly lit.) No program change.
- Checked, Mednafen: before, the last frame shows, magenta in the Holes view; with a first version of the face, 0 magenta; the final version is black in Remix and Original as on the PS1. Remix Anti-Crunch wasn't run in the game (its colours are black in the packed file).
- Cost, Mednafen, looking straight up at the trapdoors: 0.65 ms of VDP1 (12,320 px), 0.85 ms (15,441 px) in a slightly different view, shut trapdoors included, 30 fps in both. Normal camera at the spot: no command more. The CPU's share (one face, four corners) not measured. Khamoon's Remix pack +48 bytes PKD, +96 TEX, +336 SUB. Clearing the whole frame would be 3.39 ms on the Saturn (267), all through the level.
- Saturn, 2026-12-21, looking up at the trapdoors, one trace of 45 frames each (`trapvoid_before`, `trapvoid_after`): VDP1 13.56 -> 14.14 ms (+0.58), the master's work 9.34 -> 9.35, 29.9 fps both.
- With main 4bae689 merged in: every level packed again in all three sets, only LEVEL8A's files differ from before the fix; the final face, Holes view on, 0 magenta (Mednafen).
- **The rest of the game:** `tools/voidsweep.py` casts rays from all over every room with doors and trapdoors taken as open, and lists where they meet nothing. It finds this shaft, 442's two rooms and those below, in levels whose frame isn't erased. The user, 2026-12-22: plug them all, by a black face or a screen clear. All have black faces (`BLACK_GAPS`, `BLACK_BACKS`); how much play sees comes from the bot's 100% run's camera.
  - **LEVEL8C (Sanctuary), the sky and the openings round it:** about 322 s of the run, up to 57% of a view. 99 faces: lids over rooms 3, 11 and 15, a missing piece of 11's ceiling, the openings in rooms 21 and 53, single ones in 52, 54 and 60.
  - **The Saturn, 240p, the camera held at three of the run's views, VDP1 ms a frame (as it is / 36 of the lid's faces / the frame cleared):** the courtyard, no sky in view, 20.08 / 20.08 / 22.11; the roof 20.08 / 20.92 / 22.08; straight up at the sky 8.87 / 13.94 / 10.92. All 29.9 fps. The clear costs the same in every frame of a level, and its lists must end sooner besides; the lid costs only where sky shows, and little else is drawn there. Those runs had the first 36 faces; with all 99 (`sanct_*_full2`; not 0101-0103, Lara out of the view): 20.08, 20.96 and 13.94, 29.9 fps.
  - **The master's 0.9 ms at the roof with the faces:** its share of the rooms' corners (`chunks`) takes 8.4 -> 9.3 ms, and its wait for the slave after that 7.0 -> 6.3; its whole render 28.66 -> 28.87, one trace each: mostly out of a wait. With all 99 the render is 29.34 (+0.68), 3.5 ms of the frame left; at the courtyard and the sky it is as before.
  - **Looked at in the game, Holes view:** LEVEL8C from 22 places, closed but for specks of 1, 7 and 20 px, seams between the level's own faces right by the camera, nothing missing there. LEVEL10B's ten, LEVEL8B, LEVEL10A, LEVEL2 and LEVEL3B 0 px; LEVEL7B by eye. With the fog lines (ced9f65) in, the same, LEVEL7B not looked at again; five views across Sanctuary's sky from corner to corner, past its line, 1 px at most.
  - **LEVEL8B (Obelisk):** room 59's recess over the pool (one face, +0.56 ms of VDP1 looking up from the water, Mednafen 224 lines); the tall shaft's east side, rooms 19 to 21 (10 faces); small ones in 8, 25, 28, 75, 76.
  - **Slivers and places the run hardly sees:** LEVEL2 room 21 (the floor under a bed), the doorways behind doors with no trigger found (LEVEL8A room 12, LEVEL8B room 9, LEVEL2 room 90; two faces each, seen in the game with the doors shut only), LEVEL3B 0, 8, 18, LEVEL7B 29, 109, 112, LEVEL10A 45, 82, 90, LEVEL10B 83 and the edges of the grates in 7, 96 and 13. LEVEL10A 88 and 96 to 98: the bars' top row over four doorways, their texture's empty texels made black, so no face more.
  - A face near the camera is cut 4 x 4 at most, so one of several sectors right by the camera shows a gap: those are a sector or two a side. The sweep takes a face turned the wrong way for rock and calls the hole closed: check the winding.
  - Not holes: LEVEL2 room 41 (the sweep's own, 0 px in the game), the Gym's window rooms (open only on the side nobody can stand on).

### 432. Plane masks: dips and pits show under the VDP2 floor in places, and the fix costs the slave
*Kind: picture · Size: two places not yet looked at again (below) · Fix: small*

- **Merged 2026-12-12 (branch `plane-masks`):** each room under a VDP2 floor kept to its own openings, column by column (per-opening windows: pit 27's walls no longer paint black from the upper gallery); the Colosseum's tunnels 68 and 69 kept to their doorways; rooms past the floor walked through any window (a skipped tiny window showed the floor in their place); a dip's faces cut to its mouth, so one ring of flat masks covers Lost Valley's dips (within 1 px of two rings); the plane's fog from each floor's own curve, its changes written in the hblank before their line (no 60 Hz shimmer) and started by a late frame change (no field without fog); the Colosseum skirted on all four sides. Saturn against main at the branch point, 29.9 fps everywhere, ms a frame: Lost Valley dip VDP1 21.00 -> 20.54, slave 16.12 -> 16.16; Colosseum pit view slave 24.88 -> 26.39, VDP1 12.54 -> 13.07; arena, Caves vine room, ledge unchanged or better; the Cistern 0.2 more of the master, once the tick slip (branch `tick-slip`) keeps its frame loop in step.
- **Still to look at:** the Caves vine room's ceiling dip on screen (its faces cut to the mouth, never seen from a camera that shows it), and pit 0's corner triangle below.

- **Before the merge, Lost Valley's dips** (rooms 51 and 56, 256 deep; Lara at 51@40562:3584:29276, yaw 0xD5A4): one ring of masks let the dip's hidden faces show as grey specks, 404 px; two rings covered them at 0.65 ms of the slave (7.91 -> 8.69 ms, Saturn `valley-dip`). Flat masks tested against the dip's box and the faces cut to the mouth replaced both.
- **The Colosseum's pits** (`rims 2`): a small floor-coloured triangle in pit 0's corner where the polygons show black; pits 27 and 29 not looked at one by one.

### 429. XL2's two CPU vertex ideas, not yet tried here
*Kind: speed · Size: estimated 1 to 2 ms a frame at the flooded Cistern pose, not measured · Fix: medium each*

- From XL2's SCU DSP notes (the Discord, 2026-12-07: Z-Treme/Irreel, SGL based), after our DSP check (branch `nodsp`: Saturn at the pose, DSP 27.1 fps, meshes on the CPU 26.0, everything on the CPU 25.4).
- **The divider started as soon as z is known**, x and y worked while it runs (39 cycles, then hidden), in place of our 1/z tables (`divScaled`, 0x1000000 / z by z >> 4 past z 1024; the near table nearer). His measure: with that overlap the divide costs almost nothing, and taking it away is why his rotate-only DSP split lost. Ours: the cache study at the pose shows the tables' lines refilled again and again in `meshProjectAsm` and `roomProjectAsm`. Applies to the normal game, not only the no-DSP builds.
- **One pass per mesh vertex** (rotate, light, project together, his 184 cycles a point on the Saturn with clip flags and shade) in place of the no-DSP build's rotation pass (`meshrotate.s`, ~113 cycles a vertex on the Saturn) then projection pass (`meshProjectAsm`, ~46 in Mednafen), which reads and writes every vertex twice. Matters for the CPU-only build; in the game the DSP does the rotation.
- Neither is expected to beat the DSP: it wins because both CPUs are full the whole frame (XL2's own verdict: its value is a third processor). Order: after the cache-miss work on the master.
- Sized 2026-12-08 (branch `cache-levers`, Mednafen cache study at the pose): the 1/z tables never missing would save at most 0.75 ms a frame, both CPUs together. The divider needs starting a vertex ahead (six loops in `roomproject.s`, and `.Lodd` uses the divider too) and adds ~4-5 instructions a vertex, ~0.35 ms at the pose's 2,080 room vertices; a smaller table pays the same in its index. Not built. On the same branch a Mednafen cache gain of 0.8 ms (one copy of the mesh face loops) showed nothing on the Saturn.

### 431. Colosseum, east seats late in the level: the master can't draw the bodies in time
*Kind: speed · Size: Saturn 21 fps on main, 18 to 19 on fog, the master 45 to 56 ms a frame · Fix: medium*

- **Where and when:** the bot's chain `CHAIN_soak`, the Colosseum (`LEVEL5`), ticks about 338,000 to 359,000 (68 to 80 minutes into the level). Lara stands on the arena's east seats (room 79, about 52700, -3584, 41200) shooting gorillas 64 and 65 below. Found by the whole-game soak (issue 398), measured on the Saturn 2026-12-10.
- **Saturn samples** (tools/satsample.py, 240 frames each, the same frames as Mednafen, main 9635d72 / fog 749d19e, Remix): tick 345,820: the master's own work 45.1 / 51.2 ms a frame, its worst frame 48.5 / 56.5, frames past two vertical blanks 168 / 234 of 240; tick 358,987: 41.3 / 45.9 ms, 113 / 174. Mednafen undercounts it (91 / 173 at 345,820): this spot is CPU-bound, and Mednafen's master is 1.1x quicker than the Saturn's.
- **Saturn traces at 345,820** (HW_LOG, the same replay; ms a frame): main 21.2 fps, the master's mesh drawing (`draws`) 26.0, pose 5.6, draw list 5.0, feed 4.9; the slave idle 11.7; VDP1's list 25.6. Fog 19.0 fps, `draws` 31.3 (fog's darkened object faces). The user's own trace there (fog, the overlay open, standing on the seats facing north): 17.8 fps, the master's render 55.6 (`draws` 32.7, pose 6.2, feed 5.3, draw list 4.7), the slave idle 16.4, VDP1 24.1.
- **What's on the arena then** (the logic build replayed to tick 345,820, `--list-end`): dead, 7 lions (items 61, 62, 63, 67, 68, 69 on the arena floor in rooms 63 to 65, and 76 on the seats 3.5 m from Lara) and 2 gorillas (15, 66); alive, gorillas 64 and 65. A lion is 24 mesh pieces, a gorilla 16: up to about 230 creature pieces besides Lara's 15. How many are on screen each frame is not counted yet. The same spot at the level's start (a disc with Lara placed there) runs 29 to 30 fps: those creatures start hidden and draw nothing until woken. Retail keeps the bodies too: they must get cheaper, not go.
- **Not a VDP2 floor's job:** the time is the master's mesh drawing and posing; the slave (11 to 16 ms idle) and VDP1 (about 9 ms spare) have room.
- **Evidence** in the main checkout's `build/issue431/`: the three Saturn traces (`saturn_main_trace.json`, `saturn_fog_trace.json`, `saturn_fog_user_trace.json`, the last from the user's OBS recording `C:\Users\albat\Videos\2026-12-10 16-52-05.mp4`; open them in ui.perfetto.dev), both builds' Saturn samples of the level (`samples_*_saturn.json`), every item at tick 345,820 (`items_at_345820.txt`), and the replays below.
- **To get there:** `east_take.rpl` (the level's carry, a sample at 345,820 for the skip, `takeover 345820`): `make disc REPLAY=build/issue431/east_take.rpl PERF_SOAK=1 HW_LOG=1 START_LIGHTING=1` (with the Remix level flags, as satsample's discs) skips the bot's run to the moment, about seven minutes on the Saturn, then gives the pad: Lara invincible, START+L the overlay, the trace's playback on its pages. Mind issue 430 (a Saturn hang as drawing resumes after a skip; this spot has resumed fine five times). `east_host.rpl` replays the same ticks on the logic build (`REPLAY=... qemu-ppc build/host/logic DATA - 0 --list-end`). A sample disc at 345,820 (satsample.py `rpl`, `med`, `sat`) measures a fix on both machines.
- **Suggestions, in order:**
  1. Pose a dead body once. A creature whose death animation has ended never moves again, yet it is posed (and its pieces set up for drawing) every frame. Keep its last pose; check first what retail and OpenLara let move a body afterwards.
  2. Share the mesh drawing with the slave: it idles 11 to 16 ms a frame here while the master runs 12 to 22 ms over.
  3. Lighter lion and gorilla meshes, as the geometry diet did for the raptor and the T-rex (memory: geometry-diet).
  Measure each at tick 345,820 on the Saturn. Bodies only pile up as a level goes on, so this is the level's worst state, not a passing one.
- **Fixed on branch `body-poses` (2026-12-14), the design in [docs/body-poses.md](docs/body-poses.md):** a body at rest is posed at its root alone and drawn as one DSP job, meshrot.dsp placing its pieces from a record made once per death animation (every creature with 10 pieces or more, not only these); the lion's and lioness's diets (the user's viewer choices); lions, lionesses and gorillas 6 blocks off and more drawn as box silhouettes in their death pose (the user's). Saturn, the seats spot from its spot save (LOAD_SPOT, a trace): 44.1 ms a frame on main 4200a61, 33.4 on the branch, 30 fps with 3.5 to 4.3 ms of the master's to spare; the user played it there: "a huge difference", some drops here and there. Whole game in Mednafen (perfsoak, both builds): the Colosseum's frames past two vertical blanks 5.3% -> 0.7%, no level worse. Its RAM, the shipping build with Remix lighting: the box silhouettes 13.3 KB of high work RAM where all three animals are (Folly, Colosseum, Cistern), 8.6 to 8.9 where two are (Midas, Tihocan), the lion diets 3 KB back, the code 5.4 KB everywhere; Tihocan the tightest at 34 KB free (47 on main). Debug discs that replay into the Colosseum (HW_LOG with REPLAY) no longer fit its 48 KB room block: about 61.5 KB of debug code and rings on top of the game's.
- **Over the mesh budget here (2026-12-13, branch `seam-fix`):** the scene wants more mesh vertices than gMeshOut holds (2,816; the overlay's mv 2881 at room 74). Draws that don't fit are left out; before `seam-fix` a later, smaller dieted gorilla segment could still get the last slots with its parent left out, and its seam read leftover vertices: bodies stretched up the screen, VDP1 at 8 fps, then the watchdog's blue screen (seen on the Saturn and in Mednafen, main with no fog DMA). Now a joined segment goes with its parent. What's left out is the draw list's last pieces, not the farthest, and piece by piece: the user wants objects dropped rather than RAM added; dropping whole animals or the farthest first stays open if part-drawn bodies show.

### 440. The Cistern fills with creatures as the Colosseum's arena does, and the CPUs have little to spare there
*Kind: speed · Size: not measured with the creatures about · Fix: unknown, measure first*

- Reported 2026-12-17, the user: the Cistern "fills with a lot of enemies similar to the Colosseum arena, and we're deeply CPU challenged here". Said together with 439; whether they mean the last hall or the level at large isn't recorded.
- What the level holds (retail's item list, LEVEL7A): 37 creatures, against the Colosseum's 29. The lions are all in the last hall (rooms 60-67, see 439): two lionesses in room 61, three lions in room 66. Elsewhere: 3 gorillas (rooms 15, 21, 21), 6 crocodiles (3 on land in rooms 32 and 33, 3 in the water in rooms 0, 0 and 55), 20 rats (17 on land, 3 in water, across the level), Pierre at 3 places (rooms 9, 21, 40).
- Already on main from 431 (5595c78): a dead body of 10 pieces or more posed once and drawn as one DSP job; the lion and lioness diets; lions, lionesses and gorillas 6 blocks off or more drawn as box silhouettes. Its whole-game soak (Mednafen, the bot's route, `../trs_poses/build/b431/soak_report.txt`): the Cistern's CPU margin at the 1st percentile 6.5 -> 8.5 ms; frames over two vertical blanks 3.2% before and after.
- Without the creatures the Cistern is close already. Saturn, standing: the hall (`cistern`) 3.7 ms a frame to spare on the master, the flooded look-down (`cistern-flood-down`) 36.4 ms frames, over (437, 2026-12-16); the release's own layout at the Cistern spot, the master's work 23.38 ms (12655ec). 255 has the long views at 20-27 fps (from before most of the CPU work).
- Next: the user saves a state with the hall's creatures awake, and one with their bodies down; then a Saturn trace from a spot save (`LOAD_SPOT`, `HW_TRACE_AT`), the master, slave and DSP side by side, work split from waits. The creatures count as the scene's load: no fix tuned to where they happen to stand. The lever named so far for scenes full of objects is 438 (the slave builds the faces of the objects it projects; parked for its 5.1 KB of RAM).
- The bot's run (2026-12-18, `build/bot/CHAIN_late.rpl`): its CPU peak is at ticks 77,550-78,450, shooting water crocodile 65 from the room 102 platform in the flooded hall (Mednafen master 34.1 ms, 20.7 once the croc is dead). Profiled, the crocodile's own logic is about 0.5 ms; the rest is the view, the combat camera turned out over the hall: room projection +3.7 ms, room faces +3.3, draws +1.3, shimmers +0.7.
- The test spot is the user's own (2026-12-18): room 16 in the flooded hall, two water crocodiles and water rats about, Lara at 32552:-3328:57857 facing 0x45EB, made from a state of their debug window (`tools/spotfile.py state`) and written to the Saturn's system memory by a `SPOT_WRITE` disc (5d19b6d); a `LOAD_SPOT HW_LOG HW_TRACE_AT=900` disc measures it. Saturn: 38.2 ms a frame, 26.2 fps. Master: draws 14.3, room chunks 7.0, pose 3.2, list 2.8; slave: room faces 16.3, game update 7.8, walk 4.7, ahead 4.2, shimmers 3.2; DSP 6.7.
- Rooms the picture doesn't need, at that spot (each room's faces painted magenta in turn in Mednafen, a poke at `render::stagesTogether`): of 25 listed, 93, 51, 83, 92 show nothing; 87, 88, 89, 96, 98, 103 (the hall's far side) show only black, fogged past their doorways; 97 and 105 show black but for 36 and 66 lit pixels (the user saw them go); 95, 104, 8, 106 show 55-311 px. Leaving out those twelve (a debug test switch; their things kept, as `renderWalk` doesn't today): Saturn 38.2 -> 33.4 ms, 29.9 fps, the master 8.8 ms to spare, the slave now the limit by 0.8.
- A bake of it doesn't scale (study 2026-12-18, `tools/occmodel` litbake/littest, the level exported as the packer leaves it, flooded, the VDP2 planes' faces hiding but no room's): from every camera sector of the flooded Cistern, by eighth of a turn and pitch up/level/down, 24 views each (1.6 M), the rooms listed and those giving a lit pixel; tested on 20,000 random views and the bot's flooded cameras. On heavy views (1,800+ room vertices) leaving out every room with no lit pixel would save 3.2 ms (random) / 3.6 ms (bot) of room work on both CPUs; bakes that lose no lit pixel on the bot's views save 0.25-0.29 ms, a sector bake without spreading to the next eighths 0.8-0.9 ms but loses pixels on 1-3% of views (up to 18,000 px), and the tables take 140-430 KB. At the user's spot the safe bakes leave out only 93, 96 and 83. Fog goes by depth, so a far wall turned to the frame's edge comes some 20% nearer in depth and lights; and from somewhere in each sector most rooms show. As the November study found for hidden rooms (`perfect rooms -3.7 / baked per sector -0.7`), now with black counted as hidden too.
- The game's update at that spot, split (2026-12-18). Saturn, a test disc whose slave traces each rat's, crocodile's and Lara's update (switch `TRACE_ITEMS`, kept in a stash, not on the branch): 7.0 ms a tick = 7 rats 3.24 (5 in the water, 2 on land, one of them waiting each tick for a creature slot) + 2 water crocodiles 1.54 + Lara 1.48 + crystals, door, trap doors, sound and the loop 0.75. At 30 fps that is one tick a frame; at 26 fps one frame in seven runs two ticks (13.5 ms on the slave). The Saturn runs the update 1.24 times as long as Mednafen (rats x1.17, crocodiles x1.47, Lara x1.30), against x0.94 for the slave's other work. Inside it (Mednafen, `tools/callprof.py` on branch cistern-cpu: costs by call path, a creature's update with all it calls): a creature's animation and the wall and floor checks after it 35% of a rat / 33% of a crocodile, its view of its target 19% / 11%, its path 15% / 43% (the crocodile's box search, 5 steps a tick), its mood 10% / 6%; Lara's camera half of hers, her collision a third. Across the whole update by function's own cost: room and sector lookups (getRoom, getSector, getFloor, getSectorBelow, getNextRoom, getWaterSector) 17%, the box search 15%, animation frames and bounds 13%, target info 7%, a creature's wall checks (updateLocation) 6%; nothing else past 3%. The work is retail's: 8 creature slots (TR1X 2.0 `NUM_SLOTS`), the same 5 search steps.
- Where the update's time goes (2026-12-18): cache misses, not instructions. Mednafen's cache study (`../mednafen_cache_v2.exe`, both caches in full) at the spot: the update's code and data take about 4,700 line fills a tick, 67% its own code (each creature runs about 5 KB of code, more than the SH-2's 4 KB cache holds, so each of the 9 reloads it), 12% the constants GCC keeps beside the code (literal pools), 13% high work RAM data (the items, the stack, `level`, `rooms`, the target info, the sine and arctangent tables) and 7% the level's data in low work RAM. By Mednafen's prices the fills are about half the update's time.
- Low against high work RAM, on the Saturn (2026-12-18): a test switch (`LOGIC_HIGH`, kept in a stash with `TRACE_ITEMS`) copies the rooms' infos, the boxes and the creatures' AI slots (15 KB, the low RAM data with the most misses; a debug disc has 17 KB of high RAM spare at the Cistern) to high work RAM, the same block taken either way and one data word apart: 7.04 -> 6.87 ms a tick (Mednafen 5.65 -> 5.42). Low RAM costs the Saturn what Mednafen says it does, so it isn't why the Saturn runs the update 1.24 times as long; all the update's low RAM data moved up would be worth about 0.4 ms a tick by the same rate.
- Fat taken off the update (2026-12-18, exact: the bot's two chains replayed on the host, 1.29 M ticks, Lara, every active item, both seeds and the camera alike tick for tick): `Room::getSector`'s two shifts by 10 inline (`X_ASR`; GCC calls a library routine for an arithmetic shift by 6 to 15 on the SH-2, 272 calls a tick here), `getRoom`'s last sector kept for its caller (`gRoomSector`) where it then asked for that same sector (32 of 128 `getSector` calls a tick), a creature's top read alone where the whole interpolated box was (`getBoundsTop`), the random numbers' shift logical. Mednafen 6% fewer instructions in the update; Saturn, two runs each: 7.00, 7.01 -> 6.75, 6.75 ms a tick (rats 3.24 -> 3.14, crocodiles 1.54 -> 1.38, Lara and the rest as they were). Release code +28 bytes, level arena -16. Tried and dropped: linker relaxation (`-mrelax` for the C++, 355 of 4,088 calls turned short, code -2.7 KB) broke the renderer in Mednafen.
- No floor lookup asked twice in a row (2026-12-22, on top of the trim above): nearly every caller that finds a room takes the sector `getRoom` ended on, and a ceiling asked right after the floor takes the lowest sector the floor found (`getCeilingToo`). Both together against main 2b98ff5, Saturn, the live flooded hall, two runs each of 1,800 frames: 28.84, 28.84 -> 28.97, 28.98 fps; master 33.33, 33.34 -> 32.92, 32.84 ms; slave 28.55, 28.55 -> 28.19, 28.16; late frames 141, 141 -> 124, 123 of 1,800; the slowest frame's master work 43.1, 43.1 -> 42.5, 42.3. 16 bytes of high work RAM, code 96 bytes smaller. Exact on the host in all 15 levels: replays and random play, every tick alike. Merged 2026-12-23 (Alan's yes). The frames still late were traced on the Saturn (HW_TRACE_LATE=1, on branch late-frames): no single cause, both CPUs full, so the hall is left at this for now.

### 430. Sample replays hang on the Saturn at Qualopec as drawing resumes after a long skip
*Kind: test tool · Size: one sample of the 87 left out · Fix: unknown*

- tools/satsample.py's discs (saturn/main.cpp REPLAY_SAMPLES) run the ticks between samples logic-only, nothing drawn. Qualopec's fifth sample (`LEVEL3B`, tick 142056; the skip from 139150 to 141966) stops the Saturn within ten ticks of drawing again, on main (9635d72) and fog alike, the same frame every time (a dark cave, Lara standing). Mednafen plays the same disc to its end. 2026-12-10.
- Not the game: the same level replayed on the Saturn in real time from its carry, nothing skipped (`start LEVEL3B carry` to tick 143200, build `rr_3B`), passes that tick and ends where the host does (room 14, health 960; host 42398, 41470 at tick 143190, the Saturn 42424, 41047 at 143200).
- No stall screen: the watchdog (vblank-in interrupt) never fires, so the master likely stops with interrupts masked, or the vertical blank interrupt stops. The heartbeat row (`SAMPLE_HEARTBEAT=1`) stops at T141970 or soon after.
- Suspect, unchecked: something left mid-way across the skip, e.g. the walk-ahead's DSP run (frame.cpp `frameNextDrop` waits for `dspBusy()`), the room stream's copies, or VDP1's list. The batch went on with that sample left out (`LEVEL3B4.rpl`).
- The Great Pyramid's sample disc (`LEVEL10C`, four samples in its first 3.4 minutes) hung the same way on main, a frozen frame with the giant mutant and a garbled row of HUD text at the top; left out, fog's not run. A frozen picture with no stall screen and the sound going on fits a CPU spinning in an interrupt: system.cpp's vblank-out handler waits on VDP2's line counter (`waitDisplayStart`, `plotStart`), a place to look first.

### 398. Fog can't take bright texels to black: fade them on a pre-darkened colour table
*Kind: look · Size: not measured; a 32-byte colour table a step per texture, a table pick per fogged face · Fix: medium*

- The limit (issue 395, closed as retail's own): VDP1's gouraud adds -16 .. +15 to each 5-bit channel, so fog at its floor takes a texel down 16 of 31 steps. A channel over 16 never reaches black, and bright textures stay plain to see up to the far cut at 20480, then vanish. Retail Saturn does the same; the user saw it at the Colosseum's arena (room 63).
- The user's idea, 2026-12-01: a face whose fog goes past what gouraud can do draws with a copy of its texture's 16-colour table already darkened k steps (each channel clamp(c - k)), and its corners take gouraud for the rest, wanted darkness - k. The tables let fog go on to black: one table at k = 16 covers the whole range in principle, a few between give big faces room.
- Why the joins don't show: VDP1 clamps at 0 after the add, so clamp(clamp(c - k) - m) = clamp(c - k - m). A face on table k with gouraud -m draws the pixels one gouraud of -(k + m) would, had gouraud that range; faces either side of a table change agree along their shared edge, and gouraud still runs straight across each face. The one rule: never brighten on a darkened table (a texel clamped at 0 there would come back wrong), so a face takes k from its lightest corner and its other corners go 0 .. -16 below it. A face whose corners differ by more than 16 steps can't be covered whole: split it, or let its far end clamp.
- What it can ride on: room textures are already 4-bit with 16-colour tables, and the shaded-copies cache (e320c97) already makes darkened table copies for far faces.
- Step 1, under way on branch `fog-rebase`: a test card on the Saturn's own VDP1 with Colosseum grandstand, cave and cave ruin textures and others, fog to the far cut as today beside fog to black by a table change, to judge the look before building it into the game.
- Test card, 2026-12-01 (`make fogcard` on the branch, 0b5cac3; Mednafen): one fixed table at 16 over 32 steps sent dim textures black by mid-strip, a sharp fall. The even fade fixes it: each texture's mean brightness (luma of its texels' 0..31 channels) falls in a straight line to black at the cut, 16 quads a strip, so its darkness at the cut is its own brightest texel channel (14 to 29 across the 16 textures). Keeping the own table as long as gouraud reaches, the darkened table takes over at 14 to 16 steps, late in the fade, one switch a texture; Caves rock (brightest 14) needs none. The look: smooth to black on all 16, the switch unseen; a texture's brightest specks go in the last sixteenth.
- Rooms prototype, 2026-12-01, branch `fog-rebase` (b20bbb0; `NO_REBASE=1` builds today's shading for side by sides, c13d645): each room texture's 32 shades made at level load so its mean brightness is light / base of its own (base 16, Remix 13), reaching black at light 0 (the PlayStation's multiply, on average); a face past gouraud's 16 steps draws on a darkened copy from the shaded-copies cache (keys past -16 marked by bit 31), faces.cpp rebaseDeep. Fog rides along: it is in the vertex shade already. Mednafen, today / prototype / retail PS1 at the same spot. Colosseum arena (room 63 at 42496:-768:38400, looking down the long side): along the right-hand grandstand wall, mean brightness every 6 pixels toward the cut, Original 77 55 44 28 24 23 15 20 15 15 then 0 (a dim plateau and the cut) / 73 50 36 15 3 0 / PS1 63 47 24 7 1 0; Remix 85 72 54 31 19 13 8 13 8 9 then 0 / 80 63 45 23 6 0. `valley-dark` and `cistern-dark`, both Lighting choices: dim walls lift toward the PS1's (valley upper left 7.7 / 28.7 / PS1 26.8, Original); Lost Valley's floor doesn't change (likely its VDP2 plane, unchecked). Not done: the CPU cost, RAM (~13 KB of tables as built), VDP2 planes, static meshes, items, sprites, the ring's fade; no Saturn run. Pictures in the main checkout's `build/fog_pics`.
- On the Saturn, 2026-12-01, Remix, self-tracing discs from b20bbb0+c13d645 (`NO_REBASE=1` for today), one run each, all 29.9 fps; ms a frame, today / prototype. Arena (`arena-fog` on the branch's hwtest.sh, look held from Lara's head down the long side, 45 frames): rooms 16.00 / 17.50, the master's wait for the tick 13.78 / 10.89, VDP1 wait 0 / 1.41. Cistern diagonal (`cistern`, 7 frames): rooms 15.90 / 17.14, wait for the tick 5.13 / 3.90. So about 1.2 to 1.5 ms of slave time a frame, the texture's table found for every room face plus the darkened tables; not yet split between the two.
- Per-texture curves break continuity, 2026-12-01: the same colour in two textures darkens by each texture's own curve, so neighbours differ (the user saw it as squares at the Caves snow edges). Test card `FOGCARD=snow|ps1|seams|groups|palettes` on the branch; a material per colour (snow colours on the snow curve, rock on the rock) leaves steps between faces, as multiply does, since gouraud subtracts one amount from every colour. Whole game, vertex light only (scratchpad seamsurvey.py): of 168,049 edges where room textures change, 23,058 meet with the shared colours 2+ steps apart, 5,244 by 4+; most in the Sanctuary, Midas, Khamoon, Colosseum and Atlantis, fewest in the Mines and Cistern; the worst pairs are pieces of one cliff or wall split over textures, and sandstone blocks beside sand. One curve for every texture has none by construction. `tools/curvetool.py` writes a curves editor (build/fog_pics/curve_tool.html) for the user to fit curves by hand.
- Locked for Caves, 2026-12-02 (user, in Mednafen with Remix, beside retail PS1 and Saturn at the dark corner 14@27238:6656:50674 yaw 0x5A16: "looks perfect"; they will review in more detail later): every Caves room texture, VDP2 plane included, fades by one curve, steps off at light 0 .. 13 = 27 22 17 13 9 6 5 4 4 3 2 1 1 0 (branch 067a5c3: `gLevelCurves` in saturn/render.cpp, `LEVEL_CURVES` in tools/planepack.py, kept the same by hand; `NO_HAND_CURVES=1` builds without). It is the least-squares fit to the PS1's multiply over the level's textures, weighted by faces, smoothed through five points. Every other level keeps the per-texture curves; a level that shows mismatched neighbours in play testing gets a curve of its own. `tools/levelcurves.py` is the editor (Caves' corner drawn live, joints counted); it reads no fog. Cost: snow brighter than the PS1's in dim light (5 steps off at light 6, per-texture 11). Giving only textures 14, 4, 21 and 18 one curve was worse (Caves joints 3+ steps apart: per-texture 136, those four 417, one curve 0). Not done: the Original lighting set (it takes the same curve, scaled to base 16, never looked at), a look at distance fog, a Saturn run, statics and items (still the old shading).
- Next, the user's order, 2026-12-02: (1) the rebased shading on objects, items and Lara, so they too go to full dark. Test spot: the Damocles key room (St. Francis' Folly), very dramatic light, which tests two things at once: the room's corner reaching full black like the PS1's, and Lara standing in that black going black herself (today she glows in shadow, her textures too bright for gouraud's 16 steps). (2) Proper pricing of all of it (rooms, deep tables, objects), then make it as fast as possible.
- Objects, 2026-12-02 (branch 2de3667): meshes and sprites take one curve, `kObjectCurve` (tools/objectcurve.py, the fit over 15 levels' object textures); `NO_OBJECT_REBASE=1` without. Checked in Mednafen on Lara alone, Folly room 24 (24@53760:19200:39424, ambient 8191): her mean 16.5 -> 3.4 red, PS1 1.7. At the Damocles key room's corner (38@15872:19968:43520 yaw 0xA000) the key's lamp lights Lara on the PS1 too (the user agrees, misremembered); the corner itself, full shadow on the PS1, stays the test of the rooms: wall mean PS1 9/6/3 of 255, per-texture curves 29/3/0 (subtracting leaves the red), `REBASE_RGB=1` (the fit judged a channel at a time, off by default, the user's call) 13/0/0. Underwater and the lab not done.
- Saturn price, 2026-12-02, Remix, one run each, all 29.9 fps, ms a frame, today / rooms / rooms + objects: ledge rooms 15.03 / 16.81 / 16.94, draws 11.99 / 12.21 / 13.63; arena rooms 16.08 / 17.15 / 16.45, draws 6.81 / 6.58 / 7.84 (the arena's WAIT vdp1 is 0 / 1.44 / 1.55 and its stages move with it: read it with care). Faces past gouraud a frame (Mednafen, `DEEP_STATS=1`): ledge 69 master + 68 slave, arena 83 + 28; refused a table, drawn too bright: ledge 5.6 -> 2.4 slave, 0.8 -> 0.2 master after trying other steps. Next for speed: the rooms' per-face texture lookup, rebaseDeep in assembly, more or better hashed table slots.
- After f4c9ec4 (other step counts tried when a table is refused), one run each, ledge / arena: rooms 17.44 / 16.65, draws 13.83 / 8.06: no faster.
- The curves' goal, 2026-12-02 (user, from the curve tool's corner of the Damocles room: "the closest match to PS1"): each texture keeps its own curve, but its steps are the ones nearest what the PlayStation draws (multiply, then its 4x4 dither) over the texels, in place of an even fade of the mean brightness, which left the dark too bright and red. Objects and Lara take the same rule in their one curve. Caves keeps its locked curve. Remix only: Original lighting draws as before all this. Folly neighbours 3+ steps apart 133 -> 53. Damocles corner wall, of 255: 29/3/0 -> 3/0/0, PS1 9/6/3. `tools/levelcurves.py ... damocles` is the tool (every step beside the PlayStation's). Owed: the user's look in the game, seams on all 15 levels, the Saturn price (more faces pass 16 steps), Lara's dark room again. The user's plan for the options: Palette original / remix and Lighting original / remix, apart; new lighting on the Saturn palette is the one mix they expect.
- Faces spanning more than gouraud's 16 steps, 2026-12-02 (user, the Damocles block's shading changing as they move): a face gets one colour table, so its dark end clamps at 16 steps past the lightest corner; near faces are drawn split, each quarter with its own table, so the shading changes with position. 1,279 of about 114,000 room faces in the 15 levels, 438 off by 4 or more, by room light alone (most: Caves 273). Trial `SHADE_SPLIT=1` (branch b067e22, off by default) draws such quads split at any distance; the user: "the split works". Left: quarters that still span more than 16 (about 7 faces in the room), triangles, shimmer far off, gaps. Saturn price, one run each, Remix, off / on, all 29.9 fps, ms a frame: Damocles room (38@20992:19968:44544 yaw 0xC400) rooms 8.05 / 9.58, slave idle 18.96 / 17.15, VDP1 draws 19.68 / 22.55; Caves ledge rooms 17.53 / 17.89, slave idle 4.44 / 4.44, VDP1 draws 28.17 / 28.30. How many faces were split in either view wasn't counted.
- The split cheaper far off, 2026-12-02 and 03: trial `SHADE_SPLIT=2` (fog-rebase b2c0214; `=1` is quarters as before): past 3072 a quad goes in two halves, drawn from the whole texture's cached mip levels, where halves shade within a step of quarters (1,012 of 1,241 quads in the 15 levels; 863 as well or better); the rest and nearer ones in quarters. Saturn, Remix, one run each, all 29.9 fps, ms a frame, off / quarters / halves: Damocles rooms 8.02 / 9.61 / 9.07, VDP1 draws (median) 19.7 / 22.6 / 20.5, slave idle 18.97 / 17.15 / 17.65 (45 frames read of 127); Caves room 23 (23@12800:3840:72192 yaw 0xE000) rooms 8.60 / 12.30 / 11.24, VDP1 draws (median) 20.4 / 23.9 / 21.6 (7 frames; the off and halves runs each hold one impossible 80.7 ms span, so their waits and idle are not used). Mednafen commands a frame: Damocles 368 / 423 / 393, room 23 378 / 512 / 449. Both rooms' walls, not a walk through them: shimmer not looked at by the user.
- Faces past 16 steps without a split, 2026-12-03 (the user's question, whether the rebase point had to be where it was: it was only being careful): trial `SHADE_PICK=1` (fog-rebase 6ad34f2, off by default, no SHADE_SPLIT). A table k steps down serves corners k - 15 to k + 16, the gouraud brightening too; k above the lightest corner costs only the channels the table took to 0, lifted there. Each texture's k for each darkest corner is picked at load (rebasePicks: the larger of the two errors the least). Worst corner error, mean over texels and channels, of 255, 1,241 quads in the 15 levels, worst / quads over one Saturn level (8.2): whole, lightest corner's table 24.2 / 161; split in 4, the same 12.3 / 21; whole, picked 10.1 / 21. Splitting in 4 at the middle left 305 of the 1,241 past 16 steps; the Damocles back wall (z 48128, x 16384-17408) is one. Saturn, one run each, 29.9 fps, off / picked, ms a frame: Damocles rooms 8.02 / 8.22, VDP1 draws (median) 19.7 / 19.7; room 23 rooms 8.60 / 8.70, VDP1 draws 20.4 / 20.4. Owed: the user's look, a walk in Caves, load time, meshes (they keep the lightest corner's table; Mednafen counts 14 to 24 faces a frame past 16 at three spots, Lara's share not separated; the user sees nothing wrong on her).
- The shadow jump, 2026-12-03 (user's A/B screenshots, SPLIT_TOGGLE=1 739b587): a split face averages its corners' light and then takes the curve, a whole one averages the steps, so a face with a dark corner brightens as it splits. Caves' shadow faces (a corner at light 4 or under, 3 across), off the PlayStation's, of 255, computed: whole 13.0, split 8.4. The user's pick in tools/levelcurves.html (40da18d): the Caves curve as it is, lights in the PlayStation's own steps (8-bit, not 5), splits that keep the whole face's shading, and corners' lights moved offline so whole faces lie nearest the PlayStation's (Caves 13.0 -> 3.1 in eighths of a level, 4.0 in whole levels; Folly 10.7 -> 1.9 and 2.4). Not built in the game. Shade tables of 256 x 2 bytes would take 12 KB in Caves but up to 78 KB (LEVEL8A, 156 tables), against 41 to 46 KB left in the tightest levels (the 11-29 audit): one byte an entry and only the dark lights in eighths is about 20 KB there, 10 today. RoomVertex.g is a whole byte already. Fog darkens after the corners are moved, so the far rock still goes black sooner than the PlayStation's.
- The user's pick, 2026-12-09 (92ca0b6): every level but the Caves fits each texture's curve to the PlayStation's brightness as the eye sees it (luma 77/150/29, texel by texel with its dither; planepack.rebase_curve = render.cpp rebaseCurve), corners adjusted to the PlayStation (tools/cornerfit.py, in the game since fd969b0), quarters, splits keeping the whole face's shading; the Caves keep their hand curve. Khamoon's dark corridor, frame luma 17.5 -> 22.9 of 255 (PS1 about 24). Per-channel gouraud tint next, after the merge.
- Price, 2026-12-09 (Saturn, Remix, fog 92ca0b6 against main a161f86, one run each, all 29.9 fps; ms a frame, slave rooms / master draws): ledge 14.39 -> 16.49 / 11.93 -> 13.47; Cistern room 99 15.59 -> 16.83 / 6.87 -> 7.31 (the master's chunks 1.64 -> 3.26); Khamoon room 41 13.07 -> 14.48 / 4.55 -> 4.76; Colosseum arena 17.12 -> 17.49 / 6.47 -> 7.33. The texture's shade table looked up once per material (dac196b) took 0.55 / 0.61 ms off the slave at the ledge / Cistern. RAM (ramaudit --ps1): program +5.4 KB code and data, +6.4 KB bss; the level's tables 256 bytes each (128 quarter steps x 2 bytes), +6.5 KB in the Caves (26 tables: its one curve with different picks) to +38.3 KB in Khamoon; the tightest, Tihocan, 54.3 KB left (main 99.3). Distinct curves per level (Python, the luma rule) are nearly the game's table count (Palace 120 / 120), so sharing a table apart from its picks only helps the Caves; curves merged within 1 step of each other: Khamoon 145 -> 34, Tihocan 139 -> 35, most levels 20 to 45 (within 2: 9 to 25), a look call.
- Whole-game soak, 2026-12-09 (Mednafen, dbg_cem full, the bot's chain CHAIN_soak through the Great Pyramid's first minutes; every level at once from its carry, tools/perfsoak.py, main 61755fa; fog 76fff66 against main 61755fa + the recorder). CPU margin (the master's spare with its VDP1 wait added back), worst 1% of frames, main -> fog: about a millisecond less on most levels, 8.5 ms or more everywhere but three: Sanctuary 3.0 -> 3.5, Atlantis 6.5 -> 6.0, and the Colosseum under 0.5 on both, its frames under 2 ms of margin 9.4% -> 10.8% and over two vertical blanks 3.0% -> 7.0%. Its worst stretches (`perfsoak.py where ... --level LEVEL5`) are the bot shooting gorillas 64 and 65 from the arena's east seats (room 79 at 52736 -3584 41472, and room 64 below; route lines `safe 65/64 79 52736 41472`, ticks ~338,000 to 359,000): main 2,549 of 3,361 frames under 2 ms of margin in two minutes, 478 over two vertical blanks; fog 2,361 of 2,853 and 1,493. Not on the Saturn yet. The soak found the Cistern freeze (main 492e708).
- On the Saturn, 2026-12-10 (tools/satsample.py, main 9635d72 against fog 749d19e, Remix): 81 moments a build over 14 levels (six a level, the heaviest, the lightest and two between by the soak; the Great Pyramid's disc hung the Saturn, issue 430), each 240 frames of the bot's run, the same frames in Mednafen (seeds checked). Saturn against Mednafen: the master's own work x1.10 (0.92 to 1.68), the slave's x0.94, VDP1's list x0.78. So Mednafen's soak overstates the frames past two vertical blanks wherever VDP1 is the long side (Vilcabamba's samples 480 there, 1 on the Saturn) and understates them where the master is (the Colosseum's east seats). Fog's cost on the Saturn, master / slave ms a frame over a level's samples: +0.3 to +0.8 / +0.3 to +0.8 on most levels, the Colosseum +2.9 / +1.1 (+6.1 master at the east seats: 168 -> 234 and 113 -> 174 of 240 frames past two blanks); fog is cheaper at Palace Midas (-0.7 master, its slow frames 151 -> 82), the Sanctuary and the Mines. A rule fitted on the samples (Mednafen's master + waits on the slave past 38 ms, or VDP1 x0.8 past 36) reads the whole soak as the Saturn: under 1% of frames past two blanks on every level but the Colosseum, 4.0% -> 8.7%; it gets where frames drop right and their count to about 60%. Trace at the east seats (Saturn, HW_LOG, the same replay): main 21.2 fps, the master's draws (meshes) 26.0 ms a frame of its 47; fog 19.0 fps, draws 31.3. A VDP2 floor there wouldn't touch the master's draws.
- Per-channel tint, 2026-12-10 (the user: "our big apparent brightness art pass", aimed at the PS1's brightness; RAM their worry). Each texture keeps its own curve, and its steps split by channel as it darkens, so a warm texture keeps its colour in shadow where grey steps leave it red (khamoon-hue's split rule: each channel's mean falls by the luma's share; a lean of 0.25, 0.5 or 0.75 toward a blue grey moves blue alone). Preview: Tint in tools/levelcurves.html (2d59d8a), every level's page from `python tools/levelcurves.py <DATA> <PSXDATA> build/curves all`, "Saturn: grey left, tint right" under Show for side by sides. Work on branch `tint` (../trs_tint). **Parked 2026-12-11, the user's verdict** after the five tints and Take off sliders for red, green and blue (each channel's steps scaled, grey too): "There is no happy compromise that gets unlocked when tweaking these values... every pixel (the rule before) with grey curves is still the best look", fixing dark spots in the level's light instead, "not attempting to ask for miracles from additive curves". Why no curve can win: gouraud takes one amount off every texel of a channel, the PS1 multiplies; at the same average pixel value the Saturn keeps the bright texels the PS1 dims (the user's Khamoon corner, of 255: lower wall average 5.0 against the PS1's 6.5, its brightest 5% of pixels 27.2 against 12.5, 2.4 times the screen's light).
- Tint RAM, 2026-12-10 (tools/tintcount.py, cool 0.25, the game's Remix packing; the Caves keep their one hand curve and aren't counted). A shade table is 256 bytes of high work RAM. The game already shares one table between textures whose 128 entries and picks match (render.cpp rebaseInit), so today's tables are about the grey curves (Khamoon 142 curves, 152 tables in the game: the picks keep 10 apart). Split by channel, unmerged; "more than today" = (split - grey) x 256 bytes, before any tables the picks keep apart; high RAM free from tools/ramaudit.py on main:

  | Level | Textures | Grey curves (today) | Split curves | More than today | High RAM free | Split, merged within 1 step | Within 2 steps |
  |---|---|---|---|---|---|---|---|
  | City of Vilcabamba | 158 | 106 | 146 | 10.0 KB | 111.1 KB | 61 | 29 |
  | The Lost Valley | 132 | 105 | 127 | 5.5 KB | 99.9 KB | 71 | 34 |
  | Tomb of Qualopec | 84 | 67 | 80 | 3.2 KB | 103.8 KB | 44 | 21 |
  | St. Francis' Folly | 141 | 106 | 135 | 7.2 KB | 74.3 KB | 68 | 33 |
  | Colosseum | 89 | 80 | 87 | 1.8 KB | 85.1 KB | 51 | 22 |
  | Palace Midas | 135 | 112 | 126 | 3.5 KB | 86.8 KB | 63 | 27 |
  | The Cistern | 139 | 70 | 115 | 11.2 KB | 86.4 KB | 49 | 15 |
  | Tomb of Tihocan | 200 | 129 | 177 | 12.0 KB | 53.3 KB | 84 | 34 |
  | City of Khamoon | 194 | 142 | 173 | 7.8 KB | 99.8 KB | 84 | 32 |
  | Obelisk of Khamoon | 169 | 131 | 154 | 5.8 KB | 91.0 KB | 75 | 28 |
  | Sanctuary of the Scion | 128 | 101 | 118 | 4.2 KB | 102.7 KB | 67 | 26 |
  | Natla's Mines | 130 | 102 | 114 | 3.0 KB | 97.5 KB | 70 | 39 |
  | Atlantis | 121 | 96 | 108 | 3.0 KB | 78.8 KB | 73 | 47 |
  | The Great Pyramid | 112 | 95 | 106 | 2.8 KB | 73.4 KB | 71 | 46 |

  It fits as it is: the most is Tihocan's 12 KB of 53.3 free. The nearer limit is the count: `REBASE_CLASSES` 192 (renderer/faces.h), and a texture past it quietly takes the level's shades. Tihocan's 177, plus the picks' share, comes close. `classOf` is a byte, so the cap can rise to 255 for about 0.9 KB of low work RAM (`gRebasePicks`, 15 bytes a table; Tihocan has 9.2 KB spare). The khamoon-hue prototype also kept a 130-byte step table a table for near pieces: derive it at draw time instead.
- **The first lever when RAM runs short: merge curves within 1 step (a channel, if split).** Grey curves too, by the every-pixel rule (tintcount.py's grey columns, 2026-12-11): Khamoon 151 -> 36, Tihocan 127 -> 23, within 2 steps 12 and 10. For split curves: A texture takes the first kept table, most used first, whose every entry is within a step of its own (tintcount.py's rule). Every level then needs fewer tables than its grey curves today (Tihocan 84 against 129, Khamoon 84 against 142); within 2 steps, fewer again (last column). Not looked at yet: how a 1-step merge looks (put it in the tool's Tint first and let the user judge), and whether the merge should keep apart the textures with the most area.
- Back to every pixel, 2026-12-11 (branch `pixel-curves`, ../trs_pixel, from `tint`; the user's call above): the room textures' curves are fitted over every pixel's channels against the PS1 again (render.cpp rebaseCurve as before 92ca0b6; planepack.rebase_curve counts the channels for rebase_curve_channels; the luma rule kept as rebase_curve_luma for the curve tool). The Caves keep their hand curve. Khamoon read back from the game in Mednafen: 157 tables (152 by luma), 152 of the 156 textured ones equal the packer's entry for entry, 4 off by 6 to 15 entries (the textures whose in-game colours differ from the pack's, as with 92ca0b6). RAM (tools/ramaudit.py --ps1): every level within about 2 KB of main's, Tihocan the tightest at 54.5 KB of high work RAM free. Not merged: the user looks in Mednafen first.
- Dark spots, 2026-12-11 (tools/darkspots.py): the every-pixel rule draws some dim places darker than the PS1 (it takes too much green off warm textures in low light, which also turns them redder: Khamoon's dark corridor, room 3). Their light gets lifted in the level data, by hand. The tool ranks each room's darkest neighbourhood (faces within 1.5 blocks of each other) as the game draws it up close (its curves, its corners after the corner fit) against the PS1's at the same light, as the eye's brightness, of 255; dim faces only (the PS1's light under its base: above it the PS1 multiplies lit texels brighter than gouraud's +15 can, which is a lit place's fault). The game's darkest 20, 2026-12-11: Caves 34 (-14.1), Vilcabamba 53 (-13.0), Obelisk 42 (-12.6), Caves 28 (-12.3), Vilcabamba 42 (-12.1), Sanctuary 4 (-12.0), Obelisk 70 (-11.8), Obelisk 43 (-11.7), Vilcabamba 89 (-11.6), Obelisk 51 (-11.5), Palace Midas 30 (-11.2), Caves 7 (-11.0), Caves 8 (-10.9), Colosseum 72 (-10.9), Khamoon 50 (-10.9), Colosseum 37 (-10.8), Great Pyramid 66 (-10.6), Folly 42 (-10.4), Colosseum 74 (-10.4), Khamoon 40 (-10.4). Each level's curve page (tools/levelcurves.py) has its darkest 10 as buttons; `darkspots.py page` makes darkspots.html beside the pages, a picture of each of the 20 (PS1 left, Saturn right) that opens its page there. Not modelled: faces past gouraud's 16 steps on one table, near splits, fog. Next: the user picks the spots; a light lift per spot as level data the packer applies to the PS1's light.
- Hand-placed lights, 2026-12-11 (tools/lightfix.py, the curve tool's Lights row; branch `pixel-curves` 855620b): the user places a light on a surface and tunes its kind (Lift shadows: by how dark a corner is; Add light: the same everywhere), radius and strength, flipping it on and off with L; Save lights file downloads saturn/lights/<LEVEL>.json, which the packer adds to the Remix set's room corners before the corner fit (Original keeps the retail light). Why lights and not a re-bake: the rooms' own light list (the one that lights Lara) explains only 21 to 46% of the baked corner light in a typical room (Caves, Vilcabamba, Folly, Khamoon, Obelisk; scratchpad bakecheck.py, TR1's falloff), so the bake holds shadows, painting or lights never saved, and fixes go on top of it. Light reaches only face corners, a block apart on floors: wide lights. No lights placed yet.
- Where it landed, 2026-12-12 (main 4b7f2a7 and this merge of `pixel-curves`): the rooms stay on PS1 brightness (the luma rule, render.cpp rebaseCurve and planepack.rebase_curve), the user's call once lights became hand work: err brighter and darken by hand the rooms meant to be very dark, with the curve tool's "Darken its surfaces" (a lights file's "darken"). Every pixel stays only as the tool's comparison (planepack.rebase_curve_pixel). Objects fade by the PS1-matching curve (objectcurve.py --mean: 22 15 13 11 9 8 6 5 4 4 3 2 1 0) with their light in quarter levels. Khamoon's lights (tag khamoon-lights-2): room 55, the panther pit, darkened 0.5; khamoon-lights-1's rooms 2, 3 and 11 belonged to the every-pixel rule and are dropped. Tried and shelved for Lara in near-dark (branch lara-multiply): multiplied colour-table copies, and her own colour-RAM ramps (too few steps, flat).

### 219. Pose: each rotation waits on the multiplier
*Kind: speed · Size: about 4% of the new pose, ~0.05 ms (estimated) · Fix:
small*

- `lab/pose.s` (ROWROT) reads two of each row's four products straight after
  their MULS.W: about 4 wait cycles a row, 12 in a rotation of ~91.
- **Fix:** interleave the rows so the next row's loads and multiplies fill the
  waits. That needs two more registers: park the pending sine offsets on the
  stack once per `.Lrot` call.

### 220. Pose: each node's matrix is built at the stack's top, then copied out
*Kind: speed · Size: the copy-out is 12% of the new pose (measured); about 5%
to win (estimated) · Fix: medium*

- Each drawn node's 48 bytes are copied to its draw's slot, and a node that
  pushes copies 48 bytes onto the stack.
- Worth more on the Saturn: the new pose runs ×1.38 its Mednafen time there
  (1.65 ms), the new light, which writes little, ×1.17.
- **Fix:** at the whole-frame step, write the matrices straight into the mesh
  jobs the feed builds for the DSP (`lab/meshfeed.s`), which removes the copy.
  Failing that, build each node from its parent in its own slot, with a stack
  of pointers.

### 221. Rooms decide turned lines and mip levels every other frame
*Kind: speed · Size: ~0.6 ms (~0.7 on the Saturn), measured · Fix: small*

- Deciding every 4th frame would save that much of the room pass. A quad's
  choice could then be up to 3 frames late (now 1).
- Parked by the owner (2026-10-29) as a saving, to be judged on a moving
  capture.

### 222. Rooms aren't culled before the transform
*Kind: speed · Size: ~0.8 ms net, measured, not built · Fix: large*

- Culling face by face would leave 820 of the ledge's 1,414 room vertices
  needed. Spatial clusters with exact box tests save only 7-19%: TR's faces
  are big next to its portals, so a cluster's box nearly always straddles a
  portal edge.
- A DSP outcode pass plus a face pre-pass nets about 0.8 ms.
- Skipped vertices would take made-up clip flags, and faces would keep the
  game's order (an exact list needs it).
- Modelled whole-room and face culling 2026-11-02 (`tools/occmodel`: 8000 random views a
  level, the game's walk, a depth buffer as the oracle; its walk matches the game's list at
  two real views). Views of 2000+ room vertices, Cistern then all levels, Mednafen ms of
  room work and walk together, both CPUs (about half reaches the frame); VDP1 modelled:
  - Perfect knowledge, rooms: -3.7, -5.1. Faces too: -5.0, -5.8, VDP1 -25%.
  - True portal shapes: +9.7, +3.3 (-0.7, -1.2 before the walk's own cost).
  - Baked big faces in a coarse mask: +5.9, +3.5 (-0.4 before its cost). Dead.
  - Rooms baked by camera sector: -0.7, -1.8, 5-37 KB a level, rare misses (worst 10276 px).
    By heading too, trained hard, the heavy places alone: -0.8 at the Cistern, 63 KB or more.
    A room hidden from one camera isn't hidden half a sector along.
  - Nearest room first, the frame's own big faces as the mask: +1.0, +0.6, VDP1 -8%, nothing
    lost, needs rooms' order reversed.
  - A window under 128 px not entered, filled: -0.87, -0.61, mean 10 and 3 px lost, worst 268.
    Under 256: -1.62, -1.07, mean 112 and 26 px, worst 836. Free, no data. Not tried in game.

### 223. Mesh back faces are found after the transform
*Kind: speed · Size: at most ~1.1 ms, about what the test costs; measured, not
built · Fix: medium*

- 790 of the ledge's 1,339 mesh faces face away, but the front faces still use
  1,117 of its 1,634 mesh vertices.
- A test per face in mesh space costs about what it saves, unless each face's
  normal is stored, which costs RAM.

### 224. Room faces run on the slave alone
*Kind: speed · Size: unmeasured · Fix: medium*

- With stages 2 and 3 together, the rooms' faces stay on the slave: they share
  the room texture cache and the per-texture material records, and keep the
  room list's order.
- Splitting them across both CPUs needs a material record set per CPU and the
  order kept.

### 225. The DSP has the longest lane in stage 2
*Kind: speed · Size: ~1 ms (packing's +31%), measured · Fix: medium*

- The DSP turns the rooms and then the meshes: 2.29 + 0.06 + ~4.7 ms, longer
  than either CPU's work. Meshes packed as the level keeps them cost +31% DSP
  time against the bench's v3 layout, which would have grown RAM.
- On the Saturn (19bcbaf) the CPUs' traffic slows the DSP more than Mednafen
  shows: alone rooms 2.32 + meshes 4.47 ms; with both CPUs at work 2.78 +
  0.07 + 5.45, 8.30 of stage 2's 8.50 (meshes +22%, Mednafen ~+10%). In the
  whole frame the CPUs are the longer lane (~19 ms).
- **Levers:** load the mesh program without the CPU's hand-off; start the DSP
  earlier, overlapping pose or the previous frame's end.

### 230. Textures crunch and shimmer: the crunch lab's favoured look isn't in the game
*Kind: look · Fix: large*

- `tools/crunch` measured each idea's flicker on the ledge. The owner's
  favourite (2026-10-29): ripmaps, the textures' own palette, softened thin
  lines, an exact divide (issue 229) and contrast by room light. Baked relief
  is the most promising texture treatment.
- Ripmaps matter because the mip level is chosen along lines only, so grazing
  faces shimmer.
- None of it is in the game or the new renderer yet.

### 231. Objects have no mip levels
*Kind: speed (VDP1) · Size: 1.5-5% of VDP1 time, measured · Fix: medium*

- Shrunk object faces are 13% of a frame's VDP1 time at one spot and 31% among
  plants, but mips would save only 1.5-5%: most of their cost is per line, on
  small faces. They would also take VRAM from the room texture cache.

### 232. Light: the divider's waits and the square root
*Kind: speed · Size: about 0.1-0.15 ms of the new light's 0.64 (estimated) ·
Fix: small*

- `lab/pose.s` (poseLightAsm) waits on the SH-2's divider for each light, and
  three times for the light's direction: about 15% of its time. phd_sqrt's 16
  bit-pair steps take about another 15%.
- **Fix:** overlap each divide with the next light's arithmetic, and the
  direction's divides with the view's products; a shorter exact square root.

### 233. The draws' meshes run on the master alone
*Kind: speed · Size: the pool's frame is 3.98 ms with the slave idle 2.4 ms
(measured) · Fix: medium*

- In the frame (stages 1-3 together) the master projects every draw's mesh
  and adds its faces; the slave takes rooms and, when the master is the
  heavier, some items' pose. A scene with few rooms and many meshes (the pool:
  1 room) leaves the slave idle.
- **Fix:** let the slave take draws too: mesh jobs claimed from the end, as
  the room chunks are, their faces into its own list of buckets, kept in the
  game's order by the join.

### 234. On the Saturn the slave idles 1.32 ms of the frame
*Kind: speed · Size: up to ~0.7 ms at the ledge on the Saturn (measured
19bcbaf; Mednafen shows 0.19) · Fix: small once found*

- The frame (stages 1-3 together) on the Saturn: master 20.83 ms work + 0.27
  waits, slave 19.35 + 1.32. Mednafen, same build: master 16.11 + 0.35, slave
  16.00 + 0.19.
- Where the slave waits on the hardware isn't known yet: for the DSP's first
  room (the DSP runs slower on the Saturn with both CPUs busy, issue 225) or
  at the end. The frame's plan prices pose, light and the DSP in Mednafen's
  cycles, and the new pose costs ×1.38 on the Saturn.
- **Fix:** find the wait (the frame trace on the Saturn), then price the plan
  from the Saturn's figures.
- Since the frame makes its own draw list (Mednafen, ledge): the slave walks
  the rooms and starts the DSP while the master makes the draw list, the
  meshes' jobs and the plan (1.5 ms together), then waits for the plan:
  slave 16.62 ms work + 1.05 waits, master 17.56 + 0.23. Using that wait
  means giving the slave part of the master's work before the plan: the
  pose claimed item by item (as the rooms' chunks are) instead of planned,
  or the rooms' first chunks taken before the plan.

### 238. The draw list is mostly cold memory
*Kind: speed · Size: ledge 0.96 ms new against the game's 1.29 (measured,
163aca5); maybe 0.3 ms to win (estimated) · Fix: medium*

- `lab/draws.s`'s profile is flat: the sphere tests ~8%, writing the draws
  ~10%, each mesh's vertex count looked up ~4%, the calls' dispatch, the
  pose's items. With the cache emptied before each run (as a frame finds the
  game's items), most of its 27.6k cycles are lines filled.
- **Levers:** a leaner draw (8 bytes: type, mesh, flags, first vertex) where
  the stages after need no more; a byte table of each mesh's vertex count
  instead of its header's; the items' fields read in one pass of lines.
- In the frame (Mednafen, ledge, the master's path before the pose): the
  draw list 29.3k cycles (1.02 ms), the meshes' jobs from it 8.2k (0.29 ms;
  `verticesDrawsSet` reads every draw back from memory to find the meshes),
  the plan 5.3k (0.18 ms), the share and the claims 0.8k. The jobs' pass is
  a lever of its own: `drawsAsm` could write each mesh's job (out, parts,
  transform) as it writes the draw, with the draw's lines still in hand.
- The draw order hints (a0a4c24) cost the draw list ~0.08 ms at the ledge
  (each model's and static's call tests its thing's bit), and a hinted
  mesh's faces are found and held in C after `facesMeshAsm` (~0.15 ms with
  LEVEL1's stamped icicle and planks on screen; render.cpp's own hints cost
  ~0.2 ms there). Both could be asm: the bit test inside the model and
  static handlers, the holding beside `facesmesh.s`.

### 245. Levels load about a second slower than with the old renderer
*Kind: speed · Size: Mednafen, from gNextLevel to the first frame drawn:
LEVEL1 10.8 s (old 10.2), LEVEL2 12.7 (11.8), LEVEL4 13.3 (11.8), LEVEL10B
12.7 (11.3); LEVEL7A 12.3 (12.7) · Fix: small to medium*

- The load reads one file more (the meshes' store, .MSH), copies every
  room's vertices and as many rooms' faces as fit to high work RAM, and
  makes the renderer's tables; the title's first frame comes 2 s later.
  Which of these takes the time is unmeasured, and so is the Saturn's
  (Mednafen's CD timing is not the drive's).
- **Levers:** the meshes' store read with the level file (one seek less),
  the rooms' copies made by DMA.

### 251. Seam slivers show the old frame: the hall of mirrors that's left
*Kind: look · Size: Mednafen, every move on land, frames 1800-2880, holes a list
3.6 px Cistern look, 4.3 Cistern diagonal, 16.7 pool, 56.7 tunnel (worst 492) ·
Fix: medium, parked*

- Parked 2026-11-02: the owner saw no slivers on the Saturn in play, the water
  tunnel included. Holes this size count on Mednafen's magenta, not on the TV.
- What's left after 261c654 and 3a2242a: long wedges 1-4 px wide along seams,
  100+ px long at worst. A vertex lying partway along another face's edge (a
  T-junction; 6-12% of a room's vertices in eight levels checked, 5-20 a room,
  85 at most, about 200 more across portals) lands off that edge's straight
  line, and what's behind the wedge isn't drawn.
- The ripple on rooms across the water surface from the camera moves each
  vertex up to 2 px each way (`kWibble`, as retail), so water scenes show the
  most. Retail has the same cracks, but its clear every frame makes them black;
  ours have shown the old frame since fd12447 dropped the clear.
- Repair: after a room is projected, put each T vertex back on its edge: a list
  per room (vertex, edge's two ends), about 5 KB a level, about 70 cycles a vertex
  by the divider, about 0.5 ms a frame at 200 visible (all estimates). It would
  run after the ripple and close clamped corners' wedges as well. Crude test,
  command lists moved offline, tunnel: holes 74 -> 19 px a list. Water rooms first
  would cost less.
- Not free elsewhere: a full clear is 3.5 ms; VDP1's vblank erase reaches 85-170
  of 224 lines on the Saturn, varying (2d1b9da); erasing in the field before a
  change needs the next list known finished, which heavy frames don't have.
- Unexplained: a 565 px wedge at a wall in the pool spot, wider than the ripple
  alone gives (`disc pool`, list 170: quads 0x80 and 0xC0 of the list).

### 252. Near quads warp, and strips could cut them with no new texture memory
*Kind: look · Size: Cistern look, Mednafen geometry, faces with 1+ px of warp
(about 19 a list, 64 at most): worst point's error median 2.4 px, 1 face in 10
over 14.6, at most 188 · Fix: medium, parked*

- Parked 2026-11-02: with the bugs gone the owner reads the warp as the Saturn norm
  they know. The strips stay here as the owner's idea worked through, unbuilt.
- VDP1 maps a texture bilinearly over the screen quad, so a quad running away
  from the camera has its texels in the wrong place. Splits with projected corners
  fix that but pop when they turn on: 6f5f284 turned on at a depth ratio of 2, far
  past where it could go unseen.
- Turn a split on by the warp itself, the distance between the corners' mean and
  the projected centre: at 2 px the picture moves 2 px when it starts. About 12
  quads a list qualify at that spot, 32 at most.
- VDP1 has no stride: a row of a W wide texture starts W texels after the last.
  So any band of rows of a texture already in the cache is a texture, by address
  alone (16 wide and up), with no copy and no new layout, and the turned copy gives
  the other axis. Columns can't be had from the same bytes as the whole: stored as
  two columns, each 32 x 64 reads on past its quadrants, but no 64 wide command
  could draw it.
- Worst error by way of cutting, same faces (commands a face; median, 90th
  percentile, share under 2 px): whole (1; 2.4, 14.6, 39%), 2x2 (4; 0.6, 4.3, 79%),
  4 strips (4; 0.7, 2.7, 84%), 8 strips (8; 0.7, 2.4, 85%), 4x4 (16; 0.2, 1.1, 99%).
  Strips stop gaining at 4: what's left runs the other way.
- Not built. Strips don't shorten lines, so far-reaching quads keep roomQuadCut.

### 255. The Cistern's long views put the CPUs and VDP1 over budget together
*Kind: speed · Size: Saturn photos below, 20-27 fps · Fix: unknown, not traced*

- Found in play on the Saturn (2026-11-02). Lara's room, position and heading;
  what the bench showed:
  - Room 84, 40578 -5120 49157, 0x139C, guns out: rooms 31, room vertices 2821,
    mesh vertices 1229, commands 1184, meshes 98; VDP1 93, master 123, slave 107,
    24 fps.
  - Room 102, 34112 -3328 55667, 0x3962: rooms 32, 2790, 828, 1059, 53; VDP1 82,
    master 110, slave 93, 27 fps.
  - Room 103, 47729 0 50939, 0xE4BF, looking up: rooms 30, 2547, 1405, 905, 115;
    VDP1 77, master 118, slave 108, 25 fps.
- Holding look changes the load by the view alone. Room 84, 40542 -5120 49808,
  0xFA5E: not looking, rooms 28, 2583, 1169, 1129, 86, VDP1 102, slave 115, 20 fps;
  looking up, rooms 24, 2070, 835, 796, 61, VDP1 71, slave 94, 30 fps. The camera
  drops behind her head and the balconies leave the frame.
- These numbers come from before issue 254's fix: a room was missing from some of
  them, so the full views cost more than this.

### 256. Lighter rats and crocodiles, as the wolf got
*Kind: speed · Size: 4.1 ms a rat, 3.5 ms a crocodile, Mednafen · Fix: the diet, choices the user's*

- The Cistern places 17 land rats (26 joints, 235 vertices), and water crocodiles
  (21 joints, 164 vertices). Atlantis, Palace Midas, Khamoon, Colosseum and Lost
  Valley have many-jointed animals of their own (`tools/diet.py`'s survey).
- Master mesh work at the room 90 spot (`tools/hwtest.sh cistern-steps`, Mednafen, DRAWS +
  DRAW_LIST + POSE + FEED a frame): 21.09 ms; rat hidden 16.95; both crocodiles
  hidden 14.16; all three 9.64.
- Fix: merge and hold joints with `tools/diet.py`, the user choosing the merges in
  `tools/model_view.py`, as for the wolf. The animals stay; only their meshes change, and
  every state pays less, awake or asleep.
- Built (81b84a3), the user's choices: every animal in the viewer joined into one
  shell, one vertex a corner; the rat's limbs, tail and ears as cards. Master mesh work a kind (draws, pose,
  feed, draw list, upload), three standing still in room 32 (`tools/hwtest.sh zoo-rats` and so on), Mednafen,
  less the room without them, ms an animal: rat 3.20 to 2.60, crocodile 2.26 to 2.14, gorilla 2.18 to 2.08.
  VDP1 a list, ms an animal: rat 1.08 to 0.47, crocodile 0.91 to 0.78, gorilla 0.67 to 0.66. Wolves and the bear:
  within 0.3 ms. Awake, three rats, a gorilla and two crocodiles at Lara's feet (`zoo`): 28.05 to 28.95 fps, VDP1
  31.50 to 27.47 ms. What's left of a rat: draws 1.53, feed 0.44, pose 0.40, draw list 0.20: feed, pose and the
  draw list go by joints, and joints are what's left.
- The diet's originals are out of the level. `tools/pack_level.py` kept every mesh whole in the
  PKD beside the renderer's store, though the game's code reads only its collision sphere, and loaded the level's
  object textures as one block, read or not. Now the PKD has the spheres, the store the geometry, and the blob what
  the store's faces read (`TextureTable.drop_unread`). Low work RAM, all meshes: 48-88 KB a level (LEVEL7B 1.0 KB
  free to 87 KB). VDP1 VRAM, for the room texture cache: LEVEL1 12.4 KB, LEVEL7A 9.4 KB, none where nothing was
  unread. Every mesh of every level compared with before, face by face: same bytes read, same spheres. The program
  is byte-identical; frame costs within 0.03 ms (Mednafen, `zoo`, `zoo-wolves`).
- On the Saturn, 2026-11-04, `zoo` and `zoo-wolves` before merging: the user found they look right. No Saturn
  trace yet. Merged with VDP2's planes. Against main before the merge, Mednafen, 30 fps at all of these: `zoo`
  VDP1 27.06 to 24.97 ms, master draws 13.51 to 11.60, slave jobs 7.22 to 5.99; `zoo-wolves` VDP1 25.53 to 25.19,
  draws 9.86 to 9.57; `cistern-steps` draws 5.40 to 4.87, VDP1 17.52 to 17.72; `ledge` and `valley-plants` within
  0.12 ms. The rise at `cistern-steps` is in room 90, not the animals: the same commands and pixels, but four big
  faces there went from a shaded copy of their colour table to real gouraud (+0.15 ms). The copies' cache picks
  its slot by the table's address (`renderer/faces.cpp` `shadedCopy`), and the tables moved.
  Fixed 2026-11-11: the slot came from the table's address / 8, and tables lie 32 bytes apart, so only half
  the slots could ever be picked; by address / 32 those faces are back on copies (Mednafen, `cistern-steps` VDP1
  19.17 to 18.97 ms; faces left on gouraud for want of a slot about 11 to 1 a list there, `ledge` about 23 to 7).
  Saturn 2026-11-11, before and after the fix, 7 frames each at 30 fps: `cistern-steps` VDP1 16.7 to 16.5 ms
  every list, `ledge` 28.0 to 27.9; the CPUs' work the same within 0.15 ms.
  The copies' CPU cost cut 2026-11-12 (e320c97: the far test on the greys, a leaner lookup, the same
  copies). Saturn, 7 frames a run, each run twice: `ledge` room faces 15.2 to 14.4 ms, the master's draws
  12.0 to 11.7, VDP1 27.9 both; `cistern-steps` room faces 10.3 to 10.0, VDP1 16.5 both. The trick's own
  cost against copies off: `ledge` 2.66 to 1.57 ms, `cistern-steps` 0.91 to 0.59; it saves VDP1 2.6 and
  1.0. Tried and dropped the same day: a memo of the frame's copies in front of the cache (0.05 to 0.18 ms
  slower than without, both CPUs; branch `shade-memo`), and far faces without averaging (room faces 0.9
  and 0.45 ms cheaper, VDP1 1.1 and 0.6 dearer; branch `shade-nofar`).
- The raptor and T-rex (branch `shell`), the user's choices: body, neck and tail one shell, legs in their pieces (joined,
  a leg crushes at its bends, and fixed to a bend it loses its feel). Raptor: claws fused and, with the arms, cards.
  T-rex: full arms, hands flat plates fused to the forearms. Arm cards on it saved 0.10 ms of CPU and 0.18 of VDP1 against
  full arms, not worth the code to keep their dark band in place. Standing still, Mednafen, less the room (`zoo-rex`,
  `zoo-raptors`, `zoo-dinos-none`), ms a frame, CPU then VDP1: T-rex 3.49 to 3.12, 5.03 to 4.40; a raptor of three 4.31 to
  3.03, 0.93 to 0.72. Mesh store: LEVEL3A 3.0 KB less, LEVEL3B 2.2 KB. No new code, packer only. On the Saturn (`zoo-dinos`, 2026-11-04) the user found they look right; no Saturn trace yet.

### 257. Creatures that paint nothing cost as much as those that do
*Kind: speed · Size: 6.9 ms at one spot, Mednafen · Fix: open*

- Room 90 spot: both crocodiles of room 0, 12,165 and 16,922 units away, paint no
  pixel (8 paired pictures against hiding them, within 4 degrees of the user's camera).
  Room 0 itself shows 8,380 pixels, so nothing by the room catches them.
- They pass `roomsItemSeen` (`renderer/rooms.cpp`), which already tests a creature against
  each chain of portals its room was seen by: nearer rooms' own walls hide them, not
  portals.
- Ideas: hand stamps that list items as well as rooms (`saturn/debug.cpp`), or fewer
  joints past a distance.

### 258. The draw distance: what's past where anything can be seen
*Kind: speed · Size: see below · Fix: built, the default the user's call on the Saturn*

- A room wholly past the far plane was never drawn: a portal with all four corners past it
  isn't entered (`renderer/rooms.s` .Lcheck). What the far plane leaves is rooms with a corner
  inside it, whose every vertex is then turned.
- Far 16 on the Saturn, room 103 area, poses differing slightly: 25 fps to 30, VDP1 77 to 66,
  master 118 to 101, slave 108 to 85, no change seen in the picture. In Lara's Home, bright, 16
  pops in a little and 18 is mostly fine (the user, 2026-11-02). A cap that suits a dark
  level doesn't suit a bright one.
- The user again, 2026-11-03: Far 16 once the Tiny and Black rules were in showed no real
  improvement, those rules already doing this work. Far stays 20.
- The black test (menu row Black): a room seen by no portal with a corner nearer than where its
  brightest vertex reaches the fog's floor is dropped, with what stands in it, its window
  filled, the walk going on through it (`RoomLevel.black`); a face wholly at the floor is
  filled, not drawn (`CLIP_BLACK`). Creatures in a dropped room go on being simulated.
- It costs a compare a portal, and on a vertex at the floor two instructions. Modelled, views of
  2000+ room vertices, Cistern then all levels: rooms -0.65, -0.82 ms; faces -1.22, -0.92 ms,
  with fills not counted, so read low; lit pixels lost 0.
- Measured, Mednafen, one held view each. Room 103 spot's own camera: one room and a 26-joint
  creature gone, DRAWS 10.07 to 6.53 ms, 73 meshes to 46. Room 90 camera: 3 rooms, windows of
  3 to 256 pixels; the frame there is still over on meshes (256, 257).
- The tiny window test (menu row Tiny, 128 px unless changed): a portal, none of it behind the
  camera, whose window comes to under so many pixels isn't entered; its window filled
  transparent, or under 16 pixels left as it is. Modelled, net ms, Cistern then all levels: 64 px
  -0.55, -0.32; 128 px -0.87, -0.61; 256 px -1.62, -1.07. Mednafen near the stamped camera: rooms 3, 9
  and 10 gone, 2853 room vertices to 2423, 5 pixels of fill left showing at 256 px.
- Menu row Holes paints fills and whatever nothing draws magenta, at about 3.5 ms of VDP1.
- Decided, the user, on the Saturn (2026-11-02): Tiny at 256, "totally fine to see black there", to
  keep an eye on; the room 103 spot 28-30 fps depending on the camera, called done.
- Open: Far 16 against the black test on the Saturn, in Lara's Home and at both spots; the stamps'
  hall of mirrors (the user, turning back to a stamped view): hidden rooms' windows are now
  filled too, to be looked at again.
- 2026-11-05: the faces' half was wrong, shade 31 isn't black on the Saturn, and is gone; the rooms'
  half now spares any room with a face that shows at the floor (301).

### 271. Other levels could have the vblank erase; each must pay for its earlier deadline
*Kind: speed · Size: below · Fix: small per level, the user's call, each read on the Saturn first*

- Lost Valley alone has it (267). `renderLevelInit` chooses by level; rooms flagged instead would have to choose a
  list ahead, so walking into an open room could show old pixels for a frame.
- The rule at the 30 fps line: it gains the black fills F (ms of VDP1), costs the strip 0.59 and the 2.47 ms deadline, so
  lists right at the line gain F - 3.06. Past the line it helps: a list that misses 30 fps by less than F - 0.59
  goes from 20 fps to 2 and 3 fields in turn, 24. The slave gains about 5 us a fill.
- Mednafen (`../trs_clear`, lists read long there), list ms and fps, no clear against the erase: Cistern room 103
  35.49, 20.00 / 35.20, 23.64 (half the lists late); Cistern water 39.70, 20 / 37.60, 20; Cistern room 99
  30.17, 30 / 27.68, 30; Cistern steps 31.14, 30 / 32.37, 30 (every list late, a polygon every list); the ledge
  31.72, 30 / 32.45, 24.24; wolves 28.18 fps / 26.97; Vilcabamba 26.55, 30 / 27.10, 30; the pool 19.72, 30 /
  20.32, 30. F is about 2.3-3.1 at the Cistern, 0.7 at the ledge, 0 at Vilcabamba and the pool.
- Open places on a first scan (`tools/levelgaps.py`): LEVEL5 346 sectors, LEVEL8C 289, LEVEL6 76, LEVEL7B 67.
  The Colosseum and the Sanctuary may need it for their holes, as Lost Valley did.
- Reported 2026-11-30 (playtest): the Colosseum has no sky, a hall of mirrors where it's open. That is this: LEVEL5
  has no vblank erase.
- 2026-12-10, branch `colosseum-arena` (not on main): the arena's floor (y -768, x 37-51 z 34-59, 244 faces) on VDP2
  makes the Colosseum a plane level, so an erase level. Mednafen, `colosseum-arena` looking up while turning: the smears
  in the sky gone. Saturn, `colosseum-arena` standing, self-tracing discs, both 29.9 fps: VDP1 19.18 -> 10.59 ms a list,
  the slave's rooms 15.91 -> 11.33 ms, its idle 2.86 -> 8.16; the master's draws unchanged (8.90 / 9.14). The floor
  looks the same on the Saturn's capture. Not measured: the late-level east seats (issue 431), where the master is
  the limit.
- In a closed room one box round the fills (no erase) has more room at the line unless the box costs 3.06 ms or
  more, near the whole frame: Cistern room 103 with near-black faces skipped, 32.57 ms against a limit of 33.36 with the box, 30.87 against
  30.89 with the erase. So the erase is for open scenes, for their holes.
- Not measured: cracks. Where seams open, closed rooms show the last frame now, nearly the same picture, and
  would show black. Stills of Cistern room 103 and the water differ by about 30 pixels that way.
- If every level had it, the fills' code could go: the walk's, `.Lvoid` in two files, `faceVoid`, about 150 lines.

### 272. A skybox from TRX on VDP2 behind the open scenes
*Kind: look, an addition retail hasn't got · Size: Lost Valley, the Colosseum, the Sanctuary · Fix: medium, waits for the VDP2 work*

- The user's idea, 2026-11-03: TRX (`external_resources/TRX`) has skyboxes; VDP2 could show one behind VDP1's frame, where
  colour 0 is transparent. The VDP2 support is coming along on branch `vdp2-lab` (`docs/vdp2-lab.md`).
- The catch: under the erase (267) a face at the fog's floor draws nothing, so sky would show through far rock that should
  stand black against it. Those faces would need real black (0x8000) above the horizon, at some of what the erase saved.

### 280. The flooded Cistern from above the water holds 22 fps where the dry one holds 30
*Kind: speed · Size: Mednafen, VDP1 +8.7 ms at one view · Fix: to be looked at*

- Room 99 along the hall, the frames page: dry (`tools/hwtest.sh cistern-straight`) 24 rooms, 769 commands, VDP1 24.4 ms,
  CPU 25.7 ms, 30 fps. Flooded (`cistern-flood-above`, branch `vdp2-planes` for now) 24 rooms, 936 commands, VDP1 33.0 ms,
  CPU 25-30 ms, 22-23 fps. Not read on the Saturn.
- What the flood adds is the water's surface: 293 quads at y -3072 and 14 at -3328, one each way, transparent, four frames of
  animated texture. VDP1 walks each one whole for the flecks it holds.
- Under water the same hall is the lightest it gets (`cistern-flood`): 5 to 7 rooms, VDP1 16.7-23.4 ms, CPU 12-14 ms, 30 fps.
- With floors on VDP2 (269), the wet floor gone from under the surface, the same view: VDP1 24.0 ms, 30 fps. See also 253, the flecks.

### 281. Solid boxes: tried on three pillars, none in the game yet, and what's left of the idea
*Kind: speed - Size: Mednafen, VDP1 -4.41 ms at room 103, little elsewhere - Fix: built for faces and portals, objects to come*

- `saturn/occluders.txt` names shapes nothing can be seen through, a box or a flat rectangle with the side it's seen from.
  Each frame each gets a rectangle inside its outline (`rooms.s roomsBoxesAsm`). A portal or a room face wholly in the rectangle
  and past the sides that face the camera is left out; so the rule works for a long wall or a floor, not only a pillar. HW_LOG
  menu row `Boxes`. `python -I tools/occluders.py check LEVEL` tests a level's boxes against its rooms.
- Commented out of `saturn/occluders.txt` at the user's word (589979b): a tool in the belt, the Saturn saw about 3.3 ms of VDP1 saved at room 103.
- Three Cistern pillars, on against off, Mednafen, list ms: room 103 33.83 -> 29.42 (20 -> 30 fps), water 38.62 -> 36.90 (the
  texture cache has room, a strip that was flat colour keeps its texture), room 99 28.50 -> 27.32. Steps, room 2: nothing. The
  CPUs: the slave's faces -0.23 ms at room 99, the finding +0.17 to +0.27 ms wherever a box is in view. Levels with no boxes:
  under 0.1 ms. 8000 random views in tools/occmodel: 0 pixels lost.
- Not done: objects behind a box are still drawn. A box with a corner within 128 of the camera or past the far plane is off.
- Finding more: tools/occmodel `boxsearch` tried 493 boxes of rock and 651 rectangles of faces over 300 heavy Cistern views:
  the best 16 save 0.08 ms of room work and 0.19 ms of VDP1 on average. So a spot tool, placed by hand where a view is heavy; no
  automatic list. The rock between rooms is thin, and what looks solid is mostly sectors of air closed by faces.
- For VDP2 planes (269): a flat rectangle at the plane's height, seen from above, hides what's below it wholly inside its rectangle.
  It can't help a face that pokes out over the rim, which is what the kept faces are for.

### 283. VDP1's faces show through a plane where they lie past it
*Kind: look · Size: Cistern room 103 from the start, a green patch of pool wall on the floor · Fix: rooms under the floor built, Saturn read to come; dips built; things under the floor by hand hints on main (bcd43e9)*

- VDP1 is always in front of VDP2. A floor face used to hide what lay past it; on the plane (269) it can't, so a pit's far wall paints over the near floor when it reaches past the rim on screen.
- The user's plan, 2026-11-04: nearly all of them just want trimming, which solid boxes (281) can do with a flat rectangle at the floor's height. A face flush against a ledge, straddling a view above and below the plane, can't be trimmed that way and wants a mask: a colour 0 polygon in its place in the list, as Sonic World does at its river (docs/vdp2-lab.md). Pinned till solid boxes are better understood.
- A census by `tools/occmodel` `planes` mode: Cistern hall 241 px a view, valley 99, 8% of random views past 400 px. It's been judged by eye only at the spots played so far.
- Two spots from the user, 2026-11-04: `tools/hwtest.sh cistern-stamp` (room 0's far wall over room 105's floor) and `valley-under` (room 38's wall over room 31's ground, seen through a hole 2 sectors by 1).
- Census again, 4000 views, cameras in the plane's rooms, off rooms' edge sectors (`tools/occmodel`, `OCC_PLANE_CLIP`, `OCC_PLANE_RIM`), px painted over a view / views past 400 px / real pixels lost a view: hall today 219 / 301 / 0; four rim planes 2 sectors wide, any overlap 44 / 62 / 64; 4 wide, any overlap 3.3 / 8 / 64 (174 views lose 400+ px of pool wall, worst 5144); 4 wide, wholly inside 57 / 177 / 0; faces trimmed to their room's window 160 / 178 / 0.
- Rooms wholly under the floor kept to the openings at the floor's height the walk went through: a face none of whose outline falls in an opening is left out, others are drawn clipped to a rectangle round what falls in one (VDP1 user clip, one more command for those that need it). Hall 0.1 / 0 / 0, worst 28 px, 2.5 faces clipped and 1.2 left out a view, of 14.9. Valley 77 -> 25 / 259 -> 63 / 2 (4 views past 400 px lost, not looked at). Replayed on both real lists with Mednafen's VDP1 code, the patch and the wall gone, the pool's true strip kept: room 103 27.21 -> 26.92 ms, 9 clipped; valley 25.25 -> 24.78 ms, 3 clipped. Not in the game.
- What's left in the valley is rooms 56 and 51 painting over themselves, a dip 256 deep with no opening to go by. Their worst 10 floor faces back on VDP1 (`tools/floor_paint.py`) take 96% of it for 2.6% of the plane's pixels.
- The dip, `tools/hwtest.sh valley-dip`: 2 sectors, 6 faces, at sectors x 36, z 27-28 across rooms 56 and 51; retail and the floor on polygons show floor to the rock. Kept to its rim like a room under the floor (tried): it clears most of it but VDP1's clip is a rectangle and the rim a diagonal on the frame, so a wedge stays. Built: the plane's tiles round a dip stay in their rooms as quads too, drawn as polygons of colour 0 in a floor face's own place in the draw order, which clears what the dip painted and shows the plane. Picture at the spot the same as the floor on polygons, VDP2's pixels kept. `pack_level.py take_masks` finds them with no hand data: any face wholly at or under the floor in a room with part of its floor on the plane. The Cistern has none.
- Neither way covers meshes or sprites: items, creatures and room sprites under the floor still paint over it. The user's report, 2026-11-04, `cistern-stamp` walked to room 105: the pool's plants (sprite 142 on room 0's bottom, 3 px by 10 at that view) showing through the plane left of Lara. The plan: tag what's wholly under the floor, by its room and its top, and send its commands through the same column check. A thing poking above the floor stays out of it, or the check would cut off the part above: Lara treading water, a crocodile surfacing.
- The user's report, 2026-12-13, the Colosseum in Mednafen with a photo: "spikes are drawing through the plane here if you look down", a tiny white spike painted over the floor. Lara in room 66 at 49197, -768, 54697, heading dc16; the camera above her at 49920, -2510, 54101, pitch e656 (looking down). `tools/hwtest.sh colosseum-spikes` starts there; Y + UP looks down. The pit under the rim, room 27 (top at the floor's -768, bottom 2816), has four spikes on its bottom (items 28-31). The rims (`rims 2`) cover what lies under the floor 2 sectors round the opening; looking down this steeply the spikes land past them.
- First try (0bc51b0, branch `under-floor`): every thing whose top lay under the floor kept to the openings command by command, as the rooms' faces. It fixed the spike, but cost the master on every frame such things showed, leak or none: Saturn at the spike spot 11.27 -> 11.83 ms (54 commands, about 13 us each); Mednafen counted 40-65 such commands a frame at the Cistern rim.
- Built instead, the user's idea (2026-12-14: a hand hint, as the draw order hints; the plane levels are bespoke): `saturn/depth_hints.txt` names a thing `under` (`LVL_TR1_5 * item 28 under`). `tools/depth_hints.py` finds, from the level as it starts, the ways into the rooms wholly under the floor joined to its room (the portals from them to a room that isn't); render.cpp `underThing` projects the item's box from the camera onto each way's plane, and where it misses them all the floor hides it, so it isn't drawn at all: no pose, no projection, no faces. Anywhere else it is drawn whole; a part past the rim is left to the rims (`rims 2`), and keeping those parts to the openings changed no pixel at this spot (Mednafen, every second frame through both looks). The four spikes, items 28-31, are hinted.
- Mednafen: at `colosseum-spikes`, looking down slowly, the spike by Lara's feet gone in every frame main shows it, nothing else changed; that spot, `colosseum-arena` and `colosseum-pits` played looking about: one frame differs from main in 570, main's spikes by Lara's feet. Saturn, master work, 7 frames each, look + UP held (HW_LOOK=IK_UP) then frozen: 15 ticks (the user's view, two spikes hidden) 11.27 -> 10.63 ms; 40 ticks (looking straight into the pit, all four seen) 11.13 -> 11.32 ms, the judging of four items. Shipping build +1,064 bytes code, +102 rodata, +48 data and bss: the level arena 1,184 bytes smaller.
- Not covered: a thing not hinted, a thing in a dip, a thing poking above the floor, a hinted item that walks into another room (judged in the room it starts in), rooms a flip map changes (the ways are the level's as it starts), and the ceiling.
- The Cistern's plants, seen again by the user 2026-12-24 (room 105, 48449, 0, 54547): never fixed till then, the hint took items only. On main (2026-12-24, Alan's OK): `sprites R under` in `saturn/depth_hints.txt` hints a room's sprites, each judged by its own box as the items are; room 0, its flip 134 and room 51 are hinted. Mednafen: the specks gone at the user's spot, 578 other views with the hint off and on, no plant wrongly hidden. Slowed Mednafen, the user's spot, release layout: master work 16.69 -> 16.59 ms, slave 13.82 -> 13.77. Not run on the Saturn.
- The Cistern's crocodiles, 2026-12-24 (the user: never seen through the floor in play). Asleep they never show. Awake, a shadow could lie on the floor, 6 to 70 px: `roomsItemSeen` passed a model and its shadow as one, so a crocodile whose nose might show in the pool's opening brought its shadow, metres off. On main (2026-12-24, Alan's OK): `roomsModelSeen` asks for the shadow by itself (any creature's in another room; kept where the floor may be in a room below its own). Mednafen, cameras from play with crocodile places from play: shadow on the floor in 8 of 160 views, 0 after; the crocodile in the opening the same. Slowed Mednafen, release layout, master work: ledge 24.57 -> 24.69 ms, `cistern-look` 26.72 -> 26.73. Not run on the Saturn.
- Left: a crocodile near the surface by the rim, its box partly in the opening, is drawn whole, so 60 to 100 px of its body can lie over the floor: 3 of those 160 views. A closer box round it, tilted with it, was tried and left all 3.
- Both merged, on main with 475's fix: 1,104 bytes of program; the user's spot clear, no shadow on the floor in 198 replayed views, no plant wrongly hidden in 154 (at most 1 px). Slowed Mednafen, main before -> after, master work: ledge 24.59 -> 24.69 ms, `cistern-look` 26.75 -> 26.92, 30 fps in both. Not run on the Saturn.
- Built on that rule with a table of the frame's columns in place of a rectangle cut per face (docs/vdp2-production.md, `Under floor` in the menu): hall 0.7 / 0 / 0, worst 260 px. Master 0.5 ms at room 103, 1.2 ms with the pool in front of Lara, in C.

### 284. On a plane level the trace holds about 8 frames
*Kind: test discs alone · Size: 8 frames against 120 · Fix: small, if it gets in the way*

- CPU writes to bank B would disturb the plane, so the trace goes to the bitmap's last 32 lines, 32 KB (`saturn/os.cpp`), and the profile's blocks take a third of that. Without them about 15 frames.

### 292. City of Khamoon, room 14: VDP1 63 ms, two near pieces 20 ms of it
*Kind: speed - Size: Saturn 15.0 fps at the spot, CPUs fine (master 23.2 ms of work), the master waiting 37 ms on VDP1 - Fix: to be looked at*

- `HW_TRACE_AT=600 AT_LEVEL=LEVEL8A AT_ID=LVL_TR1_8A AT_START=14@27947:-5340:36945 AT_YAW=0x466D sh tools/hwtest.sh at`, a view tools/occmodel's `heaviest` found; Lara drops to Y -512 there and the camera sits against sloped rock, so play may seldom hold it. Lara herself isn't in the picture.
- `tools/stepwise.py`, Mednafen: 63.7 ms, 773 commands, most pixels written 3 to 6 times. Two tiles of a room 12 face near the camera, 16 x 16 texels, take 10.83 and 9.41 ms: 524 lines, 93,884 pixels walked for 11,368 written, corners held at -128 (retail's rule, 263), a long fan across the frame. The next costliest command takes 1.5 ms.
- Splitting a held tile once more in 3D would drop most of that walk and the warp with it, but a tile's rows are its own width apart in the cache, so 8 x 8 pieces want their own copy of the texture. Not built; not retail's way, the user's call. It wouldn't reach 30 fps here alone (43 ms).

- Next to it on the same table: Natla's Mines room 67 (`at`, 67@52645:-10926:98834, 0xAF46), Saturn 19.9 fps, VDP1 35.0 ms, CPUs fine, 2 ms over the line. `tools/stepwise.py`: no single piece; room 67, room 80 and room 68's commands leave no pixel, 10.7 ms of Mednafen's 45.7. A place for solid boxes (281) if play stands there.

### 293. Cistern, room 91, on the ledge over the pool: both CPUs over, 25 fps
*Kind: speed - Size: Saturn 25 fps, master 39-42 ms, slave 36 ms, VDP1 23 ms - Fix: to be looked at*

- Reported in play on the Saturn, 2026-11-05, on the build with the night's CPU work. The scene page's numbers, overlay on: room 91, Lara 40380, -5632, 65974, heading 8371; camera in room 91, 40108, -6780, 66300, pitch eb68, heading 6c6e. 30 rooms, 2,356 room vertices, 167 meshes with 1,709 vertices, 1,099 commands. vdp1 68-70, cpu 118-125, slave 108 (percent of a 30 fps frame), list 23.27 ms, er 112, late 14, tl 0.
- `AT_LEVEL=LEVEL7A AT_ID=LVL_TR1_7A AT_START=91@40380:-5632:65974 AT_YAW=0x8371 tools/hwtest.sh at` starts Lara there; the camera's look wants finding by hand. `cistern-mirror` is the same room, 40465, -5632, 65637.
- VDP1 has room, so it's the CPUs: to be read as the other spots were (`tools/hwtrace.py`, `tools/frameprof.py`). 167 meshes is the most at any spot read so far.

### 295. Water in Lost Valley and Qualopec's tomb stays polygons, not shimmers
*Kind: look, speed - Size: 309 faces in Lost Valley, 107 in Qualopec - Fix: small to try, the user's call*

- Asked by the user in play, 2026-11-05. `pack_level.take_water` goes by the texture and the shape, not by whether it's water: an animated texture at least 80% empty (`SPARSE_EMPTY`), on a flat face exactly one sector square. Every level with this kind of water passes (86-96% empty) but these two: their texture, 25..28 in LEVEL3A and 24..27 in LEVEL3B, is 55-68% empty.
- Their rushing water is another texture, solid and mostly sloped (LEVEL3A 18..21 and 41..44), and should stay polygons.
- To try: let 55-68% through for these levels. The art clipped from a fuller texture would be bigger pieces, to be judged by eye.

### 296. Shimmers shrink when Lara comes up for air
*Kind: look - Size: seen in play, 2026-11-05 - Fix: to be looked at*

- The user: coming up from below, the water's shimmers shrink in size, which doesn't look good. Diving into the water doesn't do it. `tools/hwtest.sh pool` with `tools/traces/pool_up.txt` and `pool_dive.txt` are the two moves.
- Not reproduced at Vilcabamba's pool (`tools/hwtest.sh pool`, Lara swum up through the surface, Mednafen, the list read every 6 frames across the crossing): every shimmer is the same 8 x 1 or 8 x 2 sprite on both sides, no lines. Art is drawn 1:1 and doesn't scale; only past about 3,360 units from the camera do shimmers become lines, whose length falls with distance. So a pool that small can't show it. To ask the user where they saw it; a view opening onto far water on surfacing is the first thing to try.
- The user's reading, 2026-11-05: an illusion. Shimmers were tuned for Lara at a pool's edge. With the water plane close to the camera, as when she swims or surfaces, they stay at their largest size while the water around them grows in perspective, and near water doesn't gain density either, so they read as smaller and sparser. Not more density; perhaps scale the sprites up near the camera.
- To read: `shimmersBorn` and `facesShimmersFrame` in renderer/faces.cpp, renderer/shimmers.s, the sheets seen from below (`up`) and what `(height < 0) != (up != 0)` and `s.owed = absOf(height) * owed` do as the camera crosses the surface.

### 298. Walls stand on portals, so the walk looks through more than is open
*Kind: speed - Size: 1.5-7% of portal area by level once see-through faces are left out (the 5-31% below counted water surfaces as walls); modelled, a general pass loses - Fix: a hand cut at a single portal at most*

- Found at Natla's Mines, room 68's portal to 67: 6144 wide, but three of its six sectors are the right house's front wall, faces of room 68 standing right on the portal's plane. The walk takes the whole slot as open, so all of room 67 behind the wall is in the frame's list: 3.56 ms at the alley in Mednafen, leaving 1% of its pixels.
- `tools/portalwalls.py [LEVEL ...]` counts it: of each portal, what faces flat on its plane and seen from the side it's looked through cover. Some are 100% covered, so never seen through from that side. Every level has such portals: LEVEL1 6.8%, 2 13.6%, 3A 6.3%, 3B 12.9%, 4 9.4%, 5 5.6%, 6 16.1%, 7A 17.0%, 7B 31.3%, 8A 10.1%, 8B 12.7%, 8C 15.1%, 10A 11.5%, 10B 17.4%, 10C 4.5%.
- The fix would be in `tools/pack_level.py`: shrink a portal to what's open, or split it into its open parts, or drop it from that side. It costs nothing at run time, works in every state of the level and cuts both the walk and VDP1. To mind: doors. A door's hole isn't covered by a face, so it stays open; a face that moves (a flip map's alternate room) must be tested in each state.
- Corrected 2026-11-14 (`tools/occmodel/export_portals.py`, occmodel `portals` mode): `portalwalls.py` took see-through faces for walls, and most of them are water surfaces lying on horizontal portals. Solid faces alone cover 1.5-7% of portal area: Tihocan 4.6% where it read 31.3%, Natla's Mines 3.2% where it read 11.5%. A cell is closed here only if its middle and four corners are under a solid face.
- Priced in the model, 8,000 random views a level: one rectangle round what's open leaves 98-100% of the area (the Natla alley's portal 68 to 67 not cut at all), so it saves next to nothing. Exact rectangles leave 93-98% but multiply the portals the walk checks: heavy Cistern views 231 to 555 checks, room work and walk 24.3 to 31.0 ms (Mednafen cycles, modelled), for 12 fewer room vertices and VDP1 17.56 to 17.50 ms. Not worth a pass over the levels; a hand split at one portal where a view needs it is the most this is worth.

### 299. A door seen from behind its slab flickers against its frame
*Kind: look - Size: a band along the door's near edge in motion - Fix: not now, the user's word: there are many of this class in the game*

- Natla's Mines, the east end of the alley: door 64 (DOOR_2, room 66, rotation 4000), seen from room 68. Lara 53710, -10003, 93106, heading 0b0c; camera 53312, -10577, 91621, pitch feb4, heading 0aa7. Reported by the user 2026-11-05, with a photo, on the disc with `FLUSH_DOORS`.
- Not tested, by the geometry: this door faces away from the alley. `FLUSH_DOORS` keeps the half of the slab on the door's front side, so from the alley its back is flush with the wall and its edge lies behind the wall's plane. When the depth sort draws that edge after the wall, it shows on top. The two doors along the alley face it, so they don't. A door seen from both sides can't have its edge clear of the wall from both sides unless it has no thickness at all.
- Measured 2026-12-01 with `tools/depthstudy.py` (a study disc of branch `mesh-keys` at Lara's spot above, the game's own camera, 3 frames): the door's edge over the wall is 26 to 530 wrong pixels a frame, the same in the old order, the branch's and retail's (issue 389). The finer order doesn't touch it: the edge's mean depth is nearer than the wall face's farthest corner by far more than a bucket. Not looked at in retail itself.

### 307. The render lab doesn't build
*Kind: tooling - Size: every lab scene - Fix: small, the lab's mirror of room projection to catch up*

- Found 2026-11-09 running the lab gauntlet (`tools/labcheck.py`) on main 4e60502: `lab/labvertices.inc` still reads and sets
  `RoomProject.black`, which 153b7d9 (2026-11-05, the black test's face half out) took out of the renderer, so `make lab` stops
  at `renderer/vertices.cpp` for all eight scenes. So 153b7d9 and everything since has no lab check, today's room-face work
  (02e919d, 8fd3df1) included; that was checked in Mednafen instead, the list's room commands kind by kind against the
  trial discs measured on the Saturn.
- 2026-12-09: main's `make lab` stops at `MeshProject.divTable`, which 5cee16b (2026-11-18, issue 196) took out. The DSP
  projection (branch `dsp-rooms`, merged in efc4cda and reverted the same day) adds more to catch up whenever it comes back.
  There, room vertices come from the DSP as `RoomProjected`
  (pixels, z with shade, view x y) instead of `RoomRotated`, so three checks need rewriting:
  - `verticesRoomsDspCheck`, against a C model of roomrot.dsp (`renderer/test_roomrot.py`'s);
  - `roomProjectModel` and `verticesRoomsSeldomCheck`, for the new input: the DSP's pixels used as they are, odd vertices
    worked out from x y z (by the room's bases, or from its data).
  The DSP's pixels are also up to a pixel from the captured game's, by design; meshes have been since 8e4a3b5. So the lab's
  exact checks against its captures need a rule: either the lab projects as the captured game did (the DSP's pixels unused,
  as it already keeps the old near divide and no far table), or the checks allow a pixel.
- The lab has no near split (its runs have no `facesRoomNear`), so B's Fast within 4096 isn't something it can see either way.

### 309. After loading a save, faces are missing until Lara walks near them (reported in play)
*Kind: look - Size: "a bunch of polygons" missing after a load, back as Lara comes close - Fix: root cause not found yet*

- Reported by the user 2026-11-10, played on the Saturn from the Engineering Sample 1 discs (branch `sample`, 99093de), with
  the Saturn's sound and with the PlayStation's: save, load that save, and a number of faces are gone; each comes back when
  Lara walks close to it again. Which level and spot weren't noted.
- Not reproduced yet. First step: in Mednafen, save and load at one spot and compare the frame's command list before and after
  the load, kind by kind, to find which faces are left out and what brings them back.
- The sample has A's near split (8d7a9e5), where main has B, so main wants checking too once it's reproduced.

### 310. The Cistern, near the spout: a trouble spot (reported in play)
*Kind: not noted (the user's "trouble spots" so far have been frame rate) - Size: not measured - Fix: to be looked at*

- Reported by the user 2026-11-10, played on the Saturn from the Engineering Sample 1 discs, in their words "near the spout of
  the cistern". No coordinates.
- To find it: the user walks there in Mednafen from the level start and saves a state, then `tools/hwtest.sh at` with that
  room and position, and the scene page's numbers on the Saturn as for 293.

### 311. Draw order by sector column: room faces in an exact order, objects placed in it
*Kind: look - Size: modelled, wrong pixels a view down 61% over all levels, room against room gone - Fix: large; a trial on branch `column-order` priced in Mednafen, about +0.6 to +1.1 ms a list over both CPUs*

- The idea is Paul Douglas's (Tomb Raider's co-creator), 2026-11-14: the level partitions trivially into hulls that can be sorted almost perfectly; objects need inserting and clipping into that order.
- In TR1's data the hulls are the sector columns. All 113,864 room faces of the 15 levels have their x and z corners on the 1024 grid and fit one sector column; no wall is diagonal; every floor and ceiling is one plane (TR1's slopes are planes; floors split in two came with TR3). So each room's column is a box with straight sides, and its faces never overlap one another on the screen.
- The order: columns farthest first, by how many sectors away they are across plus along from the camera's column; columns of rooms stacked above or below by their height from the camera. A line of sight crosses columns with both counts never shrinking, so a column can only be hidden by one nearer in that count. An object's face goes after its own column's room faces; objects' faces among themselves by mean depth, as now.
- Modelled (occmodel `sort` mode with `tools/occmodel/export_objects.py`: statics, and items in their start pose; 3,000 random views a level; a depth buffer as the truth; full resolution; a pixel wrong where the face painted last lies 0.2% or more behind the nearest). Wrong pixels a view, mean of the 15 levels: today 98.0; each object face in its own column 47.5; statics' faces also cut at the sector lines when packed 38.5; items' faces cut too (each frame) 32.7. Views with 100 or more wrong pixels: today 6.3-14.7% by level, statics cut 1.4-8.2%.
- By kind, statics cut: room against room 14.6 to 0 (a pixel or two left at 7A, 8A, 8C, where two rooms share a column's air); objects showing through room faces 53.8 to 14.1; an object's own faces 20.8 either way, now half of what's left (painter's order inside one object, as today).
- LEVEL1, cameras round the bridge planks (room 13, sectors 23-26 by 52-56): 95.3 to 38.2. Round the icicle: 59.7 to 7.4, views with 100+ wrong pixels 14.3% to 0.1%. (Today here is without the three hand stamps of `saturn/depth_hints.txt`, which the column order makes unnecessary in the model.)
- A mesh's centre for all its faces does worse than today: big statics (the Caves' vine tube, the bridge ropes) span many columns.
- What it lacks: an object's own faces and objects pushed into their own column's floor or wall stay as today; rooms sharing air in one column (0-15 pairs a level by a scan of the sectors' heights; 15 at LEVEL8C, 7 at Tihocan, rooms 26 and 27 at LEVEL1) need the walk's order; the model has no sprites, see-through faces, near-split pieces or Lara in motion, and random cameras, not the game's.
- Not priced in the game. Room faces: the column's key would take the place of the farthest-corner test (`facesroom.s` BUCKET: 4 depth reads, 3 compares); the column from a packed byte a face, or from corner A's room vertex (its x and z bytes are 256-unit steps, so column = byte >> 2), with walls facing away from their column one less. Meshes: one column when a mesh's box sits in one, else each face. Cutting statics adds faces: at most +45% of static faces at LEVEL1, +60% 3A, +113% 8C, +116% 10B, 0-38% elsewhere; about 11 more faces in a view of 124 at LEVEL1. Buckets: 41 column distances (the far plane is 20 sectors) with depth steps for objects inside each.
- Priced 2026-11-14, a trial on branch `column-order` (worktree ../trs_column, f749e7b, built with `COLUMN_ORDER=1`, off by default): room faces keyed from corners A and C's columns in `facesroom.s` BUCKET (per-run tables for faces whose front is to -x or -z, the face's bucket handed to C and to near pieces); meshes by their draw's column with depth steps inside it (`facesmesh.s` DEPTH, the column found in C from the draw's matrix); sprites by a rank from their depth; hints off. `tools/frameprof.py`, 4 lists each, ms a list of the functions touched, master / slave: ledge +0.40 / +0.34, cistern -0.18 / +0.76 (the join moved to the slave), valley-ledge +0.43 / +0.67, cistern-water +0.24 / +0.46. Of that: room faces +0.33 to +0.59 (13 more instructions a face), mesh faces +0.21 to +0.32 (10 more), the draw's column in C +0.19 to +0.41, room setup +0.07 to +0.15; the join 0.3 to 0.4 cheaper over both CPUs (fewer buckets in use). The same commands drawn at every spot.
- Pictures at ledge, cistern, valley-ledge, cistern-water, caves-planks and cistern-warp match today's but for which face wins a shared edge; at cistern-warp the wall no longer covers the floor at the lower left.
- Not in the trial: statics cut at the sector lines; sprites' and shimmers' own columns; height per column rather than per room; wall triangles facing -x or -z (a column off); Lara's own faces near the camera sorted in steps of 40 to 60 units (16 today). Not run on the Saturn.
- Scored on the game's own frames, 2026-12-02 (`tools/depthcolumn.py` on the 100% run's 9,595 captured frames of issue 389, main 2f538ab; the camera's tilt, turn and place in its column found from the room corners on the grid, walls as the witness for the sector lines; 195 frames with too few room corners left out). Wrong pixels over the 9,400: drawn 1,325,010; each object face whole in its column 667,176; object faces cut at the column lines (pixel by pixel) 547,240 (-59%). By kind, drawn / cut: room over room 390,220 / 105,804; object over room 563,892 / 70,097; room over object 28,637 / 73,145; an object's own faces 262,023 / 234,146; object over object 80,238 / 64,048. Frames with 100+ wrong: 2,220 / 1,082. On the 8,968 frames whose sector lines were found clearly: 1,257,958 / 413,560 (-67%); on the other 432 the tool's order is worse than drawn (67,052 / 133,680), and in the four cutscenes too (camera fit not checked there): the tool's limits, not shown to be the order's. New in the cut order: room 40 over room 40 at Atlantis (1,198 to 12,607), room 56 at the Lost Valley (490 to 7,245), room 22 over static 41 at the Sanctuary unchanged (9,496 / 9,632). Objects under a floor of their own column (stacked rooms) had to go before that room's faces: the game would take it from the item's room.
- The gaps closed in the tool, 2026-12-02 (`tools/depthboxes.py`, on 32 scenes captured again with the camera by `depthsoak.py frames`: the top 20 of issue 389's hunt and the 12 frames the first column order made worst; `build/depthstudy/game3/scenes`, pictures in `build/depthstudy/game3/boxes`). The unit is a box, one room's part of a column; boxes stacked in a column the farthest in height first; an object face on a column line goes to the camera's side as a wall of that column, before the objects standing in it; object faces cut at column lines and box heights; a piece inside no box, or past the plane of a floor or ceiling face of its box (a block sunk in a slope, a mutant through a ceiling), before that box's room faces. Wrong pixels over the 32 frames: drawn 100,525; the box order with object faces whole 19,820; cut (pixel by pixel) 7,979, of which 7,551 are one object's own faces (the Midas bush 4,790, Lara against the camera 1,813, the Sanctuary plank 615, an egg 333). Whole faces fail on the big grid objects: Vilcabamba's trapdoor, the Folly block, Tihocan's slam gate, the lava, an Atlantis slam door. The camera a capture holds is a frame off its list (exact when the camera rests): the tool fits tilt and turn to the room corners from there, walls settling the sector lines. Not in the game yet.

### 313. A sprite effect costs about 2,000 master cycles a frame
*Kind: speed - Size: about 0.07 ms master and 0.04 ms slave a splash, Saturn - Fix: not looked into*

- Measured 2026-11-18 with issue 118's spray (Saturn, Lost Valley room 56, 7 frames each, waterfall 50 off and on, about 11 splashes alive): master draw list +0.43 ms, draws +0.15, objects +0.13, item +0.13; slave update +0.40. Nothing in VDP1's share or the flush grew.
- The spray has no path of its own: each splash is an `ITEM_SPLASH` `SpriteEffect` drawn by `ItemObj::draw` -> `drawSprite` -> `renderSprite`, the path every ricochet, blood spurt, bubble, smoke puff, twinkle and water-entry splash takes. A cheaper path pays for all of them.
- Not traced. One difference worth checking: retail keeps these in its own effects list (TR1X `Effect_Create`), while OpenLara makes each a full item (room links, a virtual update, the item lists the draw walks).

### 342. The Colosseum's busy views hold more mesh vertices than the master's budget
*Kind: speed and memory - Size: 2,944 vertices wanted of 2,816 (Mednafen, the Colosseum's room 72, the bot's whole run at tick 298,389) - Fix: a performance pass, later (the user, 2026-11-27)*

- Found 2026-11-27 by the bot's whole run played on a replay build in Mednafen: the game froze in the Colosseum, the watchdog's screen up, the master in `meshProjectAsm` with a count of 0x20000200.
- Each mesh draw's vertices go one after another in `gMeshOut` (`vertices.cpp`, `MASTER_VERTICES + 3 * MAX_DRAWS`, 2,816). The draw list caps the draws at 256 but not their vertices: that view's 218 mesh draws wanted 2,944, ran on over `gJobOfDraw`, and a job index read from the vertices there sent the projection to an empty job.
- The crash is fixed (git log: "A mesh draw that would overrun gMeshOut is left out of the frame"): a draw whose vertices don't fit in what's left is left out of that frame (its meshes not drawn there). Open: the Colosseum's views brought within the budget (fewer or lighter meshes there), or the budget raised, which costs high work RAM.

### 379. St Francis' Folly: the frame rate drops looking down from a ledge in the gorillas' room
*Kind: speed · Size: not measured · Fix: unknown*

- Reported in play, 2026-11-29: in the room where the gorillas ambush Lara (their items 67, 68, 69 are in room 36), climbing a ledge and looking down drops the frame rate, where the user doesn't think the view should cost that much.
- Not reproduced yet. Next: a save state at the view from the user, then the trace (`tools/trace.py capture`) to see which of VDP1, master or slave is over, and an `hwtest.sh` spot for it.

### 399. Room streaming: what is left after the first version
*Kind: memory, speed · Size: a 48 KB block replaces 60-150 KB of rooms in high work RAM · Fix: small each*

- **What it is (branch `stream`, 2026-12-04):** a room's vertices and faces are copied from the level
  file in low work RAM to a 48 KB block in high work RAM when the walk first lists the room
  (`renderer/roomstream.cpp streamStep`, between the walk's two stages), 4 KB a walk, and kept 30 walks
  after the walk stops listing it. Listed rooms are held nearest the camera first; one that does not fit,
  or is not copied yet, is not drawn that walk (a black fill in its window). `make STREAM=bytes,step,keep`
  sets the three for a test build.
- **Whole game, the bot's replay in Mednafen (1,130,339 ticks, every tick as the logic build):** most
  held 46.6 KB (City of Khamoon), then Colosseum 42.6, Palace Midas 40.4, Obelisk 40.3, Lost Valley
  40.1; no walk left a room out for the limit; walks with a room waiting for its copy at most 0.9% of a
  level (Khamoon, 601); 72 times a room fitted no gap though the space was there (all Khamoon), an
  out-of-view room thrown out early for it.
- **Saturn 2026-12-04:** the bot's Khamoon replay (11,470 ticks) took 22,949 vertical blanks on main and
  on the branch, 11 frames of 3 on both, the same game at its end. Standing traces, all 29.9 fps: the
  slave's walk 0.60 -> 0.71 ms at the Caves ledge, 4.30 -> 4.93 ms at the Cistern diagonal (room 99),
  where the slave has 0.3-0.4 ms idle.
- **Open, the walk's own cost:** the 0.6 ms at the Cistern is `streamStep` sorting the listed rooms every
  walk; nothing is copied standing still. A walk whose list is the last walk's could skip it.
- **Open, the list asks for more than is seen:** a room is listed by its window's rectangle; the model
  (`tools/roomstream.py`) lists 27 rooms in a closed Khamoon corridor. Which listed rooms put pixels on
  screen is not measured.
- **What a waiting room leaves on screen, 2026-12-22:** City of Khamoon, the level with most rooms waiting,
  the bot's route from tick 675,900 to 712,581 of 740,200, each of the 270 moments with a room waiting played
  twice in Mednafen, as built and with everything copied at once. In 261 of them at most 114 of 84,480 pixels
  differ. In the other nine 4,425 to 52,164 do; the pictures of all nine show no room missing (the four
  largest are the same view a frame apart). The other levels not looked at.
- **Parked (the user, 2026-12-04: only if seen in play testing):** a quad keeps its turn and mip level in
  its flags' top byte; a room thrown out and copied again has lost them, so single faces near their
  tipping point differ from main's (27 of 155 sampled ticks, 17 to 1,251 pixels; a build that throws
  nothing out matches main to the pixel, `tools/replaypics.py`). The fix would write that byte back to
  the level file's copy when a room is let go.
- **Not built:** a fade-in for a late room (none seen needed), settings in the debug menu, a block
  smaller than 48 KB where a level never needs it.

## Production code: clean-up

Not differences from retail, and not open work on the picture: what a shipping build still
carries from how it was built, debug reads and lab paths and spare memory. From an audit of
`saturn/` and `renderer/` on 2026-11-04 (code at 7cac8a9), to be taken on later at the user's
word. Of the same kind and already open: 264, 265, 266.

### 273. Timer reads a shipping build doesn't use
*Partly closed 2026-11-05: 2358a37. No read now round a wait that doesn't wait: master's timerTicks at the flooded hall .43 -> .2 ms. The pairs round waits that do wait stay for now; `s.late` steers the split.*

*Kind: speed · Size: perhaps 0.3 to 0.5 ms across both CPUs at a heavy view, not measured · Fix: small*

- `ticks()` (`saturn/system.cpp:620`, about 110 cycles by the audit's reading) is taken twice round every
  wait on the frame's path: `roomTurned` (`renderer/vertices.cpp:322`), each chunk of a room, up to 119
  a frame; each draw (`vertices.cpp:757-775`, `806-822`); the stages' waits (`renderer/frame.cpp:387-513`,
  `579-738`). The sums go to `gStats` for the debug page (`saturn/render.cpp:1057`) and no further.
- **Some stay:** `s.late` steers the master and slave's split each frame (`saturn/render.cpp:958`, by
  `drawsEnd`, `slaveEnd`, `gNextAfter`), so those reads aren't debug. The fix is the wait pairs behind `HW_LOG`.

### 275. Two tables bigger than any level has asked
*Kind: memory · Size: about 8 KB of high work RAM · Fix: small*

- `gSeen` (`renderer/rooms.cpp:46`): `ROOMS_LISTED` 128, 8.7 KB, where the game has been seen to reach 38.
  `gList` and `gListCopy` go by the same number. The lab wants more, so the game's limit goes behind `RENDER_LAB`.
- `made` in `facesMeshHinted` (`renderer/faces.cpp:329`, `MAX_MADE_FACES` 512), 8 KB, where the largest mesh has
  163 faces. Done 817e301: 192 in the game (past it a mesh's faces keep their buckets), 512 in the lab.
- Both need a limit known to hold in every level: the packer can check the meshes' and the rooms' worst case
  is the walk's own, as in issue 254. What it frees goes to 244.

### 276. Options only the lab or the debug menu changes, read on every vertex, face or room
*Kind: speed · Size: a cycle or two each, not measured · Fix: small*

- `farScaled` (`renderer/roomproject.s`, `renderer/meshproject.s`, set by `vertices.cpp:366`): only the lab turns
  it off. `lod` (`renderer/faces.cpp:1133`): the menu's Texels, which waits on the user's read on the Saturn
  (`texel-lod-door`). `black` (`gBlack`, `saturn/render.cpp:436`): the menu's. `hidden` (`renderer/rooms.cpp:90`):
  the stamps' menu. `posed` (`renderer/frame.cpp:544`): false only for the lab's `frameDraws` (277).
- These become constants in a shipping build, as `RENDER_LAB` already does in the assembly.

### 277. The lab's paths compiled into the game, and dead code
*Kind: code and memory · Size: not measured · Fix: small*

- Lab only, in the game's build: `frameDraws` (`renderer/frame.cpp:876`, its one caller `lab/lab.cpp:715`) and the
  `given` branches it needs in `stagesTogether` (`frame.cpp:542-691`).
- No caller anywhere: `detailMips` (`saturn/detail.cpp:79`), `slaveDone` (`saturn/slave.cpp:134`).

### 278. C on the frame's path with assembly beside it
*Kind: speed · Size: below, Mednafen · Fix: medium each, only if the frame still needs the CPU*

- `verticesDrawsSet` (`renderer/vertices.cpp:207`) 0.29 ms and the frame's plan (`framePlan`, `verticesPlan`) 0.18 ms
  at the ledge; `facesMeshHinted` (`renderer/faces.cpp:319`) about 0.15 ms at LEVEL1.
- The near faces' split: about 1.2 to 1.5 ms at the ledge and Cistern room 103, measured before its assembly half
  existed, so to be measured again first.

### 279. The DMA wait doesn't count a level 0 transfer that was interrupted
*Kind: correctness · Size: not seen to fail · Fix: one line, then a run on the Saturn*

- `DSTA_D0_BUSY` (`saturn/hw.h:62`) is 0x00000030, waiting or moving. libyaul's level 0 mask (`scu/dma.h`) also has bit
  16, interrupted, so 0x00010030. `dmaWait` (`saturn/system.cpp:615`) can return while a transfer is held up by a higher
  level, and the next `dmaCopy` writes its registers over it. The lab found it (`docs/vdp2-production.md`, branch `vdp2-lab`).

## PS1 gaps

Found 2026-12-05 by comparing retail PlayStation Tomb Raider (USA Rev 1,
SLUS_001.52) with retail Saturn: the code of both (`build/ghidra/decomp.c`
against `build/ghidra_ps1/decomp.c`; a fuller PS1 decompile with 72 more
functions, those reached only through pointers, is
`build/ps1audit/systems/gh/out/decomp.c`), and every level file
(`DATA/*.SAT` against `PSXDATA/*.PSX`). Scripts, outputs and the matched
function pairs are in `build/ps1audit/` (gitignored): `SUMMARY.md` first,
then `systems/pairtable.md` (Lara, collision, triggers, camera, sound,
inventory: Saturn and PS1 addresses), `objects/objtable.txt` (every object's
routines on both; PS1 object table 0x8008f77c, same 0x34-byte layout as the
Saturn's), `data/out/` (per level diffs).

What it showed: the two programs are the same source built twice. Lara's 112
states, collision, triggers, camera, weapons, every creature, trap and AI
routine match in constants, branches and random draws. No PS1-only bug fix
hides in the creature or collision code. The differences are mostly in the
level data, and a few small ones in code.

Every issue tagged **PS1 gap** (here, and the older issues tagged with a line
under their title) is a place where the PlayStation release plays, looks or
sounds different from retail Saturn, which our build copies. Taking the PS1's
way moves us off retail Saturn, so each is the user's call; TRX's side is
given where it is known. The sound data the Saturn lost (380, 381) is fixed on
branch `psx-sounds`.

### 402. Pickups and traps only the PS1 has
*Closed 2026-12-13: the PS1's taken (the user's call), branch `ps1-gaps`: tools/ps1gaps.py writes saturn/ps1_gaps/<level>.txt, the packer's ps1_gaps step reads it.*

*PS1 gap · Severity: gameplay · Confidence: confirmed (both files read; the PC's files have them too) · Fix: small (packer)*

- PS1 only: save crystals in Palace Midas (LEVEL6) room 41, the Obelisk of
  Khamoon (LEVEL8B) room 41, the Sanctuary of the Scion (LEVEL8C) rooms 9
  and 44; a large medipack in Palace Midas room 45; two spike traps and a
  small medipack in the Cistern (LEVEL7A) room 61, in the pits under three
  of its five crumbling tiles.
- The Midas medipack lies in a nook in room 45's north wall that the Saturn
  leaves shut (ceiling on the floor, sectors 11-13,1): the PS1's ceilings,
  floor data and ten faces for it come along (that part of 409).
- Saturn only: a keyhole in the Obelisk's room 24, a square from Lara's
  start, that no trigger names (a key put in it is lost): hidden.
- The items go after the level's last, so no trigger's item number moves.
  Stella's pickup counts (Midas 23, the Cistern 28) are the PS1's.

### 403. City of Khamoon: secret 3 can't be collected once the map is flipped
*Closed 2026-12-13: the PS1's taken, branch `ps1-gaps`.*

*PS1 gap · Severity: gameplay · Confidence: confirmed (floor data, all three files) · Fix: small (packer)*

- Room 60 is room 54's flipped version, the lit hall (trapdoor switch 25
  flips it in). The PS1 and the PC have the secret's trigger (index 2, Stella's
  third) in both; the Saturn only in room 54, so with the map flipped
  stepping there gives nothing (the bot's route pulled switch 25 twice).

### 404. Palace Midas: the courtyard's gorillas
*Closed 2026-12-13: the PS1's taken, branch `ps1-gaps`.*

*PS1 gap · Severity: gameplay (minor) · Confidence: confirmed (floor data, all three files) · Fix: small (packer)*

- Saturn: room 3's west doorway squares wake both courtyard gorillas (9, 10).
  PS1 and PC: they wake gorilla 9 only; gorilla 10 (the south-west one)
  wakes from room 4's squares and room 16's, a square or two before the
  courtyard, from the west or the north. From the east both versions wake
  both at once.

### 405. Natla's Mines: triggers the PS1 redid
*Closed 2026-12-13: the cowboy's and Mr T's taken from the PS1, branch `ps1-gaps`.*

*PS1 gap · Severity: gameplay · Confidence: confirmed (floor data, all three files) · Fix: small (packer)*

- The cowboy wakes from a ring of squares round the fuse in room 17; one of
  them, (6,2), is a hole down to the lava river, and a hole's own triggers are
  never read (the floor at its bottom's are). The PS1 puts the same trigger
  (music 52, the cowboy) on the lava under it, room 23 (6,2), so a jump over
  the hole wakes him too.
- Mr T's music squares (rooms 67, 68) also open gold door F (item 70) for
  good on the PS1; the Saturn's opens only while Lara stands on one spot.
- The hidden pistols' trigger (rooms 96-98) fires once on the PS1, every
  time on the Saturn: no effect in play (a picked-up item has left its
  room's list), not taken.

### 406. Atlantis: flip and Uzi-room triggers the PS1 redid
*Closed 2026-12-13: the PS1's taken, flip effect 16 (Flicker) back in the game, branch `ps1-gaps`.*

*PS1 gap · Severity: gameplay · Confidence: confirmed (floor data, all three files) · Fix: small (packer, and the flicker effect)*

- The start: Lara starts on the square that flips the start rooms (12, 9, 7)
  to their black copies (85, 95, 96). The Saturn, whose program has no
  flicker effect, brings the lights back when she walks five squares on
  (rooms 85/12 (1-2,6)), the hidden Uzis appearing then. The PS1 and the PC
  run flip effect 16 with the flip: about 3 s later the lights flicker back
  by themselves (flips at its ticks 90, 92, 105, 107 and 126, PS1
  80027d60); the Uzis lie there from the first; music 5 plays four squares
  in, and the eggs hatch, in the dark copy too.
- Rooms 88 and 89: the Saturn's triggers don't need the levers; walking onto
  the square before each does its flip, and the levers do nothing. The PS1
  and the PC need the levers pulled (Stella: "pulling a switch... alters the
  terrain in the next room").
- Room 78's lever (the egg room's door) holds its camera 2 s on the PS1;
  the Saturn's timer 0 holds it only while she stands at the lever.

### 407. Sanctuary of the Scion: the Scarab's gate waits for the pickup on the PS1
*Closed 2026-12-13: the PS1's taken, branch `ps1-gaps`.*

*PS1 gap · Severity: gameplay (minor) · Confidence: confirmed (floor data, all three files) · Fix: small (packer)*

- PS1 and PC: the gate (item 54) opens and the centaur and two mutants come
  when Lara picks up the Scarab (Stella: "When you pick up the SCARAB the gate
  opens"). Saturn: when she steps on its square.

### 408. Obelisk of Khamoon: room 83's mummies wake with Lara in the air
*Closed 2026-12-13: the PS1's pads taken (the user's call), branch `ps1-gaps`; the bot drops into the room to wake them, then shoots them from the block above.*

*PS1 gap · Severity: gameplay (minor) · Confidence: confirmed (floor data, all three files; the PS1's trigger code) · Fix: small (packer)*

- Room 83's two mummies (101, 102) start hidden, an ambush in the room under
  the dark room's opening (room 30, its save crystal). Their 49 squares are
  plain triggers on the Saturn, so they wake with Lara anywhere over the room:
  jumping across the opening above, or hanging from its edge. The PS1 and the
  PC make them pads, which need her on the floor (PS1 8001fea4 returns unless
  Lara's height is the floor's; TR1X control.c and TRX floor_data.c the same).
  TRX plays the PC's file and leaves these squares alone.
- Stella's "hang from the edge of the doorway to rouse the 2 mummies in the
  room below and then pull up" ("don't slide down or you'll be ambushed") is
  this pair, and the bot's route did it on the Saturn's data. With the pads
  it no longer wakes them: on the PS1's and PC's files, by the code of all
  three, they need Lara on the floor. Not seen on a running PS1 (the
  automation reads no PS1 memory).

### 409. Room shapes the PS1 changed
*Closed 2026-12-13: the PS1's taken in five places, the Mines corner kept the Saturn's (the user's calls, after tools/shape_view.py showed them side by side), branch `ps1-shapes`.*

*PS1 gap · Severity: visible / gameplay · Confidence: confirmed (both files) · Fix: medium (packer: that level's rooms, floor data, boxes, overlaps and zones from the PS1, re-textured)*

- Sanctuary room 53: the Saturn has an open shaft 15,360 tall over 5 squares
  with no room above; the PS1 gives it a ceiling.
- Sanctuary rooms 13 and 14: the Saturn has a vertical opening between them;
  the PS1 seals it with a slope and adds a pathfinding box (844 against 843).
- Natla's Mines rooms 45 and 90 (90 the flipped 45): the PS1 reworked a
  corner: 25 faces for 22, ceilings in 10 squares, a box for a square that has
  none on the Saturn, a static's collision box about 1,000 longer.
- Obelisk rooms 75 and 76: the doorway is 1,024 tall on the Saturn, 2,048 on
  the PS1.
- Smaller: Midas rooms 45 and 78 (ceilings, a floor slope, one box); an
  Atlantis room 43 floor dip; CUT1.
- Matched faces give a one-to-one texture lookup PS1 to Saturn in 5 of the 6
  levels (the Sanctuary has one ambiguous texture); in the Obelisk 3 of the 4
  PS1-only faces have no Saturn match. `build/ps1audit/data/out/geometry.txt`, `texmap.txt`.
- These are every room whose faces differ (all 16 levels compared by the
  faces' corners); the PC has the PS1's shape everywhere but the Mines corner.
- Taken (saturn/ps1_gaps, tools/ps1gaps.py `TAKE`): Midas room 78, the Obelisk
  doorway, the Sanctuary's opening and its flooded room's shaft, the Atlantis
  dip; Midas room 45 came with 402. Faces, floor data, heights, the rooms
  through floors and ceilings, and the pathfinding (boxes, overlap lists,
  sectors' boxes, zones) mapped onto the Saturn's box numbers: the Sanctuary
  gets an 844th box, Atlantis leaves one box unused. After the packer's step
  the five places' faces, sectors and pathfinding equal the PS1's.
- Kept the Saturn's: the Mines rooms 45 and 90. The PS1 opens four nooks off
  its two corridors (1,536 high where the Saturn's sloping ceilings leave 256
  to 768) with a box for creatures, and makes a 381-high object an invisible
  wall 1,381 high; the PC keeps the Saturn's.
- The Obelisk's new lintel face takes the texture of the face it replaces (the
  same 64 x 48 picture).
- **The Obelisk doorway's opening, 2026-12-22 (Alan saw a black square over it on the Saturn; branch `obelisk-doorway`):** the PS1's faces and floor data
  were taken, but not its portal, so the walk still saw through the lower 1,024 only: a hole above it from 2026-12-13, closed in black by 447. Now
  `portal` lines take the PS1's opening (tools/ps1gaps.py), and 447's two faces there are gone. Every opening in all 16 levels compared with the PS1's:
  no other differs, and none of 447's other faces covers one. Mednafen, from Alan's spot: the square is gone, 30 fps before and after; not timed on
  the Saturn. The small black patch at the hole in room 76's floor is the tiny-window rule (under 256 px), not a hole.

### 410. Lara's handstand climb-out (animation 159) is another animation on the Saturn
*Closed 2026-12-14: the PS1's taken (the user's call, with 40): its last frame, commands and keyframes 21-96 (the PC's are the same) written over the Saturn's in every level (saturn/ps1_gaps/LARA.txt from tools/ps1gaps.py, pack_level.py ps1_lara). On the host, the Obelisk's first hang: the handstand ends where the plain pull-up does; the Saturn's animation ran 15 frames longer and left her 111 to the side.*
*PS1 gap · Severity: visible · Confidence: confirmed (keyframes both files) · Fix: small (packer)*

- The first 21 keyframes match; after them the Saturn's runs 15 frames
  longer, ends with a sideways move of 111 where the PS1's moves 0, frees her
  hands 3 frames later, and lacks the climb sound 26 (that sound is added on
  `psx-sounds`). Inferred, not tested: the Saturn's Lara ends the climb about
  111 to the side of the PS1's.
- Only reachable if 40's handstand comes back (retail Saturn never does it).

### 411. Sound settings the PS1 has otherwise
*2026-12-15, the Uzis' fire restarts with each shot, the PS1's and the PC's setting (the user's call, from the comparison clips: the Saturn's, waiting for the last shot's sound to play out, "doesn't sound right"): tools/pack_level.py RESTART_SOUNDS, every level. Lara's landing kept at the Saturn's full volume (the user's call: it sounds fine). The mummy's growl, the lava fountain and fire kept at the Saturn's (the user's call: no difference heard, the Saturn's better in places), from recordings of the PS1 game itself at the same spots (build/ps1compare/411_ps1real_mummy.mp4, _lava.mp4, _fire.mp4): fire the same loudness on both; the PS1's fountain starts at 30% and fades out within about 2.4 squares, about 35 dB under ours 2 squares away; the mummy kills Lara about 11 s in on both. Thunder not compared: in Mednafen the Folly's lightning struck once at the spot, where the host build strikes every 4-5 s; to look at.*
*2026-12-14, the PS1's mix taken to try (the user's call): openlara/item.h soundMix, the PS1's levels at its start-up setting and its stereo law (a sound in front 0.625 each side, to one side 1.0 near and 0.25 far), a sound with no place squared; the music in at 0.5 under a master volume of 0.75 (saturn/sound.cpp), the levels the PS1's times 1.28 to match. Measured on the attract demo in Mednafen: the sounds as the PS1's (median of 88 matched peaks 0.0 dB), the title music 0.7 dB over (Mednafen's own scaling, +1 dB for the Saturn). The pan still comes from the camera (179); the PS1's comes from Lara's facing. The six settings in the table stay the Saturn's.*
*2026-12-14, the study (nothing changed; docs/sound-balance.md): the data is the same on both consoles (CD tracks 2-56 the same audio at the same level, ours plays the PS1's samples, the PC's six settings above are the PS1's: the Saturn's data is the odd one). The mix is not: a sound in front of Lara plays at 0.49 of full on the PS1 (its centre pan 0.625 on each side, its effects setting 200 of 255), 0.99 on ours and retail Saturn, 0.68 on the PC (TR1X 2.0); the music at 0.39, 0.25 and 0.80. Sounds over music: PS1 +1.9 dB, PC -1.4 dB, ours and retail Saturn +12 dB. Measured in Mednafen on the attract demo (the same input file on both): ours' sounds 6.4 dB louder than the PS1's, its music 2.9 dB quieter. Clips: build/ps1compare/411_*.wav. The user's call: keep the Saturn's mix or move toward the PS1's or the PC's.*
*PS1 gap · Severity: audible · Confidence: confirmed (sound infos both files) · Fix: small (packer)*

| Sound | Saturn | PS1 | Levels |
|---|---|---|---|
| Lara landing | full volume | 40% | all 15 |
| Uzi fire | waits for the last shot | restarts | all 15 |
| Mummy growl | 5% of the time | 50% | 3A, 3B, 8A, 8B, 8C, 10B, 10C |
| Thunder | waits | restarts | 4, 10C |
| Lava fountain | full volume | 30% | 10A-C |
| Fire | ambient mode | waits | 6, 10B, 10C |

- `psx-sounds` (381) left these as the Saturn has them, reading them as the
  Saturn's own mix. The user's ears decide.

### 412. Lara doesn't gasp as she surfaces
*Closed 2026-12-14: not a gap. Both consoles' Lara animation 114 (under water to treading) plays sound 36 on its first frame, so retail Saturn gasps from the animation, and ours too (host `SOUNDS=1`: the Cistern's 12 surfacings each play it). The PS1's call in its code asks for the same sound in the same tick: tried in ours, the second of the two is dropped as a repeat, so nothing more is heard.*

*PS1 gap · Severity: audible · Confidence: confirmed (both decompiles) · Fix: small*

- PS1 LaraControl (`80033aac`), the underwater-to-surface branch, plays sound
  36 at Lara (`FUN_8003a198(0x24, lara+0x30, 2)`, always). The Saturn's
  (`06020144`) has no sound there. TRX: `Sound_Effect(SFX_LARA_BREATH, ...,
  SPM_ALWAYS)` (laramisc.c:122). Check the sound map has 36 in every level.

### 413. Retail Saturn opens the ring while Lara is dying (ours doesn't)
*PS1 gap · Severity: subtle · Confidence: confirmed (both decompiles) · Fix: none (ours is the PS1's)*

- Saturn ControlPhase (`0600f66c`) reads death_count only for the GAME OVER
  test (literal at `0600f798`), so START in the 2 s before GAME OVER opens the
  ring over a dying Lara. The PS1's (`8001ec30`) test adds `death_count == 0`,
  as TRX does. Ours behaves as the PS1 (lara.h, `health > 0`): a retail
  difference we already don't copy, recorded here.

### 414. The attract demo ends only on START
*Closed 2026-12-14: any button ends the demo, as the PS1 and TRX (the user's call); the words stay the Saturn's "Press START button". game.h demoTick; both demos play on the host as before.*
*2026-12-14: the PS1 shows "DEMO MODE" top left and "Press any button to exit" flashing at the bottom (`800224e8`'s caller); the Saturn "DEMO PLAY" and "Press START button". Any button with the Saturn's words still reads true (START ends it too).*
*PS1 gap · Severity: subtle · Confidence: confirmed (both decompiles) · Fix: small*

- Saturn ControlPhase checks only `input & 0x100` and shows "Press START
  button" over the demo, so it's deliberate. The PS1 (`8001ec30`) and TRX end
  it on any input.

### 415. Natla's Mines: the stats screen comes after CUT3 on the Saturn, before it on the PS1
*Closed 2026-12-14: the PS1's order (the user's call): the Mines' statistics and "Save Game?" come before CUT3, which runs on into Atlantis's opening video (game.h statsBeforeCutscene). The bot's Mines route reaches Atlantis so, with the same totals. To see on the next whole-game retail run: retail plays CUT3 first, then its statistics and "Save Game?" from the same script presses.*
*2026-12-14: TRX (and TR1X 2.0, the PC's order) follow the PS1: the Mines' stats, then CUT3, then Atlantis's opening video. Qualopec, Tihocan and Atlantis show their cutscene before the stats on every version; only the Mines is the other way round off the Saturn.*
*PS1 gap · Severity: subtle · Confidence: confirmed (both decompiles) · Fix: small*

- Saturn `060163d8` / PS1 `80028090`.

### 416. CUT4: actor 4 and its length
*2026-12-15, the rest fixed on ps1-round3 (5f12877; the user's call): ours drew a cutscene's items only in rooms the walk reached, under their windows, and the renderer hid a model whose room it saw no portal to it through. A cutscene's actors keep the rooms they start in, so Natla, of room 16, stood in room 15 unseen (15.8-26.1 s), and Lara in the pit (48-57 s, not noticed before). Now every room's items are drawn on the whole screen, untested by portals, as retail's DrawPhaseCinematic draws every room's objects. Mednafen against retail Saturn picture by picture: both show at those times; CUT1-3 the same as main every fourth frame. The "second ahead" below was a misreading: lined up by the track's first sound, ours keeps time with retail's within a frame or two; ours fades in from black over about 0.4 s where retail takes 0.1, so lining the clips up by their first bright picture put ours 0.25 s early. Video: ../trs_shapes build/ps1compare/416_cut4_fixed.mp4.*
*2026-12-14, looked at (four ways side by side, ../trs_shapes build/ps1compare/416_cut4.mp4): actor 4 is a one-mesh object both rules put at the same place with the Saturn's data, so nothing shows. What does show: ours lost Natla and Lara for much of 15.8-41.8 s, where retail Saturn and the PS1 show them. Retail draws every room in a cutscene; ours walks the rooms from the camera's, and CUT4's camera sits in the doorway strip between rooms 15 and 16. 26.1-41.8 s (both gone, the camera in room 16 with its follow left in room 15): fixed on ps1-round3 (8f87e5c, camera.h cinematicRoom). 15.8-26.1 s (Natla gone, the camera in room 15 with the doorway to 16 behind it): open. Ours also runs about a second ahead of both consoles around 22-26 s, in step again by 47 s: not looked into.*
*PS1 gap · Severity: visible · Confidence: likely (code read, not watched) · Fix: none in code (ours is the PS1's); data left*

- The Saturn gives actor 4 (object 80) the control of actors 1-3
  (`0600d96c`), which copies the camera's position and target angle every
  frame; the PS1 only animates it (`8001c154`), as TRX (cinema.c:174). Ours
  moves only actors 1-3 (object.h), the PS1's way. Inferred: the Saturn's
  actor 4 faces 0x4000 and the PS1's 0. One look at CUT4 settles it.
- The Saturn's CUT4 runs 110 camera frames longer (2,000 against 1,890) and
  one actor stands about 2,000 units elsewhere: probably fitted to the
  Saturn's audio track; leave it.

### 417. A save crystal makes Restart Level load that save on the PS1
*Closed 2026-12-14: kept the Saturn's (the user's call): Restart Level goes back to the level's start; the crystal's save stays Load Game's Current Position.*
*2026-12-14: both consoles' Load Game list every level reached and, after its level, "Current Position" (the crystal's save), chosen first (PS1 `800288ec`, Saturn's 06016a58). The PS1's rule makes Restart Level a second Current Position; the level's start stays in the Load Game list on both.*
*PS1 gap · Severity: gameplay (minor) · Confidence: confirmed (both decompiles) · Fix: small*

- PS1 crystal collision (`80043b7c`) sets `DAT_8008766c = 0x15` after the
  save, so the passport's Restart Level loads the crystal save. The Saturn's
  (`0602b940`) restarts the level from its start; ours too.

### 418. The T-rex's stomp shake differs from retail Saturn far from the camera (ours is the PS1's)
*PS1 gap · Severity: subtle · Confidence: confirmed (SH-2 listing) · Fix: none, or copy the Saturn's wrap*

- Saturn DinoStomp (`060159b8`) goes through a shift helper (`060459ce`)
  ending `shlr2; rts; exts.b`, so a result below -128 wraps: for a stomp about
  24,700-28,400 from the camera its bounce comes out positive where the PS1's
  (`800277d0`) is negative (+105 against -151 at 26,000). Ours (level.h) uses
  the PS1/TRX formula. The shake draws a random number, so a retail run can
  part here (see the earthquake note in the retail checks). The user's call.

### 419. Evil Lara's pit drop keeps her fall speed on the Saturn (ours zeroes it, as the PS1)
*PS1 gap · Severity: subtle · Confidence: confirmed (both, SH-2 listing 06020fae-06020fe0) · Fix: none*

- PS1 `80034c14` zeroes fall_speed as well as speed; the Saturn (`06020e84`)
  only speed. Shows only after loading a save made mid-fall (inferred). TRX
  and ours zero it.

### 420. Some rooms' object lights sit elsewhere on the PS1
*Closed 2026-12-14: kept the Saturn's (the user's call): its lights sit on the rooms' own bright spots.*
*2026-12-14, which is right: the PC's five lights are the PS1's (both released after the Saturn: the later edit). The rooms' own corner light, baked once, is the same on all three, and the Saturn's lights sit where it is brightest; the PS1's and the PC's sit where the room shows no light. Khamoon 28: the Saturn's on the floor, 256 from corners lit 25 of 31; the PS1's 2,112 lower, under the floor inside room 32, 2,188 from any of room 28's corners. Sanctuary 1: the Saturn's at the floor's level on the room's edge; the PS1's 5,150 under the lowest corner, in rock. Khamoon 8: the PS1's in a wall square. In Khamoon 28 the Saturn's lights Lara 27% of full on the two squares by the floor's bright patch, 22-23% round them; the PS1's 21-22% there, so she reads darker than the bright floor she stands on. The user's call: the room's look (Saturn) or the later edit (PS1, PC, TRX). Scratchpad why420.py, spread420.py.*
*2026-12-14: one light moved in each room. Lit by the packed rule (lightfix.object_bright) on every square Lara stands on: Gym 12 and Tihocan 59 change nothing (0% and under 1% of full light); Khamoon 8 is open floor onto room 9, so only Lara in the air above it; Khamoon 28 a 2 x 2 patch by the light, up to 7% of full light darker (a quarter of her light there); Sanctuary 1 up to 4% darker on its north ledge. Pictures: ../trs_shapes build/ps1compare/420_item_lights.png (discs from scratchpad build420.sh).*
*PS1 gap · Severity: visible (items only) · Confidence: confirmed (both files) · Fix: small (packer)*

- GYM room 12, the Cistern's twin LEVEL7B room 59, Khamoon (8A) rooms 8 and
  28, the Sanctuary room 1. These lights light items only; the room
  geometry's own light is the same data on both.

### 421. The Saturn splits big faces the PS1 keeps whole: 158 door, bridge and static meshes
*Kept the Saturn's 2026-12-14 (the user's call): nothing to see, and doors may be cut finer still for depth sorting.*

*PS1 gap · Severity: none (speed lever) · Confidence: confirmed (both files) · Fix: medium*

- Same size and shape; the PS1's vertices are a subset of the Saturn's (a
  door is 6 faces on the PS1, 24 on the Saturn). Using the PS1's would draw
  fewer, bigger faces. Mind why the Saturn split them (texture size per
  face, near faces) before taking it. `build/ps1audit/data/out/geometry.txt`.

### 422. Obelisk of Khamoon: 7 models and 3 statics nothing places
*Closed 2026-12-14 (the user's call): the packer leaves them out with their meshes, animations, frames, state changes and commands (`unplaced` lines in saturn/ps1_gaps/LEVEL8B.txt, pack_level.py drop_objects). tools/ramaudit.py, Original: the Obelisk's spare low work RAM 31.8 -> 50.7 KB, its arena 184.6 -> 173.2 KB used; its VDP1 textures 31 KB fewer. The bot's Obelisk route plays the same replay as before.*
*2026-12-14: the models are the spikes (37), the boulder (38), the slamming doors (42), the underwater switch (56), doors 3 and 4 (59, 60) and trapdoor 1 (65); the statics 31, 38 and 39. City of Khamoon places six of the models and static 31, the Sanctuary the slamming doors and statics 38 and 39: the Saturn's Obelisk file carries its neighbours' sets. About 25 KB of the file (meshes 4.7 KB, animations 17 KB, statics 3.6 KB), their textures besides.*
*PS1 gap · Severity: none (memory) · Confidence: confirmed · Fix: small*

- Saturn-only data in LEVEL8B that no item uses: RAM the packer could drop.

---

### 424. City of Khamoon, Original lighting: a wall band drawn as one flat green
*Kind: visible · Confidence: confirmed (seen) · Fix: unknown*

- Seen by the user 2026-12-05 in Mednafen, Original lighting, near room 55 (Lara start 55@57856:7424:39424): a band of the green wall texture above the carvings drawn as a single solid colour, the texture gone.
- Not from issue 398's lighting: the same in a build with FINE_LIGHT=0 (fog-rebase 0d5eb37, Original, the user's check). Not seen with Remix lighting.
- A flat face of a texture's own colour is what the room faces draw when the texture cache has no room for the texture (faces.cpp wholeTexture falls back to the mean colour); Original and Remix pack different texture sets, which would explain only one showing it. That is a guess, not checked.
- To look at it: fly there in Original (FLY=1 build at the start above), note which room and face, and count the frame's room texture cache misses.

## Decisions needed before fixing

| Issue | The question | TRX |
|---|---|---|

Decided 2026-11-29 (the user): 374 make room for retail's 100 effects (320 slots, the guard gone), after seeing the lava in both builds. 316 and 378 keep ours: darts from the hole, no smoke in Atlantis.

Decided 2026-11-18 (the user, all as suggested, with what TRX does beside each): 88 keep the torso's no-turn walk; 99 fix the gorilla's sidestep as TRX; 11 keep the combat camera's stale distance; 139 the Saturn's 150 hits; 179 pan smoothly as TRX; 183 neither the loop restart nor the octave-down loops; 253 keep the shimmers.

## Closed

### 442. Tomb of Tihocan: the skylights show the old frame (a hall of mirrors)
*Closed 2026-12-18: 889e326 (merged with branch `skylights`). The empty rooms over Tihocan's two grates marked by the packer and painted black behind the grates, as retail's cleared frame shows them; the user checked both grates against the PS1 in release builds.*

*Severity: visible · Confidence: confirmed (both grates, ours and the PS1's at the same spots) · Fix: done*

- Reported 2026-12-17, the user: the level after the Cistern has skylights with a hall of mirrors behind them. No spot recorded.
- Why: Tihocan is not an erase level (`renderLevelInit` erases Lost Valley and the plane levels only), so where no face covers the frame the last frame shows. Retail clears every frame, so the same places are black there (267). The voids fills don't help: they cover only what a VDP2 plane cuts away.
- The likely skylights (retail's data, LEVEL7B): two rooms with no faces at all, each reached by a portal in the ceiling of the room below. Room 48 (x 45056-50176, z 13312-17408, y -8192 to -7424) over room 17; room 51 (x 38912-44032, z 76800-81920, y -8704 to -8192) over room 38, the top of a tall stack of rooms (33/34, 36, 37, 38). Looking up through either portal, nothing is drawn. `tools/levelgaps.py LEVEL7B` also lists rooms 34 and 61 (one room's two states) as mostly open at the top. Which of these the user saw isn't known.
- Ways to fix, none chosen: the packer closes each shaft with black faces, as it does for Lost Valley's gap (`GAPS` in `tools/pack_level.py`), at no per-frame cost but a face or two; or Tihocan becomes an erase level (271), each list then ending 2.47 ms sooner and paying the 0.59 ms strip.
- Next: a window at each of the two portals looking up, to confirm these are the user's skylights and that nothing else shows the old frame there.
- **Fixed on branch `skylights` (2026-12-18), a third way:** both skylights are grates over those empty rooms. The packer marks a room with nothing to draw (no faces, sprites, statics or items, as the level comes) `ROOM_EMPTY`, in levels whose frame isn't erased (`mark_empty`: not the title, Lost Valley or the plane levels, so of the six such rooms in the game only Tihocan's 48 and 51); `roomsInit` lists them hidden, so the walk drops them and makes each one's window a fill, black behind everything, the grate drawn over it. Mednafen, looking up through each grate (spots `17@47616:-4864:15872` and `38@39424:-5376:79360`, look held): with the debug holes view, 6,206 and 7,103 magenta pixels through the grate without the marks, 0 with them, the gaps black as retail's. A debug build's stamps hook keeps the marks (`renderRoomFilled`). Every other level packs byte for byte as before. Release code +24 bytes, the level arena unchanged (.text 32 bytes short of its next 1 KB step). Debug builds load Tihocan only with a smaller room block (`STREAM=36864,4096,30`), as on main.

### 436. Models across the water's surface from the camera don't wobble as retail's; treading, Lara should split at the waterline
*Closed 2026-12-14: merged 9f7a2d5. Retail's wobble on every model across the water's surface from the camera, folded into meshProjectAsm; treading, Lara split at a waterline worked out as the level is packed, both ways round. Saturn, Lara treading: +0.28 ms of the master's draws, 29.9 fps.*

*Severity: visible · Confidence: confirmed (both read; the user watched retail's with the wobble switched off and on) · Fix: done on branch `lara-caustics`*

- **Retail Saturn as the user remembers it (2026-12-13):** with Lara under
  water and the camera above it, the moving ripples of light (caustics) that
  play over the underwater rooms play over Lara too.
- **Ours:** only rooms get them. Each vertex of a water room has its shade
  raised by a wave table that moves each tick (`renderer/roomproject.s`,
  phase `gCausticsFrame`, table made in `saturn/render.cpp`). A mesh in a
  water room gets the teal fade alone: `setPaletteIndex` sets `FACE_WATER`
  (`saturn/render.cpp`), which picks the water shading (`MESH_WATER`,
  `renderer/facesmesh.s`), so nothing moves on her.
- **The user's step past retail:** treading water with her head above the
  surface, her head stays as it is and only the part of her body under the
  surface gets the caustics.
- **Read in retail, 2026-12-13 (0MAIN disassembled, `docs/retail-anchors.md`):
  no mesh gets caustics, Lara included.** Two flags pick how the next rooms
  and meshes are drawn: shade (`06063b20`) and wibble (`06063b1c`). Before
  Lara (`DrawLara` `06013438`) and before each room, retail sets them from
  that room's water flag and the camera's, as TR1 PC does: a water room gets
  shade on and wibble when the camera is dry (`0603944c`); a dry room gets
  both only when the camera is under water (`0603947c`).
  - Shade on: rooms take the caustics' shade offsets (`06042440`, reading
    the table `0608c2f4` and each vertex's offset `06063b24`); a mesh takes
    the underwater lighting `060417e2`, which only fades red by 2 a 1024
    units past 1024. The caustics tables are read nowhere else.
  - Wibble on: the mesh draw (`0603e1a4`) projects through `06041678`,
    which moves each projected vertex by the ripple table (`0608930c`,
    phase `06063b18`): x by the entry at y + phase, y by the entry at
    x + phase. Lara in water seen from above the surface wobbles with the
    room around her.
- **Ours against that:** the red fade matches (`waterColour`,
  `renderer/faces.cpp`), on the same rule. The wobble is missing on meshes:
  only rooms ripple (`kWibble`, `renderer/faces.cpp` and `facesroom.s`). So
  what the user saw on Lara in retail is either that wobble or the room's
  caustics around her; a look at retail settles which. Caustics on Lara
  herself would go past retail.
- **The user's call, 2026-12-14:** it was the wobble (retail's Gym pool,
  the models' wobble switched off and on: no caustics on her, her light
  steady). Add retail's wobble to every model; treading water, only what of
  Lara is across the surface from the camera wobbles, by a divide worked out
  offline, nothing reckoned at run time.
- **Built (branch `lara-caustics`):** `setPaletteIndex` gives a model
  `FACE_WOBBLE` when its room's water flag and the camera's differ (retail's
  rule); `verticesDraw` moves each of its projected vertices on the frame by
  retail's ripple table (`kWobble`, `renderer/vertices.cpp`), x by the entry
  at y, then y by the entry at the new x, at the rooms' ripple phase.
  Treading, Lara's call gets `FACE_WATERLINE`: each point above the water
  (a bit a point in the mesh store's waterline section, MSH4) wobbles only
  with the camera under water, each point under it only with the camera
  above. `tools/waterline.py` works the bits out as the level is packed: her
  surface animations' keyframes posed, a point above the water when it
  stands higher than the surface (her origin - 1) in most of them. The water
  reaches her neck: her body, arms and legs are under it, 32 of her head's
  46 points above. Only meshes with a point above get bits: 3 or 4 a level.
- **Saturn price, 2026-12-14** (self-tracing discs, `hwtable.py`, branch
  `lara-caustics-measure`; the master's draws stage, mean of 45 frames, Lara
  treading at 30@68623:1:30629 heading E3E9 (LEVEL2), camera above, 29.9 fps
  in every run): the first C loop +0.44 ms (5.55 -> 5.99); a separate pass
  in assembly +0.37; the wobble folded into `meshProjectAsm` for meshes
  wholly inside the frame (`.LinsideW`, `WOBBLE_REG`), the pass kept for
  meshes across the frame's edge and for her waterline split: +0.33 against
  a disc without the code, +0.28 against the same code with the wobble
  dropped by a data word (5.66 -> 5.94), so +0.28 is the wobble's work and
  the rest code placement. About 330 of her points wobble a frame: about 24
  cycles a point all in. The Cistern rim (`cistern-look`), two crocodiles in
  the pool (7 frames): +0.1 to +0.2 ms, 29.9 fps both; its master's wait
  for the slave takes it. Checked in Mednafen against the C it replaced
  (`CHECK_WOBBLE`): 407,160 points, none different. Shipping build: code
  +620 in C, the loops in assembly besides; the level's high RAM -1,104
  bytes (.rodata starts on the next 1 KB); each level's store +44 to +56.
- **Spot:** LEVEL2 room 30 at 68623:1:30629, heading E3E9, treading (the
  user's); `tools/hwtest.sh pool` starts in the underwater tunnel beside it.

### 433. Khamoon room 17: near walls left undrawn, the old frame shows through (issue 428's share too small)
*Closed 2026-12-11: listShare guesses both shares from last frame's with half the spare each and gives the rooms their faces' count when that is more and fits (687e3a8, branch issue433). Mednafen: the spot drawn whole, no share full in 428's bridge sweep or two Cistern sweeps; Saturn at the spot 29.9 fps, VDP1 12.3 -> 18.1 ms (the missing wall drawn).*

*Kind: correctness · Size: Mednafen, 20,987 px undrawn at the spot; the trial fix costs about 7 ms of VDP1 there (Mednafen, the Saturn not measured) · Fix: small (one line), plus the checks below*

- **The user, 2026-12-11, Mednafen**, branch `pixel-curves` (its debug disc; main does it too): City of Khamoon (`LEVEL8A`), Lara in room 17 at 22911, 1280, 15661 facing 0xBFF2, the camera in room 17 at 24458, 704, 15672. Looking down the corridor toward the doorway, the near walls have gaps where the last frame shows through (a hall of mirrors). Overlay: `rooms 1  rv 38  mv 356  cmds 217  meshes 17  vdp1 42  cpu 21  fps 30`. "rooms 1" is right: the missing pieces are room 17's own walls.
- **Reproduced on main** (5337f1c): a disc starting Lara there (`LARA_START=17@22911:1280:15661`, `START_YAW=0xBFF2`; recipe `build/issue433/build_kh17.sh` in the main checkout, run from a worktree's root). At frame 2400, 20,987 px undrawn (magenta in `build/issue433/compare_2400.png`, left). Walking west the count falls to 0 as the near walls pass behind the camera.
- **Cause: a regression from issue 428's fix** (3964f39, merged ed0377f). `listShare()` (`renderer/frame.cpp`) gives the rooms their faces' count, plus the shimmers and `UNDER_FLOOR_LEFT` (32), when both shares fit: 62 slots here. A face near the camera is split into 4 pieces (16 when tiled) by `_facesRoomNear` (`facesroom.s`, about line 1810), so a room close to its walls needs more commands than it has faces; here the rooms' share filled at the 21st quad. `facesRoomNear` then returns -1, and `.LfaceClose` (`facesroom.s`, about line 631) branches to `.LdoneNear` (about line 1666), which ends the room: the rest of room 17's faces are never drawn. 428's commit called the count "a loose upper bound"; the near split breaks it.
- Not issues 251, 259 or 267.
- **A trial fix** (in `../trs_kh17main`, uncommitted, beside temporary logging in `faces.cpp` and `facesroom.s`; the whole diff in `build/issue433/trial_fix_and_logging.diff`): when both shares fit, the rooms get half the spare too, as `listShare()` already does when they don't:

  ```cpp
  else
  {
      rooms += (slots - rooms - meshes) / 2;
  }
  ```

  Mednafen, at the spot and along the walk west: 0 px undrawn at every frame (`compare_2400.png`, right), `cmds` 221 -> 248, CPU 19 to 20%, 30 fps. VDP1 41% -> 63% of the frame, about 7 ms more: the near wall that was missing, now drawn. A Mednafen figure (memory: Saturn VDP1 about 0.8 x Mednafen).
- **Before merging a fix:** the draws' share gets smaller. Re-run issue 428's check (`tools/hwtest.sh caves-bridge`: the bridge drawn at every frame of the sweep, the draws' share never full) and the Cistern, and measure this spot on the Saturn.
- **Optional:** a debug-only count of rooms cut short by a full list, on the overlay, so a cut shows as a number rather than a hall of mirrors.
- **The fix (branch `issue433`, ../trs_cmp, 687e3a8):** not the trial's half the spare in every frame. That took slots from the draws where the rooms' faces' count is loose: at 428's bridge sweep the rooms' share 1,365 for 354 used, the draws' least margin 179 -> 74 slots. Now both shares are guessed from last frame's (a quarter more and 32, the rooms no more than their faces) with half the spare each, as the tight case always was, and the rooms get their faces' count instead when that is more and fits beside the draws' guess (main's rule, which a sudden view of many rooms needs). At this spot the count is close to what the rooms use, so half the spare is theirs.
- **Checked, Mednafen** (`build/issue433/sharecheck.py`, its runs beside it, main checkout: each frame at `frameUpload`, both shares and their use): the spot and 150 frames walking west, neither share full, rooms 35..89 used of 799..820, 0 magenta px with Holes on in every picture (main: the rooms' 62 full in 27 frames, 20,987 px at the first). 300-frame look sweeps at hwtest spots, no share full in any; least slots left, main -> fix: `caves-bridge` rooms 479 -> 524, draws 147 -> 176; `cistern` rooms 150 -> 154, draws 37 -> 67; `cistern-flood-down` rooms 277 -> 442, draws 275 -> 216. (The frames differ a little between builds, so these are each run's tightest frame, not one frame.)
- **Checked, Saturn** (hwtrace, `build/issue433/kh17main.json` and `kh17fix.json`, the spot disc with `HW_TRACE_AT=240`, Lara standing): main and fix both 29.9 fps (45 frames); VDP1 12.33 -> 18.06 ms a frame, the slave's rooms 2.52 -> 4.10 ms: the near wall that was missing, now drawn. Code +60 bytes (`slaveRooms`), the level arena unchanged.
- The optional overlay count is not done.

### 426. Recording builds draw no shadow under Lara
*Closed 2026-12-09 (see git log): not the recording switches. Since 0ae0800 (merged to main in c5f2c41) every build, plain ones included, gave every shadow (Lara's and every creature's) a floor of 256: the list-room check added to draws.s .Lshadow (ROOM, which takes r0 and r1) ran after the floor was read into r1, so the floor stored was ROOM's 256. Room is now checked before the floor is read. Mednafen at hwtest zoo-crocs, frame 2200: the four shadows (Lara, three crocodiles) at floor 256 before, -1280 after (the floor they stand on), and drawn at their feet. Code size unchanged (draws.s 3532 bytes).*

*Severity: visible, test builds only · Confidence: confirmed (two frames' draw lists) · Fix: not looked at*

- The user, 2026-12-06, in Mednafen on a recording build (`DEPTH_STUDY=1 FLY=1 HW_LOG=1`, the ledge disc of branch `sort-distance` at 8f67537): no shadow under Lara anywhere, a VDP2 plane floor included, where no face can cover it.
- Their save state (`build/depth_cases/distance/vines_noshadow.mc0`, the Caves): the frame's draw list holds no shadow command at all. It is not drawn; nothing hides it.
- Not the new sort: a frame saved the same day from a recording build of the old sort (`build/depthsee/one_s1`, branch `lara-one`, Lara on a block at Khamoon) has no shadow command either, and none in its picture. A plain build that morning (the wall rule's window) showed the shadow.
- Not looked into: which of the three switches drops it (`DEPTH_STUDY` with its `STEPWISE`, `FLY`, `HW_LOG`), and where (`renderShadowCall` in `saturn/render.cpp`, `DRAW_SHADOW` in `renderer/draws.s`). Until then no recording build's frame can be used to judge a shadow, the stand-on rule's shadow case included.

### 428. Caves: the rope bridge gone for a frame when a turn or a look reverses
*Closed 2026-12-07: the split between the rooms' and the draws' commands is set as the slave lays out the rooms' jobs (frame.cpp listShare): the rooms get their faces' count, the draws the rest, when both fit; nothing waits. Mednafen: the bridge drawn at every frame of a 300-frame sweep, the draws' share never full (least 436 slots); Cistern neither share full. (A first fix that spilled the draws after the rooms, 3682739, made the master wait up to 8 ms: replaced.)*

*Severity: visible · Confidence: confirmed on main (Mednafen, a scripted sweep) · Fix: not looked at*

- The user, 2026-12-07, Mednafen, branch `sort-distance` (4324583): in the Caves' room 14 (Lara at 16315, 6656, 49848, heading 0x10CB), looking up at the rope bridge with look held and sweeping left and right, the bridge blinks. Their recording (`bridge_flicker.mp4`, frames in `build/depth_cases/distance/bridge_video`): at 7 of 325 distinct frames the planks, ropes and the two posts are gone for one frame, and the debug overlay's last two lines with them.
- Reproduced from a state saved there (`build/depth_cases/distance/bridge_flicker.mc0`, look held, left and right 22 frames each by `build/tmp_pack/sweepshot.py`): the bridge gone at every right-to-left reversal, 6 times in 300 frames (`build/depth_cases/distance/sweep_D2`). The frame's VDP1 list at those frames reaches about 33 commands fewer than its neighbours (`build/tmp_pack/sweepcount.py`: 472, 439, 453): the faces are not made, so no draw order is involved. The view also sits a little to one side in that frame.
- Main does it too (c5f2c41, a disc of the same spot, `build/bridge_main`, Lara turning left and right without look): `build/depth_cases/distance/sweep_main2/pop_0225.png`, the bridge at the frame's top gone for one frame.
- Not looked into: why. A guess only: at the reversal the camera the draw list judges what is in view by and the camera the frame is drawn with differ for a frame (pipelining draws frame N while N + 1 is worked out).
- The vines of issue 427 were seen to flicker "only when looking around" too: check them with the same sweep before blaming 427's table.
- Why (2026-12-07, branch `bridge-blink`): not the camera. The draws get a share of the frame's commands guessed from the last frame's (renderer/frame.cpp frameRoomsStart: a quarter more, and 32), since the slave starts the rooms' commands before the draws are known. At the sweep's frame 18 a room of 9 statics came into view, the draws filled their share (`gFrameEnd` 1791, the list's last slot) and every draw after that point was dropped: the bridge's statics, and in the user's recording the overlay's last lines, which go in the draws' list too. The next frame's guess, taken from the full share, fits again. Spot: `hwtest.sh caves-bridge`.

### 425. Lost Valley: a palm by Lara blinks out for a frame at some views
*Closed 2026-12-05: the draw list counts what it shows (0ae0800, branch draws-room). On that build the user found
one more blink while hunting and couldn't find its spot again: not confirmed, not looked into.*

*Severity: visible · Confidence: confirmed (the user's save state, the frame's VDP1 list) · Fix: small*

- The user, 2026-12-05, a recording and a save state (room 60, Lara at 49310, 3584, 12623, heading 0xD837,
  looking a little up and left): the palm in room 60 (static 2, mesh 25) gone for a frame as the view moves.
- Cause: `drawsFitting` cut the frame's calls at the first past the draw list's room (256 meshes), counting
  every model's meshes before the draws' own tests. The walk lists rooms far to near, so the cut fell on the
  nearest: six raptors (29 meshes each) listed in rooms beyond made 338, and everything in rooms 58, 51, 57,
  33 and the camera's room 60 went. Shown, that frame takes 100 draws and 21 statics.
- Fix: `renderer/draws.s` leaves a thing out only when the list is full as it is added (ROOM), after the tests
  that hide it. Found with `tools/stepwise.py capture --state`.

### 424. The Cistern's water rats show through the grate, still, before they wake
*Closed 2026-12-05: won't fix. The same in retail Saturn and retail PS1, the user's look at both at the spot.*

*Severity: visible · Confidence: confirmed (all three versions seen at one spot) · Fix: none*

- The user, 2026-12-05: from the upper grate in room 9 (Lara at 27867, -6656, 56937, heading 0x926F),
  the water rat below (item 13, at the water surface under the lower grate) looks like a rat standing on
  the water. It hasn't been triggered: it sits in the first frame of its swim animation where the level
  places it, and swims once woken.
- Rat and water rat code is the same on PS1, Saturn and TRX, and both discs' models and animations are
  byte-identical. Spot discs: tools/ps1spot.py (PS1), build/retail_spots/retail_spot.py (Saturn).

### 423. Sounds pop in and out at the edge of hearing (retail Saturn's level curve; the PS1 fades)
*Closed 2026-12-05: sound levels in amplitude as the PlayStation's (saturn/sound.cpp gVolumeTL, 3ee5224); the user heard Lost Valley's waterfalls fade in and out in Mednafen, and the mix at a distance judged fine.*

*PS1 gap · Severity: audible · Confidence: likely (the curve read; heard by the user, not measured) · Fix: small*

- The user, 2026-12-05, Lost Valley on branch `psx-sounds` (its waterfall sources): walking towards a
  waterfall its sound starts abruptly, and walking away it stops the same way; at one waterfall two
  sounds layer and both pop. On the PS1 they fade in and out slowly.
- Cause, read from the code: a placed sound's level falls off linearly with distance (`soundVolume`,
  `openlara/item.h`, retail's), then `saturn/sound.cpp gVolumeTL` maps the 64 levels to the SCSP's total
  level by retail's curve (`06046d60`), which spans only 0 to -21 dB. Level 1, the last before silence,
  is still -21 dB, so a sound crossing the edge of hearing jumps between silence and -21 dB. The PS1's
  SPU volume is linear amplitude, so its level 1 of 64 is about -36 dB and the fade reaches near
  silence first.
- Retail Saturn has the same curve, so it pops there too (inferred, not heard): the sources it plays
  are fewer (380), which may be why it was never noticed.
- Fix: a curve in amplitude, TL = -20 log10(v / 64) / 0.375 (v 1 about TL 96, v 32 about TL 16), so
  levels fade as the PS1's. It changes every placed sound's falloff, not only the waterfalls; listen
  to a few (waterfalls, the rapids, a door far off, gunfire) before keeping it.

### 244. Some rooms' faces stay in low work RAM at four levels
*Closed 2026-12-04: the rooms a view draws are always read from high work RAM (room streaming, issue 399); the ranking is gone.*

*Kind: speed · Size: LEVEL6 17 rooms of 79, LEVEL7A 44 of 139, LEVEL7B 10 of
114, LEVEL10B 18 of 101 (tools/ramaudit.py) · Fix: medium*

- The level's arena takes the rooms' faces last, room by room as they fit
  (`os.cpp osPlaceRoomFaces`); the rest stay where the level file has them,
  in low work RAM, which the slave reads more slowly every frame it draws
  those rooms.
- **Measured 2026-11-03 (Mednafen, room 103, Near Ours, Texels 1):** 41 cycles a face read. The same
  frame's `facesRoomAsm` is 17.30 ms with every room's faces low and 16.84 ms as it ships (326 of 1357
  faces read from high), so about 15.4 ms with all of them high: 1.5 ms to win at that view.
- **It has grown:** LEVEL7A's faces got 37,296 bytes of high work RAM at 33102ae (48 rooms) and get
  6,832 now (11 rooms), on an HW_LOG build at both: the program grew 30,448 bytes between them, which
  is all of the loss. That view's rooms need 22 KB. Any more growth takes the rest.
- **What grew:** 17.9 KB of code (near faces 7.7, retail's camera 3.8, debug 2.5, FMV 1.0, the rest
  2.9) and 12.5 KB of buffers and tables (3,328 room vertices 7.7, the stamps page 1.3, sort keys 1.1).
- **Against retail:** the code isn't the problem: retail's is 380 KB and ours 212 KB, and our port of
  its camera 3.8 KB against its 5.4 KB. Buffers are: about 270 KB of data in retail, 570 KB of bss in
  ours. Retail's one room vertex buffer is 48,000 bytes (1,500 of 32 bytes at `06094564`), overwritten
  room by room; ours hold the frame's rooms, 88 KB. Its near faces are 4.9 KB against our 9.0, of which
  2.6 is the old path behind the menu's Near Ours, which a build without the menu can't reach.
- **Test discs read worse than the game:** a build without HW_LOG ends 19,632 bytes lower, which would
  leave LEVEL7A's faces about 26.5 KB (by subtraction, not run).
- **After 2026-11-03** (`gSaveBuffer` gone, the old near path gone, no vertices kept for split corners:
  15 KB; room 103, Near 4096, Texels 1): a test disc gives LEVEL7A's faces 21.8 KB (23 rooms), 16 of the
  view's 26 rooms high, `facesRoomAsm` 16.82 -> 15.89 ms; a build without HW_LOG 41.4 KB (53 rooms), all
  26 high, 15.41 ms. HW_LOG costs a test disc 19.6 KB of this and 0.48 ms at that view.
- **Candidates:** issues 264, 265 and 266.
- **Levers:** 242's reserve (face sets in low work RAM instead, 8-byte room
  faces, the meshes' parts folded into their headers, the draws' limit
  measured in play, the rooms projected in place over the DSP's rotated
  vertices), and the program's biggest buffers (ramaudit lists them:
  OpenLara's `enemiesExtra` 64.5 KB, the frame's commands 56, the vertices
  40, the rooms' rotated vertices 38).

### 381. Animation sounds missing: the boulders roll silently (retail Saturn's data)
*PS1 gap (2026-12-05): the PlayStation's level keeps this data; taken from it (ps1_sounds).*
*Closed 2026-12-01: the packer adds the animation sounds the Saturn's files lost and the sounds their maps left out, from the PlayStation's level (ps1_sounds); the Folly's four-key boulder rumbles in Mednafen (sound 147 in a slot as it rolls), branch psx-sounds.*

*Severity: audible · Confidence: confirmed (both discs' files compared) · Fix: small · Decision: take the PlayStation's?*

- Reported in play: Qualopec's boulder makes no noise rolling down the hall.
- On the PlayStation the boulder's (object 38) two rolling animations play sound 147 three times a roll each. In the Saturn files those animations have no sound commands. Sound 147's sample is still in the Saturn level's sound map.
- Sound commands the Saturn lacks, by level: boulder sound 147 in 3B, 4, 5, 7B, 8A; sound 64 about 10 times in each of 4, 5, 6, 7A, 7B; 66, 67, 68 once in 1, 5, 6, 7A, 7B; 152, 153, 82, 83 in 4; 26 twice in every level. LEVEL8B has a few the PlayStation lacks.
- Fix: at pack time, take each animation's sound commands from the PlayStation's file where the two differ.
- Whole game surveyed 2026-12-01 (every level both discs have: game logic tables and sound): besides the sources (380) and these, the Saturn's sound maps leave out sounds the PlayStation's have samples for: the falling floors' 66-68 in St Francis' Folly, the Colosseum's 58-59, 145 in six levels (3B, 6, 7A, 7B, 10B, 10C), 81 in the Folly, 124 in the Tomb of Tihocan, 92, 93 and 102 in the Obelisk of Khamoon, 150 in Natla's Mines, 151 in Atlantis and the Great Pyramid (the packer prints each as it takes it); the PlayStation's sound map also names 173, 199, 200 and 204 in Natla's Mines with no sample behind them, left out. Lara's handstand climb (animation 159) loses its sound 26 in every level. The doors' sound 64 is missing in 4, 5, 6, 7A and 7B, and the Folly's doors' 82, 83, 152, 153.
- Left as the Saturn has them: sound infos that differ in level, chance or loop mode (Lara's landing 4 at full level against the PlayStation's 40%, 43 and 98's loop mode, 76 played a tenth as often, the lava's 149 and the flame's 150), which read as the Saturn's own mix rather than lost data; and the item, floor data and camera differences (most in the Obelisk of Khamoon and the Sanctuary of the Scion), the Saturn's own level changes that retail's logic (and ours) runs on.

### 380. Every sound source in a level is a copy of its first (retail Saturn's data)
*PS1 gap (2026-12-05): the PlayStation's level keeps this data; taken from it (ps1_sounds).*
*Closed 2026-12-01: the packer takes the PlayStation's sound sources (ps1_sounds in tools/pack_level.py); Lost Valley's rapids play at the gearbox end in Mednafen (loop 80 running at z 98816), branch psx-sounds.*

*Severity: audible · Confidence: confirmed (both discs' files compared) · Fix: small · Decision: take the PlayStation's?*

- Reported in play: Lost Valley's rapids go quiet as Lara walks up the river to the gearbox.
- In `DATA/*.SAT`'s SOUNDFX chunk every entry repeats entry 0: LEVEL3A 10, LEVEL10A 12, LEVEL10B 38, LEVEL10C 8. The PlayStation's `PSXDATA` files have distinct ones: Lost Valley's 10 run the river from z 76288 to 97792 (sound 80, the rapids) and sit at its waterfalls (sound 79). LEVEL10A has 13 there, not 12.
- So retail Saturn hears the rapids only at the far end of the river from the gearbox and never plays the waterfall sound. Retail's SoundEffects (`06014fbc`) plays the table as loaded; this comes from the data, not a run of retail.
- Fix: `pack_level.py` already gets the PSXDATA directory (its 4th argument, for the sounds); it can take the sound sources from there.

### 395. The Colosseum doesn't fade to black at its farthest (to check against retail)
*Closed 2026-12-01: matches retail. The user compared ours, retail Saturn and retail PS1 on the arena floor (room 63, looking along the long side) in Mednafen: retail Saturn shows the same far end, a limit of fogging by VDP1's additive gouraud (bright texels keep their colour to the cut). Tabled.*

*Severity: visible · Confidence: suspected · Fix: unknown*

- Reported 2026-11-30 (playtest): at the Colosseum's extreme distances the picture doesn't fade properly to black.
- Known retail behaviour to compare with: retail Saturn fogs by VDP1's additive gouraud from 12288 to the cut at 20480, so a texel ends as texel - 16 and bright texels stay visible to the cut (memory of 2026-11-02, PS1 vs Saturn draw distance). Check the same view in retail before changing anything.

### 392. A light by the Damocles room's key makes Lara very bright (to check)
*Closed 2026-12-01: not a bug. The key's pedestal has its own full-strength light (8191, radius 2872), and retail Saturn, retail PS1 and ours all light Lara as brightly at the key (the user compared all three in Mednafen).*

*Severity: visible · Confidence: suspected · Fix: unknown*

- Reported 2026-11-30 (playtest, St. Francis' Folly): picking up the key in the Damocles swords' room, a spot light makes Lara very bright. Check it against retail at the same spot (a room light's falloff, as issue 205's overflow, or retail's own look) before calling it a bug.

### 397. Standing on the fallen hammer head throws the camera about, the floor rising every tick
*Closed 2026-12-01: 76c25e1, the handle's item floor removed. Mednafen: Lara put on the head square is pushed off by the head, as retail's head collision does; the floor stays 67, no re-trigger.*

- Left over: with the head poked away (the state the old load bug, 393, left), the second run of the done state turns the square into a wall (retail's AlterFloorHeight does the same), and ours then lifts Lara 32,512 units a tick to the wall's height. Retail is expected to clamp her back (its collision refuses a floor of NO_HEIGHT); not reachable now the head stays, not checked against retail.

*Severity: gameplay · Confidence: confirmed (Mednafen) · Fix: small*

- Reported 2026-12-01 (playtest video): standing on Thor's hammer, the picture jumps between a view from far above the room and one from under Lara, over and over.
- **Retail:** the handle (object 44) has no floor function (its object table: initialise 06022bb0, control 06022c3c, floor and ceiling 0). The raised head square is the sector floor AlterFloorHeight leaves.
- **Ours:** `getItemFloorCeiling` also gave the handle a floor two blocks up on the head's square. The hammer's own trigger is a pad on that square, so Lara standing there re-triggered the handle every tick (retail's TestTriggers re-activates a finished item too), and each run of its done state raised the sector floor two more blocks; the item floor kept her "on the floor" so it never stopped, and the int8 floor wrapped round. Mednafen, the head poked away so she can stand there: the square's floor 67, -127, 51, 43 ... -125, 123, a step every tick.
- **Fix:** the handle's item floor removed, as retail.

### 443. Atlantis can't be saved at a crystal: its save is longer than the file
*Severity: blocks saving in one level · Confidence: confirmed (Mednafen, a Saturn build) · Fix: done, a packed save (branch `bot-blindspots`)*

- Since 2ac568a (2026-11-30, issues 393 and 394) the 18 creatures of Atlantis' pods are saved, as retail does: 210 items, 5,660 bytes, and `SAVE_FILE_BYTES` was 5,120. `osSaveGame` refuses, and the crystal says "The file could not be saved!". The next longest is Palace Midas, 4,104.
- Retail's file is 3,452 bytes for every level (0xD7C, 3,072 of them for items). Read from its item table in Mednafen: Atlantis takes 2,132, as each type saves only what it needs (a pickup 2 bytes, a door 8, a creature 32); ours takes 22 or more for every item.
- Found by `tools/savesweep.py` (host/savetest.h): a save and a load in a fork of the bot's replays, all over the game, and what didn't come back.
- **Fix:** the file holds the save packed (`saturn/savepack.h`), 3,456 bytes, 61 blocks where it took 89. The largest of 1,052 saves over Atlantis packs to 2,988, 468 to spare. A file from before loads as it is, and a save over it writes the new kind.
- Cost: 400 bytes of code, no RAM, nothing in a frame. Saving in Atlantis packs in 14 vblanks (Mednafen), loading unpacks in under 1.
- Mednafen, the finished build: saved at Atlantis' last crystal and loaded; a 5,120-byte Vilcabamba file loaded.

### 444. After a load: rolling blocks' floors, used puzzle holes, one-time cameras, dying creatures, blocks taken away, creatures' floors
*Severity: a creature in a wall, reading memory past the level's path data, at worst · Confidence: confirmed (the host's saves, retail's code) · Fix: done, on main (2026-12-22)*

- Rolling blocks (Qualopec room 27, Folly room 25) left their raised floor where the level has them: `MovingBlock::load` moves it, as retail's 0602c5ac (AlterFloorHeight 0x800 either side of the position).
- Used puzzle holes came back empty: `PuzzleHole::load`, as retail's +4 to the type.
- Cameras that look once looked again: their flags are saved after the items, as retail's.
- A creature saved as it died stood frozen halfway (`Enemy::activate` refused it): now only `trigger()` refuses the dead. One dead in the water takes no slot from the living.
- An item of the level taken away for good (Natla's Mines' block 47) freed its slot, an effect took it, and a save then put the block back at the effect's place: `ItemObj::remove` keeps the slot, as retail's KillItem (0601a764).
- Every item kept the floor height of its start in the level: a gorilla of Palace Midas saved in the middle of a step "climbed" from it on its first tick, into a wall with no path box, and the host stopped on a read past the zones. `gameLoad` reads the floor under each once all are in place, as retail's 0602c5ac does.
- 4,017 saves loaded and played on a tick, over every level: none of these left, no crash. Known and left: Folly's crocodile 74 comes back in its water form and turns to its land form (retail doesn't save the type either), a lightning's and a sword's own timing, and Atlantis' double, once fallen, mirrors Lara again after a load, as in retail, whose save has no word of it.

### 455. Items taken are back after "Current Position"
*Severity: a second relic, cog or key in the inventory, nothing lost · Confidence: confirmed (the user on the Saturn, the host's saves, retail's code) · Fix: done, on main (2026-12-22)*

- An item taken turns invisible and leaves its room's list (`Pickup::collide`). Where its sector has a pickup trigger, the trigger then makes it inactive (`Pickup::use`), so that it runs once, and only the list keeps the item away. `ItemObj::load` puts every item back on its room's list: such an item was there to take again after each load, with the inventory still holding the first.
- 14 items in six levels: Obelisk of Khamoon's four relics, Lost Valley's three cogs, Qualopec's scion, a key in Folly, three in the Cistern, and the Sanctuary's uzi clips and scarab. In the game since the vendored core. A level started from the list was never touched by it.
- **Fix:** `Pickup::load` takes one saved inactive off its room's list, as retail's load does (0602c5ac at 0602ca00: PickUpCollision and a status of 2, then RemoveDrawnItem). Retail leaves the scions out, whose collision is another; ours takes them too. A save from before loads right; a second item already taken stays in the inventory.
- Cost: 48 bytes of code, no other RAM, nothing in a frame.
- Checked: 348 saves loaded over the six levels on the host, none of the 14 back; Mednafen, the release's program in the Obelisk: a relic taken, saved, Lara killed, "Current Position" loaded, 2 relics before the fix and 1 with it, also from a save the old program wrote. The level's own row starts afresh, none held.
- The save sweep compared each item's fields, not whether its room lists it: "there" in host/savetest.h does (branch `save-reload-check`).

### 459. A cutscene's camera starts where the last level left its count
*Severity: visible, and the scene ends early · Confidence: confirmed (the host, all four cutscenes; Mednafen, CUT1) · Fix: on main (2026-12-23, Alan's OK), not run on the Saturn*

- A cutscene uses Lara's own camera, and `Camera::initCinematic` didn't reset its `timer`, the camera frame shown. It went on from her last camera trigger's time: on the bot's route 60 frames in after Qualopec, -1 after Tihocan (the 16 bytes before the list read as a camera), 2 after the Mines, 90 after Atlantis. Another route can leave another count.
- **Effect:** the camera's cuts run that far ahead of the actors and the sound, and the scene, which ends with its camera's last frame, ends that much early. After Qualopec: at 51.3 s, where the track's last words are at 52.5 to 53 s (issue 382).
- Mednafen, the release's program, the count put at 60 as the bot's Qualopec leaves it: at the same camera frame the actors stand as in retail's pictures (`build/cutcmp/retailB_*`, seven frames from 260 to 1400) with the fix, 2 s behind without; the camera's last frame comes at 53.3 s and 51.3 s.
- **Fix:** the count set to 0 as a cutscene starts.
- Found by the host's logic built with GCC's address and undefined-behaviour checks (`host/sanitize.sh`): an overflow in the view's scale from a camera frame that was none.

### 460. The bang of a bursting body part is lost
*Severity: audible · Confidence: confirmed (the host) · Fix: on main (2026-12-23, Alan's OK), not run on the Saturn*

- A sound that isn't a loop keeps the address of its place while it plays, and its level and pan follow it every tick (`soundSlotsUpdate`). `BodyPart::burst` gave it a local variable's address, gone as the function returns: level and pan came from whatever lay there after. On the host it read as out of hearing and the bang was stopped in the tick it started. In 7B, 8B, 8C, 10B and 10C on the bot's route. What the Saturn's stack holds there isn't looked at.
- **Fix:** the sound plays from the explosion the piece becomes. All 15 levels play the same tick for tick.
- Found by the same check, clean on all 15 levels with both fixes.
- 2026-12-23: the same mummy (Obelisk, item 70) killed on the PlayStation in Mednafen bangs for a bit under 3 s, as ours does with the fix (levels of the recordings compared). Retail Saturn (`0603202c`) and the PS1 (`0x8004cb74`) both play sound 104 there. The bang likely went silent with 76575ee (2026-11-19), when sounds began to follow their place's address: read from the history, not tried.

### 457. "Current Position" counts the level played as finished: its statistics come up
*Severity: a screen that shouldn't be there · Confidence: confirmed (the host, every level; Mednafen) · Fix: done, on main (2026-12-22)*

- `nextLevel` takes any level past this one for the level's end, and `LVL_LOAD`, the passport's "Current Position", is past them all: the statistics are due after every load picked in play (since 7cf974a, 2026-11-17, issue 163).
- In Natla's Mines, whose statistics come before its cutscene, they come up in front of the load itself, which follows once they are put away. In every level they are still due after it, and "Exit to Title" shows them first. Loaded from the title, it doesn't happen.
- **Fix:** `nextLevel` leaves `LVL_LOAD` out. One compare as a level ends or loads, nothing in a frame.
- Found by `tools/savesweep.py death` (host/deathtest.h): a save, random play, a death, then each row of the passport.
- Checked: on the host, 443 spots over every level, no menu in front of a load, none due after it. Mednafen, the release's program: the Obelisk, a load then "Exit to Title", the statistics without the fix and the title with it; a load in the Mines goes straight in; a level's end still shows its statistics, then "Save Game?".
- Left as it is: the Great Pyramid's Scion, shot, is back whole after a load. Its hit points aren't saved, nor in the PC game's code (TR1X's SetupScion3 saves its flags alone). Retail's own load not read for it.

### 451. Lost Valley: Lara freezes in mid-slide on a slope beside another
*Severity: she hangs on the slope, the slide starting again every tick · Confidence: confirmed (retail played beside the host) · Fix: done, on main (2026-12-22)*

- Room 35, sliding at 29797, 1279, 9676: where one steep slope meets the next, the slide took the next for a wall (`cinfo.stopOnSlant`), was put back, stopped and started again, tick after tick. Retail slides on, turning to the new slope's way.
- Retail's LaraSlideSlope (0601d658) sets none of the collision's slope flags (+0x68), as walk, run, roll and the rest do; `c_slide` set it since OpenLara. The other handlers' flags read beside retail's: none other differs in what it does.
- **Fix:** the line removed. The 2,400 random ticks that found it now run as retail to the last. Every level's own route plays as before.
- Found by `tools/retailmonkey.py`: random play off the bot's route, on the host and on retail, tick for tick.

### 452. Walk pressed in the middle of a turn: Lara turns further than in retail
*Severity: some degrees of turn · Confidence: confirmed (retail played beside the host) · Fix: done, on main (2026-12-22)*

- Turning on the spot past the slow turn's speed, with walk then pressed: retail's LaraAsTurnR and LaraAsTurnL (0601b5e8, 0601b66c) hold the turn to 4 degrees a tick at once. Ours held it only while no other state was asked for, and the fast turn had been the tick before, so the turn went on at its speed: 945 where retail turned 364, and three ticks to end where retail took one.
- **Fix:** the speed is held whenever the fast turn isn't asked for on this tick, as retail. The 2,400 random ticks that found it (Colosseum) run as retail to the last. Every level's own route plays as before.

### 394. After a load, everything that was moving stands frozen (creatures, traps, doors)
*Closed 2026-11-30: 2ac568a, gameLoad clears ITEM_FLAG_ACTIVE before activate(). Mednafen: after a load at the Caves crystal the active list holds the two woken wolves and the crystal again.*

*Severity: gameplay · Confidence: confirmed (code) · Fix: small*

- Reported 2026-11-30 (playtest, St. Francis' Folly): after loading a save, the lion at the bottom of the tall room stood still with no AI.
- **Ours:** a load restores each item's flags, ITEM_FLAG_ACTIVE among them, then calls `activate()` for the active ones. Since 9615207 (2026-11-17) `activate()` returns at once when that flag is set (so an item can't go on the list twice), so nothing went back on the active list. A creature got its AI slot but never ran.
- **Fix:** clear the flag before `activate()` in `gameLoad`.

### 393. After a load, Thor's hammer head is gone, and the creatures in pods and statues can be lost
*Closed 2026-11-30: 2ac568a, gLevelItemsCount (retail's level_item_count) holds the hammer head and the pod and statue creatures; save and load use it.*

*Severity: gameplay · Confidence: confirmed (code) · Fix: small*

- Reported 2026-11-30 (playtest, St. Francis' Folly): the fallen hammer head was invisible, but Lara bumped into it.
- **Retail:** InitialiseThorsHandle (`06022bb0`), InitialisePod (`060321e8`) and InitialiseStatue (`06032454`) each add their item after the level's and count it in level_item_count (`06062804 += 1`), so a save holds it and a load restores it (TR1X: the head saves its flags and animation).
- **Ours:** the head and the hidden creatures took slots past `level.itemsCount`. A save skipped them, and a load put their slots back on the free list. The next effect (a gunshot, a splash) took the head's slot, and the head was never posed fallen again (the handle, done, no longer runs). What was left was the handle's raised floor: a block with nothing drawn on it. A pod or statue could wake an effect in its creature's place.
- **Fix:** `gLevelItemsCount`, retail's count: these spawns add to it, and save and load use it.

### 391. Deaths leave Lara's health off retail's: a fast dive's landing, long falls, lava and traps
*Closed 2026-11-30: git log: "GAME OVER a tick later, as retail's: the tick it comes due plays out". Each death sets her health as retail's does; the death state's collision sets health and air to -1.*

- **A fast dive that lands too fast:** retail's ColFastDive (0601d494) takes no health and tests no triggers. It only sets her goal to the death state, whose collision (LaraColDeath, 0601c8e4) then sets health and air to -1. Ours took 1000 health on landing, so:
  - her death count started a tick or two before retail's;
  - landing in lava, she was already at 0, so the lava didn't burn her: no flames, and none of their random numbers.
- **Lava:** retail's LavaBurn (060308b0) burns her at 0 health too, and sets -1. Ours skipped 0 and took 1000.
- **A long fall:** past 14 over the safe speed, retail's LaraLandedBad (0601e62c) sets -1. Ours took 1000, so she showed -525 for a tick.
- **Traps:** ours set 0 for every trap death. Retail's spikes (0602f868) leave the last hit's result. Its boulder (0602f590) and Thor's hammer (06022c3c) set -1.

*Severity: subtle (the fast dive and lava change a playthrough after a death; the rest show for a tick) · Confidence: confirmed (retail runs, no bubbles) · Fix: trivial*

- **Found 2026-11-30** in the restarted Great Pyramid of issue 390's runs, at the bottom of its lava shaft (room 5). A long fall there showed -525 against retail's -1. A swan dive there had ours at 0 with no flames.
- With the fixes, both deaths matched retail on every tick to their GAME OVER. The trap deaths were read from retail's code, not played.

### 390. GAME OVER comes up a tick before retail's, so after a death the seed parts from retail's
*Closed 2026-11-30: git log: "GAME OVER a tick later, as retail's: the tick it comes due plays out". Lara's update tests the ticks dead before this one, as retail's ControlPhase does when a tick starts. A demo is unchanged: retail ends one at once.*

- Retail's ControlPhase (0600f66c) tests Lara's death count as a tick starts: over 300, or over 60 with a button held. The count is the ticks she has been dead before this one (LaraControl, 06020144, adds this tick's later). When the test first passes it sets a flag (06060ca4 = -1) and plays the tick. The next tick it opens GAME OVER's passport and plays nothing. TRX does the same (g_OverlayFlag 2).
- Ours counted the tick she was in. So GAME OVER came a tick early: with no button, ours played 301 ticks of her death and retail 302; with a button held, 61 and 62.
- That last tick draws random numbers, and the seed carries on through Restart Level or Load Game. So after any death, the rest of a playthrough parted from retail's. This was the "last tick of a retail run where Lara is dead: seed differs" seen three times on 2026-11-28.

*Severity: subtle · Confidence: confirmed (retail runs in Mednafen, no bubbles; Lara and the seed every tick) · Fix: trivial*

- **Found 2026-11-30** with a death made for the test (the bot never dies). The no-bubbles chain was cut in the Great Pyramid's last hall with Lara at 100 health. Natla's shot kills her (host tick 1,081,824).
- Before the fix: retail matched to the tick ours brought up GAME OVER. Retail's next record had played one more dead tick; its seed (7284ec69) is the one the fixed host stops at.
- After the fix, retail matched on every tick in two runs: no button (GAME OVER after the 302nd dead tick) and a button held from the 55th (after the 62nd). Both then chose Restart Level. The restarted Great Pyramid kept retail's seed and played alike: about 400 ticks to a long fall into the lava shaft, and in a third run a swan dive into it, each to its own GAME OVER (with issue 391).
- Two things in the retail check, not in the game, came out of it:
  - Retail reads the pad once in the ControlPhase where it opens GAME OVER, and plays no tick there. tools/retailrun.py now spends a table entry on that read.
  - Retail's backup memory holds a saved game from the runs. Its GAME OVER passport opens on Load Game, where the host's, with no save, opens on Restart Level. The host now remembers a save once one is made; the test host started with one.
- With 391, both bot chains' host records are unchanged (Lara never dies in them), and so are both attract demos. The code grew 16 bytes; the level arena is the same 345,424 bytes.

### 388. Natla in flight finds her way's next spot every tick, so as she drops out of fly mode she turns off retail's line
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". Natla finds her next spot with her mood calls (findWaypoint after each updateMood) and turns with updateNavigation(true).*

- Retail's NatlaControl (0602500c) finds her next spot only inside CreatureMood: as fly mode ends, with the ground's settings, before it sets the air's; and not at all while she flies with fly mode off, where she turns toward the spot found last.
- Ours found it at the turn, every tick, with whatever settings were last set: as fly mode ended that was the air's.
- So the tick fly mode ended ours turned her 455 units off retail's heading, and kept off it. 58 ticks later ours could see Lara, and drew her landing chance (a random number), where retail's couldn't.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; Natla recorded tick by tick on both) · Fix: trivial*

- **Found 2026-11-30** in the Great Pyramid's last hall (host tick 1,081,697): the seed parted with Lara standing still; Natla's heading had parted 58 ticks before.
- With the fix the rest of the retail record (to Lara's death there, from a route made before the fix) matches. Only the Pyramid has Natla.

### 387. The swinging blade hurts Lara the tick it touches her, a tick before retail's
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". The blade's collision marks the touch; its update takes the 100 and splashes the blood with retail's numbers.*

- Retail's TrapCollision (0600ed5c) only marks the touch on a working trap. BladeControl (0602fb88) takes the 100 at the blade's next update, then draws her blood's four random numbers: across, along, the height, the turn, each divided toward zero.
- Ours took the 100 in the collision itself, in the touching tick, and drew the blood's numbers in another order (the height second) with other sums (rounded down, its height 256 up plus a 64th of a number where retail's is a 44th).
- So Lara's health dropped a tick early, and the blood splashed elsewhere.

*Severity: subtle · Confidence: confirmed (retail run in Mednafen with no bubbles; retail's code read) · Fix: trivial*

- **Found 2026-11-30** in the Great Pyramid's blade passage (room 25, host tick 1,072,543): ours lost 100 a tick before retail's.
- Now as retail's, the dart's pattern (315). The chains before the Pyramid are unchanged: the bot is never cut by a blade before it.

### 386. A lightning emitter can start with a strike on from the last level's item in its slot
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". ItemObj's constructor clears aggression; the retail check puts the earthquake's stomp on a control number in both (QUAKE_LOGIC).*

- Retail's InitialiseLightning clears its strike flag (onstate) and sets its count to 1.
- Ours kept the flag in the item's aggression, which nothing cleared for an object, so it held whatever the slot's last item left there.
- In the Great Pyramid the Scion's lightning, woken as the Scion bursts, began by ending a strike: no first bolt, then the pause of 35 to 80 ticks. Retail's strikes at once.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; retail's random numbers listed for the tick) · Fix: trivial*

- **Found 2026-11-30** a tick after 385 (host tick 1,059,598): retail drew the strike's six random numbers, ours the pause's one.
- Every item now starts with aggression 0. The chains before the Pyramid are unchanged.
- The earthquake there tests its stomp on a draw random number, which retail's lightning, drawn, takes too: retail's stomps (and the camera's shake after) can't come at the host's ticks. The retail check now puts that test on a control random number in both, as it does without bubbles (tools/retailrun.py --no-bubbles, QUAKE_LOGIC). The game keeps retail's draw number.

### 385. The Great Pyramid's Scion, shot, bursts every tick while Lara stands on a trigger, and at the end frees its level slot
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". Scion3 counts in its own static, leaves its room's list as it is shot, stops at 90 without freeing its slot, and draws its burst's numbers once it has the effect.*

- Retail's Scion3Control (06026640) counts the ticks since it was shot in its own static, bursts every 10th, and at 90 only stops (RemoveActiveItem). As it is shot it also leaves its room's list (RemoveDrawnItem).
- Ours counted in the item's timer, which a trigger sets for an item that isn't a creature. With Lara on a trigger naming it, the count went back to 0 every tick: a burst, and its own trigger again, every tick.
- And at 90 ours freed the slot, a level item's, for the next effect: a trigger naming it could then put one slot on the active list twice (the host hung there).
- Its three random numbers were also drawn before it had an effect; retail's come once it has one.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; retail's random numbers listed for the tick) · Fix: trivial*

- **Found 2026-11-30** where Lara shoots the Scion (room 50, host tick 1,059,598): ours drew three random numbers more each tick, the burst's.
- Now as retail's. The chains before the Pyramid are unchanged.

### 384. A lava blob, a shard, a body part, a bolt or a flame hits Lara up to 100 units below her feet
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". itemNearLara takes her height to her feet, as retail Saturn's.*

- Retail Saturn's ItemNearLara (06014f30) takes a point within her height only: from her top to her feet. The PC's (and TRX's) reaches 100 units below her feet; ours had that.
- So a blob of lava falling past a jumping Lara's feet burned her for 10 in ours and missed in retail.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; retail's code read) · Fix: trivial*

- **Found 2026-11-30** in the Great Pyramid's lava hall (room 18, host tick 1,051,288): ours took 10 health mid-jump, retail's none.
- The same test serves the creatures' shards and rockets, a burst creature's parts, the lightning and the flames. The chains before the Pyramid are unchanged.

### 383. The torso falls a quarter step a tick faster than retail's, so it lands 4 ticks early
*Closed 2026-11-30: git log: "The Great Pyramid plays as retail's: torso, Scion, lightning, blade, Natla, hits at her feet". Adam::animate: falling, AnimateItem only, and it lands in that tick on the floor CreatureAnimation last left it (Enemy::animate is the creature's whole move).*

- Retail's AbortionControl (06024b34) runs AnimateItem alone while the torso falls (state 9), not CreatureAnimation, and lands it in the same tick it passes the floor CreatureAnimation last left it.
- Ours ran the creature's whole move in the fall too: its step down, a quarter step (64) a tick, came on top of the fall.
- So ours landed 4 ticks early, walked 4 ticks early and chose its first swipe (a random number) 4 ticks before retail's.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; the torso recorded tick by tick on both) · Fix: trivial*

- **Found 2026-11-30** at the Great Pyramid's start (host tick 1,037,388): the seed parted with Lara alike. Both torsos fell alike until the fall animation; there retail's fell 134 units a tick and ours 198.
- With the fix its whole fight matches retail's, 14,000 ticks. The chains before the Pyramid are unchanged.

### 378. A dart's smoke lasts 3 ticks in Atlantis, where retail's lasts 21 from an earlier level's sprite count
*Closed 2026-12-14: the PS1's taken (the user's call): Atlantis gets the dart puff's 7 pictures, copied at pack time from the Great Pyramid's file (`sprites 160 LEVEL10C` in saturn/ps1_gaps/LEVEL10B.txt, pack_level.py borrow_sprites), so its puff shows and lasts 21 ticks as in the other dart levels and on retail. The retail runs now set retail's object 160 to 7 pictures as Atlantis comes (tools/retailrun.py SMOKE_LEVELS), its count there after Tihocan. The bot's Atlantis run parts from the old one about 79,000 ticks in (both die in room 55 at the same route line, before and after: the route needs a pass).*
*2026-12-14: Caves, Vilcabamba, Qualopec, Tihocan and the Great Pyramid carry the puff's 7 pictures (sequence 160); Atlantis, with 3 dart traps, is the only dart level without. A test pack copied the Great Pyramid's in (scratchpad pack378.py): pictures in ../trs_shapes build/ps1compare/378_dart_puff.png.*
*PS1 gap (2026-12-05): the PS1's Atlantis has the dart puff's sprite (type 160, 7 frames); the Saturn's file lacks it. The packer could take it.*
*Closed 2026-11-29: kept ours (the user's call): no smoke in Atlantis, which lays out no smoke pictures. The retail runs clear retail's object 160 as Atlantis comes (NO_SMOKE_LEVELS in tools/retailrun.py); only Atlantis has dart traps and no smoke pictures.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen with no bubbles and a 400-slot host; retail's object table read from a state) · Fix: small · Decision: copy retail's stale count?*

- Retail's dart smoke (object 160, its control 06030608) steps a frame every 3 ticks and is gone when its frame passes the object's sprite count.
- Atlantis lays out no smoke sprites, and retail's object table isn't cleared between levels: in Atlantis object 160 still reads 7 sprites (from index 44, where Atlantis keeps its lava blobs). So retail's smoke lives 21 ticks and draws lava frames.
- Ours finds no smoke sprites and removes it at its first frame step, 3 ticks on.
- **Found 2026-11-29** in Atlantis's room 93 (host tick 1,014,446). With the effects full, retail's smoke held a slot ours had freed, so ours made one lava blob more than retail that tick and the seeds parted.
- What shows: nothing in play (the smoke is near invisible either way). It matters only while the effects are full (issue 374).
- Suggested: keep ours (the count is stale data from whichever level last had smoke). For the retail check, retail's object 160 can be patched to no sprites from Atlantis on, as the bubbles are.
- **Seen 2026-11-29:** retail's run of the bot's game shows the puff as an orange lava-blob flame over the trap for a moment (room 93, host tick 1,014,466; its effect list at 1,014,460 had object 160 at the dart's start point, 64000 -10752 56220). Started from the title straight into Atlantis, retail's object 160 reads 0 sprites (state build/retail_spots/dart378/spot.mc0), so that retail draws no puff, as ours.

### 316. Darts from an emitter facing +x start at the emitter, not 412 behind it
*Closed 2026-11-29: kept ours (the user's call, as PC TR1 and TRX): darts come out of the hole whichever way the trap faces. The retail runs keep patching retail's 0x3FEC test to 0x4000 (PATCHES in tools/retailrun.py).*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen) · Fix: trivial · Decision: keep or copy*

- **Found 2026-11-20** by the playtest bot's Caves run played by retail (tools/retailrun.py): at Lara's tick 427 retail's dart was 412 units further along than ours.
- **Retail's DartEmitterControl (`060302e4`)** places the dart by the emitter's facing: 0xC000 x +412, 0x8000 z +412, 0 z -412, and for +x it tests 0x3FEC (`0603047c`), not 0x4000. Every +x emitter in the data faces 0x4000, so its darts start at the emitter itself, 412 nearer Lara than the other three facings' darts.
- **Ours, PC TR1 and TRX** (`TRX/src/trx/game/objects/traps/dart_emitter.c`, `case DEG_90: x = -412`) start them 412 behind the emitter, as the other facings.
- The retail runs patch the test to 0x4000 (PATCHES in tools/retailrun.py) so they can follow on. The user's call: keep ours (PC, TRX) or copy the Saturn's.
- **What shows (2026-11-29, the Caves' dart corridor in both games from the bot's run):** an emitter sits in the middle of the floor square in front of its hole, so ours' darts and their puffs come out 100 units in front of the hole; retail's +x darts and puffs appear 512 out, in mid-air.

### 374. Effects share the 256 item slots, so Atlantis's lava stops at 30 blobs where retail's goes on to 100 effects
*Closed 2026-11-29: git log: "Room for retail's 100 effects in every level: 320 item slots, no lava guard". MAX_ITEMS 320 (+4,864 bytes of bss, code -16; Atlantis's most at once in the bot's whole game was 314, the tightest level arena now the Colosseum's 41.6 KB spare); the lava emitter's 16-free guard gone. Atlantis's lava at the ledge, Mednafen: 72 to 90 blobs, as retail's 64 to 85; render 8.7 -> 10.5 ms there, 30 fps. The Great Pyramid's opening walk now ignores the great mutant (the seed reaches it differently).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles) · Fix: trivial · Decision: 5 KB of high work RAM*

- Retail keeps items (256 of 72 bytes) and effects (100 of 40) apart. Ours makes effects from the item pool (`items[MAX_ITEMS]`, 256 of 76 bytes, high work RAM at 0x0604797c), with retail's limit of 100 effects on top (issue 367).
- Atlantis lays out 192 items and its eggs make 18 creatures more, so 210 slots are taken and effects stop at 46.
- The lava emitter also stops while 16 or fewer slots are free (OpenLara's guard, to keep room for what the game spawns; retail's emitter has none, its effects having their own pool). In Atlantis that is at 30 blobs.
- **Found 2026-11-29** by the bot's Atlantis route played by retail (host tick 946,441): three lava emitters near room 6 bring the free slots down to the guard's 16, at 30 blobs. Ours stops making them; retail's go on at three a tick. (A 310-slot host parts the same way at 84 blobs, host tick 946,574.)
  - What shows: fewer lava blobs while the pool is full, so fewer to dodge. The game's seed parts from retail's there, and the creatures after it act differently.
  - Every other level fits: the most items anywhere else is the Colosseum's 134, which leaves 122.
  - **Seen in both games 2026-11-29**, Lara on the ledge into the lava room (corridor room 6 at 59904 10240 41700, heading 0xF000), the three emitters on: ours 28 to 30 effects even at a fresh level start (210 slots taken from the start); a 330-slot test build (`OPT="-Os -DMAX_ITEMS=330"`) 75 to 90; retail 64 to 85.
- **The fix:** the guard dropped (the 100-effect limit does its work) and enough slots for Atlantis's items, what its creatures drop, and 100 effects.
  - 326 slots isn't enough: a 326-slot host parted from retail again at host tick 1,014,444, when a drop had made Atlantis's items 211 and the guard bit at 95 effects.
  - Sizing it: Atlantis's 210 items, plus what its creatures drop (not counted yet; 211 at that tick), plus 100 effects: a little over 310 slots, about 4 to 5 KB more of high work RAM, so that much less level arena (now 351,392 bytes, the Cistern's faces at its top). The exact number needs the most items any level reaches with every drop out.
  - **Measured 2026-11-29** (tools/ramaudit.py, shipping build, Mednafen): every level places all its ranked rooms' faces in high RAM; the least left over is the Colosseum's 46.4 KB (Atlantis 50.3, the Cistern 70.5), so 330 slots (+5,624 bytes) moves no faces. At the lava ledge (lavaperf.py in the session scratchpad, Mednafen), 330 slots: 80 blobs against 29, the master's render 8.72 -> 10.53 ms a frame, VDP1 18.97 -> 19.22 ms, 30 fps in both. Not measured on the Saturn.
  - `MAX_ITEMS` can now be set per build: `HOST_ITEMS=400 HOST_OUT=build/hostbig sh host/build.sh` makes a 400-slot host (the guard never bites), which the retail check of Atlantis and the Pyramid uses until this is decided.

### 377. An exploding creature's parts start without its head and neck turns
*Closed 2026-11-29: git log: "An exploding creature's parts start with its head and neck turns, as retail's". explodingDeath applies the extra angles at flagged bones, as getJoint does.*

- Retail's ExplodingDeath (06031c64) walks the creature's bones as its drawing does: at a bone flagged for a turn it applies the creature's head and neck angles from its AI data, then takes the next mesh's place.
- Ours walked the bones without them, so every part past a turned neck started some units off retail's.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles and a 326-slot host; the effects listed from retail's memory) · Fix: trivial*

- **Found 2026-11-29** in Atlantis's fleshy ramp room (host tick 1,008,734). A shooting mutant burst; one damaging part started (7, 8, 23) units from retail's and hit the floor a tick later. Its explosion outlived retail's by a tick, so with the effects full one lava blob fewer was made.
  - Forty ticks on, Lara's health and position parted from retail's.
- With the fix that part starts where retail's does. The whole old chain's host records are unchanged; the bot's final chain changes in Atlantis (host tick 977,352).

### 376. A closed door leaves its sectors open while Lara is within 2 sectors of it, where retail's shuts them
*Closed 2026-11-29: git log: "A closed door shuts its sectors whoever is near, as retail's". Door::action shuts them unless Lara stands on one of the door's tiles on its floor (TRX's guard), not within 2 sectors (TR1X 2.0's rule).*

- Retail's DoorControl (06025e94) shuts a closed door's four sectors every tick, whoever is near.
- Ours skipped that while Lara was within 2 sectors. The rule is TR1X 2.0's (its LaraDoorCollision), taken for retail's when the audit read TR1X (issue 122). Current TRX keeps only its point: a door doesn't shut on the tile Lara stands on, or she'd be inside the wall.
- So near a door that had just closed, ours let Lara walk into its sector where retail's front probe meets the wall.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles and a 326-slot host) · Fix: trivial*

- **Found 2026-11-29** in Atlantis's pillar room (room 42, host tick 1,001,989). Door 95 was closed in both. Retail stopped Lara walking at the sector beside it; ours turned her 5° off the corner's side wall and walked on.
- Now retail's rule, with TRX's guard: no shut while Lara stands on one of the door's tiles on its floor. Our Lara then stops as retail's does. The old chain's and the final chain's host records are unchanged (only the no-bubbles chain meets the case).

### 375. An exploding creature draws a random number for a body part the full effects can't make
*Closed 2026-11-29: git log: "An exploding creature draws a part's numbers once it has an effect, as retail's". explodingDeath adds the part with no turn and draws its turn, speed and fall after.*

- Retail's ExplodingDeath (06031c64) draws a part's turn, speed and fall only once CreateEffect gave it an effect.
- Ours drew the turn first, for the part's add, so each part past the effects' 100 took one random number retail doesn't.

*Severity: subtle · Confidence: confirmed (retail run in Mednafen with no bubbles and a 326-slot host) · Fix: trivial*

- **Found 2026-11-29** in Atlantis's lava rooms (host tick 946,958): a mutant burst into 26 parts and the first 17 filled the effects to 100. Both made those 17; ours then drew once for each of the other 9.
- The same shape as the lava emitter's draws (issue 367). The whole old chain's host records are unchanged; the bot's new chain changes in Atlantis (host tick 947,172), where an explosion meets the full effects too.

### 373. A winged mutant just taken off finds its way in the air, where retail's still takes the ground's
*Closed 2026-11-29: git log: "A winged mutant out of fly mode finds its way on the ground's settings, as retail's". Mutant::update finds the waypoint before air() when flying out of fly mode, and only turns after.*

- Retail's FlyerControl (06030ffc) sets the ground's path settings each tick. Flying but out of fly mode, it calls CreatureMood (0600a0fc) on them, then sets the air's (fly 32) for CreatureAnimation.
  - CreatureMood holds the way's search and its next spot (CalculateTarget), so that spot is the ground's and the flyer keeps its height.
- Ours ran the mood first but searched the way after the air's settings, so the flyer climbed toward Lara 32 a tick and turned.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; the flyer read from retail's memory tick by tick) · Fix: small*

- **Found 2026-11-29** by the bot's Atlantis route played by retail (host tick 939,715). A flyer hatched in room 9 took off; ours rose and turned while retail's flew on level and straight.
  - Twelve ticks later the seeds parted (host tick 939,727): retail drew 5 random numbers that tick, ours 1.
- With the fix, that flyer matches retail's on every tick of its life (5,260 ticks). The whole old chain's host records are unchanged.

### 372. Lara's double draws a random number as Atlantis starts, where retail's draws none
*Closed 2026-11-29: git log: "Lara's double takes no random turn as Atlantis starts, as retail's". The Enemy constructor's turn skips the double as it skips the mummy.*

- Retail's InitialiseCreature (06009900) turns a creature by a random amount as its level starts. Lara's double has its own InitialiseEvilLara (06020e54), which only takes Lara's meshes, as the mummy has its own (06031b68).
- Ours drew for every creature but the mummy, so Atlantis started one random number on from retail's.

*Severity: subtle · Confidence: confirmed (retail run in Mednafen with no bubbles; retail's object table read for each creature's initialise) · Fix: trivial*

- **Found 2026-11-29** by the bot's run into Atlantis played by retail (host tick 934,128). From the Mines' last tick to Atlantis's first, retail drew 53 random numbers and ours 54.
  - Ours were 20 for the Mines' lava emitters' last particles and 34 for Atlantis's creatures; Atlantis has 33 creatures and the double.
- Every other creature's initialise in retail's object table calls InitialiseCreature: the wolf, both mutant shooters, the skater and Mr T through their own.

### 371. A wall push leans Larson, Pierre, the cowboy and Mr T further, where retail's straightens them
*Closed 2026-11-29: git log: "A wall push straightens the people's lean, as retail's". Only the wolf, the lions and the raptor lean further against a wall; Larson, Pierre, the cowboy and Mr T lean half their turn rounded toward zero.*

- Retail's people (Larson 06028a58, Pierre 06028ef0, the cowboy 06029fa8, Mr T 0602a558) lean by half their turn, rounded toward zero, with their own CreatureTilt call, and pass a lean of 0 to CreatureAnimation (0600b000).
  - A wall's push there leans the creature by twice the lean passed: 0, so back toward upright.
- Only the wolf, the lions and the raptor pass their lean on. Ours doubled every creature's lean against a wall, and halved the people's turn rounding down.
- The lean turns the creature's spheres, so Lara's shots hit or miss by it.

*Severity: visible · Confidence: confirmed (retail run in Mednafen with no bubbles; the cowboy's item read from retail's memory) · Fix: trivial*

- **Found 2026-11-29** by the bot's Natla's Mines route played by retail (host tick 879,140): the cowboy, running and turning along a wall, leaned -1,638 in retail and -2,730 in ours.
  - Lara's left pistol hit retail's and missed ours. Retail's died one hit sooner, and its death skipped a mood draw ours made (host tick 880,019).
- With the fix, the cowboy's health and lean match retail's on every tick of the fight. The whole old chain's host records are unchanged (the case first comes up there).

### 370. A landing takes the collision's floor, so Lara dropping under a shut trapdoor over lava lands on it alive
*Closed 2026-11-29: git log: "A landing finds the floor under her feet, as retail's LaraLandedBad". c_checkLanding takes the sector under her feet, objects from her head's height, and that floor's triggers; the Mines route pulls up from the trapdoor's hang.*

- Retail's LaraLandedBad (0601e62c) finds the floor anew: the sector under her feet (GetFloor at her y), its height with objects taken from her head's height (GetHeight at y - 762), and that floor's triggers (TestTriggers on what GetHeight found).
- Ours took the collision's middle floor and its trigger. A shut trapdoor at her hands' height is in the collision's probe but not over her head, so ours stood her on it where retail tests the lava under it and burns her.

*Severity: game-changing · Confidence: confirmed (retail run in Mednafen with no bubbles on either side; Lara read tick by tick) · Fix: small*

- **Found 2026-11-29** by the bot's Natla's Mines route played by retail (host tick 873,690, room 103). For secret 1 the route slid her backwards to hang at the trapdoor's edge and let go once it shut.
  - Both snapped her up 874 units onto the trapdoor. Retail's health went to -1 that tick and she died in the lava's flames; ours stood up.
- Stella's walkthrough has her **pull up** from that hang ("Pull up and the trapdoor will close again so Lara can stand on it"). The route now does.
- With the fix, every host record of the bot's whole chain is unchanged up to that tick.

### 369. Dead Lara's collision takes slopes as walls, so her body is pushed off a slope retail's lies on
*Closed 2026-11-29: git log: "Dead Lara's collision takes no slope as a wall, as retail's". STATE_DEATH's collision sets the default's gaps without stopOnSlant.*

- Retail's ColDeath (0601c8e4) sets the default's gaps (384 up and down, no ceiling) and a 400 radius, and leaves slopes_are_walls and slopes_are_pits off, as LaraAboveWater cleared them.
- Ours called c_default, which also makes slopes walls (stopOnSlant).

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara read tick by tick after a fatal fall) · Fix: trivial*

- **Found 2026-11-28** by a Sanctuary route variant played by retail (devS17v1, host tick 818,717): Lara fell to her death in room 22.
  - The tick after, ours was shifted 38 units in x and the next tick 19 up; retail's body stayed where it landed.
- With the fix, the same variant on the host of that day matches retail's every recorded tick after the death (to 818,781: position, animation, health, seed). The whole chain's host records are unchanged (Lara never dies in it).

### 368. The Saturn's drawing takes the draw random numbers, so with the effect limit its game parts from the host's
*Closed 2026-11-29: git log: "The drawing takes its own random numbers, so the effects run as the host's". The gun flash and the lightning draw from rand_view; the first 60,000 ticks of the chain match the host's with the draw seed and every effect compared.*

- Lara's gun flash (her draw) and the lightning's jags (its draw) took rand_draw, as retail's DrawGunFlash and DrawLightning take GetRandomDraw.
  - The host never draws, so its bubbles and splash pieces took other numbers than the Saturn's from Lara's first shot on.
  - Harmless until issue 367's limit: now whether the 100th effect is made, and so the game's seed, depended on how often the Saturn drew.

*Severity: subtle · Confidence: confirmed (the bot's whole chained run played by the Saturn build in Mednafen against the host) · Fix: trivial*

- **Found 2026-11-29** by tools/replaycheck.py on the whole chain (CHAIN_f32b.rpl): every tick matched the host's to Natla's Mines' lava room, then parted at host tick 860,766, the tick our pool first fills.
- The drawing now has its own sequence (rand_view), so the effects take the same numbers at any frame rate. Retail's order can't be followed either way (issue 367).
- The replay record's digest now holds the draw seed and every effect, so the check catches this kind of drift at once.

### 367. Effects have no limit of their own, and the lava emitter draws a random number even when it makes nothing
*Closed 2026-11-28: git log: "Effects are 100 at most and the lava emitter draws after it has one, as retail's". ItemObj::add gives no effect past MAX_EFFECTS (100) alive. The lava emitter makes its particle before drawing its random numbers.*
- Retail's g_Effects is 4000 bytes at 40 each (0601adf4 CreateEffect returns none past them).
- Retail's LavaEmitterControl draws only once CreateEffect gave it one.

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; retail's live effects counted from its active list) · Fix: small*

- **Found 2026-11-28** in Natla's Mines' lava room (host tick 861,098). Retail's pool was full (lava 81, splashes 10, bubbles 3 or 4), one emitter made nothing, and its draws were 8 where ours were 12.
- **Left as a known difference, not fixable:** how many bubbles and splash pieces Lara makes comes from retail's draw random numbers (GetRandomDraw, 06016940).
  - Its renderer also takes from that sequence every frame (DrawGunFlash, DrawLaraInt, DrawLightning), so no host can follow it.
  - Wherever the pool runs full, whether a lava particle is made, and so the game's seed, depends on drawing. Ours fills at 860,766, retail's at 861,098.
- Our item pool also holds only 46 effects in Atlantis (210 items of 256), where retail always has 100.
- All host records from the game's start to the end of the Sanctuary are unchanged.

### 366. A static mesh's push past Lara's radius isn't always a hit in front, so she isn't deflected as retail's is
*Closed 2026-11-28: git log: "A static mesh's push past her radius is a hit in front, as retail's". collideStatic makes that push CT_FRONT whichever way it goes, and marks a static hit for any mesh she overlaps.*
- Retail's CollideStaticObjects (0600e318) has no condition on the push's sign.
- OpenLara's version added one, so the other way left the collision type empty.

*Severity: visible · Confidence: confirmed (retail run in Mednafen; Lara's pitch and fall speed read before each tick) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail, in Natla's Mines' room 4, under water (host tick 851,138).
  - Lara swam into a static mesh and was pushed out 710 units on both sides.
  - Retail's swim collision deflected her pitch by 2° (UW_WALLDEFLECT, a front hit above 35°) and ours didn't. She drifted a unit a tick, and minutes later the runs parted for good.
- With the fix, ours plays the Mines as retail does to the end of its record. All host records from the game's start to the end of the Sanctuary are unchanged.

### 365. A flyer flies on into a box of another zone, where retail's is put back at the sector's edge
*Closed 2026-11-28: git log: "A flyer is put back from a box of another zone, as retail's". updateLocation's bad-box test compares the zones for flyers too, by the fly zones.*
- Retail's CreatureAnimation (0600b000) picks the creature's zone list by its LOT (fly, ground, ground 2) and makes no exception for flyers.

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the winged mutant's room, box and mood read from retail's memory) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail. The Sanctuary's winged mutant (item 41) was pathing to Lara the long way round (host tick 816,897).
  - Retail put it back at z 55,296, the sector's edge, and it kept attacking.
  - Ours flew on into box 278 (fly zone 2, not Lara's 4) and turned bored. It wandered off to a corner of room 5 that no spot in reach can see, so the route could never kill it.
- With the fix, ours plays that stretch as retail does. All host records from the game's start to the end of Obelisk are unchanged.

### 364. An empty gun's click doesn't recoil the arm, so the switch to the pistols comes a tick early
*Closed 2026-11-28: git log: "An empty gun's click recoils the arm and a second gun gives no rounds, as retail's". The arm takes the recoil on any Action at the end of its aim; the flash only comes when a round fires.*
- Retail's AnimatePistols sets the recoil frame whatever FireWeapon returns. The holster then snaps the arm from the recoil to the aim's end for a tick before lowering.

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; the arms read from retail's memory tick by tick) · Fix: trivial*

- **Found 2026-11-28**, Obelisk, as the magnums ran dry (host tick 780,206).
  - Retail's arms went 4, 24, 4, 3 and ours 4, 3. So retail's draw of the pistols, and its first shot, came a tick after ours.
  - The seed parted for one tick. With the fix the records stay alike through it.

### 363. Picking up a gun she already has gives a box of rounds, where retail's gives none
*Closed 2026-11-28: same commit as 364. Inventory::add counts a second copy of a gun she has, with no rounds and no swap of its copies in the level.*
- Retail's Inv_AddItem (060196d8), like the PC's, first looks for the item in the ring and adds one to its quantity. Only an item not in the ring reaches the gun cases that give rounds.

*Severity: visible · Confidence: confirmed (retail's magnum rounds read at its save states and tick by tick through the pick-up) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail. Pierre's magnums in Tihocan (host tick 582,697) gave ours 50 rounds and retail's none.
  - The difference showed in Obelisk, 100,000 ticks later: retail's magnums ran dry on a shot where ours fired both guns.

### 362. The last sector of a level's floor data can take a ceiling slope from the first mesh's bytes
*Closed 2026-11-28: git log: "A level's floor data ends with a word of no type, as retail's memory has it". pack_level.py writes a 0 after the floor data.*
- Retail's GetCeiling (060109d4), like the PC's, checks the word after a floor tilt for a ceiling tilt, even when the tilt ends the sector's data.
- Past the level's last entry, retail's memory holds a pointer's top half (0x0023 in Khamoon), which is no tilt. Ours held the first mesh's words (0003 0013): a ceiling tilt of 19.

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the sector and its floor data read from retail's memory) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail, in Khamoon's room 50 (host tick 650,974).
  - The sector holds `8002 ff00` (floor tilt, end), the last entry of the level's floor data.
  - Lara jumped up under it. Retail's ceiling there is flat at 0, so she bumped her head and dropped. Our false slope put the ceiling 2,265 units up, and she rose through it.
- With the fix, ours follows retail through the jump. Every host record from the game's start to the end of Tihocan is unchanged.

### 361. A centaur's torso doesn't tilt to its rocket's pitch, so Lara's shots miss where retail's hit
*Closed 2026-11-28: git log: "A centaur's torso tilts to its rocket's pitch, as retail's". As it fires, the centaur's neck takes the rocket's pitch; in its stop state the neck goes back to 0.*
- This is retail's CentaurControl (06030cf8): case 2 writes the new effect's x_rot to the creature's neck, case 1 writes 0. TRX's centaur does the same.

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the centaur's head and neck read from retail's memory) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: Tihocan's last centaur (item 88) died one hit sooner in retail, at the host's tick 579,472.
  - Lara's arm aims and the seed were alike. Retail's centaur held its neck at -2004 where ours held 0, which moves the torso's spheres, the ones Lara's shots test.
  - On about one shot in three, one of our pistols missed where retail's hit: 2 damage instead of 4.
- With the fix, ours plays Tihocan to the end of retail's run as retail does.

### 360. A save crystal beside a keyhole turns to Lara as she uses the key, so it pushes her farther off
*Closed 2026-11-28: git log: "The items after a hole's ring meet Lara as the use left her, as retail's". Her collisions with the items around her stop at the item whose collision opens the ring (a hole, the Midas hand, a crystal's "Save Game?"). They go on from there when the ring shuts, after the chosen item is used.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; the crystal's yaw read from retail's memory) · Fix: small*

- **Found 2026-11-28** by the bot's chained run played by retail, at Tihocan's room 89 crystal (the host's tick 570,077).
  - Retail's KeyHoleCollision (0602b30c) runs the ring inside the tick and uses the key as it returns, so the items later in LaraBaddieCollision's loop see her in the use-key state.
  - Ours opened the ring and went on with the loop with her still standing with Action held. The crystal in the next room copied her yaw, as its collision does before testing her place.
  - Turned 90°, the crystal's push box put its long side across her path. Running at it later, she stopped 231 units from its centre, where retail's Lara stops at 120.
- With the fix, ours plays that stretch as retail does (1,086 ticks). All the host's records from the game's start to the end of Tihocan are otherwise unchanged.

### 359. A flying or swimming creature can change rooms twice a tick, where retail's changes once, by its top
*Closed 2026-11-28: git log: "A flyer changes rooms once a tick, by its top, as retail's". The fly branch of updateLocation drops its first updateRoom. At the end it finds the room and floor where the creature's top was before the climb, as retail's CreatureAnimation does (GetFloor at the start height, one ItemNewRoom at the end), and moves it there once.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the room's item list read from retail's memory) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: two water crocodiles in the Cistern's flooded room 0 (the host's tick 448,998). Ours had re-added one at the head of the room's list, from a second room change in one tick. So the other, checking only the creatures before it in the list (CreatureCreature), found it in its way and stopped, where retail's swam on. Their moods and the seeds parted 200 ticks later.
- With the fix, ours plays the Cistern's start as retail does (36,476 ticks).

### 358. The ring takes the lead bar as it comes forward, where retail's waits for a second Action
*Closed 2026-11-28: git log: "The lead bar waits for a second Action in the ring, as retail's". onItem takes the lead bar only on a new Action once it is shown. Retail's Option_DoInventory (06026880) takes keys, puzzle items, medipacks and the scion at once, but has no case for the lead bar (0x7f), so the ring waits in its selected state for another select press. The bot gives that press.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen: the ring held on the Lead Bar until a second press was fed) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: at Palace Midas' hand, retail's ring sat on the Lead Bar after the one press ours needed, and the run could go no further. With the second press, retail plays all of Palace Midas as ours does, to its end.

### 357. A creature far from Lara reads her as far, where retail's squared distance wraps and reads her as near
*Closed 2026-11-28: git log: "A creature's squared distance to Lara wraps in 32 bits, as retail's". tinfo.dist2 is dx² + dz² in 32 bits with no clamp, as retail's CreatureAIInfo (06009950: two mul.l, an add). Ours set 0x7FFFFFFF past 32000 apart (the PC's clamp). Past about 46340 apart the sum wraps, often negative, and retail's signed compares then read Lara as near. tinfo.dist is 0 for a wrapped value, so the host's root compares fall the same way.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; CreatureAIInfo disassembled; the gorilla's flags, mood and path read) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: Palace Midas, Lara on the temple roof, a gorilla 51,000 units away (the host's tick 417,314). In retail it went from bored straight to attack ("near") and set its close-range flag. Ours went to stalk, a tick behind on its path, and the seeds parted 57 ticks later.
- Between 32000 and 46340 apart retail's value is the true square, where ours was the clamp. That is fixed too.

### 356. A dead water rat keeps its AI slot, where retail's frees it as its death plays out
*Closed 2026-11-28: git log: "A dead water rat frees its AI slot, as retail's". In Rat::update's dead water branch the head eases back. Once the death animation deactivates it, it stops being solid and a target, and its slot is freed and it leaves the active list, as retail's VoleControl (0602bd64). In the Cistern it is set active again (retail's own case, to float as the water changes).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the baddie slots read before the trigger) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: in Palace Midas a trigger wakes six creatures at once (the host's tick 369,826). Retail's eight AI slots held only the gorilla already awake, so all six got one. Ours still held three for the water rats shot dead in the fire room's pool, so a gorilla and a crocodile were left waiting. Their missing mood draws parted the seeds, then the kills.

### 355. The gorilla's zone list reads the normal and flipped ground zones, where retail's reads the flipped twice
*Closed 2026-11-28: git log: "A gorilla's zone list reads the flipped ground zones twice, as retail's". Nav::init takes a 512-step walker's list from the flipped zone 2 table for both tests, as retail's CreateZone (060233c4) does. Its pointers for that branch are both the second of the pair (06089394), a retail slip, kept. Other walkers and flyers read the normal and flipped tables, as before.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; CalculateTarget's LOT read: zone count 308, ours 332) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: the gorilla in Palace Midas' alley woke and picked a random box to head for (the host's tick 337,197). The same random number took box 402 from retail's 308-box list and box 378 from our 332-box list. Ours then drew numbers for a path target that retail's didn't, and the seeds parted.
- The two lists differ only in levels whose flipped rooms change the zones. The Folly and the Colosseum play the same either way (checked tick by tick).

### 354. A level that starts Lara in water drops her in, where retail starts her treading
*Closed 2026-11-28: git log: "Lara starts a level in water treading, as retail's". Lara's constructor puts her under water, still, in the tread (anim 108) when her room is water, as retail's InitialiseLara (060209a4). Ours started her standing, and her first tick took the fall into water (anim 112, pitch -45, the splash).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; InitialiseLara read) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: the first tick of Palace Midas, which starts in its flooded passage. Retail's Lara was treading (anim 108, frame 1736), ours falling in (anim 112). They drifted apart, and Lara died in one of them. With the fix, ours plays the start as retail does to the end of the retail record.

### 353. The water crocodile's top is zeroed for its own climb only, where retail's zeroing stays in the level's frames
*Closed 2026-11-28: git log: "The water crocodile's zeroed top stays in its keyframe, as retail's". In the swim branch of updateLocation the water crocodile's top is zeroed, and on a keyframe (no blend) that keyframe's box in the level's frames is zeroed too. Everything that reads it later (Lara's aim point, the collision box) sees it. A creature's top is now its blended bounds (retail's GetBoundsAccurate), not the nearest keyframe's.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; a write watchpoint on the frame word caught CreatureAnimation, 0600bd0a, writing 0) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: Lara aiming at the Colosseum's water crocodile (the host's tick 328,634). Retail's aim point was 157 units lower than ours, because its keyframe's top was 0, not -235. Its line of sight was blocked, it lost the lock, and it shot 4 ticks later; the seeds parted.
- Retail's CreatureAnimation (0600b000) writes `bounds->min.y = 0` for the alligator into the pointer GetBoundsAccurate returned: the frame itself on a keyframe, a scratch copy between them. A TR1 bug, kept: ours now plays the whole Colosseum as retail does.

### 352. Two pickups on one spot take two pick-ups, where retail's one takes both
*Closed 2026-11-28: git log: "A picked-up item keeps its link: one pick-up takes all on the spot". Room::remove unlinks an item without clearing its own next link, as retail's RemoveDrawnItem (0601aadc), so Lara's collision walk goes on past a picked-up item to the rest of the room's list.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; the level's statistics in the ring) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: the Colosseum's secret room has uzi clips and a large medipack on one spot (items 46 and 44). Retail's one pick-up (the host's tick 288,708) took both; ours took the clips, and the walk stopped there, the medipack left for a second pick-up.
- Ours now plays that pad as retail does to the end of the retail record.

### 351. A creature's push makes Lara skip the creatures in the rooms after it
*Closed 2026-11-28: git log: "A push leaves Lara's list of rooms to collide with whole". The rooms she collides with (hers and those through its portals) go into a list of the caller's own; the shared roomsList, which the push's statics check refills, is no longer walked. As retail's LaraBaddieCollision (0600e9ac), which keeps its own.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; TestCollision 0602e398 called for both lionesses, ours one) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: two lionesses pouncing at Lara in the Colosseum's arena (the host's tick 262,591). Retail hit her with both; ours never tested the second, because the first's push (collideRoom, then collideStatic's getNearRooms) had overwritten the list of rooms the loop was walking. An OpenLara bug: the second creature's pounce and push came 2 ticks late, and Lara lived where retail's died.
- Ours now plays that pad as retail does through the fight (Lara dies to the second pounce in both).

### 350. The gorilla's and the torso's 45 degrees are 8192, where retail's are 8190
*Closed 2026-11-28: git log: "The gorilla and the torso turn at retail's 45 degrees". Their tests use ANGLE(45), 45 x 182 = 8190, as retail's ApeControl (060296b8: -0x1ffd..0x1ffd) and Abortion (06024b34: 0x1ffe) do. Retail's CreatureAnimation, CreatureAIInfo, the flyers' shots and the crocodile use the exact 0x2000 and 0x4000, as ours already did.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; Random_GetControl callers, ApeControl's constants) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: in the Colosseum (the host's tick 244,383) the gorilla running at Lara was 8190 off her bearing. Retail ran on and drew a number for a jump or a warning; ours stopped. The seeds parted, and on the same pad retail's Lara died to the lion 2,400 ticks later where ours lived.
- With the fix our host plays that pad as retail does to her death (the whole retail record, 45,289 ticks).

### 349. Pierre's nerve counts his hits, where retail's counts ticks
*Closed 2026-11-28: git log: "Pierre's nerve counts ticks, as retail's". At 40 health or less he's held at 40 and his count goes on a tick at the top of his control, not at each hit; out of the camera's sight it only checks, as retail's PierreControl (06028ef0). A kill counts only for a hit that takes a creature from alive to 0, as retail's HitTarget (0601fff4). The Folly matches retail on every tick to its end.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; Random_GetControl callers, PierreControl read) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: at the Folly's end (the host's tick 213,930) ours removed the running Pierre, two pistol hits in one tick having added 2 to his count. Retail's Pierre ran on to the level's end, his mood drawing a random number each tick, so the seeds parted; the Colosseum then played differently (Lara died there in retail).
- From retail's code (not yet seen in a run): his health is held at 40 only in his own control, so two hits inside one tick can take him to 0 or below and count a kill (two magnum shots: 40, 19, -2). Ours now does the same.

### 348. A Damocles sword's spin is rounded down, where retail rounds toward zero
*Closed 2026-11-28: git log: "A Damocles sword spins as retail's, rounded toward zero". The spin is `(random - 0x4000) / 16`, as retail's DamoclesSwordInitialise (0603001c). Lara matches retail past the swords room (the bot's Folly replay played by retail).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; ItemPushLara 0600edf8 hit, the swords read from a state) · Fix: trivial*

- **Found 2026-11-28** by the bot's chained run played by retail: running through the Folly's swords room (the host's tick 204,550), retail's Lara was stopped by a fallen sword (item 47) that ours ran past.
- The sword spins while it hangs, by a turn drawn at the level's start. For a negative draw ours was one less (-402, retail -401), so after the wait the sword lay at another heading (29699, retail 31756) and its box missed her.

### 347. A water current's sink trigger always takes the new sink, where retail keeps the first for the same box
*Closed 2026-11-27: git log: "A sink in the box Lara is led to already leaves the current's target". updateFlow takes a new sink's place only when its box differs from the one she's led to, as retail's TO_SINK compares lara.LOT.required_box. With 346, Lara matches retail on every tick of the Folly the bot's replay plays (153,662 to 187,334).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; LaraWaterCurrent's CalculateTarget read at 060221b2) · Fix: trivial*

- **Found 2026-11-27** by the bot's chained run played by retail: down the Folly's current (the host's tick 185,521) retail's current pulled Lara toward (37888, 29952, 51712), ours toward (37888, 29696, 53760), another sink in the same box: she passed its trigger, and ours switched.
- Retail's TO_SINK sets the LOT's target to the camera's place only if `required_box` differs from the camera's flags (its box); the strength is taken from each trigger.

### 346. A wall the water current pushes Lara at doesn't tip her past the swim's pitch limit
*Closed 2026-11-27: git log: "A water current's wall tips Lara after the swim's pitch clamp". updateFlow runs after LaraUnderWater's clamps, as retail's LaraWaterCurrent (06022150) does. Lara matches retail through the dive into the Folly's pool (143 ticks more).*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, breakpoints in LaraUnderWater 06021ab8) · Fix: trivial*

- **Found 2026-11-27** by the bot's chained run played by retail: Lara diving down the Folly's current (the host's tick 185,378) against a wall: retail's pitch went 2 degrees past -100 and its move took her a unit further.
- Retail's LaraUnderWater: the state's control, the roll's decay, the pitch and roll clamps, then LaraWaterCurrent (its pull, then a collision whose front wall tips her pitch 2 degrees), then AnimateLara and the move. Ours ran the current before the clamps, which took its tip back.

### 345. Lara's health stops at 0 when she dies, where retail's is -1
*Closed 2026-11-27: git log: "Retail's creature fixes from the Folly". Hits subtract as retail's do (below 0 too); dead, her update sets -1 (retail's LaraControl, 06020144), and the underwater death sets health and air to -1 (retail's LaraColUWDeath). Lara matches retail through her death in the Folly's croc room (the bot's replay played by retail).*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; LaraControl read) · Fix: trivial*

- **Found 2026-11-27** by the bot's chained run played by retail: Lara killed by the Folly's crocodile, her health -1 in retail and 0 in ours, all else alike.

### 344. A flyer's attack aims at Lara's head even when she's in water
*Closed 2026-11-27: git log: "Retail's creature fixes from the Folly". The frame's top is added to the target only while she's out of water, as retail's CreatureMood (lara.water_status, 06094476). The Folly's crocodile matches retail through its fight (10,680 ticks).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; CreatureMood read) · Fix: trivial*

- **Found 2026-11-27** by the bot's chained run played by retail: in the Folly's croc room (the host's tick 162,473) retail's crocodile, rising to Lara swimming, stopped at her height; ours rose 413 higher (her frame's top) and bit a tick later.
- Retail's attack mood sets a flyer's target to Lara's position and adds her best frame's top only when `lara.water_status` is 0. The crocodile is the flyer that meets her in water.

### 343. The water crocodile turns twice when a wall pushes it
*Closed 2026-11-27: git log: "Retail's creature fixes from the Folly". Its turn made, it gives the move no turn, as retail's AlligatorControl (06011698), which calls CreatureTurn and then CreatureAnimation with 0. The Folly's crocodile matches retail (7,479 ticks watched).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; AlligatorControl read) · Fix: trivial*

- **Found 2026-11-27** by the bot's chained run played by retail: in the Folly (the host's tick 161,239) the crocodile swimming along a wall turned 6 degrees a tick in ours, 3 in retail.
- CreatureAnimation turns a creature again by the turn it's given when the wall pushes it (ours: "turns twice as fast against a wall"); every other control passes its turn, the alligator and the torso pass 0 (the torso already turns by its own code).

### 341. A creature taken out of the game stays Lara's target (Pierre vanishing, the exploding mutants)
*Closed 2026-11-27: git log: "Retail's creature fixes from the Folly". untarget() as retail's KillItem: Pierre's removal and the exploding deaths (the winged mutants, the centaurs, the torso) let go of Lara's target. Lara and the seed match retail through 670 ticks of the Folly's Pierre fight (a retail run from a state).*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; Random_GetControl's callers) · Fix: small*

- **Found 2026-11-27** by the bot's chained run played by retail, the first compared past Qualopec: in the Folly's gorilla room (the host's tick 154,326), once Pierre had vanished, retail's Lara fired both pistols straight ahead (FireWeapon's two draws a shot) and ours held her guns down.
- Retail's KillItem (`0601a764`) clears `lara.target` when the item it takes out is Lara's target; with Action held and no target, retail's pistols come up and fire ahead. Ours removed Pierre without it, and her arms stayed on a target that was gone.
- Retail's KillItem callers that can be her target: PierreControl (twice), CentaurControl, the flyers (winged mutants), the torso (AbortionControl).

### 340. Pierre running off draws random numbers retail doesn't (his mood)
*Closed 2026-11-27: git log: "Retail's creature fixes from the Folly". Once he runs, his target info has Lara out of his zone and him hit before the mood is chosen, as retail's PierreControl; the mood is no longer forced to escape after it. The seed matches retail through his run-off and vanishing.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen; PierreControl read) · Fix: small*

- **Found 2026-11-27** by the bot's chained run played by retail: in the Folly's gorilla room (the host's tick 154,232), once Pierre was shot down to 40 and ran, ours drew two random numbers a tick and retail one.
- Retail's PierreControl (`06028ef0`), with his flags counting (running off), sets the AI info's enemy zone to -1 and `hit_status` before CreatureMood: in escape his mood never draws for recovering (Lara never in his zone), and from attack or stalk it turns to escape as any hit creature's does. Ours set the mood to escape after the mood update, which had drawn as if Lara were in reach.
- With these five, the bot's Folly route shoots the two bats by the pad facing west and fights the lions from the swords' end before going down (the changes reach the creatures' random numbers); the later levels' routes are being played again.

### 339. The shooting and the ground mutants were a one-mesh stand-in that never moved (Egypt's mummies, Atlantis)
*Closed 2026-11-26: 60ff8f2. readLevel copies the winged mutant's model onto types 21 and 22 when both are loaded, as retail's object setup does; the packer no longer flags the stand-ins' nodes. The playtest bot's Khamoon route plays the walking mummies at 100%.*

*Severity: gameplay · Confidence: confirmed (retail's object setup read; TRX the same) · Fix: small*

- **Found 2026-11-26** by the playtest bot in Obelisk of Khamoon: the sitting room's mummy (item 70) stood still where it started, and 1,800 ticks of magnum fire from 640 away never hit it.
- The level files give types 21 (the shooter) and 22 (the ground mutant: Egypt's mummies) a model of one mesh, radius 67, the PlayStation's the same. Retail's object setup copies object 20, the winged mutant, whole onto 21 and 22 (`0608a024`, `0608a058`: 0x34 bytes, before its initialiser `06030fc4` hides the wings, mesh bits 0xffe07fff); TRX's atlantean.c does the same. Ours drew and animated the stand-in: a small thing that stood still, its one sphere 168 above the floor seldom in a shot's path.
- 30 creatures: Khamoon 3, Obelisk 9, Sanctuary 6, Atlantis 9, the Great Pyramid 3. They now walk, fight and draw 21 meshes each (the wings hidden); their cost on the Saturn is not measured yet.
- `tools/pack_level.py` flagged nodes 0 and 2 of the stand-ins for head turns, which landed on other models' nodes (in Sanctuary, Atlantis and the Pyramid, the centaur's: its head turn read from the wrong node). Dropped: the winged mutant's flags serve all three.

### 338. A random number drawn twice where retail draws it once (Larson's hit, the lightning)
*Closed 2026-11-25. Each of the three draws is made once into a variable before the clamp. Lara and the seed match retail through Larson's hits (1,283 records). Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara and the seed match retail through Larson's hits) · Fix: trivial*

- **Found 2026-11-25** by the bot's chained run played by retail (CHAIN_337): in Qualopec room 11 (the host's tick 137,244) Larson's shot hit Lara and ours drew one random number more than retail.
- `X_MIN(rand_logic() * 25 / 0x7FFF, joints - 1)` (the joint his hit bleeds at): the macro evaluates its first argument twice, so whenever it was the smaller a second number was drawn. The same in the lightning's hit direction and its bolt's joint (Thor's room).

### 337. An effect a creature makes runs a tick late (gun flashes)
*Closed 2026-11-25. updateItems runs the items' updates, then the effects' (the types retail keeps as FX), newest first, before Lara's. Lara and the seed match retail through Larson's shots (1,130 records). Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara and the seed match retail through Larson's shots) · Fix: small*

- **Found 2026-11-25** by the bot's chained run played by retail (CHAIN_336): in Qualopec room 10 (the host's tick 137,115) the control seed parted with Lara the same: ours drew the random number for Larson's gun flash roll a tick later than retail.
- Retail's ControlPhase runs every item's control, then every effect's (its FX list: gun flashes, splashes, blood, missiles, flames, lava...), then Lara's: an effect made by an item's control runs the same tick. Ours keeps those as items on the one active list, new ones at its head, so one made during the pass waited for the next tick.

### 336. A creature with no AI slot is solid where retail's isn't (its head turned by the BIOS)
*Closed 2026-11-25, the user's call: TRX's way, a creature with no AI block turns no head or neck sphere (getSpheres, as before the retail port). tools/retailrun.py patches retail's GetSpheres the same way (0602e666: the turns skipped when item->data is 0), and the bot's chain then plays alike in retail through Lost Valley and into Qualopec (30,385 to 110,220), past the dead T-rex. Both attract demos still match retail.*

*Severity: subtle (the drawing likely visible, untested) · Confidence: confirmed (retail run in Mednafen, both sphere lists read inside TestCollision) · Fix: trivial · Decision: TRX's none (the user, 2026-11-25)*

- **Found 2026-11-25** by the bot's chained run played by retail (CHAIN_c819): in Lost Valley room 58 (the host's tick 90,051) Lara, back-flipping past the dead T-rex, was pushed 200 units by its head in ours; retail's let her by.
- The two sphere lists differ only at the neck and head (spheres 11-13). Retail's GetSpheres (0602e50c) reads a creature's head and neck turns from item->data with no test; a creature whose AI slot is gone (DisableBaddieAI nulls data: dead and done, or out of slots) gets them from address 0, the BIOS's reset vectors 0x20000200 / 0x06002000 (read in Mednafen): the first turned node 0x2000 (45 degrees), the next 0x0200, then 0x0600, 0x2000. Ours turned nothing.
- TRX (and so PC) guards it with a zero turn. Retail's drawing very likely reads the same address, so its dead and slotless creatures would be drawn with their heads turned that way; ours aren't (not looked at).

### 335. A water current pulls Lara before its path has reached her
*Closed 2026-11-25. Nav::getWaypoint says when the path doesn't reach the end yet (retail's TARGET_NONE: no box, or the search not there); updateFlow then leaves her be and keeps the current for a later tick, the search going on meanwhile. Lara now matches retail through the dive and after. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, breakpoints in LaraWaterCurrent; Lara matches retail through the dive) · Fix: small*

- **Found 2026-11-25** by the bot's chained run played by retail (CHAIN_be07): in Lost Valley room 10 (the host's tick 97,400) Lara, jumping into the pool by the machine, sank straight in retail; ours was carried 48 units a tick toward the stream's sink from the first tick.
- Retail's LaraWaterCurrent (06022150) calls CalculateTarget, which searches the path from the sink's box a few boxes a tick; till the search reaches her box it gives TARGET_NONE, and LaraWaterCurrent returns without moving her and keeps current_active for a later tick (breakpoints at the dive: box 167, CalculateTarget returned 0). Ours took the path's cut-short target and moved her toward it at once.

### 334. A bear shot dead while running stops turning at once
*Closed 2026-11-25. A dead bear turns a degree a tick toward the spot it last made for (retail's BearControl calls CreatureTurn as the dead branch starts; the creature's target stays the last one), and CreatureAnimation's turn again when a box edge shifts it follows. ExtraInfoEnemy keeps the whole last waypoint for it. The bear now matches retail through its slide, and Lara through the push. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the bear recorded; it and Lara match retail tick for tick) · Fix: trivial*

- **Found 2026-11-25** by the bot's chained run played by retail (CHAIN_a35): in Vilcabamba room 13 (the host's tick 30,874) retail's Lara, standing still, was pushed west 60 units a tick; ours stayed put.
- `--watch 86` (from a save state at game tick 30,385): bear 86, shot dead at a run toward her, kept turning in retail, 364 a tick, and slid on along a box edge into her; ours held its heading from the tick it died and slid past.
- Retail's BearControl (0600947c) calls CreatureTurn (0600be48) with a degree as its first act when the bear's hit points are gone, toward the target it last had (no CreatureAI that tick, so the old one); CreatureAnimation adds the turn again when a box edge shifts it. Ours turned no creature with no hit points. Only the bear does this (TRX: bear.c alone).

### 330. In Lost Valley's west tunnel the camera stands 1,200 units nearer Lara than retail's
*Closed 2026-11-25. Retail's ChunkyFlag: CalculateCamera (0600d128) sets it (but in a slide, NO_CHUNKY) and clears it as MoveCamera starts, and while it's set GetHeight and GetCeiling read a slope steeper than 2 as flat at its sector's height. Ours had no such flag, so the camera's lines of sight saw over steep floors retail's camera stops at. The first difference was a tick in room 24 (the host's 63,075): retail's line from Lara to fixed camera 3 met the sector's flat 1024, ours passed over the slope at 2471, and the camera went its own way for a while. With the flag every camera sample from the save state to the tunnel matches retail's to the unit (5,000 ticks), and retail's run from it now plays through the T-rex's stomp, Lara and seed alike every tick to tick 70,000. Both attract demos still match retail.*

*Severity: subtle (the view too, untested) · Confidence: confirmed (retail run in Mednafen, g_Camera read tick by tick) · Fix: unknown, look at the chase camera's wall handling*

- **Found 2026-11-20** by the bot's chained run played by retail (CHAIN_r329, from save state build/bot/r329_62000.mcs).
  Lara stands in the tunnel the bot shoots the T-rex from (room 36, 32294, 3190, 22011, facing 22283). Retail's camera
  (06074d70) sits at 30774, 2360, 22264, 1,540 from her; ours at 31956, 2353, 22527, 617 from her. The target matches
  (32294, 2353, 22011).
- It changes the game, not just the view: the T-rex's stomp (DinoStomp, 060159b8) shakes the camera by how far it is from
  the T-rex. Retail's farther camera gets -19, ours -9; the shake draws three random numbers a tick till it's gone, so
  retail draws three more and the control seed parts (the host's tick 67,655).
- Check: host `CAM=FIRST` prints our camera a tick at a time; scratchpad retailcam.py reads retail's from a save state.

### 333. After loading a game from the ring, floors drew black
*Closed 2026-11-21: 57d57d4. roomsDarkInit takes each shade's level as the game draws it (31 - shade), not the live table. Mednafen, Caves test disc (start at the crystal, room 20): save, walk off, load Current Position from the ring: before, 33 textures' thresholds 8 shades darker after the load; after, none change. Saturn not seen.*

*Severity: visible · Confidence: confirmed (Mednafen: the user's session, then a test disc before and after) · Fix: small*

- Reported by the user 2026-11-20 on the Saturn (photo: big black floor tiles by the pillar near the Caves' vine rooms; first read here as the Cistern, wrongly), then caught by them in Mednafen 2026-11-21: start a game, save, load.
- The black was VDP1's: plain black polygons (colour 0x8000), the renderer's faces too dark to see (c987059). At a level's load, roomsDarkInit (saturn/render.cpp) gives each room texture the shade from which its faces count as that dark, from the shade table gShadeLevel. On plane levels the ring fades by darkening that same table (shadesFade); loading a game from the ring reloads the level mid fade, so the thresholds came out 8 shades too dark: in the user's session 33 of the Caves' 156 textures (25 -> 17, 30 -> 22 ...), black at shades they're plainly seen at, till the next level load.
- Not the save file: a test disc that never read a foreign file does it too.

### 332. After the compass is looked at, the ring draws the next item wrong or not at all
*Closed 2026-11-21: 2ada524. The shared frame goes back to 0 as an item is put back on the ring (setSelection(false)): after the compass, the next items draw with their names. Saturn not seen.*

*Severity: visible · Confidence: confirmed (Mednafen, a new game: before and after) · Fix: small*

- Reported by the user 2026-11-20 on the Saturn, then caught by them in Mednafen 2026-11-21 (the ring paused on the pistols, nothing drawn, no name). Their Saturn words: the compass high and looking open, the medipack gone when turned to, the uzis fine.
- The ring shares one animation frame between its items (inventory.frameIndex). The compass and the passport run on to their last frame as they go back on the ring (retail's Option_Compass and Option_Passport, as ours), and the frame stayed there (24 for the compass) while the next item's should start at 0. The item turned to then drew at frame 24 of its own animation: the pistols' is shorter, nothing showed; the small medipack's drew it open. Its name, shown only when the frame is where it's headed, was gone too. Till the ring closed and opened again.
- Retail keeps a frame per item (TR1X inventry.c, inv_item->current_frame).
- Mednafen, Caves test disc (start at the crystal, room 20), the ring with 2 small medipacks poked in: open, A on the compass, B back, then right, left, left. Before: frame 24 from the compass on; no names; the medipack drawn open, the pistols gone. After: frame 0; the compass, the small medipack and the pistols drawn with their names.

### 331. The game reads retail's saved game as its own, and would overwrite it
*Closed 2026-11-20: 78234e3. The file is TOMBRAIDSAT now (comment SAVE_FILE), so retail's is neither read nor written. Mednafen, release disc: with retail's save in backup memory the passport opens on Start Game; our save at the Caves crystal (health poked to 500), walked off, Load Game, Current Position: back at the crystal with 500. Saves from earlier builds are no longer found.*

*Severity: visible (an inventory nobody had, items drawn wrong, a level in pieces after a load; a retail save lost on saving) · Confidence: confirmed (Mednafen, with a save retail wrote in backup memory) · Fix: small*

- Reported by the user 2026-11-20 on the Saturn (main ab70e4b, release disc): backup memory CARTRIDGE, the passport's Load Game list offered the Caves; started there, the ring held uzi clips, the compass drew high and the small medipack vanished when the ring turned to it. After loading a game, floors drew black (issue 333, not this file's doing).
- Our file had retail's name, TOMBRAIDER_ (issue 155), but not retail's format, and nothing checked the file was ours: its bytes became the level start's guns, ammo and medipacks, and on a load the items' states. Mednafen, our release disc with a save retail wrote (from build/retailrun_home) in backup memory: the Load Game list shows Caves and Lost Valley, and the Caves start has 64 small medipacks. A save in our build would also have overwritten retail's.
- The Saturn, the same code, a new game, no file read (tick replay discs: build/ringA, the Caves with its VDP2 floor; build/ringB, packed without it): the ring draws the compass and the pistols right on both, so the plane isn't to blame: the CPU reads the item textures from bank B under the plane right (the medipacks' textures not tried). The ring's faults were not the file's either, as first written here: they are issue 332 (the compass looked at and put back), which those discs never did.
- Inference, not checked: the user's cartridge holds retail Tomb Raider's own save, or one from a build since 2026-11-18 (the same name, an older layout). The black floors after the load: issue 333.

### 329. A fall collides along the angle Lara last collided at, not the way she moves
*Closed 2026-11-20: 6660f6f. Retail's col routines all collide along Lara's move angle (GetLaraCollisionInfo takes it as the facing); ColFastFall (0601c950) leaves the move angle as it is. Ours took a fall's collision angle from whatever the last collision had set: after a forward jump smashed into a wall (the move angle turned back), the fall's next tick probed toward the wall, not the way she was moving, and held her a few units off where retail's ended. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara matches retail through the fall and the landing) · Fix: trivial*

- **Found 2026-11-20** by the bot's chained run played by retail (CHAIN_r328): in Lost Valley room 24 (the host's tick 63,073) Lara, falling back off a wall she had jumped into, was 4 units further on in retail.

### 328. A creature that's stopped or dead never checks for a creature it overlaps
*Closed 2026-11-20: d0a91e2. Retail's CreatureCreature (0600ae8c) checks every creature, whatever its own speed or hit points, against the moving creatures ahead of it in its room's list, and CreatureAnimation puts one that overlaps back where it was, height and all. Ours skipped a creature that wasn't moving or was dead, so a bat shot down beside a live one fell at once; retail's hung in the air till the live one moved off, then dropped with the fall speed it had gathered. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the dead bat recorded; it and Lara match retail tick for tick) · Fix: trivial*

- **Found 2026-11-20** by the bot's chained run played by retail (CHAIN_r327): in Vilcabamba room 4 (the host's tick 27,647) the falling bat pushed Lara a few units further in retail than ours; `--watch 38` showed retail's bat hanging at its height while ours fell.

### 327. A forward jump that smashes into a wall as it lands skips the smash
*Closed 2026-11-20: bba5e78. Retail's ColForwardJump (0601c5cc) lets LaraDeflectEdgeJump (0601daf0) set the smash (fast fall, its animation from frame 481, speed a quarter, turned back) and then lands her by the forward jump's own rule: goal stop or run, speed 0, the smash animated on a frame. The next tick ColFastFall (0601c950), which lands whatever the fall speed, gives the landing animation. Ours landed by the state the smash had just set (the fall) and took the landing animation at once, keeping her speed; and our fall's landing waited for a fall speed. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara matches retail through the landing) · Fix: small*

- **Found 2026-11-20** by the bot's chained run played by retail (CHAIN_r326): in Vilcabamba room 50 (the host's tick 47,871) retail's Lara landed a jump onto a ledge with the smash animation for a tick; ours went straight to the landing.

### 326. A key chosen at the keyhole that opened the ring goes in a tick late
*Closed 2026-11-20: a208470. Retail's KeyHoleCollision (0602b30c), like the puzzle holes' and the Midas hand's, opens the ring from inside the tick as Lara meets the hole, and uses what was chosen as the ring returns, in that same tick: she is aligned and her use animation set before the next tick steps it on. Ours opened the ring and used the key at the next tick's collision, after her animation had stepped: a tick behind retail from then on. The ring a hole opened now uses its item as it shuts, before the tick after. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen; Lara matches retail from the tick after the ring) · Fix: small*

- **Found 2026-11-20** by the bot's chained run played by retail (CHAIN_r325): at Vilcabamba's first keyhole (the host's tick 45,556) retail's Lara was a frame further into the use animation than ours.

### 325. Lara aims at the middle of a target's box rounded down, where retail rounds toward zero
*Closed 2026-11-20: e940ed2. Retail's find_target_point (0601fbc4) halves the sum of the box's two sides by dividing (toward zero); ours shifted (down), a unit off for an odd negative sum. With a bat almost straight over her that unit turns the aim by a fraction of a degree: in Lost Valley her left pistol kept its lock a tick longer than retail's and fired a tick early. Her arms now match retail tick for tick there; both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, g_Lara's arms read tick by tick) · Fix: trivial*

- **Found 2026-11-20** by the bot's chained run played by retail (tools/retailrun.py, CHAIN_r324): the control seed parted at the host's tick 45,018 (two random numbers early in ours: the pistol shot's scatter). Retail's arm angles were 54 units off ours from tick 45,012 on, while the bat fought her from 800 units over her head.

### 324. A creature crossing into a room reads the floors round it from the room it left
*Closed 2026-11-20: 882d6ae. Retail's CreatureAnimation reads the floor at the creature's new spot with GetFloor, whose room it updates, and tests the floors within its radius (Box_BadFloor) from that room; ours started those tests from the room the creature was in. Where it crosses a portal, the room it left reads the wall beside the portal: the bear walking from room 93 into 85 in Vilcabamba was pushed back and turned twice as fast. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the bear recorded) · Fix: trivial*

- **Found 2026-11-20** by the bot's Vilcabamba run played by retail (tools/retailrun.py): the logic seed parted at tick 29,060 (one random number fewer in ours, the bear's); the bear (`--watch 86`, from a save state at tick 24,024) had parted at 28,970 at the portal between rooms 93 and 85.

### 323. A creature given an AI slot keeps whatever its mood field held
*Closed 2026-11-20: 9d338d3. Retail's InitialiseSlot (`06023278`) starts every creature it gives an AI slot bored; ours set the slot's turn but left the mood field as it was (the item keeps it, sharing its storage with other fields): Vilcabamba's bat 11, waking for the first time, held stalk and, Lara in its zone and no box asked for, went straight to attack (retail: bored, then stalk, a random box). Now bored, as retail. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the bat's mood recorded) · Fix: trivial*

- **Found 2026-11-20** by the bot's Vilcabamba run played by retail (tools/retailrun.py): the logic seed parted at tick 26,062 with Lara the same, retail taking 9 random numbers that tick and ours 7; bat 11 (`--watch 11`) was mood 0 then 3 in retail, attack in ours.

### 322. A creature moving backwards never halves its turn near its target
*Closed 2026-11-20: a78e1e1. Retail's CreatureTurn (`0600be48`) halves the turn when the target is behind and within its turning circle, comparing squares: `x*x + z*z < range*range`, range = speed << 14 / maximum turn. A crouching wolf backs off (speed -6), so its range is negative; squared, retail still halves; ours compared the distance with the negative range and never did. Now squares in 32 bits as the SH-2 multiplies. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the wolf and its target recorded) · Fix: trivial*

- **Found 2026-11-20** by the bot's Vilcabamba run played by retail (tools/retailrun.py): Lara parted at tick 24,686, pushed by wolf 13 three ticks early in retail; the wolf (`--watch 13`, its target recorded too) had parted at 24,542 with the same target, turning 91 in retail and 182 in ours.

### 321. Creatures test "farther than" on a rounded-down distance
*Closed 2026-11-20: 179ce6e. Retail's creatures compare the squared distance (CreatureAIInfo's, `06009950`) with a squared range, `distance > range * range`; ours took the whole-number square root first, so a creature just past a range (its square root rounding down onto it) counted as within it. Eleven "farther than" tests (the wolf, bear, crocodile, T-rex, Larson, the skateboard kid, the cowboy, Mr. T, the mutants) now use the squared distance; "nearer than" tests were already the same either way. A stalking wolf just past three sectors drew a howl roll in ours (a random number retail didn't take). Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen) · Fix: trivial*

- **Found 2026-11-20** by the bot's Caves run played by retail (tools/retailrun.py): the logic seed parted at tick 8,727 with Lara the same; ours took two random numbers in that tick (the stalking wolf 26 and the sleeping wolf 27), retail one.

### 320. A creature exactly a quarter turn off its way turns at half its rate
*Closed 2026-11-20: bf41e87. Retail's CreatureTurn (`0600be48`) halves the turn only past a quarter turn (its test: `(angle + 0x4000) & 0xffff > 0x8000`); ours halved at exactly a quarter turn too. A wolf stalking under Lara turned one degree, not two, and the push she got falling onto it a few ticks later differed by 3 and 8 units. Both attract demos still match retail.*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen, the wolf recorded) · Fix: trivial*

- **Found 2026-11-20** by the bot's Caves run played by retail (tools/retailrun.py): Lara parted from retail at tick 8,795 falling onto a wolf in room 14; with the wolf recorded in retail's place (`--watch 26`), the wolf had parted at tick 8,766, turning 364 in retail and 182 in ours.

### 319. A new level's first tick sees the press that shut the last menu
*Closed 2026-11-20: 7f56996. The level is loaded inside the tick whose press shut the stats screen or "Save Game?", and our first tick of it ran at once with that tick's pad: Lara set off on the button (a jump from the Save prompt's A). Retail's ControlPhase reads the pad again for the level's first tick, after the load, when a player has let go; ours now runs it with nothing held. The same for a game loaded from the passport.*

*Severity: visible · Confidence: confirmed (retail run in Mednafen) · Fix: trivial*

- **Found 2026-11-20** by the bot's Caves and Vilcabamba run played by retail (tools/retailrun.py): at Vilcabamba's first tick retail's Lara stood (animation 103), ours had started a jump (animation 73).

### 318. Running into a wall, Lara answers the pad a tick early
*Closed 2026-11-20: a344925. As retail's LaraColRun (`0601c374`): against a wall high enough to splat she takes the splat state, and past the run cycle's frames keeps it with the stand animation for one update (the splat's handler ignores the pad); against a low wall the stand animation comes with her state kept. Ours set the stand's state. The bot's whole Caves run played by retail now matches every tick (25,869).*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen) · Fix: trivial*

- **Found 2026-11-20** by the bot's Caves run played by retail (tools/retailrun.py): after Lara ran into a wall at room 33, the bot's turn started a tick earlier in ours, and every tick after was a tick ahead of retail's.

### 317. Pulling a switch, Lara's animation starts a frame on, and the switch a step behind
*Closed 2026-11-20: 9f20f2b. As retail's SwitchCollision (`0602b0d0`) and SwitchCollision2 (`0602b1fc`): Lara animated till she's in the pull, its first frame (OpenLara stepped one more), and the switch animated a step at once. The bot's Caves run played by retail now matches to tick 8,000 (it parted at 7,251).*

*Severity: subtle · Confidence: confirmed (retail run in Mednafen) · Fix: trivial*

- **Found 2026-11-20** by the bot's Caves run played by retail (tools/retailrun.py): at the room 9 switch, Lara's pull animation (63) began at frame 962 in ours, 961 in retail, every tick after a frame apart.

### 315. Darts hit Lara at once and never push her
*Closed 2026-11-20: 2e6ccc6. As retail: a dart touching her pushes her out of it (ObjectCollision, `0600ec4c`) and takes its 50 at its own next update (DartsControl, `060304b4`), the touch cleared as it animates (AnimateItem, `0600f894`). The bot's Caves run played by retail now matches past the darts.*

*Severity: gameplay · Confidence: confirmed (retail run in Mednafen) · Fix: small*

- **Found 2026-11-20:** the playtest bot's Caves run played by retail (tools/retailrun.py) matched ours tick for tick (Lara, her animation, the logic seed) for 426 ticks; at 427 retail's dart pushed her 124 units and took 50 health the tick after, ours missed her (the dart was 412 behind: issue 316).
- Ours hit in the collision itself, with no push; and the touch was never cleared, so a dart that had touched her took 50 every update till it hit a wall (seen once the push was in: dead at the dart steps).

### 286. Coming back from the inventory, room textures show their lower detail for a frame or two
*Closed 2026-11-19: 7e38918. Not lower detail: the first scene frame after the inventory planned its objects' part of the command list by the inventory frame's few draws, and cut about 90 commands (the trees and plants at room 51 gone for a frame). Only a scene frame sets that count now; Mednafen, room 51 (clipdisc at 51@41188:3584:36270): the first frame back 611 commands, was 517, as the frames after. Saturn not seen.*

*Kind: look · Size: about 2,500 pixels a frame of the top of the frame, two frames, at the valley's room 51 · Fix: to be costed*

- Reported in play as trees flickering on unpausing, at room 51, 41188, 3584, 36270. Mednafen, the same pause with and without floors on VDP2, pixels changed from frame to frame in the top of the frame: with 569, 2,789, 2,493, then 22; without 774, 3,349, 2,575, then 761: VDP2 isn't the cause.
- The inventory takes the texture cache's first slots for the item textures (`detailSuspend`, `saturn/detail.cpp`). Back in the game the faces whose textures those were draw lower detail till theirs are uploaded again. To read on the Saturn, where it may differ: a disc with no plane at the same spot.

### 287. The T-rex's music isn't heard on the Saturn
*Closed 2026-11-19: heard on the Saturn at main (4eb7939 plus test spots): Lara on the Caves' track 16 trigger (room 33, its wolf moved away; `AT_START=33:1:4 AT_PLACE=53@27:7680:8960:83456`), the Saturn's capture matches track 16 itself (loudness every 50 ms against the disc's track, 0.999) and Mednafen's run (0.985) for its 28 s. At the T-rex's own trigger (valley-music) a test build reading the CD block on the bench page shows track 16 playing, its position moving, until he kills Lara about 6 s later and the music stops, as retail's; his footsteps drown the track's quiet start there, which may be what was heard as silence. Root cause of the November report not pinned: the CD code has changed since. The bench row is shelved in a stash. Reopen if play says otherwise.*

*Kind: audible - Size: the track that plays as he wakes - Fix: root cause not found yet, one Saturn run to settle it*

- Reported in play. The trigger is the row of sectors room 56 x 4-9, z 3 and room 57 x 1-3, z 3: `SOUNDTRACK(16)`, and it wakes item 55. The bench page reads track 16 on the Saturn, so the game asks and the CD block didn't refuse: a refusal or an end of play would put the level's track 5 back within a frame (`game.h gameUpdate`).
- Mednafen plays it (`tools/hwtest.sh valley-music`, level started on the trigger, sound recorded): silence to loud from the trigger, loudness about 11,000 RMS, then track 5 again 38.8 s later, the track's length. The track's file on the disc is loud and whole. So game logic and data are right, and the fault is the Saturn's alone.
- Differences to test: since pipelining (33102ae) the trigger's CD command comes from the slave, mid-frame, where the level's start track comes from the master. And the original asks for index 0 up to index 1 of the track (0603c75c, 06043c8c), ours index 1 up to index 99.
- Test build on branch `water` (../trs_water, disc `build/disc_w_valley-music`): the bench page's bottom row reads the CD block's own status, track and position (Mednafen, playing: `cd 03 trk 10 idx 01 fad 026459`, track in hex), and the menu row `CD play` plays 16 or 5 from the master, as ours, as the original or stopping first.

### 179. No stereo pan
*Closed 2026-11-19: 76575ee, panned as TRX (the user's call): from the camera, the far side down 2.5, 6 or 8.5 dB by the sine of the turn, updated every frame with the slots (182). Seen in Mednafen writing DIPAN 00, 10, 11 in the Vilcabamba demo; on the Saturn (2026-11-19, valley-music recorded through the capture) the right channel runs up to twice the left while the T-rex is on the right of the picture, so the sides are right.*

*Severity: audible · Confidence: confirmed (code; which side is left needs a
listen) · Fix: small to medium · Audit: SND-5*

- **Retail:** Sound_Effect (`060236e0`), UpdateSlotParams (`06023da0`), TL + pan
  (`06046b28`).
  - pan = phd_atan(src.z − lara.z, src.x − lara.x) − (lara.y_rot + torso_y_rot
    + head_y_rot).
  - Pan is forced to 0 when the distance is 0, the position is NULL, or the
    sound info has flag 0x1000.
  - The driver writes DIPAN = (pan >> 11) & 0x1F. `06045a0e` is >> 8, then
    `&0xF8 << 5` in `06046b28`.
  - So 0 to +180° goes 0x00 → 0x0F (centre to full side). Just past 0 on the
    negative side jumps to 0x1F (full other side), returning to 0x10 (centre) at
    −180°. This is a retail quirk.
  - Pan is updated every frame for positioned sounds.
- **Ours:** `sndPlaySample` (`saturn/sound.cpp`) always posts pan 0 (centre),
  which `saturn/sound.68k` writes with send level 7.
- **Effect:** everything is centred in ours; retail pans relative to Lara's
  facing.
- **Fix:** pass the angle to `sndPlaySample`, write DIPAN, and update it per frame
  (needs issue 182).
- **Decided 2026-11-18:** pan smoothly as TRX does (`sound/common.c` M_GetPan: from the camera, full to one side at 90 degrees), not retail's jump just left of centre.

### 182. The sound-slot model doesn't match retail
*Closed 2026-11-19: 76575ee. 16 slots keyed by id and place (retail's 24 less its 8 loops); WAIT holds, RESTART starts over, mode 3 never plays; each frame a placed sound's level and pan follow it, one out of hearing stops, an ended one frees its slot; the driver gives each play its own voice. Still 8 voices and the decode budget (the "more voices" lever below stands).*

*Severity: subtle to audible · Confidence: confirmed · Fix: medium to large ·
Audit: SND-8*

- **Retail:** Sound_GetSlot (`06023af4`), the slot loop (`06023c7c`),
  UpdateSlotParams (`06023da0`).
  - 24 slots of 20 bytes (`DAT_06078cc8`). The first 8 are reserved, one per
    looped (mode 2) sound (`DAT_060723b8`).
  - A slot is keyed by (sound id, position pointer).
  - Modes:
    - WAIT (0): if the same id and position is still playing, do nothing.
    - RESTART (1): restart it.
    - Mode 3: never plays.
  - Every frame, volume and pan are recomputed from the stored position pointer
    for positioned sounds still playing, and finished slots are freed.
  - Up to 32 hardware voices.
- **Ours:** `sndPlaySample` (`saturn/sound.cpp`), the sound CPU's voices
  (`saturn/sound.68k`).
  - Keyed by sample index only. Two emitters of the same sound share one voice:
    for WAIT and LOOP the second call only rewrites the volume, and for REPLAY it
    cuts the first.
  - Two variants of one WAIT sound can overlap.
  - Volume is never updated after key-on (only when the sound is played again),
    and there is no pan.
  - 8 voices. A new sound is dropped when they're all busy, or when decoding it
    would take the sound CPU past its budget (`DECODE_BUDGET`) and every voice
    decoding is as loud or louder; otherwise the quietest decoding voice gives
    way. Retail's 24 slots never decode anything.
- **Effect:** two wolves, darts or gunmen collapse into one sound. Moving sources
  (boulders, running creatures) don't fade or pan as they move.
- **Fix:** port the slot table into `soundPlay` and `sound.cpp`.
- **More voices, a possible lever (2026-11-11):** the 8-voice limit comes partly from the sound
  CPU's decode budget. The sound chip's own DSP (in the SCSP, not the SCU DSP that does our scene
  work) is unused in ours. It could take the PlayStation ADPCM decoding off the 68000: the same
  sound, with the 68000 free for more voices. Celeriyacon's sound driver decodes ADPCM on it.
  Unproven: the PlayStation format changes its filter every 28 samples and the DSP has no
  branches; the DSP runs one fixed step per 44.1 kHz sample while our voices play at many pitches;
  its work area takes sound RAM from the pre-decoded copies (16 KB at least, from memory, to check);
  and whether its reads slow the 68000's. Using it for vertices (Jollyroger's 2026 demo) was ruled
  out for us: every vertex would cross the slow bus to sound RAM and back.

### 314. The attract demos part from retail's: creatures steer for other points
*Closed 2026-11-18: both attract demos match retail tick for tick to their ends on the host build: Lara and the logic random seed every tick (Vilcabamba 1,020 ticks, Lost Valley 921, against whole retail runs), and every recorded field of wolves 13, 14, 18 and the bear; eight logic fixes from retail, listed below.*

*Severity: visible · Confidence: confirmed (recorded) · Fix: medium*

- **Found 2026-11-18** playing Vilcabamba's demo (162) on the host logic build (`DEMO=1`) against retail recorded in Mednafen from boot: Lara matched retail for 306 ticks, then a wolf that should have bumped her was 1,400 away and she left the route.
- **How it was run down:** retail stopped at every ProcessDemoInput (`06011f48`, once a tick) in Mednafen, Lara, the logic RNG's seed (`06060d34`) and each watched creature's item and creature block read before the tick (scratchpad `retailcreature.py`; the block: +0 head, +2 neck, +4 max turn, +0xc mood, LOT from +0x10: +0x24 target box, +0x26 required box, +0x28 its target point; +0x34 the creature's target), against the host's `TINFO=ITEM` (nav state, waypoint, seed each tick) and `RNG=1` (each logic random number's caller, addr2line), compared field by field (`navdiff.py`); a field's writer found with Mednafen watchpoints (`retailwrites.py`).
- **What differed, each fixed from retail:**
  - Boxes' far sides are the last unit inside in retail: TargetBox's point and the stalk and escape tests' box middle a unit off (the middle put a box out of stalking range a tick early, and every random number after parted) - 4b76b78.
  - The random box is count x random / 0x7FFF on the Saturn (a multiply-divide in CreatureMood), not >> 15 - 4b76b78.
  - A creature's fall and a gunman's drop are picked in its own control the tick after the hit, as retail's (the wolf's random number moved a tick) - 4b76b78.
  - Lara's jump from the crouch sets its direction in the crouch (LaraAsCompress): a back jump's first tick went forward - 9823b3c.
  - Items start with no next state (InitialiseItem): the bear stood a tick longer on waking - 3976baf.
  - Shots at a corpse still take its health (HitTarget) - a2d06bc.
  - A water current crossed on land waits until Lara swims (current_active): Lost Valley's dive - 5d6942d.
  - Spheres and joints turn with a creature's head and neck (GetSpheres, GetJointAbsPosition), and an item's floor is set as it's created (item->floor) - 19c82ab.

### 139. The Gym ending waits 90 trigger hits; retail waits 150
*2026-12-14: kept as it is (the user's call, again).*
*PS1 gap (2026-12-05): the PS1 (`800217dc`) and TRX end the Gym after 120 hits and reset the count.*
*Closed 2026-11-18: the Saturn's 150 trigger hits (5 s), counted from 0 each visit as TRX's (retail never resets its count, so a second visit would end at once); the user's call.*

*Severity: subtle · Confidence: confirmed · Fix: trivial · Audit: LVL-29,
SND-C8*

- **Retail:** TriggerCDTrack (`06011488`) uses a static counter starting at 150
  (`DAT_06060c14`), never reset.
- **Ours:** `openlara/lara.h:4192-4194` uses `gymTimer > 90`.

---

### 162. No "Press START" title screen, no attract demos, no return to it
*Closed 2026-11-18: e9bafec, Press START (B on the title's ring and Exit to Title come back to it) and the attract demos, Vilcabamba then Lost Valley, played from DEMODATA a word a tick; checked in Mednafen on the release disc left alone. The demo parts from retail's after 306 ticks: issue 314.*

*Severity: visible · Confidence: confirmed · Fix: medium (screen), large (demos)
· Audit: INV-25*

- **Retail:** main (`06032d94`), Press START (`060334d0`), StartDemo
  (`06011d48`), ProcessDemoInput (`06011f48`).
  - After boot: USATIT with a static "Press START button" (bottom, y −22) and CD
    track 2.
  - After 600 idle vblanks (10 s) it plays an attract demo, alternating City of
    Vilcabamba and Lost Valley (DEMODATA LEVEL2 and LEVEL3A).
  - A demo uses fixed RNG seeds, Lara with pistols only, a flashing "Press START
    button" and "DEMO PLAY" top left. START or the end of the data quits it.
  - START goes to the title ring on USAOPT. B on the ring, and Exit to Title,
    come back to this screen.
- **Ours:** `saturn/main.cpp:70-78`, `os.cpp:106-111`. Straight from the CAFE
  FMV to the ring. No Press START, no demos, and B does nothing.
- **Needs:** demos need deterministic logic (issue 202).
- **Decision (the user, 2026-11-18):** build them: the attract demos are an
  important feature. Retail feeds the demo one input word a tick inside
  ControlPhase's loop (ProcessDemoInput in place of the pad read), so a demo
  plays the same at any frame rate; ours reads the pad once a drawn frame and
  hands it to every tick of that frame, so the demo's input goes in the tick
  loop.

### 186. Exploding deaths play a sound in ours; retail is silent
*PS1 gap (2026-12-05): the PS1 plays 0xab at the burst where the Saturn calls 0xac (no sample): confirms the Saturn's is a slip; ours (171) is right.*
*Closed 2026-11-18: ours keeps sound 171 at the burst, the user's call (retail's silence is a missing sample). TRX plays its death sound there too (SFX_ATLANTEAN_DEATH, torso.c and centaur.c).*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-13*

- **Retail:** the Torso, the centaur and the mutant (`06024b34`, `06030cf8`,
  `06030ffc`) call SFX **172**, not TR1X's 171.
  - 172 isn't in LEVEL8C, 10B or 10C, so retail is silent there.
  - In LEVEL7B, 172 is the placeholder click.
- **Ours:** `openlara/enemy.h:2868`, `3043` and `3321` play 171.
- **Decision:** keep retail's silence, or keep 171?

### 218. The object cull sphere is smaller than the bounding box's corners
*Closed 2026-11-18: the 3/4 sphere stays, the user's call. The whole-game study below found nothing a player would notice (slivers at the frame's edge, never a pickup), and players of the engineering sample never remarked on draw distance. Reopen on a playtest report of something popping in.*

*Reopened 2026-11-18: the 7/8 sphere (past every corner) was tried and taken back. At the Cistern spot it let one more item through, 22 more draws a frame and its shadow, for a picture identical to the pixel (Mednafen), and with the other changes of the day the Saturn's master work there went 18.9 -> 22.9 ms. The fix to price is retail's own test: the box's 8 corners projected (S_GetObjectBounds), tighter than any sphere.*

*Severity: subtle · Confidence: suspected · Fix: small · Audit: GFX-14*

- **What showed up with the 7/8 sphere (2026-11-18):** at the Cistern spot, the extra item was a land rat (item 98, room 99, 4.7k units to Lara's side), wholly outside the frame: posed and its shadow cast for nothing on screen. So nothing popped in there; the bigger sphere only let in a model whose box is out of view, which retail's corner test culls.
- **Whole-game study (scratchpad cullstudy.py, every model placed in every level, every keyframe, posed vertices and box corners against the sphere; creatures at any yaw, everything else at its placed quarter turn):** how far a box corner reaches past the 3/4 sphere, the region retail draws and we can cull. Creatures: winged mutant 321 units, land crocodile 358, T-rex 345, gorilla 280, cowboy 270, Natla 289, centaur 223, raptor 219, Larson 201, skater 189, mummy 174, Kold 135, wolf 120, bat 99, bear 81, Pierre 59, lions 45, rats 44. Things that never turn: pushable blocks 119, falling floors 120, eggs 96-143, centaur statue 82, boulder 91; doors, switches, key and puzzle holes 0. At the frame's edge that is reach x 190.7 / distance pixels: 321 units is 15 px at 4 blocks, 7 px at 8, 4 px at 16. Pickups are sprites, tested against the whole frame (217), so no pickup is ever hidden by this. Nothing can be hidden in the middle of the view; the loss is a sliver at the frame's or a portal's edge, a frame or so early as the view turns.

- **Retail:** S_GetObjectBounds (`0x06037d04`) projects all 8 corners of the
  bounding box.
- **Ours:** `drawModel`'s cull sphere is 0.75 × the largest extent
  (`openlara/draw.h:678`). For a cube-like box that is less than the true corner
  distance (0.87 × the side).
- **Effect:** an item's corners may pop out early at the screen and portal edges.

---

### 155. Backup RAM handling differs
*3ccc2ed. Retail's boot check (not formatted, cartridge choice, too little room with YES/NO), a dated and verified file of a fixed 5,120 bytes, no prompts with saving off; tested in Mednafen on every page and both memories. Retail's checksum byte isn't copied: retail never checks it.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: INV-18*

- **Tested 2026-11-18 (Mednafen, f4e2f05 + later):** a crystal in the Caves (room 20): "Save Game?" YES, "Save Complete!", the file TOMBRAIDER_ / SAVE_FILE, 2,200 bytes in internal memory; walking off and loading Current Position from the passport puts Lara back at the crystal. Across a power cycle (a new Mednafen, the same backup RAM file), with her health poked to 500 before saving: the load brings back 500 and the crystal's spot. The "GBA" text came from builds before 7ddfb8a (issue 153): on a failed save they showed STR_GBA_SAVE_WARNING ("No SRAM or FRAM / Saves will be lost after GBA reboot!"); those strings are now unused. A save fails when internal memory is unformatted or full, which retail checks at boot and we don't yet (left: those checks and messages, the cartridge choice, the checksum and verify).

- **Retail:** backup init at boot (`0603b76c`), and the write (`0604605c`).
  - It checks System and Cartridge memory. If both exist, it asks: "MEMORY BACKUP
    / Which type of memory do you want to use? SYSTEM / CARTRIDGE".
  - It shows "not ready" messages, and "insufficient memory … An additional 55
    blocks … Do you still wish to start the game? YES/NO". YES disables saving.
  - It keeps one file: name "TOMBRAIDER_", comment "SAVE_FILE", 0xD7C bytes,
    with a checksum (`0602cce8`) and a verify.
  - Gamma and the control method are not saved.
- **Ours:** `saturn/backup.cpp:53-66`, `saturn/os.cpp:30-77`.
  - Internal memory only, with no boot checks and no messages.
  - Two files: TOMBR_SAVE (its comment is the level's file name) and TOMBR_CFG.
  - `osSaveSettings` rewrites backup RAM on every option toggle.
- **2026-11-18:** the settings file went with issue 145 (Gamma and the control method aren't saved, as retail's), and the game keeps one file, named as retail's (TOMBRAIDER_, comment SAVE_FILE). Left: the boot checks and messages, the System/Cartridge choice, retail's fixed size (0xD7C), and the checksum with its verify.

### 194. Retail CD music is mono (left channel only); ours is stereo
*Closed 2026-11-18: the user's call, keep stereo; retail's mono music (a driver bug) isn't reproduced.*

*Severity: audible · Confidence: confirmed (code) · Fix: small, if wanted ·
Audit: SND-C9*

- **Retail:** the CD send level (`06046d2c`).
  - Slot 16's send register is written as 0xB0 (EFSDL 5, centred).
  - The right-channel write goes to `0x25B00226`, slot 17's LEA register, by
    mistake. SCSP init (`06046192`) zeroes slot 17, so the right channel is never
    mixed.
  - Also, retail's voice search uses slots 0–31, so a 17th sound effect landing
    on slot 16 zeroes its send level and mutes the music until the next CD play.
- **Ours:** `saturn/sound.cpp:101-102` mixes left and right separately.
- **Decision:** this is a retail driver bug. The recommendation is to keep our
  stereo.

---

### 209. Shadows disappear when their owner is off-screen
*Closed 2026-11-18 (see git log): an out-of-sight model is posed bare when its shadow's call follows. Not yet seen in a view where it shows.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GFX-5*

- **Retail:** DrawAnimatingItem draws the shadow (the call near decomp.c:14064)
  before S_GetObjectBounds; DrawLara does the same (near 14247).
- **Ours:** `drawModel` returns at `sphereIsVisible` (`openlara/draw.h:704`)
  before reaching the shadow at line 737.
- **Effect:** a shadow vanishes while its owner (Lara above the frame, an enemy
  just off-screen) is out of view, even though the floor under it is in view.

### 312. A big pale-blue triangle across an Atlantis corridor
*Closed 2026-11-18: not a bug. The triangle is Atlantis' save crystal (item 142, type 83), which stands on the very spot the test put Lara (45568, -14592, 62976): VDP1's command at 0x0d620 is an untextured gouraud polygon, colour 0xE734 (pale blue), corners (240,205) (148,237) (183,104), the crystal's facet seen up close in the corridor.*

*Kind: visible · Size: unknown · Fix: not looked into*

- Seen 2026-11-18 in Mednafen while testing issue 212: `tools/hwtest.sh at` with
  AT_LEVEL=LEVEL10B AT_ID=LVL_TR1_10B AT_START=73:1:5 AT_YAW=0xC000 (Lara at 45568, -14592,
  62976, facing -x down the corridor towards the doppelganger's arena). From about frame 1720 a
  large textured pale-blue triangle stands between Lara and the far wall, from her back down to the
  lower right of the frame, and stays as she draws her guns.
- Not the doppelganger: it shows with her drawing switched off. Perhaps a near face (263) or a
  room face of the next room; not traced.

### 177. Retail's per-sample volume halving isn't reproduced
*2026-12-14: with the PS1's mix (411) the halving gives way to the PS1's square law, which every sound with no place that isn't a loop takes.*
*Closed 2026-11-18 (see git log): unplaced plays of the halved sounds at half level.*

*Severity: subtle to audible · Confidence: confirmed · Fix: small · Audit:
SND-3*

- **Retail:**
  - `DAT_06063218` halves the volume (vol >> 1 before mapping, about −11 dB) for
    SFX 0 variants 0–3, 2, 22, 37, 108, 110, 116 and 147.
  - The halving is applied only at key-on. The per-frame update (`0603c720`)
    re-applies the full volume to positioned sounds.
  - So the halving lasts the whole sound only for sounds with no position: ring
    rotate 108, controls select 110, the medipack 116, and the earthquake rumble
    147.
- **Ours:** not in `sfx.py` or `sound.cpp`.
- **Effect:** the inventory rotate, controls select and medipack sounds are about
  11 dB louder than retail.
- **Fix:** a table in `sfx.py`, and an attenuation bit in the offsets.

### 217. Item sprites are culled to the room's portal window and depth-biased
*Closed 2026-11-18 (see git log): item sprites against the frame at their own depth.*

*Severity: subtle · Confidence: likely · Fix: small · Audit: GFX-13*

- **Retail:** S_DrawSprite tests a sprite only against the full 352×224 screen
  (`DAT_06063c4c` and 50), not the room bounds, and sorts it at its own z.
  Verified for the culling; the sort units weren't decoded.
- **Ours:** `saturn/render.cpp:2439` culls against `viewport`, which is the
  room's clip, and line 2462 sorts at z − 128.
- **Effect:** rarely, an effect whose room is stale gets culled, or blood shows in
  front of the face it should sit behind.

### 216. The flickering-lights effect is off by 1–3 frames
*PS1 gap (2026-12-05): the PS1 has flip effect 16, Flicker (`80027d60`, table `8007180c`, 17 entries); no Saturn level uses it.*
*2026-12-13: back in the game with 406 (Atlantis' start takes the PS1's trigger), at the PS1's ticks 90, 92, 105, 107, 126.*
*Closed 2026-11-18 (see git log): the Saturn has no flicker effect (its table ends at 15, no level uses 16): removed.*

*Severity: subtle · Confidence: confirmed against TR1X (Saturn not checked) ·
Fix: small · Audit: GFX-12*

- **Retail:** TR1X `effects/flicker.c` flips the room at timer values 90, 92, 105
  and 107, and again once the timer passes 125.
- **Ours:** `openlara/level.h:380` uses {90, 93, 105, 108, 123}.
- **Effect:** the second and fourth darks last 3 frames instead of 2, and the
  lights come back on 3 frames early.

### 211. Distant objects fade fully to black; retail keeps the lit side faintly visible
*Closed 2026-11-18 (see git log): the fogged light clamped at 8191.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GFX-7*

- **Retail:** Output_CalculateLight (`060388ec`) clamps the light adder to 0x1FFF
  after adding fog (asm `0x06038a12`–`0x06038a22`). The per-vertex shade is then
  clamped to 0..0x1FFF, so at full fog the lit side stays at 0x1FFF − range.
- **Ours:** `openlara/draw.h:133` caps at 8191 + gLightRange, with the comment
  "the fog darkens the side facing the light to black too". That describes a
  deviation from retail.
- **Effect:** enemies and Lara 15–20 sectors away go fully black in ours. On
  retail their lit side stays a dim grey.
- **Fix:** clamp to 8191.

### 204. getFrames has an extra no-interpolation branch
*Closed 2026-11-18 (see git log): as retail's. Kept at its cost at the ledge, the user's call (2026-11-18).*

*Severity: subtle · Confidence: likely · Fix: small · Audit: MATH-12*

- **Cost (2026-11-18, root-caused):** the ledge's two sleeping wolves. Their pose sits 1 frame into their sleep animation's last step, which past the end is cut to 3 frames, so retail's rule lerps them every frame (1/3 toward the next keyframe in the data) where the old branch drew keyframe A. 52 joints lerped a frame: Mednafen poseAsm 1.34 -> 2.19 ms a list (+24k cycles, +15k instructions); Saturn ledge pose 2.60 -> 3.47 ms on the master, and the slave's jobs 3.57 -> 4.26 (it takes over joins the busier master leaves). Awake wolves in their lerping animations cost the same as before. The user's call (decisions table). 1c5cf52 draws frame B with no lerp when an animation is held at its very end, as retail's exact lerp lands there (the pose drew 3/4 of the way for a cut rate of 4).

- **Retail:** GetFrames (`06014dc4`) always interpolates toward the next keyframe,
  and only adjusts the rate.
- **Ours:** also sets `indexB = indexA` when `indexB·rate >= frameEnd`
  (`openlara/item.h:157-160`), which turns interpolation off.
- **Effect:** only animations whose frameBegin is at most the rate (an object's
  first anims) lose interpolation on their last partial segment.

---

### 203. anglesFromVector lacks retail's overflow guard
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: MATH-11*

- **Retail:** phd_GetVectorAngles (`0603c9ec`) shifts x, y and z right by 2
  until each fits int16, then sign-corrects the pitch.
- **Ours:** `phd_atan(phd_sqrt(x·x + z·z), −y)` (`openlara/common.cpp:1068-1072`).
- **Error:**
  - The pitch is 1 angle unit lower in 74% of random cases (0.0055°,
    negligible).
  - For horizontal lengths over 65535 the square wraps and the pitch is wrong.
    For example, (50000, 1000, 50000) gives −393 instead of −143. That isn't
    reachable in normal play.

### 202. RNG seeds: every level start has the same seed, and saves restore it
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: MATH-10*

- **Retail:**
  - Both streams use the same LCG: seed·0x41C64E6D + 0x3039, output
    (seed >> 10) & 0x7FFF. Random_GetControl is `060168f8` (seed
    `DAT_06060d34`) and Random_GetDraw is `06016940` (seed `DAT_06060d38`).
  - Both seeds are 0xD371F947 at power-on, and are reseeded only by StartDemo
    (`06011d48`).
  - The RNG state carries across levels and isn't restored by loading a save.
- **Ours:**
  - Both seeds are set from `osGetSystemTimeMS()·3` and `·7` at every
    `startLevel` (`openlara/game.h:248-249`). That function returns 0
    (`saturn/os.cpp:23-26`), so both seeds are 0 at every level start.
  - The seeds are saved and restored with saves (`game.h:38-39`, `95-96`).
- **Effect:** every level start plays out with the same random decisions, and
  reloading a save reproduces the same outcomes; retail's vary.
- **Stream deviations found:**
  - The enemy-miss ricochet uses the logic stream (`enemy.h:2261-2263`); retail
    uses the draw stream.
  - Camera shake uses no RNG at all (issue 17).
  - `RAND_LOGIC` uses >> 15 where retail uses /0x7FFF at a few sites, which is
    negligible.
- **Fix:** seed 0xD371F947 once at boot, don't reseed per level, and don't save
  the seeds. Demos (issue 162) need this.

### 200. The catch-up cap is 10 ticks; retail's is 10 vblanks (5 ticks)
*Closed 2026-11-18 (see git log): MAX_UPDATE_FRAMES 5.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: MATH-8*

- **Retail:** ControlPhase (`0600f66c`).
  - nframes is counted in vblanks and capped at 10. Each call adds
    nframes·0x8000 to frame_count (`DAT_06060c10`), and one tick runs per
    0x10000. So at most 5 ticks run per displayed frame, and below 6 fps the game
    goes into slow motion.
  - Input is read per tick (`060374b4`).
  - Each tick runs items, effects, LaraControl (`06020144`), CalculateCamera
    (`0600d128`) and Sound_UpdateEffects (`06014fbc`), increments the timer
    (`DAT_06092484`), and counts the health bar down (`DAT_0606280c`).
  - nframes comes from S_DumpScreen (`06037a8c`). After waiting for the flip
    (`06005e1e`), it returns the 60 Hz count (`DAT_06063888`), which the
    interrupt handler (`0603938c`) increments.
- **Ours:** `delta = min(ticks, MAX_UPDATE_FRAMES)`, which is 10 ticks
  (`saturn/main.cpp:119`, `openlara/common.h:469`, `game.h:290`).
- **Effect:** none at 10 fps or above; at 20 fps both alternate 1 and 2 ticks.
  Between 3 and 6 fps ours runs up to twice as many ticks per frame as retail.
- **Fix:** cap at 5.

### 199. Our sin/cos lookup rounds the angle the wrong way in mirrored quadrants
*Closed 2026-11-18 (see git log): the game's sin and cos equal retail's at all 65536 angles; the renderer keeps a >> 4.*

*Severity: subtle · Confidence: confirmed (exhaustive over all 65536 angles) ·
Fix: small · Audit: MATH-5*

- **Accuracy study (2026-11-18, host logic build, Vilcabamba, 1,800 ticks of the same pad input, old sines against retail's):** Lara's paths match to the unit for 215 ticks, then differ by 1 unit (78165 against 78164) and stay 1 apart till tick 450; by tick 600 a collision went the other way and they are 1,548 units apart, in different rooms by tick 750. Played by hand nobody could see 1 unit; it matters wherever pad input is replayed: the attract demos (162), the playtest bot's routes, and anything meant to play out as retail's does. Cost: sincos is 2 lookups with a branch each, 25 instructions against 13 (GCC -Os); a handful of hundreds a tick, well under 0.1 ms (the slave's whole update at the ledge went 1.46 -> 1.53 ms on the Saturn over every logic change of the day). The old one is faster; retail's is right.

- **Retail:** phd_sin (`0603e0b0`) and phd_cos (`0603e0a8`), with helpers
  `0603e104`/`0603e134` and the table at `0x060659C0`, identical to TR1X's. The
  angle is folded into 0–90° before >> 4, which amounts to using ceil(a/16) in
  the mirrored quadrants.
- **Ours:** `gSinCosTable[a >> 4]` (`openlara/common.h:2771-2777`) always rounds
  down. Values at multiples of 16 match exactly.
- **Error:**
  - For 92.6% of angles in every quadrant, one of the two values is one table
    step off: sin in quadrants 1 and 3, cos in quadrants 0 and 2. That is at most
    26/16384, about 0.082°.
  - In per-tick movement the integer step differs on 2.7% of headings at speed
    30, 4.6% at 50 and 9.2% at 100.
  - So positions drift slowly and deterministically (Lara, enemies,
    projectiles), and matrices differ slightly.
- **Fix:** read sin and cos as two 16-bit lookups, with the quadrant-dependent
  index ((a + 15) >> 4 in the mirrored quadrant). About 1–2 extra cycles.

### 197. Other approximate divides where retail divides exactly
*Closed 2026-11-18 (see git log): the game's bounds lerp and alignment step divide exactly. The drawing's root-offset lerp in pose.s stays on the table, with issue 198's drawing-only lerp work; matrixLerp is unused.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: MATH-3*

- **Retail:**
  - GetBoundsAccurate (`06014e84`) computes a + (b − a)·frac/rate with the
    hardware divide (`060457f6`).
  - InterpolateMatrix (`06014a60`) divides exactly.
  - Move3DPosTo3DPos (`0600f504`) computes x·16/dist.
- **Ours:**

  | Code | Approximation | Error |
  |---|---|---|
  | interpolated collision bounds (`openlara/item.h:199`) | `(b − a)·(frac·(65536/rate)) >> 16` | ±1 unit in 25–50% of cases, always ≤ retail |
  | root offset lerp for drawing (`draw.h:343`, `559`) | same | same |
  | `matrixLerp`, for rates other than 2 or 4 (`common.cpp:1234`) | an 8-bit weight | about 0.4% of the keyframe difference |
  | alignment step (`item.h:536-544`) | 16·d / (sqrt >> 1) via FixedInvU; snaps at dist² ≤ 256, where retail snaps at isqrt ≤ 16 | steps up to 6–12% longer, so alignments to switches and pickups finish ±1 tick from retail |

  `FixedInvS` is unused.
- **Fix:** exact divides; it's a handful of calls per item per tick.

### 173. The ring camera's distance and perspective differ
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small (with issue 8) · Audit:
INV-36*

- **Retail:** the ring camera is 598 from the ring, at FOV 80° (focal about
  210 px on 352).
- **Ours:** 768 at focal 256.
- **Effect:** our ring is about 5% smaller, with flatter perspective.

---

### 172. Selecting Gamma in game exits the inventory
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: INV-35*

- **Retail:** Display_Inventory (`06017420`, case 8).
  - In game, selecting Gamma exits the inventory.
  - At the title, Controls and Gamma return to the ring.
- **Ours:** there's no Gamma item; see issue 145.

### 171. The medipack sound plays at the wrong moment and place
*Reopened and done the PS1's way 2026-12-14 (the user's call): the sound with a heal only (lara.h useItem), as the PS1 and TRX.*
*PS1 gap (2026-12-05): the PS1 and TRX play the medipack sound only after a real heal (UseItem), not on choosing it at full health.*
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: INV-34,
SND-B5*

- **Retail:** Option_DoInventory (`06026880`) plays SFX 116 when the medipack is
  selected in the ring, even at full health. It is positionless, always-on and
  halved in volume (issue 177).
- **Ours:** plays it only on an actual heal, at Lara's position
  (`openlara/lara.h:3906`).

### 170. Retail's level-skip code is missing
*PS1 gap (2026-12-05): the PS1 (`8002b070`) has a second hidden ring cheat: all weapons, 999 rounds.*
*Closed 2026-11-18 (see git log): the code, SFX 116, and Exit to Title finishing the level.*

*Severity: subtle · Confidence: likely (decoded) · Fix: small · Audit: INV-33*

- **Retail:** the inventory input routine (`06018bf8`) watches the inventory's
  last 8 inputs.
  - The sequence is STEPR, LOOK, STEPR, LOOK, STEPL, STEPL, STEPL, OPTION. With
    Method 1 that is Z Y Z Y X X X START.
  - It then plays SFX 116.
  - Choosing the passport's "Exit to Title" then completes the level instead
    (StartGame `06016214` checks `DAT_060627bc`).
  - The flag clears whenever the inventory opens, so the code must be entered
    with the passport open.
- **Ours:** none.

### 169. No pause on pad disconnect; only a pad in port 1
*Closed 2026-11-18 (see git log): port 1's first digital pad (id 0x02) or id 0x15 device (the Mission Stick, by its id), through a multitap; no pad opens the ring, but not on the HW_LOG test discs. The 3D pad in its analog mode (0x16) is no pad to retail: its peripheral library files it under 0x16 (generic handler 06005956) and the scan passes it by. The rig's pad is one (boot log PAD F116FFFF), which is why a rig run with the pause in measured the ring. Not tried with a multitap, a Mission Stick or a pulled pad. Since feab64a, the user's call (2026-11-18): the 3D pad in its analog mode is read too, by its first two bytes (the pad sets the directions, and L and R past a threshold on its triggers: SMPC User's Manual), and the test discs keep the no-pad pause. Mednafen, port 1 a 3D pad on analog: raw F116FFFF as the rig's, present, UP held moves Lara. Saturn, 2026-11-19 (s1119b, HEAD 76575ee, the rig's 3D pad on analog): the test discs at the ledge, the Cistern and the valley ledge ran their traces at 29.9 fps with the full frame's work, so the pad reads as a pad and the no-pad pause stays shut.*

*Severity: subtle · Confidence: likely · Fix: small · Audit: INV-32*

- **Retail:**
  - The pad scan (`06043720`) looks for a digital pad (type 0x02 or 0x15),
    through a multitap if one is present.
  - ControlPhase (`0600f66c`) opens the inventory when no pad is present.
- **Ours:** `saturn/input.cpp` reads a digital pad in port 1 only, and does
  nothing when it's missing.

### 151. Ring motion details
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: INV-14*

- **Retail:**
  - The current item stops spinning while L or R is held.
  - An item that was previously current unwinds at 0x200/0x100 per vblank, even
    after the ring stops.
  - Deselecting an item plays SFX 112.
  - The passport and the "Exit to Title" page close forward, to the last frame.
- **Ours:**
  - The item always spins.
  - The unwind finishes within the 12-tick spin.
  - No deselect sound (`openlara/inventory.h:1194`).
  - Items always close by reversing to frame 0.

### 149. The key ring pre-selects the matching key at a keyhole
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: likely · Fix: small · Audit: INV-12*

- **Retail:** opens the ring on index 0 (Inv_RingInit with the current item
  reset).
- **Ours:** `openlara/inventory.h:551-556` jumps to the matching slot.

### 148. Menu button roles differ
*Closed 2026-11-18 (see git log): as retail's; B at the title still does nothing, as there's no Press START screen to go back to (issue 162).*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: INV-11*

- **Retail:** Input_Update (`060374b4`) and Display_Inventory (`06017420`).
  - A and C both select; B goes back.
  - On the open ring only START closes it. B does nothing in game, and at the
    title it returns to the Press START screen.
  - START is ignored inside an item.
- **Ours:** `openlara/inventory.h:1161-1164`, `1000-1004`.
  - B also closes the ring, and C does nothing.
  - START inside an item backs out.
  - B at the title does nothing.

### 138. Small trap differences
*Closed 2026-11-18 (see git log): the first five as retail's; the flame's SFX 150 stays with issue 183's looped-sound decision.*

*Severity: subtle · Confidence: confirmed · Fix: trivial each · Audit: LVL-28*

- The swinging blade doesn't push Lara when inactive (`openlara/object.h:940`).
- The teeth trap spawns 2 blood splats; retail spawns 6.
- The dart ricochet lasts 4 frames; retail's lasts 6.
- The Damocles swords recompute the floor every frame while falling; retail
  uses the floor from init.
- The Thor kill check has an extra height condition.
- Flame emitter teardown doesn't stop SFX 150 (see issue 183).

### 137. Slope rounding and static collision radius
*Closed 2026-11-18 (see git log): retail's rounding, statics gathered with +50.*

*Severity: subtle · Confidence: likely (TR1X GetHeight/GetCeiling; Saturn not
checked) · Fix: small · Audit: LVL-27*

- **Slope rounding:** on one sign of each slant axis (positive for floors,
  negative X and positive Z for ceilings), ours rounds the other way from
  retail. Heights can differ by 1 unit per axis (`openlara/room.h:46-50`,
  `82-83`).
- **Statics:** static-mesh collision gathers nearby rooms with the exact radius
  and height; retail adds 50 to each (`room.h:282`).

### 136. The Mines cabin isn't solid and sets its flip as one-shot
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: trivial · Audit: LVL-26*

- **Retail:** the cabin (`060264f8`) is solid, and sets flipmap 3 without the
  once flag.
- **Ours:** `openlara/object.h:2111` has no collision, and adds the once flag.

### 135. Rolling block extras
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle (no current instance) · Confidence: confirmed · Fix: trivial
· Audit: LVL-25*

- **Ours:** adds a heavy trigger test (`openlara/object.h:1664-1665`) and a push
  collision; retail's rolling block (`060248c0`) has neither.
- **Ours:** `flipBlocks` (`level.h:271`) doesn't move rolling-block floors by
  2048, as retail's flip routine does.

### 134. Pushing and pulling blocks ignores static meshes
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: likely (TR1X TestBlockPush/TestBlockPull;
Saturn not checked) · Fix: small · Audit: LVL-24*

- **Retail:** rejects a push or pull blocked by a static mesh. It tests radius
  500 and height 1000 at the destination, and Lara's own radius at her position.
- **Ours:** `openlara/object.h:1092-1133` has no static test.

### 132. Keyhole and puzzle hole feedback differs
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LVL-22*

- **Retail:** KeyHoleCollision (`0602b30c`) and PuzzleHoleCollision
  (`0602b53c`) play "no" (SFX 2) once per Lara position when the hole is already
  used or she has no item. They require only the stand state.
- **Ours:**
  - Silent for a used hole (`openlara/object.h:715`).
  - Repeats "no" for as long as Action is held (`object.h:745`).
  - Also requires the plain-stand animation (`object.h:718`).

### 131. Underwater switches reach too far and can be pulled again mid-animation
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: trivial · Audit: LVL-21*

- **Retail:** SwitchCollision2 (`0602b1fc`) has a z reach of -1024 to +512
  (data at `0x06062cec`), and the switch must not already be active.
- **Ours:** `openlara/object.h:32-35` allows z up to +1024, and
  `object.h:493-520` has no status check.

### 73. A dead Lara keeps her weapon READY
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GUN-23*

- **Retail:** LaraGun (`0601f3f4`) forces ARMLESS when hp is 0 or below.
- **Ours:** `openlara/lara.h:3830-3835` returns early and leaves weaponState as
  it was.
- **Effect:** checks for READY (combat triggers, the health bar, the flash) still
  see a dead Lara with her guns ready. Almost never visible.

---

### 72. Shotgun pellets draw random numbers in a different order
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GUN-22*

- **Retail:** FireShotgun (`0601eb8c`) draws the y scatter, then the x scatter.
  FireWeapon then draws two more accuracy rolls (×0). That is 4 control-RNG
  calls per pellet.
- **Ours:**
  - `openlara/lara.h:3201-3202` draws 2 per pellet, x first.
  - The ± spread uses `>> 16` (floor) where retail truncates toward zero.
- **Effect:** nothing visible. The shared control-random sequence, which the AI
  also uses, drifts.

### 68. Pistol draw and holster frames are off by one
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GUN-18*

- **Retail:**
  - DrawPistols (`0601ec7c`) shows frames 5–22 and is ready at 23.
  - UndrawPistols (`0601ecf4`) shows 23 down to 6 and is armless at 5. From
    recoil it goes straight to frame 4.
- **Ours:** `openlara/lara.h:3310-3395`.
  - The draw shows 6–23, so the guns reach the hands a frame early.
  - The holster shows 23 down to 5, a frame longer.
  - From FIRE the holster takes two steps: frame 0, then AIM.
- **Fix:** port with absolute frames.

### 66. Creature bite blood doesn't move with the creature
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: subtle · Confidence: confirmed (PC code; the Saturn bite was not
checked) · Fix: small · Audit: GUN-16*

- **Retail:** CreatureEffect (`0600bf8c`; TR1X `box.c`) passes the creature's
  speed and y_rot to DoBloodSplat.
- **Ours:** `openlara/enemy.h:449` uses speed 0 and angle 0.

### 60. Selecting the current, holstered weapon in the ring draws it
*Reopened and done the PS1's way 2026-12-14 (the user's call): the gun she has, holstered, chosen again is drawn (lara.h changeWeapon). The 502,111-tick bot chain replays as before; a route that picks its holstered gun would now draw it, and a retail run would need retail patched to follow.*
*PS1 gap (2026-12-05): the PS1 (`800343a4`) and TRX draw the gun: `if (gun_status == 0 && gun_type == req) gun_type = 0`.*
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: gameplay (minor) · Confidence: likely (the decomp is unambiguous;
not seen running) · Fix: small · Audit: GUN-9*

- **Retail:**
  - The Saturn's UseItem (`06020820`) only sets request_gun_type.
  - LaraGun (`0601f3f4`) draws only when the request differs from gun_type, or
    when the draw button is pressed.
  - TR1X differs here (its UseItem resets gun_type); the Saturn wins.
- **Ours:** `openlara/lara.h:3871` changeWeapon sets weapon = NONE, which forces
  a draw.
- **Effect:** picking the pistols in the ring while they're holstered draws them.
  Retail closes the ring with them still holstered.

### 57. The shotgun's own animation drives Lara's torso
*Closed 2026-11-18 (see git log): as retail's.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GUN-6*

- **Retail:** DrawLara (`06013438`) takes the torso from Lara's body frame plus
  torso_y/x only. The gun animation's torso key is ignored.
- **Ours:** `openlara/draw.h:413-421` and `538-546` add the shotgun animation's
  torso joint minus DEF_TORSO_ANGLE.
- **Effect:** Lara's upper body rocks during the shotgun's draw, recoil and
  reload; in retail only the arms move.
- **Fix:** delete the block.

### 50. Lara's save block omits moveAngle, turnSpeed and swimTimer
*Closed 2026-11-18 (see git log): move angle, turn speed, swim timer saved.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LARA-22*

- **Ours:** Lara's state block in the save leaves out moveAngle, turnSpeed and
  swimTimer.
- **Effect:** after a load, Lara's movement can differ for a frame or two, for
  example mid-swim.

### 47. Small movement differences
*Closed 2026-11-18 (see git log): all six as retail's.*

*Severity: subtle · Confidence: confirmed · Fix: small each · Audit: LARA-19*

- Stop's collision has no ceiling-hit check (`openlara/lara.h:2235`); retail
  ColStop (`0601c4fc`) has one.
- Walking into a wall leaves the state as Walk during stop anims 2 and 3, so Lara
  can still turn (`lara.h:2143`, `animSet(..., false)`). Retail sets Stop.
- Brushing a wall sideways cuts Lara's lean by 2° (`lara.h:1374`, `1378`);
  retail doesn't.
- The underwater floor-ceiling clamp restores the old position
  (`lara.h:1404-1407`); retail only stops her.
- With guns drawn and Walk held, retail still fast-turns; ours doesn't
  (`lara.h:752`).
- Air refills by 10 per frame on land (`lara.h:3954`); retail sets it full
  instantly. Not visible.

### 46. Vaulting from standing depends on a hack
*Closed 2026-11-18 (see git log): no vault or nudge standing; no front tests; walk and run vault.*

*Severity: gameplay (minor) · Confidence: likely · Fix: small to medium ·
Audit: LARA-18*

- **Retail:**
  - LaraColStop (`0601c4fc`) has no vault test.
  - From standing, Up goes to Run and Walk+Up goes to Walk.
  - The walk and run collisions vault (`0601c1cc`, `0601c374`, TestLaraVault
    `0601ddd0`).
- **Ours:**
  - Stop's collision vaults only when the input is exactly Up+Action, and pushes
    her 4 units forward (`openlara/lara.h:2242-2252`).
  - The forward-clearance check (`s_checkFront`) in the Stop handler blocks
    starting to walk or run toward the block.
- **Effect:** from standing, Walk+Up+Action against a block does nothing, and so
  does Up+Action while turning.
- **Fix:** drop the clearance check and the nudge, and vault from walk/run as
  retail does.

### 45. The grab height from a reaching jump uses the wrong bounding box
*Closed 2026-11-18 (see git log): a reach's grab measured with the reach's box.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LARA-17*

- **Retail:** LaraTestHangJump (`0601dfe8`) measures the grab with the reach
  animation's bounds, before the anim change. The up-jump grab
  (`0601e270`) does use the new hang anim.
- **Ours:** `c_checkHang` (`openlara/lara.h:1669`) uses the new anim's box for
  both.
- **Effect:** a one-frame height pop.

### 44. A swan-dive landing takes fall damage
*Closed 2026-11-18 (see git log): the swan dive lands without damage or triggers.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LARA-16*

- **Retail:** LaraColSwanDive (`0601d418`) just lands (goal Stop), with no
  damage and no trigger test.
- **Ours:** the swan-dive collision goes through `c_fall`, then
  `c_checkLanding` (`openlara/lara.h:1505-1531`), which applies normal fall
  damage.

### 41. The pull-up height window is too wide
*Closed 2026-11-18 (see git log): the pull-up window 651..849.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LARA-13*

- **Retail:** the ledge must be between 650 and 850 above Lara (`0601ca00`).
- **Ours:** anything closer than 850 either way (`openlara/lara.h:2346`).
- **Effect:** after shimmying onto a ledge more than 256 lower, ours still allows
  a pull-up from the wrong height.

### 36. Climb-out isn't tested while treading water
*Closed 2026-11-18: already so, treading water calls c_checkWaterOut (found while burning down tier 4).*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: LARA-8*

- **Retail:** LaraSurfaceCollision tests climb-out in every surface state, gated
  by y_rot == move_angle. That is true in both Surface-swim and Surface-tread.
- **Ours:** only the Surface-swim collision calls `c_checkWaterOut`
  (`openlara/lara.h:2544`).

### 28. RefreshCamera returns at the first non-matching camera command
*Closed 2026-11-18 (see git log): all the trigger's camera commands run, the verdict at the end.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: CAM-24*

- **Retail:** RefreshCamera (`06010270`) keeps looping through the trigger's
  commands after a TO_CAMERA that doesn't match.
- **Ours:** `openlara/room.h:854-866` returns at once.
- **Effect:** only on triggers with several camera commands.

---

### 27. LOS edge cases
*Closed 2026-11-18 (see git log): LOS's 1/0/-1, ClipTarget after a -1, the room found again, every trace sloped.*

*Severity: subtle · Confidence: confirmed · Fix: part of issue 11 · Audit:
CAM-22*

- **Retail** (LOS `06010ca8`):
  - xLOS and zLOS return -1 or 0.
  - LOS still runs ClipTarget when the second pass returns -1, and re-gets the
    target room.
- **Ours:** `openlara/room.h:808-838` bails out early, and the fallback
  directions use the non-sloped trace.

### 25. The inventory's background scene is drawn without the camera shift
*Closed 2026-11-18 (see git log): the backdrop's view takes the camera's shift.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: CAM-20*

- **Retail:** the scene behind the inventory is the last game frame.
- **Ours:** `saturn/render.cpp:2589` calls `matrixSetView(view.pos)` without the
  shift or shake.
- **Effect:** opening the inventory with the camera pushed against a floor or
  ceiling shows a slightly different view.

### 20. In-game cinematic timing and hand-back
*Closed 2026-11-18 (see git log): frame pre-stepped and held at the last; FX_LARA_NORMAL hands the chase camera back; the target follows the frame.*

*Severity: subtle to visible · Confidence: likely (animation lengths not
checked) · Fix: small · Audit: CAM-14*

- **Retail:**
  - InGameCinematicCamera pre-increments the frame, so frame 0 is never shown,
    and clamps on the last frame.
  - The cinematic ends only through the animation's FX_LARA_NORMAL. LaraNormal
    (`06015a7c`) sets CHASE and restores FOV 80.
  - It also updates camera.target, which is the sound listener.
- **Ours:**
  - `openlara/camera.h:106` uses `frames[timer++]`.
  - `camera.h:95-101` ends when the frames run out.
  - `item.h:396` FX_LARA_NORMAL doesn't touch the camera, and the target isn't
    updated.
- **Effect:** we run one tick behind. The hand-back happens at the wrong time
  when the CIN length differs from the animation length; Sanctuary's CIN is only
  66 frames.
- **Fix:** match retail's frame order and end condition.

### 142. The compass needle never moves, and A closes the whole inventory
*Closed 2026-11-18 (see git log): the needle as retail's DrawInventoryItem turns it; no Action; back runs on to frame 24.*

*Severity: visible · Confidence: confirmed · Fix: small to medium · Audit:
INV-3*

- **Retail:**
  - DrawInventoryItem (`0601880c`; TR1X `inventry.c`), on compass mesh 1, every
    drawn frame:
    `speed = speed·19/20 + (int16)(−lara.y_rot − item.y_rot − needle)/50;
    needle += speed;`, then RotY(needle).
  - Option_Compass (`060272ec`) ignores A. B plays the compass animation forward
    to frames_total − 1 (frame 24) and returns it to the ring.
- **Ours:**
  - The compass draws only its animation frame
    (`openlara/inventory.h:1371-1396`).
  - `onCompass` (`inventory.h:822-829`) closes the inventory on held A,
    reversing the animation to frame 0.
- **Fix:**
  - Add a needle hook for ITEM_INV_COMPASS node 1 in drawNodesLerp.
    `extraAngles` won't work, because that node has no ROTY flag.
  - Make A do nothing, and B play forward to the end.

### 43. Walking backwards off a step plays the wrong step-down animation
*Closed 2026-11-18 (see git log): always anim 61.*

*Severity: subtle / visible · Confidence: confirmed · Fix: small · Audit:
LARA-15*

- **Retail:** ColBack (`0601cc38`) tests frames 964–993. The walk-back anims 40,
  41, 61 and 62 never use those frames (538–613, 899–960), so retail always
  plays anim 61.
- **Ours:** `openlara/lara.h:2428-2432` plays anim 62 for frames 568 and up.
- **Fix:** always 61.

### 40. Walk+Up while hanging does a handstand retail Saturn never does
*Reopened and done the PS1's way 2026-12-14 (the user's call): Walk + Up while hanging does the handstand, as the PS1 (`800301f8`), the PC and TRX (lara.h STATE_HANG). Two whole bot chains (502,111 and 1,065,310 ticks) replay tick for tick the same: no route climbs out with Walk held, so retail's runs aren't touched.*
*PS1 gap (2026-12-05): the PS1 (`800301f8`) and TRX do the handstand on Walk+Up; the Saturn never does. Its climb-out animation also differs on the Saturn: 410.*
*Closed 2026-11-18 (see git log): always the plain pull-up.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LARA-12*

- **Retail:** LaraColHang (`0601ca00`) always sets the plain pull-up (state
  0x13). The handstand state exists, but the Saturn code never selects it
  (checked in the disassembly).
- **Ours:** `openlara/lara.h:2352-2356` selects the handstand when Walk is held.

### 33. Underwater pitch is limited to ±85° instead of ±100°
*Closed 2026-11-18 (see git log): pitch clamped at 18200, the swim collision facing back past 90 degrees.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LARA-5*

- **Retail:** x_rot is clamped to ±18200 (100°) (`06021ab8`). The swim collision
  (`0602201c`) flips its facing when the pitch passes ±90°.
- **Ours:** `openlara/lara.h:3162` clamps to ±85°, and `c_swim` (`lara.h:2057`)
  always faces forward.

### 31. Looking while treading water uses the land settings
*Closed 2026-11-18 (see git log): the look-back's torso yaw is half the head's yaw; the rest was done with issue 30.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LARA-3*

- **Retail:** LaraAsSurfTread (`06021514`) and LaraSurface (`0602111c`).
  - The head turns 3° per tick (546), with yaw ±50° (it stops at about 9282)
    and pitch ±42°.
  - Torso yaw = head/2, torso pitch 0. The Saturn sets torso_y to head_y/2,
    where PC has a head_x/2 bug.
  - When not looking, the return to centre snaps once under 546.
- **Ours:** the shared `updateLook` (`openlara/lara.h:2886-2917`) uses 2° per
  tick, yaw ±44° and pitch -42..+22° (`common.h:2081-2084`), with torso equal to
  head.
- **Effect:** looking around while treading water.

### 126. Midas hand differences
*Closed 2026-11-18 (see git log): death cinematic at Lara's yaw, none for the lead bar, no sound for another item, the hand unseen.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-15,
CAM-16/17*

- **Retail:** MidasCollision (`0602ae90`; TR1X `objects/midas_touch.c`).
  - Turning a lead bar into gold plays the animation with **no** cinematic
    camera.
  - The gold-death cinematic copies Lara's whole position, yaw included.
  - Choosing a wrong item makes no sound.
  - The Midas hand item is drawn as invisible (DrawDummyItem `060130f0`).
- **Ours:**
  - `openlara/object.h:843` starts a cinematic on lead-bar use. It runs the full
    500-frame LEVEL6 camera file, though Lara's animation is only 138 frames.
  - `object.h:808` passes angle 0 for the death cinematic, which is wrong unless
    Lara faces north.
  - `object.h:847` plays "no".
  - `MidasHand` has no draw override, so Palace Midas shows its placeholder model
    (mesh offset 0, 24 faces, the same mesh the camera target uses).

### 125. Atlantis scion holder: Lara stands too far back, the scion vanishes, and the holder isn't solid
*Closed 2026-11-18 (see git log): Lara at -407, the scion stays and isn't counted, the holder solid and animated.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-14*

- **Retail:** PickUpScion4Collision (`0602ad7c`).
  - Lara is placed at z -407 (data at `0x06062c8c`).
  - There is no pickup frame: the scion stays in the holder and isn't counted
    as a pickup.
  - The scion holder (object 147) is solid and animates once triggered.
- **Ours:**
  - `openlara/object.h:594` uses -612.
  - `object.h:574-584` removes the scion at frame 44 of the 91-frame grab, adds
    it to the inventory and counts a pickup.
  - The holder has no class (`item.h:1644`), so Lara walks through it, in
    Atlantis and the Pyramid.

### 124. Qualopec and Sanctuary scion pickup: the cinematic is rotated 90°
*Closed 2026-11-18 (see git log): Qualopec's and the Sanctuary's scion cinematic at Lara's yaw.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-14,
CAM*

- **Retail:** PickUpScionCollision (`0602ac10`, object 143) uses Lara's position
  and yaw as the cinematic position. Only the Atlantis holder scion
  (PickUpScion4Collision `0602ad7c`, object 146) subtracts 90°.
- **Ours:** `openlara/object.h:602` subtracts 90° for both.

### 207. Room sprites stay drawn right up to the camera; retail drops them within 640 units
*Closed 2026-11-18 (see git log): a room's sprite within 640 of the camera isn't drawn.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-3*

- **Retail:** the room sprite routine (`0x0603feda`) returns when z ≤ near << 3,
  i.e. 8 × 80 = 640 units (asm `0x0603fee8`–`0x0603fef4`). It also drops a sprite
  whose anchor vertex is flagged far off-screen (clip & 0x0C), or near, far or
  behind (& 0x7F in the face dispatch at `0x0603fb48`).
- **Ours:** `openlara/draw.h:830` goes through `renderSprite`, which culls only
  below 64 units (`saturn/render.cpp:2417`).
- **Effect:** plant and foliage sprites in Caves (43 of them), Vilcabamba (81)
  and Lost Valley (30) vanish on retail when the camera comes within about 0.6
  sectors. Ours keep drawing them, huge, in front of the camera.
- **Fix:** add z ≤ 640 to the room-sprite path.

### 206. Item and effect sprites fade in the fog; retail's don't
*Closed 2026-11-18 (see git log): only rooms' sprites fog; items' and effects' keep their shade.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-2*

- **Retail:**
  - S_DrawSprite (`0x06038aac`) builds the sprite's gouraud as grey
    31 − (shade >> 8), from the passed shade only, with no depth term.
  - DrawSpriteItem (`0x060130ac`) passes item->shade; DrawEffect
    (`0x06012f94`) passes 0x1000.
  - Room sprites do fog, but only through their room vertex. TR1X's
    Output_DrawSprite fogs; the Saturn wins.
- **Ours:** `saturn/render.cpp:2445` adds z − FOG_MIN to every sprite.
- **Effect:** pickups (medipacks, ammo, keys), blood, splashes, ricochets, bubbles
  and flames beyond 12 sectors darken toward black by 20. Retail keeps them at
  full shade. It shows in big rooms: Lost Valley, the Colosseum, Atlantis.
- **Fix:** skip the fog for non-room sprites.

### 208. Shadow sizes, and which objects cast them, differ from retail
*Closed 2026-11-18 (see git log): a per-type table from retail's object setup (0602cf08) sizes each shadow and decides who casts one.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-4*

- **Retail:** shadow_size is OBJECT_INFO +0x2e (object table at `0x06089be0`,
  stride 0x34), set around decomp.c:33618–34028:

  | Size | Objects |
  |---|---|
  | 160 | Lara, evil Lara |
  | 128 | wolf, bear, bat, rat, water rat, lion, lioness, puma, gorilla, raptor, Larson, Pierre, skater, cowboy, Kold, Natla, pendulum, darts |
  | 85 | crocodile, alligator, winged mutant, centaur, the torso (Adam) |
  | 64 | T-rex |
  | 256 | Damocles sword |
  | none | mummy, skateboard, cutscene actors O_PLAYER_1–4 |

- **Ours:** `openlara/draw.h:737` uses `drawShadow(item, 160)` for every item
  flagged with a shadow (`enemy.h:26`, `object.h:382`, `935`, `976`,
  `lara.h:2741`).
  - Every enemy gets 160, and so do cutscene actors (`object.h:382`) and
    mummies.
  - TrapSword (the Damocles sword) has no shadow.
  - The doppelganger has her shadow removed (`enemy.h:882`).
  - The skateboard is drawn through `Gunman::draw` (`enemy.h:2577-2596`), so the
    skater casts a second shadow.
- **Effect:**
  - Enemy shadows are 25% too big; crocodiles, centaurs and mutants nearly 2×;
    the T-rex 2.5×.
  - Shadows appear in cutscenes and under mummies.
  - The Folly's 19 swords show no 256-size shadow. In retail that shadow tells
    the player where a sword will fall.
- **Fix:** a per-type shadow-size table that also drives the flag.

### 210. Hatched creatures and Thor's hammer head are lit flat
*Closed 2026-11-18 (see git log): pod and statue creatures take intensity 0 (dynamic light), the hammer head its handle's.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-6*

- **Retail:** pod and statue creatures get shade −1 (+0x2a = 0xFFFF, near
  decomp.c:37401 and 37493). The hammer head copies the handle's shade (near
  decomp.c:26116); in LEVEL4 the handle's shade is −1. TR1X: `pod.c:68`,
  `statue.c:41`, `thors_hammer.c:36`.
- **Ours:** `spawnHidden` and `HammerHandle` use `ItemObj::add`
  (`openlara/object.h:1980`, `1775`), which sets intensity = 128
  (`item.h:577`). That gives static 4096: flat, with no directional shading.
- **Effect:** mutants and Adam from the Atlantis pods, and centaurs from the
  Tihocan statues and pods, are an even mid-grey that ignores the room's lights.
  So is the hammer head in the Folly's Thor room.
- **Fix:** set intensity = 0 for these spawns.

### 196. The projection divide table: vertex jitter, and it saves nothing on the CPUs (reported)
*Closed 2026-11-18 (see git log): meshes nearer than z 1024 and sprites nearer than 2048 project by 0x100000 / z exactly; past that every vertex by 0x1000000 / z per 16 of z, rounded at the step's middle. Worst error 176 px off centre now 1 px, but 2 px for mesh vertices between z 1024 and 2048. Still on divTable: card meshes' and shimmers' sizes and the mesh sphere cull.*

*Severity: visible · Confidence: confirmed (error measured; cycle counts from
the asm) · Fix: medium · Audit: MATH-2*

- **Retail:** three hardware divides per vertex (`0604127c` meshes, `06041a80`
  rooms).
  1. zv/persp is started, then overlapped with the x dot product (about 14
     instructions). Reading the quotient stalls about 23 cycles.
  2. x/zp overlaps the y dot product, stalling about 22 cycles.
  3. y/zp is read 2 instructions after it starts, stalling about 36 cycles.

  That is about 80 stall cycles out of about 170 per vertex. The results are
  effectively exact: zp keeps 14 fraction bits, and division truncates toward
  zero.
- **Ours:** `d = divTable[z >> 4]`, i.e. 65536/i truncated to 16 bits
  (DIV_TABLE_SIZE 1281, `openlara/common.h:170`, `573-581`), then
  `(x·d) >> 12`. The lookup costs about 6 cycles. Used in:
  - `projectView`, and `saturn/render.cpp:320`, `1523`
  - `xform.s`, `meshxform.s`
  - `project.dsp`; `rooms.cpp:531` builds its table
- **Error** against an exact integer reference, at the same focal length, for a
  vertex 176 px off centre:

  | z (world units) | Max error | Mean error |
  |---|---|---|
  | 80–128 | 34–35 px | about 14 px |
  | 128–256 | 21 px | 7.5–8.3 px |
  | 256–512 | 11 px | 3.6–4.5 px |
  | 512–1024 | 6 px | 1.8–2.7 px |
  | 1024–2048 | 3–4 px | 0.9–1.8 px |
  | 2048–8192 | 2–3 px | 0.4–1.3 px |
  | 8192–20480 | 3–4 px | 0.6–1.4 px |

  - Near the camera the error comes from z >> 4 quantisation. Far away it comes
    from the truncated d, which is only 51–128 at those depths (steps of up to
    2%).
  - Left of and above centre get an extra 1 px bias (floor against truncate).
  - Vertices jump by these steps as z crosses multiples of 16, so walls and
    floors right next to the camera wobble by 10–35 px.
- **Cost:**
  - Against retail's 3-divide scheme, the table saves about 75 cycles per vertex
    (about 2.6 µs at 28.6 MHz).
  - Against a **single** exact reciprocal per vertex, it saves nothing. Start
    DVSR/DVDNT right after z, as retail does, and read it after the roughly 30
    instructions of x/y work. That costs about 3–10 cycles per vertex, roughly
    0.2–0.6 ms per frame at 2000 vertices. It needs a 32-bit multiply
    (`dmuls.l`) for z below about 256.
  - The DSP has no divider, so `project.dsp` needs a table regardless.
- **Fix:**
  - CPU: one overlapped reciprocal divide per vertex.
  - DSP: a finer table indexed by z >> 2, with 32-bit 2^28/i entries. It is
    fetched by DMA either way, so the cost per vertex is the same. At 20 KB it is
    too big for the CPU cache, which is why the CPUs should use the divider.
  - The crunch lab measured "exact divide" at corner p99 1.93 → 1.31 px and −3%
    flicker at the ledge.

### 214. Midas twinkles are missing
*Closed 2026-11-18 (see git log, 7a02d1e): twinkles on her hands while she uses the Midas hand, and over each mesh gone gold in the gold death.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-10,
LARA-23*

- **Retail:** ItemSparkle (`06015380`), called from AsUseMidas and AsDieMidas
  (`0601be54`, `0601be78`; TR1X `lara.c:730`, `826`). It spawns O_TWINKLE sprites
  on Lara's hands while she uses the Midas hand, and over each gilded mesh during
  the gold death. Twinkle effects (0xA5) are created near decomp.c:15374/15462.
- **Ours:** the STATE_USE_MIDAS and STATE_DEATH_MIDAS handlers
  (`openlara/lara.h:1248-1281`) do the mesh swap but spawn no twinkles. SPARKLES
  is set up but never spawned.
- **Effect:** Palace Midas's lead-bar conversion and the gold death have no
  sparkle.

### 118. Waterfall mist is missing
*Closed 2026-11-18 (see git log, 7a02d1e). Saturn cost, Lost Valley room 56 with waterfall 50 on, 7 frames: master 11.7 -> 12.5 ms, slave 8.0 -> 8.5 ms a frame (about 11 splashes alive); kept as it is, the user's call 2026-11-18: a new effect costing a reasonable amount of work. The per-splash price is issue 313.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-10,
GFX-15*

- **Retail:** ControlWaterFall (`0601586c`; TR1X `effects/waterfall.c`). While
  triggered and with Lara within 10 sectors, each waterfall spawns an O_SPLASH1
  sprite every frame at a random point within ±1 sector.
- **Ours:** `Waterfall` has no update (`openlara/object.h:231-236`).
- **Effect:** Lost Valley's 12 waterfall emitters, and the one in Natla's Mines,
  show no spray. The splash sprite effect already exists, so this is cheap.

### 129. Anim effect 14 (draw right gun) is missing
*Closed 2026-11-18 (see git log): effect 14 swaps the thigh and hand meshes with the pistols'.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-18*

- **Retail:** LaraDrawRightGun (`06015da4`) swaps the thigh and hand meshes with
  the pistol model's. The CUT_1 Lara uses it in CUT4.
- **Ours:** the case is commented out (`openlara/item.h:415-416`).
- **Effect:** Lara has no gun in her hand in CUT4.

### 99. The gorilla can't climb onto blocks, and its sidestep turns differ
*Closed 2026-11-18 (see git log): the vault, and the sidestep turns: retail's test of the item's flags fixed as TRX does (the user's call), so both sidesteps turn back in the tick they turn.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: AI-28*

- **Retail:**
  - ApeVault (`06029570`) plays a climb animation (anim 19), and snaps the
    gorilla onto the ledge edge, 75 units in, whenever it rises 384 or more in a
    frame.
  - The sidestep's 90° turn correction runs every frame inside ApeVault. A TR1
    bug checks `item->flags & 4` instead of the creature flag (bug present on
    Saturn, `060296b8`). The net effect: the right sidestep never visibly
    rotates, and the left one rotates once and stays rotated.
- **Ours:** no vault (`openlara/enemy.h:1701`). The sidestep rotates while
  stepping and snaps back at STOP (`enemy.h:1759-1768`, `1807-1825`).
- **Decided 2026-11-18:** fix it as TRX does (`objects/creatures/ape.c` tests the gorilla's own flag).

### 100. Qualopec mummies behave like full creatures
*Closed 2026-11-18 (see git log): no AI slot, no random turn, head tracks Lara, solid without stagger.*

*Severity: visible · Confidence: confirmed · Fix: small to medium · Audit:
AI-29*

- **Retail:** InitialiseMummy (`06031b68`) and MummyControl (`06031ba8`).
  - No random yaw.
  - It uses no AI slot.
  - Its head always tracks Lara, clamped to ±90°.
  - Hits on it bleed (HitTarget `0601fff4`).
- **Ours:** `Mummy` is a full Enemy (`openlara/enemy.h:2196-2218`).
  - It gets a random yaw.
  - It takes one of the 8 AI slots, so it can be evicted and vanish.
  - It turns its head only when Lara is in front and its mood isn't SLEEP.
  - It shows no blood (`enemy.h:745`).

### 101. Bored creatures never look at Lara
*Closed 2026-11-18: already retail's since 5a3516f (the head follows Lara ahead whatever the mood; the wolf's sleep holds it still, as WolfControl).*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-30*

- **Retail:** every creature control does `if (info.ahead) head = info.angle`,
  whatever the mood.
- **Ours:** `openlara/enemy.h:179` requires `mood != MOOD_SLEEP`.
- **Effect:** walking wolves, a posing Larson and other bored creatures don't
  turn their heads toward Lara.

### 212. The Atlantis doppelganger is drawn as a plain animated item
*Closed 2026-11-18 (see git log): drawn through the Lara path with her meshes.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: GFX-8*

- **Retail:** DrawEvilLara (`0x060210b8`; TR1X `evil_lara.c`) swaps the 15 Lara
  mesh pointers (`0x06094490`) for O_EVIL_LARA's and calls DrawLara
  (`0x06013438`). So she copies Lara's:
  - aiming arms and gun pose;
  - muzzle flashes;
  - head and torso turn;
  - hit flinch;
  - 160 shadow.
- **Ours:** `Doppelganger` (`openlara/enemy.h:875-950`) goes through `drawModel`
  and `drawNodesLerp`. Her arms just follow the body animation, and she has no
  shadow.
- **Effect:** when Lara draws and fires, her double keeps her arms down: no aim,
  no flash, no shadow.
- **Fix:** draw her with the `drawLaraNodes` path, using her own meshes.

### 65. Enemy gunmen: blood at their gun, no hit sound, no muzzle flash, misses in mid-air
*Closed 2026-11-18 (see git log): GunShot, GunHit, GunMiss ported.*

*Severity: visible / audible · Confidence: confirmed (the ricochet height is
likely) · Fix: medium · Audit: GUN-15, AI-27, GFX-9*

- **Retail:** GunShot (`060286e4`), GunHit (`06028778`), GunMiss
  (`06028890`); TR1X `people.c`.
  - Every shot spawns an O_GUN_FLASH mesh effect: 3 frames, shade 0x1000,
    random roll.
  - A hit puts blood on a random joint of Lara and plays SFX 50 at Lara.
  - A miss puts the ricochet at Lara's floor height, within ±256 in x and z,
    using the **draw** RNG.
- **Ours:** `Gunman::shoot` (`openlara/enemy.h:2249-2267`).
  - A hit calls `bite()`, which puts the blood at the shooter's own muzzle joint
    (`enemy.h:448-449`).
  - A miss puts the ricochet 512–1535 units above Lara's feet
    (`enemy.h:2262`), using the logic RNG.
  - There is no flash; MUZZLE_FLASH is never instanced.
  - SFX 50 is never played.
- **Effect:** Larson, Pierre, the cowboy, Kold, the skater and Natla fire without
  a flash. A hit shows a red puff at their gun with no sound, and a miss shows
  sparks in the air instead of on the floor.
- **Fix:** port GunShot, GunHit and GunMiss.

### 67. The gun flash's rotation is fixed for the whole flash
*Closed 2026-11-18 (see git log): the flash re-rolls its turn each drawn frame.*

*Severity: subtle (visible) · Confidence: confirmed · Fix: small · Audit:
GUN-17, GFX-18*

- **Retail:** DrawGunFlash (`06013d5c`) re-rolls the roll angle,
  Random_GetDraw()·2, on every drawn frame.
- **Ours:** `openlara/lara.h:3531` rolls once per shot, and the draw reuses it
  (`draw.h:268`).
- **Effect:** retail's pistol, magnum and Uzi flash flickers its orientation over
  its 3 frames (2 for the Uzis); ours holds still.

### 61. The hit stagger lasts 5 frames past contact
*Closed 2026-11-18 (see git log): the hit pose is per tick, effects 5 ticks.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GUN-10*

- **Retail:**
  - LaraBaddieCollision (`0600e9ac`) resets hit_direction to -1 every frame.
  - ItemPushLara (`0600edf8`) increments hit_frame only while Lara is being
    touched, and resets it to 0 when not.
  - SFX 27 plays each time hit_frame is 0.
- **Ours:** `openlara/item.h:1279` calls `animHit(..., 5)`, with the timer at
  `lara.h:386-404`.
- **Effect:** brief wolf contacts give longer stagger poses, and intermittent
  contact plays fewer body-slam sounds.

### 71. Water rats chirp when shot
*Closed 2026-11-18 (see git log): retail's HitTarget blood and sounds.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: GUN-21,
SND-21*

- **Retail:** HitTarget (`0601fff4`) plays SFX 95 for O_RAT (16) only.
- **Ours:** `Rat::hit` (`openlara/enemy.h:1877`) also covers ITEM_RAT_WATER.

### 64. Blood from Lara's bullets is stationary, and the mummy doesn't bleed
*Closed 2026-11-18 (see git log): retail's HitTarget blood and sounds.*

*Severity: visible (subtle) · Confidence: confirmed · Fix: small · Audit:
GUN-13*

- **Retail:** HitTarget (`0601fff4`) calls DoBloodSplat(hit position,
  item->speed, item->y_rot) for every creature, so the blood drifts with the
  target.
- **Ours:** `openlara/enemy.h:745-747` calls `fxBlood(point, 0, 0)`, and skips
  ITEM_MUMMY.
- **Effect:** on running enemies the blood stays in place, and the mummy shows no
  blood.

### 117. Lightning: nothing drawn, wrong strike radius, half the thunder, no flinch
*Closed 2026-11-18 (see git log): the bolt is drawn (CALL_QUAD), and strikes where retail's does.*

*Partly fixed 2026-11-17 (b634d11): radius, thunder twice, the flinch and the emitter's mesh are retail's. Left: the bolt (8 jagged steps, 2 branches) needs a line primitive in the renderer.*
*Severity: visible / gameplay · Confidence: confirmed · Fix: medium · Audit:
LVL-9, GFX-13*

- **Retail:** the lightning emitter (`0602281c`, `06022888`), DrawLightning
  (`06022358`); TR1X `traps/lightning_emitter.c`.
  - It draws the emitter's first mesh (LEVEL4's has 49 faces). When the bolt is
    on, it adds a jagged 8-step bolt with 2 branches.
  - The strike radius is 2560 only for multi-mesh emitters. The Folly's emitter
    has 6 meshes; the Pyramid's has 1, so its radius is 1024.
  - Thunder (SFX 98) plays on both the strike-on and strike-off frames.
  - A hit makes Lara flinch (the hit-direction animation), with 400 damage.
- **Ours:**
  - `openlara/object.h:1903` always uses 2560.
  - Line 1912 plays thunder only on the strike.
  - `Lightning::draw() {}` (line 1916) draws nothing, so the Folly emitter's own
    mesh is missing too.
- **Effect:** the Folly's Thor room and the Great Pyramid flash the room flip with
  no bolt and no emitter model.

### 116. Mutant eggs throw no shell shards, and Lara walks through them
*Closed 2026-11-18 (see git log): eggs throw shell meshes 9-23 and are solid until they hatch.*

*Severity: visible · Confidence: confirmed · Fix: medium (needs 213) · Audit:
LVL-8, AI-27*

- **Retail:** the pod (`060321e8`, `0603231c`; TR1X `ai/pod.c`) calls
  ExplodingDeath with mask 0xFFFE00, throwing shell meshes 9–23 and keeping
  0x1FF. The eggs are solid.
- **Ours:** `openlara/object.h:2028-2079` sets `visibleMask = 0xFFFFFF`
  (`object.h:2069`), so all 24 meshes stay drawn after hatching. There is no
  collision.
- **Effect:** hatched eggs keep their shell; Lara walks through eggs.

### 115. Centaur statues wake on proximity instead of their trigger, and don't shatter
*Closed 2026-11-18 (see git log): the statue bursts as it frees the centaur.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: small (wake),
medium (shatter) · Audit: LVL-7, AI-27*

- **Retail:** statue init and control (`06032454`, `0603255c`; TR1X
  `ai/statue.c`).
  - The init does not add the statue to the active list, so it only works once
    triggered. In Tomb of Tihocan, statue 73 waits for switch 79 and statue 74
    for pads in room 109.
  - Until it wakes, it is solid and pushes Lara.
  - When it wakes, it shatters into pieces (ExplodingDeath `06031c64`) with SFX
    104. The centaur takes the statue's exact yaw and is enabled with force.
- **Ours:** the trigger, the collision and the yaw follow retail since
  345a620. Left: the statue just vanishes, no shards.
- **Needs:** 213 for the shards.

### 87. Centaurs don't burst
*Closed 2026-11-18 (see git log): centaurs burst as their death ends.*

*Severity: gameplay · Confidence: confirmed · Fix: large (shared with 84, 213) ·
Audit: AI-15*

- **Retail:** CentaurControl (`06030cf8`; TR1X `ai/centaur.c`) fires RocketGun,
  a travelling projectile, and dies with ExplodingDeath(-1, 100).
- **Ours:** the rocket flies since issue 84 (f484e2d). On death the centaur
  just turns invisible (issue 213).

### 86. Mutants: the winged one doesn't fly, shots are instant, they don't burst
*Closed 2026-11-18 (see git log): mutants burst into body parts, 100 a part.*

*Severity: gameplay · Confidence: confirmed · Fix: large · Audit: AI-14*

- **Retail:** FlyerControl (`06030ffc`; TR1X `ai/mutant.c`).
  - The winged mutant flies when it can't reach or shoot Lara, or when fleeing.
  - Shard and rocket are travelling projectiles (issue 84).
  - On death, ExplodingDeath(-1, 100) (`06031c64`) throws body parts that hurt
    Lara.
  - The shooter's smartness is 0x2000.
- **Ours:** `openlara/enemy.h` Mutant.
  - Flight, the shooter's smartness and the aims follow FlyerControl since
    c2af101. Shards and rockets fly since issue 84 (f484e2d).
  - Left: on death it shows blood and the body vanishes (`Mutant::hit`).
- **Needs:** 213.

### 213. Exploding deaths are missing; bodies just vanish
*Closed 2026-11-18 (see git log): ExplodingDeath and BodyPart ported; the renderer draws single meshes under a given matrix (CALL_MESH).*

*Severity: visible · Confidence: confirmed · Fix: large · Audit: GFX-9*

- **Retail:** ExplodingDeath (`06031c64`; TR1X `effects/body_part.c`) creates
  O_BODY_PART effects (0xA8, near decomp.c:37194 and 37266).
  - The model's meshes break off as flying, bouncing parts. Parts that carry
    damage become explosion sprites when they hit the floor or Lara.
  - It is used for mutants (`mutant.c:76`), centaurs (`centaur.c:138`) and the
    torso (`abortion.c:219`).
  - Centaur statues burst entirely (`statue.c:67`).
  - Pods throw shell meshes 9–23 and keep 0x1FF (`pod.c:107`).
- **Ours:**
  - Mutants turn invisible with one blood sprite
    (`openlara/enemy.h:2869-2872`).
  - The centaur and Adam turn invisible at the end of the animation
    (`enemy.h:3043-3045`, `3319-3325`).
  - The statue turns invisible instantly (`object.h:2017-2023`).
  - The pod keeps all 24 meshes drawn (issue 116).
- **Effect:** across Atlantis, Tihocan, Sanctuary and the Great Pyramid, bodies
  blink out instead of bursting.
- **Used by:** 86, 87, 88, 115, 116.

### 18. Lava wedge death: no camera swing and no flames
*Closed 2026-11-17 (see git log): the wedge takes the camera with CHASE_OBJECT; flames were already in; Great Pyramid room 19 checked.*

*Severity: visible · Confidence: confirmed · Fix: small (camera) · Audit:
CAM-12*

- **Retail:** the lava wedge control (`06030bc8`; TR1X `traps/lava.c`). On
  touching Lara it:
  - sets camera.item = the wedge, flags CHASE_OBJECT, type FIXED, angle -180°,
    distance 3072;
  - then calls LavaBurn (`060308b0`).
- **Ours:** `openlara/object.h:1703-1741` (TrapLava) just applies full damage.
  CHASE_OBJECT isn't supported.
- **Effect:** death by the lava wedge in Natla's Mines.
- **Fix:** the camera set-up; the flames come with issue 120.

### 16. Trigger look-ats are narrower, slower, and don't decay
*Closed 2026-11-17 (see git log): retail's 50/85 degree reach and 4 degree turn; Caves view target checked, head settles at 32 degrees.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-10*

- **Retail:**
  - CalculateCamera's look-at accepts targets within ±50° of yaw and ±85° of
    tilt, and turns the head 4° per tick (HEAD_TURN; constants 0x238B, 0x3C6D,
    0x2D8).
  - LaraAboveWater (`0601af90`) still decays the head by 1/8 every tick, so the
    tracking settles around 32°.
- **Ours:**
  - `openlara/camera.h:461-480` uses ±44° yaw, -42..+22° pitch, 2° per tick.
  - `lara.h:2913` skips the decay while `lastItem` is set.
- **Effect:**
  - Targets above Lara are never looked at.
  - The turn is half speed and goes all the way to the target.
  - Retail data has six of these: the Caves view target, the Vilcabamba block,
    St Francis' magnums, the Cistern door, the Mines cabin and the Atlantis
    doppelganger.
- **Fix:** retail's limits, speed and decay.

### 19. Cutscenes ignore their per-frame field of view
*Closed 2026-11-17: 64f8b60. Each frame's fov; the roll (0.25 degrees) left out.*

*Severity: visible · Confidence: confirmed · Fix: small, once issue 8 has a
lever · Audit: CAM-13*

- **Retail:** CalculateCinematicCamera (`0600d850`) and InGameCinematicCamera
  (`0600daa4`) call phd_AlterFOV(frame.fov) every frame, and apply the roll
  through phd_LookAt (`0603c97c`).
- **Ours:** `openlara/camera.h:43-77` and `93-130` never read fov.
- **Effect:** the retail CIN data's FOV ranges are:

  | Cutscene | FOV |
  |---|---|
  | CUT1 | 35–80° |
  | CUT2 | 47–55° |
  | CUT3 | 47.5° |
  | CUT4 | 47.5–70° |
  | Midas (LEVEL6) | 47.5° |
  | Scion pickups | 80.3° |

  Our cutscenes are framed much wider and lose their zooms.
- **Fix:** apply fov (and roll) per frame.

### 165. The ending sequence differs
*Closed 2026-11-17: 7d97d09, 99f7f6a (the credits' width). Seen in Mednafen: END (no skipping), the credits 15 s, CORELOGO, CAFE, then the title.*

*2026-12-27, Alan's call: the PlayStation's ending pictures. THE END (its DELDATA/END.RAW, `tools/ps1picture.py`), then the credits, 5 s each at full after 30 vblanks up (`80028ad0`, `800551b0`), in place of retail Saturn's credits alone for 15 s; CORELOGO and CAFE still follow. A disc made without the PlayStation's has the credits alone, 5 s. Seen in Mednafen, both discs: 301 vblanks at full a picture. Not run on the Saturn.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-28*

- **Retail:** `060163d8` case 15, and the ending (`06016bac`).
  1. The Great Pyramid's stats, and the save prompt.
  2. END, which can't be skipped.
  3. CRED224 for 900 vblanks (15 s).
  4. CORELOGO, then CAFE, then Press START.

  ENDPG224 is never shown.
- **Ours:** `saturn/os.cpp:132-139`. END, then CRED224 for 8 s, then ENDPG224
  for 8 s, then the ring.

### 22. Loading a save restores the old camera instead of re-initialising it
*Closed 2026-11-17: 1323749. No camera in saves; the load initialises it.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-16*

- **Retail:** GameLoop (`0601636c`) calls InitialiseCamera (`0600bfe0`) for
  every session. The camera starts 1024 above Lara and 100 behind her, then
  pulls out at 1/12. Saves contain no camera position.
- **Ours:** `openlara/lara.h:4101-4106` and `4133-4140` save and restore
  `view.pos`, the room and `lastIndex`.
- **Effect:** on every load, retail's pull-back from above Lara's head is
  missing.
- **Fix:** initialise the camera on load; stop saving it.

### 21. CUT3 doesn't flip the map
*Closed 2026-11-17: 1323749. flipMap at CUT3's start.*

*Severity: visible · Confidence: likely · Fix: small · Audit: CAM-15*

- **Retail:** the cutscene start routine (`0600d574`), case 0x12, calls FlipMap
  (`060112a8`).
- **Ours:** `openlara/camera.h:32` has `//level.flip()` commented out.
- **Effect:** CUT3 shows the unflipped rooms. What the flip changes on screen was
  not checked.
- **Fix:** restore the call.

### 164. The PRISON FMV and CUT4 play in the wrong order
*Closed 2026-11-17: 7d97d09. Seen in Mednafen: Atlantis's end, then PRISON plays as CUT4 loads.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-27*

- **Retail:** the level-complete sequencer (`060163d8`, case 14). After Atlantis:
  PRISON, then CUT4, then the Atlantis stats, then the Great Pyramid.
- **Ours:** `saturn/os.cpp:115-150` and the order in `common.cpp`. Atlantis, then
  CUT4, then PRISON, then the Great Pyramid.

### 166. Every FMV can be skipped, and there are no fades
*Closed 2026-11-17: 7da881b (END unskippable since 7d97d09). Fades in on pictures, out at videos', pictures' and levels' ends, 30 vblanks each.*

*Severity: subtle · Confidence: confirmed · Fix: small to medium · Audit:
INV-29*

- **Retail:**
  - The FMV player's third argument (`06043068`) marks CORELOGO and END as
    unskippable; the others skip on START.
  - EIDOS224 shows for 90 vblanks.
  - Pictures fade in over 30 vblanks. Level, FMV and stats transitions fade to
    black over 30 (`0603a19c`, `0603a480`).
- **Ours:** everything can be skipped (`saturn/fmv.cpp:265-270`), EIDOS shows
  for 180 vblanks, and `saturn/screen.cpp` cuts hard everywhere.

### 141. Several items are posed wrongly when selected
*Closed 2026-11-17: 2918492. Retail's values for the compass, shotgun, lead bar, keys, puzzles and scion (controls with 145).*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-2*

- **Retail:** the item structs at `0x06061b40`–`0x06062280` are identical to
  TR1X `invvars.c`. The values below are in our INV_SLOTS terms:
  selRotPre = pt_xrot_sel, selRotX = −x_rot_sel, selRotY = −y_rot_sel,
  selDist = ztrans_sel.

  | Item | Retail (pre, x, y, dist) | Ours |
  |---|---|---|
  | Compass | 4352, 8192, 0, 456 | 3641, 12743, 0, 512 |
  | Shotgun | 3200, 0, 8192, 296 | 3094, 3641, 0, 296 |
  | Lead bar | 3616, 8160, 4096, 352 | Y 67°, dist 256 |
  | Keys / puzzles / scion | 7200, 4352, 0, 256 | 3641, 2731, 0, 296 (scion Y 45°) |
  | Controls | 5504, -1536, 0, 352 | X 67° |

- **Matching:** the pistols, magnums, Uzis, medipacks, passport, detail, sound
  and home items match to within a degree.
- **Ours:** `openlara/inventory.h:110-137`.
- **Fix:** copy retail's values.

### 143. The medipack health bar appears only when you hold more than one
*Closed 2026-11-17: c083f4c. The bar at the HUD spot with any count, its timer 40, the count at (64, -56), up while chosen.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-4*

- **Retail:** RingNotActive (`06018f8c`; TR1X `invfunc.c`).
  - For medipacks, it always sets the health-bar timer to 40, and draws the HUD
    health bar at its HUD spot (top left).
  - The quantity text shows only when the count is above 1. It is drawn at
    (64, −56), bottom-aligned and centred.
  - The text stays up while the item is selecting or selected.
- **Ours:** `openlara/inventory.h:1398-1418` puts both the count and a centred
  bar, at ((FRAME_WIDTH − 104)/2, 24), inside `state == READY && counts > 1`.
  The text is at (W/2 + 32, H − 32), left-aligned.
- **Effect:** with one medipack no health bar shows, and the bar is in the wrong
  place.

### 147. Obelisk of Khamoon's puzzle 3 is named "Eye of Horus"
*Closed 2026-11-17: 66ee270. Seal of Anubis.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-10*

- **Retail:** the per-level table at `0x06060fd0` names the Obelisk's puzzle 3
  "Seal of Anubis".
- **Ours:** `openlara/inventory.h:633`,
  `LVLCHECK(LVL_TR1_8B, PUZZLE_3, STR_PUZZLE_HORUS)`. This bug comes from
  upstream OpenLara.

### 146. Ring and item labels differ
*Closed 2026-11-17: 66ee270. OPTION, Gym, GAME OVER over the passport, Saphire Key (Graphics went with 145).*

*Severity: visible · Confidence: confirmed ("Gym" likely) · Fix: small · Audit:
INV-9*

- **Retail:**
  - The options ring's title is "OPTION" (`s_OPTION_06060d48`).
  - The photo item's label is "Gym" (string pointer `0x06060f1c`).
  - The death ring's title is "GAME OVER".
  - Retail spells it "Saphire Key".
- **Ours:** "OPTIONS" (`openlara/lang/en.h:51`), "Lara's Home", "Graphics", and
  no title on the death page (getTitleStr, `inventory.h:571-598`).

### 215. No fade from black after loading a level, and no fade at level end
*Closed 2026-11-17: a58ea74. Fade in after each level's load, fade out before the stats, 30 vblanks each.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: GFX-11*

- **Retail:**
  - The level render init (`0x060373fc`) fades colour offset A to the brightness
    setting over 30 frames, via `0x060391a0` with a per-vblank step at
    `0x06039264`.
  - The level-end stats screen (`0x06016558`) first fades to −255 over 30
    frames.
- **Ours:** `gBrightness` is never set to anything but 0
  (`openlara/level.h:238-262`), and VDP2_CLOFEN is cleared
  (`saturn/system.cpp:264`).
- **Effect:** every level cuts straight in at full brightness, and cuts out at
  the end.
- **Fix:** colour offset is already in VDP2.

### 160. No pickup notification
*Closed 2026-11-17: dbf9d77. Retail's three slots, scale, place and 75 ticks.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: INV-23*

- **Retail:** AddDisplayPickup (`060161d0`) and DrawPickups (`060160f8`).
  - The picked-up item's sprite appears bottom right, at (W − W/10, H − W/10),
    at sprite scale 0x3000, for 75 game frames.
  - Up to 3 at once, each stepping left by (W/10)·4/3.
  - It's a 2D sprite, not a spinning model.
- **Ours:** nothing (`openlara/object.h:579-664` only adds to the counts).

### 158. Health and air bars: position, size and colours
*Closed 2026-11-17: 73f579d. Retail's boxes, positions and colours.*

*Severity: visible · Confidence: confirmed (the gouraud decode is likely) · Fix:
small · Audit: INV-21*

- **Retail:** DrawHealthBar (`06015e50`), DrawAirBar (`06015ed8`), bar drawing
  (`0603b524`, `0603b610`), on its 352×224 screen.
  - Top left: the health frame is 104×9 at (32, 28), with the air bar at
    (32, 16) always above it.
  - Fill rows start at x = 34, with width pct − 1 (0..99).
  - A black box with a (5, 5, 5) outline.
  - The fill is base RGB(15, 15, 15) plus gouraud tables:
    - effective health rows (14,10,3) (19,15,6) (14,10,3) (11,7,1) (8,4,0);
    - air rows (6,13,14) (11,17,18) (6,13,14) (2,10,12) (0,8,10).
  - No low-health flashing.
- **Ours:** `openlara/draw.h:979-995`, `saturn/render.cpp:2544-2568`.
  - Top right, at (W − 108, 4). Health drops to y = 14 when the air bar shows.
  - 100 + 2 by 5 + 2.
  - The health rows are about 4 levels darker per channel; the air bar uses a
    different, bluer ramp.

### 145. The options ring holds the wrong items
*Closed 2026-11-17: 6d3514d. Game and Gamma in game, Controls and the Gym at the title; Gamma steps the colour offset; Controls picks retail's three methods, shown as retail prints them; the settings file is gone. The slider's look is our bar in retail's frame.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: INV-8,
SND-C10*

- **Retail:** Construct_Inventory (`06018518`), with the list at `0x060623e4`
  (Game, Gamma, Controls, Gym, Sound).
  - **In game** (count 2): Game (the passport) and Gamma.
  - **At the title** (count 4): Game, Gamma, Controls and Gym. Sound and Detail
    Levels are never shown.
  - **Gamma** (Option_Gamma `06027014`): Left/Right steps a global VDP2 colour
    offset (`DAT_060627a0`) by ±8 in −127..127. It auto-repeats every 10
    vblanks, with a slider drawn on the item.
  - **Controls** (Option_Control `0602733c`/`060274b8`, labels `060276fc`):
    Up/Down cycles "Control Method 1/2/3" over a pad diagram of button glyphs
    and labels, with the background dimmed to −128. See issue 29.
  - Retail's sound option (`060271c4`, unused) has two sliders that nothing
    reads.
- **Ours:** `openlara/inventory.h:452-465`, `1262-1278`.
  - In game and on death the ring holds Passport, Controls, Detail ("Graphics")
    and Sound; the title adds Lara's Home.
  - Graphics holds Gamma bar, Show FPS and VSync. Sound holds SFX on/off and
    Music on/off. Controls holds Rumble and Swap A B.
  - On Saturn, Gamma, VSync, Rumble and Swap do nothing. osSetPalette and
    osJoyVibrate are empty stubs (`saturn/os.cpp:95-101`), and controls_swap is
    used only in the GBA input path.
- **Effect:** a different options ring, with dead and debug options.

### 161. The FPS counter is on by default
*Closed 2026-11-17: the game as shipped has no FPS counter (debug.cpp and the overlay are HW_LOG builds' only, f4c813f); HW_LOG builds keep theirs. The ring's Show FPS now does nothing: issue 145 takes it out with the other options retail lacks.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-24*

- **Ours:** `gSettings.video_fps = 1` (`openlara/game.h:113`), shown by
  `saturn/debug.cpp:1063`. There is also a Show FPS toggle in the ring.
- **Retail:** none.
- **Decision:** keep it during development?

### 261. A player's choice of camera
*Closed 2026-11-17: dropped. The user: "theres only ONE version of the game as we cannot even have room for the code that gives us options." OpenLara's camera and the menu's Camera row are gone, 0e6bec7.*

*Kind: feature · Size: small · Fix: an in-game option*

- The user's idea (2026-11-02): retail's camera is now the game's, and it would be fun to let the
  player switch to OpenLara's in the game's options. Both are in `openlara/camera.h`; `gCameraRetail`
  and the HW_LOG menu's Camera row switch them today.
- OpenLara's follow camera has the shape of TR3 and TR4's, not TR1's (found 2026-11-03). Their PS1
  chase cameras open with `if (elevation == 0) elevation = -1820` (-10 degrees): TR3 `TOMB3.EXE`
  `00023e4c`, TR4 `SLUS_008.85` `00026740`, as `updateFollow` does. TR1 on the Saturn and PS1 and TR2
  on PS1 have no such line; on the TR1 Saturn the chase sits level with Lara's shoulders. After it
  come five tries at a place and a 768 squared test, as `getBestLocation` has; TR1 follows the
  pathfinding boxes instead. TRX has the same split as its Camera mode setting (`box_camera.c` TR1
  and TR2, `los_camera.c` TR3 and TR4), so the option could carry those names.
- What separates them: 10 degrees of tilt and the field of view. Heaviest tenth of views over all
  levels (`tools/occmodel` `cameras`): FOV 80 adds 8% room vertices and 25% faces kept, the level
  view 2% and 1%. Room 103 is the exception with rooms overhead, where the tilt counts about as much.

### 168. No A+B+C+START soft reset
*Closed 2026-11-17: retail's soft reset, 7d97d09; it tested a key the pad never sets until 132c5ee. Seen in Mednafen: A+B+C+START in the Caves goes to the title.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-31*

- **Retail:** the vblank handler (`0603938c`) sets `DAT_06060c00`. Gameplay,
  menus and FMVs then exit to the title.
- **Ours:** none (`saturn/input.cpp`).

### 167. Cutscenes can't be skipped
*Closed 2026-11-17: retail's DoCinematic skip, 7d97d09; it tested a key the pad never sets until 132c5ee. Seen in Mednafen: START ends CUT1.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: INV-30*

- **Retail:** DoCinematic (`0600d744`) ends on START.
- **Ours:** `openlara/camera.h:43-77` ignores input.

### 181. Random pitch wobble is ±10% in ours and effectively none in retail
*Closed 2026-11-17: as retail, dc4acbe.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-7*

- **Retail:** Sound_Effect (`060236e0`) and S_SoundPlaySample (`0603c478`). The
  pitch is 90..109, but the driver adds (pitch − 100) >> 1 raw FNS units to the
  base word. That's about −0.25% to +0.4%: inaudible.
- **Ours:** `openlara/item.h:80-84` gives 115..140 / 128. `pitchOctFns` turns
  that into ±10%, applied to every sound flagged P: footsteps, gunshots and most
  creatures.
- **Effect:** repeated sounds vary in pitch in ours; retail's repeats are
  identical.
- **Fix:** drop it, or reproduce the FNS offset.

### 180. The volume-to-attenuation curve differs
*Closed 2026-11-17: as retail, dc4acbe.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-6*

- **Retail:** level to TL (`06046d60`): level = 0xC0 + (vol >> 9), then
  TL = (0x10000 − level²) >> 9.
  - That is TL 0..56, a range of 0 to −21 dB. Half volume gives −11 dB.
  - Volumes 1..511 still play, at −21 dB.
- **Ours:**
  - `openlara/item.h:73-78` drops anything with volume below 512.
  - `gVolumeTL` (`saturn/sound.cpp:52`) is amplitude-linear: half volume is
    −6 dB, and the minimum is −30 to −36 dB.
- **Effect:** retail is quieter at mid distance and louder at the far edge. In
  ours, far sounds fade away completely.
- **Fix:** retail's formula, keep sounds with volume ≥ 1, then the sample
  attenuation (issue 177).

### 185. Missing sound calls
*Closed 2026-11-17: the splash and deselect sounds dd203a5; the rest by 84, 85, 2, 119, 120, 127, 4; the bullet hit is 65's, the bursts 213's.*

*Severity: audible · Confidence: confirmed · Fix: small each · Audit: SND-12*

| Sound | Retail | Ours |
|---|---|---|
| Splash on water entry (33) | Splash `060156e8` | `fxSplash` has no sound (`openlara/item.h:695`) |
| Block landing thud (70), with floor shake | MovableBlockControl `0602409c` | TODO at `object.h:1228`; see issue 4 |
| Lara hit by an enemy bullet (50) | GunHit `06028778` | `enemy.h:2257` `bite()` is silent; see issue 65 |
| Natla's shot (123) | `0602500c` | `SND_NATLA_SHOT` never used; see issue 85 |
| Missile impacts (10 / 104 / 50 / 31) | `060316a0` | missing, because shots are hitscan; see issue 84 |
| Scion destruction (104 every 10 frames for 3 s) | `06026640` | missing; see issue 2 |
| Body-part explosions (104) | `0603202c` / `0603255c` | missing; see issue 213 |
| Lava fountain (149, every frame) | TR1X `lava.c` | missing; see issue 119 |
| Lara burning (looped 150 on her joints) | `0603071c` | only damage. `room.h:911` plays 149 once on lava death instead; see issue 120 |
| Raising block (117) | `06015bbc` | missing; see issue 127 |
| Drop sand (161, then a moving 118 for 4 s) | `06015c70` | missing; see issue 127 |
| Chain block (173 at frame 0, then 33 at frame 55) | `06015be4` | missing; see issue 127 |
| Inventory deselect (112) | Display_Inventory `06017420`, case 10 | silent (`inventory.h:1194`) |
| Underwater bubbles (37) | `060154c8` | none (`item.h:403-406`) |

### 193. Non-one-shot music triggers replay when Lara re-enters them
*Closed 2026-11-17: as retail, 9903e3a.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: SND-20*

- **Retail:**
  - The current track (`DAT_06060bf0`) is reset only at level init (`0602ce48`),
    not when a track stops or ends. So the same trigger doesn't play its track
    again until a different track has played.
  - The secret jingle, S_CDPlay(13), doesn't set the current track.
- **Ours:**
  - `gCurTrack` resets to −1 when the CD ends or stops (`openlara/game.h:295`,
    `saturn/sound.cpp:234`).
  - So non-oneshot triggers replay on re-entry: LEVEL1 track 9, LEVEL4 track 7,
    LEVEL8B tracks 3, 4 and 5, track 8 in LEVEL10B and 10C, and LEVEL3B track 17
    after its antipad stop.
  - Separately, `sndPlayTrack(13)` is ignored while 13 is still playing.

### 192. Natla's track 54 and the skater's track 56 are missing
*Closed 2026-11-17: as retail, 9903e3a.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-19*

- **Retail:**
  - Natla (`0602500c`) plays track 54 when her semi-death timer reaches 480
    frames.
  - The skater (`06029ac0`) plays track 56 when his hit points drop below 120 and
    the current track isn't 56, and sets the current track.
- **Ours:** `openlara/enemy.h:3204` and the skater have no calls.

### 191. Cutscene audio isn't synced, and CUT4 restarts its track
*Closed 2026-11-17: as retail, 9903e3a.*

*Severity: audible · Confidence: confirmed (CUT4), likely (desync) · Fix: small
· Audit: SND-18*

- **Retail:** the cutscene start (`0600d574`).
  - StartSyncedAudio (`0603c794`) starts the track and waits until the drive
    reports PLAY.
  - It then sets `DAT_06062ad0 = 0`, muting all sound effects. That's inaudible
    in practice: the Saturn CUT levels have no usable samples.
  - The CD is never restarted.
- **Ours:**
  - Starts the track immediately, without waiting (`openlara/game.h:258`), so
    the audio lags by the seek time. See also issue 201.
  - CUT4 runs 66.7 s against the 63.5 s of track 22, so `game.h:294` restarts
    the track for the last 3 s or so.

### 190. Loading a save replays the saved track from the start
*Closed 2026-11-17: as retail, 9903e3a.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-17*

- **Retail:** plays no CD on load; it's silent until the next trigger.
- **Ours:** `openlara/game.h:37` saves `gCurTrack`, even track 13 or 5, and
  `game.h:92` replays it from the start.

### 178. The underwater/surface sound gating doesn't exist
*Closed 2026-11-17: as retail, 87a2384.*

*Severity: audible · Confidence: confirmed · Fix: medium · Audit: SND-4*

- **Retail:** Sound_Effect (`060236e0`; TR1X `sound.c`) returns early when
  `flags != 2 && (flags & 1) != (room[camera.pos.room].flags & 1)`. The callers
  pass:

  | Caller | Flags |
  |---|---|
  | Lara's anim sounds (AnimateLara `06020540`) | 2, always |
  | Other items' anim sounds (AnimateItem `0600f894`) | the item's room flags |
  | Bubbles (`060154c8`) | 1, underwater only |
  | The camera woosh, inventory, passport, medipack | 2 |
  | Everything else, including sound sources and flip effects | 0, only when the camera is dry |

- **There is no muffle filter;** this gating is the whole underwater audio
  effect.
- **Ours:** `soundPlay(id, pos)` has no flags (`openlara/item.h:29`).
- **Effect:**
  - With the camera underwater, retail silences land creatures, guns, traps,
    waterfalls and lava.
  - With the camera dry, retail silences underwater creatures and bubbles.
  - Ours plays all of them all the time.
- **Fix:** add a flags argument plus the camera-room test. The anim command at
  `item.h:361` passes `type == ITEM_LARA ? 2 : room->info->flags`; tag each other
  call site per the table.

### 189. Music keeps playing after Lara dies
*Closed 2026-11-17: as retail, 305318a.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-16*

- **Retail:** LaraControl (`06020144`) calls S_CDStop (`0603c77c`) when Lara's hit
  points first drop below 1 (TR1X `laramisc.c:161`).
- **Ours:** no stop anywhere in `openlara/lara.h`.

### 188. Opening the inventory doesn't stop sound effects or pause the music
*Closed 2026-11-17: as retail, 305318a.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-15,
INV-41*

- **Retail:** Display_Inventory (`06017420`) calls StopAmbientSounds and
  StopAllSamples (`0603c6d4`), then S_CDPause (`0603c7f4`) unless it's in title
  mode. On exit, ControlPhase calls the CD resume (`0603c80c`), which resumes at
  level 0xA0.
- **Ours:** `openlara/inventory.h:520` does neither.
- **Fix:** add a CDC pause and resume to `saturn/cd.cpp`.

### 187. The Caves-area levels play track 5 at load and loop it forever
*Closed 2026-11-17: as retail, 305318a.*

*Severity: audible · Confidence: confirmed · Fix: small · Audit: SND-14*

- **Retail:** no level-start track. The only CD plays are:
  - floor triggers (TriggerCDTrack `06011488`/`060115dc`);
  - the secret jingle;
  - Natla and the skater;
  - cutscenes;
  - the title track, looped.

  Track 5, a 2-minute cue, plays only from its floor triggers (LEVEL1 0:3:1 and
  others), once.
- **Ours:**
  - `openlara/common.cpp:46-50` sets `TRACK_TR1_CAVES` (5) for LEVEL1, 2, 3A
    and 3B, and `game.h:258` plays it at load.
  - `game.h:294-297` restarts it whenever the CD is idle, including after every
    triggered track and during the inventory.
- **Fix:** use `TRACK_NONE`, and auto-restart only at the title.

### 184. Room sound sources are never played
*Closed 2026-11-17: as retail, 305318a.*

*Severity: audible · Confidence: confirmed · Fix: medium (needs 183) · Audit:
SND-10*

- **Retail:** SoundEffects (`06014fbc`) plays every room sound source each frame
  (`DAT_06093a20`, count `DAT_06074c64`), with SPM 0. It uses flag 0x80 when the
  room is unflipped and 0x40 when flipped. The data:

  | Level | Sources |
  |---|---|
  | Lost Valley (LEVEL3A) | 10 × SFX 80 |
  | Qualopec (LEVEL3B) | 1 × SFX 79 |
  | Tihocan (LEVEL7B) | 1 × SFX 80 |
  | Natla's Mines (LEVEL10A) | 12 × SFX 79 |
  | Atlantis (LEVEL10B) | 38 × SFX 148 (flags 0xC0) |
  | Great Pyramid (LEVEL10C) | 8 × SFX 148 |

- **Ours:** the sources are packed (`tools/pack_level.py:694`) and loaded
  (`openlara/fmt/phd.h:560`), but never used.
- **Effect:** the waterfalls in Lost Valley, Qualopec, Tihocan and the Mines, and
  the lava in Atlantis and the Pyramid, are silent.
- **Fix:** a per-frame loop after the camera update.

### 156. The bonus game after finishing is missing
*Closed 2026-11-17: as retail, e77434b; checked in the host through the Pyramid's end into a bonus Vilcabamba.*

*2026-12-28, Alan's asks, on main 2026-12-31: every gun from the Caves on, as the PlayStation (its statistics, 80028228, redo levels 1-15 once the Pyramid is finished; retail Saturn's 06016558 only sets the flag, so its Caves stay pistols only). The title's Start Game page has New Game+ on up and down once the game has been finished, with an arrow beside the name; Start Game is always a normal game. Finished is bit 7 of the save's `shadows` byte, in every save made since, and an older save with the bonus game counts. Mednafen, over a power-off: a New Game+ save, a normal save made after finishing, an older finished save, and an unfinished one (no choice shown). "Save Game?" answered No at the end: the save already there gets that bit alone (osMarkFinished), its level and position kept; with no save nothing is written. Mednafen, down the Pyramid's real last slope and over a power-off: No with a crystal save (position and health as saved, New Game+ offered), No with a level-end save, No with none, and Yes. The prompt comes after the statistics, before the film, as retail's; at a level's end it ignores A for its first second (SAVE_WAIT), as a second quick press for the statistics answered it Yes unseen; with no backup memory chosen at boot it does not come.*

*Severity: gameplay · Confidence: confirmed (decoded) · Fix: medium · Audit:
INV-19*

- **Retail:**
  - The level stats routine (`06016558`) sets the bonus flag (`DAT_06092491`)
    after the Great Pyramid's stats.
  - ModifyStartInfo (`0602c0ec`) then gives all the guns with 1234 ammo.
  - Ammo isn't used up, enemy hit points double (decomp.c:19227), ammo counts
    are hidden, and "BONUS!" is printed.
- **Ours:** none.

### 163. No level statistics screen, and the level timer never counts
*Closed 2026-11-17: the screen and the timer as retail, 7cf974a; checked in Mednafen at the Vilcabamba end.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: INV-26,
MATH-16, LVL-32*

- **Retail:** the stats screen (`06016558`) and the level-complete sequencer
  (`060163d8`).
  - After every level except the Gym: fade to black, then the USAOPT background.
  - The lines are: the level name; "KILLS n"; "PICKUPS n"; "SECRETS n of m"
    (totals at `0x06060d24`); "TIME TAKEN m:ss" or "h:mm:ss" (timer/30).
  - It waits 4 flips, then for A or C, then shows the Save Game? prompt.
  - For Qualopec, Tihocan, Natla's Mines and Atlantis the stats come after the
    following cutscene.
  - The game timer (`DAT_06092484`) counts every tick in ControlPhase.
- **Ours:** none. `STR_LEVEL_STATS` is unused, `gSaveGame.time` is never
  incremented, and `nextLevel` (`openlara/game.h:15-31`) jumps straight on.

### 55. The shotgun runs OpenLara's own animation scheme
*Closed 2026-11-17: ported from retail, 78da850.*

*Severity: gameplay / visible · Confidence: confirmed (timing and sound) · Fix:
medium · Audit: GUN-4, GUN-24*

- **Retail:** AnimateShotgun (`0601ea54`), UndrawShotgun (`0601e76c`),
  DrawShotgun (`0601e6f4`); TR1X `lara1gun.c`.
  - The frames are absolute:

    | Frames | Phase |
    |---|---|
    | 0–12 | AIM |
    | 13–46 | DRAW |
    | 47–79 | RECOIL |
    | 80–113 | UNDRAW |
    | 114–126 | UNAIM |

  - Locked on a target: fire, run 48 to 79, back to 47. That is a 33-frame
    cycle.
  - Not locked (Action held, no target): the recoil is cut at 59, the gun jumps
    to frame 0 (rest) and is raised again over 1–12. That is a 26-frame cycle.
  - The rest pose is frame 0. Lowering uses UNAIM.
  - Holstering uses UNDRAW, with the mesh swap and SFX 6 at frame 101 (the
    Saturn value; PC uses 100).
  - From rest, the first shot comes after 13 frames.
- **Ours:** `openlara/lara.h:3564-3641`.
  - The rest pose is the last frame of DRAW.
  - Firing always cycles in 26 frames (reloadTimer 26, `lara.h:213`).
  - Lowering plays AIM backwards, and holstering plays DRAW backwards with
    `SND_HOLSTER` (7) (`lara.h:3455`).
  - The draw starts at frame 14 instead of 13, so the first shot comes a frame
    early.
- **Effect:** against a locked enemy our shotgun fires about 27% faster (0.87 s
  against 1.1 s). Firing at nothing shows a longer pump with no lower and raise,
  and the holster sound is wrong.
- **Fix:** port the three frame machines verbatim, with absolute frame numbers.

### 111. The water crocodile's smartness is 0x2000; retail's is 0x400
*Closed 2026-11-17: ported from retail, 437aa86.*

*Severity: subtle · Confidence: confirmed (object table) · Fix: small · Audit:
AI-40*

- **Ours:** it reuses the land crocodile's value (`openlara/enemy.h:1450`).

### 79. Water rats crawl along the pool bottom
*Closed 2026-11-17: ported from retail, 437aa86.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: small · Audit:
AI-8*

- **Retail:** VoleControl (`0602bd64`) moves pos.y toward the water surface by
  32 per frame.
- **Ours:** ITEM_RAT_WATER uses ground navigation and floor-following
  (`openlara/enemy.h:702-710`), so it sinks 64 per frame to the floor.
- **Effect:** in Midas and the Cistern, water rats crawl along the pool floor and
  can't bite Lara swimming at the surface.

### 78. The water crocodile can't move up or down
*Closed 2026-11-17: ported from retail, 437aa86.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-7*

- **Retail:** AlligatorControl (`06011698`) flies at 16 per frame, and stays at
  least 256 below the water surface.
- **Ours:** `Crocodile::initExtra` (`openlara/enemy.h:1560-1569`) never sets
  `nav.vSpeed`, so it stays 0 from `setExtra` (line 57). `updateLocation` clamps
  vertical movement to ±0.
- **Effect:** water crocodiles stay at their starting depth, and can bite Lara
  only at that depth. This affects the Folly, Colosseum, Midas, Cistern,
  Tihocan, Khamoon and Obelisk.
- **Fix:** vSpeed 16, plus the surface clamp.

### 80. Crocodiles and rats don't switch between land and water forms
*Closed 2026-11-17: ported from retail, 437aa86.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: medium · Audit:
AI-9*

- **Retail:**
  - A land crocodile entering an underwater room becomes the water crocodile. A
    water crocodile with no water under it becomes the land one.
  - A rat in water becomes a water rat, and a water rat leaving water becomes a
    rat.
  - A dead water crocodile floats up at 32 per frame to the surface, then its AI
    is released.
  - `06011698`, `0602ba74`.
- **Ours:** the type is fixed (`openlara/enemy.h:1462-1490`, `1888-1914`). A
  land crocodile or rat that enters water walks along the bottom, and dead water
  crocodiles stay down.

### 35. Surface swimming over shallow water, and climbing out, is looser than retail
*Closed 2026-11-17: ported from retail, 435efdf.*

*Severity: gameplay · Confidence: confirmed · Fix: small to medium · Audit:
LARA-7*

- **Retail** (LaraSurface `0602111c`, LaraSurfaceCollision `060217cc`,
  LaraTestWaterClimbOut `060218e8`):
  - Surface collision is a 700-tall box: probe at y+700, height 700, step-up
    limit -100, ceiling 100.
  - Lara is stopped when the floor under her is less than 700 below her, or on a
    front, ceiling or clamp hit.
  - Side hits turn her ±5°.
  - Climb-out works only onto a ledge between 511 above and 100 below the
    waterline (`front_floor + 0x4BB <= 0x263`).
- **Ours:**
  - `c_surf` uses an 800-tall box (`openlara/lara.h:2069`).
  - Surface swim forward allows a 384 step-up (`lara.h:2540`); the other surface
    states allow 128 (`lara.h:3085`).
  - The mid-floor stop applies only on steep slopes (`lara.h:1438`).
  - Climb-out allows a ledge up to 316 below the surface (`lara.h:1713`), and
    needs 100 more headroom.
  - Ceilings less than 100 above the water block surface swimming.
- **Effect:** in the shallow spots from issue 34, Lara swims over submerged
  ledges with her legs through the floor. She can climb onto ledges 100–316
  underwater, which retail refuses.
- **Fix:**
  - Collide at y+700 with height 700 and step-up -100.
  - Stop when the middle floor is below 0.
  - Climb-out range [-512, 100].

### 201. After every level load, save load or cutscene start, 10 ticks run at once
*Closed 2026-11-17: the clock restarts after each start, ff78ee4.*

*Severity: visible, and gameplay at load points · Confidence: confirmed (the
jump), likely (the audio lead) · Fix: small · Audit: MATH-9*

- **Retail:** GameLoop (`0601636c`) starts with nframes = 1. The level-start
  routine (`0603ab38`) zeroes the vblank counter (`DAT_06063888`) after loading.
- **Ours:**
  - `startLevel` and `gameLoad` run inside `gameUpdate`
    (`openlara/game.h:323-333`). `lastTick` was set before the multi-second CD
    load, so the next frame gets delta = 10 (`saturn/main.cpp:119`).
  - So 0.33 s of game time passes in one displayed frame: enemies move, Lara
    starts moving, and a cutscene skips 10 camera frames.
  - `sndPlayTrack` starts the cutscene's audio at the end of the load, so the
    picture probably leads the audio by about 8 ticks (0.27 s) for the whole
    cutscene.
- **Fix:** re-sync `lastTick = gVblankCount >> 1` after any load.

### 85. Natla's fight is missing flight, rockets, sounds and music
*Closed 2026-11-17: ported from retail, c2af101.*

*Severity: gameplay · Confidence: confirmed · Fix: large · Audit: AI-13,
SND-19*

- **Retail:** NatlaControl (`0602500c`; TR1X `ai/natla.c`).
  - **Stage 1:** she flies (fly speed 32) and fires a rocket every 30 frames.
    She lands with a 1/128 chance per frame once she has a shot, and on the
    ground fires 3 spread rockets. Each shot plays SFX 123.
  - **Lying down:** her hit points are DONT_TARGET, so Lara can't target her.
    Music track 54 plays when she rises, once the semi-death timer reaches 480.
  - **Stage 2:** her shards do 30 damage and travel at 250 per frame.
- **Ours:** `openlara/enemy.h` Natla.
  - No flight. Her rockets and shards fly since issue 84 (f484e2d), and the
    stage-two shards play SFX 123.
  - Her health is held at 1, so Lara's guns still lock on (`lara.h:3763` only
    skips health ≤ 0).
  - No SFX 123 and no track 54.
- **Needs:** 84 and 83.

### 83. Natla never re-aims her path at Lara
*Closed 2026-11-17: ported from retail, c2af101.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-12*

- **Retail:** Natla's smartness is 0x7FFF (object table).
- **Ours:**
  - The Natla constructor sets `aggression = 0` (`openlara/enemy.h:3140`), then
    reuses the field as her stage flag (0 or 1).
  - `moodAttack` (`enemy.h:269`) returns at once whenever rand ≥ aggression.
- **Effect:** in stage 2 she runs to random boxes instead of at Lara.
- **Fix:** use another field for the stage.

### 110. Dead flyers drift toward a stale waypoint
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: likely · Fix: small · Audit: AI-39*

- **Ours:** dead bats and dead water crocodiles move vertically toward the shared
  global `tinfo.waypoint` (`openlara/enemy.h:657`). That waypoint was left by
  whichever creature updated last.

### 108. Wolf and raptor details
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-37*

- Ours tilts the wolf and the raptor while walking (`openlara/enemy.h:1022`,
  `2139`); retail doesn't.
- The raptor's walk roar lacks retail's `info.ahead` check (`enemy.h:2144`).
- The wolf's bite lacks `info.ahead` (`enemy.h:1125`).
- The wolf's bite state sets its goal to RUN (`enemy.h:1129`); retail leaves the
  goal alone.

### 107. The creature turn is applied after the move
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-36*

- **Retail:** CreatureTurn (`0600be48`) rotates before AnimateItem, so the
  creature moves along its new heading.
- **Ours:** `angle.y += turn` is applied after the move
  (`openlara/enemy.h:807`).
- **Effect:** a one-frame lag of up to 6°.

### 106. Fly checks: no fly-height floor test, and the ceiling test uses the origin
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-35*

- **Retail:** BadFloor rejects a floor where `y > height + fly`. The ceiling
  test uses the creature's top bound.
- **Ours:** there is no fly test (`openlara/enemy.h:457-472`), and the ceiling
  test uses the origin (`enemy.h:676-688`).
- **Effect:** bats can poke into ceilings.

### 105. No random target point when there's no path
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-34*

- **Retail:** with no path yet, the target is a random point in the last box.
- **Ours:** clamps instead (`openlara/nav.h:307-311`).

### 104. Flyers in transit fly too low
*Closed 2026-11-17: ported from retail, 1e6b1dc.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-33*

- **Retail:** CalculateTarget lifts a flyer's target to at least 1024 above
  each box on the path.
- **Ours:** keeps the current height on secondary targets (`openlara/nav.h`).
- **Effect:** bats fly lower along corridors.

### 123. Doors don't block enemy pathfinding through portal sectors
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: subtle (AI) · Confidence: confirmed · Fix: small · Audit: LVL-13*

- **Retail:** InitialiseDoor (`06025960`; TR1X `objects/door.c`) blocks the box
  of the sector in the room behind the portal.
- **Ours:** `openlara/object.h:303` uses the portal sector's own box, which is
  "no box".
- **Effect:** 68 of the 93 doors sampled are affected, blockable ones included
  (Caves 28; Vilcabamba 8, 15, 22; Folly 1, 86; Atlantis 18, 21, 28, and
  others). Creatures path through closed doors.

### 121. Doors don't push Lara out of the way
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: LVL-13*

- **Retail:** DoorCollision (`0600ecc0`) pushes Lara out of the door's bounds,
  with a hit reaction while the door is moving. The Saturn has no "Lara is near
  the door" check; that is a TR1X addition.
- **Ours:** `openlara/object.h:279-282` is a TODO.
- **Effect:** Lara can clip into door panels as they open and close.

### 48. Enemy and door pushes are buggy
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: small · Audit:
LARA-20*

- **Retail:**
  - ItemPushLara (`0600edf8`), after pushing Lara, re-collides at Lara's own
    position.
  - Creatures push with bigpush = 0, to the edge of their bounding box
    (CreatureCollision `0600ebbc`).
  - Objects and doors use bigpush = 1 (`0600ec4c`, `0600ecc0`).
- **Ours** (`openlara/item.h:1231-1300`):
  - **(a)** `collideRoom` (`item.h:1290`) runs on the pushing item, not on Lara.
    This is an upstream OpenLara bug. Pushes into walls aren't undone, and valid
    pushes can be reverted.
  - **(b)** The box always grows by Lara's radius (`item.h:1243-1246`), so
    creatures hold her 100 units further away than retail.
- **Fix:** `lara->collideRoom`, and a bigpush flag.

### 98. Bored flying creatures aim at the floor
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-26*

- **Retail:** TargetBox, in CreatureMood (`0600a0fc`), sets the target y to the
  box height - 384 for flyers, and to the box height for walkers.
- **Ours:** `openlara/enemy.h:335-337` has the two swapped.
- **Effect:** after biting, a bored bat dives to floor level, and a bored water
  crocodile aims at the bottom.

### 109. The bear's hurt flag is sticky
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-38*

- **Ours:** once the bear is hurt, the injured flag is set again every frame
  (`openlara/enemy.h:1207-1214`). The violent mood therefore always treats it as
  just hit.
- **Effect:** a hurt bear flees whenever Lara is out of its zone.

### 94. The bear's upright walk is cut short every frame
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-22*

- **Retail:** BearControl, case 2. WALK keeps its goal unless roar, drop, touch
  or escape applies.
- **Ours:** the upright-walk state (`STATE_HIND`) always ends with
  `return STATE_HOWL` (`openlara/enemy.h:1270`), so the bear drops straight back
  to rearing.
- **Fix:** return goalState.

### 93. The bear never eats Lara's body
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-21*

- **Retail:** BearControl (`0600947c`, case 1). With Lara dead, the bear goes
  from STOP to EAT when she is within bite range and closer than 768.
- **Ours:**
  - `updateTargetInfo` returns early when Lara is dead, and zeroes `canAttack`,
    `front` and `hitMask` (`openlara/enemy.h:155-159`).
  - So the EAT check at `enemy.h:1244` can never pass.
- **Fix:** keep computing the target info after her death, as retail does.

### 96. Lara walks through the dead T-rex
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-24*

- **Retail:** DinoControl sets collidable = 1 every frame, including on the
  frame it deactivates (`|= 4` on byte 0x44).
- **Ours:** collision is cleared on deactivation (`openlara/enemy.h:809-817`).

### 95. The T-rex's head and neck barely turn toward Lara
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed · Fix: small · Audit: AI-23*

- **Retail:** CreatureHead(head >> 1) and neck = head, so up to 45° each.
- **Ours:** `openlara/enemy.h:1997` halves the actual head each frame and then
  lerps. It settles at about 10° for the head and 5° for the neck.

### 97. The T-rex kill doesn't set up Lara's state or the camera
*Closed 2026-11-17: ported from retail, 5a3516f.*

*Severity: visible · Confidence: confirmed (missing state), suspected (that her
guns stay visible) · Fix: small · Audit: AI-25*

- **Retail:** LaraDinoDeath (`060125f4`) sets Lara's guns to hands-busy and
  unarmed, sets air to -1, and sets the camera to follow-centre at 170° yaw and
  -25° pitch.
- **Ours:** `openlara/enemy.h:2048-2072` only moves Lara, swaps her meshes and
  sets the animation.

### 88. The torso boss doesn't grab Lara for its kill, and steers wrongly
*Closed 2026-11-17: ported from retail, 5a3516f. Decision taken: the forward walk's no-turn bug is reproduced (retail Saturn has it).*

*Severity: gameplay / visible · Confidence: confirmed · Fix: medium · Audit:
AI-16, CAM-23*

- **Retail:** AbortionControl (`06024b34`; TR1X `ai/abortion.c`).
  - **ATTACK3** (case 6) moves Lara to the torso and sets the O_LARA_EXTRA
    animation 0 and AS_SPECIAL. It holsters her guns, sets air to -1, and sets
    the camera to target_distance 2048 with FOLLOW_CENTRE.
  - **Steering:** it steers toward the path target, not toward Lara.
  - **FORWARD:** never turns. This is a TR1 bug: the turn is added to
    goal_anim_state instead of yaw (verified on Saturn, case 7).
  - **Death:** ExplodingDeath(-1, 250).
- **Ours:** `openlara/enemy.h:3416-3423` only calls `lara->hit(1000)`, so Lara
  drops in her normal death while the torso crushes empty air.
  - FORWARD turns 3° per frame toward Lara (`enemy.h:3378`).
  - The death has no body parts.
- **Decision:** reproduce the FORWARD no-turn bug? It shapes how the fight plays.

### 90. Kold's hit chance at range is too high
*Closed 2026-11-17: already fixed by 40c4c6c (Kold passes half the squared distance, tinfo.dist2 >> 1).*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-18*

- **Retail:** BaldyControl (`0602a558`; TR1X `ai/baldy.c`) passes
  ShotLara(info.distance / 2), half of the **squared** distance.
- **Ours:** `openlara/enemy.h:2803` passes `tinfo.dist >> 1`, half of the
  **linear** distance. That is a quarter of the squared distance.
- **Effect:** at 6 sectors he hits about 57% of the time instead of 38%.

### 92. The puma has 40 hit points; retail's has 45
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: gameplay (subtle) · Confidence: confirmed (object table entry 14 =
0x2D) · Fix: small · Audit: AI-20*

- **Ours:** `openlara/enemy.h:1581` sets 40.
- **Effect:** pumas in Khamoon and the Obelisk die one magnum shot early.
- **Checked:** the puma is the only difference. The hit points the Saturn's
  object setup (`0602cf08`) writes at OBJECT_INFO +0x26 match ours for every
  other creature:

  | Creature | HP | Creature | HP |
  |---|---|---|---|
  | wolf | 6 | bear | 20 |
  | bat | 1 | crocodile, alligator | 20 |
  | lion | 30 | lioness | 25 |
  | gorilla | 22 | rat, water rat | 5 |
  | T-rex | 100 | raptor | 20 |
  | mutant | 50 | centaur | 120 |
  | mummy | 18 | Larson | 50 |
  | Pierre | 70 | skater | 125 |
  | cowboy | 150 | Kold | 200 |
  | Natla | 400 | torso | 500 |
  | doppelganger | 1000 | | |

- **Damage:** the retail weapon table at `0x06062814` gives 1 (pistols), 2
  (magnums), 1 (Uzis) and 4 per shotgun pellet. These match ours too.

### 63. A dying creature still staggers Lara
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: GUN-12*

- **Retail:** CreatureCollision passes spaz = 0 when the creature's hp is 0 or
  below.
- **Ours:** `openlara/enemy.h:765` calls `collidePush(lara, cinfo, true)`
  regardless of health.
- **Effect:** touching a creature during its death animation makes Lara stagger
  in ours only.

### 62. Low creatures never stagger Lara
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: visible · Confidence: confirmed (code), likely (which creatures) ·
Fix: small · Audit: GUN-11*

- **Retail:** CreatureCollision (`0600ebbc`) staggers whenever the creature is
  alive and the stagger is enabled. There is no height gate.
- **Ours:** `openlara/item.h:1251` requires `(box.maxY - box.minY) > 256`.
- **Effect:** rats, water rats and bats push Lara without staggering her, and
  possibly crocodiles too, depending on their box sizes.

### 103. Creatures hit while Lara is out of their zone rarely flee
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: subtle · Confidence: confirmed · Fix: small · Audit: AI-32*

- **Retail:** CreatureMood, attack mood: when the creature is hit and Lara is out
  of its zone, it always flees.
- **Ours:** it flees 1 time in 16, and otherwise goes bored
  (`openlara/enemy.h:367`).

### 102. Blocking is not implemented
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: subtle (gameplay in places) · Confidence: confirmed · Fix: medium ·
Audit: AI-31*

- **Retail:** CreatureAIInfo (`06009950`), CreatureMood (`0600a0fc`) and
  ValidBox (`0600a04c`).
  - Lara's zone is marked BLOCKED when her box is blocked, for example when she
    stands on a pushable block.
  - A box reachable only through blocked boxes clears the required box.
  - ValidBox rejects blocked boxes.
- **Ours:** `@TODO blocking` at `openlara/enemy.h:150`, `184` and `389`.
- **Effect:** creatures keep "attacking" a Lara standing on a block, and can pick
  target boxes behind closed doors.

### 81. Fleeing creatures don't turn back when they reach their flee point
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-10*

- **Retail:** CreatureMood (`0600a0fc`; TR1X `box.c`). If the target box is no
  longer valid and Lara is in the creature's zone, the mood becomes BORED. BORED
  then re-picks ATTACK or STALK.
- **Ours:** `openlara/enemy.h:186-193` sets SLEEP when Lara is **not** in the
  zone, and otherwise keeps the mood. A fleeing creature keeps picking new escape
  boxes until a 1/128-per-frame recovery roll.
- **Effect:** wolves, rats, gorillas and gunmen flee far longer than in retail.

### 82. The T-rex, centaurs and the winged mutant ignore blockable boxes
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: gameplay · Confidence: likely (code certain, level effect inferred)
· Fix: small · Audit: AI-11*

- **Retail:** InitialiseSlot (`06023278`; TR1X `lot.c`) gives the T-rex, the
  winged mutant (O_WARRIOR1) and the centaur the BLOCKABLE (0x8000) block mask.
  They never path into blockable boxes, and BadFloor treats those boxes as
  walls.
- **Ours:** `openlara/nav.h:26` uses the BLOCKED (0x4000) mask for every
  creature.
- **Effect:** Lost Valley has 19 blockable boxes, so the T-rex may follow Lara
  into hiding spots it can't reach in retail.

### 89. The T-rex walks continuously; retail's stops and goes
*Closed 2026-11-17: ported from retail, 9615207.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: small · Audit:
AI-17*

- **Retail:** DinoControl (`060122fc`, case 2). WALK goes to STOP if
  `mood != BORED || !flags`, which gives the familiar stop-and-go stomping.
- **Ours:** `openlara/enemy.h:2023` stops only if `mood != SLEEP && !walk`.

### 114. Boulders never reset
*Closed 2026-11-17: 37383f1. Stopped boulders reset when their trigger lets go.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LVL-6*

- **Retail:** the rolling ball (`0602f33c`; TR1X `traps/rolling_ball.c`).
  - A stopped boulder stays in the active list. When its trigger goes inactive
    (antipad), it returns to its start position and resets its animation, ready
    to roll again.
  - A boulder death sets the camera to follow-centre at 170°, elevation -25°.
- **Ours:** `openlara/object.h:1553-1563` deactivates it for good.
- **Effect:** the antipad-reset boulders don't reset: Natla's Mines 33 and 35,
  Atlantis 127.

### 122. Closed doors don't block in flipped rooms
*Closed 2026-11-17: 37383f1. Doors write their flipped room's sectors too; pool 3328 for Atlantis.*

*Severity: gameplay · Confidence: likely · Fix: medium · Audit: LVL-13*

- **Retail:** DoorControl (`06025e94`) also closes the matching sectors in the
  flipped rooms, at init and in every door update (it writes 4 sectors).
- **Ours:** `openlara/object.h:292` is a TODO, and a door that has never been
  triggered never updates.
- **Effect:** doors in flip rooms don't block when the room is flipped:
  - Lost Valley 41; Qualopec 21, 32, 37; Folly 64
  - Cistern 45, 60, 62, 101, 103; Tihocan 19, 25
  - Khamoon 73–75, 89, 90; Sanctuary 14, 15
  - Natla's Mines 43; 9 doors in Atlantis; Great Pyramid 116

### 42. Slide direction bugs
*Closed 2026-11-17: 8a4f6cf. Ported from retail (see the commit).*

*Severity: gameplay · Confidence: confirmed (a, b), likely (c) · Fix: small ·
Audit: LARA-14, MATH-7*

- **Retail:** TestLaraSlide (`0601e404`; TR1X `lara.c`) and LaraSlideSlope
  (`0601d658`).
  - The angle difference is computed in 16-bit wrapped arithmetic.
  - The z tilt wins when |z| > |x| > 2.
  - The slide animation restarts only when the slope angle changes.
- **Ours,** `c_checkSlide` (`openlara/lara.h:1450-1487`):
  - **(a)** `abs(realAngle - angle.y)` isn't wrapped (`lara.h:1472`). On slopes
    descending toward -z (realAngle = -32768), any heading between 90° and 180°
    picks the back-slide and turns Lara around, where retail slides her forward.
    This affects 8–152 slope entries per level.
  - **(b)** When |z| > |x| ≥ 3, ours slides along x. That's 56 slopes in Lost
    Valley, 25 in Qualopec, 18 in Sanctuary, and 1–6 in the Colosseum,
    Atlantis, Tihocan and the Pyramid.
  - **(c)** Hitting a wall mid-slide sets goal Stop and doesn't restart the
    slide. Slide anim 70 has a Stop transition to 71, so Lara briefly stands up;
    retail restarts the slide. Ours also re-snaps her facing every frame.
- **Fix:** int16 wrap, retail's tilt precedence, and retail's restart rule.

### 39. Lava floors kill Lara when she isn't standing on the lava
*Closed 2026-11-17: 8a4f6cf. Ported from retail (see the commit).*

*Severity: gameplay · Confidence: likely (TR1X `lava.c`, Saturn trigger code
`06010350`) · Fix: small · Audit: LARA-11*

- **Retail:**
  - The lava floor burns Lara only when she is on it, `pos.y == floor`, not when
    heavy.
  - LavaBurn (`060308b0`) re-reads the floor height at y = 32000.
  - So standing on a bridge or block over lava, or hanging from a ledge, is
    safe.
- **Ours:** `openlara/room.h:907-913` kills her whenever she isn't in the air, or
  is swimming. It plays SND_LAVA instead of setting her alight.
- **Effect:** hanging over a lava sector, or swimming above a lava floor, kills
  Lara.
- **Fix:** retail's condition. The flames are issue 120.

### 38. Lava doesn't stop a walking Lara at its edge
*Closed 2026-11-17: 8a4f6cf. Ported from retail (see the commit).*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LARA-10*

- **Retail:**
  - The walk collision (ColWalk `0601c1cc`, flags | 0xE0) sets
    lava_is_pit.
  - GetCollisionInfo (`0600dc00`; trigger type 5 → 0x200) then treats a lower
    lava floor ahead as a 512 drop. A walking Lara stops at the edge like a
    ledge.
- **Ours:** the lava case is commented out as a TODO in
  `CollisionInfo::setSide` (`openlara/common.cpp:1509-1511`), so `stopOnLava`
  does nothing.
- **Effect:** walking carefully beside lava walks her straight in. Natla's Mines
  has 225 lava sectors, Atlantis 386 and the Great Pyramid 200.
- **Fix:** restore the lava-is-pit case.

### 37. Water currents don't pull Lara at the surface
*Closed 2026-11-17: 8a4f6cf. Ported from retail (see the commit).*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LARA-9*

- **Retail:**
  - LaraSurface (`0602111c`) calls LaraWaterCurrent (`06022150`) just as
    underwater does.
  - After the current moves her, it runs a full collision with wall deflection
    and resets the "old" position.
  - The sink trigger sets the current regardless of water state.
- **Ours:**
  - `openlara/lara.h:3958-3960` ignores the sink unless she's underwater.
  - `updateFlow` (`lara.h:3109-3139`) does no collision after moving her.

### 32. Underwater turning is slower and ramps up
*Closed 2026-11-17: 8a4f6cf. Ported from retail (see the commit).*

*Severity: gameplay (feel) · Confidence: confirmed · Fix: small · Audit:
LARA-4*

- **Retail:**
  - y_rot changes by ±1092 (6°) every frame, instantly, in Swim, Glide and
    Tread (`06021c9c`, `06021d58`, `06021e20`).
  - turn_rate isn't used underwater (LaraUnderWater `06021ab8`).
- **Ours:**
  - `s_turnUW` (`openlara/lara.h:585-600`) builds turnSpeed by 409 per frame up
    to 1092.
  - `updateUnder` (`lara.h:3159-3160`) takes 364 off before applying it. So the
    most she turns is 4° per frame, after a ramp of about 16 frames.
  - turnSpeed left over from land also spins her for a few frames after she
    enters the water.
- **Fix:** add ±1092 to angle.y directly, and don't apply turnSpeed underwater.

### 119. Lava emitters throw nothing
*Closed 2026-11-17: b634d11. Fountains throw blobs (10 damage), keeping 16 item slots free.*

*Severity: gameplay / visible / audible · Confidence: confirmed · Fix: medium ·
Audit: LVL-11, GFX-14*

- **Retail:** LavaEmitterControl (`060309b8`) and the lava blob (`06030aa0`);
  TR1X `traps/lava.c`.
  - Every active frame, an emitter throws a lava blob (object 176) with random
    direction and speed, and plays SFX 149.
  - Blobs fall under gravity 6, and do 10 damage on contact with Lara.
  - The emitter is solid.
- **Ours:** `LavaEmitter` has no update and an empty draw
  (`openlara/object.h:239-244`); the lava blob isn't implemented.
- **Effect:** no lava fountains, no damage from them, no sound. That is 6
  emitters in Natla's Mines, 7 in Atlantis and 13 in the Great Pyramid.

### 120. Lara never catches fire
*Closed 2026-11-17: b634d11. FlameControl's fire on Lara and LavaBurn's ten flames.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: medium · Audit:
LVL-12, GFX-16*

- **Retail:**
  - FlameControl (`0603071c`; TR1X `traps/flame.c`). Within 600 units the fire
    does 3 damage a frame. Within 300 it attaches a flame to one of Lara's
    joints, with a counter of -1.
  - That flame burns 5 a frame and loops SFX 150 until Lara is below a water
    surface or dead. The emitter's own flame then pauses for 100 frames.
  - LavaBurn (`060308b0`) puts 10 flames on random joints of her body.
  - Flame effects (0xB2) are created around decomp.c:36110/36179/36224.
- **Ours:**
  - `Flame::update` (`openlara/object.h:1928-1945`) only deals proximity damage,
    7 or 3 a frame, while she's near.
  - The lava floor (`room.h:905-913`) and the lava wedge (`object.h:1734`) just
    kill her, with no flames.
- **Effect:** in Palace Midas (5 emitters), the Great Pyramid (7) and anywhere
  with lava, Lara is never seen burning. In retail, fire is near-certain death
  unless she reaches water; in ours, stepping away stops it.
- **Fix:** an "attached to Lara" flame effect, plus LavaBurn.

### 54. The target is dropped the moment it dies, and Lara retargets while Action is held
*Closed 2026-11-17: 40c4c6c. See the commit: exact squared tests and distances, wrapped facing, the wolf's pounce rule, targets held through death.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: GUN-3,
GUN-14*

- **Retail:**
  - LaraTargetInfo (`0601f838`) has no hit-point check.
  - LaraGetNewTarget (`0601f9f4`) runs only when the target is NULL, which only
    happens when Action is released.
  - FireWeapon and HitTarget keep hitting the dead creature, with blood each
    time.
  - All 6 shotgun pellets test the same target, dead or not.
- **Ours:**
  - `openlara/lara.h:3699` drops the target
    (`if (arm.target && arm.target->health <= 0) arm.target = NULL`), and
    weaponFindTargets runs in the same frame.
  - `lara.h:3212` skips the sphere test on a dead target, so the remaining
    pellets of a killing shotgun blast ricochet as sparks.
- **Effect:** holding fire through a pack of wolves swaps to the next wolf
  automatically. Retail Lara keeps pumping bullets into the corpse until you let
  go of Action.
- **Fix:**
  - Drop the health check.
  - Allow hits on a target at 0 hp or below: blood, but no kill count.
  - Relax the ASSERT in `Enemy::hit`.

### 77. The "Lara is facing me" test doesn't wrap the angle
*Closed 2026-11-17: 40c4c6c. See the commit: exact squared tests and distances, wrapped facing, the wolf's pounce rule, targets held through death.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-6,
MATH-9*

- **Retail:** CreatureAIInfo (`06009950`) computes
  enemy_facing = (int16)(angle - lara_yrot + 0x8000), then tests |·| < 90°.
- **Ours:** `openlara/enemy.h:177` does
  `abs(rot - target->angle.y - ANGLE_180) < ANGLE_90` in int32. It is wrong for
  25% of all angle pairs (half of the true cases), depending on the sign of
  rot - ay.
- **Effect:** the wolf's STALK/RUN choices (`enemy.h:1042`, `1072`) and the
  T-rex's walk decision (`enemy.h:2005`) are wrong about half the time.
- **Fix:** cast the difference to int16.

### 76. Wolf pounce decision is inverted, with the wrong distance
*Closed 2026-11-17: 40c4c6c. See the commit: exact squared tests and distances, wrapped facing, the wolf's pounce rule, targets held through death.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-5,
MATH-7*

- **Retail:** WolfControl (`06032664`), RUN state (TR1X `ai/wolf.c`). Within
  1536 units, the wolf pounces (ATTACK) if it is within half the squared attack
  range (about 1086 linear), **or** if Lara is facing it. It drops to stalking
  only when it is far and her back is turned.
- **Ours:** `openlara/enemy.h:1040-1049` pounces only when within 768 (half the
  linear range) **and** Lara is not facing it; otherwise it growls and stalks.
  The facing flag itself is broken half the time (issue 77).
- **Effect:** wolves in Caves, Vilcabamba, Lost Valley and Qualopec seldom
  pounce. They creep up and bite (100 damage) instead of pouncing (50).

### 112. AI distances use an approximation, and enemy gunfire's hit chance is off
*Closed 2026-11-17: 40c4c6c. See the commit: exact squared tests and distances, wrapped facing, the wolf's pounce rule, targets held through death.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-41,
MATH-6, MATH-8*

- **Retail:**
  - CreatureAIInfo (`06009950`; TR1X `box.c:75`) sets distance = dx² + dz², and
    every range is a squared constant. CreatureTurn compares x² + z² < range².
  - ShotLara (`060289b8`; TR1X `people.c:97-107`): hit if
    rand < (R - d²) / (R / 0x7FFF) - 0x2000, with R = 7168² and an exact d².
- **Ours:**
  - `tinfo.dist = fastLength(dx, dz)`, which is max + min/2
    (`openlara/enemy.h:174`, `common.h:2787`). `updateNavigation` uses it too
    (`enemy.h:313`).
  - It overestimates by 0% along the world axes, 6.1% at 45° and 11.8% at
    26.6°, 8.7% on average. Every bite, attack, pounce and stalk threshold
    triggers up to 10.6% closer on diagonal approaches; a wolf bite at 345
    effectively becomes 309.
  - Enemy gunfire (`enemy.h:2254-2255`) squares `fastLength >> 4`. R = 448²
    makes R/0x7FFF truncate to 6 instead of 6.125. The range gate also uses
    `fastLength` (`enemy.h:2237`, `2252`).
- **Effect on gunfire hit probability** (retail, then ours along an axis / at
  26.6° / at 45°):

  | Distance | Retail | Ours |
  |---|---|---|
  | 1 sector | 0.730 | 0.750 / 0.745 / 0.748 |
  | 3 sectors | 0.566 | 0.583 / 0.538 / 0.561 |
  | 5 sectors | 0.240 | 0.250 / 0.123 / 0.186 |

  The effective maximum range drops from 7 to 6.26 sectors on diagonals.
- **Fix:** set `tinfo.dist = phd_sqrt(dx² + dz²)` once per creature per tick. The
  linear constants already equal the square roots of retail's, except
  DIST_STALK (3069 against 3072). Exact squares in the gunfire.

---

### 58. The shot hit test uses an approximate length, so targets are 15% smaller
*Closed 2026-11-17: 40c4c6c. See the commit: exact squared tests and distances, wrapped facing, the wolf's pounce rule, targets held through death.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: GUN-7,
MATH-6*

- **Retail:** FireWeapon (`0601fd2c`) accepts a sphere when x² + y² ≤ r²,
  exactly (a mul.l sequence).
- **Ours:** `openlara/lara.h:3230` rejects the shot when
  `fastLength(s.center.x, s.center.y) > s.radius`. `fastLength` is max + min/2,
  which overestimates by up to 12%.
- **Effect:** each sphere accepts only about 85% of its true area. There are more
  misses and ricochets, so fights take more shots; it shows most with pistols
  and Uzis at range.
- **Fix:** an exact squared test.

### 29. The button layout and control model differ from retail
*Closed 2026-11-17: 91bad01. Control Method 1; own step/roll bits; Walk+direction turns slowly; turn while stepping; step buttons shimmy and surf sideways. Methods 2 and 3 come with the options ring (145).*

*Severity: gameplay · Confidence: confirmed · Fix: medium · Audit: LARA-1,
INV-33*

- **Retail:**
  - S_UpdateInput (`060374b4`) maps the pad through a control-method table at
    `0x060637fc`. Default "Control Method 1":

    | Button | Action |
    |---|---|
    | A | Jump |
    | B | Action |
    | C | Draw |
    | X | Step Left |
    | Y | Look |
    | Z | Step Right |
    | L | Walk |
    | R | Roll |
    | START | Inventory |

  - Methods 2 and 3 can be picked in the options (issue 145). In those, L and R
    are always the sidesteps.
  - Sidestep and roll have their own input bits: 0x400 step left, 0x800 step
    right, 0x1000 roll.
  - Walk+Left/Right from standing is a slow turn.
  - Lara can turn while sidestepping, on land and at the surface.
  - Roll is read only by LaraAsStop and LaraAsRun. The step and surface handlers
    are `0601b9e0`, `0601ba68`, `06021414`, `06021494` and `06021514`.
- **Ours:**
  - `openlara/lara.h:2765-2772` maps A Action, B Jump, C Weapon, X Walk, Y = UP
    and DOWN together (roll), Z Look. L and R do nothing.
  - Sidestep is Walk+direction (`lara.h:664-676`, `944-964`, `1065-1069`), with
    no turning while stepping.
  - Because roll sets UP and DOWN, outside Stop and Run it acts as forward: a
    pull-up while hanging, a forward jump from the crouch, surface swim forward,
    nose-down underwater, keep walking.
- **Effect:** every button press differs from retail. Walk+Left gives a sidestep
  where retail gives a slow turn.
- **Fix:**
  - Add the roll, step-left and step-right input bits.
  - Map retail method 1 (optionally all three methods).
  - Port the retail state checks that use them.

### 30. Look works in every state and freezes Lara's movement
*Closed 2026-11-17: c5805c6. Look only in Stop and SurfTread with retail's speeds and limits; head eases back after the handler.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LARA-2,
CAM-6*

- **Retail:**
  - The look bit is read only in LaraAsStop (`0601b2e4`) and LaraAsSurfTread
    (`06021514`); there are no other reads in the decomp.
  - In any other state Look is ignored and steering keeps working.
  - LaraAboveWater (`0601af90`) has no look code.
- **Ours:**
  - `updateLook` (`openlara/lara.h:2852-2918`, called at `3940`) runs before the
    state handlers in every state and water state.
  - It turns the head and torso, then strips the directions:
    `input &= ~(IN_RIGHT|IN_LEFT|IN_UP|IN_DOWN)`.
  - The turn states also drop to Stop on Look (`lara.h:744`). That is TR1X's
    optional "enhanced look", not the original.
- **Effect:**
  - Holding Look while running stops Lara, because forward is removed.
  - It freezes steering in jumps and swims, and shimmying while hanging.
  - Retail keeps running and only looks once she stands still.
- **Fix:**
  - Do the head look only inside the Stop and Surface-tread handlers, with
    retail's limits.
  - Decay the head after the state handler, only when not looking.

### 133. An item chosen away from a keyhole stays armed and auto-inserts later
*Closed 2026-11-17: c5805c6. useSlot cleared at the end of Lara's collision each tick.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: INV-7,
LVL-23*

- **Retail:** the collision routine clears g_InvChosen at the end of every frame
  (`DAT_0606277a = 0xFFFF`, near decomp.c:10620; TR1X `collide.c`).
- **Ours:**
  - `onItem` (`openlara/inventory.h:1010-1028`) sets `useSlot`.
  - `useItem` returns false for keys, so `game.h:308-310` never clears it.
  - `Hole::apply` (`object.h:721`) then skips the Action check while `useSlot`
    is set.
- **Effect:** select a key in open space, and the next time Lara stands at any
  keyhole or puzzle hole she uses it without pressing Action. A wrong hole gives
  the "no" sound.
- **Fix:** clear `useSlot` after the frame it was chosen in.

### 51. Switches, keyholes, puzzle holes and blocks can be used with Lara's back turned
*Closed 2026-11-17: c5805c6. Heading difference wrapped to int16 before abs.*

*Severity: gameplay · Confidence: confirmed (code plus exhaustive count) · Fix:
small · Audit: MATH-7*

- **Retail:** TestLaraPosition (`0600f1bc`; TR1X `collide.c`) takes
  (int16)(lara.rot - item.rot) and compares it against signed bounds.
- **Ours:** `openlara/object.h:102-104` does
  `int16 ay = abs(lara->angle.y - angle.y)`. A raw difference of 32768 or more
  becomes negative and passes `ay > limit`.
- **Effect:** with the 30° yaw limit, the heading test is wrong for:
  - 150° of Lara's headings, for items with yaw -32768 (facing south)
  - 90°, for items with yaw ±16384
  - one value, for items with yaw 0

  Standing in a switch's or keyhole's box with her back to it, or side-on, Lara
  can still use it. This affects LIMIT_SWITCH, LIMIT_HOLE, LIMIT_BLOCK and
  LIMIT_MIDAS. Pickups are unaffected, because their item takes Lara's heading
  first.
- **Fix:** cast the difference to int16 before `abs`.

---

### 74. Every triggered creature's collision radius becomes 0
*Closed 2026-11-17: f8d1015. Whole radius; triggers skip the timer (radius) of creatures.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: small · Audit:
AI-1*

- **Retail:** CreatureAnimation (`0600b000`; TR1X `box.c`) pushes the creature
  back from bad floor by the object's full radius (wolf 341). CreatureCreature
  uses that radius squared. The radius comes from the object table (object setup
  `0602cf08`; OBJECT_INFO +0x2a).
- **Ours:**
  - `openlara/enemy.h:35` stores `radius = _radius >> 1`, half the value.
  - Worse, `radius` shares a union with `timer` (`common.h:1736`), and the
    trigger code writes `item->timer = FD_TIMER(data)` on every item it
    activates (`room.h:1010`).
  - Every creature trigger in the levels has timer 0, so the radius is 0 from
    first activation.
  - The radius tests in `updateLocation` (`enemy.h:556-645`) and
    `overlapsCreature` (`enemy.h:482`) never fire. Commit 1164c5a's wall-slide
    and creature-parting only half-work: the edge clamp works, the radius part
    doesn't.
- **Effect:** in every level, creatures hug walls and ledges with half their body
  inside them, and pairs of wolves or rats merge into each other.
- **Fix:** give enemies their own radius field, or stop the trigger writing timer
  on enemies; store the full radius.

### 75. Only the bear uses the violent mood; 12 other creature types use the timid one
*Closed 2026-11-17: f8d1015. Violent mood by type per retail's call sites; mutants timid on the ground, Natla violent from stage two.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-2*

- **Retail:**
  - CreatureMood(..., violent = 1) is called for the bear, crocodile, water
    crocodile, lions, lioness, puma, raptor, T-rex, water rat, Kold, centaur,
    mutants, Natla and the torso.
  - Violent creatures always attack when Lara is in their zone, and flee only
    when hit while she is out of it.
  - Checked at the call sites in `060119e0`, `06011698`, `06011f94`,
    `060122fc`, `06032a78`, `0602bd64`, `0602a558`, `06030cf8`, `06030ffc`,
    `0602500c` and `06024b34`.
- **Ours:** violent logic is chosen by `ITEM_FLAG_ANIMATED`
  (`openlara/enemy.h:195`), which only the Bear sets (`enemy.h:1170`).
- **Effect:** lions, raptors, the T-rex, crocodiles, Kold, centaurs and mutants
  stalk instead of charging whenever Lara is more than 3 sectors away. They also
  run away on about 1 hit in 16, or whenever hit while she is out of their zone.
  Retail never does that.
- **Fix:** a per-type violent flag. Separate it from the look-at mark first
  (issue 24).

### 24. The "already looked at" mark reuses ITEM_FLAG_ANIMATED
*Closed 2026-11-17: f8d1015. ITEM_FLAG_LOOKED_AT for the look-at mark.*

*Severity: subtle (latent) · Confidence: confirmed (code) · Fix: small · Audit:
CAM-19*

- **Retail:** a separate looked_at bit.
- **Ours:**
  - `openlara/camera.h:484` sets `ITEM_FLAG_ANIMATED`, and `room.h:895` tests
    it.
  - That same flag selects the violent mood (`enemy.h:195`), and the Bear's
    constructor sets it (`enemy.h:1170`).
- **Effect:** none in TR1's data today. A look-at on an enemy would make it
  violent, and a bear would count as already looked at.
- **Fix:** separate the two before fixing issue 75.

### 49. Pressing Jump+Draw while dead revives Lara at full health
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LARA-21*

- **Retail:** nothing like it.
- **Ours:** `openlara/lara.h:3930-3933` calls `restore()` (`lara.h:417-425`),
  which gives full health. It is a leftover OpenLara cheat.
- **Fix:** remove it.

### 157. No automatic GAME OVER, the wrong options, and it can be backed out of
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: small to medium · Audit:
INV-20*

- **Retail:** ControlPhase (`0600f66c`; TR1X `game.c`) and Display_Inventory(4)
  (`06017420`).
  - GAME OVER opens after Lara.death_count passes 300 frames (10 s), or 60
    frames (2 s) plus any button.
  - Its ring is titled "GAME OVER" and holds Game and Gamma. The passport opens
    automatically on Load Game / Restart Level / Exit to Title.
  - B is ignored, so it can't be left.
- **Ours:**
  - Only START opens it (`openlara/lara.h:3937`), at any moment after death,
    with no timer.
  - The ring holds Passport, Controls, Detail and Sound.
  - B returns to the dead game (`inventory.h:1000-1004`, `1161`).
  - There is no Restart Level.

### 154. You can save while dead
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: INV-17*

- **Retail:** there is no save page anywhere.
- **Ours:** the death page allows paging to SAVE_GAME
  (`openlara/inventory.h:843-866`), so `gameSave()` writes a dead Lara over the
  only save.

### 153. Saving: retail asks and confirms; ours saves silently and shows GBA error text
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: medium · Audit: INV-16*

- **Retail:**
  - At a crystal (`0602b940`): "Save Game?" YES/NO, default YES. Success shows
    "Save Complete!" for 60 vblanks. Failure shows "The file could not be saved!
    Try Again? YES/NO". The crystal is used up only on a successful save.
  - After every level's stats screen there is also a "Save Game?" prompt
    (`0602cb54`).
- **Ours:**
  - The passport's Save page writes at once, with no prompt and no confirmation
    (`openlara/inventory.h:879-896`).
  - On failure it shows STR_GBA_SAVE_WARNING_1-3: "No SRAM or FRAM / Saves will
    be lost / after GBA reboot!".

### 152. The passport and the save/load model are the GBA ones, not the Saturn's
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: large · Audit: INV-15,
INV-32*

- **Retail:** Option_Passport (`06026a90`), the load list (`06016a58`),
  CreateSaveGameInfo (`0602c35c`), the prompt and write (`0603c1bc`,
  `0602cb54`), BUP write (`0604605c`).
  - **Pages:**

    | Page | In game | At the title |
    |---|---|---|
    | 0 | Load Game | Load Game |
    | 1 | Restart Level | Start Game |
    | 2 | Exit to Title | (can't be reached) |

  - **There is no Save page.** Page 0 is skipped (forced to page 1) when saving
    is disabled or no save file exists.
  - **Load Game:** pressing A opens a "Select Level" requester (5 lines, width
    272). It lists every level reached so far, from the start-info "available"
    bits, plus "Current Position" after its level. Otherwise it shows "No save
    games!".
  - **Choosing a level** restarts it from its level-start inventory and plays
    its FMV. StartGame (`06016214`) plays FMVs for the Gym, Caves, Folly,
    Khamoon, Mines and Atlantis. Restart Level does the same for the current
    level. "Current Position" plays no FMV.
  - Page titles sit at y −24, with a background box and outline. There are no
    arrow glyphs.
- **Ours:** `openlara/inventory.h:831-905`, `1236-1261`.
  - Pages are Load / Save / Exit, and the in-game passport opens on Save
    (`inventory.h:437`).
  - Load lists only "Caves", "City of Vilcabamba" and "Current Position"
    (`inventory.h:1251-1258`), so anyone can jump straight to level 2.
  - The title passport can't flip; there is no Start Game and no Restart Level.
  - Arrow glyphs are drawn beside the title (`inventory.h:1512-1523`).
- **Related:** saving moves to crystals and the end-of-level prompt (113, 153).

### 113. Save crystals are disabled (reported in play)
*Closed 2026-11-17: 7ddfb8a. Retail's crystals, passport (Load Game list from the save's progress, Start Game / Restart Level, Exit to Title), save prompts at crystals and level ends, GAME OVER after 10 s or 2 s plus a button; the revive cheat removed.*

*Severity: gameplay · Confidence: confirmed · Fix: medium (with 152-153) ·
Audit: LVL-30*

- **Ours:** `openlara/object.h:399-411` sets the crystal (item 83) invisible
  ("disable crystals for now"), its `collide` is a TODO, and it is never
  activated.
- **Retail:** save crystal init `0602ba1c`, control `0602ba34`, draw
  `0602ba5c`, collision `0602b940`; PC equivalent `savegame_crystal.c`.
  - **Where:** every level except the Gym has 1 to 7 crystals.
  - **Init:** added to the active list at level start.
  - **Control:** animates every frame. Its one animation is 60 frames at rate 8
    (8 keyframes), looping about every 2 s. The keyframes spin it about Y and bob
    it between about -268 and -404 above the item's origin.
  - **Draw:** the ordinary animated-item routine (`060130fc`). There is no
    special glow. The mesh is a 5-vertex, 6-triangle flat-coloured bipyramid,
    lit by vertex normals.
  - **Collision, every frame:**
    1. Solid push first (ObjectCollision `0600ec4c`).
    2. Then require Action pressed, guns holstered, Lara not in the air, and
       Lara standing still.
    3. Turn the crystal to Lara's yaw (x and z rotation 0), and test her position
       with the pickup bounds at `0x06062c2c`: x ±256, y ±100, z -256 to +100,
       Lara's pitch within ±10°.
    4. If she passes, set the crystal invisible **before** building the save
       (CreateSaveGameInfo `0602c35c`), so the save already has it used.
    5. Call `0603c1bc`(save buffer, 0xD7C, 1). That shows the "Save Game?"
       YES/NO prompt (default YES), writes backup RAM, and ends with "Save
       Complete!" for 60 vblanks. On failure it shows "The file could not be
       saved! Try Again? YES/NO".
    6. On success the crystal stays invisible and is removed from the room, so
       it's single use. On NO or a failure, its status goes back to active.
  - There is no Lara animation and no sound in the collision itself.
- **Related:** the save model itself (152), the prompt (153), backup RAM (155).

### 159. No HUD ammo counter
*Closed 2026-11-17: c4279b5. HUD rounds for the shotgun, magnums and Uzis at (256, 64).*

*Severity: visible · Confidence: confirmed · Fix: small (after issue 52) ·
Audit: INV-22*

- **Retail:** DrawAmmoInfo (`06015f8c`) and MakeAmmoString (`06015f34`). With a
  non-pistol gun drawn, it prints "%5d A/B/C" in small digits at (256, 64).
- **Ours:** none.

### 144. No ammo counts and no ammo-box items in the ring
*Closed 2026-11-17: c4279b5. Boxes in the ring in their gun's place, gun rounds and box counts in small digits at retail's place.*

*Severity: visible · Confidence: confirmed · Fix: medium (needs issue 52) ·
Audit: INV-5*

- **Retail:** RingNotActive (`06018f8c`) and Inv_AddItem (`060196d8`).
  - The shotgun shows "%5d A" (ammo/6), the magnums "%5d B" and the Uzis
    "%5d C", in small digits at (64, −56).
  - Ammo boxes show count × 2.
  - Ammo picked up without its gun appears as its own ring item: Shotgun Shells,
    Magnum Clips, Uzi Clips. Picking up the gun converts the boxes into ammo.
- **Ours:** the main ring never lists SLOT_AMMO_*
  (`openlara/inventory.h:467-481`), and draws no ammo text.

### 52. Every weapon has unlimited ammo; no empty click, no switch back to pistols
*Closed 2026-11-17: 90c90cd. Rounds counted (6 a shotgun shot), the click and the pistols when empty, boxes add rounds, guns take in boxes; saves keep rounds. The ring and HUD counts are issues 144 and 159.*

*Severity: gameplay · Confidence: confirmed · Fix: medium · Audit: GUN-1*

- **Retail:** FireWeapon (`0601fd2c`; TR1X `larafire.c`).
  - Each call does `ammo->ammo--`; the shotgun loses 6 per shot.
  - At 0 it plays SFX 48 (the empty click) and requests pistols.
  - Pistols are reset to 1000 on every shot.
  - Starting ammo comes from the level's start info (InitialiseLaraInventory
    `06020b20`).
- **Ours:**
  - `weaponFire` copies the ammo into a local `int16 ammo` and decrements that,
    never the real value (`openlara/lara.h:3177`).
  - `lara.h:2722-2725` sets every weapon to -1 (infinite).
- **Effect:** magnums, Uzis and the shotgun never run out. The click and the
  switch back to pistols never happen.
- **Fix:** write the decrement back, count shotgun ammo 6 per shot, and start
  from the start info (issue 53). Ammo pickups must then add ammo, and the ring
  and HUD must show it (issues 144 and 159).

### 53. Starting inventory and weapon state come from OpenLara's GBA demo
*Closed 2026-11-17: 90c90cd. Retail's start info: per-level rebuild of the ring and her guns; Caves pistols only, Mines unarmed, home nothing. Retail forces the pistols as her gun at every level start (ModifyStartInfo), so a drawn Uzi at a level's end starts the next with the pistols drawn, not the Uzis as this entry said. START_LEVEL test starts get every gun.*

*Severity: gameplay · Confidence: confirmed · Fix: medium · Audit: GUN-2,
INV-6*

- **Retail:**
  - Every level start clears the rings back to the compass only
    (Inv_RemoveAllItems `06019ca8`).
  - It rebuilds weapons, ammo and medipacks from per-level start info
    (InitialiseStartInfo `0602c088`, ModifyStartInfo `0602c0ec`,
    CreateStartInfo `0602c20c`). Keys, puzzle items and lead bars never carry
    over.
  - A new game in Caves has pistols only and 0 medipacks.
  - LaraInitialiseMeshes (`06020d34`) shows the holsters of the start gun type.
    The shotgun on Lara's back appears only if she owns it.
  - gun_status (drawn or not) and gun_type carry into the next level.
  - Natla's Mines takes Lara's weapons away at its start.
- **Ours:**
  - `inventory.init()` (`openlara/inventory.h:231-258`) runs once, in gameInit
    (`game.h:117`). It adds pistols, shotgun, magnums, Uzis, 10 small and 5
    large medipacks (`inventory.h:246-254`), and `gameLoadLevel` never resets
    the counts.
  - `lara.h:2712` always selects pistols, with a TODO for Natla's Mines.
  - `lara.h:2731` calls `meshSwapShotgun(false)` unconditionally.
  - Lara always starts with her guns holstered.
- **Effect:**
  - Every new game is fully armed, and the shotgun shows on Lara's back in
    level 1.
  - Keys and puzzle items carry into later levels, and survive Exit to Title and
    new games. Used medipacks stay used across new games.
  - Finishing a level with the Uzis drawn starts the next level holstered with
    pistols; retail starts it with the Uzis drawn.
  - Natla's Mines keeps Lara's weapons.
- **Fix:** per-level start info, as retail.

### 2. Great Pyramid: the Scion can't be destroyed, so the exit never opens
*Closed 2026-11-17: 11c7690. Scion3 (retail's Scion3Control): targetable 5 hit points, its death runs the trigger under it, bursts with -200 bounces; door 116 opens. Host and Mednafen (room 50, 2:5).*

*Severity: gameplay (blocks the ending) · Confidence: confirmed · Fix: medium ·
Audit: LVL-2*

- **Retail:**
  - SCION_ITEM3 (object 145) has 5 hit points and is drawn by
    DrawAnimatingItem. Its mesh is 123 vertices, in LEVEL10C.
  - Scion3Control (`06026640`), when its health runs out:
    1. It goes invisible and runs a heavy trigger test at its own position.
    2. It spawns an explosion every 10 frames for 90 frames (3 s), each with
       SFX 104 and camera bounce -200.
    3. It removes itself.
  - The heavy trigger under it (room 50, sector 60) opens DOOR_2 116, the only
    way out. It also starts the earthquake (108), CD track 16 and the lightning
    (107).
- **Ours:** `openlara/item.h:1642` maps SCION_TARGET to `ViewTarget`. Its draw is
  empty (`object.h:227`) and it can't be targeted. The explosion effect (object
  151) isn't implemented; its `INIT_ITEM` is commented out in `item.h`. Both
  come from upstream OpenLara.
- **Effect:** the final Scion is absent and the game can't be finished.
- **Fix:**
  - A Scion3 class: 5 hit points, targetable, with the death sequence above.
  - The explosion sprite effect, which 84-87 need too.

### 84. Enemy projectiles and the explosion effect don't exist
*Closed 2026-11-17: f484e2d. Shards and rockets fly (Missile, retail's ControlMissile), explosions are sprite effects; mutants, centaurs and Natla fire them. Checked in the host and in Mednafen at Tihocan room 90.*

*Severity: gameplay / visible · Confidence: confirmed · Fix: large (shared by
85-87 and issue 2) · Audit: AI-13/14/15, GFX-10*

- **Retail:**
  - Projectiles are effects that travel:

    | Projectile | Fired by | Damage | Speed |
    |---|---|---|---|
    | Shard (O_MISSILE2 mesh, shade 3584) | ShardGun | 30 | 250 |
    | Rocket (O_MISSILE3 mesh) | RocketGun | 100, plus splash within 1024 | 220 |
    | O_MISSILE1 | Natla | | |

  - A hit makes Lara flinch, with the hit-direction stagger and SFX 31.
  - Missiles turn into O_EXPLOSION1 sprites on impact.
  - Saturn: effects 0xAC and 0xAD created around decomp.c:37010/37039;
    ControlMissile `060316a0`. TR1X `effects/missile.c`. LEVEL10C holds the
    MISSILE2/3 meshes.
- **Ours:**
  - `openlara/enemy.h:2817-2820` and `3110-3115` say "strike at once rather than
    fly". Every shot is instant hitscan at 100 damage, with no visible
    projectile.
  - The NATLA/MUTANT/CENTAUR_BULLET and EXPLOSION types are not instanced
    (`item.h:1647`, `1665-1668`).
  - Lara never staggers from a projectile, and SFX 31 never plays.
- **Effect:** Atlantis and Great Pyramid enemies hurt Lara with nothing visible
  travelling, can't be dodged, and nothing explodes.
- **Fix:** missile and explosion effects, ported from missile.c.

### 130. The Great Pyramid earthquake object is wrong, and carries TR2 behaviour
*Closed 2026-11-17: 43d61c0. Retail's EarthQuakeControl: 1/256 draw-RNG SFX 147 with -150, else 1/32 control-RNG SFX 70 with +50; TR2's wakes dropped.*

*Severity: subtle / audible · Confidence: confirmed · Fix: small · Audit:
LVL-20, SND-14*

- **Retail:** EarthQuakeControl (`06026800`). There is a 1/256 draw-RNG chance
  (rand < 0x100) of SFX 147 with bounce -150. Otherwise there is a 1/32
  control-RNG chance (< 0x400) of SFX 70 with a one-frame bounce of +50.
- **Ours:** `openlara/object.h:2164-2189`.
  - It plays SFX 99 (a click, or absent) with a shake of 15 on < 0x400, and SFX
    70 on < 0x800.
  - It also wakes flame emitters and falling ceilings in the room. That is TRX's
    TR2 earthquake (`TRX/src/trx/game/objects/general/earthquake.c`) leaking in.
    No such items are in that room today, so the effect isn't visible yet.

### 128. A flip with no effect cancels a running effect
*Closed 2026-11-17: 43d61c0. A flip without an effect leaves the running one.*

*Severity: subtle · Confidence: confirmed · Fix: trivial · Audit: LVL-17*

- **Retail:** TestTriggers (`06010350`, end) leaves the running effect alone when
  the flip has none.
- **Ours:** `openlara/room.h:1198` calls `setEffect(FX_NONE)` in that case.

### 127. Several flip effects are missing or wrong
*Closed 2026-11-17: 095d35a (flood), 43d61c0 (the rest). Effects run a tick at a time with retail's timings; checked each in the host (SOUNDS=1 BOUNCE=1 fx:N@T).*

*Severity: audible / visible · Confidence: confirmed · Fix: small · Audit:
LVL-16, SND-12/15*

- **Retail:** the effect table at `0x06060c64` has 16 entries (no flicker); each
  routine is between `06015ac0` and `06015be4`.
- **Ours:** `openlara/level.h:322-418`.
- **Differences:**

  | Effect | Used in | Retail | Ours |
  |---|---|---|---|
  | 7 raising block (`06015bbc`) | Palace Midas, Khamoon | SFX 117 once | missing |
  | 9 drop sand (`06015c70`) | Khamoon | SFX 161 once, then SFX 118 every frame for 4 s, rising from the camera target | missing |
  | 15 chain block (`06015be4`) | Tihocan | SFX 173 (not loaded in that level), then splash SFX 33 at frame 55 | missing |
  | 6 flood (`06015b44`) | Lost Valley, Cistern, Tihocan | SFX 81 every frame for 4 s (121 frames), positioned at Lara's x/z with a height moving from above her to below, so it swells and fades | one positionless loop that never stops (issue 183) |
  | 8 stairs to slope (`06015c34`) | Khamoon, Obelisk, Atlantis | sound at frame 5 | plays immediately |
  | 11 explosion (`06015d44`) | Natla's Mines | camera bounce -75 | 30-frame shake |
  | 5 earthquake (`06015ac0`) | Palace Midas | bounce -250 at 0; sounds at 0, 3, 20, 35, 50, 70; ends at 105 | sounds at 0, 3, 18, 33, 48, 69, extra shakes |

- **Also:** our `FX_UNK1`/`UNK3`/`UNK4` and effect 15 do nothing.

### 17. The camera shake model is different
*Closed 2026-11-17: 43d61c0. Retail's bounce in moveRetail (and the old camera's end), sources at retail's strengths; Scion3's -200 comes with issue 2.*

*Severity: visible · Confidence: confirmed · Fix: medium · Audit: CAM-11,
CAM-23, LVL-19*

- **Retail:** MoveCamera (`0600c054`) handles bounce.
  - A positive bounce is a one-tick jolt of pos.y and target.y, which then
    eases back.
  - A negative bounce adds random ±|b|/2 jitter (control RNG) to pos x/y/z and
    to the target, decaying by 5 per tick, so the view direction shakes too.
  - The bounce is applied before GetFloor, so the camera room is re-resolved.
- **Retail sources:**
  - EarthQuake flip effect: -250 (`06015ac0`)
  - Explosion: -75 (`06015d44`)
  - Earthquake object: -150 or +50 (`06026800`)
  - Torso landing: +500 (`06024b34`)
  - Scion3: -200 every 10 ticks (`06026640`)
  - DinoStomp anim effect (`060159b8`): a one-frame bounce of up to +100 within
    16 sectors. Used by T-rex steps, falling ceilings landing, Thor's hammer,
    the Mines cabin and the Torso.
- **Ours:**
  - `openlara/camera.h:593-598` is a vertical-only sine bob,
    `sin(7πt)·t·48`, with no RNG.
  - Callers set 5–30 ticks (`level.h:304-413`, `object.h:2167` and `2172`,
    `enemy.h:3352`).
  - `FX_FLOOR_SHAKE`/DinoStomp (`level.h:326-350`) shakes for up to 15 frames
    within 15 sectors, using its own `>> 4` formula.
  - The bob is applied after `view.room` is chosen (`camera.h:593-600`), so
    wrong-room and water edge cases are possible.
  - The Scion3 shake is missing entirely (issue 2).
- **Effect:** earthquakes, the T-rex, explosions, the Torso boss, the Atlantis
  and Great Pyramid scions.
- **Fix:** port bounce into `move()`, with the retail strengths at each source.

### 183. Looped sounds never stop (reported in play: the Cistern's flood)
*Closed 2026-11-17: 095d35a. Loops follow retail's per-update rule (nearest source sets the level, unplayed or out of hearing stops; flips and the inventory stop them); the flood is retail's swell-and-fade, checked in Mednafen at the Cistern switch. Retail's per-frame restart of item loops and its octave-down loop keying are not copied (decisions table).*

*Severity: audible · Confidence: confirmed · Fix: medium · Audit: SND-9*

- **Retail:**
  - The looped (mode 2) sounds are 79, 80, 81, 118, 148, 150, 154 and 155.
  - Every frame, SoundEffects (`06014fbc`) resets the ambient loudness. Sources
    and flip effects then call Sound_Effect, and the nearest emitter sets the
    volume and pan.
  - A slot nobody played that frame is stopped (`06023c7c`).
  - FlipMap (`060112a8`) and the inventory call StopAmbientSounds (`06023c00`).
  - The flood (`06015b44`) is issue 127.
  - The flame (`06030670`/`0603071c`) calls StopEffect(150) when it goes out.
- **Ours:**
  - `openlara/level.h:383` plays FX_FLOOD as one positionless LOOP call that is
    never stopped. In Lost Valley, the Cistern and Tihocan the full-volume roar
    continues until the level ends. Reported in play 2026-11-17: in the
    Cistern, after the switch floods the rooms, the flood sound loops forever.
  - `object.h:1936` loops 150 for the Flame, and FlameEmitter
    (`object.h:1960`) removes the flame with no `soundStop`, so the loop runs
    on.
  - The last emitter called sets the volume, not the nearest. Going out of range
    freezes a loop at its last volume.
- **Fix:** ambient-slot logic, plus a per-frame "not played means stop" rule.
- **Retail quirks to decide on (likely):**
  - Item-driven loops (fire) are reset in the same frame they're played, because
    items run before SoundEffects. So retail restarts them every frame, which
    stutters.
  - Looped voices are keyed with 0x1830 (`06046c5c`): LPCTL 1 plus **PCM8B**, on
    data loaded as 16-bit (LEA = bytes/2 − 2). So retail's loops play about an
    octave lower, over the first half of the data.

### 6. Atlantis doppelganger: wrong mirror point, no floor triggers, no death
*Closed 2026-11-17: 0d542b1, as retail's ControlEvilLara: retail's mirror point, an immediate fall, the heavy triggers on her fall and landing, the death state. Also non-Lara items keep their speed in the air (AnimateItem), which had carried her out of the pit. Host logic build: with trapdoor 32 open she drops to the pit floor and door 31 opens.*

*Severity: gameplay (likely blocks Atlantis) · Confidence: confirmed for the
code, likely for the softlock · Fix: small to medium · Audit: AI-4*

- **Retail:** ControlEvilLara (`06020e84`; TR1X `ai/evil_lara.c`).
  - She mirrors Lara about the fixed point (36864, 61440), the centre of room
    10, the arena: x = 0x12000 - x, z = 0x1E000 - z.
  - While falling and on landing she runs TestTriggers on her floor, heavy
    triggers included.
  - Then she plays the death state (8).
- **Ours:**
  - `openlara/enemy.h:913-917` mirrors about the centre of her start room:
    room 57, centre (29184, 59904), so she lands about 15 sectors off.
  - The fall code (`enemy.h:897-910`) never runs the floor triggers and leaves
    her frozen in the fall pose.
- **Level data:** the only trigger that activates door 31 is the heavy trigger
  at room 10, sector (9, 3). Trapdoor 32 also has a switch.
- **Effect:** the double is in the wrong place, and door 31 probably never
  opens, which likely blocks Atlantis. How she is drawn is issue 212.
- **Fix:**
  - Use retail's constants.
  - Run the floor triggers (heavy) on her fall and landing.
  - Set the death goal state.

### 5. Pierre drops only the scion; Tihocan's second key is missing
*Closed 2026-11-17: 8a1febf, as retail's PierreControl: magnums, scion piece and Key 1 dropped where he dies. Host logic build: all three appear in room 110, beside keyhole 87.*

*Severity: gameplay (likely blocks Tomb of Tihocan) · Confidence: likely · Fix:
small · Audit: AI-3*

- **Retail:** PierreControl (`06028ef0`), on death, calls SpawnItem
  (`0601aca0`) three times: the magnums (0x56), scion piece 2 (0x90) and Key 1
  (0x81). TR1X `ai/pierre.c` matches.
- **Ours:** `openlara/enemy.h:2445` drops only `ITEM_SCION_PICKUP_DROP`.
- **Level data (LEVEL7B):**
  - Two Key 1 keyholes (items 48 and 87), but only one Key 1 placed (item 11).
  - Pierre (item 82) stands in room 110, next to keyhole 87 in room 111, so the
    second key should be his.
- **Effect:** the second gold keyhole probably can never be opened, and Lara
  never gets his magnums.
- **Fix:** drop all three items.

### 7. Trapdoors support the wrong second sector (mirrored)
*Closed 2026-11-17: c8dd58f, as retail's OnTrapDoor: the second sector is the one ahead. Mednafen: Lara stands between Khamoon's trapdoors 54 and 59 (room 42, sector 7:4), which neither covered before. In Vilcabamba the mirrored sector was a wall or a floor, so nothing changes there.*

*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: LVL-5*

- **Retail:** OnTrapDoor (`0602fadc`; TR1X `objects/trapdoor.c`). A closed
  trapdoor covers its own sector plus one neighbour:

  | Yaw | Neighbour |
  |---|---|
  | 0 | z+1 |
  | 180° | z-1 |
  | 90° | x+1 |
  | -90° | x-1 |

- **Ours:** `openlara/item.h:801-805` takes dx/dz as trapdoor minus query, so it
  covers the opposite neighbour in every case.
- **Effect:** Lara falls through the far half of a closed trapdoor, and can walk
  on air on the other side. Affected items:
  - City of Vilcabamba: 27, 61, 62
  - City of Khamoon: 34, 35, 40, 41, 54, 56, 57, 59, 80
  - Atlantis: 119, 120
  - Great Pyramid: 13, 14, 114, 115
- **Fix:** flip the signs.

---

### 4. Pushed and falling blocks never fall, and land with no thud
*Closed 2026-11-17: 32c4676, as retail's MovableBlockControl: above the floor a block falls, and lands with the floor shaking and sound 70. Mednafen: the Folly's blocks 19 and 20 fall 4096 and 6144 and settle; a push on flat floor stays level.*

*Severity: gameplay (blocks St. Francis' Folly) · Confidence: confirmed · Fix:
small · Audit: LVL-4*

- **Retail:** MovableBlockControl (`0602409c`) turns gravity on when the block is
  above the floor (`pos.y < height`). On landing it calls DinoStomp (a camera
  bump) and plays SFX 70.
- **Ours:**
  - `openlara/object.h:1219` tests `pos.y > roomFloor`, which is inverted.
    Upstream has the same bug.
  - Line 1228 is a TODO for the landing ("EarthQuake + playSound 70").
- **Effect:**
  - Blocks pushed off a ledge hover in mid-air.
  - The Folly's blocks 19 and 20 start 4096 and 6144 units above the floor they
    must reach.
  - No block anywhere lands with a thud.
- **Fix:** invert the test, and add the stomp and SFX 70.

### 3. Thor's hammer tests its heavy trigger in the wrong sector
*Closed 2026-11-17: 32c4676, as retail's ThorsHammerControl: the heavy trigger under the handle, and the head's square raised two blocks while Lara lives (missing too). Mednafen: blocks 19 and 20 released, the floor 75 -> 67.*

*Severity: gameplay (blocks St. Francis' Folly) · Confidence: confirmed · Fix:
small · Audit: LVL-3*

- **Retail:** Thor's hammer control (`06022c3c`, case 3; TR1X
  `objects/thors_hammer.c`). When the hammer reaches its "done" state, the heavy
  trigger test runs at the **handle's** own position. Only then does
  AlterFloorHeight (`060249a0`) raise the floor by 2048 at the head's position.
- **Ours:** `openlara/object.h:1824-1826` tests at the head's position.
  - That sector (room 25, sector 48) holds only a pad trigger.
  - So the heavy trigger in room 25, sector 51, which activates blocks 19 and
    20, never fires.
- **Effect:** the Folly's Thor room can't be completed. This, issue 1 and issue
  4 each block it on their own.
- **Fix:** run the trigger test at the handle's position.

### 1. Items that start hidden never appear when their trigger fires
*Closed 2026-11-17: ba2cd3d, as retail's TestTriggers: a non-creature turns active whatever its status; pickups and holes, with no control routine, are left not active and off the active list. Mednafen: the Mines' pistols (82) shown, Qualopec's slab (38) falls with its collision live.*

*Severity: gameplay (blocks progress) · Confidence: confirmed · Fix: small ·
Audit: LVL-1*

- **Retail:** TestTriggers (`06010350`), object action. Once an item's code bits
  are complete and it isn't already active, a non-creature item is set active
  unconditionally (status byte 0x20) and added to the active list. Items with no
  control routine then drop back to "not active", but they are visible and can
  be touched.
- **Ours:**
  - Items flagged "once" in the level data start invisible
    (`openlara/item.h:1058-1062`, ONCE → `ITEM_FLAG_STATUS_INVISIBLE`).
  - The trigger (`openlara/room.h:1033-1037`) calls `activate()` and sets
    `STATUS_ACTIVE` only when the status is 0, so invisible items stay
    invisible.
  - They aren't drawn (`draw.h:851`) and Lara's collision loop skips them
    (`lara.h:361`).
  - Creatures are unaffected; `Enemy::activate` (`enemy.h:714`) handles them.
- **Effect** (from the level data):
  - **Natla's Mines:** fuse item 42 (switch 79) never appears, so the fuse
    puzzle can't be finished. The pistols (82) and the boat (2) never appear
    either.
  - **Atlantis:** the Uzis (37) never appear.
  - **Tomb of Qualopec:** the ceiling slabs that collapse after the scion is
    taken (24, 25, 26, 68, 38, 39) fall invisibly and do no damage.
  - **St. Francis' Folly:** blocks 19 and 20 never appear (see 3 and 4).
- **Fix:** in the trigger's object action, clear the hidden status of
  non-creature items and set them active, as retail does.

### 308. A skipped video leaves the screen black for a minute on the Saturn
*Closed 2026-11-10: fmvPlay ends its stream (cd.cpp cdStreamStop): the drive paused, then what it read dropped.*

*Kind: bug - Size: every skip of a video, on the Saturn - Fix: small*

- Reported by the user on the Engineering Sample 1 disc, 2026-11-10: skipping an opening video with START sometimes leaves the screen black a long while, then the ring comes up.
- A START made up by the game (`make FMV_SKIP_AT=1200`: every video skipped 20 s in, so only CAFE is) shows it unaided on the Saturn: shots every 2 s after the skip were black for about 58 s, the title picture never showed, then the ring. Skipped 150 vblanks in (2.5 s), nothing. Mednafen never shows it.
- Why: a skip left the drive reading the rest of the video into the CD block's buffer, and the next read (the title picture's, `screenShow`) went in while it did. That read failed: `screenShow` drops a picture it can't read, and the picture never showed. That it failed by `cdRead`'s timeout (its sector-count poll, 0x240000 commands) is inferred, not measured: the black lasted about as long as that poll takes. Retail's player closes the file on a skip (`06043068` -> `060433f4`).
- The same disc with the fix on the Saturn: one black shot after the skip, the title picture, the ring.

### 306. Room textures at full size show half their texels along each line (Fast)
*Closed 2026-11-09, the user's call after a Saturn matrix: B, 8fd3df1. Within 4096 every texel, as retail: split pieces and whole faces drawn without Fast, the near split at 3072. Past 4096 Fast stays: rooms without Fast everywhere cost 2.3 to 5.4 ms of VDP1 and took the ledge and the vines to 20 fps.*

*Kind: look - Size: 85% of the full-size room area along the Caves back wall - Fix: the user's call, it costs VDP1 time*

- Seen in the video's mips walk, 2026-11-09: at about 19 s of `build/video/saturn/mips_sbs_B_retail_vs_ours.mp4` our back wall stretched and clumpy beside retail's, both at full size by the tint (no room art on our disc).
- Room faces are drawn with PMOD_HSS, Fast (76e4250, 2026-10-25, before the mips: the bridge view 12 -> 15 fps then). On a line shorter than the texels it crosses, VDP1 then reads only the even ones (Mednafen `vdp1.cpp` SetupDrawLine). Texels 1.5 (`gTexels` 6, 2026-11-02) keeps full size until 1.5 texels a pixel along a face's longest line, so a full-size face between 1 and 1.5 always has Fast at work: 32 of 64 texels along each line, each over 1.3 to 2 pixels. Retail never sets HSS.
- Probe walks in Mednafen: along the back wall, full size is 52% of the rooms' textured area on screen and Fast is at work on 85% of it; running from the level's start, 53% and 62%.
- So 1.5 shows no more texels along lines than 1.0: in that band it has the half size's count, every other texel instead of filtered. It adds rows across the lines only.
- Mednafen, VDP1 ms a list (the calibrated model), each way set by poke in one running game:

| Spot | Today (1.5, Fast) | 1.5, rooms without Fast | 1.0, Fast | 1.0, rooms without Fast |
|---|---|---|---|---|
| Ledge | 32.22 | +2.76 | -0.35 | +0.78 |
| Caves back wall, the walk's 19 s view | 20.98 | +1.57 | -0.63 | +0.18 |
| Caves back wall, close (z 32391) | 16.32 | +1.74 | -0.13 | +1.47 |
| Cistern | 22.87 | +1.58 | 0 | +0.87 |

- Mednafen prices lines shrunk without Fast low (its own note: 100% more on the hardware). On the Saturn, Fast off on every face (rooms and meshes, a 2026-11-05 build) took the ledge's list from 28.1 to 34.5 ms, 30 to 20 fps. A Saturn run at the ledge would price the rooms-only ways.
- Ways: Texels 1 (free; a full-size face's longest line is never shrunk, the band takes the filtered half size); rooms without Fast at 1.0, or at 1.5 for every texel as retail shows them; or ripmaps (half wide, full tall) for the band, today's VDP1 time with filtered texels. Pictures: scratchpad mips/capwall (the same list four ways) and mips/ways_out.
- Saturn, HW_LOG test discs, VDP1 ms a list (30 fps unless said): main 4e60502 / A (pieces without Fast) / no Fast, Texels 1.5 / no Fast, Texels 1.0 / B (split 3072, no Fast within 4096). Ledge 28.1 / 29.0 / 33.6 (20 fps) / 29.1 / 27.4. Lost Valley ledge (285) 24.7 / 24.7 / 27.8 / 24.7 / 24.7. Lost Valley plants 25.3 / 25.4 / 28.3 / 25.3 / 25.3. Vines, before their plane, 32.5 (29.1 fps) / 33.9 (20) / 37.7 (20) / 33.9 (20) / 32.8 (25.6). Cistern diagonal 21.7 / 22.2 / 24.0 / 22.5 / 21.4. Cistern flooded 24.4 / 24.9 / 27.2 / 25.1 / 24.1. With the vine plane: main 24.44, B 24.90. B's slave room work 0.3 to 1.0 ms under A's; the master's work the same in every way. Traces: build/night/mx_*.json.
- Backup, the user's word 2026-11-09: A (split at 4096, the pieces without Fast, whole faces with Fast) missed only at the vines, before their plane (+1.4 ms over main, 20 fps); the plane left them 24.44 ms, so A should fit there too (not measured with it). B stays until something calls for A. To go to A: `NEAR_SPLIT` (faces.cpp) and `.LnearSplitFar` (facesroom.s) to 4096; with `.LnearFastFar` also 4096 only a face too near to split but drawn whole (sparse, a cache miss) still drops Fast.
- The Engineering Sample 1 release is A exactly as measured: branch `sample`, 8d7a9e5 (the split to 4096 and no `CLIP_NO_FAST` mark; Mednafen tallies against the trial disc: the Cistern the same, the ledge one tied face turned the other way).

### 305. A turned texture that keeps turning, frame after frame
*Closed 2026-11-09: the turn margin, e3869d5 (merged 02e919d, fixed in the code 8fd3df1): a face keeps its turn till the other way saves an eighth of its lines. Within 4096 room faces are drawn without Fast now (306), so there are no streaks to turn there.*

*Kind: look - Size: found 2026-11-09: the turned copies are right, the turn flips back and forth - Fix: the user's call: a margin on the turn, and Fast (306)*

- Seen by the user on the Saturn, 2026-11-09, while recording the video's mips walk: a face whose texture turns every frame, like a rotation, as if the turned path weren't getting the turned copy (or the copy weren't there) and turned the unturned texture instead.
- Seen on a test disc, not on main: `trs_video/builds/capn3_4e60502_cavesstart_plain`, 4e60502 with the room art left out (test only: `pack_level.py`'s `room_art()` call skipped, so the rooms keep the original texels and colour tables, and the mips are reduced from those). Caves, from the level's own start, a slow walk through the first big cave. Check unmodified 4e60502 at the same place first: leaving the room art out could be the cause.
- Recording: `build/video/saturn/mips_n3_ours_plain_walk.mp4` (27 s, 60 fps). Time and place in it not noted yet. The tinted walks at the same place (`mips_n1_ours_walk.mp4`, also without room art, and `mips_m1_tinted_walk_take2.mp4`, with it) may show it too.
- Found 2026-11-09, in Mednafen on the same disc. The copies are right: a probe walked the Caves from the level's start and along the back wall (974 lists) and compared every cached slot's texels in VDP1 VRAM with the texture set, transposed for a turned slot: 15,583 checks, none wrong.
- What turns is the texture's grain. A quad decides its turn (lines along the texture's rows or its columns) by which way makes fewer lines, with no margin, so a face about square on the screen flips every other frame as the camera moves: on the back-wall stretch 53 faces of 300 px or more did, some 30 times. Fast (306) reads every other texel along a line, so a texel shows as a 2-pixel streak along the lines; when the lines turn, the streaks turn with them. A texture that isn't square also changes size each flip (full and half size by turns, its texels per line differing each way).
- The same list redrawn by the fork's VDP1 code with its turned faces drawn unturned: with Fast the back wall's streaks go from upright to flat; without Fast only which texels and rows are skipped changes. Cures: a margin on the turn (keep the last one unless the other way saves, say, an eighth of the lines), which costs next to nothing, and Fast off, or Texels 1, so the streaks aren't there to turn (306).

### 297. Spots the user picked in play where VDP1 is over
*Closed 2026-11-09: 5cfdeac, the vine rooms' floor and ceiling on VDP2 (rooms 26 and 27; room 20 left as it is). Saturn at the vines (HW_LOG test disc): VDP1 32.55 -> 24.44 ms, 29.1 -> 29.9 fps, the slave's room work 19.1 -> 11.2 ms. The user walked it on the Saturn: VDP1 at 71% under the vines. The hanging strips (fa00da4, 44ad634) had brought it from 37.8 to 32.3 ms.*

*Kind: speed - Size: on the Saturn only the Caves' vines are over: 20 fps, VDP1 37.8 ms - Fix: the vines to be looked at; the rest left alone at the user's word*

- The user, walking the review discs in Mednafen, 2026-11-05 (HW_NO_ENEMIES). Lara / camera / pitch and heading of the camera, as the scene page shows them:
  - City of Khamoon, the open view, the one that matters most: room 12, Lara 28699, -1536, 32914, heading 4000; camera 27152, -2103, 32925, 0047 4047. 12 rooms, 778 commands, 46 meshes, vdp1 101, cpu 53.
  - City of Khamoon, staring at a corner: room 12, Lara 27947, -512, 36945, heading 4034; camera 26891, -1104, 37628, ffa8 5762. 17 rooms, 748 commands, 48 meshes, vdp1 100, cpu 61. Next to 292's model spot. Nothing heavy in sight, so it's overdraw behind the wall.
  - Natla's Mines, between two walls, a place players reach easily: room 68, Lara 51178, -9984, 93119, heading c219; camera 52791, -10400, 93038, 0b51 c216. 11 rooms, 623 commands, 39 meshes, vdp1 115, cpu 51.
  - Caves, the vines: room 26, Lara 9590, 5888, 83354, heading 18ab; camera 8282, 5054, 82552, 0014 299a. 3 rooms, 1041 commands, 52 meshes, vdp1 138, cpu 54. The user remembers it dropping frames on the Saturn too.
- The camera's heading is where Lara is seen from, so `AT_YAW` at the camera's heading gives the same view from `tools/hwtest.sh at`.
- The same frames, VDP1 list, Mednafen (`tools/stepwise.py`) -> Saturn (`tools/hwtable.py`, tag u1, u1c): Khamoon corner 33.3 -> 27.4 ms; Khamoon open 33.6 -> 26.5; Natla 35.6 -> 27.2; vines 47.7 -> 37.8. The Saturn is 0.76-0.82 of Mednafen at all four. Master's work 13-15 ms at the first three, all at 29.9 fps with no wait on VDP1. Vines 19.9 fps, the master waiting 29.8 ms on VDP1, 20.1 ms of work.
- The user played the sphinx on the Saturn: "performs perfectly fine". So no solid boxes at Khamoon or the houses for now, though the stepper shows the corner's list is 60% commands that leave no pixel: 511 of 737, 20.1 of 33.3 ms in Mednafen, nearly all room 12 hiding itself and what's behind.
- Vines, in Mednafen: static 8 alone is 291 commands, 16.4 ms; room 26 19.1 ms, of which 9.9 ms ends up under the vines and 8.5 ms under its own faces; room 27 7.4 ms, of which 4.4 ms is its floor under room 26's. 7 ms has to go on the Saturn.
- Natla's two houses can both be entered, so their doors and inner walls stay. The left: door 69 opened by the switch at room 71, sector 2,2; inside, Uzi ammo, a big medikit, a puzzle item. The right: door 70 worked by pads at room 67's sectors 3,5, 3,6 and 4,5; a corridor from room 74 with switch 66 in it.

### 304. The plane showed far from where it belongs, through gaps
*Closed 2026-11-05: 8579cf9, maps placed where their tiles are; the long strip by 153b7d9 (301). Mednafen at the pit: the same as a build with no planes.*

- Reported in play, 2026-11-05: Caves room 14, the pit under the bridges (Lara 26625, 6656, 50869, heading ca85), on the plane trial: the leafy ceiling of rooms 26 and 27 showing behind the bridge, 25 sectors from them.
- A plane's map holds 32 x 32 sectors and repeated across the level, so wherever VDP1 left the frame clear, some tile of the plane showed. The long strip was faces the black test left out (301); a small square through another gap stayed.
- Now a set whose tiles fit one map has it placed there, on the fewest pages of names, and VDP2 shows nothing past its edges (screen-over transparent). The Caves' and both Cistern sets: names 15 -> 11 and 26 -> 20 pages. Saturn photos: the vine rooms and the Cistern's flooded hall draw as before.
- Lost Valley's floor runs 38 sectors north to south and still repeats: 7 tiles of room 31 (x 37-40, z 7-9) share map squares with room 30's, 32 sectors south, and stay polygons. The user, having played the level: fine so far, to watch in playtests.

### 303. A recess above the Caves' ceiling plane painted over it
*Closed 2026-11-05: 8579cf9, masks for ceilings (28 tiles in room 26).*

- Reported on the Saturn, 2026-11-05, on the plane trial: room 26's ceiling cut into by the faces of a recess above it (y 3840, over the plane's 4352).
- VDP1 is always in front of VDP2, so faces beyond a plane paint over it. Floors had masks for their dips (the plane's tiles kept as colour 0 polygons, drawn where the dip's faces were); ceilings have them now, and the ring of masks widens with the recess's depth (the tiles that hid it here were 2 sectors away).

### 302. Vine curtains and other statics drop out for a frame
*Closed 2026-11-05: acb5ecb. The user's recording replays clean in Mednafen; no Saturn run of its own.*

- Reported in play on the Saturn, 2026-11-05: the Caves' vine rooms, a curtain gone for a frame now and then (the user's video, frames 395-396 the first). Recorded in Mednafen by the user and reproduced from the recording.
- Pipelining (33102ae): the slave fills its waits with the next frame's update, which moves the camera, while the master places the rooms' static meshes from the camera as it makes the draw list. A frame could take some from one camera and some from the next. The slave's spare work now waits until the draw list is made.

### 301. The black test hid bright faces at the fog's floor
*Closed 2026-11-05: 153b7d9. The faces' half of the black test removed; the rooms' half kept only for rooms whose every texture is black there. Saturn, 4 spots: 29.9 fps before and after.*

- Reported in play, 2026-11-05: Caves, room 21 (Lara 12715, 3840, 56617, heading 4be9). Floor quads where the snow meets the dark lose their corners: a jagged edge, where retail and the Oct 30 build (dad9b03) show dim snow and rock. Menu row Black set to Off made it go.
- The black test (258) took shade 31, the fog's floor, for black. On the Saturn shade 31 takes 16 off each channel (of 31): a snow texel of 28 comes out 12, dim but plain to see. Retail and the PlayStation show bright texels to the far cut. 258's model counted "lit pixels lost 0" on the same wrong premise.
- Faces too dark to see were already drawn as plain black polygons (c987059), going by each texture's brightest colour. That covers the dark faces the black test left out, and still hides what's behind them.
- The rooms' half drops a room wholly past its fog distance. It now keeps any room with a face whose texture shows at the floor, in any frame of its animation. At all 8 Mednafen spots it then measured the same as off, so it may go too (the user plans lighting changes, which move what counts as dark).
- It also took most of the Caves pit leak (room 14, the plane test): the long green strip was the ceiling plane showing where the black test left faces out. A small square of it is left.

| Spot | Mednafen VDP1 ms | Saturn rooms ms (second CPU) | Saturn fps |
|---|---|---|---|
| Caves room 21 (the report) | 21.25 -> 22.53 | 10.7 -> 12.8 | 29.9 -> 29.9 |
| Caves bridge ledge | 30.98 -> 32.25 | 15.0 -> 15.6 | 29.9 -> 29.9 |
| Cistern room 99 | 20.54 -> 22.86 | 15.9 -> 16.2 | 29.9 -> 29.9 |
| Cistern room 90 | 17.66 -> 19.43 | 10.1 -> 10.6 | 29.9 -> 29.9 |
| Cistern room 103 | 9.71 -> 9.71 | | |
| Lost Valley room 30 | 22.99 -> 23.18 | | |
| Lost Valley sky | 16.42 -> 17.15 | | |
| Vilcabamba | 26.28 -> 26.28 | | |

Mednafen: hwtest discs held at their start, medians of 300 frames from frame 3000. Saturn: hwtable rows, build/night/black_before_table.txt and black_after_table.txt (main checkout; first written in ../trs_dev).

### 300. A block under a ceiling open to the room above can't be climbed
*Closed 2026-11-05: 83d938b, one `alterFloor` that does what retail's AlterFloorHeight (`060249a0`) does. Mednafen, played from `tools/hwtest.sh khamoon-block` and `khamoon-stack`: three pulls, the push, the block, the pillar, along the crevice and out into room 5. Before the fix she stood at the block and nothing happened. Saturn not run: no timing or video in it.*

- Reported in play on the Saturn, 2026-11-05: City of Khamoon, room 3, the second block pushed beside the tall pillar (Lara 25700, 2304, 17767). The way Stella's walkthrough solves the level: the block is the only way up out of that room, so the level couldn't be finished.
- The block's top meets room 3's ceiling at y 1280, and that ceiling is only the opening into room 2. Ours compared the new floor with the sector's own ceiling, took them as met and made the sector solid. Retail reads the ceiling a block above the new floor, through the rooms above, so the floor stays and Lara stands on it.
- Any block in any level could hit it, wherever it stopped under such a ceiling. The Cistern's item 69 (room 60) started that way, solid; it now has 1536 of head room. It's the only block whose start changes.
- Thor's hammer and the moving blocks shared the same shortcut in a second copy, and now share the fix.

### 294. Caves, room 24: a gap in the level shows the old frame
*Closed 2026-11-05: GAPS in tools/pack_level.py, a triangle added to the level: x 44032 to 44800 at z 66560, y 1792 to 2304, texture 92 as the wall it carries on from. The same view drawn over magenta: 53 pixels -> 0.*

*Kind: look - Size: 53 pixels at the user's view - Fix: to be chosen*

- Reported in play on the Saturn, 2026-11-05: Lara 43909, 7168, 76056, heading c3fb; camera 44317, 6643, 77515, pitch 085b, heading 8860. `AT_LEVEL=LEVEL1 AT_ID=LVL_TR1_1 AT_START=24@43909:7168:76056 AT_YAW=0x8860 tools/hwtest.sh at` gives nearly the same view, and the list drawn offline over magenta (scratchpad hole_scan) shows 53 px at x 125-136, y 19-26. The tiny-window rule isn't it: the same with it off.
- No face of any room in the level covers that point from that view, so the level has a gap there. Retail clears the frame and shows black; the Caves don't clear, so the old frame shows.
- The same kind of gap as 267. The choices there apply: the vblank erase for the level (by 271's rule it wouldn't pay at the bridge, where VDP1 is close to the line and the fills small), or a hand-placed quad behind the gap.

### 289. A frame settled a field late stays a field late
*Closed 2026-11-05: 465410f, c5330da. Saturn: valley ledge VDP1 wait 4.2 -> 0 ms, bridge ledge 8.1 -> 0 ms, both still 29.9 fps.*

*Kind: speed - Size: 3.5 to 8 ms of the master's frame where VDP1 has time to spare - Fix: small*

- Lists can settle out of step with the ticks, or with one more queued, and stay so, the master waiting on VDP1 at each frame's start while VDP1 idles after each list. After 8 such frames, with VDP1 under 30.5 ms and a frame ending within 3 ms of the next, at most once in 60 frames, the ticks start a vertical blank later.
- 465410f toggled a phase, so every other slip came a field early and put the queue back: at light scenes a swing with a 50 ms frame about every 4 seconds (St Francis' Folly room 62, Tihocan room 102, 29.8 fps). Corrected in c5330da: always a delay, and a light scene loses nothing by waiting, so it stays put.

### 290. Meshes wholly past the far plane were drawn
*Closed 2026-11-05: d176b92. Saturn, Lost Valley room 32: 26.2 -> 29.9 fps, 6 ms to spare. Mednafen: 144 meshes -> 96, master 26.64 -> 16.64 ms, same 547 commands, same picture. City of Khamoon room 15: 51 -> 48 meshes, 50 fills gone, same picture.*

*Kind: speed - Size: up to 10 ms of the master's frame in open levels - Fix: small*

- The sphere test had no far test: posed, rotated on the DSP, projected the slow way with divides, faces walked, for a transparent fill or nothing.

### 291. Room vertices past the far plane took two divides each
*Closed 2026-11-05: 2358a37. A table, 576 bytes: 144 -> about 45 cycles a vertex. Mednafen, room projection, Lost Valley room 32: 16.12 -> 12.76 ms.*

*Kind: speed - Size: 800 such vertices a list in open levels - Fix: small*

- Only fills want where they land, and a vertex lands alike for every face sharing it.

### 285. Lost Valley: room 56, high over the valley, the CPUs over on the Saturn (reported in play)
*Closed 2026-11-05: Saturn 29.9 fps, master 25.7 ms of work, VDP1 wait 4.2 -> 0 ms. Room projection cbf3339, the frame's split 443915d, the tick's slip 465410f, meshes past the far plane d176b92.*

*Kind: speed · Size: 27 fps, master 37 ms, slave 34 ms · Fix: to be looked at*

- `tools/hwtest.sh valley-ledge`, Lara at 37787, 230, 20847, heading 3ffc, camera 37048, -933, 22086, pitch f74c, heading 6787. Saturn, floor on VDP2 (269): 18 rooms, 2,647 room vertices, 122 meshes with 1,514 vertices, 446 commands; VDP1 21.7 ms, master 37.0 ms, slave 34.4 ms, 26.7 fps over 5 seconds, 24 of 134 lists late.
- VDP1 has plenty of room here and both CPUs are over. The user expects what's left of the VDP2 work to reach it.

### 282. The room walk does half its corner sums twice
*Closed 2026-11-05: f5c51e2, by another road. Facing tested in the room's loop, rectangles' corners by sums, one DMULS.L a coordinate: Mednafen, flooded hall, 115K -> 72K cycles of walk a list; Saturn, room 103 looking up, 7.4 -> 5.2 ms. Exact in the lab. The frame cache below isn't built: about -0.4 ms in Mednafen for 6.4 KB of RAM, a choice if the walk comes back.*

*Kind: speed - Size: Saturn walk 7.4 ms at room 103 looking up; estimated -0.8 ms mean, -1.9 ms worst, heavy Cistern views - Fix: to be built*

- tools/occmodel `walkstat`, heavy views (2000+ room vertices), portals checked / facing the camera / different ones of those:
  Cistern 235 / 108 / 57, worst 395 / 187 / 69; Lost Valley 112 / 54 / 35, worst 216 / 98 / 50; level 5 135 / 71 / 45; 8A 69 / 39 / 32.
- A room is walked again when its window grows, and every portal of it is rotated and projected again though nothing about it has
  changed in the frame. Keeping each portal's projected bounds for the frame leaves only the clip against the window to redo.

### 274. 16 KB at the bottom of gVertices that nothing seems to use
*Closed 2026-11-05: 443915d. Nothing used them, as read; `MAX_VERTICES` 3,328, `ROOMS_VERTICES_BOTTOM` 0 in the game. What it freed went to the rooms' faces.*

*Kind: memory · Size: 16 KB of high work RAM · Fix: small, to confirm first*

- `saturn/render.cpp:417`: 5,376 entries of 8 bytes. The walk places rooms from entry 2,048 up
  (`renderer/rooms.s:958`, `MASTER_VERTICES`), and the game's meshes go to `gMeshOut`
  (`renderer/vertices.cpp:152`). The bottom 2,048 look left over from when the meshes shared the buffer.
- From reading the code, not from a run. A Mednafen write watch over those 16 KB through a level settles it.
- What it frees goes to the rooms' faces (244).

### 253. Water's flecks are left out near the camera, where retail draws them
*Closed 2026-11-05: water's sparkle replaced by shimmers, `renderer/shimmers.s`. The user: "very close to the concept art". Saturn, flooded hall from Lara's start, percent of a frame, VDP1 / slave / master / fps: no water 62 / 91 / 106 / 28-29; the water's polygons 79 / 102 / 120 / 25-26; shimmers (one lit per 150 px, about 330 drawn) 66 / 101 / 118 / 25.*

- The sparkle's flat sector quads and the vertices only they used are out of the rooms (`pack_level.py take_water`), 838 quads and 615 vertices in the Cistern. Each sheet of water keeps its sectors sorted by the frame in 8 they start on.
- A shimmer is a piece clipped from the level's own water texture (`water_art`: dashes and chunks, one size), or a short line far off, at a place in its sector that holds for its 8 frames, each with its own start, dimmer and half-toned coming and going.
- It's worked out once, as it's born, and kept in 6 bytes; only its place on the frame is new each frame. Assembly redoing everything every frame took 8.0 ms in Mednafen at the hall and 113% on the Saturn's slave; kept, 3.7 ms. Tried and dropped: starting from the frame's cells, which looked stuck to the screen.
- What's left in the code from the old way: the sparse paths and the water textures in TEX, unread now.

### 253 (as it stood). Water's flecks are left out near the camera, where retail draws them
*Kind: look · Decision: keep it? · Built 0c367e4*

- Textures 80% or more empty over 64 lines or crossing the near plane. Saves a
  face of up to 14.7 ms (Cistern look) and more at the tunnel. Tile by tile, near
  flecks go as the camera comes within about 1400 units. A fade before the limit
  (gouraud) could hide the edge, untried. Not yet judged on the Saturn.
- 2026-11-04: the user wants them back near the camera. Why they cost so: VDP1 walks every pixel of a face whether its texel is empty or not, so a sparkle tile costs what a solid one does, and cost follows the water's area on screen, not the tiles' count. Flooded, room 99 looking over the water (`cistern-flood-down`, Z + UP 14 frames, Mednafen, `tools/stepwise.py` capture flood-down2): list 36.33 ms, without sparkles 26.83; 169 faces walk 65,630 px to write about 7,000.
- Offline with Mednafen's VDP1 code, list ms there: end codes after each row's last fleck 34.88; half the faces a frame 31.39; every run of a texture's rows a flat polygon 45.36 (+7,897 commands); the 24 longest a tile 29.18 (+801); the 12 longest 28.10 (+351); thin lines, 24 a tile 28.50 (+801), one a 128 px of face 27.42 (+167). The textures are one bit, a single colour. Far cut, test branch `water`, in the hall from Lara's start: today 24.8; near on 27.6, cut at 12 26.75, 10 25.87, 8 25.04, 6 23.68, 4 21.75.

### 288. Boxes under the flooded Cistern's statues pop between textured and flat
*Closed 2026-11-04: 6368808. Mednafen at the reported view, flat room faces 7-9 a frame to 0, VDP1 33.70 to 33.87 ms.*

*Kind: look · Size: a handful of faces in rooms full of textures · Fix: small*

- The user's report, 2026-11-04, on the shimmers build, reproduced on main's code with the water texture: not shimmers, and the rats and going in and out of the room aren't needed.
- `tools/hwtest.sh cistern-flood-statues`. At the view the half-size pool holds 64 of 64, all drawn that frame, while the full-res pool holds 30-35 of 128. A texture with no smaller mip than half size then had nowhere to go but its mean colour, and which textures lost out changed with the view.
- Now such a face takes its full-res copy while that pool has room in the frame, and goes flat only after that. Same order in C and in `facesroom.s`.

### 269. Flat floors and ceilings on a VDP2 plane
*Closed 2026-11-04: branch vdp2-planes, docs/vdp2-production.md. The Cistern (floor, ceiling) and Lost Valley (floor) are on it. Saturn, room 103 about 22 degrees up: VDP1 20.5, master 27.4, slave 24.7 ms, 30.0 fps.*

*Kind: speed, look · Size: see below · Fix: large, only if it pays*

- The user's idea (2026-11-03): one big flat floor, Lost Valley's or the Cistern's, drawn by a VDP2 rotation
  plane under VDP1's frame, with correct perspective and no VDP1 warp.
- What the biggest plane holds (`occmodel one` with OCC_PLANES, priced at each view's VDP1 time a pixel;
  Mednafen): among the plants 134 faces, 33,435 px, about 8.0 of 42.7 ms; Cistern room 103 floor 107 faces,
  26,011 px, about 5.3 of 35.5 ms, its ceiling at -7168 95 faces, about 1.5 ms. At about 570 cycles a kept
  face that is also about 2.7 and 4.0 ms of slave work. Floors elsewhere at other heights stay on VDP1.
- **What it lacks that VDP1 floors have:** each vertex's light and the moving caustics, so light is baked or
  per line; a floor hides what VDP1 drew behind it, and a plane under the frame can't, so rooms below the
  floor would show until those pixels are written colour 0, which gives back part of the saving; VDP2
  VRAM and cycles for the plane's cells, map and coefficients.
- **Now:** proven on the Saturn in the lab, 2026-11-04, and on its way into the game: the design is
  `docs/vdp2-production.md`, the lab's notes `docs/vdp2-lab.md`, branch `vdp2-lab`; the build on branch `vdp2-planes`.
- **First test on the Saturn, not in Mednafen:** no display read from VDP2 bank B has ever worked on this
  Saturn (mednafen-vdp2 notes), and new layouts have looked right in Mednafen and broken on the console.

### 205. Room light falloff is doubled, and in 11 rooms the square overflows
*Severity: visible · Confidence: confirmed (data plus arithmetic) · Fix: small
· Audit: GFX-1*

- **Retail:** Output_CalculateLight (`060388ec`; TR1X `output.c`) computes
  falloff² >> 12 and dist² >> 12, then intensity·F/(d + F).
  - It uses the raw falloff from offset +0x10 of each 0x14-byte light record
    (asm `0x06038980`).
  - The LIGHTSIZ chunk is read in bulk at `0x06039152` and never scaled.
  - The Saturn's raw falloff values are identical to the PS1's (checked in
    LEVEL1 and LEVEL2).
- **Ours:** `tools/trsat.py:236` stores `radius = radius * 2`, copied from
  OpenLara's SAT reader. `tools/pack_level.py:499` then packs it, and
  `openlara/draw.h:84`, `89` use it (`att = X_SQR(radius) >> 12` on an int32).
- **Effect:**
  - Everywhere, lights reach about twice as far, so Lara and enemies look
    brighter and more strongly side-lit than on retail.
  - Where the raw falloff is above about 23170, the int32 square overflows and
    goes negative. The rooms are:
    - LEVEL2: 71, 82
    - LEVEL3A: 1, 47, 86
    - LEVEL3B: 1
    - LEVEL5: 42
    - LEVEL7A: 6, 32
    - LEVEL7B: 28
    - LEVEL10A: 37
  - In the rooms with radius 65280, the light term grows without bound as Lara
    nears about 5.8k units from the light, then turns negative beyond that. Her
    shading blows out, then the light drops out.
  - In the rooms with 46848, the falloff is inverted: farther from the light
    reads brighter.
- **Fix:** drop the ×2, and pack radius >> 7 (with << 7 in the engine) so the
  square stays under 2³¹.

Issues 8 to 15, 23 and 26 below: closed by retail's camera, the default since 2026-11-02 (`openlara/camera.h`
updateRetail, within 2 units of retail in Mednafen at rest and looking; combat, fixed cameras and walls
in motion not compared).

### 8. The field of view is 69° where retail's is 80° (reported in play)
*Severity: visible · Confidence: confirmed · Fix: small to medium (but see the
decision) · Audit: CAM-1, MATH-1, GFX near plane*

- **Retail:**
  - phd_InitWindow (`0603cf1c`, called from `060373fc`) sets 352×224, near 80,
    far 20480, FOV 80°.
  - AlterFOV (`06039b34`) sets `phd_persp` (`DAT_06063c70`) to
    176·cos 40° / sin 40° ≈ 209.75.
  - The vertex transforms (`0604127c` meshes, `06041a80` rooms) compute
    `zp = zv/persp`, then `xs = xv/zp + 176`.
  - LaraNormal and the inventory re-apply FOV 80; cutscenes change it per
    frame (issue 19).
- **Ours:** `sx = (x · divTable[z >> 4]) >> 12`, i.e. 256·x/z, a fixed 256 px
  focal length. Sites:
  - `openlara/common.h:2276-2286` (PERSPECTIVE)
  - `saturn/render.cpp:319-323`, and `2431` (sprites)
  - `saturn/render.h:166-175`
  - `saturn/xform.s:167-185`, `saturn/meshxform.s:167-185`
  - `saturn/project.dsp`

  `matrixSetView` (`common.cpp:1460`) applies no scale. The near plane is
  `VIEW_MIN_F` 64 (`common.h:502`), against retail's 80.
- **Effect:** always.
  - The view is 69.0° × 47.3°, against retail's 80.2° × 56.4°.
  - Everything is drawn 22.5% larger, so the camera feels zoomed in and closer.
  - The inventory ring is affected too (issue 173).
- **Fix:**
  - A projection-only reciprocal table, 53504/i (65536·209.75/256), or scale
    view-matrix rows 0 and 1 by 209.75/256.
  - Keep `divTable` at 65536/i, because `GET_FRAME_T`, `moveTo` and `matrixLerp`
    use it.
  - Make the focal length a variable, for cutscene FOV (19).
  - Near plane 80.
- **Decision:** 80° puts about 1.5× as much of the world in the frame, so more
  rooms, faces and vertices. That has a CPU cost. All perf comparisons with the
  original so far measured our narrower view.

### 9. The chase camera catches up 1/8 per tick; retail's catches up 1/12
*Closed 2026-12-14: kept ours (the user's call): it catches up 1/12 (camera.h CHASE_SPEED), as retail Saturn, TR1X 2.0 (the PC's) and TRX's TR1 camera; the PS1's 10 is TRX's TR2 camera's.*
*PS1 gap (2026-12-05): the PS1 passes 10 to MoveCamera here (`8001a894`), the Saturn and TRX 12: a PS1 retune, not a Saturn bug.*
*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-2*

- **Retail:** ChaseCamera (`0600ca08`) passes CHASE_SPEED 12 to MoveCamera
  (`0600c054`). That moves (target - pos) / speed with C division (the
  hardware-divide helper `060457f6`).
- **Ours:**
  - `openlara/camera.h:387` does `move(best, lastFixed ? speed : 8)`.
  - `camera.h:283-288` then uses `>> 3`, which rounds toward minus infinity, so
    negative errors never settle to zero.
- **Effect:** always. Ours is about 50% stiffer: it trails less, and swings
  wider when Lara turns, runs or falls.
- **Fix:** speed 12, and `/ speed`.

### 10. The chase camera looks 10° down by default
*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-3*

- **Retail:**
  - The target elevation is reset to 0 at the end of every CalculateCamera
    (`DAT_06074db4 = 0`).
  - ChaseCamera adds only Lara's x_rot.
  - Only specific states set an elevation: hang -60°, slide -45°, surface
    -22°, and so on.
- **Ours:** `openlara/camera.h:378-380` sets `CAM_ANGLE_FOLLOW` (-10°,
  `camera.h:12`) whenever the target pitch is 0. This also applies underwater.
- **Effect:** always. Our camera sits about 267 units higher (a quarter block)
  and looks down. Retail's is level with Lara's chest height.
- **Fix:** delete the default.

### 11. Walls are handled by OpenLara's own scheme, not TR1's box-based slide
*Severity: visible · Confidence: confirmed (mechanism) · Fix: medium · Audit:
CAM-4, CAM-18*

- **Retail, chase and combat cameras:**
  - SmartShift (`0600c50c`) runs LOS (`06010ca8`), then works on the
    pathfinding boxes of the target and the camera.
  - It extends into neighbour boxes where the next block isn't a BadPosition
    (`0600c4a4`), and insets by 256.
  - ShiftCamera (`0600c394`) slides the camera along the box edge while keeping
    distance² = target_square.
- **Retail, look camera:** ClipCamera (`0600c2e8`).
- **Retail, fixed cameras:** LOS first, then ShiftClamp(256) (`0600cb20`) only
  if LOS fails (FixedCamera `0600d090`).
- **Ours:**
  - `getBestLocation` (`openlara/camera.h:232-273`) traces to the ideal spot.
  - If the trace is blocked within 768 (measured with `fastLength`), it tries
    the four world-axis directions (0/90/180/270°, not relative to Lara). It
    takes whichever is nearest the current view.
  - `clip()` (`camera.h:209-230`) then pushes 255 off walls on each axis per
    sector, and clamps y 255 from floor and ceiling.
  - `clip()` also runs on every fixed camera (`camera.h:277`). That moves 2
    retail cameras within 255 of a wall: one in Palace Midas, one in Natla's
    Mines.
- **Effect:** in corridors, and with Lara's back to a wall. Retail slides around
  Lara along the wall at full distance. Ours comes in close or jumps to a
  world-aligned side.
- **Fix:**
  - Port SmartShift, ShiftCamera, ClipCamera, BadPosition and ShiftClamp; our
    levels have the boxes.
  - CombatCamera uses a stale target_square: kept, as TRX does (decided 2026-11-18; `camera.h` combatRetail no longer sets it).
  - The LOS details are issue 27.

### 12. The look camera is at half distance and has no pivot shift
*Severity: visible · Confidence: confirmed · Fix: medium · Audit: CAM-5*

- **Retail:** LookCamera (`0600ce74`; TR1X `camera.c`).
  - Distance 1536 (0x600).
  - The pivot moves along Lara's facing by -512·sin(elevation).
  - The target is ShiftClamped 306 (0x132) from walls, floor and ceiling.
  - The target's x/z glides at 1/speed (4).
  - ClipCamera handles walls.
- **Ours:** `openlara/camera.h:421-432` sets
  `targetDist = lookAtItem ? 1536 : CAM_DIST_LOOK` (768, `camera.h:9`). There is
  no pivot shift, no ShiftClamp and no target glide.
- **Effect:** every time Look is held while standing or treading water. Ours is
  twice as close. When looking up or down, retail swings to show the area ahead
  of Lara; ours orbits Lara herself.
- **Fix:** port LookCamera.

### 13. The combat camera is too close and pitched 10° down
*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-7*

- **Retail:** CombatCamera (`0600cd34`) uses COMBAT_DISTANCE 2560 (0xA00). Its
  elevation is x_rot plus either the target angles or head + torso, with no
  extra offset.
- **Ours:** `openlara/camera.h:394` adds `CAM_ANGLE_COMBAT` (-10°), and
  `camera.h:414` sets the distance to 2048.
- **Effect:** whenever guns are drawn.
- **Fix:** 2560 and no offset.

### 14. Fixed cameras ignore the trigger's glide speed and always cut
*Severity: visible · Confidence: confirmed · Fix: small · Audit: CAM-8*

- **Retail:**
  - FixedCamera calls MoveCamera(ideal, camera.speed).
  - TestTriggers (`06010350`) decodes the speed as (field << 3) + 1.
  - A camera with a target item is forced to speed 1 on its first frame.
- **Ours:** `openlara/camera.h:443` always calls `move(best, 1)`.
- **Effect:** in retail's data, 19 of the 101 triggered cameras glide (speeds
  17, 33, 65 and 153, none with a target):
  - Gym, Caves, Vilcabamba
  - Lost Valley ×3, Qualopec ×6
  - Colosseum, Cistern, Tihocan ×2, Sanctuary ×2, Natla's Mines

  We cut instantly at all of them.
- **Fix:** `move(best, speed)`.

### 15. Look or combat after a targeted fixed camera aims at world y = 0
*Severity: visible (glitch) · Confidence: confirmed · Fix: small · Audit:
CAM-9*

- **Retail:** CalculateCamera's look/combat branch sets target.y = y - 256
  (`DAT_06074d84 = iVar9 - 0x100`) and speed 1.
- **Ours:** `openlara/camera.h:532-534` sets `target.pos.y = 0; speed = 1;`.
  Upstream OpenLara has the same bug.
- **Effect:** drawing guns or pressing Look while a camera with a target item is
  showing. The camera aims at y = 0 for a frame, then recovers at 1/4 per tick.
- **Fix:** one line.

### 23. FOLLOW_CENTRE also adds the bounding box's X centre
*Severity: subtle · Confidence: confirmed · Fix: small · Audit: CAM-17*

- **Retail:** adds only the box's Z centre, rotated by yaw (bounds +8/+10).
- **Ours:** `openlara/camera.h:542-552` rotates both X and Z.
- **Effect:** push/pull, climbing out of water, and special kill animations.

### 26. Camera smoothing rounds with shifts instead of dividing
*Severity: subtle · Confidence: confirmed · Fix: small · Audit: CAM-21*

- **Retail:** target.y smoothing in chase divides by 4; MoveCamera divides by
  speed.
- **Ours:** `openlara/camera.h:560` uses `>> 2`, and `camera.h:285` uses `>> 3`.
- **Effect:** residual offsets of a few units that never settle.

### 259. A hall of mirrors where the rooms want more vertices than there are
*Kind: visible · Fixed: smallest windows give way, filled · Found by the user, 2026-11-02*

- Room 91, 40465 -5632 65637, 0x73D4 (`tools/hwtest.sh cistern-mirror`), and 40340 -5632 65637,
  0x6EEC: 38 rooms listed want 3408 vertices of 3328. The first listed made way (issue 254's
  fix): there, room 105, 6,289 pixels of the picture, its window unfilled, so it showed old
  frames.
- Now the rooms showing least make way (`renderer/rooms.cpp` roomsMakeWay), their windows filled and
  what stands in them dropped: there, a room of 133 vertices seen through 3 pixels. Holes in
  Mednafen, lists drawn offline over magenta: 6,289 to 5 or fewer.

### 267. Open skies and gaps in the rock show the last frame: Lost Valley's hall of mirrors
*Closed 2026-11-04: bba39c3*

- Reported on the Saturn, 2026-11-03: room 56 looking up (`tools/hwtest.sh valley-sky`), and a smaller
  one at room 27 (`valley-cave`). Retail clears its frame, so what no face covers is black there. We
  had no clear (fd12447), which is fine in closed rooms.
- Pixels no command writes, Mednafen, `tools/stepwise.py`: looking up 33,887 (43% of the frame), among the
  plants 3,100, walking in 2,013, T-rex 1,846, the cave 265 in one triangle.
- Bake-off, branch `clear-bakeoff` (`../trs_clear`). Saturn, room 51 (41347 3584 32913 8892), list ms, all
  20 fps: no clear 37.46, quads and a fill 38.37, quads with the black fills in one box 35.67, a polygon over
  the frame 37.40, vblank erase 34.60, manual erase 34.01 (flickers). The black fills are 3.45 ms there, the strip 0.59,
  a whole frame 3.39. Ceiling quads (`tools/level_view.py`) were never reviewed: they lost.
- A first fill round each open room's box (23559a1) was reverted the same day: close to a whole clear looking up.
- What the erase gives up: a list must end 2.47 ms sooner to be erased. Ending in that gap, it still changes on
  time and the next list pays 2.80 ms for a whole-frame polygon. Cost and gain elsewhere: issue 271.
- Asked at vblank-in, the erase smeared on the Saturn with lists ending just before it, and not in Mednafen:
  the upload that starts as a list ends is suspected of holding the write to VDP1 past the sweep's start, the
  bench having asked first and started its DMA after. Asked as the list ends, the user saw no smearing:
  103 erased, 5 late, 0 too late in 5 seconds.
- The final build on the Saturn (a0f11be, from the valley mouth), 2026-11-03: the user looked it over, it looks good.

### 260. The game crashed when Pierre ran off
*Kind: crash · Fixed · Found by the user, 2026-11-02*

- Slave address error in `Enemy::updateLocation` (vector 9). Pierre gave back his creature data in
  `updateState`, then the same update went on to read it. Every time he left out of the camera's
  sight. Reproduced with `tools/hwtest.sh cistern-pierre`.
- Now as retail: he leaves after he's animated.

### 91. Pierre: no one-at-a-time rule, and he survives water
*PS1 gap (2026-12-05): neither console checks water for Pierre (PS1 `80040210` as Saturn `06028ef0`); the water rule is only TRX's. The one-at-a-time half stands.*
*Severity: gameplay · Confidence: confirmed · Fix: small · Audit: AI-19*

- **Retail:** PierreControl (`06028ef0`) tracks g_PierreItemNum
  (`DAT_06078c80`).
  - When a second Pierre activates, one is removed: the non-one-shot one, or the
    old one if the new one is one-shot.
  - A Pierre in water is removed.
- **Ours:** `openlara/enemy.h:2421-2480` has neither rule.
- **Effect:** two Pierres can be active together in the Folly, Colosseum,
  Cistern and Tihocan.

### 254. A big view lost the camera's own room: floors and pillars gone
*Closed 2026-11-02: e73d0d6*

- Found in play on the Saturn (2026-11-02): at about 2800 room vertices on the bench,
  the pillar beside Lara, then the floor under her, then the whole platform she
  stood on went, for as long as the view lasted. Meshes stayed: a plant in its urn
  floating on nothing.
- The jobs placed 3072 room vertices (each room's rounded up to 16) and a room past
  that had no job. The walk lists the camera's room last, so it went first.
  Reproduced at `tools/hwtest.sh cistern-pillar` looking up: 34 rooms wanting 3088,
  room 106, the camera's, out for that list.
- Now 3328, with 128 more kept for the corners of quads the near plane splits (7.7
  KB of high work RAM, taken from what the rooms' faces get). Past that the first
  listed, the deepest, make way, and the camera's room can't go. Forced with the top
  poked to 2800 of the same view: the 4 deepest rooms of 34 leave, 4161 pixels
  undrawn in the distance, the game carries on. Lab exact on ledge and pool.
- Drunk walk over the Cistern, 1176 lists: 2928 at most. Not seen past 3088 yet.

### 229. Vertices near the camera jitter from the divide table
*Closed 2026-11-02: 3a2242a, for rooms' vertices nearer than 2048; the rest and meshes keep the table*

- The projection uses `divTable[z >> 4]` (65536 / i in 16 bits), from
  OpenLara's GBA build. The error grows near the camera: about 5 px at z 512,
  176 px off centre. Retail divided each vertex with the SH-2's divider.
- The lab's stages reproduce the game's arithmetic exactly. An exact divide
  changes the output, so the checks would compare against a new reference.

### 247. The Cistern's water room 108 holds 20 fps on VDP1
*Closed 2026-11-02: b5d651b. Saturn, this spot: 30 fps (the user, in play)*

- Found in play on the Saturn (2026-11-01, Cistern test disc with the
  pipelining probe, 90ceaff): LEVEL7A room 108 at 44105 -256 62852, yaw
  0x91E7, looking across the green water. Scene page: rooms 19, room
  vertices 1939, mesh vertices 1210, commands 950, meshes 101.
- VDP1 needs about 31.7 ms for the list, past the 30.9 ms from a frame's
  display start to the second field's change (issue 241), so every list
  waits a third field.
- Which commands cost VDP1 the time (Mednafen, which reads 39.7 ms there): no
  one face, the dearest 1.4 ms; room faces 92% of the list, 3.2 screens of
  pixels.
- The list now fits in two fields if the Saturn's 31.7 ms holds, as lists may
  end inside the vertical blank (issue 241, b5d651b). `tools/hwtest.sh
  cistern-water` is this spot.

### 241. VDP1 idles between lists: the change waits for a vblank, then the upload
*Closed 2026-11-02: b5d651b*

- `stageRun` (lab.cpp): once VDP1 has drawn a list the master waits for the
  vblank-in, asks for the frame buffers' change, waits for the display to
  start (a plot late in the vertical blank locks VDP1 up), uploads the next
  list (0.84 ms, 43 KB at the ledge) and only then plots it. For 30 fps a
  list has to be drawn by the second field's vblank-in: about 30.9 ms after
  the display starts, less the upload.
- **Measured on the Saturn (2026-11-02, `make vdp1bench`):** the change comes
  on line 0, and the request is taken up to the vertical blank's last line,
  with lists ending as late as line 261 and the next plot right after: 0 hung.
- **Done (b5d651b):** a list ending inside the vertical blank asks for the
  change itself (`system.cpp spriteEndHandler`), so the limit is about 33.3 ms,
  not 30.9. Mednafen, Cistern diagonal, far plane moved to size the list, fps
  before -> after: VDP1 31.7 ms 19.98 -> 29.82, 32.6 ms 19.98 -> 28.96, 33.3 ms
  19.98 -> 22.39. Past the upload's slack a late plot carries over to the next
  frame, which gives 2- and 3-field frames mixed.
- **Not worth it, costed 2026-11-02:** two command areas in VDP1 VRAM, the next
  list uploaded while VDP1 draws the last, would keep the upload (0.84 ms) out of
  the limit. A second area of 1792 commands is 70 KB: by `detail.cpp`'s rules 14
  of 16 levels lose their mip pools and 6 can't hold the inventory's item
  textures. Capped at 1152 (20 KB) 10 levels still lose them; 1024 is under the
  1131 commands seen in a list. It would help 19 of 1200 Mednafen lists, and
  those already mix 2 and 3 fields near 29 fps.

### 250. Guns out with a creature about: Look can't tilt towards it, and her head and torso keep snapping back (reported in play)
*Closed 2026-11-01: 030af15*

- **Seen:** in Mednafen (2026-11-01, main 53dd062), on the Cistern's first pool's
  rim with the guns out: holding Look and forward she "can't look down" and her
  head glitches. `tools/hwtest.sh cistern-look` starts there: LEVEL7A room 108 at
  43468 -256 62565, yaw 0x905F, with the pool's two crocodiles awake. Draw with
  C, then hold Z and up.
- **Measured at that spot, Look and up held for 90 game ticks:**

  | | Head and torso pitch |
  |---|---|
  | Crocodiles asleep | smooth to -42° and stays |
  | Crocodiles awake | reaches -10° to -14°, snaps to 0°, about every 7 ticks |
  | Crocodiles awake, test build (below) | smooth to -42° and stays |

  Look and back, away from the crocodile, reaches +22° smoothly in all three. The
  user's crocodiles being alive at the report is my reconstruction: their later
  save has both dead.
- **Ours:**
  1. `weaponFindTargets` (`openlara/lara.h:3786`) measures a creature against
     Lara's body plus torso. The crocodile on the pool's floor is about 70° below
     her and the pistols' limit is 60°, so tilting the torso 10° takes it as the
     target.
  2. `weaponTrackTargets` measures from the body alone, so no arm aims.
  3. `updateLook` (`lara.h:2864`) stops at any target, aimed or not, and writes
     head = torso = half the arms' angle, which is 0°.
  4. With the torso back at 0° the crocodile is out of range, the target goes,
     and Look starts again from 0°.
- **Retail:** `LaraGetNewTarget` (`larafire.c:432`) measures against the torso
  too, but only a locked arm moves the head and torso: `PistolHandler`
  (`lara2gun.c:172`) and the rifle's handler (`lara1gun.c:134`) leave them alone
  otherwise.
- **Test:** `if (R.aim || L.aim)` in place of the target test in `updateLook` (a
  test build, not committed) gives the third row above.
- **Fix:** that line. Issues 30 and 31 are about where and how Look runs, and 56
  about the shotgun's torso.
- **Done:** `updateLook` no longer looks at targets. Head and torso move only
  for a locked arm, in `weaponUpdatePistols` and `weaponUpdateShotgun`, as
  PistolHandler and RifleHandler. At `tools/hwtest.sh cistern-look`, with the
  crocodiles awake, Look reaches -42° smoothly. Auto-aim, on the wolves in
  Mednafen: both wolves are found, locked and killed with Action held, with the
  pistols and with the shotgun, and no wolf in plain reach went untargeted but
  for the tick after readying and the tick after a kill.

### 69. Torso and head while aiming: one-frame lag and different formulas
*Closed 2026-11-01: 030af15*

- **Retail:**
  - PistolHandler (`0601f084`) sets the head and torso after AimWeapon, in the
    same frame.
  - With one arm locked it uses that arm's angle / 2. With none locked it leaves
    them alone, and LaraAboveWater's /8 decay applies.
  - UndrawPistols sets them to (R+L)/4. UndrawShotgun halves the torso every
    frame.
- **Ours:**
  - `updateLook` (`openlara/lara.h:2852-2918`) runs before updateWeapon
    (`lara.h:3940` against `3998`), so it uses last frame's arm angles.
  - It uses (R+L) >> 1 when one or no arm is locked.
  - It uses the generic /8 decay during holstering.
- **Done:** ported. Head and torso are set after the arms aim, in the same tick:
  arm / 2 with one locked, (R+L) / 4 with both, untouched with none. Holstering
  and readying set them as UndrawPistols, UndrawShotgun and ReadyPistols. On the
  wolves in Mednafen they matched the formula on all 161 locked ticks.

### 59. Pistol arms follow the torso when not aiming
*Closed 2026-11-01: 030af15*

- **Retail:** DrawLara (`06013438`), in every DRAW, UNDRAW and READY frame,
  draws the pistol arms with the item's matrix copied from two levels back, plus
  the arm rotation and the gun frame.
- **Ours:** `openlara/lara.h:3560` sets `useBasis` only for AIM with frame > 0,
  or for FIRE. The holster keeps whatever value was left.
- **Effect:** when running or jumping with guns drawn but not aiming, and during
  draw and holster, our arms bob with the torso's body animation by about 5°, or
  more while running. Retail's arms stay fixed to Lara's heading.
- **Fix:** always use the basis for pistol-type guns.
- **Done:** `updateWeapon` sets the basis for pistol-type guns in every DRAW,
  HOLSTER and READY frame, so the arms no longer tilt with the torso on Look.

### 56. Shotgun aiming twists the torso twice as far as retail
*Closed 2026-11-01: 030af15*

- **Retail:** RifleHandler (`0601e9a0`) sets torso = left_arm/2 and head 0, and
  only when the arm is locked.
- **Ours:** `openlara/lara.h:2879` sets `T = R.angle`, the full angle, whenever a
  target exists, locked or not.
- **Effect:** with a target 60° to the side, retail's upper body turns 30° and
  ours turns 60°.
- **Done:** torso = arm / 2 and head 0, only while locked (`weaponUpdateShotgun`).

### 70. Targeting origin and range
*Closed 2026-11-01: 030af15*

- **Retail:** LaraTargetInfo and LaraGetNewTarget use a fixed origin at y - 650
  (`-0x28A` in `0601f838` and `0601f9f4`). They measure range from that point,
  per axis first, then squared.
- **Ours:**
  - `openlara/lara.h:3714` and `3756` use the gun height (500 for the shotgun).
  - `lara.h:3770` measures range from Lara's feet, with no per-axis check, so
    the X_SQR sums overflow int32 beyond about 45 blocks and wrap.
- **Effect:** shotgun lock and line of sight differ slightly. In principle, very
  distant enemies could pass the range check.
- **Done:** targets are found and tracked from y - 650 for every gun (shots keep
  the gun's height), with range tested per axis, then squared, and the nearest
  heading chosen as retail does. Ours keeps one check retail doesn't have: the
  item's status must be active.

### 249. Cistern: an invisible wall at a corner of the first pool's rim (reported in play)
*Closed 2026-11-01: 2994412*

- **Seen:** on the Saturn (2026-11-01, main 33102ae): running around the rim of
  the pool and cutting the corner, Lara appears to run into an invisible wall.
  `tools/hwtest.sh cistern-rim` starts there: LEVEL7A room 111 at 39375 -256
  61648, yaw 0x1732; hold forward and she stops at about 39858 62363. Both
  frame orders do it (update on the master and on the slave), along the same
  path.
- **Ours:** at the hit her front probe (39936, 62543) gets WALL. Four rooms meet
  at that corner: 111, 110, 109 and 108. The probe's sector, world (39, 61), is
  open floor at -256 in room 108, but it is the corner sector of room 111, where
  it is a wall with no portal. `Room::getSector` (`openlara/room.h:193`) reads
  it as it stands.
- **Retail:** GetFloor (`0600fcc8`; TR1X `control_util.c:32`) never reads a
  room's corner sector: on the first or last row of z it clamps x to 1 ..
  xSectors - 2. Here that reads world (38, 61), whose portal leads to room 110,
  then room 108, so the floor is found.
- **Fix:** the same clamp in `Room::getSector`. This is the room-edge half of
  issue 137.
- **Done:** `Room::getSector` clamps as GetFloor. From `tools/hwtest.sh
  cistern-rim`, hold forward and she runs on through rooms 110 and 108 to the
  stone block at world (39, 62).

### 248. Cistern: the first pool's tunnel blocks Lara, who keeps splashing "out" while underwater (reported in play)
*Closed 2026-11-01: d3b5617*

- **Seen:** on the Saturn (2026-11-01, main 33102ae): swimming into the tunnel
  in the Cistern's first pool, Lara is stopped, and she keeps playing the
  splash of leaving the water though she is still underwater.
  `tools/hwtest.sh cistern-tunnel` starts there: LEVEL7A room 0, under water at
  43309 1183 53339, yaw 0x7A6A; hold B. The user's save state at that spot takes
  the same path.
- **Ours:** this is issue 34's wading. The tunnel's first sector, world (42, 51)
  in room 51, has its floor at 1280 and ceiling at 768, so `getWaterDepth`
  returns 512, and `c_checkWallUW` (`openlara/lara.h:1420`) switches at 512 or
  less. The loop, about 39 game ticks long:
  1. She enters the tunnel and goes to WADE with anim 192, at y 1080.
  2. Next tick that is under `LARA_WADE_MIN_DEPTH` from the tunnel's ceiling, so
     she goes to ABOVE.
  3. Collision puts her back in room 0, about 100 units back. Room 0's water
     level is 0, so she is deep: `updateWaterState` puts her UNDER, 100 lower, at
     pitch -45°, with `fxSplash`. That is the splash.
  4. Her yaw is 5° less each time round.
- **Retail:** TR1X's `LaraSwimCollision` (`laraswim.c:262`) has no depth check.
  Room 51 is flagged as water, so she would stay under.
- **Test:** with only that branch off (a test build, not committed) she swims
  from room 0 into room 51 and on to the wall at z 51501, UNDER all the way.
- **Not run:** builds before 33102ae. The branch has been there since the
  vendored OpenLara, 9c4257c, and it doesn't depend on which CPU runs the update.
- **Fix:** issue 34. Only this one branch has been tried off so far.
- **Done:** issue 34's fix. From `tools/hwtest.sh cistern-tunnel`, hold B and she
  swims into room 51 and on to the wall at z 51501, under water all the way.

### 34. TR2-style wading is live in TR1, with an animation from another model
*Closed 2026-11-01: d3b5617*

- **Retail:** TR1 has no wading state (LaraControl `06020144`). Shallow water
  rooms are swum through normally.
- **Ours:**
  - `c_checkWallUW` (`openlara/lara.h:1415-1431`) switches to WADE when the
    water is 512 deep or less, and calls `animSet(ANIM_SWIM_STAND = 192)`.
  - Lara's anims are 0–159 (model 1 starts at 160), so anim 192 belongs to
    another model.
  - `updateWaterState` (`lara.h:2934-3058`) has more WADE branches.
- **Where:** water 512 deep or less is in Tihocan rooms 80, 99, 103 and 105
  (depths 0, 256 and 512), in Atlantis room 21 (512), and in the Cistern's
  tunnel, room 51 (512; issue 248).
- **Effect:** swimming there flips Lara into WADE and out of the water, then
  loops back to underwater with a splash. Issue 248 measures it.
- **Fix:** remove every WADE path for TR1.
- **Done:** every WADE path is gone. `updateWaterState` follows LaraControl: the
  room's water flag alone decides, and leaving water also resets the gun status,
  head and torso. In Mednafen: a jump into the Cistern's pool, up to the surface
  and climbing out all work, and she swims through Tihocan's room 103. The
  remaining water states keep their numbers, as saved games hold them.

### 195. A zero-length sample plays several seconds of garbage
*Closed 2026-10-31: 53ae8fa*

- **Ours:** a zero-length sample sets LEA to 0xFFFF (`saturn/sound.cpp:173`), and
  plays about 6–12 s of garbage. Such samples exist in CUT2's 108–115, though
  they're unreachable today.
- **Fix:** guard against it.
- **Done:** `sndPlaySample` plays nothing for a zero-length sample.

### 176. Retail's sample alias table isn't reproduced, so doors and others play a click
*Closed 2026-10-31: 53ae8fa*

- **Retail:** `DAT_060631d8` redirects a sample to another sound's sample when
  both sounds are in the level. It is applied in S_SoundPlaySample (`0603c478`)
  before the rate and halving lookups.
  - The redirects are 14v0 → 14v1, 117 → 153, 170 → 70, 99 → 70, 136 → 70,
    172 → 82 and 64 → 63.
  - Each redirected source in the level data is a 16-byte placeholder: the bytes
    "SAMPLE  " plus an index and a size.
- **Live aliases in the data:**
  - 64 → 63 (door → block scrape): LEVEL2 through LEVEL10C. Doors (models 57–63)
    use SFX 64 in their animations.
  - 14v0 → v1 (bear snarl): LEVEL1 and 2.
  - 99 → 70: LEVEL4, 6 and 10C.
  - 117 → 153: LEVEL6.
  - 136 → 70: LEVEL10C.
- **Ours:** `tools/sfx.py:255` skips the placeholders but keeps their 16 bytes,
  so `sound.cpp` plays 8 loud 16-bit words: a click.
- **Effect:**
  - Every door open and close clicks instead of scraping.
  - Half of the bear snarls click.
  - Earthquake/explosion 99, the Torso landing (136) and the Midas raising block
    (117) click.
- **Fix:** in `sfx.py`, point the source's offset entry at the target sample, but
  only when both sounds exist in that level.
- **Done:** `sfx.py` gives each alias's placeholder a copy of the sample
  it plays (the offsets table can't share one).

### 175. About 56 sound effects play about 10.7 semitones too high and end early
*Closed 2026-10-31: 53ae8fa*

- **Retail:**
  - The sample loader (LoadSoundFX `06036ec0`) fills a per-sample table at
    `DAT_060a0e7c` (8 bytes each: bits, rate, halve, alias) from lists built into
    0MAIN.
  - S_SoundPlaySample (`0603c478`) picks a base pitch word from the words at
    `0x06063b10`:

    | Word | Octave / FNS | Rate | Used for |
    |---|---|---|---|
    | 0x1400 | -3 / 0 | 5512.5 Hz | the default |
    | 0x1050 | -4 / 0x50 | 2971.6 Hz | variant 0 of every sound in the rate list at `0x0606324a` |
    | 0x1800 | -2 / 0 | 11025 Hz | SFX 58, the bat (list at `0x06063246`) |

  - The rate list is 3, 11–16, 18, 60, 63, 65–76, 82, 83, 85–93, 100–102,
    104–107, 129, 130, 132, 133, 135, 144, 145, 148–150, 154, 163–166 and 168.
  - Only variant 0 gets the special rate; variants 1 and up stay at 5512.5.
- **Evidence:** in LEVEL1, LEVEL2, LEVEL5 and LEVEL10B, each rate-list sample's
  length divided by 2971.6 Hz matches its PS1 duration. For example, SFX 11 gives
  0.72 s against the PS1's 1.66 s cut, and SFX 66 gives 0.85 s against 1.02 s.
  At 5512.5 Hz they come out about half the PS1 length. Sounds not on the list
  (0, 4, 8) match at 5512.5.
- **Ours:**
  - `tools/sfx.py:4` assumes every Saturn sample is 5512.5 Hz.
  - Correlating against the PS1 samples at 2:1 can't match these, so they keep
    the Saturn data.
  - `saturn/sound.cpp:69` (`pitchOctFns`) then plays them at octave -3.
  - The bat (58) plays an octave below retail.
- **Effect:** chipmunked and short:
  - creatures: the bear, T-rex, raptor, lion, gorilla, crocodile, mummy,
    Atlanteans and the skater;
  - the block push/pull scrape (63), chain doors, rock falls, the pendulum;
  - lava, fire, the altar, and the underwater woosh (60).
- **Fix:** either carry a rate in the offsets table (`sound.h`), play at 2971.6
  or 11025 Hz, and compute `voice.end` from the real rate; or have `sfx.py` match
  these against the PS1 samples resampled by 11025/2971.6, so they become 8-bit
  11025 Hz PS1 samples like the rest.
- **Done:** the offsets table carries every sample's rate; `sfx.py` finds
  the slow samples (made at 2500 Hz: the original plays them 1.19 times as
  fast as recorded) in the PlayStation's band-limited to 2500 Hz and packs
  the PlayStation's as 8-bit at 13103 Hz while sound RAM lasts. The bat
  keeps its own 16-bit sample, now at 11025 Hz.
- **A deliberate difference since bb07d5f** (the user's choice, 2026-10-31):
  every sample is the PlayStation's, whole, which the sound CPU decodes
  (`saturn/sound.68k`), at its own 11025 Hz: PC/PlayStation pitch, so the
  rate-list sounds play about 3 semitones below retail Saturn. Only samples
  the PlayStation has none of (the cutscenes) keep the original's, the
  rate-list ones at the 2500 Hz they were made at.

### 174. The underwater "woosh" (SFX 60) is never played (reported in play)
*Closed 2026-10-31: 53ae8fa*

- **Retail:** at the top of CalculateCamera (`0600d128`), every frame, before
  the cinematic branch:
  - if the camera's room (`DAT_06074d7c`) is underwater, it calls
    Sound_Effect(60, NULL, 2), where flags 2 means "always";
  - otherwise it calls Sound_StopEffect(60, NULL).
- **How retail repeats it:** SFX 60 is mode 0 (WAIT), volume 0x7FFF, with no
  wibble, and it is on the 2971.6 Hz rate list. It isn't a hardware loop. Each
  call is ignored while it plays, and it keys on again once it ends, so it
  repeats with up to a one-frame gap.
- **Ours:** `SND_UNDERWATER` is defined (`openlara/common.h:2030`) but never
  used.
- **Fix:**
  - At the start of `Camera::update()` (`openlara/camera.h:488`), before the
    cutscene and free-camera returns:
    `if (ROOM_FLAG_WATER(view.room->info->flags)) soundPlay(SND_UNDERWATER, NULL);
    else soundStop(SND_UNDERWATER);`
  - The existing engine handles a call every frame correctly. `sndPlaySample`
    finds the voice with the same index, rewrites TL and returns. `sndFrame`
    frees it at `voice.end`, and the next call keys it on again. That is retail's
    retrigger.
  - Two conditions:
    1. The sample must play at 2971.6 Hz (issue 175), and `voice.end` must use
       that rate. Otherwise it's chipmunked and keyed off at 54%.
    2. Opening the inventory should stop it (issue 188).
- **Done:** `Camera::update()` plays it while the camera's room is water,
  stops it out of it; with 175 it plays at the original's rate (the
  PlayStation's sample, 8-bit, at 13103 Hz).
- **Since bb07d5f** (the user's choice, 2026-10-31): the whole PlayStation
  sample at its own rate (11025 Hz, PC/PlayStation pitch), as with every sound
  (see 175).

### 150. No fades when the inventory opens and closes
*Closed 2026-10-31: 61534f6*

- **Retail:** `0603a9dc`, `0603aaf0`, `0603ab38`.
  - On open, it copies the last VDP1 frame into a VDP2 bitmap, dims it with
    colour offset −64 over 15 vblanks, and fades the ring layer in over 5.
  - On close, the ring dims out and the scene brightens over 30 vblanks.
- **Ours:** `saturn/render.cpp:1515`, `2570` redraw the paused scene dimmed by
  gouraud −8/31 instantly. The amount of dimming matches; there is no fade.
- **Done:** as retail: the scene drawn once and held in VDP1's draw buffer,
  copied into NBG0 by SCU DMA, the fades on VDP2's colour offsets A (the
  picture) and B (the ring); the inventory's frames draw only the ring
  (Mednafen ledge: 30 fps, render 10.6 ms, VDP1 6.7 ms).

### 140. Inventory items are lit flat; retail uses directional gouraud (reported in play)
*Closed 2026-10-31: 61534f6*

- **Retail** (TR1X `inventry.c` Display_Inventory sets g_LsAdder; `invfunc.c`
  Inv_RingLight sets g_LsDivider and the light). On Saturn: Display_Inventory
  `06017420`, Inv_RingLight `0601a1e8`, and the vertex-light routine near
  decomp.c:44310.
  - g_LsDivider (`DAT_06063c28`) = 0x6000.
  - The light vector is phd_GetVectorAngles(-1536, 256, 1024), then
    phd_RotateLight (`0603ce34`), computed every frame after the view is built.
  - Each vertex's shade = LsAdder + ((n · (Mᵀ·L)) / 0x6000 >> 16), clamped to
    0..0x1FFF. That swings ±2731 across a mesh.
  - g_LsAdder (`DAT_06063c24`) is set per item before it draws:
    - 0x1400 for the current item while the ring is still (idle, selecting,
      selected, deselecting);
    - 0x1800 for every other item, and for the current item while the ring
      turns.

    These are 0x400 darker than PC's 0x1000/0x1400.
- **Ours:** `openlara/inventory.h:1395` calls `calcLightingStatic(255 << 5)`.
  That gives `gLightAmbient` 4064 and `gLightRange` 0, so every vertex gets one
  flat shade (about 15 of 31). No directional shading, and no highlight on the
  current item.
- **Effect:** retail items have a lit side and a dark side, the other items sit
  noticeably darker, and the current item stands out. Ours are uniformly bright.
- **Fix:**
  - In `drawPage()`, after `matrixSetView`, set
    `gLightView = gViewRotation × (13504, -2251, -9002)`. That is
    −unit(−1536, 256, 1024) << 14, negated because our meshxform shade is
    `ambient − (n·l)·range >> 14`. Use the same maths as calcLightingDynamic.
  - In `drawSlot()`, replace calcLightingStatic with
    `gLightAmbient = (current && state != INV_STATE_SPIN) ? 0x1400 : 0x1800;
    gLightRange = 2731;`.
  - Inventory meshes are packed with normals (`pack_level.py:556`), so the
    existing normal path applies.
- **Done:** as the fix above, the light handed to the pose with each
  matrix the inventory draws under (`render.cpp` renderModelUnder,
  `pose.cpp` poseMatrices).

### 246. A switch can't be pulled after the last level left its slot a timer
*Closed 2026-10-31: 6739a04*

- **Retail:** InitialiseItem (TR1X `items.c`) sets every item's timer to 0
  as the level loads.
- **Ours:** the `ItemObj` constructor (`openlara/item.h`) left it, so a slot
  kept the timer of the last level's item there. LEVEL1's item 28 is a timed
  door (a pad opens it for 2 s) whose timer ends at -1; LEVEL2's item 28 is
  the switch in room 21. Its first update after a pull saw -1, sent the
  lever back to where it stood and left the switch busy: Lara pulled, the
  lever didn't move, the trigger never fired, the door stayed shut, and the
  switch refused every pull after. Every time on reaching LEVEL2 from
  LEVEL1; never on a level loaded on its own (seen on the Saturn and in
  Mednafen).
- **Fix:** the constructor sets the timer to 0. Mednafen, slot 28's timer
  -1 before a load: stuck before, the door opens after.

### 242. Step 8 doesn't fit high work RAM without moving three of TRS's buffers
*Closed 2026-10-30: done in step 8 (stage B, 3861082 on; stage C,
b94b382); every level fits, four with some rooms' faces left in low work RAM
(244)*

- **Moves:** to low work RAM, the three of TRS's buffers no frame reads:
  `gTextures` (25 KB: the level's file in low work RAM holds the entries
  already, so read them there; the new renderer reads them at load and on
  the careful split path only), `gPalettes` (45 KB: swapped into VRAM at
  load and at the player's pick) and `gItemData` (72 KB: copied to VRAM
  once as the inventory opens, then by the CPU, since SCU DMA can't read
  low work RAM).
- **Room for them:** TRS loads each level's meshes and rooms into low work
  RAM and copies them to `gMeshData` and `gRoomData`, which leaves up to
  213 KB of dead copies (LEVEL7B, which has 1.9 KB free today). The packer
  writes the meshes (in the new formats) and the rooms' placed vertices and
  faces as their own block, loaded straight to high work RAM.
- **The renderer at the game's limits** (in the audit's sums already): room
  materials for 288 textures (GYM has 279; the lab 512), a mesh's held
  faces 256 (the largest mesh has 163; the lab 512), the rooms' vertices
  from 0 (the lab keeps the master's 2048 below them for its scenes'
  copies).
- **In reserve**, the renderer's own levers if the budget tightens: face
  sets in low work RAM (60 KB at LEVEL7B; the cost unmeasured: TRS's meshes
  ran a quarter slower from there), face sets at 8 bytes a face (20 KB;
  corners scaled from bytes, roughly 0.3-0.6 ms on the master), the meshes'
  parts folded into their headers (about 10 KB), the draws' limit measured
  in play (208 bytes a draw at 256: about 20 KB at 160), the rooms
  projected in place over the DSP's rotated vertices (25 KB; the chunks'
  claims make it a design job).
- **Code:** the old renderer's objects (40 KB) and the game's drawing the
  new replaces (pose, light, walk, draw list in main.cpp: 6 KB) go; the new
  renderer's code is 43 KB, so 0MAIN.BIN shrinks 3 KB (189 to 186), 7 with
  the polygon hunt (4 KB), which reads the old renderer's faces. The debug
  menu's rendering options go with the old renderer: their code is inside
  it, and their menu rows are about 2 KB of what's left. Some of
  render.cpp (HUD, text and sprite calls) stays as calls into the new, and
  the switch adds glue for the game's calls: give or take a few KB.
- HW_LOG builds (the trace, the bench, the profiler) have 13 KB less free
  than the game as it ships; the audit measures the shipping build.
- **As done:** the colour tables' other versions and the inventory's item
  textures load into low work RAM, and the texture entries are read where
  the level file holds them. The level's high work RAM is an arena from the
  program's bss to the master's stack (282 KB as it ships, after the item
  records' 14.6 KB went in 7097ee9), taken in order at load: the mesh
  store, every room's vertices, the renderer's tables, then the rooms'
  faces as they fit (`os.cpp`).
- `tools/ramaudit.py` now measures the game as it loads each level (558510a):
  the arena fills at LEVEL6 (62 of 79 rooms' faces placed), LEVEL7A (95 of
  139), LEVEL7B (104 of 114) and LEVEL10B (83 of 101); every other level
  places all of them, with 2.6 KB (LEVEL10A) to 271 KB left. Low work RAM is
  tightest at LEVEL7B: 1.2 KB left.

### 243. Animated textures: the new renderer's materials are made once
*Closed 2026-10-30: 893462f*

- TRS shifts the texture entries along each animated range every few
  frames (openlara level.h `animTexturesShift`). The new renderer makes its
  room materials (`RoomMaterial`, with its per-frame memo of the cache's
  character) and its mesh materials (keyed by texture and parallelogram)
  once, at load, so they don't follow.
- No scene covers it: each is one captured frame. **Fix:** shift the
  materials with the entries (a mesh texture can own two materials), and a
  scene of an animated range over several frames.
- **As fixed:** room textures are the only ones animated ranges hold (the
  packer puts them first, with fixed indices; meshes use object textures),
  so the mesh materials don't move. The room materials shift with the
  entries (`frameTexturesShifted`, from level.h `animTexturesShift` through
  `renderTexturesShifted`). A material is made from its texture's entry
  alone, so shifting it is making it again, and its memo of the cache goes
  with the texture it is of; no lab scene was needed for that.
- Seen in the Gym, Lara above the pool: before, the surface's textures
  stood at the step they loaded at (the same picture each time the range
  came round, different in between); after, they follow the old renderer's.

### 239. The new renderer's RAM in TRS isn't budgeted yet
*Closed 2026-10-30: measured (tools/ramaudit.py); what it found is 242 and
243*

- `tools/ramaudit.py` reads TRS's map, the lab's buffers and code (sorted
  into the renderer's and the lab's own) and every level's packed file, and
  prints high and low work RAM after the switch, level by level.
- As the lab stands, the switch leaves high work RAM 96 KB short at
  LEVEL7B. TRS as it ships has 42 KB free; the old renderer frees 349 KB
  (buffers 203, code 46, its polygon hunt 4, `gMeshData` 96); the new takes
  488 KB (buffers 225 at the game's limits, made at load 57, code 43,
  LEVEL7B's meshes in the new formats with their materials and parts 153,
  the walk's tables 9).
- The new formats cost the meshes: LEVEL7B's 88 KB become 121 (face sets
  take 12 bytes a face against TRS's 6; meshrot.dsp's groups pad to four
  vertices), plus materials 18 and the meshes' parts 15.
- Every room's vertices must sit in high work RAM: roomrot.dsp reads them
  by DMA, which can't reach low work RAM. 47 KB at most (LEVEL7A), so
  `gRoomData` takes every room's vertices first, then faces as they fit.

### 240. The new way's two lists split where the capture's did
*Closed 2026-10-30: each frame's split from its own faces*

- Each frame splits the command slots from its own draw list and walk
  (`newSplit`, once the slave has walked): the draws can make a command a
  face at most (their meshes' and shadows' faces, their copies, the fills),
  the rooms about one a face. When both fit, the draws' list is as long as
  the draws' commands at most and the rooms' list takes the rest; when they
  don't, each list gets its share of the faces.
- The first try, the draws' bound and the rooms the rest, ran the rooms out
  at the ledge (the wolves' and Lara's back faces count in the bound): the
  share fixed it. All eight scenes exact.
- The frame starts its lists on those slots without emptying their buckets
  again (`facesListStart`: the join before left them empty).

### 237. No captured scene has a fill past the draw distance
*Closed 2026-10-30: scene fill*

- A search of LEVEL1's side portals with the lab's walk found views that
  reach past the draw distance; Lara started in room 15 (18432,4352,46592,
  yaw 0) gives the capture `fill` (one fill, 873 commands). The frame makes
  its fill from the walk, exact against the game's list.
- It found two of the lab's own faults, fixed: stages 2+3 run on the scene's
  draws dropped the capture's copies of its fills, and the frame's pose
  check read the scene's transforms a fill early on a draw list.

### 226. The new face stage doesn't apply the draw order hints
*Closed 2026-10-30: lab/hints.cpp, a0a4c24*

- Both ways apply `saturn/depth_hints.txt` as render.cpp does: the game's
  way holds and places faces with render.cpp's own logic, now checked in
  the buckets the capture left them in; the new way's draw list records the
  calls whose thing may be hinted, holds those meshes' named faces after
  `facesMeshAsm` and places them once the room they go behind is projected.
- Scene `hints` (the depth cases' feet spot) moves 2 icicle faces; exact on
  six scenes, mutations caught, the chains' surgery checked at random
  (`facesChainCheck`).

### 227. Sprites and portal fills are still C in the new face stage
*Closed 2026-10-30: lab/facesother.s*

- Sprites, rectangles and lines (renderRect), the walk's fills and voids go
  straight to their commands in assembly (`facesOtherAsm`); `facesOther`
  stays as its C model. Exact on four scenes; `facesOtherCheck` compares
  both on made-up faces of every kind with paths counted (five mutations
  caught: a clamp, the skip test, the flip mask, a bucket's first, a
  rectangle's corner).

### 235. The frame's rooms walk holds up the DSP's start
*Closed 2026-10-30: the slave walks, while the master makes the draw list*

- The frame's slave walks the rooms, makes their jobs and starts the DSP on
  them in walk order while the master makes the draw list; the master's path
  no longer has the walk on it. Mednafen, ledge: the master waits 0.004 ms
  for the walk.

### 236. The frame's plan runs between frames, untimed
*Closed 2026-10-30: the frame plans after its walk, timed*

- `stagesTogether` (lab.cpp) makes the draw list, the meshes' jobs and the
  plan (the slave's items, the master's rooms' chunks) inside the measured
  frame, after the slave's walk. The DSP's room order stays the walk's (the
  slave has started it before the plan). Mednafen, ledge: the plan 0.18 ms,
  its predictions now kept by the jobs and rooms as they are set (each
  mesh's price once, at load).

### 228. Stage 2, stages 2+3 together and pose have no Saturn numbers yet
*Closed 2026-10-30: measured on the Saturn, 19bcbaf on the card (ledge)*

- Every check exact on the hardware: pose, light, statics and shadows (made-up
  passes too), stage 2's vertices, the new list, stages 2+3 together, the
  frame's transforms. Both lists draw the same frame on the TV.
- The game's way, one CPU: pose 2.56 ms, light 1.25, statics and shadows
  0.44, rooms seen 0.66; stage 2 21.64; stage 3 31.11; stages 1-3 57.00
  (Mednafen 50.31).
- The new way: pose 1.65, light 0.75, statics and shadows 0.23; stage 2
  together 8.50 (Mednafen 7.21); stages 2+3 together 19.28 (15.62); the frame
  so far 21.10 (16.46).
- Saturn ÷ Mednafen: the game's code ×1.09-1.27, the new code ×1.17-1.5
  (writes cost more on the hardware), the frame ×1.28. Findings filed under
  225, 220 and 234.

