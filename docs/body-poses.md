# Bodies at rest: one DSP job a body (issue 431, design C)

Written for the user, 2026-12-13, before the build. Branch `body-poses`.

## The problem

At the late Colosseum nine dead animals cost the master about 27 ms of its 44 (Mednafen). About half is
per-piece setup that a body which never moves repeats every frame: posing each piece (5.2 ms at the seats),
writing a DSP job for each piece (4.6 ms), and the draw list's per-piece work. Prototype A (a copy of every
vertex of each rest pose in its root's space) took the seats from 45.7 to 38.9 ms, but needed 13.9 KB of
high RAM for five poses.

## The design (C, with the user's ideas)

**One pose per death animation.** A body is a creature whose death animation has ended: the animation's
`ANIM_CMD_KILL` made it inactive, and it never animates again. Every body of one death animation rests at
the same frame (the animation's next frame after its end), so one record serves them all. A body found at
another frame of that animation takes the record anyway (the user's call: one final state per death
animation).

**Records made once, kept in low work RAM.** At level load the renderer counts, for each creature model
the level places, its death animations, and sets aside a record for each in low work RAM. The first time a
body of that animation is drawn, the game's own pose code (pose.s) poses it once with its root at the
origin, and each drawn piece's place relative to the root goes into the record: its rotation (9 int16,
14-bit) and its offset (3 int16, model units), 24 bytes a piece. The body's bounding sphere goes in too. So
the poses are exact, made by the code that poses living animals, and no level file changes.

**Streamed every frame into space the body frees.** A body is posed at its root alone (one matrix, not
24). Its other pieces' matrix slots (72 bytes each in the pose output, by draw) are free that frame, so the
master copies the body's record there, 56 bytes a piece in the DSP's layout. No high RAM is set aside.

**The DSP composes.** The body is one DSP job: the root's coefficients, as the feed makes them for any mesh,
and where its pieces' records lie. For each piece meshrot.dsp multiplies the root's coefficients by the
piece's rotation and offset (the light turned into the piece's space too), then turns the piece's vertices
from the level's own mesh data, as for any mesh. The master writes one job a body instead of one a piece.

## What stays per piece

Faces are drawn piece by piece from each piece's own face list (seams and cards work as before); each
piece's vertices are projected (the body's block at once, on its first piece). Shadows are unchanged.

## What the path lacks, and falls back on

- A body that might reach past 30000 in depth, or whose light the DSP's arithmetic can't hold, or with
  fewer than 7 drawn pieces, or with pieces whose meshes have no normals, is drawn the usual way.
- Vertices can differ from the usual path by about a unit (the rotation is 14-bit, the offset whole units),
  as prototype A's did (25 to 44 single pixels in a frame).
- A body of a death animation that came to rest at a frame other than the record's is drawn in the record's
  pose (the user's choice).

## Cost

RAM: low work RAM, 24 bytes a piece a death animation of each creature model the level places (the
Colosseum: lion, lioness, gorilla, two each, about 3 KB); high RAM only the new code. Master each frame and
body: one matrix, one job, and the record's copy (about 56 bytes a piece, low RAM reads). DSP: about 90
instructions a piece for the composition, beside the vertices' own work.

## What the build found (Mednafen, 2026-12-13)

The issue 431 replay (build/b431/two.rpl), 240 frames from each tick, master's own work a frame, main
44e9c7a against this branch:

| Spot | main | bodies as one job | frames over 33.3 ms |
|---|---|---|---|
| East seats, tick 345,820 | 43.88 ms | 42.26 ms | 151 -> 126 |
| Arena floor, tick 346,900 | 39.51 ms | 35.73 ms | 90 -> 36 |

Pictures at ticks 345,820, 345,950 and 346,950 differ from main's by 35, 3 and 30 single pixels, at bodies'
edges.

- **The seats run out of vertex room.** From about tick 345,885 the frame's meshes need more than gMeshOut's
  2,816 vertices (main leaves pieces out there). A body whose block doesn't fit is posed whole again and its
  pieces take their own jobs, as many as fit, so the picture is main's; but those frames save nothing. The
  first try dropped such a body whole (a lion on the seats went missing at tick 345,950).
- **Many of these bodies' lights are past what the DSP's arithmetic holds** (the feed's MESH_NORMALS: ambient
  below range, or past 8191 with it). Their shades are worked out on the master, piece by piece, as main does
  for them: 0.8 to 1.5 ms of the frame. Shading them on the DSP regardless read 40.06 and 33.91 ms, but
  wrongly lit.
- **Writing the records each frame costs about 1.2 ms at the seats** (the feed's part, verticesMeshesFeed:
  low work RAM reads, 15 longwords written a piece). Profile at tick 345,820, master ms a list, main ->
  bodies: feed asm 5.05 -> 2.07, pose 4.48 -> 2.57, records 0.26 -> 1.45, faces 5.84 -> 5.21, projection
  4.24 -> 3.67, finding bodies 0 -> 0.23, the DSP's program load 0 -> 0.13 (70 words more).
