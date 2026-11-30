#!/bin/sh
# A disc for the lighting study: Caves from its start, the PlayStation's
# colours on everything (PS1_ART=1), the room textures as the disc has them
# (ROOM_ART=0), no floors on VDP2 (PLANES=0); kept as build/disc_NAME.
#
# The level is packed once (two minutes: the picture search) and kept in
# build/ps1art (build/ps1art_N with BASE_LIGHT=N, every colour as the
# PlayStation draws it under that light); REPACK=1 packs it again, after a
# change to the packer. PS1_LIGHT=1: the rooms' light the PlayStation's, to the
# nearest of the Saturn's 32 levels instead of the one below.
#
# usage: tools/lightdisc.sh NAME [make variables, e.g. UNLIT=1 FOV_SCALE_Y=14644]
set -e
cd "$(dirname "$0")/.."
name=${1:?usage: tools/lightdisc.sh NAME [make variables]}
shift

light=${PS1_LIGHT:-0}
unset PS1_LIGHT
base=${BASE_LIGHT:-}
unset BASE_LIGHT
make levels > build/lightdisc_levels.log 2>&1
kept=build/ps1art${base:+_$base}
if [ "$light" = 1 ]; then kept=${kept}_light; fi
if [ "${REPACK:-0}" = 1 ] || [ ! -f $kept/LEVEL1.PKD ]; then
    mkdir -p $kept
    PS1_LIGHT=$light BASE_LIGHT=$base PS1_ART=1 ROOM_ART=0 PLANES=0 python -I tools/pack_level.py external_resources/disc/files/DATA LEVEL1 \
        $kept/LEVEL1.PKD external_resources/ps1/files/files/PSXDATA
fi
cp $kept/LEVEL1.PKD $kept/LEVEL1.TEX $kept/LEVEL1.SUB $kept/LEVEL1.SFX $kept/LEVEL1.ITX $kept/LEVEL1.MSH \n   $kept/LEVEL1.PLC $kept/LEVEL1.PLN build/data/     # the last two empty: no floors on VDP2
sleep 1     # make compares seconds
touch build/data/LEVEL1.*
make disc START_LEVEL=LVL_TR1_1 "$@" > "build/lightdisc_$name.log" 2>&1
if grep -q "pack_level.py .* LEVEL1 " "build/lightdisc_$name.log"; then
    echo "make packed LEVEL1 again: the disc has the game's own art" >&2
    exit 1
fi
sh tools/snapshot.sh "$name"
# dated older than what it is made from, so that no later build takes it for the game's
touch -d 2000-01-01 build/data/LEVEL1.PKD
