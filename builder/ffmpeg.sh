#!/bin/sh
# The ffmpeg the disc builder ships, for the PlayStation's videos (tools/fmvplanned.py): ffmpeg's own source with only
# the parts that takes, for Windows and Linux. Run once, in WSL, from the root of the tree:
#
#   wsl -d Ubuntu -e sh builder/ffmpeg.sh SOURCE.tar.xz NASM
#
# SOURCE.tar.xz is https://ffmpeg.org/releases/ffmpeg-7.0.2.tar.xz. NASM is an nasm, the toolchain's Windows one
# (toolchain/winlibs-i686/mingw32/bin/nasm.exe) too: ffmpeg without its assembly rounds colours another way, and the
# videos come out different from make's. Into build/ffmpeg: windows/ffmpeg.exe, linux/ffmpeg, COPYING.LGPLv2.1 and
# configure.txt (how each was configured). Nothing under the GPL or of another library is in it: LGPL 2.1 or later.
set -eu
SHA=8646515b638a3ad303e23af6a3587734447cb8fc0a0c064ecdb8e95c4fd8b389
SOURCE=$(realpath "$1")
NASM=$(realpath "$2")
OUT=$(pwd)/build/ffmpeg
WORK=$HOME/trs_release/ffmpeg
echo "$SHA  $SOURCE" | sha256sum -c -

PARTS="--disable-everything --disable-autodetect --disable-network --disable-doc --disable-debug
 --disable-ffplay --disable-ffprobe --disable-avdevice --disable-postproc --disable-swresample
 --enable-ffmpeg --enable-avfilter --enable-swscale
 --enable-protocol=file,pipe --enable-demuxer=str,rawvideo --enable-muxer=rawvideo
 --enable-decoder=mdec,rawvideo --enable-encoder=cinepak,rawvideo
 --enable-filter=crop,atadenoise,scale,format,null,buffer,buffersink"

rm -rf "$WORK"
mkdir -p "$WORK/bin" "$OUT"
printf '#!/bin/sh\nexec "%s" "$@"\n' "$NASM" > "$WORK/bin/nasm"
chmod +x "$WORK/bin/nasm"
PATH="$WORK/bin:$PATH"
build()     # name, program, configure's arguments
{
    mkdir -p "$WORK/$1" "$OUT/$1"
    tar xJf "$SOURCE" -C "$WORK/$1" --strip-components=1
    name=$1 program=$2
    shift 2
    cd "$WORK/$name"
    ./configure $PARTS "$@" > configure.out 2>&1 || { tail -20 configure.out ffbuild/config.log; exit 1; }
    make -j10 "$program" > make.out 2>&1 || { tail -30 make.out; exit 1; }
    cp "$program" "$OUT/$name/"
    echo "$name: ./configure" $PARTS "$@" > configure.line
    cp COPYING.LGPLv2.1 "$OUT/"
    grep -E '^License' configure.out
    ls -l "$OUT/$name/"
}
build linux ffmpeg --extra-ldflags=-static &
linux=$!
(build windows ffmpeg.exe --arch=x86_64 --target-os=mingw32 --cross-prefix=x86_64-w64-mingw32- --extra-ldflags=-static)
wait $linux
cat "$WORK/linux/configure.line" "$WORK/windows/configure.line" > "$OUT/configure.txt"
