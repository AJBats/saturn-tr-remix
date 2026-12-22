"""Tests tools/sharelevel.py and tools/links.py with a small stand-in for the packer: python -I tools/test_sharelevel.py
A level is packed again for a change to anything it is made from, and only then; no checkout can write into a shared one."""
import os
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import links  # noqa: E402

failures = []
PACKER = '''"""switches: os.environ.get("LOOK")"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import helper
import links
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data, name, out, psx = sys.argv[1:5]
text = open(os.path.join(data, name + '.SAT')).read() + open(os.path.join(psx, name + '.PSX')).read()
text += open(os.path.join(root, 'edits.txt')).read() + helper.WORD + os.environ.get("LOOK", "")
if os.environ.get("NEXT"):
    text += open(os.path.join(data, 'L2.SAT')).read()
if os.path.exists(os.path.join(root, 'extra.txt')):
    text += open(os.path.join(root, 'extra.txt')).read()
if os.path.exists(os.path.join(root, 'unnamed.on')):
    text += open(os.path.join(root, 'unnamed.txt')).read()
for ext in ('.PKD', '.TEX'):
    temp = out[:-4] + ext + '.t'
    with open(temp, 'w') as f:
        f.write(ext + text)
    links.put(temp, out[:-4] + ext)
print('PACKED')
'''


def check(what, ok):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok:
        failures.append(what)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', newline='') as f:
        f.write(text)


def read(path):
    with open(path) as f:
        return f.read()


def refused(path):
    try:
        with open(path, 'r+') as f:
            f.write('written through the link')
    except PermissionError:
        return True
    return False


root = tempfile.mkdtemp(prefix='sl')
try:
    game, shared = os.path.join(root, 'game'), os.path.join(root, 'shared')
    write(os.path.join(game, 'data', 'L1.SAT'), 'sat ')
    write(os.path.join(game, 'psx', 'L1.PSX'), 'psx ')

    def checkout(name):
        tree = os.path.join(root, name)
        for tool in ('sharelevel.py', 'links.py'):
            os.makedirs(os.path.join(tree, 'tools'), exist_ok=True)
            shutil.copy(os.path.join(HERE, tool), os.path.join(tree, 'tools', tool))
        write(os.path.join(tree, 'tools', 'pack_level.py'), PACKER)
        write(os.path.join(tree, 'tools', 'helper.py'), "WORD = 'helper '\n")
        write(os.path.join(tree, 'edits.txt'), 'edits ')
        return tree

    def pack(tree, more=(), **env):
        """(packed rather than linked, all it said, the level's file)"""
        out = os.path.join(tree, 'build', 'data', 'L1.PKD')
        r = subprocess.run([sys.executable, '-I', 'tools/sharelevel.py', shared, 'build/data/L1.PKD', os.path.join(game, 'data'),
                            os.path.join(game, 'psx'), game, 'tools/pack_level.py', 'tools/helper.py', 'tools/links.py',
                            'edits.txt', os.path.join(game, 'psx', 'L1.PSX'), *more], cwd=tree, capture_output=True, text=True,
                           env={**os.environ, **env})
        if r.returncode:
            print(r.stdout, r.stderr)
        return 'PACKED' in r.stdout, r.stdout, out

    a, b = checkout('a'), checkout('b')
    first, _, pa = pack(a)
    second, _, pb = pack(b)
    check('the first checkout packs the level, the second links to it', first and not second and os.stat(pa).st_ino == os.stat(pb).st_ino)
    check('with every file of it', read(pb) == read(pa) and read(pb[:-4] + '.TEX').startswith('.TEX'))
    check('make has a file of its own to go by', os.stat(pb[:-4] + '.made').st_nlink == 1)

    # the main checkout holds the game's files itself and names them from there; a worktree by their whole path
    keeper = checkout('keeper')
    shutil.copytree(game, os.path.join(keeper, 'game'), copy_function=shutil.copy2)
    held = os.path.join(root, 'shared2')
    packed = []
    for tree, named in ((keeper, 'game'), (a, os.path.join(keeper, 'game'))):
        r = subprocess.run([sys.executable, '-I', 'tools/sharelevel.py', held, 'build/other/L1.PKD', named + '/data', named + '/psx', named,
                            'tools/pack_level.py', 'tools/helper.py', 'tools/links.py', 'edits.txt', named + '/psx/L1.PSX'],
                           cwd=tree, capture_output=True, text=True)
        packed.append('PACKED' in r.stdout and 'not shared' not in r.stdout)
    check("a worktree links to what the game files' own checkout packed", packed == [True, False])

    # whatever it is made from
    def changes(what, path, text, **env):
        old, when = read(path), os.stat(path)
        write(path, text)
        packed, said, _ = pack(b, **env)
        fresh = read(pb)
        write(path, old)
        os.utime(path, ns=(when.st_atime_ns, when.st_mtime_ns))
        back, _, _ = pack(b)
        check(f'packed again for a change to {what}', packed and 'not shared' not in said and fresh != read(pa))
        check('  and linked to the first again once it is undone', not back and os.stat(pa).st_ino == os.stat(pb).st_ino)

    changes('the packer', os.path.join(b, 'tools', 'pack_level.py'), PACKER.replace('for ext in', 'text += "new packer"\nfor ext in'))
    changes('a module of the packer', os.path.join(b, 'tools', 'helper.py'), "WORD = 'other '\n")
    changes("the level's edits", os.path.join(b, 'edits.txt'), 'other edits ')
    changes("the Saturn's level", os.path.join(game, 'data', 'L1.SAT'), 'another sat ')
    changes("the PlayStation's level", os.path.join(game, 'psx', 'L1.PSX'), 'another psx ')
    packed, _, _ = pack(b, LOOK='red')
    check('packed again for a switch in the environment', packed and read(pb).endswith('red'))
    write(os.path.join(b, 'edits.txt'), 'edits ')
    crlf = os.path.join(b, 'tools', 'helper.py')
    write(crlf, "WORD = 'helper '\r\n")
    packed, _, _ = pack(b)
    check("a source's line ends alone don't count", not packed)

    # a file the packer reads and make doesn't name
    write(os.path.join(b, 'unnamed.on'), '')
    write(os.path.join(b, 'unnamed.txt'), 'unnamed ')
    write(os.path.join(b, 'edits.txt'), 'edits of a level with an unnamed file ')
    packed, said, _ = pack(b)
    check('made from a file make does not name: not shared, and it says which', packed and 'unnamed.txt' in said and os.stat(pb).st_nlink == 1)
    packed, _, _ = pack(b)
    check('  so the next one is packed too', packed)
    os.remove(os.path.join(b, 'unnamed.on'))
    write(os.path.join(b, 'edits.txt'), 'edits ')
    write(os.path.join(b, 'extra.txt'), 'extra ')
    packed, said, _ = pack(b)
    check('a file the first looked for in vain is there now: packed', packed and 'extra ' in read(pb))
    packed, said, _ = pack(b, more=['extra.txt'])
    check('  and shared once make names it', packed and 'not shared' not in said and not pack(b, more=['extra.txt'])[0])
    os.remove(os.path.join(b, 'extra.txt'))
    pack(b)

    # another level's game file
    write(os.path.join(game, 'data', 'L2.SAT'), 'next ')
    first, said, _ = pack(b, NEXT='1')
    check("made from another level's game file: shared all the same", first and 'not shared' not in said and not pack(b, NEXT='1')[0])
    write(os.path.join(game, 'data', 'L2.SAT'), 'next, changed ')
    packed, _, _ = pack(b, NEXT='1')
    check('  and packed again when that file changes', packed and 'next, changed' in read(pb))
    pack(b)

    # no writing through a link
    whole = read(pa)
    check('both checkouts have the shared file', os.stat(pa).st_ino == os.stat(pb).st_ino)
    check("a program that opens a tree's level to write over it is refused", refused(pb) and read(pa) == whole)
    env = dict(os.environ, LOOK='spot')
    subprocess.run([sys.executable, '-I', 'tools/pack_level.py', os.path.join(game, 'data'), 'L1', 'build/data/L1.PKD',
                    os.path.join(game, 'psx')], cwd=b, env=env, capture_output=True)
    check('the packer run by hand (a spot\'s level) puts a file of its own there', read(pb).endswith('spot') and read(pa) == whole)
    check('  and the shared one is still read-only', refused(pa))
    write(os.path.join(b, 'build', 'data', 'mine.txt'), 'mine')
    os.link(pa, os.path.join(b, 'build', 'data', 'name.PKD'))
    links.discard(os.path.join(b, 'build', 'data', 'name.PKD'))
    check('a name taken away leaves the others whole and read-only', read(pa) == whole and refused(pa))

    # a shared copy that isn't what was packed: forced past the mark
    entry = [os.path.join(shared, d) for d in os.listdir(shared) if os.path.samefile(os.path.join(shared, d, 'LEVEL.PKD'), pa)][0]
    os.chmod(pa, stat.S_IWRITE)
    write(pa, 'damaged')
    packed, _, _ = pack(b)
    check('a shared copy changed all the same is packed anew, not linked to', packed and read(pb) == whole
          and read(os.path.join(entry, 'LEVEL.PKD')) == whole)
    check('the checkout with the damaged one gets the good one', not pack(a)[0] and read(pa) == whole)

    # two at once, and a failure
    write(os.path.join(a, 'edits.txt'), 'at once ')
    write(os.path.join(b, 'edits.txt'), 'at once ')
    both = [subprocess.Popen([sys.executable, '-I', 'tools/sharelevel.py', shared, 'build/data/L1.PKD', os.path.join(game, 'data'),
                              os.path.join(game, 'psx'), game, 'tools/pack_level.py', 'tools/helper.py', 'tools/links.py', 'edits.txt',
                              os.path.join(game, 'psx', 'L1.PSX')], cwd=t, stdout=subprocess.DEVNULL) for t in (a, b)]
    check('two checkouts packing the same at once both get it', [p.wait() for p in both] == [0, 0] and 'at once' in read(pa) and read(pa) == read(pb))
    before = os.path.getmtime(pb[:-4] + '.made')
    write(os.path.join(b, 'edits.txt'), 'broken ')
    write(os.path.join(b, 'tools', 'helper.py'), 'raise SystemExit(3)\n')
    failed = subprocess.run([sys.executable, '-I', 'tools/sharelevel.py', shared, 'build/data/L1.PKD', os.path.join(game, 'data'),
                             os.path.join(game, 'psx'), game, 'tools/pack_level.py', 'tools/helper.py', 'edits.txt'], cwd=b, capture_output=True)
    check('a packer that fails fails the build, the level still to be made', failed.returncode != 0 and os.path.getmtime(pb[:-4] + '.made') == before)
    check('nothing half made is left in the shared folder', not [d for d in os.listdir(shared) if d.startswith('packing_')])
finally:
    for d, _, names in os.walk(root):
        for n in names:
            os.chmod(os.path.join(d, n), stat.S_IWRITE)
    shutil.rmtree(root, ignore_errors=True)

print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
