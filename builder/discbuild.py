"""The disc build the player's builder runs (builder.py): their retail discs read and checked, the levels
packed by the game's own tools, the disc written. The same tools and steps as `make disc`, so the same disc,
byte for byte, and the builder checks it came out so (discs.json "results").

The release (release.py) lays out beside this file, as in the repository: tools/ (the packer and the tools it
imports, as files: they find saturn/ and openlara/ from their own place), the headers and tables they read,
ffmpeg/ (the PlayStation's videos are encoded with it), payload/ (our programs, one for a disc with the
PlayStation's videos and one with the Saturn's, each as a debug build too, that build's level starts, and the disc's
text files) and discs.json, which release.py writes from the reference rips:

    saturn.files    SHA-1 of every file on the Saturn disc's data track, and its IP.BIN
    saturn.tracks   the disc's track count
    ps1.files       SHA-1 of each PlayStation file the build reads (PSXDATA/*.PSX, DELDATA/END.RAW)
    ps1.videos      and of each of its videos, whole sectors (FMV/*.FMV)
    results         SHA-1 of the tracks we make, with and without the PlayStation disc, as a release or a debug
                    build: the data track, and the videos' track with the PlayStation disc

A rip is a .cue with one file a track beside it, or a .zip holding those. A data track may be raw (MODE1/2352,
MODE2/2352) or user data only (MODE1/2048).

    python discbuild.py --saturn RIP [--ps1 RIP] [--debug] --out DIR      (builder.py takes the same, without a window)
"""
import argparse
import concurrent.futures
import contextlib
import functools
import hashlib
import importlib
import io
import json
import multiprocessing
import os
import re
import runpy
import shutil
import struct
import sys
import threading
import traceback
import zipfile

import numpy as np

# (what the tools import, which ship as files, release.py names to PyInstaller)
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(HERE, "tools")
PAYLOAD = os.path.join(HERE, "payload")
FFMPEG = os.path.join(HERE, "ffmpeg")

LEVELS = ("TITLE GYM LEVEL1 LEVEL2 LEVEL3A LEVEL3B LEVEL4 LEVEL5 LEVEL6 LEVEL7A LEVEL7B "
          "LEVEL8A LEVEL8B LEVEL8C LEVEL10A LEVEL10B LEVEL10C CUT1 CUT2 CUT3 CUT4").split()
LEVEL_FILES = ("PKD", "TEX", "SUB", "SFX", "ITX", "MSH")
# the sets after the first are all but the sound
PS1_LEVEL_FILES = ("PKD", "TEX", "SUB", "ITX", "MSH")
# The Makefile's sets of levels: the folder on the disc, the packer, the switches it reads from the environment,
# and what the report says of it. The first is the Saturn's own; the others need the PlayStation disc.
ALL_SETS = dict(FINE_LIGHT="1", FINE_STEPS="4", CRUNCH_LAB="0")
REMIX = dict(ALL_SETS, PS1_PALETTE="1", PS1_LIGHTING="1")
SETS = [("DATA", "pack_level.py", dict(ALL_SETS, OBJECT_ART="0", PS1_PALETTE="0", PS1_LIGHTING="0"), "Original"),
        ("PS1DATA", "pack_level.py", REMIX, "Remix"),
        ("ANTIDATA", "pack_level.py", dict(REMIX, CRUNCH_LAB="1"), "Anti-Crunch"),
        ("HUEDATA", "pack_hue.py", dict(REMIX, HUE_CURVE="ps1"), "Multiply Light"),
        ("BOTHDATA", "pack_hue.py", dict(REMIX, CRUNCH_LAB="1", HUE_CURVE="ps1"), "both of those")]
PS1_DATA_SECTORS = 62000        # the Makefile's GAME_DATA_SECTORS with the PlayStation's videos
# the Makefile's PICTURES, VIDEOS and DEMOS: taken from the retail disc as they are
PICTURES = "USATIT USAOPT GYM224 AZTEC224 GREEK224 EGYPT224 ATLAN224 EIDOS224 CRED224 ENDPG224".split()
PS1_END = "DELDATA/END.RAW"      # the PlayStation's "THE END" picture, before the credits
VIDEOS = "CORELOGO CAFE MANSION SNOW LIFT VISION CANYON PYRAMID PRISON END".split()
DEMOS = "LEVEL2 LEVEL3A".split()     # the Makefile's: the attract demos' pad input
LEVEL_WEIGHT = 4        # a level's packing in the progress bar, a 12-frame group of video being 1
# NumPy's matrix products differ in their last bits between processors: one kind of code for all, for the workers. (And
# a thread each: there's a worker a core.)
SAME_MATHS = dict(OPENBLAS_CORETYPE="Nehalem", OPENBLAS_NUM_THREADS="1",
                  NPY_DISABLE_CPU_FEATURES="AVX512F AVX512CD AVX512_SKX")
SECTOR = 2048
USER_AT = {"MODE1/2352": (2352, 16), "MODE2/2352": (2352, 24), "MODE1/2048": (2048, 0)}


class Failed(Exception):
    """A reason the build can't go on, in words for the player."""


def manifest():
    with open(os.path.join(HERE, "discs.json")) as f:
        return json.load(f)


def sha1(data):
    return hashlib.sha1(data).hexdigest()


# --- a rip ------------------------------------------------------------------

class Rip:
    """A disc rip: its cue sheet and a file a track, in a folder or in a zip."""

    def __init__(self, path):
        self.path = path
        self.zip = None
        if path.lower().endswith(".zip"):
            try:
                self.zip = zipfile.ZipFile(path)
            except (OSError, zipfile.BadZipFile) as e:
                raise Failed(f"{os.path.basename(path)} can't be opened as a zip ({e}).")
            cues = [n for n in self.zip.namelist() if n.lower().endswith(".cue")]
            if len(cues) != 1:
                raise Failed(f"{os.path.basename(path)} should hold one .cue file, and holds {len(cues)}.")
            self.cue_name = cues[0]
            self.dir = os.path.dirname(cues[0])
            text = self.zip.read(cues[0]).decode("latin-1")
        else:
            if path.lower().endswith(".bin"):
                path = self._cue_beside(path)
            if not path.lower().endswith(".cue"):
                raise Failed("Choose the rip's .cue file (or a .zip holding the rip).")
            self.cue_name = path
            self.dir = os.path.dirname(os.path.abspath(path))
            with open(path, encoding="latin-1") as f:
                text = f.read()
        self.tracks = self._parse(text)
        for t in self.tracks:
            if not self.exists(t["file"]):
                near = [n for n in self._names() if n.lower() == t["file"].lower()]
                raise Failed(f"The cue sheet names {t['file']}, which isn't beside it."
                             + (f" There is a {near[0]}: the names must match, capitals too." if near else ""))

    @staticmethod
    def _cue_beside(path):
        folder = os.path.dirname(os.path.abspath(path))
        name = os.path.basename(path)
        for n in sorted(os.listdir(folder)):
            if n.lower().endswith(".cue"):
                with open(os.path.join(folder, n), encoding="latin-1") as f:
                    if name in f.read():
                        return os.path.join(folder, n)
        raise Failed(f"No .cue file beside {name} names it: choose the rip's .cue file.")

    @staticmethod
    def _parse(text):
        tracks = []
        file = None
        for line in text.splitlines():
            words = line.strip().split()
            if not words:
                continue
            if words[0].upper() == "FILE":
                m = re.match(r'\s*FILE\s+"([^"]+)"', line) or re.match(r'\s*FILE\s+(\S+)', line)
                file = m.group(1)
                if tracks and tracks[-1]["file"] == file:
                    raise Failed("The cue sheet names one file twice.")
            elif words[0].upper() == "TRACK":
                if file is None or (tracks and tracks[-1]["file"] == file):
                    raise Failed("This rip keeps several tracks in one file: the builder takes a rip with one "
                                 "file a track (what redumper, DiscImageCreator and most rippers write).")
                tracks.append(dict(number=int(words[1]), mode=words[2].upper(), file=file))
        if not tracks:
            raise Failed("The cue sheet lists no tracks.")
        return tracks

    def _member(self, name):
        return f"{self.dir}/{name}" if self.dir else name

    def _names(self):
        if self.zip:
            return [n[len(self.dir) + 1:] if self.dir else n for n in self.zip.namelist()
                    if os.path.dirname(n) == self.dir]
        return os.listdir(self.dir)

    def exists(self, name):
        if self.zip:
            try:
                self.zip.getinfo(self._member(name))
                return True
            except KeyError:
                return False
        return os.path.exists(os.path.join(self.dir, name))

    def open(self, name):
        if self.zip:
            return self.zip.open(self._member(name))
        return open(os.path.join(self.dir, name), "rb")

    def data_track(self):
        """The first track's user data: 2048 bytes a sector."""
        t = self.tracks[0]
        if t["mode"] not in USER_AT:
            raise Failed(f"The first track is {t['mode']}, not a data track the builder reads.")
        size, at = USER_AT[t["mode"]]
        out = bytearray()
        with self.open(t["file"]) as f:
            while True:
                chunk = f.read(size * 4096)
                if not chunk:
                    break
                n = len(chunk) // size
                out += np.frombuffer(chunk, np.uint8, n * size).reshape(n, size)[:, at:at + SECTOR].tobytes()
        return bytes(out)

    def raw_track(self, folder):
        """The first track's file, whole sectors: its own, or a zip's written into the folder."""
        t = self.tracks[0]
        if t["mode"] != "MODE2/2352":
            raise Failed(f"The PlayStation rip's first track is {t['mode']}. Its videos need a raw rip (MODE2/2352).")
        if not self.zip:
            return os.path.join(self.dir, t["file"])
        path = os.path.join(folder, "track01.bin")
        with self.open(t["file"]) as src, open(path, "wb") as dst:
            shutil.copyfileobj(src, dst, 1 << 20)
        return path

    def cue_in(self, folder):
        """The rip's cue sheet where its tracks can be linked from: its own, or for a zip, its audio tracks
        written to the folder beside a copy of it."""
        if not self.zip:
            return self.cue_name
        os.makedirs(folder, exist_ok=True)
        for t in self.tracks[1:]:
            with self.zip.open(self._member(t["file"])) as src, open(os.path.join(folder, t["file"]), "wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)
        cue = os.path.join(folder, os.path.basename(self.cue_name))
        with open(cue, "wb") as f:
            f.write(self.zip.read(self.cue_name))
        return cue


def iso_files(data):
    """An ISO9660 image's files, {path: memoryview into data}, with its first 16 sectors as IP.BIN."""
    data = memoryview(data)
    pvd = data[16 * SECTOR:17 * SECTOR]
    if bytes(pvd[1:6]) != b"CD001":
        raise Failed("The data track has no ISO9660 file system.")
    files = {"IP.BIN": data[:16 * SECTOR]}

    def walk(lba, size, prefix):
        d = data[lba * SECTOR:lba * SECTOR + size]
        pos = 0
        while pos < len(d):
            n = d[pos]
            if n == 0:
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            rec = d[pos:pos + n]
            pos += n
            name = bytes(rec[33:33 + rec[32]])
            if name in (b"\x00", b"\x01"):
                continue
            at, length = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
            path = prefix + name.decode("ascii").split(";")[0]
            if rec[25] & 2:
                walk(at, length, path + "/")
            else:
                files[path] = data[at * SECTOR:at * SECTOR + length]

    root = pvd[156:190]
    walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "")
    return files


# --- checking a disc --------------------------------------------------------

USA_ONLY = "A PAL Saturn needs the USA disc too: the disc made from it starts on both."


def check_saturn(path):
    """The Saturn rip opened and its data track's files checked: (rip, files)."""
    rip = Rip(path)
    known = manifest()["saturn"]
    if len(rip.tracks) != known["tracks"]:
        raise Failed(f"This rip has {len(rip.tracks)} tracks; {known['name']} for the Saturn has {known['tracks']}. "
                     f"{USA_ONLY}")
    files = iso_files(rip.data_track())
    wrong = [p for p, h in known["files"].items() if p not in files or sha1(files[p]) != h]
    if wrong:
        raise Failed(f"This isn't {known['name']} for the Saturn, or the rip is damaged: {len(wrong)} of its "
                     f"{len(known['files'])} files differ ({', '.join(wrong[:3])}). {USA_ONLY}")
    return rip, files


def check_ps1(path):
    """The PlayStation rip opened and the files the build reads checked: (rip, {name: bytes})."""
    rip = Rip(path)
    known = manifest()["ps1"]
    files = iso_files(rip.data_track())
    wrong = [p for p, h in known["files"].items() if p not in files or sha1(files[p]) != h]
    if wrong:
        raise Failed(f"This isn't {known['name']} for the PlayStation, or the rip is damaged: {len(wrong)} of "
                     f"its {len(known['files'])} files differ ({', '.join(wrong[:3])}).")
    if rip.tracks[0]["mode"] != "MODE2/2352":
        raise Failed(f"The PlayStation rip's first track is {rip.tracks[0]['mode']}. Its videos need a raw rip "
                     f"(MODE2/2352).")
    return rip, {p: bytes(files[p]) for p in known["files"]}


def tool(name):
    """One of the game's tools as a module (tools/NAME.py), here or in a worker process."""
    if TOOLS not in sys.path:
        sys.path.insert(0, TOOLS)
    return importlib.import_module(name)


# --- the build --------------------------------------------------------------

tracing = True      # started()'s hook writes the files read
SWITCHES = re.compile(r"""environ(?:\.get\(|\[)\s*["'](\w+)""")


@functools.lru_cache(maxsize=None)
def switches_read():
    """Every switch the tools take from the environment. (Not a read of theirs, for release.py's trace.)"""
    global tracing
    tracing, was = False, tracing
    names = set()
    for f in os.listdir(TOOLS):
        if f.endswith(".py"):
            with open(os.path.join(TOOLS, f), encoding="utf-8") as src:
                names.update(SWITCHES.findall(src.read()))
    tracing = was
    return names


def pack_level(kind, level, data_dir, out_dir, psx_dir):
    """One level packed for SETS[kind] by its packer, in a worker process: its report. Every switch the tools read
    from the environment is the set's, or not there: none of a test build's in a player's disc."""
    _, packer, switches, _ = SETS[kind]
    for k in switches_read():
        os.environ.pop(k, None)
    os.environ.update(switches)
    # (tools read some switches as they're imported, and this process may have packed another set)
    for name, module in list(sys.modules.items()):
        if os.path.dirname(getattr(module, "__file__", None) or "") == TOOLS:
            del sys.modules[name]
    sys.argv = [os.path.join(TOOLS, packer), data_dir, level, os.path.join(out_dir, level + ".PKD")]
    if psx_dir:
        sys.argv.append(psx_dir)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            runpy.run_path(sys.argv[0], run_name="__main__")
    except BaseException:       # noqa: BLE001 (SystemExit too: the packer's sys.exit)
        raise RuntimeError(f"{level}:\n{out.getvalue()}\n{traceback.format_exc()}")
    return out.getvalue()


def started():
    """The start of a build and of each worker. RELEASE_TRACE (release.py's): a folder for the names of the files read."""
    folder = os.environ.get("RELEASE_TRACE")
    if not folder:
        return
    seen = set()
    out = open(os.path.join(folder, f"{os.getpid()}.txt"), "w", encoding="utf-8")

    def hook(event, args):
        if tracing and event == "open" and isinstance(args[0], str) and args[0] not in seen:
            seen.add(args[0])
            out.write(os.path.abspath(args[0]) + "\n")
            out.flush()
    sys.addaudithook(hook)


def write_files(files, folder):
    for path, data in files.items():
        dst = os.path.join(folder, *path.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)


def write_disc(rip, work, sets, ps1, debug, out):
    """The disc of the packed work written into the folder out by mkdisc.py: its report."""
    fmv = os.path.join(work, "fmv")
    entries = ["0MAIN.BIN=" + os.path.join(PAYLOAD, variant_of(ps1, debug) + ".BIN")]
    entries += [f"{t}=" + os.path.join(PAYLOAD, t) for t in ("ABS.TXT", "BIB.TXT", "CPY.TXT")]
    with open(os.path.join(HERE, "saturn", "planes.txt")) as f:   # the Makefile's PLANE_LEVELS
        planes = re.findall(r"^LEVEL[0-9A-Z]*", f.read(), re.M)
    for k, name in enumerate(sets):
        files = [f"{lv}.{e}" for lv in LEVELS for e in (PS1_LEVEL_FILES if k else LEVEL_FILES)]
        files += [f"{lv}.{e}" for lv in planes for e in ("PLC", "PLN")]
        entries += [f"{name}/{file}=" + os.path.join(work, "levels", name, file) for file in files]
    if debug:       # its list of levels at Start Game
        entries.append("DATA/STARTS.DAT=" + os.path.join(PAYLOAD, "STARTS.DAT"))
    entries += [f"BINDATA/{p}.BIN=" + os.path.join(work, "disc", "BINDATA", p + ".BIN") for p in PICTURES]
    if ps1:
        entries.append("BINDATA/THEEND.BIN=" + os.path.join(work, "THEEND.BIN"))
    entries += [f"DEMODATA/{d}.DEM=" + os.path.join(work, "disc", "DEMODATA", d + ".DEM") for d in DEMOS]
    if ps1:
        entries.append("FMV/INDEX.BIN=" + os.path.join(fmv, "INDEX.BIN"))
    else:
        entries += [f"FMV/{v}.CPK=" + os.path.join(work, "disc", "FMV", v + ".CPK") for v in VIDEOS]
        with contextlib.suppress(FileNotFoundError):    # the videos of a disc built here before with the PlayStation disc
            os.remove(os.path.join(out, video_track(rip)))
    mkdisc = os.path.join(TOOLS, "mkdisc.py")
    sys.argv = [mkdisc, "--ip", os.path.join(work, "disc", "IP.BIN"), "--cue", rip.cue_in(os.path.join(work, "audio")),
                "--out", out, "--name", "tomb"]
    if ps1:
        sys.argv += ["--data-sectors", str(PS1_DATA_SECTORS), "--form2", os.path.join(fmv, "FMV.TRK")]
    sys.argv += entries
    report = io.StringIO()
    with contextlib.redirect_stdout(report):
        runpy.run_path(mkdisc, run_name="__main__")
    return report.getvalue().strip()


def variant_of(ps1, debug):
    """The program's name in payload/, and the disc's in the results."""
    return ("debug_" if debug else "") + ("with_ps1" if ps1 else "without_ps1")


def build(saturn, ps1, out, say=print, step=lambda done, total: None, detail=None, workers=None, debug=False, both=False):
    """The disc built into the folder out: tomb.cue and its tracks. say(text) reports, step(done, total)
    counts the work, detail(text) takes the tools' own reports (say's if not given). debug: the debug build instead;
    both (release.py's): the release into out, the debug build into out/debug. Returns the cue's path."""
    detail = detail or say
    started()
    known = manifest()
    out = os.path.abspath(out)
    work = os.path.join(out, "building")
    if os.path.exists(work):
        shutil.rmtree(work)
    os.makedirs(work)
    sets = SETS if ps1 else SETS[:1]
    if ps1:
        with open(os.path.join(HERE, "saturn", "fmv_plan.json")) as f:
            groups = sum(map(len, json.load(f).values()))
    else:
        groups = 0
    total = (5 if both else 3) + LEVEL_WEIGHT * len(LEVELS) * len(sets) + (1 + groups if ps1 else 0)
    done = 0
    lock = threading.Lock()

    def advance(text=None, by=1):
        nonlocal done
        with lock:
            done += by
            step(done, total)
        if text:
            say(text)

    try:
        say("Reading the Saturn disc")
        rip, files = check_saturn(saturn)
        write_files(files, os.path.join(work, "disc"))
        del files
        advance(f"Saturn disc: {known['saturn']['name']}, every file as it should be")

        psx_dir = None
        if ps1:
            say("Reading the PlayStation disc")
            ps1_rip, files = check_ps1(ps1)
            write_files(files, os.path.join(work, "ps1"))
            with open(os.path.join(work, "THEEND.BIN"), "wb") as f:
                f.write(tool("ps1picture").saturn_picture(files[PS1_END]))
            del files
            psx_dir = os.path.join(work, "ps1", "PSXDATA")
            track = ps1_rip.raw_track(work)
            videos = tool("mdec").videos(track)
            wrong = [v for v, h in known["ps1"]["videos"].items() if v not in videos or sha1(videos[v]) != h]
            if wrong:
                raise Failed(f"The PlayStation rip's videos differ from {known['ps1']['name']}'s, or the rip is "
                             f"damaged ({', '.join(wrong[:3])}).")
            del videos
            advance(f"PlayStation disc: {known['ps1']['name']}, every file as it should be")

        data_dir = os.path.join(work, "disc", "DATA")
        folders = [os.path.join(work, "levels", name) for name, _, _, _ in sets]
        for folder in folders:
            os.makedirs(folder)
        os.environ.update(SAME_MATHS)
        n = workers or max(1, min(os.cpu_count() or 1, 6))
        # spawned, as Windows always does: forking the window's process, threads and all, isn't safe on Linux
        with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("spawn"),
                                                    initializer=started) as pool:
            say(f"Packing the {len(LEVELS)} levels" + (f", {len(sets)} times: " + ", ".join(s[3] for s in sets) if ps1 else ""))
            jobs = {pool.submit(pack_level, k, lv, data_dir, folders[k], psx_dir): (lv, sets[k][3])
                    for k in range(len(sets)) for lv in LEVELS}
            for i, job in enumerate(concurrent.futures.as_completed(jobs), 1):
                detail(job.result().strip())
                advance(f"  {jobs[job][0]}, {jobs[job][1]} ({i} of {len(jobs)})", LEVEL_WEIGHT)
        fmv = os.path.join(work, "fmv")
        if ps1:
            say("Encoding the PlayStation's videos (this takes the longest)")
            planned = tool("fmvplanned")
            n = workers or max(1, min((os.cpu_count() or 1) - 1, 16))      # small jobs, unlike a level's
            with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("spawn"),
                                                        initializer=started) as pool:
                planned.build(pool, track, os.path.join(work, "disc", "FMV"),
                              planned.load_plan(os.path.join(HERE, "saturn", "fmv_plan.json")),
                              os.path.join(work, "video"), fmv, FFMPEG, advance)

        for debug_build in (False, True) if both else (debug,):
            folder = os.path.join(out, "debug") if both and debug_build else out
            say("Writing the disc" + (" (debug build)" if debug_build else ""))
            detail(write_disc(rip, work, [s[0] for s in sets], ps1, debug_build, folder))
            advance()
            got = made(folder, rip, ps1)
            want = known.get("results", {}).get(variant_of(ps1, debug_build))    # release.py's first runs: none
            if want and got != want:
                raise Failed(f"The disc came out different from the one this release was tested with "
                             f"(SHA-1 {', '.join(got)}, not {', '.join(want)}). Please report it, with builder.log.")
            advance("Checked: the disc is the one this release was tested with" if want else f"SHA-1 {', '.join(got)}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return os.path.join(out, "tomb.cue")


def video_track(rip):
    """The file of the PlayStation's videos: the track after the audio."""
    return f"tomb_track{len(rip.tracks) + 1:02d}.bin"


def made(out, rip, ps1):
    """SHA-1 of the tracks we make in the folder: the data track, and the PlayStation's videos' after the audio."""
    names = ["tomb_track01.iso"] + ([video_track(rip)] if ps1 else [])
    result = []
    for name in names:
        with open(os.path.join(out, name), "rb") as f:
            result.append(sha1(f.read()))
    return result


def main():
    ap = argparse.ArgumentParser(description="Builds the disc from the player's own Tomb Raider discs.")
    ap.add_argument("--saturn", required=True, help="the Saturn disc's rip: its .cue, or a .zip of it")
    ap.add_argument("--ps1", help="the PlayStation disc's rip (optional): its colours, light, sound effects and videos")
    ap.add_argument("--debug", action="store_true",
                    help="a debug build: START+R flies, invincible and FPS rows in Graphics, every level at Start Game")
    ap.add_argument("--both", action="store_true", help=argparse.SUPPRESS)      # release.py's
    ap.add_argument("--out", required=True, help="the folder the disc goes to")
    ap.add_argument("--log", help="a file for the report as well")
    args = ap.parse_args(sys.argv[2:] if sys.argv[1:2] == ["--cli"] else sys.argv[1:])
    log = open(args.log, "w", encoding="utf-8") if args.log else None

    def say(text):
        print(text, flush=True)
        if log:
            log.write(text + "\n")
            log.flush()

    try:
        cue = build(args.saturn, args.ps1, args.out, say, debug=args.debug, both=args.both)
        say(f"Done: {cue}")
        return 0
    except Failed as e:
        say(f"Stopped: {e}")
    except Exception:       # noqa: BLE001
        say("Stopped by an error:\n" + traceback.format_exc())
    return 1


if __name__ == "__main__":
    sys.exit(main())
