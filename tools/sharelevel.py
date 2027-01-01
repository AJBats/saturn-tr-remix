"""A packed level, kept once for every worktree: linked to if some checkout has packed the same already, packed here if not.

    sharelevel.py [--packer pack_hue.py] SHARED OUT.PKD DATA_DIR PSXDATA_DIR ROOT_OF_BOTH INPUT [INPUT ...]     run by make, the switches in the
                                                                                         environment

SHARED/KEY (build/shared/levels of the main checkout) holds a level's files as tools/pack_level.py wrote them. KEY is a
fingerprint of all they are made from: each INPUT's name and contents, the packer's own programs among them (a game file's
name, size and date), every switch those programs read from the environment, and the versions of Python, NumPy and Pillow.
So a change to any of them packs the level again, and only the levels it is a part of.

The packer is watched as it runs. Another file of the game's than the level's own that it opened (one level takes art from
the next) is written down, and looked at before the level is linked to. If it opened a file of this checkout that make
didn't name, the fingerprint doesn't cover the level: it isn't shared, and this says which file belongs in the Makefile's list. The
same if a file it looked for in vain is there by the time another checkout would link to the level.

OUT.* become hard links to the shared files, which nothing writes into: they are read-only (tools/links.py),
pack_level.py puts new files in their place,
and here each is compared with its SHA-1 as it was packed before it is linked to again; one that isn't the same is
packed anew. A linked file's date says nothing (its names share one), so make goes by OUT.made, this checkout's own.
"""
import hashlib
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import links  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT = ('.py', '.h', '.c', '.cpp', '.txt', '.json')


def norm(path):
    return os.path.normcase(os.path.realpath(path))


def sha(path, text=False):
    with open(path, 'rb') as f:
        data = f.read()
    return hashlib.sha1(data.replace(b'\r\n', b'\n') if text else data).hexdigest()


def under(path, folder):
    return norm(path).startswith(norm(folder) + os.sep)


def ours(path):
    """In the checkout, and not of a Python that lies in it (Prime's, tools/primebuild.py): that one's versions are in the key."""
    return under(path, ROOT) and not under(path, norm(sys.base_prefix))


def in_part(name, inputs):
    """The files a level is made from in part, that part being an INPUT of its own: its lines of planes.txt, the one table
    of render.cpp, the headers' numbers. And planepack.py for a level with no plane, which gets two empty files from it."""
    inputs = {p.replace(os.sep, '/') for p in inputs}
    parts = []
    if f'build/planes/{name}' in inputs:
        parts.append('saturn/planes.txt')
        if not os.path.getsize(os.path.join(ROOT, 'build', 'planes', name)):
            parts.append('tools/planepack.py')
    if 'build/planes/object_curve' in inputs:
        parts.append('saturn/render.cpp')
    if 'build/planes/header_numbers' in inputs:
        with open(os.path.join(ROOT, 'build', 'planes', 'header_numbers'), encoding='utf-8') as f:
            named = set(re.findall(r'#define\s+(\w+)', f.read()))
        with open(os.path.join(ROOT, 'tools', 'pack_level.py'), encoding='utf-8') as f:
            taken = re.findall(r'header_number\("([^"]+)", "(\w+)"\)', f.read())
        parts += {path for path, _ in taken} - {path for path, number in taken if number not in named}
    return {norm(os.path.join(ROOT, p)) for p in parts}


def dated(path):
    try:
        return [os.stat(path).st_size, os.stat(path).st_mtime_ns]
    except OSError:
        return None


def fingerprint(name, inputs, game, packer):
    import numpy
    import PIL
    parts, switches = [name, sys.version, numpy.__version__, PIL.__version__], set()
    files = {}                      # by name as every checkout has it, however make spelled the path
    for path in inputs:
        files[norm(path)] = path
    for _, path in sorted(files.items(), key=lambda kv: (under(kv[0], game), os.path.relpath(kv[0], norm(game if under(kv[0], game) else ROOT)))):
        if under(path, game):
            st = os.stat(path)
            parts.append([os.path.relpath(norm(path), norm(game)), st.st_size, st.st_mtime_ns])
            continue
        if os.path.basename(path) in ('switches', 'object_art'):        # what they hold is in the environment
            continue
        parts.append([os.path.relpath(norm(path), norm(ROOT)), sha(path, path.endswith(TEXT))])
        if path.endswith('.py'):
            with open(path, encoding='utf-8') as f:
                switches |= set(re.findall(r'''environ(?:\.get\(|\[)\s*["'](\w+)''', f.read()))
    parts.append([[s, os.environ.get(s)] for s in sorted(switches)])
    if packer != 'pack_level.py':
        parts.append(packer)
    return hashlib.sha1(json.dumps(parts).encode()).hexdigest()


def watched(record, packer, args):
    """Runs the packer, and writes down the files it opened to read and those it looked for in vain."""
    opened, missing = set(), set()

    def hook(event, a):
        if event == 'open' and isinstance(a[0], str) and not (isinstance(a[1], str) and set(a[1]) & set('wax+')):
            opened.add(os.path.abspath(a[0]))
    sys.addaudithook(hook)
    for test in ('exists', 'isfile', 'isdir'):
        def looked(path, real=getattr(os.path, test)):
            there = real(path)
            if not there and isinstance(path, str):
                missing.add(os.path.abspath(path))
            return there
        setattr(os.path, test, looked)
    sys.argv = [os.path.join(ROOT, 'tools', packer)] + args
    try:
        runpy.run_path(sys.argv[0], run_name='__main__')
    finally:
        with open(record, 'w') as f:
            json.dump([sorted(opened), sorted(missing)], f)


def source_of(path):
    """A module's source for its compiled file."""
    folder, name = os.path.split(path)
    if os.path.basename(folder) == '__pycache__':
        return os.path.join(os.path.dirname(folder), name.split('.')[0] + '.py')
    return path


def manifest_of(entry):
    try:
        with open(os.path.join(entry, 'manifest.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def share(work, entry, manifest, base):
    """The files just packed in work become the entry, and OUT.* links to them. If there is an entry already, it is
    another checkout's of this moment, which will do, or one with a file that isn't as it was packed, which is mended."""
    for ext in manifest['files']:
        links.lock(os.path.join(work, 'LEVEL' + ext))
    for _ in range(40):
        try:
            os.rename(work, entry)
            return link(entry, manifest, base)
        except OSError:
            if os.path.isdir(entry):
                break
            time.sleep(0.25)            # Windows moves no folder in which a virus scanner still reads a new file
    if link(entry, manifest_of(entry), base):
        return True
    try:
        for f in [e for e in os.listdir(work) if e != 'manifest.json'] + ['manifest.json']:
            links.put(os.path.join(work, f), os.path.join(entry, f))
        return link(entry, manifest, base)
    except OSError:                         # others are at it too
        for _ in range(20):
            time.sleep(0.5)
            if link(entry, manifest_of(entry), base):
                return True
    return False


def link(entry, manifest, base):
    """OUT.* as links to the entry's files; False if one of those isn't as it was packed."""
    for ext, digest in manifest['files'].items() if manifest else [('', '')]:
        try:
            if sha(os.path.join(entry, 'LEVEL' + ext)) != digest:
                return False
        except OSError:
            return False
    for ext in manifest['files']:
        temp = f'{base}{ext}.{os.getpid()}.tmp'
        try:
            os.link(os.path.join(entry, 'LEVEL' + ext), temp)
        except OSError:                             # another drive, or as many names as a file may have
            shutil.copyfile(os.path.join(entry, 'LEVEL' + ext), temp)
        links.put(temp, base + ext)
    return True


def main():
    packer = 'pack_level.py'
    if sys.argv[1] == '--packer':
        packer = sys.argv[2]
        del sys.argv[1:3]
    shared, out, data_dir, psx_dir, game = sys.argv[1:6]
    base, name = os.path.splitext(out)[0], os.path.splitext(os.path.basename(out))[0]
    inputs = sys.argv[6:]
    cutscene = os.path.join(os.path.dirname(data_dir), 'CINDATA', name + '.CIN')
    for path in [os.path.join(data_dir, level + ext) for level in (name, 'TITLE')      # (its missing sounds are the title's)
                 for ext in ('.SAT', '.SAD', '.SPR', '.SND')] + [cutscene]:
        if os.path.exists(path):
            inputs.append(path)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    key = fingerprint(name, inputs, game, packer)
    entry = os.path.join(shared, key)
    manifest = manifest_of(entry)
    appeared = [p for p in manifest['missing'] if os.path.exists(os.path.join(ROOT, p))] if manifest else []
    appeared += [p for p, was in manifest['game'].items() if dated(os.path.join(game, p)) != was] if manifest else []
    if manifest and not appeared and link(entry, manifest, base):
        print(f'{base}: linked, packed before')
    else:
        os.makedirs(shared, exist_ok=True)
        work = tempfile.mkdtemp(prefix='packing_', dir=shared)
        try:
            record = os.path.join(work, 'record.json')
            done = subprocess.run([sys.executable, '-I', os.path.abspath(__file__), '--pack', record, packer, data_dir, name,
                                   os.path.join(work, name + '.PKD'), psx_dir])
            if done.returncode:
                return done.returncode
            with open(record, encoding='utf-8') as f:
                opened, missing = json.load(f)
            os.remove(record)
            known = {norm(p) for p in inputs} | in_part(name, inputs)
            others = {p for p in opened if under(p, game) and norm(p) not in known}
            stray = sorted({source_of(p) for p in opened if ours(p) and p not in others and not under(p, work)
                            and norm(source_of(p)) not in known} - {os.path.abspath(__file__)})
            files = {}
            for f in os.listdir(work):
                ext = os.path.splitext(f)[1]
                os.rename(os.path.join(work, f), os.path.join(work, 'LEVEL' + ext))
                files[ext] = sha(os.path.join(work, 'LEVEL' + ext))
            manifest = {'level': name, 'files': files, 'game': {os.path.relpath(p, game): dated(p) for p in others}, 'missing': sorted(
                {os.path.relpath(p, ROOT).replace(os.sep, '/') for p in missing if ours(p) and not under(p, work)})}
            if stray or appeared or fingerprint(name, inputs, game, packer) != key:
                why = [os.path.relpath(p, ROOT) if under(p, ROOT) else p for p in stray] or appeared
                print(f'{base}: packed, not shared: ' + (f'it is made from {", ".join(why)} too, which the Makefile '
                                                         'should name' if why else 'its files changed meanwhile'))
                for ext in files:
                    links.put(os.path.join(work, 'LEVEL' + ext), base + ext)
            else:
                with open(os.path.join(work, 'manifest.json'), 'w', encoding='utf-8') as f:
                    json.dump(manifest, f)
                if not share(work, entry, manifest, base):
                    print(f'{base}: packed, not shared: its files could not be put in {shared}')
                    for ext in files:
                        temp = f'{base}{ext}.{os.getpid()}.tmp'
                        from_ = work if os.path.exists(os.path.join(work, 'LEVEL' + ext)) else entry
                        shutil.copyfile(os.path.join(from_, 'LEVEL' + ext), temp)
                        if sha(temp) != files[ext]:
                            sys.exit(f'{base}{ext}: not as it was packed a moment ago')
                        links.put(temp, base + ext)
        finally:
            for f in os.listdir(work) if os.path.isdir(work) else ():
                links.discard(os.path.join(work, f))        # (another checkout's were used, these are marked read-only already)
            shutil.rmtree(work, ignore_errors=True)
    with open(base + '.made', 'w') as f:
        f.write(key + '\n')
    return 0


if __name__ == '__main__':
    if sys.argv[1] == '--pack':
        watched(sys.argv[2], sys.argv[3], sys.argv[4:])
    else:
        sys.exit(main())
