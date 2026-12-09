# Projection on the SCU DSP: the design, before any code

Written 2026-12-08, after the no-DSP check (branch `nodsp`) and the cache hunt (branch `cache-levers`). Scene: the user's flooded Cistern look-down pose (room 99, `HW_LOOK=IK_UP HW_LOOK_FOR=5`), the worst case found. Times are Mednafen, both CPUs added together, unless marked Saturn.

## Why

The frame is CPU-bound. At the pose the Saturn draws 27.2 fps: the master works about 33.6 ms of a 36.8 ms frame, and the slave is as full. The two share work (room chunks, shimmers), so a saving on either CPU shortens the frame by about half of it.

The DSP is idle most of the frame. It does two jobs today:

| DSP job | What it does | DSP time at the pose |
|---|---|---|
| `roomrot.dsp` | rotates the room vertices (three sums a vertex) | ~3.3 ms (2,080 vertices at 46 cycles, the plan's measured price) |
| `meshrot.dsp` | rotates and lights the mesh vertices | ~2.5 ms (1,269 vertices at ~48 cycles, the bench's Saturn price, plus ~96 jobs) |

That is about 6 ms busy in a 37 ms frame. The trace's DSP lane can't confirm it: it shows two spans over seven frames, one of them 40 ms long. It's broken (see step 0).

Everything after the rotation is done by the CPUs: the 1/z (one over the distance, which turns a 3D point into a place on screen), x and y multiplied by it, the clip flags, and the shading that depends on depth. That work is:

| Stage | Today | Cycles a vertex |
|---|---|---|
| Room projection (`roomProjectAsm`) | 9.3 ms, both CPUs | ~128 (75 instructions in water rooms, 45 dry) |
| Mesh projection (`meshProjectAsm`) | 2.0 ms, master | ~46 (22 instructions for a mesh wholly inside the frame) |

The 1/z comes from a 2.4 KB table (one entry per 16 units of distance) that both loops read for every vertex. It takes 60% of the cache's room, and the cache study showed its lines reloaded about 1,000 times a frame.

## The rule from experience

Every DSP attempt so far teaches the same thing (the DSP bench `dspbench/` on the Saturn, October's `project.dsp` and Phase C trials, Sonic R's DSP decoded from its disc, XL2's notes):

- **The DSP does straight-line arithmetic well and branches badly.** It runs at half the SH-2's clock and has no conditional moves. A clamp or a flag costs it a jump.
- **It pays only as a third processor.** Per vertex it's no faster than an SH-2. It wins when the CPUs have other work to do meanwhile and never wait on it vertex by vertex.
- **What it costs the CPUs is its memory traffic, not its arithmetic.** While its DMA streams, the master's memory-heavy work runs 1.4 to 2.4 times slower (Saturn, bench page 6). The cost follows the bytes moved, not the DSP's busy time.
- **No hooks on the master's per-mesh path.** Phase C (October) lost on the Saturn because of per-mesh hand-over work, even while idle.

So the design: **the DSP takes the straight-line part of projection** (1/z, x and y times it, the depth shading), writes vertices nearly finished, and moves **no more bytes than today**. **The CPUs keep the branchy part** (clip flags, clamps).

## The 1/z without a divider

The DSP has no divide. Three ways were measured or considered:

| Way | Cost | Verdict |
|---|---|---|
| Read today's table entry by DMA, one per vertex | ~30 bus cycles a vertex held from the CPUs | No: `project.dsp` (October) spent 80% of its bus time on it |
| Today's table in DSP memory | 1,217 entries; the DSP has 256 words of data memory in all | Doesn't fit |
| **A small table in DSP memory, interpolated** (XL2's DSPVERT3) | ~40 words, two reads and one multiply a vertex | **This one** |

How it works for a mesh:

1. **Per mesh, on the CPU** (in `meshfeed.s`, which already works out each mesh's bounding sphere for the inside test): the nearest the mesh can come, `zc - r`, gives a power of two `s`. Multiplying any of the mesh's distances by `s` lands it in [2^28, 2^30), a range of 4 to 1. A mesh whose far side is more than 4 times its near side keeps today's CPU path. That's only a big mesh right by the camera.
2. **Per vertex, on the DSP:** `zn = z * s` (one multiply). Its top bits pick an entry of a ~40-entry table of `1/u` for `u` in [1, 4); the next 16 bits interpolate between that entry and the next (two reads, one subtract, one multiply, one add). Then `q * s` puts the scale back.
3. **Accuracy:** linear interpolation over 40 steps is out by at most ~0.15%. That's about a quarter of a pixel at the frame's edge. Today's table is out by up to 0.4% at distance 2048 (half its step).
4. **Optional: one Newton step**, `q = q * (2 - z * q)`. That's two more multiplies and a subtract, and takes the error to ~0.0002%: the true divide, to the last bit almost everywhere.

**What this lacks:** it is not bit-identical to today. Vertices land where an exact divide puts them, not where today's table rounds them. Expect up to 1 pixel of difference against today, mostly near the frame's edges at middle distances. Today's table makes the same-sized error the other way. Meshes on the DSP and rooms still on the CPU would also round differently from each other. An object resting on a floor could shift by up to a pixel against it as the distance changes, where today both jump together. That ends when rooms move too (phase 2).

## Phase 1: the meshes' projection

The master is the CPU that limits the frame, and the meshes are its biggest projection job.

**What changes**
- **`gen_meshrot.py`:** after a group's rows (4 vertices), a projection pass replaces the packing pass for meshes marked to be projected. Per vertex: `zn`, the table lookup and interpolation, `x * q` and `y * q` with the frame's centre added, then x and y packed into one longword. The z and shade longword is made as today. A mesh not marked keeps today's packing, and the CPU projects it as now.
- **The job grows by one longword** (the scale `s`), and the table goes into data memory bank 0, after the job. Bank 0 has 43 free words.
- **Program words:** today 172. The projection pass is a loop over the group's 4 vertices, about 35 to 45 words. That makes about 215, of 256.
- **For a mesh wholly inside the frame** (65% of the mesh vertices at the pose: 840 of ~1,270), the DSP's output is the finished vertex: clip flags are 0. `meshProjectAsm` doesn't run for it at all. Its `.Linside` loop is 0.9 ms today.
- **For a mesh crossing the frame's edge** (the other 35%), the CPU still makes the flags. That takes a lighter loop, about 12 instructions a vertex against 28 today, because x and y come already projected.
- **Meshes the DSP can't take** (4:1 depth range, `far`) keep `meshExact` and today's loops, unchanged.

**What it costs**
- **DSP:** about 20 to 25 DSP instructions a vertex, ~45 SH-2 cycles: about +2 ms of DSP time.
- **Timing:** the meshes' DSP run starts in the master's chunks stage (~11 ms into the frame) and has to finish before the draws stage uses the first mesh (~18.7 ms). Today it ends near 14 ms; with projection near 16 ms. If it runs late, the master waits per draw (`verticesDraw` already waits for each job's last vertex).
- **Bytes moved:** unchanged. A vertex still goes out as 8 bytes, so the DSP's memory traffic, and the CPUs' slowdown beside it, stay as they are.

**What it saves:** about 1.2 to 1.4 ms of master time (the inside loop 0.9, the edge loop roughly halved, the 1/z table's misses on the master). That's about 0.6 to 0.7 ms off the frame once the CPUs rebalance.

## Phase 2: the rooms' projection

Bigger, and harder.

**What the DSP would take, per room vertex**
- The 1/z and x, y, with the frame's centre added.
- The fog's shade (shade plus how far past the fog's start the vertex is).
- The caustics' shade offset (the 32-entry table by vertex index).
- Perhaps the ripple (x, y moved by a 32-entry wobble table).

The CPU keeps: the frame and window flags, the clamps, `.Lodd`'s near-plane and far-plane vertices, and storing. Its water loop would go from ~75 to ~45 instructions a vertex, and the dry loop from ~45 to ~32.

**What it saves:** about 3 ms across both CPUs at the pose (2,600 room vertices a frame, counting those the slave projects ahead for the next frame), plus the 1/z table's misses. About 1.5 ms off the frame.

**The open problems, each needing a measurement before building**
1. **Program space.** `roomrot.dsp` is 212 words; projection adds 40 to 60. Ways out:
   - make the rotation's unpacking shorter;
   - run projection as a second program after rotation (but it re-reads the rotations, more bytes moved);
   - shrink what each pass needs by working on 4-vertex groups in a loop rather than unrolled.

   Sizing them is the first job of phase 2.
2. **Depth range.** A room nearer the camera runs from about 1024 to the far end, often more than 4 to 1. Options:
   - normalise per 64-vertex chunk, the unit the CPUs already project in, which has a narrower range;
   - octave tests on the DSP (two or three jumps a vertex);
   - leave vertices outside the chunk's range to the CPU, as `.Lodd` does now for near and far ones.

   Needs: the share of room vertices whose chunk spans more than 4 to 1. Measurable from a frame capture.
3. **Ripple after or before the frame test.** Today the frame test uses the unrippled place and only on-frame vertices ripple. Doing the ripple on the DSP means testing the rippled place: a vertex within 2 pixels of the edge could get a different flag. That's arguably more correct, but a change.
4. **Keeping ahead of the slave.** Rotation plus projection is ~95 DSP cycles a vertex against the slave's ~270 cycles of face work per vertex. That's comfortable, but the first room is waited for: today rotation starts at ~1 ms and the slave's first room follows right after.

**Bytes moved: fewer.** A room vertex goes out as 12 bytes today (three sums). Projected and packed, it would be 8 (x and y, z and shade). That's less DSP traffic, and the CPUs read less.

## Later candidates

| Candidate | Today | Why later |
|---|---|---|
| Shade-lit meshes' shades (`meshShadesAsm`) | 0.47 ms master | small; a per-vertex byte lookup, fits phase 1's pass if words remain |
| Item poses' matrix products (`poseAsm`) | 1.65 ms master | XL2's notes put bone matrices as the DSP's best job; but pose is branchy (animation, matrix stack), and the multiply part must be split out |
| Shimmers' projection | part of 4.8 ms | per-sparkle culling and list linking stay on the CPU; the projection is small per sparkle |

## Step 0, before either phase

**Fix the trace's DSP lane** so the Saturn shows when the DSP runs. Today it shows one 40 ms span over seven frames, so the "idle most of the frame" above is worked out from the programs, not seen. Each phase is then judged by:
- the DSP's own time;
- whether the CPUs wait on it;
- the CPUs' work.

All of it measured on the Saturn.

## How each phase is tested

1. **A check build, as on branch `nodsp`'s `NO_DSP_CHECK`:** the DSP projects, and the CPU projects the same vertices both ways (today's table and an exact divide), counting:
   - how many differ from each, and by how much;
   - the most any vertex moves on screen.
2. **Mednafen cache study at the pose:** both CPUs' work added together (the CPUs share work, so either one alone misleads), at a start frame where both builds take the same vblanks.
3. **Saturn A/B at the pose and one dry spot** (the ledge): two runs of each, alternating. The measure is the Saturn's, not Mednafen's: the mesh-face fold saved 0.8 ms in Mednafen and nothing on the Saturn.
4. **The user looks** at objects resting on floors, for the pixel of difference between meshes and rooms (phase 1 only).

## Expected result, honestly

| | CPU time saved (both CPUs) | Frame | fps at the pose |
|---|---|---|---|
| Today | | 36.8 ms | 27.2 |
| Phase 1 | ~1.3 ms (master) | ~36.1 ms | ~27.7 |
| Phase 1 + 2 | ~4.5 ms | ~34.5 ms | ~29 |

Neither phase alone reaches 30 fps at the pose. Both together come close. The rest has to come from elsewhere: the room faces' 13.6 ms, the shimmers, the draw list.

## What the build found (2026-12-08)

Both phases are built on branch `dsp-rooms` (phase 1 alone is `dsp-project`). Saturn, the flooded Cistern pose, two runs of each build, alternating:

| Build | fps | Frame |
|---|---|---|
| main | 27.3, 27.2 | 36.7 ms |
| phase 1 (meshes) | 27.6, 27.4, 27.3, 27.4 | 36.5 ms |
| phases 1 and 2 | 27.6, 27.8, 27.7, 27.7 | 36.1 ms |
| phases 1 and 2, trimmed | 27.7, 28.1, 28.0, 27.8 | 35.8 ms |
| ... the DSP's room run started earlier | 28.3, 28.2 (a first version of it: 28.2, 28.2) | 35.4 ms |

About 0.95 fps over main (1.25 ms a frame), half of what this design expected. Why it came in short:

- **Phase 1:** the master's mesh drawing fell 1.15 ms, but feeding the meshes (the per-mesh divide) took 0.2 ms more and the slave's rooms 0.6 ms more.
- **Phase 2: projection was a smaller part of the room loop than assumed above.** The water loop went from 80 to 65 instructions a vertex, not 75 to 45, because its caustics, ripple, fog and flags stay on the CPU. All room loops together: 22% fewer instructions, about 1 ms off both CPUs in Mednafen. On the Saturn, the master's room chunks fell 1.0 ms a frame.
- **The DSP's room run doubles,** from 46 to 98 SH-2 cycles a vertex (rows to 48 bits, the table, three longwords out). On the Saturn it takes 8.9 ms and starts at the slave's frame end (`nextRoomsStart`, after its shimmers and join). So it runs about 6 ms into the next frame: the slave's next rooms wait for it, and its ahead stage gets less done.
- **Mednafen called phase 2 a loss, the Saturn a gain.** In Mednafen the slave's ahead stage already did nearly all the room projection in time it would otherwise idle, and the longer DSP run took that away. On the Saturn the master projects room chunks itself (7.3 ms a frame), so cheaper projection shortens the frame.
- **Odd vertices** (nearer than 2048, past the far plane, outside the room's depth window): 11% at the pose, 35% at the ledge. They are placed from the DSP's own x y z (a third output longword), so they cost about what they did. Rooms whose box doesn't fit 16 bits of x y z are worked out from the room's data instead: slow, but none were seen.
- **Pixels:** room vertices 88% the CPU's, 11.7% a pixel off, none further on screen; meshes 92.8% and 7.2%.
- **RAM** (`codesize.py` on the merge efc4cda against main c4635d0): 6.1 KB less level arena (bss +4.7 KB, code +1.2 KB, rodata +0.4 KB). `ramaudit.py` on the merge: every level loads, and the Colosseum (LEVEL7B), the tightest, leaves 87.1 KB, 6.1 KB less than on main. (An earlier line here said 93 KB, which was main's.)

**The earlier start (9d75181).** The next frame's room jobs are now laid out and the DSP started as soon as the slave's rooms are done: this frame's DSP output has all been read by then. Before, it waited for the slave's shimmers and join and for the master's hints. The hints, which come later, no longer wait on chunk marks once every chunk is projected. On the Saturn (two runs of each, averaged over their frames) the run starts at 28.5 ms instead of 32.7, and runs 1.7 ms into the next frame instead of 5.7. The slave's ahead stage gets more done (3.9 ms against 3.1), so the master has less room projection left (5.6 ms against 6.2).

Still left: the run could start sooner only if the slave projected its last rooms before their faces, or if the DSP's output were split between frames.

## Other heavy scenes (2026-12-08)

The Saturn, one run of each build at five more spots, main (b4539cc) against `dsp-rooms` (9d75181). The traces hold 7 frames, except at Khamoon (127). Work and waits are in ms a frame. The DSP column is its busy time.

| Spot | Why this one | fps, main / dsp-rooms | Master work | Master waits | DSP busy | Early start |
|---|---|---|---|---|---|---|
| `ledge` | the main benchmark (Caves, two wolves) | 29.9 / 29.9 | 24.3 -> 22.9 | 9.2 -> 10.6 | 5.3 -> 9.0 | 0 of 6 frames |
| `valley-ledge` | issue 285: the CPUs over on the Saturn | 29.9 / 29.9 | 31.2 -> 25.5 | 2.3 -> 7.9 | 7.2 -> 14.2 | 6 of 6 |
| `valley-trex` | the T-rex awake and coming at her (he had reached her by the trace: a close view) | 29.9 / 29.9 | 15.8 -> 15.0 | 17.7 -> 18.5 | 4.8 -> 8.6 | 0 of 6 |
| `cistern-balcony` | issue 255: the CPUs and VDP1 over together | 23.8 / 23.3 | 31.8 -> 30.9 | 9.8 -> 13.5 | 6.0 -> 12.5 | 3 of 5 |
| Khamoon room 41 | the stress test for room shading lookups | 29.9 / 29.9 | 12.0 -> 11.9 | 21.5 -> 21.5 | 4.4 -> 8.4 | 8 of 126 |

- **At 30 fps the gain shows as slack, not fps.** At valley-ledge the master works 5.7 ms less and waits 7 ms for the next tick (none on main). Its room chunks fall from 4.9 to 0.8 ms.
- **The balcony is VDP1's.** Its lists take 31.8 to 34.7 ms and come out every 50 then 33 ms in both builds, so 23.8 against 23.3 is the five-frame window, not the build.
- **Khamoon, 127 frames, every one 33.4 ms in both builds.** Two differences:
  - in 8 frames (7 of them in the first 21, one at frame 90), the slave runs the next frame's update in the middle of its rooms (never there on main; always at the Cistern pose in both builds), and the master waits 9.5 ms for it at the join instead of 5.4. It still idles 7 ms for the tick. These are also the 8 frames where the early start fires.
  - The master's walk at the frame's start takes 0.5 ms instead of 0.2. In 125 of the 126 frames the slave's ahead stage is still running then, because it is paced by the longer DSP room run. That this costs the walk bus time is an inference, not measured; at the pose the walk is no slower (0.56 -> 0.48).
- **Both of the DSP's starting paths ran:** the early start (valley-ledge, every frame) and the old one after the slave's shimmers (ledge, valley-trex, nearly all of Khamoon). Neither made a frame wait.
- **Pictures:** the Saturn's last scene picture before each trace looks the same in both builds. Mednafen `PROJECT_CHECK` at the same spots (debug frame 200):

| Spot | Room vertices exact / 1 px | More on the frame | Mesh vertices exact / 1 px | Pixels of the picture changed |
|---|---|---|---|---|
| ledge | 95.3% / 4.7% | 0 | 92.4% / 7.7% | 3.1% |
| valley-ledge | 85.1% / 14.4% | 0 | 93.3% / 6.7% | 2.5% |
| valley-trex | 88.6% / 11.1% | 0 | 93.1% / 6.9% | 6.7% |
| cistern-balcony | 86.4% / 12.7% | 0 | 94.9% / 5.1% | 2.9% |
| Khamoon room 41 | 79.2% / 19.9% | 0 | 92.8% / 7.2% | 5.5% |

Odd vertices were placed exactly everywhere, and the clip flags never differed. The changed pixels are textures sampled a pixel over on big near polygons.

## Decisions for the user

1. **The pixel of difference.** Accept projection that matches an exact divide rather than today's table, up to 1 pixel different from today? And with or without the Newton step: with it, the DSP is exact to the last bit almost everywhere, for 3 more DSP instructions a vertex.
2. **Order:** phase 1 (meshes) first, then measure, then phase 2 (rooms)?
