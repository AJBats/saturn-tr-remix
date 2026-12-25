"""A Mednafen's home folder (build/NAME_home): its settings and the Saturn's BIOS.

make(home, seed) fills a new one: the settings copied from seed, the BIOS files hard links to one copy for the whole
project (build/shared/firmware in the main checkout, read-only). clear(home) takes both away again once its Mednafen has
ended, with the empty folders Mednafen makes: saves, states and pictures in it stay. A new run under the name fills it again.
"""
import hashlib
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import links  # noqa: E402
import maintree  # noqa: E402

SHARED = ('sega_101.bin', 'mpr-17933.bin')      # not the PlayStation's: scripts write another BIOS under its name
SETTINGS = 'mednafen.cfg'
LOCK = 'mednafen.lck'
MAX_NAMES = 1000        # NTFS allows a file 1023
AGE = 946684800         # the shared copies' date, 2000: a new link must not make a folder look worked in


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def shared_copy(name, data, main=None):
    """The project's one copy of a BIOS file with room for another name, made if there is none."""
    folder = os.path.join(main or maintree.MAIN, 'build', 'shared', 'firmware')
    os.makedirs(folder, exist_ok=True)
    for i in range(100):
        path = os.path.join(folder, f'{hashlib.sha1(data).hexdigest()[:12]}_{i}_{name}')
        if not os.path.exists(path):
            temp = f'{path}.{os.getpid()}'
            with open(temp, 'wb') as f:
                f.write(data)
            os.utime(temp, (AGE, AGE))
            links.lock(temp)
            try:
                os.rename(temp, path)
            except OSError:         # another run made it first
                links.discard(temp)
        if os.stat(path).st_nlink < MAX_NAMES:
            return path
    raise OSError(f'no room for another name in {folder}')


def place(name, data, path, main=None):
    """The BIOS file at path a link to the shared copy, or a copy of its own where links don't work."""
    temp = f'{path}.{os.getpid()}'
    try:
        os.link(shared_copy(name, data, main), temp)
    except OSError:
        with open(temp, 'wb') as f:
            f.write(data)
    try:
        links.put(temp, path)
    except OSError:
        links.discard(temp)
        raise


def firmware(home, seed):
    os.makedirs(os.path.join(home, 'firmware'), exist_ok=True)
    for name in os.listdir(os.path.join(seed, 'firmware')):
        source, path = os.path.join(seed, 'firmware', name), os.path.join(home, 'firmware', name)
        if os.path.exists(path):
            continue
        if name in SHARED:
            place(name, read(source), path)
        else:
            shutil.copy(source, path)


def make(home, seed):
    os.makedirs(home, exist_ok=True)
    firmware(home, seed)
    shutil.copy(os.path.join(seed, SETTINGS), home)


def in_use(home):
    """Whether a Mednafen runs on it: Windows won't rename the lock file it holds open."""
    lock = os.path.join(home, LOCK)
    try:
        os.rename(lock, lock + '~')
        os.rename(lock + '~', lock)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return False


def clear(home):
    """The settings, the BIOS and what is empty go; False if a Mednafen is running on it."""
    if in_use(home):
        return False
    folder = os.path.join(home, 'firmware')
    try:
        # the settings first: without them the next run fills the home again
        for path in [os.path.join(home, SETTINGS), os.path.join(home, LOCK)] + (
                [os.path.join(folder, n) for n in os.listdir(folder)] if os.path.isdir(folder) else []):
            if os.path.lexists(path):
                links.discard(path)
        for path, _, _ in os.walk(home, topdown=False):
            if not os.listdir(path):
                os.rmdir(path)
    except OSError:
        return False
    return True
