"""Prime's end of tools/onprime.py: runs a script in the folder it was sent to, and hands back what it made under build/.

    onprime_there.py '{"roots": ["C:/the/checkout", "C:/the/main/one"], "env": {}}' SCRIPT [ARGS ...]        (prime.py starts it; PRIME_WORK, PRIME_RESULTS)
"""
import json
import os
import shutil
import subprocess
import sys

WORK = os.path.abspath(os.environ['PRIME_WORK'])
RESULTS = os.path.abspath(os.environ['PRIME_RESULTS'])


def left_out(rel):
    """An emulator's home and automation folder, and the shared BIOS: of no use once it has ended."""
    parts = rel.split('/')
    return any(p.endswith(('_home', '_ipc', '__pycache__')) for p in parts) or parts[:2] == ['build', 'shared']


def files():
    found = {}
    for folder, _, names in os.walk(os.path.join(WORK, 'build')):
        for name in names:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, WORK).replace(os.sep, '/')
            if not left_out(rel):
                s = os.stat(path)
                found[rel] = (s.st_size, s.st_mtime_ns)
    return found


def move_paths(roots):
    """The sender's whole paths in the scripts, made this folder's."""
    here = WORK.replace(os.sep, '/')
    for folder, _, names in os.walk(WORK):
        for name in names:
            if not name.endswith('.py'):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding='utf-8', errors='surrogateescape', newline='') as f:
                text = f.read()
            new = text
            for root in sorted(set(roots), key=len, reverse=True):
                slashed = root.replace(os.sep, '/')
                new = new.replace(slashed.replace('/', '\\\\'), here).replace(slashed, here).replace(slashed.replace('/', '\\'), here)
            if new != text:
                with open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
                    f.write(new)


def hollow(made, prints):
    """Why a script that ended well has no result to show, or None. One that lacked a file has been seen to end with 0."""
    notes = [rel for rel in made if rel.endswith(('.log', '_stderr.txt'))]
    for rel in made:
        size = os.path.getsize(os.path.join(WORK, rel))
        if not size and rel.endswith(('.json', '.jsonl', '.csv', '.npy', '.npz', '.png', '.bin')):
            return f'{rel} is empty'
        if rel.endswith(('.log', '.txt', '.jsonl')) and size < 50 << 20:
            with open(os.path.join(WORK, rel), encoding='utf-8', errors='replace') as f:
                for line in f:
                    if any(e in line for e in ('FileNotFoundError', 'ModuleNotFoundError', 'Could not find module')):
                        return f'{rel} says {line.strip()[:300]}'
    if not prints and len(notes) == len(made):
        return 'it made no file under build/ (a script that only prints: --prints)'
    return None


def main():
    sent = json.loads(sys.argv[1])
    move_paths(sent['roots'])
    before = files()
    os.chdir(WORK)
    env = dict(os.environ, **{k: v.replace('{work}', WORK) for k, v in sent['env'].items()})
    code = subprocess.run([sys.executable, '-I'] + sys.argv[2:], env=env).returncode
    made = [rel for rel, seen in files().items() if before.get(rel) != seen]
    for rel in made:
        target = os.path.join(RESULTS, 'checkout', rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(os.path.join(WORK, rel), target)
    print(f'{len(made)} files made', flush=True)
    why = None if code else hollow(made, sent.get('prints'))
    if why:
        print(f'onprime: counted as FAILED, though the script ended with 0: {why}', flush=True)
        code = 1
    sys.exit(code)


main()
