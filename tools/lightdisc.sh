#!/bin/sh
# A disc for the lighting study: Caves from its start, the PlayStation's
# colours on everything (PS1_ART=1), the room textures as the disc has them
# (ROOM_ART=0), no floors on VDP2 (PLANES=0); kept as build/disc_NAME.
#
# The level is packed once (two minutes: the picture search) and kept in
# build/ps1art; REPACK=1 packs it again, after a change to the packer.
#
# usage: tools/lightdisc.sh NAME [make variables, e.g. UNLIT=1 FOV_SCALE_Y=14644]
set -e
cd "$(dirname "$0")/.."
name=${1:?usage: tools/lightdisc.sh NAME [make variables]}
shift

make levels > build/lightdisc_levels.log 2>&1
if [ "${REPACK:-0}" = 1 ] || [ ! -f build/ps1art/LEVEL1.PKD ]; then
    mkdir -p build/ps1art
    PS1_ART=1 ROOM_ART=0 PLANES=0 python -I tools/pack_level.py external_resources/disc/files/DATA LEVEL1 \
        build/ps1art/LEVEL1.PKD external_resources/ps1/files/files/PSXDATA
fi
cp build/ps1art/LEVEL1.PKD build/ps1art/LEVEL1.TEX build/ps1art/LEVEL1.SUB build/ps1art/LEVEL1.SFX \
   build/ps1art/LEVEL1.ITX build/ps1art/LEVEL1.MSH build/data/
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
