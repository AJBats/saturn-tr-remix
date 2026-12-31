"""Runs a Mednafen test on Prime, the testing PC in the basement, and lays its results in this checkout as if it had run here.

    python -I tools/onprime.py [options] -- SCRIPT [ARGS ...]

    python -I tools/onprime.py --why "door fix" -- tools/perfsoak.py run build/ps_X build/bot/CHAINK.rpl door --levels LEVEL6 --workers 1
    python -I tools/onprime.py --make "BUILD=build/ps_X REPLAY=build/bot/CHAINK.rpl PERF_SOAK=1 FMV=saturn" \\
        --each LEVEL1,LEVEL2 --why "door fix" -- tools/perfsoak.py run build/ps_X build/bot/CHAINK.rpl door --levels {each} --workers 1
    python -I tools/onprime.py --with build/spot.mcs -- build/myshots.py build/ps_X

--make builds the disc here first (make disc with those settings); a build that fails sends nothing. SCRIPT runs there in a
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


def job(a, each):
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
    return dict(project='trremix', name=name, reason=a.why,
                command=[THERE, json.dumps(dict(roots=[ROOT, MAIN], env=env, prints=a.prints))] + command,
                files=[dict({'from': path, 'to': rel}, **({'copy': True} if rel.endswith(CHANGED) else {}))
                       for rel, path in sorted(files.items())],
                places=a.places, ram_mb=a.ram or a.places * memory(find(script), command), disk_mb=a.disk, results_mb=a.results, limit_s=int(a.limit * 60))


def bring(out):
    """What the run made under build/, put in its place here."""
    tree, count = os.path.join(out, 'checkout'), 0
    for folder, _, names in os.walk(tree):
        for name in names:
            path = os.path.join(folder, name)
            target = os.path.join(ROOT, os.path.relpath(path, tree))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    return count


def send(a, each, prime):
    spec = job(a, each)
    out = os.path.join(ROOT, 'build', 'onprime', f'{spec["name"]}_{time.strftime("%m%d_%H%M%S")}')
    os.makedirs(out)
    path = os.path.join(out, 'job.json')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(spec, f, indent=1)
    code = subprocess.run([sys.executable, '-I', prime, 'run', path, '--out', out]).returncode
    print(f'{spec["name"]}: exit {code}, {bring(out)} files brought back; its output is in {out}', flush=True)
    return code


def main():
    argv = sys.argv[1:]
    if '--' not in argv:
        sys.exit(__doc__)
    at = argv.index('--')
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--make', help='make disc with these settings first')
    p.add_argument('--with', dest='extra', action='append', default=[], help='another file or folder of the checkout')
    p.add_argument('--env', action='append', default=[], help='NAME=VALUE for the script (MEDNAFEN_EXE=another emulator)')
    p.add_argument('--each', default='', help='a job for each of these names, {each} in the arguments')
    p.add_argument('--name'), p.add_argument('--why', required=True)
    p.add_argument('--places', type=int, default=1, help='emulators it runs at once')
    p.add_argument('--ram', type=int, help='MB, all its programs together: Prime sets it aside, and '
                   'ends a job that takes more (default: --places times 500 for the soak emulator, 1000 for the everyday one)')
    p.add_argument('--disk', type=int, default=500, help='MB it writes there')
    p.add_argument('--results', type=int, default=60, help='MB that come back: Prime sets them aside at once')
    p.add_argument('--limit', type=float, default=120, help='minutes')
    p.add_argument('--prints', action='store_true', help='all it gives is what it prints: no files under build/ is no failure')
    p.add_argument('--dry', action='store_true')
    a = p.parse_args(argv[:at])
    a.command = argv[at + 1:]
    if not a.command:
        sys.exit('onprime.py: no script after --')
    if not a.dry and not os.environ.get('PRIME_SHARE'):     # prime.py reads it too
        # by address: this PC often fails to find Prime by its name; the sign-in Windows keeps is for exactly this
        os.environ['PRIME_SHARE'] = homerig.setting('prime_share')
    if a.make and subprocess.run(['make', '-j4', 'disc'] + a.make.split(), cwd=ROOT).returncode:
        sys.exit('onprime.py: the build failed, nothing was sent')
    names = [n for n in a.each.split(',') if n] or ['']
    if a.dry:
        print(json.dumps(job(a, names[0]), indent=1))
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
    with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
        codes = list(pool.map(lambda n: send(a, n, prime), names))
    sys.exit(max(codes))


if __name__ == '__main__':
    main()
