#!/bin/sh
# The hardware test disc: a level starting at one of the spots the user stood
# Lara in to look at, with the boot log, stats and measurement table on
# screen (HW_LOG). Mednafen and the Saturn then show the very same view.
#
#   ledge       LEVEL1's bridge view the measurements are taken in (where
#               the user stood her for the first Saturn benchmark)
#   vilcabamba  LEVEL2, room 15, among the stone houses
#   pool        LEVEL2, room 30, in the pool by the stone houses (water)
#   wolves      LEVEL1's snow pit below the ledge, the ledge's two wolves
#               awake from the start and coming at her (no input needed)
#   cistern     LEVEL7A, room 99, a diagonal view across the Cistern's
#               rooms near the start: its measurements are taken here (the
#               user's pick, the CPU's worst they had found)
#   cistern-straight  the same spot, Lara turned to look along the hall
#   cistern-calm the cistern spot with every creature made a small medipack: to look round the hall in peace
#               (and a DEPTH_STUDY window there fits its high work RAM: the creatures' bodies aren't loaded)
#   cistern-rim LEVEL7A, room 111, on the first pool's rim: running forward
#               from here Lara passes the corner of four rooms (issue 249)
#   cistern-tunnel LEVEL7A, room 0, under water at the mouth of the 512 tall
#               tunnel to room 51 (issue 248)
#   cistern-look LEVEL7A, room 108, on the rim, the pool's two crocodiles awake:
#               looking about with the guns out, one aimed at (issue 250)
#   cistern-water LEVEL7A, room 108, looking across the green water: VDP1 just
#               over its budget, the CPUs with room (issue 247)
#   cistern-flood LEVEL7A flooded, room 103's stamp spot: under water in the hall
#   cistern-flood-above LEVEL7A flooded, room 99 along the hall, standing over
#               the water
#   cistern-flood-down the same spot, Lara turned to the water: looking down (Z + UP) near sparkles
#               fill the frame
#   cistern-flood-statues LEVEL7A flooded, room 101: the boxes under the statues in the water, drawn flat when the half-size textures' pool ran out
#   cistern-pillar LEVEL7A, room 106, a pillar to Lara's right: looking up
#               (Z + DOWN) the walk lists more vertices than the jobs had room for
#   cistern-platform LEVEL7A, room 102, the walk over that room standing still
#   cistern-balcony LEVEL7A, room 84, up on the balcony: the CPUs and VDP1 over
#               together (issue 255)
#   cistern-steps LEVEL7A, room 90, above the pool: the master over on its meshes
#               however many rooms are hidden
#   cistern-stamp LEVEL7A, room 103: 25 fps at Far 20, 30 at Far 16 or with the
#               rooms that can't be seen hidden by hand
#   cistern-mirror LEVEL7A, room 91, over the pool: holes in the picture at
#               a view of 36 rooms
#   cistern-pierre LEVEL7A, the mirror spot with Pierre (item 29) awake, out
#               of the camera's sight, for his running off
#   cistern-flat LEVEL7A, room 105: a wall drawn flat at 1.5 texels a pixel, the
#               room texture cache full
#   caves-bridge LEVEL1, room 14, below the rope bridge: look held and swept
#               left and right, the bridge gone for a frame (issue 428)
#   caves-planks LEVEL1, room 14, on the rope bridge's ledge: planks drawn over
#               Lara's feet
#   caves-mirror LEVEL1, room 24: hall of mirrors at the top of the frame, with
#               the camera looking down on her
#   cistern-warp LEVEL7A, room 31: where retail's near faces beat ours (issue 263)
#   cistern-ledge31 LEVEL7A, room 31, on the platform: what's below clipping up through it
#   cistern-corner LEVEL7A, room 31 again, turned to the wall, close: the near
#               faces at their hardest
#   cistern-feet LEVEL7A, room 97: the floor gone from under Lara's feet
#   cistern-feet-door the same with the door beside her (item 25) opened, as it
#               was when the floor went
#   cistern-bright LEVEL7A, room 32: where a light's falloff overflowed and
#               Lara and the crocodiles blew out white (issue 205)
#   cistern-dark LEVEL7A, room 2: a dark wall (room 111 q89) with bright stone behind it,
#               at the top left of the frame
#   cistern-end LEVEL7A, room 60, the level's last hall (issue 439), by the shaft down to the end,
#               looking up the hall; every creature made a small medipack, to look around in peace
#   cistern-end-balcony LEVEL7A, room 66, in the last hall under the balcony that runs along its wall,
#               looking along the hall (issue 441); every creature a small medipack
#   valley      LEVEL3A, room 30, at the mouth of the valley with nothing awake:
#               a raptor wakes at the first steps in, the T-rex further north
#   valley-trex LEVEL3A, room 60, across the floor from the T-rex, him awake and
#               coming at her
#   valley-sky  LEVEL3A, room 56: looking up (Z + DOWN), the sky a hall of mirrors
#   valley-cave LEVEL3A, room 27: a hall of mirrors in the rock by the way in
#   valley-plants LEVEL3A, room 51, among the plants: VDP1 at 115 on the Saturn
#   valley-ledge LEVEL3A, room 56, high over the valley: the CPUs over on the Saturn (issue 285)
#   arena-fog   LEVEL5, room 63, at the arena's south end looking down its long side: the far
#               grandstand in fog to the cut (issue 398); best with look held (HW_LOOK=0)
#   midas-hub   LEVEL6, room 29 (the hub, tall pillars, three gorillas), facing the dark
#               doorway: the ceiling's last textured row steps into black (issue 435)
#   midas-garden LEVEL6, room 68, in the passage to the garden of small trees (room 69), its gate
#               (item 124) open, looking east into the garden: the view the room 78 switch's
#               cutscene first shows
#   midas-garden-in LEVEL6, room 69, two steps into the garden between its small trees, looking on east
#   midas-garden-path LEVEL6, room 69, just through the gate on the path, the camera still in the
#               passage, the near trees either side (the user's, 2026-12-15: 20 fps, VDP1 102%)
#   midas-garden-tree LEVEL6, room 69, among the small trees, the camera inside a tree's
#               leaves behind her (the user's, 2026-12-15: 20 fps, VDP1 136%)
#   midas-gate-leaf LEVEL6, room 69, just inside the garden, the open gate's leaf (item 124, room 68's)
#               on the left: it went when objects were cut to their room's window (the user's, 2026-12-15)
#   midas-passage LEVEL6, room 68, back in the passage looking through the open gate into the garden:
#               the master at 97-102% standing (the user's video, 2026-12-15)
#   midas-gate-bars LEVEL6, room 68, at the open gate looking through it into the garden, the camera back
#               in the passage: VDP1 103%, 20 fps (the user's, 2026-12-15, after the trees' rebuild)
#   midas-look-down LEVEL6, room 68, in the passage before the open gate; held look down (Z + UP), the
#               garden's trees showed over the passage's walls (the user's, 2026-12-15)
#   midas-gate-near LEVEL6, room 68, a step before the open gate looking into the garden: VDP1 98%, 24 fps
#               with the HW_LOG overlay, 28 without (the user's, 2026-12-15)
#   midas-arcade LEVEL6, room 69, the garden's far end among its pillars, looking across the floor: VDP1
#               102%, 20 fps (the user's, 2026-12-15, the union clip and the step's plane built)
#   midas-gate-through LEVEL6, room 69, a step through the open gate, the camera back in the passage: black
#               flickering at the far end's ceiling with the ceiling on VDP2 (the user's, 2026-12-15)
#   valley-dark LEVEL3A, room 63: dark rock with a bright cave behind it, in the middle of
#               the frame
#   zoo         LEVEL7A, room 32, bright: three rats and a gorilla moved in beside the
#               two crocodiles there, all still until Lara steps a block forward
#   zoo-wolves  LEVEL1, room 17: the bear and two wolves moved in beside it, the same
#   zoo-none zoo-rats zoo-crocs zoo-gorillas  room 32 with none of them, or three of
#               a kind standing in view, still: what each kind costs
#   bear        LEVEL1, room 17: the bear awake, about three blocks off
#   zoo-dinos   LEVEL3A, room 60: the T-rex and three raptors, still until Lara steps a block forward
#   zoo-rex zoo-raptors zoo-dinos-none  LEVEL3A, room 60: the T-rex, or three raptors, standing in
#               view, still, or neither: what each costs
#
#   atlantis-alcove LEVEL10B, room 47: a creature's alcove, its carved block before Lara
#   atlantis-three the same room, before the middle one of its three glass cases: all three blocks in view
#   khamoon-four LEVEL8B, room 39: its four push blocks in view, the most of any room
#   midas-block LEVEL6, room 42: on the ramp beside the block, whose side by the ramp shows
#   khamoon-block LEVEL8A, room 3: Lara one push from setting the carved block beside the
#               tall square pillar, to climb the block and then the pillar
#   khamoon-stack the same room, Lara on the block in the trench, three pulls from drawing
#               the other block over it
#   khamoon-panther-pit LEVEL8A, room 55, the dark panther pit: where lighting is compared with
#               the PS1 and retail (the user's pick); its six panthers moved off to room 5
#   valley-under LEVEL3A, room 31: a polygon from under the ground showing at the lower right
#   valley-dip  LEVEL3A, room 56: a dip in the floor beside the plane, painting over it (issue 283)
#   valley-music LEVEL3A, room 56, on the trigger that wakes the T-rex and asks for his music
#   valley-end  LEVEL3A, room 51, the level ending at once: from a level with a plane to one without
#   vilcabamba-end LEVEL2's stone houses, the level ending at once: on into LEVEL3A's plane
#   colosseum-pool LEVEL5, room 4, on a step by the start yard's pool, the camera higher than the
#               arena's floor: the water's rooms, under that height, seen through no opening in it
#   colosseum-arena LEVEL5, room 65, across the arena on its VDP2 floor to the pit in room 63
#   colosseum-pits LEVEL5, room 63, the other way: the pits in rooms 65 and 13
#   colosseum-spikes LEVEL5, room 66, at the spike pit's rim (room 27): looking down (Y + UP), its spikes
#               painted over the floor past the rims (issue 283)
#
# PLANES=0 in the environment packs the level without its floor and ceiling on VDP2.
#
# OBJECT_ART=1 in the environment reworks the meshes' textures too; make's switches CRUNCH_LAB,
# PS1_PALETTE and PS1_LIGHTING are taken from it as well
# (tools/pack_level.py), in every level.
#
# usage: tools/hwtest.sh [SPOT]    (ledge if none; the disc lands in
#                                   build/disc; the next make disc packs the
#                                   level as the game has it again)
set -e
cd "$(dirname "$0")/.."

case "${1:-ledge}" in
    ledge)      level=LEVEL1 id=LVL_TR1_1 start=13@28773:4352:49888 yaw=0xD08E ;;
    vilcabamba) level=LEVEL2 id=LVL_TR1_2 start=15@66372:0:26074 yaw=0x1ADC ;;
    pool)       level=LEVEL2 id=LVL_TR1_2 start=30@69945:1262:31077 yaw=0xC06D ;;
    wolves)     level=LEVEL1 id=LVL_TR1_1 start=14@28262:6656:50925 yaw=0xD257 trigger=26,27 ;;
    cistern)    level=LEVEL7A id=LVL_TR1_7A start=99@45157:-3328:63405 yaw=0x9965 ;;
    cistern-straight) level=LEVEL7A id=LVL_TR1_7A start=99@45157:-3328:63405 yaw=0x81B6 ;;
    cistern-calm) level=LEVEL7A id=LVL_TR1_7A start=99@45157:-3328:63405 yaw=0x9965 creatures=MEDIKIT_SMALL ;;
    cistern-rim) level=LEVEL7A id=LVL_TR1_7A start=111@39375:-256:61648 yaw=0x1732 ;;
    cistern-tunnel) level=LEVEL7A id=LVL_TR1_7A start=0@43309:1183:53339 yaw=0x7A6A ;;
    cistern-look) level=LEVEL7A id=LVL_TR1_7A start=108@43468:-256:62565 yaw=0x905F trigger=0,1 ;;
    cistern-water) level=LEVEL7A id=LVL_TR1_7A start=108@44105:-256:62852 yaw=0x91E7 ;;
    cistern-flood) level=LEVEL7A id=LVL_TR1_7A start=103@47529:0:52129 yaw=0xDB9F trigger=flip0 ;;
    cistern-flood-above) level=LEVEL7A id=LVL_TR1_7A start=99@45157:-3328:63405 yaw=0x81B6 trigger=flip0 ;;
    cistern-flood-down) level=LEVEL7A id=LVL_TR1_7A start=99@45157:-3328:63405 yaw=0x9ACB trigger=flip0 ;;
    cistern-flood-statues) level=LEVEL7A id=LVL_TR1_7A start=101@45437:-3328:59770 yaw=0xBDF2 trigger=flip0 ;;
    cistern-pillar) level=LEVEL7A id=LVL_TR1_7A start=106@47461:0:64619 yaw=0xA15E ;;
    cistern-platform) level=LEVEL7A id=LVL_TR1_7A start=102@34112:-3328:55667 yaw=0x3962 ;;
    cistern-balcony) level=LEVEL7A id=LVL_TR1_7A start=84@40578:-5120:49157 yaw=0x139C ;;
    cistern-steps) level=LEVEL7A id=LVL_TR1_7A start=90@38752:-5632:65724 yaw=0x4B0B ;;
    cistern-stamp) level=LEVEL7A id=LVL_TR1_7A start=103@47529:0:52129 yaw=0xDB9F ;;
    cistern-mirror) level=LEVEL7A id=LVL_TR1_7A start=91@40465:-5632:65637 yaw=0x73D4 ;;
    cistern-pierre) level=LEVEL7A id=LVL_TR1_7A start=91@40465:-5632:65637 yaw=0x73D4 trigger=29 ;;
    cistern-flat) level=LEVEL7A id=LVL_TR1_7A start=105@47569:0:59202 yaw=0x9D98 ;;
    caves-bridge) level=LEVEL1 id=LVL_TR1_1 start=14@16315:6656:49848 yaw=0x10CB ;;
    caves-planks) level=LEVEL1 id=LVL_TR1_1 start=14@25024:5120:52823 yaw=0xCD2D ;;
    caves-mirror) level=LEVEL1 id=LVL_TR1_1 start=24@44659:7168:76311 yaw=0xC631 ;;
    cistern-warp) level=LEVEL7A id=LVL_TR1_7A start=31@58826:-3584:53511 yaw=0xC207 ;;
    cistern-ledge31) level=LEVEL7A id=LVL_TR1_7A start=31@58986:-3584:52668 yaw=0xE765 ;;
    cistern-corner) level=LEVEL7A id=LVL_TR1_7A start=31@58826:-3584:53511 yaw=0x4207 ;;
    cistern-feet) level=LEVEL7A id=LVL_TR1_7A start=97@50480:-3328:60035 yaw=0x31D0 ;;
    cistern-feet-door) level=LEVEL7A id=LVL_TR1_7A start=97@50480:-3328:60035 yaw=0x31D0 trigger=25 ;;
    cistern-bright) level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 ;;
    cistern-dark) level=LEVEL7A id=LVL_TR1_7A start=2@38785:0:52052 yaw=0x0368 ;;
    cistern-end) level=LEVEL7A id=LVL_TR1_7A start=60@40448:-6400:24064:0x0000 yaw=0x0000 creatures=MEDIKIT_SMALL ;;
    cistern-end-balcony) level=LEVEL7A id=LVL_TR1_7A start=66@29826:-6400:22276:0x43B9 yaw=0x43B9 creatures=MEDIKIT_SMALL ;;
    valley)     level=LEVEL3A id=LVL_TR1_3A start=30@39424:3584:42496 yaw=0x6000 ;;
    valley-trex) level=LEVEL3A id=LVL_TR1_3A start=60@45568:3584:15872 yaw=0x4000 trigger=55 ;;
    valley-sky) level=LEVEL3A id=LVL_TR1_3A start=56@41167:3584:27288 yaw=0xA136 ;;
    valley-cave) level=LEVEL3A id=LVL_TR1_3A start=27@36389:113:46532 yaw=0x3D3B ;;
    valley-plants) level=LEVEL3A id=LVL_TR1_3A start=51@41453:3584:35241 yaw=0x8143 ;;
    valley-ledge) level=LEVEL3A id=LVL_TR1_3A start=56@37787:230:20847 yaw=0x3FFC ;;
    valley-under) level=LEVEL3A id=LVL_TR1_3A start=31@38567:3584:8468 yaw=0x5E78 ;;
    valley-dip) level=LEVEL3A id=LVL_TR1_3A start=56@38045:3584:27624 yaw=0xE9A0 ;;
    valley-music) level=LEVEL3A id=LVL_TR1_3A start=56:5:3 yaw=0x4000 ;;
    valley-end) level=LEVEL3A id=LVL_TR1_3A start=51@41453:3584:35241 yaw=0x8143 trigger=end ;;
    vilcabamba-end) level=LEVEL2 id=LVL_TR1_2 start=15@66372:0:26074 yaw=0x1ADC trigger=end ;;
    arena-fog)  level=LEVEL5 id=LVL_TR1_5 start=63@42496:-768:38400 yaw=0x0000 ;;
    midas-hub)  level=LEVEL6 id=LVL_TR1_6 start=29@26554:-4352:36646 yaw=0x09FB ;;
    midas-garden) level=LEVEL6 id=LVL_TR1_6 start=68@56832:256:53760 yaw=0x4000 trigger=124 ;;
    midas-garden-in) level=LEVEL6 id=LVL_TR1_6 start=69@59904:512:53760 yaw=0x4000 trigger=124 ;;
    midas-garden-path) level=LEVEL6 id=LVL_TR1_6 start=69@59737:512:53783 yaw=0x4358 trigger=124 ;;
    midas-garden-tree) level=LEVEL6 id=LVL_TR1_6 start=69@60653:512:53302 yaw=0x28e4 trigger=124 ;;
    midas-gate-leaf) level=LEVEL6 id=LVL_TR1_6 start=69@59330:512:53694 yaw=0x0ae4 trigger=124 ;;
    midas-passage) level=LEVEL6 id=LVL_TR1_6 start=68@56323:256:53598 yaw=0x3efa trigger=124 ;;
    midas-gate-bars) level=LEVEL6 id=LVL_TR1_6 start=68@58200:512:53687 yaw=0x3e4a trigger=124 ;;
    midas-look-down) level=LEVEL6 id=LVL_TR1_6 start=68@56388:256:53541 yaw=0x3c1b trigger=124 ;;
    midas-gate-near) level=LEVEL6 id=LVL_TR1_6 start=68@58052:512:53730 yaw=0x4242 trigger=124 ;;
    midas-arcade) level=LEVEL6 id=LVL_TR1_6 start=69@67813:0:50277 yaw=0xc038 trigger=124 ;;
    midas-gate-through) level=LEVEL6 id=LVL_TR1_6 start=69@58477:512:53669 yaw=0x5144 trigger=124 ;;
    valley-dark) level=LEVEL3A id=LVL_TR1_3A start=63@60614:3584:15342 yaw=0x0000 ;;
    zoo)        level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 trigger=41,30,31,21,36,37 wake=32:62976:51712 place=41@32:62976:-1280:52736,30@32:60928:-1280:52736,31@32:64000:-1280:51712,21@32:59904:-1280:54784 ;;
    zoo-wolves) level=LEVEL1 id=LVL_TR1_1 start=17@17920:6656:59904 yaw=0xC000 trigger=30,45,46 wake=17:16896:59904 place=45@17:13824:6656:59904,46@17:14848:6656:59904 ;;
    zoo-none)   level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 place=36@5:45568:-5632:76288,37@5:45568:-5632:76288,39@5:45568:-5632:76288 ;;
    zoo-rats)   level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 place=36@5:45568:-5632:76288,37@5:45568:-5632:76288,39@5:45568:-5632:76288,41@32:62976:-1280:52736,30@32:60928:-1280:52736,31@32:64000:-1280:51712 ;;
    zoo-crocs)  level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 place=36@32:62976:-1280:52736,37@32:60928:-1280:52736,39@32:59904:-1280:54784 ;;
    zoo-gorillas) level=LEVEL7A id=LVL_TR1_7A start=32@63367:-1280:50740 yaw=0xF1C1 place=36@5:45568:-5632:76288,37@5:45568:-5632:76288,39@5:45568:-5632:76288,21@32:62976:-1280:52736,27@32:60928:-1280:52736,28@32:59904:-1280:54784 ;;
    zoo-dinos)  level=LEVEL3A id=LVL_TR1_3A start=60@45568:3584:15872 yaw=0x4000 trigger=55,42,43,56 wake=60:46592:15872 place=55@60:50688:3584:15872,42@60:48640:3584:14848,43@60:49664:3584:13824,56@60:50688:3584:15360,32@30:39424:3584:42496,34@30:39424:3584:42496,57@30:39424:3584:42496 ;;
    zoo-dinos-none) level=LEVEL3A id=LVL_TR1_3A start=60@45568:3584:15872 yaw=0x4000 place=55@30:39424:3584:42496,32@30:39424:3584:42496,34@30:39424:3584:42496,42@30:39424:3584:42496,43@30:39424:3584:42496,56@30:39424:3584:42496,57@30:39424:3584:42496 ;;
    zoo-rex)    level=LEVEL3A id=LVL_TR1_3A start=60@45568:3584:15872 yaw=0x4000 place=55@60:48640:3584:15872,32@30:39424:3584:42496,34@30:39424:3584:42496,42@30:39424:3584:42496,43@30:39424:3584:42496,56@30:39424:3584:42496,57@30:39424:3584:42496 ;;
    zoo-raptors) level=LEVEL3A id=LVL_TR1_3A start=60@45568:3584:15872 yaw=0x4000 place=55@30:39424:3584:42496,32@30:39424:3584:42496,34@30:39424:3584:42496,57@30:39424:3584:42496,42@60:48640:3584:14848,43@60:49664:3584:13824,56@60:50688:3584:15360 ;;
    khamoon-four) level=LEVEL8B id=LVL_TR1_8B start=39@58880:0:53760 yaw=0x2000 ;;
    atlantis-three) level=LEVEL10B id=LVL_TR1_10B start=47@51712:-13056:54784 yaw=0x4000 ;;
    midas-block) level=LEVEL6 id=LVL_TR1_6 start=42@38250:-4950:29250 yaw=0x5000 ;;
    atlantis-alcove) level=LEVEL10B id=LVL_TR1_10B start=47@51712:-13056:55808 yaw=0x6000 ;;
    khamoon-block) level=LEVEL8A id=LVL_TR1_8A start=3@26724:2304:17920 yaw=0xC000 place=1@3:26112:2304:17920 ;;
    khamoon-stack) level=LEVEL8A id=LVL_TR1_8A start=3@26112:2304:15460 yaw=0x8000 place=9@3:26112:3328:15872,1@3:26112:2304:14848 ;;
    khamoon-panther-pit) level=LEVEL8A id=LVL_TR1_8A start=55@56057:7424:33241 yaw=0xC488 place=67@5:31232:-1408:22016,68@5:31232:-1408:22016,87@5:31232:-1408:22016,88@5:31232:-1408:22016,91@5:31232:-1408:22016,92@5:31232:-1408:22016 ;;
    at)         level=$AT_LEVEL id=$AT_ID start=$AT_START yaw=$AT_YAW trigger=${AT_TRIGGER:-} place=${AT_PLACE:-} ;;   # anywhere, from a tool
    colosseum-pool) level=LEVEL5 id=LVL_TR1_5 start=4@79360:-256:40448 yaw=0x4000 ;;
    colosseum-arena) level=LEVEL5 id=LVL_TR1_5 start=65@41472:-768:49664 yaw=0x6B62 ;;
    colosseum-pits) level=LEVEL5 id=LVL_TR1_5 start=63@43520:-768:44032 yaw=0x0C84 ;;
    colosseum-spikes) level=LEVEL5 id=LVL_TR1_5 start=66@49197:-768:54697 yaw=0xDC16 ;;
    bear)       level=LEVEL1 id=LVL_TR1_1 start=17@16896:6656:60928 yaw=0xA000 trigger=30 ;;
esac
art=${OBJECT_ART:-0}
lab=${CRUNCH_LAB:-0} palette=${PS1_PALETTE:-1} lighting=${PS1_LIGHTING:-1}
export CRUNCH_LAB=$lab PS1_PALETTE=$palette PS1_LIGHTING=$lighting     # to make
# the room corners' light in steps of a level as make packs it (the Makefile's FINE_LIGHT, FINE_STEPS), which
# the game reads them in: the spot's level packed here too
fine=${FINE_LIGHT:-1} steps=$([ "${FINE_EIGHTHS:-0}" = 1 ] && echo 8 || echo 4)

# the game's files: this checkout's own, or the main one's
[ -d external_resources ] || ER=${ER:-$(python -I tools/maintree.py)/external_resources}
make levels OBJECT_ART=$art     # every level in that art, before the start's
FINE_LIGHT=$fine FINE_STEPS=$steps PS1_PALETTE=0 PS1_LIGHTING=0 LARA_START=$start START_TRIGGER=${trigger:-} ITEMS_AT=${place:-} CREATURES_AS=${creatures:-} TRIGGER_AT=${wake:-} OBJECT_ART=$art python -I tools/pack_level.py \
    ${ER:-external_resources}/disc/files/DATA $level build/data/$level.PKD \
    ${ER:-external_resources}/ps1/files/files/PSXDATA
# REMIX=1: the spot with the game's Lighting choice at Remix, the disc's second set of levels; without
# it at Original, the first set (the game's own start is Remix). Not PS1: a shell that isn't interactive
# drops PS1, its prompt, from what it's given. The third set, Remix with the crunch lab's room textures
# (the game's Anti-Crunch choice; START_ANTI_CRUNCH=1 starts on it), has the spot too
if [ "${REMIX:-0}" = 1 ]; then
    make build/data_ps1/$level.made build/data_anti/$level.made
    FINE_LIGHT=$fine FINE_STEPS=$steps LARA_START=$start START_TRIGGER=${trigger:-} ITEMS_AT=${place:-} CREATURES_AS=${creatures:-} TRIGGER_AT=${wake:-} python -I tools/pack_level.py \
        ${ER:-external_resources}/disc/files/DATA $level build/data_ps1/$level.PKD \
        ${ER:-external_resources}/ps1/files/files/PSXDATA
    CRUNCH_LAB=1 FINE_LIGHT=$fine FINE_STEPS=$steps LARA_START=$start START_TRIGGER=${trigger:-} ITEMS_AT=${place:-} CREATURES_AS=${creatures:-} TRIGGER_AT=${wake:-} python -I tools/pack_level.py \
        ${ER:-external_resources}/disc/files/DATA $level build/data_anti/$level.PKD \
        ${ER:-external_resources}/ps1/files/files/PSXDATA
fi
# SPOT_HUE=1, with REMIX=1: the spot in the fourth set too, and the start on it (the game's Multiply Light choice)
hue=
if [ "${REMIX:-0}${SPOT_HUE:-0}" = 11 ]; then
    hue="build/data_hue/$level.made"
    make $hue
    HUE_CURVE=ps1 FINE_LIGHT=$fine FINE_STEPS=$steps LARA_START=$start START_TRIGGER=${trigger:-} ITEMS_AT=${place:-} CREATURES_AS=${creatures:-} TRIGGER_AT=${wake:-} python -I tools/pack_hue.py \
        ${ER:-external_resources}/disc/files/DATA $level build/data_hue/$level.PKD \
        ${ER:-external_resources}/ps1/files/files/PSXDATA
fi
# RELEASE=1: the release's own program at the spot, no HW_LOG (no overlay, chords or boot log), for a level
# a debug build can't load (Tomb of Tihocan: its high RAM)
log=HW_LOG=1
[ "${RELEASE:-0}" = 1 ] && log=
sleep 1     # make compares seconds
touch build/data/$level.made
if [ "${MEASURE:-0}" = 1 ]; then
    # the release's own layout, measuring (tools/relmeasure.py): no test code, the boot taken to the level, Lara
    # turned to the spot's heading; the release's lighting (Remix) only
    [ "${REMIX:-0}" = 1 ] || { echo "hwtest.sh: MEASURE=1 needs REMIX=1 (the release starts at Remix)"; exit 1; }
    touch build/data_ps1/$level.made build/data_anti/$level.made $hue
    make disc MEASURE=1 MEASURE_LEVEL=$id MEASURE_YAW=$yaw OBJECT_ART=$art ${hue:+START_HUE=1}
    touch -d 2000-01-01 build/data_ps1/$level.made build/data_anti/$level.made $hue
elif [ "${REMIX:-0}" = 1 ]; then
    touch build/data_ps1/$level.made build/data_anti/$level.made $hue
    make disc START_LEVEL=$id START_YAW=$yaw $log OBJECT_ART=$art START_LIGHTING=1 ${hue:+START_HUE=1}
    touch -d 2000-01-01 build/data_ps1/$level.made build/data_anti/$level.made $hue
else
    make disc START_LEVEL=$id START_YAW=$yaw $log OBJECT_ART=$art START_LIGHTING=0
fi

# the level packed with the test's start dated older than what it is made
# from, so that no later build takes it for the game's
touch -d 2000-01-01 build/data/$level.made
