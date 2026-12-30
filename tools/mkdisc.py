"""Build a Saturn disc image: an ISO9660 data track plus the original disc's
audio tracks.

usage: mkdisc.py --ip IP.BIN --cue ORIG.cue --out DIR --name NAME [--form2 FILE]
                 DISCPATH=SRCPATH [DISCPATH=SRCPATH ...]

The data track is written as 2048-byte sectors (MODE1/2048 in the cue), which
Mednafen reads directly. IP.BIN fills the 16-sector system area; the BIOS
boots the first file in the root directory, so name the program 0MAIN.BIN.
It is marked for the USA and Europe both (ip_areas).
Audio tracks are hard-linked next to the cue because Mednafen on Windows
does not follow '..' in cue FILE paths, or copied where a link can't reach
them (another drive).

--form2 FILE adds a last track after the audio: FILE's bytes in Mode 2 Form 2
sectors (2324 bytes of data each, the last padded with zeros), raw 2352-byte
sectors (MODE2/2352), as video CDs carry their pictures.

--share DIR keeps that track once for every disc on this drive: DIR holds it
under its SHA-1, and a disc gets a hard link to it. Without it each disc has
its own copy, 214 MB with the PlayStation's videos.
"""
import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import links  # noqa: E402
try:
    import housekeep
except ModuleNotFoundError:
    housekeep = None            # the player's disc builder (builder/release.py): no checkout to keep in order

SECTOR = 2048
SYSTEM_AREA = 16
# The data track's fixed size: the Satiator caches each disc's track layout
# (out.desc beside the cue), so a track that changed size would need that
# cache deleted before every hardware test. Raise it if the files outgrow it.
DATA_SECTORS = 112000
# With a Form 2 track (the PlayStation's videos) the retail videos are not in the data track, which
# is this long instead: the disc must still end before the security ring.
DATA_SECTORS_FORM2 = 40000
# The most a disc may run. The CD block's disc check reads the security ring from about sector
# 299,150 on; a real drive, MiSTer and the Fenrir answer a longer disc with its own sectors there,
# and the Saturn takes it for a music CD. Mednafen and the Satiator never run the check (the Daytona
# project's docs/ring_test.md, and its mkdisc.py's cap).
RING_CAP = 298000
DATE = (126, 10, 24, 0, 0, 0, 0)   # 2026-10-24, fixed for reproducible images
DATE_STR = b"2026102400000000\x00"


def both32(v):
    return struct.pack("<I", v) + struct.pack(">I", v)


def both16(v):
    return struct.pack("<H", v) + struct.pack(">H", v)


def padded(s, n):
    s = s.encode("ascii")
    assert len(s) <= n
    return s + b" " * (n - len(s))


def iso_key(name):
    base, _, ext = name.partition(".")
    return (base, ext)


def check_name(name, is_dir):
    pat = r"[A-Z0-9_]{1,8}" if is_dir else r"[A-Z0-9_]{1,8}\.[A-Z0-9_]{0,3}"
    if not re.fullmatch(pat, name):
        sys.exit(f"error: '{name}' is not an ISO9660 level 1 name")


class Dir:
    def __init__(self, name, parent):
        self.name = name
        self.parent = parent
        self.dirs = {}
        self.files = {}     # name -> source path
        self.lba = 0
        self.size = 0
        self.number = 0     # 1-based path table index


def dir_record(ident, lba, size, is_dir):
    ln = 33 + len(ident) + (1 - len(ident) % 2)
    rec = bytearray(ln)
    rec[0] = ln
    rec[2:10] = both32(lba)
    rec[10:18] = both32(size)
    rec[18:25] = bytes(DATE)
    rec[25] = 2 if is_dir else 0
    rec[28:32] = both16(1)
    rec[32] = len(ident)
    rec[33:33 + len(ident)] = ident
    return bytes(rec)


def dir_entries(d):
    """(ident, target, is_dir) for every record of directory d, in ISO order."""
    out = [(b"\x00", d, True), (b"\x01", d.parent or d, True)]
    names = [(n, True) for n in d.dirs] + [(n, False) for n in d.files]
    for name, is_dir in sorted(names, key=lambda e: iso_key(e[0])):
        if is_dir:
            out.append((name.encode(), d.dirs[name], True))
        else:
            out.append(((name + ";1").encode(), name, False))
    return out


def pack_records(records):
    """Lay records into sectors without letting any straddle a boundary."""
    out = bytearray()
    for rec in records:
        if len(out) // SECTOR != (len(out) + len(rec) - 1) // SECTOR:
            out += bytes(SECTOR - len(out) % SECTOR)
        out += rec
    return out


def sectors(n):
    return (n + SECTOR - 1) // SECTOR


RAW = 2352
FORM2_DATA = 2324
SYNC = b"\x00" + b"\xff" * 10 + b"\x00"
SUBHEADER = bytes([1, 0, 0x28, 0]) * 2     # file 1, channel 0, submode: Form 2 (0x20), data (0x08)


def _edc_table():
    t = []
    for i in range(256):
        e = i
        for _ in range(8):
            e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
        t.append(e)
    return np.array(t, np.uint32)


EDC_TABLE = _edc_table()


def edc(sectors):
    """The CD-ROM error detection code (ECMA-130 14.3) of each row, as stored: little-endian. All rows a byte at a time."""
    e = np.zeros(len(sectors), np.uint32)
    for column in np.ascontiguousarray(sectors.T):
        e = EDC_TABLE[(e ^ column) & 0xFF] ^ (e >> 8)
    return e.astype("<u4").view(np.uint8).reshape(-1, 4)


def bcd(v):
    return (v // 10) << 4 | v % 10


def form2_track(payload, first_lba):
    """payload in raw Mode 2 Form 2 sectors, the first at first_lba on the disc."""
    count = max(1, -(-len(payload) // FORM2_DATA))
    sectors = np.zeros((count, RAW), np.uint8)
    head, body = len(SYNC) + 4, len(SYNC) + 4 + len(SUBHEADER)
    sectors[:, :len(SYNC)] = np.frombuffer(SYNC, np.uint8)
    fads = first_lba + 150 + np.arange(count)
    for at, v in enumerate((fads // 4500, fads // 75 % 60, fads % 75)):
        sectors[:, len(SYNC) + at] = bcd(v)
    sectors[:, head - 1] = 2
    sectors[:, head:body] = np.frombuffer(SUBHEADER, np.uint8)
    data = np.frombuffer(payload, np.uint8)
    whole = len(data) // FORM2_DATA
    sectors[:whole, body:-4] = data[:whole * FORM2_DATA].reshape(-1, FORM2_DATA)
    sectors[whole:, body:body + len(data) - whole * FORM2_DATA] = data[whole * FORM2_DATA:]
    sectors[:, -4:] = edc(sectors[:, head:-4])
    return sectors.tobytes()


def same_bytes(path, data):
    return os.path.exists(path) and os.path.getsize(path) == len(data) and open(path, "rb").read() == data


def write_new(path, data):
    """data as a file of its own: other names of the file that was there keep the old bytes."""
    temp = f"{path}.{os.getpid()}.tmp"
    with open(temp, "wb") as f:
        f.write(data)
    links.put(temp, path)


def compress(path):
    """Has Windows keep the file compressed: 82 MB as about 31, a second's work. Every program reads it as before; a copy
    of it is an ordinary file."""
    if os.name == "nt":
        subprocess.run(["compact", "/c", "/exe:lzx", os.path.abspath(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def place_track(path, track, share):
    """track at path, as a link to the one copy in the folder share where that can be."""
    if share:
        try:
            os.makedirs(share, exist_ok=True)
            kept = os.path.join(share, f"track_{hashlib.sha1(track).hexdigest()}.bin")
            # (compared, not trusted)
            if not same_bytes(kept, track):
                write_new(kept, track)
            links.lock(kept)
            temp = f"{path}.{os.getpid()}.tmp"
            os.link(kept, temp)
            try:
                links.put(temp, path)
            except OSError:
                links.discard(temp)
                raise
            return
        except OSError:
            pass
    write_new(path, track)


# The areas a disc of ours boots in, as IP.BIN names them: a symbol each at 0x40, and from 0xE00, in the symbols'
# order, 32 bytes each: a branch past them and the text the BIOS compares.
AREAS = {b"U": b"For USA and CANADA.", b"E": b"For EUROPE."}
AREA_SYMBOLS, AREA_CODES, AREA_CODE, IP_SIZE = 0x40, 0xE00, 32, 0xE0


def ip_areas(ip):
    """IP.BIN for every area in AREAS, not only its own disc's: the retail disc's is for the USA alone, and a PAL
    Saturn goes to its CD player with it. The boot code after the areas' codes only has addresses relative to
    itself or absolute ones outside, so it moves with their number."""
    ip = bytearray(ip)
    symbols = bytes(ip[AREA_SYMBOLS:AREA_SYMBOLS + 16]).strip()
    size = struct.unpack_from(">I", ip, IP_SIZE)[0]
    boot = AREA_CODES + AREA_CODE * len(symbols)
    codes = [bytes(ip[at:at + AREA_CODE]) for at in range(AREA_CODES, boot, AREA_CODE)]
    if not codes or any(c[:4] != b"\xa0\x0e\x00\x09" for c in codes) or not boot < size <= len(ip):
        sys.exit("error: IP.BIN's area codes aren't where they should be")
    code = bytes(ip[boot:size])
    ip[AREA_CODES:size] = bytes(size - AREA_CODES)
    new = b"".join(b"\xa0\x0e\x00\x09" + text.ljust(28) for text in AREAS.values()) + code
    if any(ip[AREA_CODES:AREA_CODES + len(new)]) or AREA_CODES + len(new) > len(ip):
        sys.exit("error: IP.BIN has no room for the areas' codes")
    ip[AREA_CODES:AREA_CODES + len(new)] = new
    ip[AREA_SYMBOLS:AREA_SYMBOLS + 16] = b"".join(AREAS).ljust(16)
    struct.pack_into(">I", ip, IP_SIZE, AREA_CODES + len(new))
    return bytes(ip)


def main():
    # @FILE: more entries, from a file, any number to a line (make's list is too long for a Windows command line)
    ap = argparse.ArgumentParser(fromfile_prefix_chars="@")
    ap.convert_arg_line_to_args = str.split
    ap.add_argument("--ip", required=True)
    ap.add_argument("--cue", required=True, help="original cue sheet (audio tracks)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--volume", default="TOMBRAIDER")
    ap.add_argument("--data-sectors", type=int, help="the data track's length, not DATA_SECTORS or DATA_SECTORS_FORM2")
    ap.add_argument("--form2", help="a last track of this file's bytes in Mode 2 Form 2 sectors")
    ap.add_argument("--share", help="the folder where discs keep that track once, linked to by each")
    ap.add_argument("entries", nargs="+")
    args = ap.parse_args()

    root = Dir("", None)
    for entry in args.entries:
        disc_path, _, src = entry.partition("=")
        parts = disc_path.split("/")
        d = root
        for p in parts[:-1]:
            check_name(p, True)
            d = d.dirs.setdefault(p, Dir(p, d))
        check_name(parts[-1], False)
        d.files[parts[-1]] = src

    # Path table order: breadth first, children sorted.
    order = [root]
    for d in order:
        order.extend(d.dirs[n] for n in sorted(d.dirs, key=iso_key))
    for i, d in enumerate(order, 1):
        d.number = i

    path_table_size = sum(8 + max(1, len(d.name)) + (max(1, len(d.name)) & 1) for d in order)
    assert path_table_size <= SECTOR
    l_table_lba = SYSTEM_AREA + 2
    m_table_lba = l_table_lba + 1
    lba = m_table_lba + 1

    # Directory sizes depend only on names, so size them before placing files.
    for d in order:
        d.size = len(pack_records(dir_record(i, 0, 0, dr) for i, _, dr in dir_entries(d)))
        d.size = sectors(d.size) * SECTOR
        d.lba = lba
        lba += d.size // SECTOR

    file_lba = {}
    for d in order:
        for name in sorted(d.files, key=iso_key):
            size = os.path.getsize(d.files[name])
            file_lba[(d, name)] = (lba, size)
            lba += max(1, sectors(size))
    total = args.data_sectors or (DATA_SECTORS_FORM2 if args.form2 else DATA_SECTORS)
    if lba > total:
        sys.exit(f"error: the files need {lba} sectors, more than the data track's {total} "
                 f"({'--data-sectors' if args.data_sectors else 'DATA_SECTORS_FORM2' if args.form2 else 'DATA_SECTORS'})")

    image = bytearray(total * SECTOR)
    ip = open(args.ip, "rb").read()
    if len(ip) > SYSTEM_AREA * SECTOR:
        sys.exit("error: IP.BIN is larger than the system area")
    image[0:len(ip)] = ip_areas(ip)

    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    pvd[8:40] = padded("SEGA SEGASATURN", 32)
    pvd[40:72] = padded(args.volume, 32)
    pvd[80:88] = both32(total)
    pvd[120:124] = both16(1)
    pvd[124:128] = both16(1)
    pvd[128:132] = both16(SECTOR)
    pvd[132:140] = both32(path_table_size)
    pvd[140:144] = struct.pack("<I", l_table_lba)
    pvd[148:152] = struct.pack(">I", m_table_lba)
    pvd[156:190] = dir_record(b"\x00", root.lba, root.size, True)
    pvd[190:318] = padded(args.volume, 128)
    pvd[318:446] = padded("TOMBRAIDERSATURN", 128)
    pvd[446:574] = padded("TOMBRAIDERSATURN", 128)
    pvd[574:702] = padded("", 128)
    pvd[702:739] = padded("CPY.TXT", 37)
    pvd[739:776] = padded("ABS.TXT", 37)
    pvd[776:813] = padded("BIB.TXT", 37)
    pvd[813:830] = DATE_STR
    pvd[830:847] = DATE_STR
    pvd[847:864] = b"0" * 16 + b"\x00"
    pvd[864:881] = DATE_STR
    pvd[881] = 1
    image[16 * SECTOR:17 * SECTOR] = pvd

    term = bytearray(SECTOR)
    term[0] = 255
    term[1:6] = b"CD001"
    term[6] = 1
    image[17 * SECTOR:18 * SECTOR] = term

    for table_lba, fmt in ((l_table_lba, "<"), (m_table_lba, ">")):
        table = bytearray()
        for d in order:
            ident = d.name.encode() or b"\x00"
            parent = d.parent.number if d.parent else 1
            table += bytes([len(ident), 0]) + struct.pack(fmt + "IH", d.lba, parent) + ident
            if len(ident) & 1:
                table += b"\x00"
        image[table_lba * SECTOR:table_lba * SECTOR + len(table)] = table

    for d in order:
        recs = []
        for ident, target, is_dir in dir_entries(d):
            if is_dir:
                recs.append(dir_record(ident, target.lba, target.size, True))
            else:
                flba, fsize = file_lba[(d, target)]
                recs.append(dir_record(ident, flba, fsize, False))
        data = pack_records(recs)
        image[d.lba * SECTOR:d.lba * SECTOR + len(data)] = data

    for (d, name), (flba, fsize) in file_lba.items():
        data = open(d.files[name], "rb").read()
        image[flba * SECTOR:flba * SECTOR + fsize] = data

    os.makedirs(args.out, exist_ok=True)
    track1 = f"{args.name}_track01.iso"
    write_new(os.path.join(args.out, track1), image)
    if housekeep:
        compress(os.path.join(args.out, track1))

    cue_dir = os.path.dirname(os.path.abspath(args.cue))
    blocks = re.split(r'(?m)^(?=FILE )', open(args.cue).read())
    blocks = [b for b in blocks if b.startswith("FILE ")]
    out = [f'FILE "{track1}" BINARY\n  TRACK 01 MODE1/2048\n    INDEX 01 00:00:00\n']
    disc_lba = total
    for i, block in enumerate(blocks[1:], 2):
        src = re.match(r'FILE "([^"]+)"', block).group(1)
        disc_lba += os.path.getsize(os.path.join(cue_dir, src)) // RAW
        link = f"{args.name}_track{i:02d}.bin"
        dst = os.path.join(args.out, link)
        if not os.path.exists(dst):
            try:
                os.link(os.path.join(cue_dir, src), dst)
            except OSError:
                shutil.copyfile(os.path.join(cue_dir, src), dst)
        out.append(block.replace(f'FILE "{src}"', f'FILE "{link}"', 1))
    if args.form2:
        number = len(blocks) + 1
        name = f"{args.name}_track{number:02d}.bin"
        track = form2_track(open(args.form2, "rb").read(), disc_lba)
        path = os.path.join(args.out, name)
        # an unchanged track keeps its file and time, so a copy to the Saturn's card can pass it by
        if not same_bytes(path, track):
            place_track(path, track, args.share)
        out.append(f'FILE "{name}" BINARY\n  TRACK {number:02d} MODE2/2352\n    INDEX 01 00:00:00\n')
        print(f"track {number}: Mode 2 Form 2, {len(track) // RAW} sectors from LBA {disc_lba}")
        disc_lba += len(track) // RAW

    def mmss(s):
        return f"{s // 4500}:{s % 4500 // 75:02d}"
    if disc_lba > RING_CAP:
        sys.exit(f"error: the disc runs {mmss(disc_lba)} ({disc_lba} sectors), {mmss(disc_lba - RING_CAP)} past "
                 f"{mmss(RING_CAP)}: a real drive would boot it as a music CD (RING_CAP)")
    with open(os.path.join(args.out, f"{args.name}.cue"), "w", newline="\n") as f:
        f.write("".join(out))
    if housekeep:
        housekeep.record_disc(args.out)

    print(f"{args.name}.cue: data track {total} sectors ({lba} used), {len(file_lba)} files, "
          f"{len(blocks) - 1} audio tracks; the disc runs {mmss(disc_lba)}, {mmss(RING_CAP - disc_lba)} short of "
          f"{mmss(RING_CAP)}")


if __name__ == "__main__":
    main()
