# Tomb Raider Saturn: README.md has what the build needs and the steps.
#
#   make disc         $(BUILD)/disc/tomb.cue (our 0MAIN.BIN + the original audio tracks)
#   make extract-ps1  the PlayStation disc's data, for its sound samples (optional)
#   make ghidra       headless analysis of the original 0MAIN.BIN
#
# Toolchain, flags and output directory can be overridden, e.g.
#   make disc SH_BIN=... SH_PREFIX=sh-elf- OPT=-O2 BUILD=build/gcc9-O2

# On Windows, by OS or by make's own build: MSYS2's make can't see OS
WINDOWS := $(filter Windows_NT,$(OS))$(filter %msys %cygwin,$(MAKE_HOST))

# What the rules below take for granted, and fail without in ways that don't say so
ifeq ($(filter grouped-target,$(.FEATURES)),)
$(error GNU Make 4.3 or newer is needed, this is $(MAKE_VERSION): see README.md)
endif
ifdef WINDOWS
ifneq ($(shell sh -c "echo found"),found)
$(error No POSIX shell on PATH: run make from Git Bash, see README.md)
endif
endif

# python3 where there is no python (Debian, Ubuntu)
ifndef PY
PY := $(if $(shell command -v python 2>/dev/null),python,python3) -I
endif
# This machine's own settings (FFMPEG_DIR, ...), kept out of the repository
-include local.mk
GHIDRA  ?= C:/Users/albat/Documents/ghidra_12.0_PUBLIC_20251205/ghidra_12.0_PUBLIC
OPT     ?= -Os
BUILD   ?= build

# The main checkout, whose compiler, game files, packed levels (build/shared/levels, tools/sharelevel.py) and videos
# (build/fmv, tools/sharefmv.py; their track of a disc in build/shared, tools/mkdisc.py) every worktree uses: none needs
# copies of its own. Empty outside git; a folder of this checkout's own comes first.
MAIN_ROOT  := $(shell git rev-parse --path-format=absolute --git-common-dir 2>/dev/null | sed -n 's,/\.git$$,,p')
MAIN_BUILD := $(if $(MAIN_ROOT),$(MAIN_ROOT)/build)
MAINS       = $(if $(wildcard $(1)/.),$(1),$(if $(wildcard $(MAIN_ROOT)/$(1)/.),$(MAIN_ROOT)/$(1),$(1)))

# Pinned toolchain: GCC 14.2.0 sh2eb-elf, installed by tools/setup_toolchain.py.
TOOLCHAIN := $(call MAINS,toolchain)/gcc-14.2.0
SH_PREFIX ?= sh2eb-elf-
ifdef WINDOWS
SH_BIN  ?= $(TOOLCHAIN)/sh2eb-elf/bin
# make's MSYS2 and Cygwin builds keep PATH the POSIX way
PATHSEP := $(if $(filter %msys %cygwin,$(MAKE_HOST)),:,;)
else
UNAME   := $(shell uname -s)
ifeq ($(UNAME),Darwin)
SH_BIN  ?= $(TOOLCHAIN)/mac/sh2eb-elf/bin
else
SH_BIN  ?= $(TOOLCHAIN)/linux/sh2eb-elf/bin
endif
PATHSEP := :
endif

# The sound CPU's programs: GNU binutils for the 68000 (tools/setup_toolchain.py).
ifdef WINDOWS
M68K_PREFIX ?= $(call MAINS,toolchain)/m68k/m68k-apple-macos-
else ifeq ($(UNAME),Darwin)
M68K_PREFIX ?= m68k-elf-
else
M68K_PREFIX ?= m68k-linux-gnu-
endif

# Tools are found through PATH (cc1.exe also loads its DLLs from there).
export PATH := $(abspath $(SH_BIN))$(PATHSEP)$(PATH)

CC      := $(SH_PREFIX)gcc
CXX     := $(SH_PREFIX)g++
OBJCOPY := $(SH_PREFIX)objcopy
# -ffunction-sections: saturn.ld places the hot functions first, in a fixed
# order; with -fdata-sections the linker drops what nothing uses (--gc-sections)
CFLAGS  := -m2 -mb $(OPT) -Wall -D__SATURN__ -Isaturn -Iopenlara -Irenderer -I$(BUILD)/gen -ffunction-sections -fdata-sections
ifdef START_LEVEL
CFLAGS  += -DSTART_LEVEL=$(START_LEVEL)   # testing
endif
# The look, three switches that combine (tools/pack_level.py):
#   CRUNCH_LAB=1    the room textures with the crunch lab's rework, in every level file
#   PS1_PALETTE=0   the game's Lighting choice at PS1 keeps the Saturn's palette
#   PS1_LIGHTING=0  ... and the Saturn's light levels
# The Lighting choice at Saturn has neither of the last two; with both 0 the disc has no choice.
CRUNCH_LAB ?= 0
PS1_PALETTE ?= 1
PS1_LIGHTING ?= 1
CFLAGS  += -DPS1_LIGHTING=$(PS1_LIGHTING)
ifdef START_LIGHTING
CFLAGS  += -DSTART_LIGHTING=$(START_LIGHTING)     # testing: the Lighting choice at the start, 0 Original, 1 Remix
endif
ifdef START_ANTI_CRUNCH
CFLAGS  += -DSTART_ANTI_CRUNCH=$(START_ANTI_CRUNCH)     # testing: the Anti-Crunch choice at the start, 0 Off, 1 On
endif
# PAL_SPEED: the game on a PAL Saturn (50 Hz): full, its own speed at 25 frames a second, every fifth of them two
# ticks on; slow, a tick a frame, 17% slow and even (saturn/main.cpp pairTicks). Nothing to a 60 Hz Saturn.
PAL_SPEED ?= full
ifeq ($(PAL_SPEED),slow)
CFLAGS  += -DPAL_SLOW
else ifneq ($(PAL_SPEED),full)
$(error PAL_SPEED is full or slow, not $(PAL_SPEED))
endif

# PAL_BLEND: at that full speed each PAL frame is drawn between the last two ticks (saturn/tween.h), and the pads are
# read a field later; 0 leaves both out. Nothing to a 60 Hz Saturn.
PAL_BLEND ?= 1
ifeq ($(PAL_BLEND),1)
CFLAGS  += -DPAL_BLEND
endif

# HUE_ROWS=1: the experimental Multiply Light choice under Remix (openlara/common.h gHueWanted), its code and a
# fourth and fifth set of levels (build/data_hue, build/data_both); 0 leaves them out,
# and the program is as if it had never been there
HUE_ROWS ?= 1
ifeq ($(HUE_ROWS),1)
CFLAGS  += -DHUE_ROWS -Wa,--defsym,HUE_ROWS=1
ifdef START_HUE
CFLAGS  += -DSTART_HUE=$(START_HUE)       # testing: the Multiply Light choice at the start, 0 Off, 1 On
endif
endif
ifdef START_TALL
CFLAGS  += -DSTART_TALL=$(START_TALL)     # testing: the Resolution choice at the start, 1 the 240 lines
endif
ifdef START_YAW
CFLAGS  += -DSTART_YAW=$(START_YAW)       # testing: Lara's heading at the start
endif
ifdef CAMERA_AT
CFLAGS  += -DCAMERA_AT=$(CAMERA_AT)       # testing: the camera held at room,x,y,z,pitch,heading (the overlay's cam row)
endif
ifdef SHIMMER_ONE_IN
CFLAGS  += -DSHIMMER_ONE_IN=$(SHIMMER_ONE_IN)    # testing: water's shimmers this dense
endif
ifdef SAMPLE_HEARTBEAT
CFLAGS  += -DSAMPLE_HEARTBEAT   # testing, with a sample replay: a row of where the game is, every 10 times round
endif
ifdef NO_LEVEL_STARTS
CFLAGS  += -DNO_LEVEL_STARTS    # the release: no level starts at the title's Start Game (tools/levelstarts.py)
endif
ifdef SAVE_SPOT
CFLAGS  += -DSAVE_SPOT  # testing: a replay's takeover saves the game to the system memory's spot file (os.cpp)
endif
ifdef FOG_LINE
CFLAGS  += -DFOG_LINE=$(FOG_LINE)   # testing: every level's draw distance (saturn/render.cpp drawFar); 20480 retail's
endif
ifdef WALK_CHECK
CFLAGS  += -DWALK_CHECK -Wa,--defsym,WALK_CHECK=1   # testing: the rooms walked deep first too, the two compared (rooms.cpp gWalkCheck)
endif
ifdef HOLD_ITEMS
CFLAGS  += -DHOLD_ITEMS # testing: no item but Lara and the effects moves, so that two discs at a spot (LOAD_SPOT) draw one scene
endif
ifdef LOAD_SPOT
CFLAGS  += -DLOAD_SPOT  # testing: the boot loads the spot file's game (with START_LEVEL: that level first)
endif
ifdef DEBUG_BUILD
# the disc builder's debug build: START+R flies as in a FLY=1 build, the Graphics item has rows for Invincible (off at
# first) and Show FPS, and Start Game lists every level (without NO_LEVEL_STARTS)
CFLAGS  += -DTEST_FLY -DDEBUG_ROWS
endif
ifdef FLY
CFLAGS  += -DTEST_FLY    # testing: Lara invincible from the start, and flying through doors and objects on and off at START+R (common.h FLY_TEST, main.cpp flyInputTop)
endif
ifdef STREAM
# testing: the room block's bytes, the bytes copied a walk and the walks a room is kept (renderer/roomstream.h),
# as STREAM=bytes,step,keep
comma := ,
CFLAGS  += -DROOM_STREAM_BYTES=$(word 1,$(subst $(comma), ,$(STREAM))) -DROOM_STREAM_STEP=$(word 2,$(subst $(comma), ,$(STREAM))) -DROOM_STREAM_KEEP=$(word 3,$(subst $(comma), ,$(STREAM)))
endif
ifdef HW_NO_ENEMIES
CFLAGS  += -DHW_NO_ENEMIES    # testing: no enemy ever wakes, to walk a level in peace
endif
ifdef DEMO_CHECK
CFLAGS  += -DDEMO_CHECK     # testing: each tick of the attract demos against the original's, on screen
endif
ifdef HW_LOOK
CFLAGS  += -DHW_LOOK=$(HW_LOOK) -DHW_LOOK_FOR=$(HW_LOOK_FOR)    # testing, with HW_LOG: look held with these keys for so many frames, then frozen
endif
ifdef HW_BENCH_AT
CFLAGS  += -DHW_BENCH_AT=$(HW_BENCH_AT)    # testing, with HW_LOG: the bench page (its table and the master's profile) by itself after this many frames
endif
ifeq ($(OBJECT_CAP16),1)
CFLAGS  += -DOBJECT_CAP16    # testing (issue 398): objects' shades no more than 16 steps down, no darkened tables
endif
ifdef HW_TRACE_AT
CFLAGS  += -DHW_TRACE_AT=$(HW_TRACE_AT)    # testing, with HW_LOG: the trace's playback by itself after this many frames
endif
ifdef HW_LOG
CFLAGS  += -DHW_LOG     # testing on hardware: the boot log, stats, measurements and frame trace on screen
endif
# Remix's room light (issue 398): each room corner's light in quarters of a level (FINE_EIGHTHS=1: eighths),
# moved where shadows fall across a face so it lies nearest the PlayStation's picture; near faces' pieces
# shaded as the whole face. FINE_LIGHT=0: whole levels, as before.
FINE_LIGHT ?= 1
FINE_STEPS := $(if $(FINE_EIGHTHS),8,4)
ifeq ($(FINE_EIGHTHS),1)
CFLAGS  += -DFINE_EIGHTHS -Wa,--defsym,FINE_EIGHTHS=1
endif
ifeq ($(FINE_COMPACT),1)
CFLAGS  += -DFINE_COMPACT -Wa,--defsym,FINE_COMPACT=1  # trial (issue 398), with FINE_LIGHT: the room shades the face stage reads a byte of steps an entry, the dark half only
endif
ifeq ($(FINE_LIGHT),1)
CFLAGS  += -DFINE_LIGHT -Wa,--defsym,FINE_LIGHT=1
endif
ifeq ($(SPLIT_TOGGLE),1)
CFLAGS  += -DSPLIT_TOGGLE -Wa,--defsym,SPLIT_TOGGLE=1  # testing (issue 398): the pad's C turns near faces' splitting off and on, in place of the guns
endif
ifeq ($(SLIVER_TOGGLE),1)
CFLAGS  += -DSLIVER_TOGGLE  # testing: the pad's C turns the slivers drawn as two triangles off and on, in place of the guns
endif
ifdef SLIVERS
CFLAGS  += -DSLIVERS=$(SLIVERS)  # testing: the levels whose slivers are, a bit a LVL_TR1 number (0: none)
endif
ifeq ($(DEEP_STATS),1)
CFLAGS  += -DDEEP_STATS
endif
ifeq ($(VRAM_STUDY),1)
CFLAGS  += -DVRAM_STUDY  # testing (issue 435, tools/vramstudy.py): each frame's VDP1 VRAM use in a ring, the shaded copies in every level
endif
ifeq ($(NO_OBJECT_REBASE),1)
CFLAGS  += -DNO_OBJECT_REBASE  # testing (issue 398): objects shaded the old way, for a side by side
endif
ifeq ($(NO_HAND_CURVES),1)
CFLAGS  += -DNO_HAND_CURVES  # testing (issue 398): every room texture on its own curve
endif
ifeq ($(NO_REBASE),1)
CFLAGS  += -DNO_REBASE  # testing (issue 398): room faces shaded the old way, for a side by side
endif
ifdef SYNC_TEST
CFLAGS  += -DSYNC_TEST  # testing, with HW_LOG: the CPUs' synchronisation test at boot (synctest.cpp)
endif
ifdef STEPWISE
CFLAGS  += -DSTEPWISE   # tools/stepwise.py's builds: who made which commands
endif
ifdef DEPTH_STUDY
# tools/depthstudy.py's builds: each face's corners' depths kept beside its command, and who made which commands
CFLAGS  += -DDEPTH_STUDY -DSTEPWISE -Wa,--defsym,DEPTH_STUDY=1
endif
ifdef VOID_VIEW
CFLAGS  += -DVOID_VIEW  # testing: what nothing draws in the scene shows magenta
endif
ifdef FMV_SKIP_AT
CFLAGS  += -DFMV_SKIP_AT=$(FMV_SKIP_AT)    # testing: every video skipped so many vertical blanks in, as if START were pressed
endif
ifdef REPLAY
CFLAGS  += -DTICK_REPLAY    # testing: the pad from REPLAY (tools/replay.py), a tick a frame, as the host runs
endif
ifdef PERF_SOAK
CFLAGS  += -DPERF_SOAK      # testing: each frame's spare time counted for the level (saturn/main.cpp, tools/perfsoak.py)
endif
ifdef SOUND_BENCH
CFLAGS  += -DSOUND_BENCH    # testing, with HW_LOG: the sound CPU's decoding speed at boot (sound.cpp)
endif
# The game's video player, chosen when it's compiled, one to a build: the PlayStation's videos re-encoded
# (saturn/fmvplay.cpp, FMV_PS1) where the PlayStation disc (PS1TRACK) is there, the retail disc's own
# (saturn/fmv.cpp) without it, or with FMV=saturn. Encoding them needs ffmpeg (on the PATH, or in
# FFMPEG_DIR): make stops without it, and never falls back to the retail videos on its own.
FMV     ?= ps1
ER      := $(call MAINS,external_resources)
PS1TRACK ?= $(ER)/ps1/Tomb Raider (USA) (Rev 1) (Track 01).bin
FFMPEG  := $(if $(FFMPEG_DIR),$(FFMPEG_DIR)/ffmpeg,ffmpeg)
HAVE_PS1 := $(shell test -f "$(PS1TRACK)" && echo yes)
FMV_PS1 := $(if $(filter saturn,$(FMV)),,$(HAVE_PS1))
ifneq ($(FMV_PS1),)
CFLAGS  += -DFMV_PS1
endif
# -fno-lifetime-dse: OpenLara sets ItemObj fields and then placement-news the
# subclass over them (ItemObj::init); the constructors read those fields.
CXXFLAGS := $(CFLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
	-fno-asynchronous-unwind-tables -fno-lifetime-dse -Wno-class-memaccess
LDFLAGS := -nostdlib -T saturn/saturn.ld -Wl,--no-warn-rwx-segments -Wl,--gc-sections
ifdef DRAW_CODE_AT
LDFLAGS += -Wl,--defsym=DRAW_CODE_AT=$(DRAW_CODE_AT)   # testing: the per-draw C's place in the cache (saturn.ld)
endif

# sources compiled with -O2 in place of $(OPT) (touch them when it changes):
# the renderer's, as the lab measures it; the game's logic in main.cpp
# would overflow high work RAM
O2_SRC  ?= saturn/render.cpp openlara/common.cpp $(filter-out renderer/blocks.cpp,$(wildcard renderer/*.cpp))
$(patsubst %,$(BUILD)/obj/%.o,$(O2_SRC)): CXXFLAGS := $(subst $(OPT),-O2,$(CXXFLAGS))

ORIG    := $(ER)/tomb_raider_usa
TRACK1  := $(ORIG)/Tomb Raider (USA) (Track 01).bin
ORIGCUE := $(ORIG)/Tomb Raider (USA).cue
DISC    := $(ER)/disc
MAIN    := $(DISC)/files/0MAIN.BIN
GH_OUT  := build/ghidra

# The game: every platform source plus the OpenLara core and the renderer
GAME_SRC := $(wildcard saturn/*.c saturn/*.cpp saturn/*.s) openlara/common.cpp \
	$(wildcard renderer/*.cpp renderer/*.s)
ifeq ($(FMV_PS1),)
GAME_SRC := $(filter-out saturn/fmvplay.cpp saturn/cinepak.cpp,$(GAME_SRC))
endif
# MEASURE=1: the release's layout with the frame's numbers summed and shown at the end of a window
# (saturn/measure/measure.cpp, tools/relmeasure.py, tools/hwtest.sh); a release build otherwise, no START_LEVEL
ifeq ($(MEASURE),1)
, := ,
GAME_SRC += saturn/measure/measure.cpp
LDFLAGS += -Wl,--wrap=vblankInHandler -Wl,--wrap=_Z10fmvPicturePKcii -Wl,--wrap=_Z7fmvPlayPKcb
# MEASURE_PAD=1|2|3|4|5|6|7|8: the pad held for her (measure.cpp kPad), the window from MEASURE_FROM; MEASURE_TALL=0|1: the lines
LDFLAGS += $(if $(MEASURE_PAD),-Wl$(,)--wrap=_Z10padButtonsv)
endif

DISC_TXT := ABS.TXT=disc/ABS.TXT BIB.TXT=disc/BIB.TXT CPY.TXT=disc/CPY.TXT

# $(call DISC_RULE,dir,extra entries[,form2 file]): dir/disc/tomb.cue holding dir/0MAIN.BIN, and a last
# track of the form2 file's bytes in Mode 2 Form 2 sectors if one is given
# (its files' list goes by a file: with two sets of levels it is too long for a Windows command line)
# (a packed level or the videos may be links, whose dates say nothing: a disc goes by LEVEL.made and FMVPACK/made)
LEVEL_FILES := $(foreach x,PKD TEX SUB SFX ITX MSH PLC PLN,build/data%.$(x))
BY_MARKER    = $(sort $(patsubst $(FMVPACK)/INDEX.BIN,$(FMVPACK)/made,$(patsubst $(FMVPACK)/FMV.TRK,$(FMVPACK)/made,\
	$(filter-out $(LEVEL_FILES),$(1)))) $(addsuffix .made,$(basename $(filter $(LEVEL_FILES),$(1)))))
define DISC_RULE
$(if $(strip $(2)),$$(shell mkdir -p $(1))$$(file >$(1)/disc_files.txt,$(2)))
$(1)/disc/tomb.cue: $(1)/0MAIN.BIN $(wildcard disc/*) tools/mkdisc.py $(DISC)/filelist.txt $(call BY_MARKER,$(foreach e,$(2),$(lastword $(subst =, ,$(e)))) $(3))
	@$$(PY) tools/housekeep.py check --over $(1)/disc
	$$(PY) tools/mkdisc.py $(if $(findstring HUEDATA/,$(2)),--data-sectors $(GAME_DATA_SECTORS)) --ip $(DISC)/IP.BIN --cue "$(ORIGCUE)" --out $(1)/disc --name tomb \
		$(if $(3),--form2 $(3) $(if $(MAIN_BUILD),--share "$(MAIN_BUILD)/shared")) 0MAIN.BIN=$(1)/0MAIN.BIN $(DISC_TXT) $(if $(strip $(2)),@$(1)/disc_files.txt)
	-@$$(PY) tools/housekeep.py --if-due
endef

# The flags compiled with, in a file rewritten when they change, which every
# object depends on: a build with other testing flags compiles everything.
FLAGS_FILE := $(BUILD)/gen/flags.txt
$(shell mkdir -p $(BUILD)/gen && echo '$(CXXFLAGS)' | cmp -s - $(FLAGS_FILE) || echo '$(CXXFLAGS)' > $(FLAGS_FILE))

# The build's commit, for the crash screen (crash.cpp), in a header rewritten when it changes
BUILD_ID := $(shell git describe --always --dirty --abbrev=7 2>/dev/null || echo unknown)
$(shell echo '#define BUILD_ID "$(BUILD_ID)"' | cmp -s - $(BUILD)/gen/buildid.h || echo '#define BUILD_ID "$(BUILD_ID)"' > $(BUILD)/gen/buildid.h)
$(BUILD)/obj/saturn/crash.cpp.o: $(BUILD)/gen/buildid.h

# SCU DSP programs, assembled into headers (tools/dspasm.py): saturn/NAME.dsp,
# and those renderer/gen_NAME.py writes, to NAME_dsp.h holding NAME_dsp[]
DSP_HEADERS := $(patsubst saturn/%.dsp,$(BUILD)/gen/%_dsp.h,$(wildcard saturn/*.dsp)) \
	$(patsubst renderer/gen_%.py,$(BUILD)/gen/%_dsp.h,$(wildcard renderer/gen_*.py))
# The sound CPU's programs, assembled into headers (tools/m68kasm.py):
# saturn/NAME.68k to NAME_m68k.h holding NAME_m68k[]
M68K_HEADERS := $(patsubst saturn/%.68k,$(BUILD)/gen/%_m68k.h,$(wildcard saturn/*.68k))
# draw order hints (tools/depth_hints.py): saturn/depth_hints.txt; solid boxes
# (tools/occluders.py): saturn/occluders.txt
HEADERS := $(wildcard saturn/*.h openlara/*.h openlara/*/*.h renderer/*.h) $(DSP_HEADERS) $(M68K_HEADERS) \
	$(BUILD)/gen/depth_hints.h $(BUILD)/gen/occluders.h $(FLAGS_FILE)

.PHONY: all disc levels dspbench vdp1bench fogcard huecard copybench fmvbench cpkbench cdbench lossbench playbench lab extract extract-ps1 ghidra check-toolchain check-python

# keep intermediate files (0MAIN.BIN) produced through pattern rules
.SECONDARY:

all: disc

# GCC on Windows can't open a path of 260 characters or more, and calls the file
# missing: the deepest header the build includes, as GCC names it, must fit.
GCC_DEEPEST := $(abspath $(SH_BIN))/../lib/gcc/sh-elf/14.2.0/../../../../sh-elf/include/c++/14.2.0/bits/stl_iterator_base_types.h

check-toolchain:
	@test -d "$(SH_BIN)" || { echo "No SH toolchain at $(SH_BIN): run python tools/setup_toolchain.py"; exit 1; }
ifdef WINDOWS
	@p='$(GCC_DEEPEST)'; test $${#p} -lt 260 || { echo "This checkout's path is too long for GCC on Windows: move it to one of 130 characters or fewer (README.md)"; exit 1; }
endif

check-python:
	@$(PY) -c "import numpy, scipy, PIL" 2>/dev/null || { echo "$(PY) can't import numpy, scipy and PIL: activate the virtual environment that has them (README.md)"; exit 1; }

$(BUILD)/obj/%.c.o: %.c $(HEADERS) | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/obj/%.cpp.o: %.cpp $(HEADERS) | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(BUILD)/obj/%.s.o: %.s $(FLAGS_FILE) renderer/resfix.inc | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/gen/%_dsp.h: saturn/%.dsp tools/dspasm.py
	@mkdir -p $(@D)
	$(PY) tools/dspasm.py $< $@ $*_dsp

$(BUILD)/gen/%.dsp: renderer/gen_%.py
	@mkdir -p $(@D)
	$(PY) $< $@

$(BUILD)/gen/%_dsp.h: $(BUILD)/gen/%.dsp tools/dspasm.py
	$(PY) tools/dspasm.py $< $@ $*_dsp

$(BUILD)/gen/%_m68k.h: saturn/%.68k tools/m68kasm.py
	@mkdir -p $(@D)
	$(PY) tools/m68kasm.py $< $@ $*_m68k $(M68K_PREFIX)

$(BUILD)/gen/depth_hints.h: saturn/depth_hints.txt tools/depth_hints.py tools/trsat.py saturn/planes.txt
	@mkdir -p $(@D)
	$(PY) tools/depth_hints.py $< $@ $(DISC)/files/DATA saturn/planes.txt

$(BUILD)/gen/occluders.h: saturn/occluders.txt tools/occluders.py
	@mkdir -p $(@D)
	$(PY) tools/occluders.py $< $@

# make REPLAY=FILE: the tick replay compiled into main.cpp (tools/replay.py)
ifdef REPLAY
$(BUILD)/gen/replay.h: $(REPLAY) tools/replay.py
	@mkdir -p $(@D)
	$(PY) tools/replay.py $< $@

$(BUILD)/obj/saturn/main.cpp.o: $(BUILD)/gen/replay.h
endif

%/0MAIN.BIN: %/0MAIN.elf
	$(OBJCOPY) -O binary $< $@

ifeq ($(MEASURE),1)
MEASURE_LEVEL ?= LVL_TR1_1
# the spot's level and heading, written when they change, so a build directory used at another spot remakes what
# depends on them (FLAGS_FILE's way)
MEASURE_SPOT := $(MEASURE_LEVEL) $(MEASURE_YAW) $(MEASURE_PAD) $(MEASURE_TALL) $(MEASURE_FROM) $(MEASURE_X) $(MEASURE_Z) $(MEASURE_Z2) $(MEASURE_NODRAW) $(MEASURE_LOOK) $(MEASURE_RING)
MEASURE_FILE := $(BUILD)/gen/measure_spot.txt
$(shell mkdir -p $(BUILD)/gen && echo '$(MEASURE_SPOT)' | cmp -s - $(MEASURE_FILE) || echo '$(MEASURE_SPOT)' > $(MEASURE_FILE))
$(BUILD)/gen/measure_probe.h: saturn/measure/probe.cpp $(HEADERS) $(MEASURE_FILE) | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(CXXFLAGS) -DMEASURE_LEVEL=$(MEASURE_LEVEL) -S -o $(@D)/measure_probe.s $<
	$(PY) tools/relmeasure.py probe $(@D)/measure_probe.s $@
$(BUILD)/obj/saturn/measure/measure.cpp.o: $(BUILD)/gen/measure_probe.h $(MEASURE_FILE)
$(BUILD)/obj/saturn/measure/measure.cpp.o: CXXFLAGS += $(foreach v,YAW PAD TALL FROM X Z Z2 NODRAW LOOK RING,$(if $(MEASURE_$(v)),-DMEASURE_$(v)=$(MEASURE_$(v))))
endif
$(BUILD)/0MAIN.elf: $(patsubst %,$(BUILD)/obj/%.o,$(GAME_SRC)) saturn/saturn.ld
	$(CXX) $(CXXFLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc
	$(if $(HW_BENCH_AT),NM=$(abspath $(SH_BIN))/$(SH_PREFIX)nm $(PY) tools/profile_regions.py $@)

# Levels packed from the original disc's DATA files (tools/pack_level.py),
# with sound samples from the PlayStation version's levels where they have
# them (external_resources/ps1: the PlayStation disc extracted; optional)
PS1OUT  := $(ER)/ps1/files
PSXDATA := $(PS1OUT)/files/PSXDATA
LEVELS  := TITLE GYM LEVEL1 LEVEL2 LEVEL3A LEVEL3B LEVEL4 LEVEL5 LEVEL6 LEVEL7A LEVEL7B \
           LEVEL8A LEVEL8B LEVEL8C LEVEL10A LEVEL10B LEVEL10C CUT1 CUT2 CUT3 CUT4
GAME_DISC := $(foreach l,$(LEVELS),$(foreach e,PKD TEX SUB SFX ITX MSH,DATA/$(l).$(e)=build/data/$(l).$(e)))
# a floor and ceiling on VDP2 (tools/planepack.py), where saturn/planes.txt names the level
PLANE_LEVELS := $(shell grep -o '^LEVEL[0-9A-Z]*' saturn/planes.txt)
GAME_DISC += $(foreach l,$(PLANE_LEVELS),$(foreach e,PLC PLN,DATA/$(l).$(e)=build/data/$(l).$(e)))
# the levels a second time, for the game's Lighting choice (build/data_ps1, below)
ifneq ($(wildcard $(PSXDATA)/*.PSX),)
ifneq ($(PS1_PALETTE)$(PS1_LIGHTING),00)
GAME_DISC += $(foreach l,$(LEVELS),$(foreach e,PKD TEX SUB ITX MSH,PS1DATA/$(l).$(e)=build/data_ps1/$(l).$(e)))
GAME_DISC += $(foreach l,$(PLANE_LEVELS),$(foreach e,PLC PLN,PS1DATA/$(l).$(e)=build/data_ps1/$(l).$(e)))
# and a third time with the crunch lab's room textures, for the game's Anti-Crunch choice under Remix
# (build/data_anti, below), unless every set has them already
ifneq ($(CRUNCH_LAB),1)
GAME_DISC += $(foreach l,$(LEVELS),$(foreach e,PKD TEX SUB ITX MSH,ANTIDATA/$(l).$(e)=build/data_anti/$(l).$(e)))
GAME_DISC += $(foreach l,$(PLANE_LEVELS),$(foreach e,PLC PLN,ANTIDATA/$(l).$(e)=build/data_anti/$(l).$(e)))
endif
# and a fourth time on hue rows, for its Multiply Light choice under Remix (build/data_hue, below)
ifeq ($(HUE_ROWS)$(PS1_PALETTE)$(PS1_LIGHTING),111)
GAME_DISC += $(foreach l,$(LEVELS),$(foreach e,PKD TEX SUB ITX MSH,HUEDATA/$(l).$(e)=build/data_hue/$(l).$(e)))
GAME_DISC += $(foreach l,$(PLANE_LEVELS),$(foreach e,PLC PLN,HUEDATA/$(l).$(e)=build/data_hue/$(l).$(e)))
# and a fifth time with both, for the two choices together (build/data_both, below)
ifneq ($(CRUNCH_LAB),1)
GAME_DISC += $(foreach l,$(LEVELS),$(foreach e,PKD TEX SUB ITX MSH,BOTHDATA/$(l).$(e)=build/data_both/$(l).$(e)))
GAME_DISC += $(foreach l,$(PLANE_LEVELS),$(foreach e,PLC PLN,BOTHDATA/$(l).$(e)=build/data_both/$(l).$(e)))
endif
# the data track these five sets need, not mkdisc.py's own length: with the retail videos in it, or without
GAME_DATA_SECTORS := $(if $(FMV_PS1),62000,137000)
endif
endif
endif
# the title and loading pictures (saturn/screen.h)
PICTURES := USATIT USAOPT GYM224 AZTEC224 GREEK224 EGYPT224 ATLAN224 EIDOS224 CRED224 ENDPG224
GAME_DISC += $(foreach p,$(PICTURES),BINDATA/$(p).BIN=$(DISC)/files/BINDATA/$(p).BIN)
# the PlayStation's "THE END", before the credits
PS1_END := $(PS1OUT)/files/DELDATA/END.RAW
ifneq ($(wildcard $(PS1_END)),)
GAME_DISC += BINDATA/THEEND.BIN=build/pictures/THEEND.BIN
endif
build/pictures/THEEND.BIN: $(PS1_END) tools/ps1picture.py
	@mkdir -p $(@D)
	$(PY) tools/ps1picture.py "$<" $@
# the attract demos' pad input (openlara/game.h)
DEMOS := LEVEL2 LEVEL3A
GAME_DISC += $(foreach d,$(DEMOS),DEMODATA/$(d).DEM=$(DISC)/files/DEMODATA/$(d).DEM)
# the level starts the title's Start Game offers, as the playtest bot reached each level (tools/levelstarts.py)
ifndef NO_LEVEL_STARTS
GAME_DISC += DATA/STARTS.DAT=build/data/STARTS.DAT
endif
build/data/STARTS.DAT: saturn/levelstarts.txt tools/levelstarts.py
	@mkdir -p $(@D)
	$(PY) tools/levelstarts.py pack $< $@
# the original's videos (saturn/fmv.h)
VIDEOS := CORELOGO CAFE MANSION SNOW LIFT VISION CANYON PYRAMID PRISON END
GAME_DISC += $(if $(FMV_PS1),,$(foreach v,$(VIDEOS),FMV/$(v).CPK=$(DISC)/files/FMV/$(v).CPK))

# OBJECT_ART=1: the meshes' textures reworked as the rooms' are (a test
# build); build/data/object_art holds the setting, so the levels are packed
# again when it changes
OBJECT_ART ?= 0
$(shell mkdir -p build/data && (echo $(OBJECT_ART) | cmp -s - build/data/object_art || echo $(OBJECT_ART) > build/data/object_art))
# Each set of levels keeps the switches it was packed with (the file switches in its folder) and
# is packed again when they change.
$(shell (echo $(CRUNCH_LAB) $(FINE_LIGHT) $(FINE_STEPS) | cmp -s - build/data/switches || echo $(CRUNCH_LAB) $(FINE_LIGHT) $(FINE_STEPS) > build/data/switches))
$(shell mkdir -p build/data_ps1 && (echo $(CRUNCH_LAB) $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) | cmp -s - build/data_ps1/switches || echo $(CRUNCH_LAB) $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) > build/data_ps1/switches))
$(shell mkdir -p build/data_anti && (echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) | cmp -s - build/data_anti/switches || echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) > build/data_anti/switches))
ifeq ($(HUE_ROWS),1)
$(shell mkdir -p build/data_hue && (echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) | cmp -s - build/data_hue/switches || echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) > build/data_hue/switches))
$(shell mkdir -p build/data_both && (echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) | cmp -s - build/data_both/switches || echo $(PS1_PALETTE) $(PS1_LIGHTING) $(FINE_LIGHT) $(FINE_STEPS) > build/data_both/switches))
endif
# Each level keeps its own line of saturn/planes.txt (build/planes/<level>, empty if it has none) and is packed
# again when that line changes, not another level's. A line seen for the first time takes the file's date.
# Only the levels planes.txt names are packed again for a change to tools/planepack.py.
$(shell mkdir -p build/planes && for l in $(LEVELS); do f=build/planes/$$l; if [ -f $$f ]; then grep "^$$l " saturn/planes.txt | cmp -s - $$f || grep "^$$l " saturn/planes.txt > $$f; else grep "^$$l " saturn/planes.txt > $$f; touch -r saturn/planes.txt $$f; fi; done)

# and only for a change to render.cpp's one table that tools/itemtables.py reads
$(shell sed -n '/kObjectCurve\[PS1_BASE + 1\] = {/,/}/p' saturn/render.cpp > build/planes/object_curve.new; \
	cmp -s build/planes/object_curve.new build/planes/object_curve || cp build/planes/object_curve.new build/planes/object_curve)
# and for the numbers tools/pack_level.py takes from the headers (header_number), not for all else in those
$(shell grep -hE '^#define +(DETAIL_SLOT_SIZE|DETAIL_MIN_FULL_SLOTS|DETAIL_MIP_SLOTS|SHIMMER_VRAM_BYTES|SHADE_TABLE_SIZE)[^A-Z0-9_]' \
	renderer/types.h saturn/detail.h renderer/faces.h > build/planes/header_numbers.new; \
	cmp -s build/planes/header_numbers.new build/planes/header_numbers || cp build/planes/header_numbers.new build/planes/header_numbers)

levels: $(foreach l,$(LEVELS),build/data/$(l).made)

# $(call PACK,set[,tools/ program in pack_level.py's place]): $* packed into build/SET, or linked to if any checkout has packed the same (tools/sharelevel.py)
PACK = $(PY) $(if $(MAIN_BUILD),tools/sharelevel.py $(if $(2),--packer $(2)) "$(MAIN_BUILD)/shared/levels" build/$(1)/$*.PKD $(DISC)/files/DATA $(PSXDATA) $(ER) \
	$(filter-out FORCE,$^),tools/$(or $(2),pack_level.py) $(DISC)/files/DATA $* build/$(1)/$*.PKD $(PSXDATA) && touch $@)
# a level's files gone, its marker left: packed again
FORCE:
build/data/%.PKD: | build/data/%.made ;
build/data_ps1/%.PKD: | build/data_ps1/%.made ;
build/data_anti/%.PKD: | build/data_anti/%.made ;
build/data_hue/%.PKD: | build/data_hue/%.made ;
build/data_both/%.PKD: | build/data_both/%.made ;

# A level is packed again when one of its own mesh edits changes (tools/mesh_edits/<level>/, tools/trsat.py):
# the level's name is known only as the rule is used, hence the second expansion.
.SECONDEXPANSION:

build/data/%.made: $$(if $$(wildcard build/data/$$*.PKD),,FORCE) \
		tools/pack_level.py tools/ps1art.py tools/lightfix.py tools/itemtables.py tools/texart.py tools/diet.py tools/trsat.py tools/trpsx.py tools/sfx.py tools/meshstore.py \
		tools/facepack.py tools/faceorder.py tools/faceorder.txt tools/ringorder.py tools/ringorder.txt tools/crystalart.py tools/viewfaces.py tools/waterline.py tools/links.py $$(if $$(filter $$*,$(PLANE_LEVELS)),tools/planepack.py) build/planes/$$* $$(wildcard saturn/plane_paint/$$*.txt) $$(wildcard saturn/wall_cuts/$$*.txt) $$(wildcard saturn/view_faces/$$*.txt) $$(wildcard saturn/face_splits/$$*.txt) $$(wildcard saturn/static_trims/$$*.txt) $$(wildcard saturn/static_cuts/$$*.txt) $$(wildcard saturn/face_depths/$$*.txt) $$(wildcard saturn/static_parts/$$*.txt) $$(wildcard saturn/wall_fixes/$$*.txt) $$(wildcard saturn/no_fast/$$*.txt) $$(wildcard saturn/mips/$$*.txt saturn/mips/$$*/*.png) $$(wildcard saturn/ps1_gaps/$$*.txt) $(wildcard saturn/ps1_gaps/LARA.txt) $$(wildcard tools/mesh_edits/$$*/*.json) \
		openlara/common.h saturn/vram.h saturn/sound.h build/planes/header_numbers $(DISC)/filelist.txt $(wildcard $(PSXDATA)/*.PSX) \
		build/data/object_art build/data/switches | check-python
	FINE_LIGHT=$(FINE_LIGHT) FINE_STEPS=$(FINE_STEPS) OBJECT_ART=$(OBJECT_ART) CRUNCH_LAB=$(CRUNCH_LAB) PS1_PALETTE=0 PS1_LIGHTING=0 $(call PACK,data)

# The levels a second time with the PlayStation's palette and light (PS1_PALETTE, PS1_LIGHTING),
# where its levels are there: all but their sound, which is the same. A level's hand-placed lights
# (saturn/lights/<level>.json, tools/lightfix.py) go on that light. The game's Lighting choice,
# on its Gamma item, is between the two sets (saturn/os.cpp).
build/data_ps1/%.made: $$(if $$(wildcard build/data_ps1/$$*.PKD),,FORCE) \
		tools/pack_level.py tools/ps1art.py tools/texart.py tools/diet.py tools/trsat.py tools/trpsx.py tools/sfx.py tools/meshstore.py \
		tools/facepack.py tools/faceorder.py tools/faceorder.txt tools/ringorder.py tools/ringorder.txt tools/crystalart.py tools/viewfaces.py tools/waterline.py tools/links.py $$(if $$(filter $$*,$(PLANE_LEVELS)),tools/planepack.py) build/planes/$$* $$(wildcard saturn/plane_paint/$$*.txt) $$(wildcard saturn/wall_cuts/$$*.txt) $$(wildcard saturn/view_faces/$$*.txt) $$(wildcard saturn/face_splits/$$*.txt) $$(wildcard saturn/static_trims/$$*.txt) $$(wildcard saturn/static_cuts/$$*.txt) $$(wildcard saturn/face_depths/$$*.txt) $$(wildcard saturn/static_parts/$$*.txt) $$(wildcard saturn/wall_fixes/$$*.txt) $$(wildcard saturn/no_fast/$$*.txt) $$(wildcard saturn/mips/$$*.txt saturn/mips/$$*/*.png) $$(wildcard saturn/ps1_gaps/$$*.txt) $(wildcard saturn/ps1_gaps/LARA.txt) $$(wildcard tools/mesh_edits/$$*/*.json) \
		tools/lightfix.py tools/cornerfit.py $$(wildcard saturn/lights/$$*.json) \
		tools/itemtables.py build/planes/object_curve $$(wildcard saturn/item_lights/$$*.txt) \
		openlara/common.h saturn/vram.h saturn/sound.h build/planes/header_numbers $(DISC)/filelist.txt $(wildcard $(PSXDATA)/*.PSX) \
		build/data_ps1/switches | check-python
	FINE_LIGHT=$(FINE_LIGHT) FINE_STEPS=$(FINE_STEPS) CRUNCH_LAB=$(CRUNCH_LAB) PS1_PALETTE=$(PS1_PALETTE) PS1_LIGHTING=$(PS1_LIGHTING) $(call PACK,data_ps1)

# The second set again with the crunch lab's room textures (CRUNCH_LAB=1, tools/texart.py): the game's
# Anti-Crunch choice, on its Gamma item under Lighting at Remix (saturn/os.cpp). Each file is the size of
# the second set's, so a level takes the same RAM and VRAM either way.
build/data_anti/%.made: $$(if $$(wildcard build/data_anti/$$*.PKD),,FORCE) \
		tools/pack_level.py tools/ps1art.py tools/texart.py tools/diet.py tools/trsat.py tools/trpsx.py tools/sfx.py tools/meshstore.py \
		tools/facepack.py tools/faceorder.py tools/faceorder.txt tools/ringorder.py tools/ringorder.txt tools/crystalart.py tools/viewfaces.py tools/waterline.py tools/links.py $$(if $$(filter $$*,$(PLANE_LEVELS)),tools/planepack.py) build/planes/$$* $$(wildcard saturn/plane_paint/$$*.txt) $$(wildcard saturn/wall_cuts/$$*.txt) $$(wildcard saturn/view_faces/$$*.txt) $$(wildcard saturn/face_splits/$$*.txt) $$(wildcard saturn/static_trims/$$*.txt) $$(wildcard saturn/static_cuts/$$*.txt) $$(wildcard saturn/face_depths/$$*.txt) $$(wildcard saturn/static_parts/$$*.txt) $$(wildcard saturn/wall_fixes/$$*.txt) $$(wildcard saturn/no_fast/$$*.txt) $$(wildcard saturn/mips/$$*.txt saturn/mips/$$*/*.png) $$(wildcard saturn/ps1_gaps/$$*.txt) $(wildcard saturn/ps1_gaps/LARA.txt) $$(wildcard tools/mesh_edits/$$*/*.json) \
		tools/lightfix.py tools/cornerfit.py $$(wildcard saturn/lights/$$*.json) \
		tools/itemtables.py build/planes/object_curve $$(wildcard saturn/item_lights/$$*.txt) \
		openlara/common.h saturn/vram.h saturn/sound.h build/planes/header_numbers $(DISC)/filelist.txt $(wildcard $(PSXDATA)/*.PSX) \
		build/data_anti/switches | check-python
	FINE_LIGHT=$(FINE_LIGHT) FINE_STEPS=$(FINE_STEPS) CRUNCH_LAB=1 PS1_PALETTE=$(PS1_PALETTE) PS1_LIGHTING=$(PS1_LIGHTING) $(call PACK,data_anti)

# The second set again on hue rows (tools/pack_hue.py, tools/huerows.py): its Multiply Light choice, under
# Anti-Crunch. More of VDP1's memory and 15.4 KB of high work RAM than the second set, in every level.
build/data_hue/%.made: $$(if $$(wildcard build/data_hue/$$*.PKD),,FORCE) \
		tools/pack_hue.py tools/huerows.py tools/planehue.py tools/planepack.py tools/pack_level.py tools/ps1art.py tools/texart.py tools/diet.py tools/trsat.py tools/trpsx.py tools/sfx.py tools/meshstore.py \
		tools/facepack.py tools/faceorder.py tools/faceorder.txt tools/ringorder.py tools/ringorder.txt tools/crystalart.py tools/viewfaces.py tools/waterline.py tools/links.py build/planes/$$* $$(wildcard saturn/plane_paint/$$*.txt) $$(wildcard saturn/wall_cuts/$$*.txt) $$(wildcard saturn/view_faces/$$*.txt) $$(wildcard saturn/face_splits/$$*.txt) $$(wildcard saturn/static_trims/$$*.txt) $$(wildcard saturn/static_cuts/$$*.txt) $$(wildcard saturn/face_depths/$$*.txt) $$(wildcard saturn/static_parts/$$*.txt) $$(wildcard saturn/wall_fixes/$$*.txt) $$(wildcard saturn/no_fast/$$*.txt) $$(wildcard saturn/mips/$$*.txt saturn/mips/$$*/*.png) $$(wildcard saturn/ps1_gaps/$$*.txt) $(wildcard saturn/ps1_gaps/LARA.txt) $$(wildcard tools/mesh_edits/$$*/*.json) \
		tools/lightfix.py tools/cornerfit.py $$(wildcard saturn/lights/$$*.json) \
		tools/itemtables.py build/planes/object_curve $$(wildcard saturn/item_lights/$$*.txt) \
		openlara/common.h saturn/vram.h saturn/sound.h build/planes/header_numbers $(DISC)/filelist.txt $(wildcard $(PSXDATA)/*.PSX) \
		build/data_hue/switches | check-python
	FINE_LIGHT=$(FINE_LIGHT) FINE_STEPS=$(FINE_STEPS) CRUNCH_LAB=0 HUE_CURVE=ps1 PS1_PALETTE=$(PS1_PALETTE) PS1_LIGHTING=$(PS1_LIGHTING) $(call PACK,data_hue,pack_hue.py)

# Both of those: the room textures of the third set, on hue rows, for the two choices together.
build/data_both/%.made: $$(if $$(wildcard build/data_both/$$*.PKD),,FORCE) \
		tools/pack_hue.py tools/huerows.py tools/planehue.py tools/planepack.py tools/pack_level.py tools/ps1art.py tools/texart.py tools/diet.py tools/trsat.py tools/trpsx.py tools/sfx.py tools/meshstore.py \
		tools/facepack.py tools/faceorder.py tools/faceorder.txt tools/ringorder.py tools/ringorder.txt tools/crystalart.py tools/viewfaces.py tools/waterline.py tools/links.py build/planes/$$* $$(wildcard saturn/plane_paint/$$*.txt) $$(wildcard saturn/wall_cuts/$$*.txt) $$(wildcard saturn/view_faces/$$*.txt) $$(wildcard saturn/face_splits/$$*.txt) $$(wildcard saturn/static_trims/$$*.txt) $$(wildcard saturn/static_cuts/$$*.txt) $$(wildcard saturn/face_depths/$$*.txt) $$(wildcard saturn/static_parts/$$*.txt) $$(wildcard saturn/wall_fixes/$$*.txt) $$(wildcard saturn/no_fast/$$*.txt) $$(wildcard saturn/mips/$$*.txt saturn/mips/$$*/*.png) $$(wildcard saturn/ps1_gaps/$$*.txt) $(wildcard saturn/ps1_gaps/LARA.txt) $$(wildcard tools/mesh_edits/$$*/*.json) \
		tools/lightfix.py tools/cornerfit.py $$(wildcard saturn/lights/$$*.json) \
		tools/itemtables.py build/planes/object_curve $$(wildcard saturn/item_lights/$$*.txt) \
		openlara/common.h saturn/vram.h saturn/sound.h build/planes/header_numbers $(DISC)/filelist.txt $(wildcard $(PSXDATA)/*.PSX) \
		build/data_both/switches | check-python
	FINE_LIGHT=$(FINE_LIGHT) FINE_STEPS=$(FINE_STEPS) CRUNCH_LAB=1 HUE_CURVE=ps1 PS1_PALETTE=$(PS1_PALETTE) PS1_LIGHTING=$(PS1_LIGHTING) $(call PACK,data_both,pack_hue.py)

# The PlayStation's videos re-encoded for the Saturn (tools/fmvpack.py, docs/ps1-fmv.md), built when the
# PlayStation disc (PS1TRACK) and ffmpeg (on the PATH, or in FFMPEG_DIR) are there: a Form 2 track after the
# audio tracks that the game plays them from (saturn/fmv.cpp), and its index. Without them the disc has the
# retail videos alone. The first build encodes every video at every setting (about 15 minutes on 16 cores);
# later ones reuse the encodes in FMVPACK/cache.
FMVPACK ?= build/fmv
ifneq ($(FMV_PS1),)
GAME_FMV       := FMV/INDEX.BIN=$(FMVPACK)/INDEX.BIN
GAME_FMV_TRACK := $(FMVPACK)/FMV.TRK
endif

# A worktree whose video tools are the main checkout's links to the main checkout's videos instead.
FMV_TOOLS := tools/fmvpack.py tools/cinepak.py tools/fmvplan.py tools/lossless.py tools/mdec.py
$(FMVPACK)/made: $(FMV_TOOLS) $(if $(wildcard $(FMVPACK)/FMV.TRK),,FORCE) | check-python
	@$(PY) tools/sharefmv.py link "$(or $(MAIN_BUILD),build)/fmv" $(FMVPACK) $(FMV_TOOLS) || { \
	"$(FFMPEG)" -version >/dev/null 2>&1 || { echo "error: the PlayStation's videos need ffmpeg, on the PATH or in FFMPEG_DIR (README.md); FMV=saturn builds with the retail videos"; exit 1; }; \
	$(PY) tools/sharefmv.py own $(FMVPACK) && \
	$(PY) -I tools/fmvpack.py build "$(PS1TRACK)" $(DISC)/files/FMV $(FMVPACK) $(if $(FFMPEG_DIR),--ffmpeg "$(FFMPEG_DIR)") && \
	$(PY) tools/sharefmv.py done $(FMVPACK) $(FMV_TOOLS); }
$(FMVPACK)/FMV.TRK $(FMVPACK)/INDEX.BIN: | $(FMVPACK)/made ;

disc: $(BUILD)/disc/tomb.cue
	$(if $(wildcard $(PSXDATA)/*.PSX),,@echo "Note: this disc has the retail Saturn sound samples. For the PlayStation's: make extract-ps1 (README.md)")
	$(if $(FMV_PS1),,@echo "Note: this disc has the retail videos$(if $(HAVE_PS1), (FMV=saturn),: the PlayStation's need its disc, see README.md)")
$(eval $(call DISC_RULE,$(BUILD),$(GAME_DISC) $(GAME_FMV),$(GAME_FMV_TRACK)))

# The SCU DSP benchmark (dspbench/bench.cpp): a program of its own, on a disc
# of its own: make dspbench
BENCH := build/dspbench
BENCH_SRC := $(wildcard dspbench/*.cpp dspbench/*.s) saturn/font.cpp saturn/dsp.cpp lab/gamemeshxform.s
BENCH_DSP := $(patsubst dspbench/%.dsp,$(BENCH)/gen/%_dsp.h,$(wildcard dspbench/*.dsp))
# and those dspbench/gen_NAME.py writes
BENCH_DSP += $(patsubst dspbench/gen_%.py,$(BENCH)/gen/%_dsp.h,$(wildcard dspbench/gen_*.py))
BENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(BENCH)/gen -ffunction-sections
BENCH_CXXFLAGS := $(BENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
	-fno-asynchronous-unwind-tables

$(BENCH)/obj/%.cpp.o: %.cpp $(wildcard dspbench/*.h) saturn/hw.h saturn/dsp.h saturn/font.h $(BENCH_DSP) | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(BENCH_CXXFLAGS) -c $< -o $@

$(BENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(BENCH_FLAGS) -c $< -o $@

$(BENCH)/gen/%_dsp.h: dspbench/%.dsp tools/dspasm.py
	@mkdir -p $(@D)
	$(PY) tools/dspasm.py $< $@ $*_dsp

$(BENCH)/gen/%.dsp: dspbench/gen_%.py dspbench/dspsched.py
	@mkdir -p $(@D)
	$(PY) $< $@

$(BENCH)/gen/meshlight2nodma.dsp: dspbench/meshlight2.dsp

$(BENCH)/gen/%_dsp.h: $(BENCH)/gen/%.dsp tools/dspasm.py
	$(PY) tools/dspasm.py $< $@ $*_dsp

$(BENCH)/0MAIN.elf: $(patsubst %,$(BENCH)/obj/%.o,$(BENCH_SRC)) saturn/saturn.ld
	$(CXX) $(BENCH_CXXFLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

dspbench: $(BENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(BENCH),))

# VDP1's frame buffer change timed (vdp1bench/bench.cpp): a program of its
# own, on a disc of its own, on the DSP benchmark's start-up: make vdp1bench
V1BENCH := build/vdp1bench
V1BENCH_SRC := vdp1bench/bench.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp
V1BENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -ffunction-sections

$(V1BENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(V1BENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
		-fno-asynchronous-unwind-tables -c $< -o $@

$(V1BENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(V1BENCH_FLAGS) -c $< -o $@

$(V1BENCH)/0MAIN.elf: $(patsubst %,$(V1BENCH)/obj/%.o,$(V1BENCH_SRC)) saturn/saturn.ld
	$(CXX) $(V1BENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

vdp1bench: $(V1BENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(V1BENCH),))

# The fog test card (fogcard/card.cpp, OPEN_ISSUES 398): room textures under today's fog and fog to
# black by a darkened colour table, on VDP1. A program of its own, on a disc of its own, on the DSP
# benchmark's start-up: make fogcard. tools/fogcard.py packs the textures (not for the repository).
FOGCARD := build/fogcard
FOGCARD_SRC := fogcard/card.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp
FOGCARD_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(FOGCARD)/gen -ffunction-sections

$(FOGCARD)/gen/fogtex.h: tools/fogcard.py tools/pack_level.py tools/trsat.py
	$(PY) tools/fogcard.py $(DISC)/files/DATA $@

$(FOGCARD)/obj/fogcard/card.cpp.o: $(FOGCARD)/gen/fogtex.h

$(FOGCARD)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(FOGCARD_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit 		-fno-asynchronous-unwind-tables -c $< -o $@

$(FOGCARD)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(FOGCARD_FLAGS) -c $< -o $@

$(FOGCARD)/0MAIN.elf: $(patsubst %,$(FOGCARD)/obj/%.o,$(FOGCARD_SRC)) saturn/saturn.ld
	$(CXX) $(FOGCARD_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

fogcard: $(FOGCARD)/disc/tomb.cue
$(eval $(call DISC_RULE,$(FOGCARD),))

# The hue rows test card (fogcard/huecard.cpp, tools/huerows.py): room textures as today, as the
# PlayStation, and under hue rows with CRAM at 5 and 8 bits a channel; floors at coarser light steps.
# A program of its own, on a disc of its own: make huecard. tools/huecard.py packs its data.
HUECARD := build/huecard
HUECARD_SRC := fogcard/huecard.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp
HUECARD_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(HUECARD)/gen -ffunction-sections

$(HUECARD)/gen/huetex.h: tools/huecard.py tools/huerows.py tools/pack_level.py tools/planepack.py tools/trsat.py
	$(PY) tools/huecard.py $(DISC)/files/DATA $(PSXDATA) $@

$(HUECARD)/obj/fogcard/huecard.cpp.o: $(HUECARD)/gen/huetex.h

$(HUECARD)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(HUECARD_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit 		-fno-asynchronous-unwind-tables -c $< -o $@

$(HUECARD)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(HUECARD_FLAGS) -c $< -o $@

$(HUECARD)/0MAIN.elf: $(patsubst %,$(HUECARD)/obj/%.o,$(HUECARD_SRC)) saturn/saturn.ld
	$(CXX) $(HUECARD_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

huecard: $(HUECARD)/disc/tomb.cue
$(eval $(call DISC_RULE,$(HUECARD),))

# What a copy from low to high work RAM costs (copybench/bench.cpp): a program of its own, on a disc of
# its own, on the DSP benchmark's start-up and its DMA loop: make copybench
COPYBENCH := build/copybench
COPYBENCH_SRC := copybench/bench.cpp copybench/copy.s dspbench/platform.cpp dspbench/crt0.s dspbench/kernels.s \
	saturn/font.cpp saturn/dsp.cpp
COPYBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(BENCH)/gen -ffunction-sections

$(COPYBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/dsp.h saturn/font.h $(BENCH)/gen/dma_dsp.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(COPYBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
		-fno-asynchronous-unwind-tables -c $< -o $@

$(COPYBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(COPYBENCH_FLAGS) -c $< -o $@

$(COPYBENCH)/0MAIN.elf: $(patsubst %,$(COPYBENCH)/obj/%.o,$(COPYBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(COPYBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

copybench: $(COPYBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(COPYBENCH),))

# What the Saturn can do for the PlayStation's videos (fmvbench/bench.cpp, docs/ps1-fmv.md step 3): a
# program of its own, on a disc of its own, on the DSP benchmark's start-up: make fmvbench. With the
# PlayStation disc there (PS1TRACK), it decodes and times frames of its videos (saturn/mdec.cpp), packed
# into build/fmvbench/gen/fmvframes.h (not for the repository).
FMVBENCH := build/fmvbench
FMVBENCH_SRC := fmvbench/bench.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp saturn/mdec.cpp \
	saturn/mdecidct.s saturn/mdeccolour.s saturn/mdecparse.s saturn/dsp.cpp
FMVBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(FMVBENCH)/gen -ffunction-sections
FMVBENCH_FRAMES := CAFE:700 CANYON:600 CANYON:1500 PRISON:300 END:400 SNOW:900 LIFT:500 CORELOGO:60

$(FMVBENCH)/gen/fmvframes.stamp: tools/mdec.py
	@mkdir -p $(@D)
	@if [ -f "$(PS1TRACK)" ]; then $(PY) tools/mdec.py benchframes "$(PS1TRACK)" $(@D)/fmvframes.h $(FMVBENCH_FRAMES); \
	else rm -f $(@D)/fmvframes.h; echo "fmvbench: no PlayStation disc at PS1TRACK, decoding left out"; fi
	@touch $@

$(FMVBENCH)/gen/idct2.dsp: fmvbench/gen_idct2.py
	@mkdir -p $(@D)
	$(PY) $< $@

$(FMVBENCH)/gen/idct2_dsp.h: $(FMVBENCH)/gen/idct2.dsp tools/dspasm.py
	$(PY) tools/dspasm.py $< $@ idct2_dsp

$(FMVBENCH)/obj/fmvbench/bench.cpp.o: $(FMVBENCH)/gen/fmvframes.stamp $(FMVBENCH)/gen/idct2_dsp.h saturn/mdec.h \
	saturn/dsp.h
$(FMVBENCH)/obj/saturn/mdec.cpp.o: saturn/mdec.h

$(FMVBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(FMVBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
		-fno-asynchronous-unwind-tables -c $< -o $@

$(FMVBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(FMVBENCH_FLAGS) -c $< -o $@

$(FMVBENCH)/0MAIN.elf: $(patsubst %,$(FMVBENCH)/obj/%.o,$(FMVBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(FMVBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

fmvbench: $(FMVBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(FMVBENCH),))

# Cinepak in 24-bit on the Saturn (cpkbench/bench.cpp, docs/ps1-fmv.md "The other route"): a program of
# its own, on a disc of its own: make cpkbench. Needs the PlayStation disc (PS1TRACK) and ffmpeg
# (FFMPEG_DIR): tools/cinepak.py benchframes encodes its frames into build/cpkbench/gen/cpkframes.h.
CPKBENCH := build/cpkbench
CPKBENCH_SRC := cpkbench/bench.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp saturn/cinepak.cpp
CPKBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(CPKBENCH)/gen -ffunction-sections

$(CPKBENCH)/gen/cpkframes.h: tools/cinepak.py tools/mdec.py
	@mkdir -p $(@D)
	$(PY) tools/cinepak.py benchframes "$(PS1TRACK)" $@

$(CPKBENCH)/obj/cpkbench/bench.cpp.o: $(CPKBENCH)/gen/cpkframes.h saturn/cinepak.h
$(CPKBENCH)/obj/saturn/cinepak.cpp.o: saturn/cinepak.h

$(CPKBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(CPKBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
		-fno-asynchronous-unwind-tables -c $< -o $@

$(CPKBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(CPKBENCH_FLAGS) -c $< -o $@

$(CPKBENCH)/0MAIN.elf: $(patsubst %,$(CPKBENCH)/obj/%.o,$(CPKBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(CPKBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

cpkbench: $(CPKBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(CPKBENCH),))

# The CD drive measured (cdbench/bench.cpp, docs/ps1-fmv.md): a program of its own, on a disc of its own
# with test data from cdbench/gen_data.py on the data track and on a last, Mode 2 Form 2 track: make cdbench
CDBENCH := build/cdbench
CDBENCH_SRC := cdbench/bench.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp saturn/cd.cpp
CDBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -ffunction-sections

$(CDBENCH)/gen/STREAM.BIN: cdbench/gen_data.py
	@mkdir -p $(@D)
	$(PY) $< $(@D)

$(CDBENCH)/gen/FORM2.DAT: $(CDBENCH)/gen/STREAM.BIN

$(CDBENCH)/obj/cdbench/bench.cpp.o $(CDBENCH)/obj/saturn/cd.cpp.o: saturn/cd.h

$(CDBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(CDBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
		-fno-asynchronous-unwind-tables -c $< -o $@

$(CDBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(CDBENCH_FLAGS) -c $< -o $@

$(CDBENCH)/0MAIN.elf: $(patsubst %,$(CDBENCH)/obj/%.o,$(CDBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(CDBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

cdbench: $(CDBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(CDBENCH),STREAM.BIN=$(CDBENCH)/gen/STREAM.BIN,$(CDBENCH)/gen/FORM2.DAT))

# The FMVs' sound on the sound CPU (lossbench/bench.cpp, saturn/fmvsound.68k, docs/ps1-fmv.md): a program of
# its own, on a disc of its own: make lossbench. Needs ffmpeg (FFMPEG_DIR) for the retail disc's CANYON sound,
# which tools/lossless.py benchclip packs into build/lossbench/gen/clip.h.
LOSSBENCH := build/lossbench
LOSSBENCH_SRC := lossbench/bench.cpp dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp
LOSSBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(LOSSBENCH)/gen -ffunction-sections
LOSSBENCH_CLIP := $(ER)/disc/files/FMV/CANYON.CPK 121.7 8

$(LOSSBENCH)/gen/clip.h: tools/lossless.py
	@mkdir -p $(@D)
	$(PY) tools/lossless.py benchclip $(LOSSBENCH_CLIP) $@

$(LOSSBENCH)/gen/fmvsound_m68k.h: saturn/fmvsound.68k tools/m68kasm.py
	@mkdir -p $(@D)
	$(PY) tools/m68kasm.py $< $@ fmvsound $(M68K_PREFIX)

$(LOSSBENCH)/obj/lossbench/bench.cpp.o: $(LOSSBENCH)/gen/clip.h $(LOSSBENCH)/gen/fmvsound_m68k.h

$(LOSSBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(LOSSBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit 		-fno-asynchronous-unwind-tables -c $< -o $@

$(LOSSBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(LOSSBENCH_FLAGS) -c $< -o $@

$(LOSSBENCH)/0MAIN.elf: $(patsubst %,$(LOSSBENCH)/obj/%.o,$(LOSSBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(LOSSBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

lossbench: $(LOSSBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(LOSSBENCH),))

# The PlayStation's videos played from a bench disc (playbench/bench.cpp, saturn/fmvplay.cpp, docs/ps1-fmv.md
# step 2): make playbench [PLAY_VIDEO=NAME]. Plays tools/fmvpack.py's build (FMVPACK, as the game disc does:
# fmvpack.py build) from its Form 2 track.
PLAYBENCH := build/playbench
PLAYBENCH_SRC := playbench/bench.cpp playbench/irq.s dspbench/platform.cpp dspbench/crt0.s saturn/font.cpp 	saturn/cd.cpp saturn/cinepak.cpp saturn/fmvplay.cpp
PLAY_VIDEO ?= CANYON
PLAYBENCH_FLAGS := -m2 -mb -O2 -Wall -Idspbench -Isaturn -I$(PLAYBENCH)/gen -ffunction-sections -DVIDEO='"$(PLAY_VIDEO)"' \
	-DCPK_15BIT

$(PLAYBENCH)/gen/fmvsound_m68k.h: saturn/fmvsound.68k tools/m68kasm.py
	@mkdir -p $(@D)
	$(PY) tools/m68kasm.py $< $@ fmvsound_m68k $(M68K_PREFIX)

$(PLAYBENCH)/obj/saturn/fmvplay.cpp.o: $(PLAYBENCH)/gen/fmvsound_m68k.h saturn/fmvplay.h saturn/cinepak.h saturn/cd.h
$(PLAYBENCH)/obj/playbench/bench.cpp.o: saturn/fmvplay.h saturn/cd.h
$(PLAYBENCH)/obj/saturn/cinepak.cpp.o: saturn/cinepak.h

$(PLAYBENCH)/obj/%.cpp.o: %.cpp dspbench/platform.h saturn/hw.h saturn/font.h | check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(PLAYBENCH_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit 		-fno-asynchronous-unwind-tables -c $< -o $@

$(PLAYBENCH)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(PLAYBENCH_FLAGS) -c $< -o $@

$(PLAYBENCH)/0MAIN.elf: $(patsubst %,$(PLAYBENCH)/obj/%.o,$(PLAYBENCH_SRC)) saturn/saturn.ld
	$(CXX) $(PLAYBENCH_FLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

playbench: $(PLAYBENCH)/disc/tomb.cue
$(eval $(call DISC_RULE,$(PLAYBENCH),FMV/INDEX.BIN=$(FMVPACK)/INDEX.BIN,$(FMVPACK)/FMV.TRK))

# The clean-room renderer's lab (lab/lab.cpp): a program of its own, on a disc
# of its own with a captured frame (tools/capture.py) packed as its scene:
# make lab [LAB_SCENE=name of build/captures/name] [LAB=its build: tools/gauntlet.py's, one a scene]
LAB ?= build/lab
LAB_SCENE ?= ledge
LAB_SCENE_FILE := $(LAB)/$(shell echo $(LAB_SCENE) | tr a-z A-Z).SCN
LAB_SRC := $(wildcard renderer/*.cpp renderer/*.s lab/*.cpp lab/*.s) saturn/font.cpp saturn/cd.cpp saturn/dsp.cpp
# DSP programs renderer/gen_NAME.py writes, assembled into NAME_dsp.h; and the
# bench's v3 mesh program
LAB_DSP := $(patsubst renderer/gen_%.py,$(LAB)/gen/%_dsp.h,$(wildcard renderer/gen_*.py)) $(LAB)/gen/meshlight3_dsp.h
# -g: lines for profiles (tools/lab.py's trace), and the assembly's local
# labels kept, for the places inside its macros; the code is the same without
LAB_FLAGS := -m2 -mb -O2 -g -Wall -DRENDER_LAB -Wa,--defsym,RENDER_LAB=1 -Ilab -Irenderer -Isaturn -I$(LAB)/gen -ffunction-sections
LAB_CXXFLAGS := $(LAB_FLAGS) -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit \
	-fno-asynchronous-unwind-tables

$(LAB)/obj/%.cpp.o: %.cpp $(wildcard lab/*.h lab/*.inc renderer/*.h) saturn/hw.h saturn/font.h saturn/cd.h saturn/dsp.h $(LAB_DSP) \
		| check-toolchain
	@mkdir -p $(@D)
	$(CXX) $(LAB_CXXFLAGS) -c $< -o $@

# the game's pose, light, rooms seen and draw list, compiled as the game compiles
# draw.h and room.h (main.cpp, $(OPT))
$(LAB)/obj/lab/gamepose.cpp.o $(LAB)/obj/lab/gamelight.cpp.o $(LAB)/obj/lab/gamerooms.cpp.o $(LAB)/obj/lab/gamedraws.cpp.o: \
	LAB_CXXFLAGS := $(subst -O2,$(OPT),$(LAB_CXXFLAGS))

$(LAB)/gen/%.dsp: renderer/gen_%.py
	@mkdir -p $(@D)
	$(PY) $< $@

$(LAB)/gen/meshlight3.dsp: dspbench/gen_meshlight3.py
	@mkdir -p $(@D)
	$(PY) $< $@

$(LAB)/gen/%_dsp.h: $(LAB)/gen/%.dsp tools/dspasm.py
	$(PY) tools/dspasm.py $< $@ $*_dsp

$(LAB)/obj/%.s.o: %.s | check-toolchain
	@mkdir -p $(@D)
	$(CC) $(LAB_FLAGS) -Wa,--gdwarf-2 -Wa,-L -c $< -o $@

$(LAB)/0MAIN.elf: $(patsubst %,$(LAB)/obj/%.o,$(LAB_SRC)) saturn/saturn.ld
	$(CXX) $(LAB_CXXFLAGS) $(LDFLAGS) -Wl,-Map=$(@D)/0MAIN.map -o $@ $(filter %.o,$^) -lc -lgcc

$(LAB_SCENE_FILE): tools/labscene.py tools/capture.py tools/facepack.py tools/meshstore.py tools/posepack.py tools/roompack.py 		tools/drawpack.py \
		tools/gamelayout.py \
		openlara/common.h $(wildcard build/captures/$(LAB_SCENE)/*)
	@mkdir -p $(@D)
	$(PY) tools/labscene.py $(LAB_SCENE) $@

lab: $(LAB)/disc/tomb.cue
$(eval $(call DISC_RULE,$(LAB),SCENE.SCN=$(LAB_SCENE_FILE)))

# the scene chosen, in a file rewritten when it changes: the disc is remade
# for another scene older than it
LAB_SCENE_CHOICE := $(LAB)/scene.txt
$(shell mkdir -p $(LAB) && echo '$(LAB_SCENE)' | cmp -s - $(LAB_SCENE_CHOICE) || echo '$(LAB_SCENE)' > $(LAB_SCENE_CHOICE))
$(LAB)/disc/tomb.cue: $(LAB_SCENE_CHOICE)

extract: $(DISC)/filelist.txt

# The original disc's files, which the disc rule lists, come with its extraction
$(DISC)/files/%: | $(DISC)/filelist.txt ;

$(DISC)/filelist.txt:
	$(PY) tools/extract_disc.py "$(TRACK1)" $(DISC)

extract-ps1: $(PS1OUT)/filelist.txt

$(PS1OUT)/filelist.txt:
	$(PY) tools/extract_disc.py "$(PS1TRACK)" $(PS1OUT)

# Headless Ghidra import + analysis of the original program, discovery of
# functions reached only through pointers, then export of functions.tsv,
# decomp.c and main.s to $(GH_OUT).
ghidra: $(GH_OUT)/functions.tsv

$(GH_OUT)/functions.tsv: $(DISC)/filelist.txt $(wildcard tools/ghidra/*.java)
	mkdir -p $(GH_OUT)/project
	"$(GHIDRA)/support/analyzeHeadless.bat" $(GH_OUT)/project TombRaider \
		-import $(MAIN) -overwrite \
		-loader BinaryLoader -loader-baseAddr 0x06004000 \
		-processor SuperH:BE:32:SH-2 \
		-scriptPath tools/ghidra \
		-preScript SaturnSetup.java \
		-postScript FindFunctions.java \
		-postScript ExportAll.java $(GH_OUT) \
		-log $(GH_OUT)/analyze.log
