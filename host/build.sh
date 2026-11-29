#!/bin/sh
# The game's logic alone, for a big-endian 32-bit host: PowerPC Linux under
# qemu-ppc (WSL: apt install g++-powerpc-linux-gnu qemu-user). Built as the
# Saturn build is (__SATURN__, the same structures, -Os for the game, -O2 for
# common.cpp), with the hardware left out (host/host.cpp).
# HOST_ITEMS=310 HOST_OUT=build/hostbig: room for retail's 100 effects in
# every level (OPEN_ISSUES 374), for retail checks past a full pool.
set -e
cd "$(dirname "$0")/.."
OUT=${HOST_OUT:-build/host}
mkdir -p $OUT
CXX=${CXX:-powerpc-linux-gnu-g++}
FLAGS="${HOST_DEBUG:+-g} ${HOST_ITEMS:+-DMAX_ITEMS=$HOST_ITEMS} -D__SATURN__ -DTRS_HOST -fsigned-char -Wall -Iopenlara -Isaturn -Irenderer -Ihost
 -include host/host_platform.h
 -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit -fno-lifetime-dse -Wno-class-memaccess -Wno-invalid-offsetof"
$CXX $FLAGS -Os -c host/host.cpp -o $OUT/host.o
$CXX $FLAGS -O2 -c openlara/common.cpp -o $OUT/common.o
$CXX -static $OUT/host.o $OUT/common.o -o $OUT/logic
