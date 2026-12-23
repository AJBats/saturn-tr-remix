#!/bin/sh
# The host's logic (host/build.sh) with GCC's checks in it, every level's replay played through it: reads and
# writes past a table's end or of a function's variables after its return (address), and an index out of an
# array's bounds, overflows and bad shifts (undefined). What they said, each place once with its count:
#     sh host/sanitize.sh DATA REPLAY...        (WSL; DATA a folder of packed levels, a replay a level)
# A left shift of a negative value is what the Saturn does too, so it isn't listed. An address isn't checked
# inside the level's own data (low work RAM), which is one block to it.
set -e
cd "$(dirname "$0")/.."
OUT=${HOST_OUT:-build/host_san}
DATA=$1; shift
mkdir -p $OUT/said
CXX=${CXX:-powerpc-linux-gnu-g++}
FLAGS="-g -O1 -w -D__SATURN__ -DTRS_HOST -fsigned-char -Iopenlara -Isaturn -Irenderer -Ihost
 -include host/host_platform.h
 -fno-rtti -fno-exceptions -fno-threadsafe-statics -fno-use-cxa-atexit -fno-lifetime-dse"
ADDRESS="-fsanitize=address -fsanitize-recover=address"
UNDEFINED="-fsanitize=bounds,shift,null,integer-divide-by-zero,signed-integer-overflow,bool,enum,return,unreachable"
$CXX $FLAGS $ADDRESS host/host.cpp openlara/common.cpp -static-libasan -latomic -o $OUT/address
$CXX $FLAGS $UNDEFINED host/host.cpp openlara/common.cpp -static-libubsan -latomic -o $OUT/undefined
export ASAN_OPTIONS=detect_leaks=0:halt_on_error=0 OUT DATA
for r in "$@"; do echo "address $r"; echo "undefined $r"; done | xargs -P 6 -L 1 sh -c '
    REPLAY=$1 EVERY=1000000 qemu-ppc -L /usr/powerpc-linux-gnu $OUT/$0 $DATA - 0 \
        > $OUT/said/$0_$(basename $1).out 2> $OUT/said/$0_$(basename $1).txt || echo "$0 $1: exit $?"'
echo "address:"
grep -h -A3 "ERROR: AddressSanitizer" $OUT/said/address_*.txt | grep "#[01] " | sed 's/0x[0-9a-f]* //' | sort | uniq -c | sort -rn
echo "undefined:"
grep -h "runtime error" $OUT/said/undefined_*.txt | grep -v "left shift of" | sed -E 's/-?[0-9]{4,}/N/g' | sort | uniq -c | sort -rn
