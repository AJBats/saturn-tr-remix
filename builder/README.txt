Tomb Raider for the Sega Saturn: {release}
https://github.com/AJBats/saturn-tr-remix (branch {branch}, commit {commit})

A new engine for the 1996 Saturn Tomb Raider. This program builds the disc from
your own copy of the game. No game data comes with it. The disc you build holds the
game's data, so please don't share it.


WHAT YOU NEED

[windows]
- Windows 10 or 11, 64-bit.
[linux]
- Linux on a 64-bit PC (x86-64) with glibc 2.28 or newer: Ubuntu 20.04, Debian 10,
  Fedora 29 or later, or any current distribution.
- For the window, a desktop with a file dialog the builder can use: the desktop
  portal most desktops have, or zenity or kdialog. Without one, build from a
  terminal (below).
[both]
- A rip of the Saturn disc, the USA release (T-7910H): a .cue file with one .bin
  file a track, or a .zip of that. redumper, DiscImageCreator and most rippers make
  these. The disc you build starts on PAL Saturns too, but the European release
  won't work for building it: its levels are an earlier version.
- Optional: a rip of the PlayStation disc, the USA release (SLUS-00152), in the same
  form. It adds the PlayStation's sound effects, videos, colours and lighting. It was
  tested with the Rev 1 disc, and may refuse others.
- Free space: 1.5 GB while it builds, 3.5 GB with the PlayStation disc. The disc
  takes about 700 MB.


HOW TO USE IT

[windows]
1. Unzip this somewhere you can save files, like your Documents folder.
2. Run "Tomb Raider Saturn Builder.exe".
[linux]
1. Unpack this somewhere you can save files, like your home folder:
   tar xzf {archive}
2. Run tomb-raider-saturn-builder in its folder: double-click it, if your file
   manager runs programs, or from a terminal in that folder:
   ./tomb-raider-saturn-builder
[both]
3. Choose your Saturn disc's .cue (or .zip), and the PlayStation one if you have it.
4. Press BUILD THE DISC. The Saturn disc alone takes a minute or so. With the
   PlayStation disc it's about 20 minutes on a fast PC, and longer on a slow one.
5. The disc goes to a "Tomb Raider Saturn - {release}" folder next to the builder, as
   tomb.cue and its tracks. Play it in an emulator, or on a real Saturn with an ODE
   such as the Satiator.
[linux]


BUILDING FROM A TERMINAL (THE CLI PATCHER)

In the builder's folder:

  ./tomb-raider-saturn-builder --saturn "<Saturn .cue>" --ps1 "<PlayStation .cue>" --out "<folder>"

--ps1 is optional. A .zip of a rip works in place of its .cue. Add --debug for the
debug build.
[both]


IN THE GAME

The sunglasses, on the title screen and in the pause menu, are the Graphics options.
Up and down pick a row, left and right change it.

- Gamma.
- Shadows: Mesh, or Original for the Saturn's solid black.
- Resolution: the original's 224 lines, or 240. Not on PAL Saturns, which
  always show 256.

With the PlayStation disc there are also these. The next level you load has the
change, and it's saved with your game.

- Lighting: Original (the Saturn's) or Remix (the PlayStation's colours and light).
- Anti-Crunch: smoother room textures. Remix only.
- Multiply Light: light that works as the PlayStation's does. An experiment. Remix
  only. It can be on together with Anti-Crunch.


THE DEBUG BUILD

Tick "Debug build" for a second kind of disc, to look around or test with:

- Hold START and press R to fly, and again to land. Fly as you swim. You go through
  doors and objects, not walls. (START alone opens the inventory when you let go.)
- Graphics has two more rows: Invincible and Show FPS.
- Start Game lists every level.

Leave it unticked for the normal game.


IF IT WON'T START

[windows]
- "Windows protected your PC": the builder isn't signed. Click "More info", then
  "Run anyway".
- Some antivirus programs distrust programs made with PyInstaller, as this one is.
  Its source is in the repository (builder/), if you'd rather build it yourself.
[linux]
- "version `GLIBC_...' not found": your system is older than the builder supports.
- "couldn't connect to display": the window needs X11, or XWayland under Wayland.
  The terminal build needs neither.
- "Missing OS UI dependency, please use the CLI patcher.": your system has no file
  dialog the window can use. Build from a terminal instead (above).
[both]


NOTES

- Tested on a real NTSC Saturn with a Satiator, and in Mednafen. PAL Saturns have
  been tried only in Mednafen.
- OPEN_ISSUES.md in the repository lists the known problems. If you find another,
  please open an issue, with builder.log from the disc's folder if the builder
  stopped: https://github.com/AJBats/saturn-tr-remix/issues

The engine and this builder are GPL-3.0-only (LICENSE.txt). The source is in the
repository at the commit above. It builds on OpenLara (BSD-2-Clause, Timur Gagiev)
and libyaul (MIT, Israel Jacquez), and its creature AI and traps follow TR1X/TRX
(GPL-3, LostArtefacts). The videos are encoded with FFmpeg (LGPL 2.1). The licences
are in THIRD-PARTY-NOTICES.txt. Tomb Raider (c) Core Design / Eidos.
