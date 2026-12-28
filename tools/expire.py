"""What tools/housekeep.py clears of the tests' output, so that ordinary work stays level (Alan's rules, 2026-12-25):

  - A raw capture goes DAYS after the last file was written in its folder: save states, pictures, frame dumps,
    recordings and logs over BIG_TEXT. Scripts, notes, tables and small results stay.
  - A test disc anywhere under build/, the PlayStation's too: one that a build tool recorded an hour after its last
    write, any other after DAYS. Only the disc's own files go; what else lies in the folder stays.
  - A Mednafen home (build/.../NAME_home) loses its settings and BIOS a day after its last run (tools/medhome.py);
    what the user saved in one, states and all, stays. The BIOS files in the others become links to one copy.

To hold something longer: a file KEEP in its folder or in one above it, its first line `until 2027-01-31: why`. A KEEP
without a date holds for UNDATED_DAYS in a worktree, and until it is given a date in the main checkout.

Never touched: anything last written before SINCE (the older references are Alan's to judge), what the notes name
(OPEN_ISSUES.md, docs/ and the project's memory), files and folders called user* or alan*, and the folders in LEAVE.
"""
import datetime
import glob
import os
import re
import stat
import time

import links
import medhome

SINCE = time.mktime((2026, 12, 22, 16, 0, 0, 0, 0, -1))
DAYS = 3
UNDATED_DAYS = 14
QUIET = 3600
MB = 1024 ** 2
BIG_TEXT = MB
RAW = {'.mcs', '.npz', '.png', '.bmp', '.ppm', '.mkv', '.avi', '.rgb', '.wav', '.counts', '.pickle', '.pkl'} | {f'.mc{i}' for i in range(10)}
TEXT = {'.txt', '.log', '.csv', '.jsonl', '.json'}
LEAVE = {'disc', 'data', 'data_ps1', 'data_anti', 'data_hue', 'gen', 'obj', 'planes', 'shared', 'fmv', 'video', 'satqueue', 'made_discs',
         'usage', 'worktree_leftovers', 'card_before_1221', 're_study', 'save_states', 'curves', 'release', 'builder_venv'}
DATA_TRACK = re.compile(r'(_track0?1|\(track 0?1\))\.(iso|bin)$', re.I)
THEIRS = re.compile(r'(^|/)(user|alan)', re.I)       # what Alan saved or a session put aside for him
TRACK = re.compile(r'(_track\d+|\(track \d+\))\.(iso|bin)$', re.I)
SEEDS = {'mednafen_home', 'trace_home', 'lab_home'}     # the homes others are copied from
# what a run's own command line leaves in the settings
RUN_SETTINGS = {'nothrottle', 'sound', 'sound.volume', 'sound.driver', 'cd.image_memcache', 'filesys.fname_sav', 'video.glvsync',
                'ss.dbg_cem', 'command.toggle_wireframe'}


def is_link(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, 'st_file_attributes', 0) & 0x400)


def held(folder, build, in_main, now):
    """Whether a KEEP in folder or above it, up to build/, still holds it."""
    while True:
        mark = os.path.join(folder, 'KEEP')
        if os.path.isfile(mark):
            try:
                with open(mark, encoding='utf-8', errors='replace') as f:
                    until = re.match(r'\s*until (\d{4})-(\d\d)-(\d\d)', f.readline(200))
            except OSError:
                return True
            if until:
                try:
                    end = datetime.date(*map(int, until.groups())) + datetime.timedelta(days=1)
                    if now < time.mktime(end.timetuple()):
                        return True
                except ValueError:
                    return True
            elif in_main or now < os.path.getmtime(mark) + UNDATED_DAYS * 86400:
                return True
        if os.path.normcase(folder) == os.path.normcase(build) or len(folder) <= len(build):
            return False
        folder = os.path.dirname(folder)


def cited(main):
    """The paths under build/ that the notes name, lowercase: a file, or a folder at least two deep."""
    memory = os.path.join(os.path.expanduser('~'), '.claude', 'projects', re.sub(r'[^A-Za-z0-9]', '-', os.path.dirname(main)), 'memory')
    found = set()
    for path in (glob.glob(os.path.join(glob.escape(main), '*.md')) + glob.glob(os.path.join(glob.escape(main), 'docs', '*.md'))
                 + glob.glob(os.path.join(glob.escape(memory), '*.md'))):
        with open(path, encoding='utf-8', errors='replace') as f:
            found |= {m.rstrip('./').lower() for m in re.findall(r'build/([\w./\-]+)', f.read())}
    return {p for p in found if '/' in p or '.' in p}


def is_cited(rel, names):
    rel = rel.lower()
    parts = rel.split('/')
    return any('/'.join(parts[:n]) in names for n in range(1, len(parts) + 1))


def folders(build):
    """Every folder under build/ as (path, files as (name, stat)), no link entered."""
    waiting = [build]
    while waiting:
        folder = waiting.pop()
        files = []
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_link(st):
                continue
            if stat.S_ISDIR(st.st_mode):
                if folder != build or e.name.lower() not in LEAVE:
                    waiting.append(e.path)
            else:
                files.append((e.name, st))
        yield folder, files


def settings(path):
    return {line.strip() for line in medhome.read(path).split(b'\n') if line[:1] != b';'}


def differ_in(mine, seed):
    """The names of the settings that differ."""
    return {line.split(b' ', 1)[0].decode(errors='replace') for line in mine ^ seed}


class Expiry:
    """act: what goes is removed; without it, only told. named(folder): whether a running program names it.
    recorded(folder): whether a build tool recorded the disc there. gone(path, bytes, why) is told of each removal."""

    def __init__(self, main, act, named, recorded, gone, now=None):
        self.main, self.act, self.named, self.recorded, self.gone = main, act, named, recorded, gone
        self.now = now or time.time()
        self.cited = cited(main)
        self.seeds = [settings(p) for p in (os.path.join(main, 'build', *h, medhome.SETTINGS) for h in
                                            (('mednafen_home',), ('trace_home',), ('ps1', 'home'))) if os.path.exists(p)]
        self.linked = 0

    def tree(self, tree):
        build = os.path.join(tree, 'build')
        if not os.path.isdir(build) or is_link(os.lstat(build)):
            return
        in_main = os.path.normcase(tree) == os.path.normcase(self.main)
        for folder, files in folders(build):
            try:
                self.folder(folder, build, in_main, files)
            except OSError:             # another session's program took something away meanwhile
                pass

    def folder(self, folder, build, in_main, files):
        rel = os.path.relpath(folder, build).replace(os.sep, '/')
        home = next((p for p in rel.split('/') if p.endswith('_home') or p == 'home'), None)
        if home:
            if rel.split('/')[-1] == home and home.endswith('_home') and home not in SEEDS and files:
                self.home(folder, build, in_main, files)
            return
        if files:
            self.captures(folder, build, rel, in_main, files)
            if any(DATA_TRACK.search(n) for n, _ in files):
                self.disc(folder, build, rel, in_main, files)

    def captures(self, folder, build, rel, in_main, files):
        newest = max(st.st_mtime for _, st in files)
        if newest > self.now - DAYS * 86400:
            return
        old = []
        for name, st in files:
            ext = os.path.splitext(name)[1].lower()
            path = name if rel == '.' else f'{rel}/{name}'
            if (st.st_mtime >= SINCE and (ext in RAW or ext in TEXT and st.st_size > BIG_TEXT) and not THEIRS.search(path)
                    and not is_cited(path, self.cited)):
                old.append((name, st.st_size))
        if not old or held(folder, build, in_main, self.now) or rel != '.' and self.named(folder):
            return
        size = count = 0
        for name, n in old:
            try:
                if self.act:
                    links.discard(os.path.join(folder, name))
                size, count = size + n, count + 1
            except OSError:
                pass
        if count:
            self.gone(folder, size, f'{count} captures {DAYS} days old')

    def disc(self, folder, build, rel, in_main, files):
        ours = self.recorded(folder)
        tracks = [(n, st) for n, st in files if TRACK.search(n)]
        data = [(n, st) for n, st in tracks if DATA_TRACK.search(n)]
        newest = max(st.st_mtime for n, st in files if (n, st) in data or n.lower().endswith('.cue'))
        if (newest < SINCE or newest > self.now - (QUIET if ours else DAYS * 86400) or is_cited(rel, self.cited)
                or held(folder, build, in_main, self.now) or self.named(folder)):
            return
        size = sum(st.st_size for _, st in data)
        if self.act:
            first = os.path.join(folder, data[0][0])
            try:        # Windows refuses while a program has the disc open
                os.rename(first, first + '~')
                os.rename(first + '~', first)
                for n, _ in tracks + [f for f in files if f[0].lower().endswith('.cue')]:
                    links.discard(os.path.join(folder, n))
                if not os.listdir(folder):
                    os.rmdir(folder)
            except OSError:
                return
        self.gone(folder, size, 'test disc' if ours else f'test disc {DAYS} days old')

    def home(self, folder, build, in_main, files):
        firmware = os.path.join(folder, 'firmware')
        names = dict(files)
        if medhome.SETTINGS not in names:
            return
        newest = max(st.st_mtime for _, st in files)
        bios = [os.path.join(firmware, n) for n in medhome.SHARED if os.path.exists(os.path.join(firmware, n))]
        single = [p for p in bios if os.lstat(p).st_nlink == 1]
        if newest < self.now - 86400 and not held(folder, build, in_main, self.now) and not self.named(folder):
            mine = settings(os.path.join(folder, medhome.SETTINGS))
            if any(differ_in(mine, seed) <= RUN_SETTINGS for seed in self.seeds):
                size = names[medhome.SETTINGS].st_size + sum(os.path.getsize(p) for p in single)
                if not self.act or medhome.clear(folder):
                    self.gone(folder, size, 'settings of a Mednafen')
                    return
        self.single = getattr(self, 'single', []) + single

    def link_bios(self, dry):
        """The BIOS copies left in homes made links to the shared one: the bytes compared, nothing lost."""
        original = {}
        for name in medhome.SHARED:
            path = os.path.join(self.main, 'build', 'mednafen_home', 'firmware', name)
            if os.path.exists(path):
                original[name] = medhome.read(path)
        for path in getattr(self, 'single', []):
            name = os.path.basename(path)
            try:
                if name in original and os.path.getsize(path) == len(original[name]) and (dry or medhome.read(path) == original[name]):
                    if not dry:
                        medhome.place(name, original[name], path, self.main)
                    self.linked += len(original[name])
            except OSError:
                pass
        return self.linked
