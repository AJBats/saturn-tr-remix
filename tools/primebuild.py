"""The game built on Prime, the testing PC, in a job of tools/onprime.py (--make, --source): what a build needs, and how it runs there.

Prime has a bare Python and nothing else, so the job brings make, a POSIX shell with the programs the Makefile calls (Git for
Windows' own), this PC's Python with the packer's packages, the SH-2 and 68000 toolchains, the game's files and the checkout's source. A level packed before, by this
checkout or the main one, goes along (build/shared/levels, tools/sharelevel.py), so only what changed is packed there; one
packed there comes back to the same store.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

BOX = 'toolbox/usr/bin'
SHELL = ('sh bash cmp sed mkdir echo test touch cp mv rm rmdir grep uname cat find sort dirname basename head tail tr wc xargs cut date true '
         'false env expr printf ls uniq gawk awk tee stat nice cygpath sleep diff ln chmod').split()
SETS = ('data', 'data_ps1', 'data_anti', 'data_hue', 'data_both')
PYTHON = 'toolbox/python'
PACKAGES = ('numpy', 'numpy.libs', 'scipy', 'scipy.libs', 'PIL')
KEYS = 'build/onprime/levels.json'          # the packed level each set's level was in this checkout's last build there
DATES = 'build/onprime/dates.json'           # the game files', to the last digit: a packed level's key goes by them (tools/sharelevel.py)
GAME = ('disc/files', 'ps1/files/files/PSXDATA', 'ps1/files/files/DELDATA')
NOT_GAME = '/disc/files/FMV/'               # the retail videos: only for a disc that has them


# ---- this PC's side

def level_keys(root, main):
    """The packed levels that the last builds of this checkout and the main one were made of."""
    keys = set()
    for base in (root, main):
        for made in glob.glob(os.path.join(base, 'build', 'data*', '*.made')):
            with open(made) as f:
                keys.add(f.read().strip())
    path = os.path.join(root, KEYS)
    if os.path.exists(path):
        with open(path) as f:
            keys |= set(json.load(f).values())
    return keys


def needs(root, main, settings):
    """{place in the checkout: file here} for a build with these make settings (None: for a script that packs or compiles by
    itself, which no videos go with), and make's own settings there."""
    files = {}

    def folder(path, to):
        for at, _, names in os.walk(path):
            for name in names:
                full = os.path.join(at, name)
                files[f'{to}/{os.path.relpath(full, path)}'.replace(os.sep, '/')] = full
    listed = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=root, capture_output=True, check=True)
    for rel in listed.stdout.decode().split('\0'):
        if rel and os.path.isfile(os.path.join(root, rel)):
            files[rel] = os.path.join(root, rel)
    git = os.path.dirname(os.path.dirname(shutil.which('git')))
    usr = next(u for u in (os.path.join(p, 'usr', 'bin') for p in (git, os.path.dirname(git))) if os.path.exists(os.path.join(u, 'msys-2.0.dll')))
    for name in SHELL:
        files[f'{BOX}/{name}.exe'] = os.path.join(usr, name + '.exe')
    for path in glob.glob(os.path.join(usr, 'msys-*.dll')):
        files[f'{BOX}/{os.path.basename(path)}'] = path
    files[f'{BOX}/make.exe'] = shutil.which('make')
    folder(os.path.join(main, 'toolchain', 'gcc-14.2.0', 'sh2eb-elf'), 'toolchain/gcc-14.2.0/sh2eb-elf')
    folder(os.path.join(main, 'toolchain', 'm68k'), 'toolchain/m68k')
    lib = os.path.join(sys.base_prefix, 'Lib')
    for path in glob.glob(os.path.join(sys.base_prefix, '*.exe')) + glob.glob(os.path.join(sys.base_prefix, '*.dll')):
        files[f'{PYTHON}/{os.path.basename(path)}'] = path
    folder(os.path.join(sys.base_prefix, 'DLLs'), f'{PYTHON}/DLLs')
    for name in os.listdir(lib):
        if os.path.isfile(os.path.join(lib, name)):
            files[f'{PYTHON}/Lib/{name}'] = os.path.join(lib, name)
        elif name not in ('site-packages', 'test', 'idlelib', 'ensurepip', 'tkinter', 'turtledemo', 'lib2to3'):
            folder(os.path.join(lib, name), f'{PYTHON}/Lib/{name}')
    import numpy
    site = os.path.dirname(os.path.dirname(numpy.__file__))
    for name in PACKAGES:
        folder(os.path.join(site, name), f'{PYTHON}/Lib/site-packages/{name}')
    files = {k: v for k, v in files.items() if '/__pycache__/' not in k and not ('/scipy/' in k and '/tests/' in k)}
    er = os.path.join(main, 'external_resources')
    for part in GAME:
        folder(os.path.join(er, part), f'external_resources/{part}')
    for name in os.listdir(os.path.join(er, 'disc')):
        if os.path.isfile(os.path.join(er, 'disc', name)):
            files[f'external_resources/disc/{name}'] = os.path.join(er, 'disc', name)
    dates = json.dumps({to: os.stat(path).st_mtime_ns for to, path in sorted(files.items()) if to.startswith('external_resources/')})
    path = os.path.join(root, DATES)
    if not os.path.exists(path) or open(path).read() != dates:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(dates)
    files[DATES] = path
    usa = os.path.join(er, 'tomb_raider_usa')
    for name in os.listdir(usa):
        if '(Track 01)' not in name:        # the disc's own data track: only its audio tracks go on ours
            files[f'external_resources/tomb_raider_usa/{name}'] = os.path.join(usa, name)
    for key in level_keys(root, main):
        folder(os.path.join(main, 'build', 'shared', 'levels', key), f'build/shared/levels/{key}')
    own = ['HAVE_PS1=yes'] if glob.glob(os.path.join(er, 'ps1', '*(Track 01).bin')) else []
    videos = settings is not None and goals(settings) == ['disc']
    if not videos or 'FMV=saturn' not in settings:
        files = {k: v for k, v in files.items() if NOT_GAME not in '/' + k}
    if not videos:
        own += ['FMV=saturn']
    elif 'FMV=saturn' not in settings:
        tools = ['fmvpack.py', 'cinepak.py', 'fmvplan.py', 'lossless.py', 'mdec.py']
        text = [[open(os.path.join(r, 'tools', t), encoding='utf-8').read() for t in tools] for r in (root, main)]
        if text[0] != text[1]:
            sys.exit("onprime.py: this checkout's video tools are not the main one's, so its videos can't be the ones sent: FMV=saturn")
        folder(os.path.join(main, 'build', 'fmv'), 'build/fmv')
        files = {k: v for k, v in files.items() if not k.startswith('build/fmv/cache/')}
        own += ['-o', 'build/fmv/made']     # as they are, whatever the dates
    import viewfaces
    viewfaces.program()
    for name in ('viewfaces.exe', 'viewfaces.sha1'):
        files[f'build/viewfaces/{name}'] = os.path.join(root, 'build', 'viewfaces', name)
    for setting in settings or []:          # a file a setting names that git doesn't keep: REPLAY=build/bot/X.rpl
        name = setting.partition('=')[2]
        path = next((p for p in (os.path.join(r, name) for r in (root, main)) if os.path.isfile(p)), None) if name else None
        if path:
            files.setdefault(name, path)
    described = subprocess.run(['git', 'describe', '--always', '--dirty', '--abbrev=7'], cwd=root, capture_output=True, text=True).stdout.strip()
    return files, own + [f'BUILD_ID={described or "unknown"}']


def shared_tracks(main):
    return [os.path.basename(p) for p in glob.glob(os.path.join(main, 'build', 'shared', 'track_*.bin'))]


def bring(out, root, main, place):
    """What a build sent back (built.zip): the checkout's files each to place(rel), which is where they go or None to leave them
    in out; packed levels and tracks to the main checkout's store; the disc's other tracks as links to this PC's copies.
    The number of files."""
    path = os.path.join(out, 'built.zip')
    if not os.path.exists(path):
        return 0
    import links
    store, count = os.path.join(main, 'build', 'shared'), 0
    levels = {}
    with zipfile.ZipFile(path) as z:
        def extract(name, target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(name) as f, open(target + '.part', 'wb') as g:
                shutil.copyfileobj(f, g, 1 << 20)
            links.put(target + '.part', target)
        names = z.namelist()
        for name in names:
            top, _, rel = name.partition('/')
            if top == 'checkout':
                extract(name, place(rel) or os.path.join(out, 'checkout', *rel.split('/')))
                count += 1
            elif rel.startswith('levels/'):
                levels.setdefault(rel.split('/')[1], []).append(name)
            elif top == 'shared' and not os.path.exists(os.path.join(store, rel)):
                extract(name, os.path.join(store, rel))
                links.lock(os.path.join(store, rel))
        for key, files in levels.items():
            entry = os.path.join(store, 'levels', key)
            if os.path.exists(entry):
                continue
            work = tempfile.mkdtemp(prefix='packing_', dir=os.path.join(store, 'levels'))
            for name in files:
                target = os.path.join(work, name.rsplit('/', 1)[1])
                extract(name, target)
                if not target.endswith('manifest.json'):
                    links.lock(target)
            os.rename(work, entry)
        same = json.loads(z.read('links.json')) if 'links.json' in names else {}
    for rel, source in same.items():
        target, source = os.path.join(root, rel), os.path.join(main, source)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if not (os.path.exists(target) and os.path.samefile(target, source)):
            temp = f'{target}.{os.getpid()}.tmp'
            os.link(source, temp)
            links.put(temp, target)
    import housekeep
    import mkdisc
    for rel in names:
        if rel.startswith('checkout/build/') and rel.endswith('/disc/' + os.path.basename(rel)) and rel.endswith('_track01.iso'):
            mkdisc.compress(os.path.join(root, *rel.split('/')[1:]))
    for folder in {os.path.dirname(rel) for rel in names if rel.startswith('checkout/build/') and '/disc/' in rel}:
        housekeep.record_disc(os.path.join(root, *folder.split('/')[1:]))       # as made now: when it goes by itself
    os.remove(path)
    return count


# ---- Prime's side

def dates(work):
    """The game's files given the dates they have on the sender's PC."""
    with open(os.path.join(work, DATES)) as f:
        for rel, ns in json.load(f).items():
            path = os.path.join(work, rel)
            if os.path.exists(path):
                os.utime(path, ns=(ns, ns))


def python(work):
    """The Python sent."""
    return os.path.join(work, *PYTHON.split('/'), 'python.exe')


def settings_there(work, own):
    """make's variables there. MAIN_ROOT: the folder is its own main checkout, as it has no git."""
    return [f'MAIN_ROOT={work.replace(os.sep, "/")}', f'PY={python(work).replace(os.sep, "/")} -I'] + [v for v in own if '=' in v]


def environment(work, own):
    """With make, a shell and the compilers' needs on the PATH; a script's own make gets the variables from MAKEFLAGS."""
    os.makedirs(os.path.join(work, 'toolbox', 'tmp'), exist_ok=True)
    box = os.path.join(work, *BOX.split('/'))
    return dict(os.environ, PATH=os.pathsep.join([box, os.path.dirname(python(work)), os.environ.get('PATH', '')]), OS='Windows_NT',
                MAKEFLAGS=' '.join(v.replace(' ', '\\ ') for v in settings_there(work, own)))


def goals(settings):
    return [a for a in settings if '=' not in a or a.startswith('-')] or ['disc']


def make(work, settings, own, jobs):
    """make with these settings in work; its exit code."""
    args = goals(settings)
    env = environment(work, own)
    del env['MAKEFLAGS']
    command = [os.path.join(work, *BOX.split('/'), 'make.exe'), f'-j{jobs}'] + settings_there(work, own) + [v for v in own if '=' not in v]
    print('make ' + ' '.join(settings), flush=True)
    log = os.path.join(work, 'build', 'onprime_make.log')
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w') as f:
        code = subprocess.run(command + args + [a for a in settings if a not in args], cwd=work, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
    with open(log, encoding='utf-8', errors='replace') as f:
        lines = f.read().splitlines()
    print('\n'.join(line[:400] for line in lines if code and ('rror' in line or '***' in line)) or '\n'.join(line[:200] for line in lines[-3:]), flush=True)
    print(f'make: exit {code}', flush=True)
    return code


def hand_back(work, results, had, has_tracks, made, disc):
    """results/built.zip: the files made, the levels packed here, the last build's keys, and for a disc that goes back, which
    of the sender's own files its tracks are (links.json)."""
    store = os.path.join(work, 'build', 'shared')
    send = {}
    for key in set(os.listdir(os.path.join(store, 'levels')) if os.path.isdir(os.path.join(store, 'levels')) else ()) - set(had):
        if os.path.exists(os.path.join(store, 'levels', key, 'manifest.json')):
            for name in os.listdir(os.path.join(store, 'levels', key)):
                send[f'shared/levels/{key}/{name}'] = os.path.join(store, 'levels', key, name)
    keys = {}
    for name in SETS:
        for marker in glob.glob(os.path.join(work, 'build', name, '*.made')):
            with open(marker) as f:
                keys[f'{name}/{os.path.basename(marker)[:-5]}'] = f.read().strip()
    known = {}
    for folder in (os.path.join(work, 'external_resources', 'tomb_raider_usa'), store):
        for name in os.listdir(folder) if os.path.isdir(folder) else ():
            path = os.path.join(folder, name)
            if os.path.isfile(path):
                s = os.stat(path)
                known[s.st_dev, s.st_ino] = os.path.relpath(path, work).replace(os.sep, '/')
    same = {}
    for rel in made:
        s = os.stat(os.path.join(work, rel))
        source = known.get((s.st_dev, s.st_ino))
        if '/disc/' not in rel or source is None:
            send[f'checkout/{rel}'] = os.path.join(work, rel)
        else:
            same[rel] = source
            if source.startswith('build/shared/') and os.path.basename(source) not in has_tracks:
                send['shared/' + os.path.basename(source)] = os.path.join(work, rel)
    with zipfile.ZipFile(os.path.join(results, 'built.zip'), 'w', zipfile.ZIP_DEFLATED, compresslevel=1, strict_timestamps=False) as z:
        for name, path in sorted(send.items()):
            z.write(path, name)
        if keys:
            z.writestr('checkout/' + KEYS, json.dumps(keys, indent=0, sort_keys=True))
        if disc:
            z.writestr('links.json', json.dumps(same))
