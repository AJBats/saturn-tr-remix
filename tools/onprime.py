"""Runs a build or a Mednafen test on Prime, the testing PC in the basement, and lays its results in this checkout as if it had run here.

    python -I tools/onprime.py [options] -- SCRIPT [ARGS ...]

    python -I tools/onprime.py --why "door fix" -- tools/perfsoak.py run build/ps_X build/bot/CHAINK.rpl door --levels LEVEL6 --workers 1
    python -I tools/onprime.py --make "BUILD=build/ps_X REPLAY=build/bot/CHAINK.rpl PERF_SOAK=1 FMV=saturn" \\
        --each LEVEL1,LEVEL2 --why "door fix" -- tools/perfsoak.py run build/ps_X build/bot/CHAINK.rpl door --levels {each} --workers 1
    python -I tools/onprime.py --with build/spot.mcs -- build/myshots.py build/ps_X
    python -I tools/onprime.py --why "door fix" --make "BUILD=build/ds_X DEPTH_STUDY=1 HW_LOG=1 START_LEVEL=LVL_TR1_2"     (the disc, brought back)
    python -I tools/onprime.py --why "door fix" --make "build/data/LEVEL2.made build/data_ps1/LEVEL2.made"     (levels packed)
    python -I tools/onprime.py --why "door fix" --source -- tools/viewfaces.py make LEVEL8B

--make builds there first, from this checkout's source as it is, committed or not (make disc with those settings, or the
targets named among them: tools/primebuild.py). With no script after it the disc comes back to its place here; with one, the script
runs on it in the same job and the disc stays there unless --keep. With --each and --make the build is a job of its own, then one job a name.
Packed levels go to the main checkout's store, build/shared/levels, which of them to build/onprime/levels.json.
--fast: Prime's lane for short jobs that others wait for (30 minutes, 4 places, 4 GB at most); of --each with --make, the build alone.
--source sends what a build needs, but for the videos, for a script that packs or compiles by itself, and brings back what it changes in saturn/ too. SCRIPT runs there in a
folder laid out as this checkout: the tools, the game's source, both Mednafens, the trace home's settings and BIOS, the symbol reader, the
script's own folder's .py files, and whatever in this checkout its arguments name (a build folder: its program and disc; a
replay: the carries it has, which must have been made here). --with adds more, --env sets the script's environment. The checkout's whole path written in a sent .py
file is changed to the folder's there. What the script makes or changes under build/ comes back to the same place here.
A script that ends well but made nothing there, or an empty file, or whose own notes name a file it could not find, counts as
failed (--prints: it only prints). --each sends a job a name, {each} in the arguments standing for it, and waits for them all.

The queue, the space and the limits are Prime's own (prime.py in its share, which says so at its top): it is sent only
what it lacks. --dry prints the job and sends nothing. Ends with the script's exit code, or prime.py's own from 75 up.
What can't run there: a window for a person, the real Saturn, and what calls WSL (tools/replaycheck.py's side of the host).
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maintree import MAIN, ROOT  # noqa: E402
import homerig  # noqa: E402
import primebuild  # noqa: E402

THERE = 'tools/onprime_there.py'
NM = 'toolchain/gcc-14.2.0/sh2eb-elf/bin'
ALWAYS = ['tools/mednafen/mednafen_pgo.exe', 'tools/mednafen/src/mednafen.exe', 'build/trace_home/mednafen.cfg',
          'build/trace_home/firmware/sega_101.bin', 'build/trace_home/firmware/mpr-17933.bin', f'{NM}/sh2eb-elf-size.exe',
          f'{NM}/sh2eb-elf-objdump.exe', f'{NM}/sh2eb-elf-addr2line.exe', f'{NM}/sh2eb-elf-nm.exe',
          # what the picture judging loads from outside its own code, some of it without a word when it is missing
          'build/stepwise/vdp1lib.dll', 'build/crunch/vdp1lib.dll', 'build/mednafen_home/mednafen.cfg',
          'build/mednafen_home/firmware/sega_101.bin', 'build/mednafen_home/firmware/mpr-17933.bin']
# the source and the disc's level files: level ids, the trace's names, the faces and textures a picture is judged by
FOLDERS = ('openlara', 'saturn', 'renderer', 'external_resources/disc/files/DATA')
READ = ('.py', '.txt', '.json', '.html')        # of tools: the scripts and what they read
SAT = os.path.join(os.path.dirname(ROOT), 'mednafen_sat', 'mednafen_sat2.exe')      # satmodel.py's own emulator
NO_JOYSTICKS = 'tools/prime_dinput/dinput.dll'      # goes beside the emulators there: its .c says why
BUILD_FILES = ('0MAIN.elf', '0MAIN.BIN', '0MAIN.map')
BUILD_JOBS, BUILD_RAM, BUILD_DISK = 4, 2600, 1900       # a build's: programs at once, MB
FAST = dict(places=4, ram_mb=4000, limit_s=1800)        # the most a job of Prime's fast lane may ask for
# what comes back of a build, zipped: a disc about 190 and every level packed anew 90; the levels alone. All jobs of this
# project share 1000 there, set aside as each starts, so no more than is needed
DISC_BACK, LEVELS_BACK = 320, 120
CHANGED = ('.py', '.rpl', '.txt', '.cfg', '.json')      # copies there, their dates kept; the rest is shared and read-only


def find(rel):
    """rel in this checkout, or in the main one; of two folders, the one with a disc (results that came back make a
    folder here of the same name)."""
    paths = [os.path.join(root, rel) for root in (ROOT, MAIN) if os.path.exists(os.path.join(root, rel))]
    if paths:
        return next((path for path in paths if os.path.isdir(os.path.join(path, 'disc'))), paths[0])
    sys.exit(f'onprime.py: no {rel} here or in {MAIN}')


def inside(path):
    """path as the checkout has it (tools/x.py), or None if it is somewhere else."""
    full = os.path.abspath(os.path.join(ROOT, path))
    for root in (ROOT, MAIN):
        rel = os.path.relpath(full, root) if os.path.splitdrive(full)[0].lower() == os.path.splitdrive(root)[0].lower() else '..'
        if not rel.startswith('..'):
            return rel.replace(os.sep, '/')
    return None


def add(files, path):
    """A file, a build folder's program and disc, or a folder's files, by its place in the checkout."""
    rel = inside(path)
    if rel is None:
        sys.exit(f'onprime.py: {path} is outside the checkout')
    full = find(rel)
    if os.path.isfile(full):
        files[rel] = full
        if rel.endswith('.rpl'):
            carries = f'build/perfsoak/carries/{os.path.splitext(os.path.basename(rel))[0]}.txt'
            if os.path.exists(os.path.join(ROOT, carries)):
                files[carries] = os.path.join(ROOT, carries)
        return
    disc = os.path.join(full, 'disc')
    if os.path.isdir(disc):
        for name in BUILD_FILES:
            if os.path.exists(os.path.join(full, name)):
                files[f'{rel}/{name}'] = os.path.join(full, name)
        rel, full = rel + '/disc', disc
    for folder, _, names in os.walk(full):
        for name in names:
            path = os.path.join(folder, name)
            files[f'{rel}/{os.path.relpath(path, full)}'.replace(os.sep, '/')] = path


def memory(script, command):
    """MB for one emulator and the script that drives it: the everyday Mednafen holds the disc in memory (750 at its peak),
    mednafen_pgo.exe does not (400 in a whole level). Where it isn't plain which one the script starts, the larger."""
    with open(script, encoding='utf-8', errors='replace') as f:
        text = f.read()
    soak = 'soak=True' in text or 'soak=not a.plain' in text and '--plain' not in command
    return 500 if soak or any(c.endswith('mednafen_pgo.exe') for c in command) else 1000


def lane(a, spec):
    """spec, in Prime's fast lane if --fast asks for it."""
    if a.fast:
        spec['limit_s'] = min(spec['limit_s'], FAST['limit_s'])
        over = [f'{k} {spec[k]}' for k in FAST if spec[k] > FAST[k]]
        if over:
            sys.exit(f'onprime.py: too big for the fast lane ({", ".join(over)}; it takes {FAST}): without --fast, or smaller')
        spec['fast'] = True
    return spec


def building(a):
    """A job that only builds."""
    files, own = primebuild.needs(ROOT, MAIN, a.make.split())
    return dict(project='trremix', name=a.name or 'build', reason=a.why, command=[THERE, json.dumps(build_note(a, own))],
                files=listed(files, True), places=max(a.places, BUILD_JOBS), ram_mb=a.ram or BUILD_RAM, disk_mb=max(a.disk, BUILD_DISK),
                results_mb=a.results or (DISC_BACK if primebuild.goals(a.make.split()) == ['disc'] else LEVELS_BACK), limit_s=int(a.limit * 60))


def build_note(a, own):
    return dict(roots=[ROOT, MAIN], env={}, prints=a.prints or a.make is not None, builds=True, keep=a.keep or not a.command,
                make=None if a.make is None else a.make.split(), own=own, jobs=BUILD_JOBS, tracks=primebuild.shared_tracks(MAIN))


def listed(files, dated=False):
    """The job's list. dated: a build's, its source and the game's files with their dates, which make and the packer go by."""
    # an empty file always a copy: all of them are one file in Prime's store, and Windows allows a file 1,023 links
    def copied(rel):
        return rel.endswith(CHANGED) or dated and not rel.startswith(('toolchain/', 'toolbox/', 'build/')) and '(Track ' not in rel
    return [dict({'from': path, 'to': rel}, **({'copy': True} if copied(rel) or not os.path.getsize(path) else {})) for rel, path in sorted(files.items())]


def job(a, each):
    if not a.command:
        return building(a)
    command = [c.replace('{each}', each) for c in a.command] if each else list(a.command)
    script = inside(command[0])
    if script is None or not script.endswith('.py'):
        sys.exit(f'onprime.py: {command[0]} is no .py file of the checkout')
    command[0] = script
    files = {}
    for rel in ALWAYS:
        files[rel] = find(rel)
        if rel.endswith('.exe') and 'mednafen' in rel:
            files[os.path.dirname(rel) + '/dinput.dll'] = os.path.join(ROOT, NO_JOYSTICKS)
    for name in os.listdir(find(NM)):       # its DLLs
        if name.endswith('.dll'):
            files[f'{NM}/{name}'] = os.path.join(find(NM), name)
    for folder, folders, names in os.walk(os.path.join(ROOT, 'tools')):
        folders[:] = [f for f in folders if f not in ('mednafen', '__pycache__', 'crash_dumps')]
        for name in names:
            if name.endswith(READ):
                path = os.path.join(folder, name)
                files[os.path.relpath(path, ROOT).replace(os.sep, '/')] = path
    for folder in FOLDERS:
        add(files, folder)
    home = os.path.dirname(os.path.join(ROOT, script))
    for name in os.listdir(home):
        if name.endswith('.py'):
            files[f'{os.path.dirname(script)}/{name}'] = os.path.join(home, name)
    for arg in command[1:]:
        value = arg.split('=', 1)[-1] if arg.startswith('--') else arg
        rel = inside(value) if value and not value.startswith('-') else None
        if rel and rel != '.' and any(os.path.exists(os.path.join(r, rel)) for r in (ROOT, MAIN)):
            add(files, value)
    for path in a.extra:
        add(files, path)
    env = dict(v.split('=', 1) for v in a.env)
    with open(find(script), encoding='utf-8', errors='replace') as f:
        if os.path.basename(SAT) in f.read():
            env.setdefault('MEDNAFEN_EXE', SAT)
    for key, value in env.items():      # a file of the checkout named in a setting goes too, by its place there; any emulator
        if value.endswith('.exe') and os.path.exists(value) and not inside(value):
            files['tools/mednafen/' + os.path.basename(value)] = os.path.abspath(value)
            env[key] = '{work}/tools/mednafen/' + os.path.basename(value)
            continue
        if '=' not in value and os.path.exists(value) and inside(value):
            add(files, value)
            env[key] = '{work}/' + inside(value)
    name = '-'.join(v for v in (a.name or os.path.splitext(os.path.basename(script))[0], each) if v)
    note, places, ram = dict(roots=[ROOT, MAIN], env=env, prints=a.prints), a.places, a.ram or a.places * memory(find(script), command)
    if a.make is not None or a.source:
        more, own = primebuild.needs(ROOT, MAIN, None if a.make is None else a.make.split())
        files.update(more)
        note = dict(build_note(a, own), env=env, prints=a.prints)
        places, ram = max(places, BUILD_JOBS), a.ram or max(ram, BUILD_RAM)
        a.disk, a.results = max(a.disk, BUILD_DISK), a.results or (DISC_BACK if a.keep else LEVELS_BACK)
    return dict(project='trremix', name=name, reason=a.why, command=[THERE, json.dumps(note)] + command,
                files=listed(files, bool(note.get('builds'))),
                places=places, ram_mb=ram, disk_mb=a.disk, results_mb=a.results or 60, limit_s=int(a.limit * 60))


def bring(out, sent):
    """What the run made under build/, put in its place here; a file of saturn/ only if it is still as it was sent."""
    def place(rel):
        target = os.path.join(ROOT, rel)
        if rel.startswith('saturn/') and os.path.exists(target) and os.path.getmtime(target) != sent.get(rel):
            print(f'{rel} has changed here since it was sent: what came back stays in {out}', flush=True)
            return None
        return target
    tree, count = os.path.join(out, 'checkout'), 0
    for folder, _, names in os.walk(tree):
        for name in names:
            path = os.path.join(folder, name)
            target = os.path.join(ROOT, os.path.relpath(path, tree))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    return count + primebuild.bring(out, ROOT, MAIN, place)


def send(a, each, prime):
    spec = lane(a, job(a, each))
    out = os.path.join(ROOT, 'build', 'onprime', f'{spec["name"]}_{time.strftime("%m%d_%H%M%S")}')
    os.makedirs(out)
    path = os.path.join(out, 'job.json')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(spec, f, indent=1)
    sent = {f['to']: os.path.getmtime(f['from']) for f in spec['files'] if f['to'].startswith('saturn/')}
    code = subprocess.run([sys.executable, '-I', prime, 'run', path, '--out', out]).returncode
    print(f'{spec["name"]}: exit {code}, {bring(out, sent)} files brought back; its output is in {out}', flush=True)
    return code


def main():
    argv = sys.argv[1:]
    at = argv.index('--') if '--' in argv else len(argv)
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--make', help='build there first: make disc with these settings, or the targets named among them')
    p.add_argument('--source', action='store_true', help='send what a build needs')
    p.add_argument('--fast', action='store_true', help='ahead of the waiting tests: for a build or another short job others wait for')
    p.add_argument('--keep', action='store_true', help='bring the disc back though a script follows')
    p.add_argument('--with', dest='extra', action='append', default=[], help='another file or folder of the checkout')
    p.add_argument('--env', action='append', default=[], help='NAME=VALUE for the script (MEDNAFEN_EXE=another emulator)')
    p.add_argument('--each', default='', help='a job for each of these names, {each} in the arguments')
    p.add_argument('--name'), p.add_argument('--why', required=True)
    p.add_argument('--places', type=int, default=1, help='emulators it runs at once')
    p.add_argument('--ram', type=int, help='MB, all its programs together: Prime sets it aside, and '
                   'ends a job that takes more (default: --places times 500 for the soak emulator, 1000 for the everyday one)')
    p.add_argument('--disk', type=int, default=500, help='MB it writes there')
    p.add_argument('--results', type=int, help='MB that come back: Prime sets them aside as the job starts (default 60; a build 120, with its disc 320)')
    p.add_argument('--limit', type=float, default=120, help='minutes')
    p.add_argument('--prints', action='store_true', help='all it gives is what it prints: no files under build/ is no failure')
    p.add_argument('--dry', action='store_true')
    a = p.parse_args(argv[:at])
    a.command = argv[at + 1:]
    if not a.command and a.make is None:
        sys.exit(__doc__)
    if not a.dry and not os.environ.get('PRIME_SHARE'):     # prime.py reads it too
        # by address: this PC often fails to find Prime by its name; the sign-in Windows keeps is for exactly this
        os.environ['PRIME_SHARE'] = homerig.setting('prime_share')
    names = [n for n in a.each.split(',') if n] or ['']
    if a.dry:
        print(json.dumps(lane(a, job(a, names[0])), indent=1))
        return
    share = os.path.join(os.environ['PRIME_SHARE'], 'prime.py')
    try:
        with open(share, 'rb') as f:
            text = f.read()
    except OSError as e:
        sys.exit(f'onprime.py: Prime\'s share does not open ({e}): is Prime on, and this PC signed in to it?')
    folder = tempfile.mkdtemp(prefix='onprime_')
    prime = os.path.join(folder, 'prime.py')        # today's, the same through the whole run
    with open(prime, 'wb') as f:
        f.write(text)
    if a.make is not None and names != ['']:        # one build for all of them
        code = send(argparse.Namespace(**dict(vars(a), command=[], name=(a.name or 'each') + '_build')), '', prime)
        if code:
            sys.exit(code)
        a.make, a.fast = None, False
    with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
        codes = list(pool.map(lambda n: send(a, n, prime), names))
    sys.exit(max(codes))


if __name__ == '__main__':
    main()
