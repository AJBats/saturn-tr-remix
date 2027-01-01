"""Keeps test discs and trace dumps from eating the disk. A disc build runs it by itself.

    python -I tools/housekeep.py              what's there, then clears what the rules allow
    python -I tools/housekeep.py --dry-run    what's there and what would go, clearing nothing
    python -I tools/housekeep.py --if-due     clears, at most once an hour, quiet unless it removed something
    python -I tools/housekeep.py drop NAME    takes a worktree away: see drop() below
        --asked    the user asked for this tree to go, with the safe word: no day's wait for work not in
                   main, and untracked files too big to keep aside go with it (named in the log)
        --branch   its branch goes too, if merged (git branch -d); an unmerged branch stays: deleting
                   one is git branch -D, which nothing here runs (git safety, the user's rule)
    python -I tools/housekeep.py done DIR     a test in build/ is done: its captures go now, whatever their age. Its scripts,
                                              notes, tables, discs and saved homes stay, and so does what is Alan's own.
                                              Every session's last step with a test (Alan's rule, 2026-12-28)
    python -I tools/housekeep.py usage        what every checkout takes on the drive now, measured afresh
    python -I tools/housekeep.py made DIR     records DIR as a disc a build tool just made: only such a disc may ever go
    python -I tools/housekeep.py check        exit 1 if the project is at its limit, a warning from WARN_GB on and for
                                              a worktree over TREE_GB: a disc build runs it first
        --adds GB  what is about to be written (a disc's own files if not given)
        --over DIR the disc about to be written over: writing it again adds nothing, so it passes

The whole project, every worktree and Mednafen fork counted, stays under LIMIT_GB (the user's rule, 2026-12-22: ask
them for more, don't raise it). Each checkout's size is kept in build/usage of the main checkout, a file each: `check`
measures its own checkout again after OWN_FRESH_SECONDS and the others after OTHERS_FRESH_SECONDS (all of them: 45 s). A file with several names counts once, shared out over its names; a compressed one as stored.

The rules, over the main checkout and every worktree:
  - A test disc goes once its test is over (the user's rule, 2026-12-22): build/NAME holding a data track and cue, or the
    disc/ folder of a build in build/NAME (its objects stay, and make remakes the disc). Over means that no program names
    it or has it open, that no run queued for the Saturn was made from it, and that it wasn't written in the last
    QUIET_SECONDS: one just built has its test still to come. A disc is a build output: to see an old one again, rebuild
    it from its commit. Only a disc that tools/mkdisc.py or tools/snapshot.sh recorded in that very place goes
    (build/made_discs, by its data track's size and time): any other, such as a copy of the test card, stays and is listed.
  - A worktree goes once it is merged (the user's rule, the same day): dropped as by drop(), if holds_tree() knows no
    reason against it. It stays, and is listed with the reason, if no branch is checked out in it, if it was worked in
    after its merge and within the last day, or if it holds results that drop() wouldn't save (unsaved_results).
  - A trace dump goes after MAX_AGE_DAYS: a .txt of over BIG_TRACE_MB anywhere under build/.
  - A Saturn recording goes after MAX_AGE_DAYS: build/night/TAG.mkv, once TAG.json holds what was read from it.
  - Raw captures, test discs anywhere under build/ and the settings of Mednafens that have ended: tools/expire.py has
    these rules and what they leave alone. They and the worktrees' first two exceptions below need a file
    build/housekeep.lean in the main checkout; without it a run lists what they would take.
  - A packed level in build/shared/levels (tools/sharelevel.py) goes after a day in which no checkout linked to it.

At any age, a copy of one of the retail disc's audio tracks under build/ becomes a hard link to the retail track
(its bytes compared first): a disc folder copied whole costs its data track alone, as tools/snapshot.sh makes it.
The videos' track, kept once in build/shared (tools/mkdisc.py --share), is linked to the same way, in the trees whose
mkdisc.py knows not to write over a link. One no disc uses any more goes after a day.

What always stays:
  - build/disc itself, each tree's current disc.
  - A folder with a file called KEEP in it or beside it: `touch build/disc_NAME/KEEP`; for a build's disc,
    build/NAME/disc, one in build/NAME will do.
  - A folder holding anything a build can't remake, such as save states or pictures.
  - Anything a running program names on its command line or has open. A log watcher (tail -f) doesn't count:
    sessions start them to follow a log and on Windows they outlive the session by days, so they say nothing
    about what is in use. They stay running, harmless, until the PC restarts; housekeep works around them.
  - builds/ (the video's discs) and everything outside build/.

Nothing is removed unless the main checkout has a file build/housekeep.on: without it every run only lists what would go.
Whichever checkout's build starts a run, it goes by the main checkout's copy of this script: a worktree's may be older.

Every removal is written to build/housekeep.log in the main checkout. No link is ever followed:
worktrees hold junctions into the main checkout, including the retail discs.
"""
import argparse
import concurrent.futures
import ctypes
import glob
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import expire  # noqa: E402
import links  # noqa: E402

LIMIT_GB = 100                  # the whole project, in units of 10^9 bytes
WARN_GB = 80                    # from here on every check says so
TREE_GB = 1.5                   # a worktree's share: its build, one disc and a few to compare
DISC_GB = 0.25                  # what a disc of its own takes: its data track and program
OWN_FRESH_SECONDS = 600
OTHERS_FRESH_SECONDS = 7200
MAX_AGE_DAYS = 2
QUIET_SECONDS = 3600            # how long nothing was written before a disc's test, or a merged tree's work, counts as over
BIG_TRACE_MB = 100
DUE_SECONDS = 3600
IDLE_DAYS = 7
LEFTOVER_MAX_MB = 10
RESULTS = {'.py', '.sh', '.c', '.cpp', '.patch', '.diff', '.md', '.html', '.json', '.jsonl', '.csv', '.txt', '.log', '.rpl',
           '.route', '.mcs', '.bkr'} | {f'.mc{i}' for i in range(10)}     # under build/, what a build can't make again
RESULT_MAX_MB = 2
NOT_RESULTS = {'obj', 'gen', 'data', 'data_ps1', 'data_anti', 'data_hue', 'data_both', 'planes', 'site-packages', '__pycache__'}
DISC_FILES = {'.iso', '.bin', '.cue', '.elf', '.map'}
RETAIL_CUE = ('external_resources', 'tomb_raider_usa', 'Tomb Raider (USA).cue')
MAX_NAMES = 1023                # names NTFS allows one file
MADE = 'made_discs'
UNKNOWN = 'no build tool recorded it'
DELETING = '.housekeep-del'
LINKING = '.housekeep-link'
LEAN = 'housekeep.lean'
NOT_KEPT = 'not_kept.txt'
WATCHERS = {'tail'}             # programs a session starts to follow a log as it grows
HERE = os.path.dirname(os.path.abspath(__file__))
GB = 1024 ** 3
MB = 1024 ** 2


def git(*args, cwd=HERE):
    try:
        return subprocess.run(['git', '-C', cwd] + list(args), capture_output=True, text=True, errors='replace')
    except FileNotFoundError:           # Prime has none, and no checkouts to keep in order: tools/primebuild.py
        return subprocess.CompletedProcess(args, 1, '', 'no git')


def worktrees():
    """Every checkout as (path, head, branch or None), the main checkout first."""
    trees = []
    for block in git('worktree', 'list', '--porcelain').stdout.split('\n\n'):
        fields = dict(line.split(' ', 1) for line in block.splitlines() if ' ' in line)
        if 'worktree' in fields:
            trees.append((os.path.normpath(fields['worktree']), fields.get('HEAD'), fields.get('branch')))
    return trees


def running_commands(but_callers=False):
    """(all running programs' command lines as one text, the files log watchers follow), or None if they can't be read.
    The text is lowercase with forward slashes, and leaves out the log watchers (see the docstring at the top) and this
    tool's own lines, which name what it's asked to drop. but_callers: and those of the programs that started this one."""
    if os.name == 'nt':
        cmd = ['powershell', '-NoProfile', '-Command', 'Get-CimInstance Win32_Process | ForEach-Object { $_.CommandLine }']
        if but_callers:
            cmd[-1] = ('$all = Get-CimInstance Win32_Process; $by = @{}; $all | ForEach-Object { $by[[int]$_.ProcessId] = $_ }; '
                       '$mine = @{}; $i = [int]$PID; while ($by[$i] -and -not $mine[$i]) { $mine[$i] = 1; $i = [int]$by[$i].ParentProcessId }; '
                       '$all | Where-Object { -not $mine[[int]$_.ProcessId] } | ForEach-Object { $_.CommandLine }')
    else:
        cmd = ['ps', '-eo', 'args']
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors='replace', timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode or not r.stdout.strip():
        return None
    text, followed = [], []
    for line in r.stdout.replace('\\', '/').lower().splitlines():
        if 'housekeep.py' in line:
            continue
        files = followed_files(line)
        if files is None:
            text.append(line)
        else:
            followed.extend(files)
    return '\n'.join(text), followed


def followed_files(line):
    """The files a log watcher's command line follows, or None if it is no log watcher."""
    try:
        argv = shlex.split(line)
    except ValueError:
        return None
    if not argv or os.path.splitext(os.path.basename(argv[0]))[0] not in WATCHERS:
        return None
    files, follow, value = [], False, False
    for a in argv[1:]:
        if value:
            value = False
        elif a in ('-n', '-c', '-s', '--lines', '--bytes', '--sleep-interval', '--pid', '--max-unchanged-stats'):
            value = True
        elif a.startswith('--'):
            follow |= a.startswith('--follow')
        elif a.startswith('-') and len(a) > 1:
            follow |= 'f' in a
        else:
            files.append(a)
    return files if follow else None


def win_path(path):
    """A path as running_commands spells it: lowercase, forward slashes, Git Bash's /c/ as c:/."""
    return re.sub(r'^/([a-z])/', r'\1:/', path.replace('\\', '/').lower())


def watched_in(tree, followed):
    """The files under tree that a log watcher follows: by full path, or by name where it gave a relative one."""
    full = {win_path(f) for f in followed if re.match(r'[a-z]:/', win_path(f))}
    names = {os.path.basename(f) for f in followed if not re.match(r'[a-z]:/', win_path(f))}
    for path, st in walk(tree):
        if stat.S_ISREG(st.st_mode) and (win_path(path) in full or os.path.basename(win_path(path)) in names):
            yield path


def is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def walk(path):
    """Yields (full path, stat) of everything under path, without entering links."""
    try:
        entries = list(os.scandir(path))
    except OSError:
        return
    for e in entries:
        try:
            st = os.lstat(e.path)
        except OSError:
            continue
        yield e.path, st
        if stat.S_ISDIR(st.st_mode) and not is_link(st):
            yield from walk(e.path)


def unused_level(entry, before):
    """The bytes of a shared level that no checkout has had since before, or None. A build that packs meanwhile renames
    its packing_ folder away under the sweep: such a one is in use."""
    try:
        top = os.lstat(entry)
        files = [st for _, st in walk(entry)]
        os.lstat(entry)
    except OSError:
        return None
    if is_link(top) or top.st_mtime >= before or any(st.st_nlink != 1 or st.st_ctime >= before for st in files):
        return None
    return sum(st.st_size for st in files)


def walk_quick(path):
    """walk() of the files alone, some ten times as fast: a file's names and identity are read for a .bin only."""
    try:
        entries = list(os.scandir(path))
    except OSError:
        return
    for e in entries:
        try:
            st = e.stat(follow_symlinks=False)
            if stat.S_ISDIR(st.st_mode):
                if not is_link(st):
                    yield from walk_quick(e.path)
                continue
            if e.name.lower().endswith('.bin'):
                st = os.lstat(e.path)
        except OSError:
            continue
        yield e.path, st


def remove_tree(path):
    """Removes a folder; a link inside it loses the link alone."""
    for e in list(os.scandir(path)):
        st = os.lstat(e.path)
        if stat.S_ISDIR(st.st_mode) and not is_link(st):
            remove_tree(e.path)
        else:
            if not st.st_mode & stat.S_IWRITE and st.st_nlink == 1:
                os.chmod(e.path, stat.S_IWRITE)
            links.discard(e.path)               # (a shared file stays read-only for the checkouts that keep it)
    os.rmdir(path)


def remove_unless_open(path):
    """Renames first: Windows refuses that while a program has anything inside open, so nothing is left half gone."""
    doomed = path + DELETING
    try:
        os.rename(path, doomed)
    except OSError:
        return False
    remove_tree(doomed)
    return True


def named_by(commands, folder):
    tail = folder.replace('\\', '/').lower().rsplit('/build/', 1)[-1]
    return re.search(r'build/' + re.escape(tail) + r'(?![a-z0-9_\-])', commands) is not None


def disc_folders(tree):
    """Every test disc's folder under a tree's build/, build/disc itself left out."""
    build = os.path.join(tree, 'build')
    try:
        if is_link(os.lstat(build)):
            return
        entries = list(os.scandir(build))
    except OSError:
        return
    for e in entries:
        st = os.lstat(e.path)
        if not stat.S_ISDIR(st.st_mode) or is_link(st) or e.name == 'disc' or e.name.endswith(DELETING):
            continue
        for folder in (e.path, os.path.join(e.path, 'disc')):
            if not glob.glob(os.path.join(glob.escape(folder), '*_track01.iso')):
                continue
            try:
                if not is_link(os.lstat(folder)):
                    yield folder
            except OSError:
                pass


def record_of(folder):
    """(where the record of a disc made in folder belongs, what it says of the data track there now), or None."""
    folder = os.path.abspath(folder)
    tree, build, name = folder.replace(os.sep, '/').rpartition('/build/')
    try:
        tracks = [os.path.join(folder, n) for n in os.listdir(folder) if expire.DATA_TRACK.search(n)]
    except OSError:
        return None
    if not build or len(tracks) != 1:
        return None
    st = os.stat(tracks[0])
    return os.path.join(tree, 'build', MADE, name.replace('/', '~') + '.json'), {'bytes': st.st_size, 'written': st.st_mtime_ns}


def record_disc(folder):
    record = record_of(folder)
    if record:
        os.makedirs(os.path.dirname(record[0]), exist_ok=True)
        with open(record[0], 'w') as f:
            json.dump(record[1], f)


def is_recorded(folder):
    record = record_of(folder)
    try:
        with open(record[0]) as f:
            return json.load(f) == record[1]
    except (TypeError, OSError, ValueError):
        return False


def queued_sources(main):
    """The folders that runs still to come on the Saturn were queued from (tools/satqueue.py), as win_path spells them;
    None if a job can't be read."""
    folders = set()
    for path in glob.glob(os.path.join(glob.escape(main), 'build', 'satqueue', '*', 'job.json')):
        try:
            with open(path, encoding='utf-8') as f:
                job = json.load(f)
            if job['state'] not in ('done', 'bad'):
                folders.add(win_path(job.get('source', '')).rstrip('/'))
        except (OSError, ValueError, KeyError):
            return None
    return folders


def disc_verdict(folder, cutoff, commands, queued=frozenset()):
    """(size of the data track, None if it may go or why it stays)."""
    newest = size = 0
    hold = None
    if os.path.exists(os.path.join(os.path.dirname(folder), 'KEEP')):
        hold = 'marked KEEP'            # the mark on a build, build/NAME/KEEP, holds its disc
    for path, st in walk(folder):
        name = os.path.basename(path)
        if name == 'KEEP':
            hold = 'marked KEEP'
        elif hold != 'marked KEEP' and (is_link(st) or stat.S_ISDIR(st.st_mode) or os.path.splitext(name)[1].lower() not in DISC_FILES):
            hold = f'holds {name}'
        if not stat.S_ISDIR(st.st_mode):
            newest = max(newest, st.st_mtime)
            if name.endswith('.iso'):
                size += st.st_size
    if not hold and not glob.glob(os.path.join(glob.escape(folder), '*.cue')):
        hold = 'has no cue'
    if not hold and not is_recorded(folder):
        hold = UNKNOWN
    if not hold and newest > cutoff:
        hold = 'recent'
    if not hold and named_by(commands, folder):
        hold = 'in use'
    if not hold and (queued is None or win_path(folder) in queued):
        hold = 'queued for the Saturn'
    return size, hold


def same_bytes(a, b):
    with open(a, 'rb') as fa, open(b, 'rb') as fb:
        while True:
            x, y = fa.read(MB), fb.read(MB)
            if x != y:
                return False
            if not x:
                return True


class Relinker:
    """Turns copies of the retail disc's audio tracks into hard links to them. A file is one only if its bytes equal a
    retail track's. The link is made beside it and then put in its place, so a copy a program has open stays as it was.
    NTFS allows 1023 names a file: once a retail track is full, the copy that couldn't be linked keeps its bytes and
    the copies after it link to it instead."""

    def __init__(self, main):
        cue = os.path.join(main, *RETAIL_CUE)
        self.anchors = {}
        self.retail = set()
        try:
            names = re.findall(r'FILE "([^"]+)"', open(cue).read())[1:]
        except OSError:
            names = []
        for name in names:
            path = os.path.join(os.path.dirname(cue), name)
            try:
                st = os.stat(path)
            except OSError:
                continue
            self.anchors.setdefault(st.st_size, []).append([path])
            self.retail.add((st.st_dev, st.st_ino))
        self.video = {}
        for path in glob.glob(os.path.join(glob.escape(main), 'build', 'shared', 'track_*.bin')):
            st = os.stat(path)
            self.video.setdefault(st.st_size, []).append([path])
            self.retail.add((st.st_dev, st.st_ino))
        self.done = set()
        self.files = 0
        self.size = 0

    def offer(self, path, st, dry, video=False):
        """Links path to its retail track, or with video to the videos' shared one, if it is a copy of one; True if it was (or would be, in a dry run)."""
        pool = self.video if video and st.st_size in self.video else self.anchors
        if (not path.lower().endswith('.bin') or st.st_size not in pool or not stat.S_ISREG(st.st_mode)
                or is_link(st) or (st.st_dev, st.st_ino) in self.retail):
            return False
        for anchors in pool[st.st_size]:
            stats = [os.stat(a) for a in anchors]
            if (st.st_dev, st.st_ino) in {(a.st_dev, a.st_ino) for a in stats}:
                return False
            if not same_bytes(path, anchors[0]):
                continue
            room = [a for a, s in zip(anchors, stats) if s.st_nlink < MAX_NAMES]
            if not room:
                anchors.append(path)
                return False
            if not dry and not self.link(path, room):
                return False
            self.files += 1
            if (st.st_dev, st.st_ino) not in self.done:
                self.done.add((st.st_dev, st.st_ino))
                self.size += st.st_size
            return True
        return False

    @staticmethod
    def link(path, anchors):
        temp = path + LINKING
        for anchor in anchors:
            try:
                os.link(anchor, temp)
                break
            except OSError:
                continue
        else:
            return False
        try:
            links.put(temp, path)
            return True
        except OSError:
            links.discard(temp)
            return False


def sweep(dry, quiet):
    running = running_commands()
    if running is None:
        print('housekeep: running programs could not be read, so nothing was cleared')
        return
    commands = running[0]
    trees = worktrees()
    main = trees[0][0]
    cutoff = time.time() - MAX_AGE_DAYS * 86400
    log_path = os.path.join(main, 'build', 'housekeep.log')
    queued = queued_sources(main)
    removed, took = [], set()
    relinker = Relinker(main)

    def gone(path, size, why):
        removed.append(size)
        took.add(path)
        if dry:
            print(f'  would remove {size / MB:6.0f} MB  {path}')
            return
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, 'a') as f:
            f.write(f'{time.strftime("%Y-%m-%d %H:%M")}  {size / MB:6.0f} MB  {why}  {path}\n')

    stock = {}
    unknown = []
    for tree, _, _ in trees:
        total = count = kept = 0
        build = os.path.join(tree, 'build')
        for leftover in glob.glob(os.path.join(glob.escape(build), '*' + DELETING)) + glob.glob(os.path.join(glob.escape(build), '*', '*' + DELETING)):
            if not dry:
                remove_tree(leftover)
        for folder in list(disc_folders(tree)):
            size, hold = disc_verdict(folder, time.time() - QUIET_SECONDS, commands, queued)
            if not hold and (dry or remove_unless_open(folder)):
                gone(folder, size, 'test disc')
                continue
            if hold == UNKNOWN:
                unknown.append(f'  {size / MB:6.0f} MB  {folder}')
            total += size
            count += 1
            kept += hold == 'marked KEEP'
        stock[tree] = (total, count, kept)
        try:
            walkable = not is_link(os.lstat(build))
        except OSError:
            walkable = False
        try:
            with open(os.path.join(tree, 'tools', 'mkdisc.py'), encoding='utf-8') as f:
                video = 'def place_track' in f.read()
        except OSError:
            video = False
        for path, st in (walk_quick(build) if walkable else ()):
            if path.endswith(LINKING) and not dry:
                try:
                    os.remove(path)
                except OSError:
                    pass
                continue
            try:
                if relinker.offer(path, st, dry, video):
                    continue
            except OSError:             # gone since it was listed: another session's
                continue
            if (path.endswith('.txt') and st.st_size > BIG_TRACE_MB * MB and st.st_mtime < cutoff
                    and stat.S_ISREG(st.st_mode) and not is_link(st) and not named_by(commands, path)):
                try:
                    if not dry:
                        os.remove(path)
                    gone(path, st.st_size, 'old trace dump')
                except OSError:
                    pass

    for path in glob.glob(os.path.join(glob.escape(main), 'build', 'shared', 'track_*.bin')):
        try:
            st = os.lstat(path)
        except OSError:
            continue
        if st.st_nlink == 1 and st.st_mtime < time.time() - 86400 and not is_link(st):
            try:
                if not dry:
                    links.discard(path)
                gone(path, st.st_size, 'shared track no disc uses')
            except OSError:
                pass

    day_ago = time.time() - 86400
    for entry in glob.glob(os.path.join(glob.escape(main), 'build', 'shared', 'levels', '*')):
        size = unused_level(entry, day_ago)
        if size is not None and (dry or remove_unless_open(entry)):
            gone(entry, size, 'shared level no checkout has')

    for path in glob.glob(os.path.join(glob.escape(main), 'build', 'night', '*.mkv')):
        try:
            st = os.lstat(path)
        except OSError:
            continue
        if st.st_mtime < cutoff and os.path.exists(os.path.splitext(path)[0] + '.json') and not is_link(st) and not named_by(commands, path):
            try:
                if not dry:
                    os.remove(path)
                gone(path, st.st_size, 'old recording')
            except OSError:
                pass

    lean = os.path.exists(os.path.join(main, 'build', LEAN))
    act = lean and not dry
    listed = []

    def expired(path, size, why):
        if path in took:                # the rule for discs above has it
            return
        if act:
            gone(path, size, why)
        else:
            listed.append((size, why, path))

    expiry = expire.Expiry(main, act, lambda f: named_by(commands, f) or queued is None or win_path(f) in queued,
                           is_recorded, expired)
    for tree, _, _ in trees:
        expiry.tree(tree)
    linked = expiry.link_bios(dry)
    if linked:
        print(f'housekeep: {"would make" if dry else "made"} {linked / GB:.1f} GB of BIOS copies links to one')
    if listed and not quiet:
        for size, why, path in sorted(listed, reverse=True):
            print(f'  lean: {size / MB:6.0f} MB  {why}  {path}')
        print(f'housekeep: {sum(x[0] for x in listed) / GB:.1f} GB in {len(listed)} items would go by the rules of tools/expire.py'
              + ('' if lean else f' once the main checkout has build/{LEAN}'))

    if removed or not quiet:
        if dry:
            print(f'housekeep: would free {sum(removed) / GB:.1f} GB in {len(removed)} items no longer in use')
        else:
            print(f'housekeep: freed {sum(removed) / GB:.1f} GB in {len(removed)} items no longer in use; '
                  f'a list is in build/housekeep.log; put a file called KEEP in a disc folder to hold it')
    if relinker.files:
        print(f'housekeep: {"would make" if dry else "made"} {relinker.files} copies of retail audio tracks hard links to them, '
              f'{relinker.size / GB:.1f} GB')
        if not dry:
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            with open(log_path, 'a') as f:
                f.write(f'{time.strftime("%Y-%m-%d %H:%M")}  {relinker.size / MB:6.0f} MB  {relinker.files} retail audio copies made links\n')
    waiting = []
    for tree, head, branch in trees[1:]:
        if not is_finished(tree, head, main):
            continue
        name = os.path.basename(tree)
        hold = holds_tree(tree, head, branch, main, commands, queued, lean)
        if hold and not lean and not quiet and not holds_tree(tree, head, branch, main, commands, queued, True):
            hold += f' (would go with build/{LEAN})'
        if not hold and dry:
            print(f'  would drop the merged worktree {name}')
        elif not hold:
            try:
                drop(name, own_accord=True)
            except SystemExit as e:
                if str(e).startswith('STOP'):
                    raise
                hold = str(e)
        if hold:
            waiting.append(f'  {name}: {hold}')
    if quiet:
        return
    if unknown:
        print('discs left alone, as no build tool recorded them there:')
        print('\n'.join(unknown))
    if waiting:
        print('worktrees whose commit is in main, and why they stay (housekeep.py drop NAME takes one at once):')
        print('\n'.join(waiting))
    print(f'\n{"data tracks left":>18}  discs  marked KEEP  tree')
    for tree, (total, count, kept) in sorted(stock.items(), key=lambda kv: -kv[1][0]):
        print(f'{total / GB:15.1f} GB  {count:5}  {kept:11}  {os.path.basename(tree)}')
    print(f'\nfree on this drive: {shutil.disk_usage(main).free / GB:.0f} GB')
    idle = []
    for tree, head, branch in trees[1:]:
        if not os.path.isdir(tree) or is_finished(tree, head, main):
            continue
        newest = max((st.st_mtime for _, st in walk(tree) if not stat.S_ISDIR(st.st_mode)), default=0)
        if newest < time.time() - IDLE_DAYS * 86400:
            idle.append(os.path.basename(tree))
    if idle:
        print(f'worktrees with work not in main and no file written in {IDLE_DAYS} days: {" ".join(idle)}')


def stored_size(path, size):
    """The bytes a file takes: fewer than its size if Windows keeps it compressed (compact.exe)."""
    if os.name != 'nt':
        return size
    high = ctypes.c_ulong(0)
    ask = ctypes.windll.kernel32.GetCompressedFileSizeW
    ask.restype = ctypes.c_ulong
    low = ask(ctypes.c_wchar_p(path), ctypes.byref(high))
    return size if low == 0xFFFFFFFF and ctypes.windll.kernel32.GetLastError() else (high.value << 32) + low


def measure(root, others):
    """The bytes under root, no link entered and no checkout of others inside it counted."""
    total = 0
    folders = [root]
    while folders:
        try:
            entries = list(os.scandir(folders.pop()))
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
                if is_link(st):
                    continue
                if stat.S_ISDIR(st.st_mode):
                    if os.path.normcase(e.path) not in others:
                        folders.append(e.path)
                elif st.st_size < MB and not (st.st_size > MB // 4 and e.name.lower().endswith('.bin')):   # (a BIOS has many names)
                    total += st.st_size
                else:
                    total += stored_size(e.path, st.st_size) // max(1, os.lstat(e.path).st_nlink)
            except OSError:
                continue
    return total


def checkouts():
    """Every folder that counts: the main checkout first, its worktrees, and the Mednafen submodule's."""
    trees = [t[0] for t in worktrees()]
    if trees:
        listed = git('worktree', 'list', '--porcelain', cwd=trees[0] + '/tools/mednafen').stdout
        trees += [os.path.normpath(line[9:]) for line in listed.splitlines() if line.startswith('worktree ')]
    return [t for t in dict.fromkeys(trees) if os.path.isdir(t)]


def usage_file(main, tree):
    return os.path.join(main, 'build', 'usage', re.sub(r'[^A-Za-z0-9]+', '_', os.path.normcase(tree)) + '.json')


def write_usage(main, tree, size):
    path = usage_file(main, tree)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = f'{path}.{os.getpid()}'
    with open(temp, 'w') as f:
        json.dump({'tree': tree, 'bytes': size}, f)
    try:
        os.replace(temp, path)
    except OSError:             # another build is reading it: its own figure will do
        os.remove(temp)


def usage(main, trees, fresh_seconds):
    """Each checkout's bytes; those last measured longer ago than fresh_seconds(tree) says are measured now."""
    sizes, old = {}, []
    for tree in trees:
        path = usage_file(main, tree)
        try:
            if time.time() - os.path.getmtime(path) > fresh_seconds(tree):
                raise OSError
            with open(path) as f:
                sizes[tree] = json.load(f)['bytes']
        except (OSError, ValueError, KeyError):
            old.append(tree)
    names = {os.path.normcase(t) for t in trees}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for tree, size in zip(old, pool.map(lambda t: measure(t, names), old)):
            sizes[tree] = size
            write_usage(main, tree, size)
    return sizes


def show_usage(sizes, count):
    for tree, size in sorted(sizes.items(), key=lambda kv: -kv[1])[:count]:
        print(f'{size / 1e9:8.1f} GB  {tree}')
    print(f'{sum(sizes.values()) / 1e9:8.1f} GB  in all, of {LIMIT_GB}')


def check(adds, over):
    trees = checkouts()
    if not trees:
        return
    main = trees[0]
    own = next((t for t in trees if os.path.normcase(t) == os.path.normcase(os.path.dirname(HERE))), main)
    if over and glob.glob(os.path.join(glob.escape(over), '*_track01.iso')):
        adds = 0
    sizes = usage(main, trees, lambda t: OWN_FRESH_SECONDS if t == own else OTHERS_FRESH_SECONDS)
    total = sum(sizes.values()) + adds * 1e9
    if total <= LIMIT_GB * 1e9:
        if adds:
            age = os.path.getmtime(usage_file(main, own))
            write_usage(main, own, sizes[own] + int(adds * 1e9))
            os.utime(usage_file(main, own), (age, age))     # still measured when it was
        if own != main and sizes[own] > TREE_GB * 1e9:
            print(f'housekeep: warning: {os.path.basename(own)} takes {sizes[own] / 1e9:.1f} GB, a worktree\'s share is '
                  f'{TREE_GB}. Keep the results and build over the discs you are done with')
        if total > WARN_GB * 1e9:
            print(f'housekeep: warning: the project takes {total / 1e9:.0f} GB, and discs are refused at {LIMIT_GB}; the largest:')
            show_usage(sizes, 4)
        return
    print(f'housekeep: the project is at its limit of {LIMIT_GB} GB; the largest:')
    show_usage(sizes, 8)
    if over and not adds:
        print('housekeep: going on, as this disc is written over the one there')
        return
    sys.exit('housekeep: refused. Build over a disc you no longer need, drop finished worktrees (housekeep.py drop NAME), '
             'or ask the user; then run housekeep.py usage to measure again')


def is_finished(tree, head, main):
    """Its commit is in main and it has no uncommitted change to a tracked file: dropping it loses no work."""
    if not head or git('merge-base', '--is-ancestor', head, 'HEAD', cwd=main).returncode:
        return False
    status = git('--no-optional-locks', 'status', '--porcelain', '-uno', cwd=tree)
    return not status.returncode and not status.stdout.strip()


def merged_at(head, main):
    """When head came into main: the time of the first commit of main's own line that holds it; None if git can't say."""
    line = git('rev-list', '--first-parent', '--ancestry-path', '--reverse', '--format=%ct', f'{head}..HEAD', cwd=main)
    times = [t for t in line.stdout.splitlines() if t.isdigit()]
    if line.returncode:
        return None
    own = git('log', '-1', '--format=%ct', head, cwd=main).stdout.strip()
    return int(times[0]) if times else int(own) if own.isdigit() else None


def saved_by_drop(name, size):
    """Whether keep_results takes a copy of a file of this name and size."""
    ext = os.path.splitext(name)[1].lower()
    return ext in RESULTS and size <= (LEFTOVER_MAX_MB if ext.startswith('.mc') else RESULT_MAX_MB) * MB


def unsaved_results(tree):
    """Files under the tree's build/ that would go with it: neither what a build or an emulator's own folder makes, nor
    saved by keep_results, nor kept under another name (a hard link)."""
    folders = [os.path.join(tree, 'build')]
    while folders:
        try:
            entries = list(os.scandir(folders.pop()))
        except OSError:
            continue
        for e in entries:
            st = os.lstat(e.path)
            if is_link(st):
                continue
            if stat.S_ISDIR(st.st_mode):
                if e.name not in NOT_RESULTS | {'disc', 'fmv', MADE} and not e.name.endswith(('_ipc', '_home')) and not is_recorded(e.path):
                    folders.append(e.path)
            elif (st.st_nlink == 1 and st.st_size and not e.name.startswith(('0MAIN.', 'housekeep.')) and e.name != 'disc_files.txt'
                  and not saved_by_drop(e.name, st.st_size)):
                yield e.path, st.st_size


def holds_tree(tree, head, branch, main, commands, queued, lean):
    """Why a finished worktree is not to be dropped by itself, None if it may be. A tree just made from main looks the same
    as one whose work is merged, and a session leaves no trace of itself but what it writes: so a tree with a commit made
    in it goes QUIET_SECONDS after the last file written there, one without (made to compare with) after a day, and so
    does one written to after its merge. lean (Alan's rule, 2026-12-25): large results and discs nobody marked don't hold
    a tree, nor does having no branch: drop() writes down what it didn't keep."""
    if not branch and not lean:
        return 'no branch is checked out in it'
    if os.path.normcase(tree) in (os.path.normcase(os.path.dirname(HERE)), os.path.normcase(os.getcwd())):
        return 'this run is in it'
    folder = git('rev-parse', '--absolute-git-dir', cwd=tree).stdout.strip()
    if not folder or os.path.exists(os.path.join(folder, 'locked')):
        return 'locked'
    if any(os.path.exists(os.path.join(folder, f)) for f in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')):
        return 'a merge or rebase is under way in it'
    if os.path.exists(os.path.join(tree, 'tools', 'mednafen', '.git')):
        return 'it has a Mednafen checkout of its own'
    others = git('ls-files', '--others', '--exclude-standard', '-z', cwd=tree)
    new = [u for u in others.stdout.split('\0') if u and os.path.splitext(u)[1] not in ('.log', '.dmp')]
    if others.returncode or new:
        return f'files never committed: {" ".join(new[:3])}'
    if re.search(r'(?<![a-z0-9_\-])' + re.escape(os.path.basename(tree).lower()) + r'(?![a-z0-9_\-])', commands):
        return 'a running program names it'
    here = win_path(tree) + '/'
    if queued is None or any(q.startswith(here) for q in queued):
        return 'a run queued for the Saturn was made from it'
    strange = [f for f in disc_folders(tree) if not is_recorded(f)]
    if strange and not lean:
        return f'a disc in it that no build tool recorded: {os.path.relpath(strange[0], tree)}'
    newest = 0
    for path, st in walk(tree):
        if os.path.basename(path) == 'KEEP' and (not lean or expire.held(os.path.dirname(path), tree, False, time.time())):
            return f'{os.path.relpath(path, tree)}'
        if not stat.S_ISDIR(st.st_mode):
            newest = max(newest, st.st_mtime)
    own = False
    try:
        newest = max(newest, os.path.getmtime(os.path.join(folder, 'logs', 'HEAD')))
        with open(os.path.join(folder, 'logs', 'HEAD'), encoding='utf-8', errors='replace') as f:
            own = any(line.split('\t')[-1].startswith(('commit', 'merge', 'cherry-pick', 'rebase')) and 'Fast-forward' not in line
                      for line in f)
    except OSError:
        pass
    merged = merged_at(head, main)
    after = merged is None or newest > merged + 60
    left = sorted(unsaved_results(tree), key=lambda f: -f[1])
    loses = lean and (left or strange or not branch)        # a day, then, for its session to mark what should stay
    if newest > time.time() - (QUIET_SECONDS if own and not after and not loses else 86400):
        return f'{"worked in after its merge" if own and after else "written to"} at {time.strftime("%m-%d %H:%M", time.localtime(newest))}'
    if left and not lean:
        return (f'results saved nowhere else: {len(left)} files, {sum(s for _, s in left) / MB:.0f} MB, '
                f'such as {os.path.relpath(left[0][0], tree)}')
    # Windows won't rename a folder in which a program works or has a file open
    try:
        os.rename(tree, tree + DELETING)
        os.rename(tree + DELETING, tree)
    except OSError:
        return 'a program works in it'
    return None


def keep_results(tree, target):
    """Copies what a build can't make again and is small (scripts, notes, results, save states) from the tree's build/."""
    seen, count = set(), 0
    folders = [os.path.join(tree, 'build')]
    while folders:
        try:
            entries = list(os.scandir(folders.pop()))
        except OSError:
            continue
        for e in entries:
            st = os.lstat(e.path)
            if is_link(st):
                continue
            if stat.S_ISDIR(st.st_mode):
                if e.name not in NOT_RESULTS:
                    folders.append(e.path)
                continue
            if e.name == 'disc_files.txt' or not saved_by_drop(e.name, st.st_size):
                continue
            if e.name.lower().endswith('.bkr'):                   # every Mednafen started leaves its Saturn's save memory: each kind once
                with open(e.path, 'rb') as f:
                    data = f.read()
                if data in seen:
                    continue
                seen.add(data)
            to = os.path.join(target, os.path.relpath(e.path, tree))
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copy2(e.path, to)
            count += 1
    return count


def tree_fingerprint(path):
    count = size = 0
    for _, st in walk(path):
        if not stat.S_ISDIR(st.st_mode):
            count += 1
            size += st.st_size
    return count, size


def drop(name, asked=False, branch_too=False, own_accord=False):
    """Takes a worktree away, keeping what's only there: uncommitted changes become a patch and untracked files a copy,
    both in build/worktree_leftovers, and so do the small results in its build/ (keep_results). Refuses if it would lose commits or is in use. A finished tree (is_finished) goes
    at once; one with work not in main must also have gone a day unwritten, as a sign no session is still on it, unless
    the user asked (asked: then untracked files too big to keep aside go with the tree too). Its branch stays, unless
    branch_too and it is merged. Links are removed one by one first, and what they point at is checked afterwards."""
    trees = worktrees()
    main = trees[0][0]
    match = [t for t in trees[1:] if os.path.basename(t[0]).lower() == name.lower()]
    if not match:
        sys.exit(f'{name} is not a worktree (the main checkout can never be dropped)')
    tree, head, branch = match[0]
    if not branch and git('merge-base', '--is-ancestor', head, 'HEAD', cwd=main).returncode:
        sys.exit(f'{name}: {head[:7]} is on no branch and not in main; dropping it would lose the commit. Make a branch first')
    running = running_commands()
    if running is None:
        sys.exit('running programs could not be read')
    commands, followed = running
    if re.search(r'(?<![a-z0-9_\-])' + re.escape(os.path.basename(tree).lower()) + r'(?![a-z0-9_\-])', commands):
        sys.exit(f'{name}: a running program names it')
    items = list(walk(tree))
    newest = max((st.st_mtime for _, st in items if not stat.S_ISDIR(st.st_mode)), default=0)
    if not asked and newest > time.time() - 86400 and not is_finished(tree, head, main):
        sys.exit(f'{name}: written to within a day ({time.strftime("%m-%d %H:%M", time.localtime(newest))}), '
                 f'and not finished: its commit is not in main, or it has uncommitted changes')

    untracked = git('ls-files', '--others', '--exclude-standard', '-z', cwd=tree).stdout.split('\0')
    untracked = [u for u in untracked if u and not is_link(os.lstat(os.path.join(tree, u)))]
    too_big = [u for u in untracked if os.path.getsize(os.path.join(tree, u)) > LEFTOVER_MAX_MB * MB]
    if too_big and not asked:
        sys.exit(f'{name}: untracked files too big to keep aside: {too_big[:5]}')
    untracked = [u for u in untracked if u not in too_big]

    leftovers = os.path.join(main, 'build', 'worktree_leftovers')
    os.makedirs(leftovers, exist_ok=True)
    diff = git('diff', 'HEAD', cwd=tree)
    if diff.returncode:
        sys.exit(f'{name}: git diff failed: {diff.stderr.strip()}')
    if diff.stdout.strip():
        with open(os.path.join(leftovers, name + '.patch'), 'w', newline='\n') as f:
            f.write(diff.stdout)
    for u in untracked:
        target = os.path.join(leftovers, name, u)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(os.path.join(tree, u), target)

    lost = [(size, os.path.relpath(path, tree)) for path, size in unsaved_results(tree)]
    kept = keep_results(tree, os.path.join(leftovers, name))
    if lost:
        os.makedirs(os.path.join(leftovers, name), exist_ok=True)
        with open(os.path.join(leftovers, name, NOT_KEPT), 'w', encoding='utf-8') as f:
            f.write(f'Files that went with this worktree at {head[:7]}, by size:\n')
            f.writelines(f'{size:12}  {path}\n' for size, path in sorted(lost, reverse=True))

    ways_out = [path for path, st in items if is_link(st)]
    targets = {os.path.realpath(p) for p in ways_out}
    before = {t: tree_fingerprint(t) for t in targets if os.path.isdir(t)}
    for path in ways_out:
        os.unlink(path)
    left = [path for path, st in walk(tree) if is_link(st)]
    if left:
        sys.exit(f'{name}: links still there, stopping: {left[:5]}')
    # A log watcher holds its file open, and Windows won't move a folder with an open file in it; it allows the delete.
    for path in list(watched_in(tree, followed)):
        try:
            os.remove(path)
        except OSError:
            pass
    if not remove_unless_open(tree):
        sys.exit(f'{name}: something has a file open in it; its links are gone, the rest stays')
    for t, was in before.items():
        if tree_fingerprint(t) != was:
            sys.exit(f'STOP: {t} changed while {name} was dropped: {was} before, {tree_fingerprint(t)} now')
    git('worktree', 'prune', cwd=main)
    short = branch.split('/')[-1] if branch else ''
    line = f'{time.strftime("%Y-%m-%d %H:%M")}  dropped worktree {name} at {head[:7]}{" on " + branch if branch else ""}'
    line += f'; {kept} results kept' + ('; merged, by itself' if own_accord else '')
    if asked:
        line += ', the user asked' + (f'; untracked files too big to keep went with it: {" ".join(too_big)}' if too_big else '')
    print(f'{name}: gone, {kept} small results of its build/ kept in build/worktree_leftovers, {len(ways_out)} links removed first, what they point at unchanged. '
          f'To have it back: git worktree add ../{os.path.basename(tree)} {short or head[:7]}')
    if branch_too and short:
        gone = git('branch', '-d', short, cwd=main)
        if gone.returncode:
            print(f'{short}: branch kept, not merged into main (only git branch -D would take it, and nothing here runs that)')
        else:
            line += f'; branch {short} deleted (merged)'
            print(f'{short}: branch deleted, it was merged')
    with open(os.path.join(main, 'build', 'housekeep.log'), 'a') as f:
        f.write(line + '\n')


def test_is_done(name, dry):
    """Clears the captures of a test, by the rules of tools/expire.py."""
    trees = worktrees()
    main, path = trees[0][0], os.path.abspath(name)
    build = next((b for b in (os.path.join(t, 'build') for t, _, _ in trees)
                  if os.path.normcase(path).startswith(os.path.normcase(b) + os.sep)), None)
    if not build or not os.path.isdir(path):
        sys.exit(f'housekeep: {path} is no folder in a checkout\'s build/')
    parts = os.path.relpath(path, build).split(os.sep)
    if parts[0].lower() in expire.LEAVE or any(is_link(os.lstat(os.path.join(build, *parts[:n]))) for n in range(len(parts) + 1)):
        sys.exit(f'housekeep: {path} is not a test\'s folder')
    running, queued = running_commands(True), queued_sources(main)
    if running is None or queued is None:
        sys.exit('housekeep: could not read what is running or queued, so nothing was cleared')
    if not all(os.path.exists(os.path.join(main, 'build', f)) for f in ('housekeep.on', LEAN)):
        dry = True
    sizes = []

    def gone(folder, size, why):
        sizes.append(size)
        if not dry:
            with open(os.path.join(main, 'build', 'housekeep.log'), 'a') as f:
                f.write(f'{time.strftime("%Y-%m-%d %H:%M")}  {size / MB:6.0f} MB  {why}  {folder}\n')
    expiry = expire.Expiry(main, not dry, lambda f: named_by(running[0], f) or win_path(f) in queued, is_recorded, gone)
    for line in expiry.done(os.path.dirname(build), path):
        print(f'  stays: {line}')
    print(f'housekeep: {"would clear" if dry else "cleared"} {sum(sizes) / MB:.0f} MB of captures in {len(sizes)} folders of {path}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--if-due', action='store_true')
    ap.add_argument('--now-due', action='store_true', help=argparse.SUPPRESS)     # --if-due, found to be due by another checkout's copy
    ap.add_argument('--asked', action='store_true')
    ap.add_argument('--branch', action='store_true')
    ap.add_argument('--adds', type=float, default=DISC_GB)
    ap.add_argument('--over')
    ap.add_argument('command', nargs='?', choices=['drop', 'done', 'usage', 'check', 'made'])
    ap.add_argument('name', nargs='?')
    args = ap.parse_args()
    if args.command == 'drop':
        if not args.name:
            ap.error('drop needs a worktree name')
        if args.dry_run:
            ap.error('drop has no dry run')
        drop(args.name, args.asked, args.branch)
        return
    if args.command == 'done':
        if not args.name:
            ap.error("done needs the test's folder")
        mains = os.path.join(worktrees()[0][0], 'tools', 'housekeep.py')
        if os.path.exists(mains) and not os.path.samefile(mains, os.path.abspath(__file__)) and 'test_is_done' in open(mains, encoding='utf-8').read():
            sys.exit(subprocess.run([sys.executable, '-I', mains, 'done', os.path.abspath(args.name)] + ['--dry-run'] * args.dry_run).returncode)
        test_is_done(args.name, args.dry_run)
        return
    if args.command == 'made':
        if not args.name:
            ap.error('made needs the disc\'s folder')
        record_disc(args.name)
        return
    if args.command == 'check':
        check(args.adds, args.over)
        return
    if args.command == 'usage':
        trees = checkouts()
        show_usage(usage(trees[0], trees, lambda t: -1), len(trees))
        return
    if args.asked or args.branch:
        ap.error('--asked and --branch go with drop')
    if args.if_due:
        if not worktrees():
            return
        stamp = os.path.join(worktrees()[0][0], 'build', 'housekeep.stamp')
        try:
            if time.time() - os.path.getmtime(stamp) < DUE_SECONDS:
                return
        except OSError:
            pass
        os.makedirs(os.path.dirname(stamp), exist_ok=True)
        with open(stamp, 'w'):
            pass
    top = worktrees()[0][0]
    mains = os.path.join(top, 'tools', 'housekeep.py')
    if not args.dry_run and os.path.exists(mains) and not os.path.samefile(mains, os.path.abspath(__file__)):
        sys.stdout.flush()
        sys.exit(subprocess.run([sys.executable, '-I', mains] + (['--now-due'] if args.if_due else [])).returncode)
    auto = os.path.exists(os.path.join(top, 'build', 'housekeep.on'))
    if not auto and not args.dry_run:
        print('housekeep: only listing, as the main checkout has no build/housekeep.on')
    sweep(args.dry_run or not auto, args.if_due or args.now_due)


if __name__ == '__main__':
    main()
