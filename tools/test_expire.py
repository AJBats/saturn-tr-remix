"""Tests tools/expire.py and tools/medhome.py on throwaway folders: python -I tools/test_expire.py"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import expire  # noqa: E402
import medhome  # noqa: E402

failures = []
NOW = time.time()
OLD, YOUNG, BEFORE = NOW - 4 * 86400, NOW - 6 * 3600, NOW - 30 * 86400
expire.SINCE = NOW - 10 * 86400


def check(what, ok):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok:
        failures.append(what)


def write(path, data='x', age=OLD):
    path = os.path.join(root, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode())
    os.utime(path, (age, age))
    return path


def there(path):
    return os.path.exists(os.path.join(root, path))


def date(days):
    return time.strftime('%Y-%m-%d', time.localtime(NOW + days * 86400))


root = tempfile.mkdtemp(prefix='expire')
try:
    main, side = os.path.join(root, 'main'), os.path.join(root, 'trs_side')
    write('main/OPEN_ISSUES.md', 'the state is build/spots/fight.mcs, the set build/night/named, see build/depth')
    bios = {n: os.urandom(4096) for n in medhome.SHARED}
    for seed in ('mednafen_home', 'trace_home'):
        for n, data in bios.items():
            write(f'main/build/{seed}/firmware/{n}', data, BEFORE)
        write(f'main/build/{seed}/mednafen.cfg', ';note\nsound 1\nnothrottle 0\nss.region_default na\n', BEFORE)
    write('main/build/mednafen_home/firmware/scph5501.bin', 'ps1', BEFORE)

    big = b'n' * (expire.BIG_TEXT + 1)
    gone, stay = [], []
    for tree in ('main', 'trs_side'):
        gone += [write(f'{tree}/build/depth/run1/{n}') for n in ('a.npz', 'b.mcs', 'c.png', 'd.mc3')] + [write(f'{tree}/build/depth/run1/log.txt', big)]
        stay += [write(f'{tree}/build/depth/run1/{n}') for n in ('table.txt', 'note.md', 'run.py', 'user.mc0', 'alan_pit.mc0', 'route.rpl', '../alan_states/a.mc0')]
        stay += [write(f'{tree}/build/young/a.npz', age=YOUNG), write(f'{tree}/build/before/a.npz', age=BEFORE)]
        write(f'{tree}/build/mixed/new.png', age=YOUNG)
        stay.append(write(f'{tree}/build/mixed/old.png'))
        stay += [write(f'{tree}/build/{d}/a.png') for d in ('video', 'fmv', 'shared', 'worktree_leftovers/x', 'satqueue/1', 're_study/pds')]
        stay += [write(f'{tree}/build/view_a_home/mcs/spot.mc0'), write(f'{tree}/build/view_a_home/snaps/a.png')]
        write(f'{tree}/build/kept/KEEP', f'until {date(2)}: compare', YOUNG)
        stay.append(write(f'{tree}/build/kept/deep/a.npz'))
        write(f'{tree}/build/over/KEEP', f'until {date(-2)}: done', OLD)
        gone.append(write(f'{tree}/build/over/a.npz'))
        stay.append(write(f'{tree}/build/running/a.npz'))
    stay += [write('main/build/spots/fight.mcs'), write('main/build/night/named/x/a.png')]
    gone.append(write('main/build/spots/other.mcs'))
    write('main/build/undated/KEEP', '', BEFORE)
    stay.append(write('main/build/undated/a.npz'))
    write('trs_side/build/undated/KEEP', '', BEFORE)
    gone.append(write('trs_side/build/undated/a.npz'))
    write('trs_side/build/undated2/KEEP', '', YOUNG)
    stay.append(write('trs_side/build/undated2/a.npz'))
    # untouched for 12 hours, by the whole test
    day = NOW - 13 * 3600
    gone += [write('trs_side/build/halfday/deep/a.npz', age=day), write('trs_side/build/loose.png', age=day), write('trs_side/build/busy/old/a.npz')]
    write('trs_side/build/busy/log.txt', age=YOUNG)
    stay += [write('trs_side/build/busy/run2/a.npz', age=day), write('trs_side/build/loose2.png', age=YOUNG),
             write('trs_side/build/halfday/deep/table.csv', big, day), write('trs_side/build/running.png', age=day)]
    # a KEEP holds captures for three days from when it was written, Alan's to its date
    for name, line, age in (('held2', f'until {date(9)}: before shots', NOW - 2 * 86400), ('mine', f"until {date(9)}: Alan's playtest", BEFORE)):
        write(f'trs_side/build/{name}/KEEP', line, age)
        stay.append(write(f'trs_side/build/{name}/a.npz'))
    write('trs_side/build/toolong/KEEP', f'until {date(9)}: before shots', OLD)
    gone.append(write('trs_side/build/toolong/a.npz'))
    os.makedirs(os.path.join(root, 'trs_side/build/named/keep'))
    gone.append(write('trs_side/build/named/a.npz'))
    stay.append(write('main/external_resources/a.npz'))

    # discs: the Saturn's, the PlayStation's and a retail copy; recorded or not; deep
    audio = write('main/external_resources/audio.bin', 'music', BEFORE)

    def disc(folder, track='tomb_track01.iso', age=OLD):
        write(f'{folder}/{track}', 'data', age)
        write(f'{folder}/tomb.cue', 'cue', age)
        os.link(audio, os.path.join(root, folder, 'tomb_track02.bin'))
        return os.path.join(root, folder)
    hour = NOW - 2 * 3600
    recorded = {disc('trs_side/build/ps1/new', 'tomb_track01.bin', hour)}
    gone += [disc('trs_side/build/play/files/a_new'), disc('trs_side/build/ps1/spot', 'tomb_track01.bin'), *recorded,
             disc('trs_side/build/retail', 'Tomb Raider (USA) (Track 01).bin')]
    stay += [disc('trs_side/build/disc'), disc('trs_side/build/by_hand', age=hour), disc('main/build/disc_before', age=BEFORE),
             disc('main/build/re_study/croc', 'Croc (Track 01).bin'), disc('main/build/card_before_1221'), disc('main/build/disc_running')]
    with_state = disc('trs_side/build/play/files/b')
    stay.append(write('trs_side/build/play/files/b/notes.md'))
    opened = disc('trs_side/build/opened')
    stay.append(opened)

    # homes
    def home(path, cfg, age=OLD):
        for n, data in bios.items():
            write(f'{path}/firmware/{n}', data, age)
        write(f'{path}/mednafen.cfg', cfg, age)
        write(f'{path}/mednafen.lck', '', age)
        os.makedirs(os.path.join(root, path, 'palettes'))
        return os.path.join(root, path)
    plain = 'sound 0\nnothrottle 1\nss.region_default na\n'
    gone += [home('trs_side/build/depth/cap1_home', plain)]
    saved = home('trs_side/build/view_b_home', plain)
    stay.append(write('trs_side/build/view_b_home/mcs/spot.mc0'))
    tuned = home('trs_side/build/pal_home', plain.replace('na', 'eu'))
    recent = home('trs_side/build/recent_home', plain, YOUNG + 86400 * 1.5)
    locked = home('trs_side/build/locked_home', plain)
    ps1 = write('trs_side/build/recent_home/firmware/scph5501.bin', 'other ps1')
    stay += [tuned, recent, locked, os.path.join(main, 'build', 'trace_home', 'mednafen.cfg'), ps1]

    def sweep(act):
        told = []
        e = expire.Expiry(main, act, lambda f: 'running' in f, lambda f: os.path.normpath(f) in map(os.path.normpath, recorded), lambda p, s, w: told.append((p, s, w)), NOW)
        for t in (main, side):
            e.tree(t)
        return e, told
    before = sorted(os.path.join(p, n) for p, _, names in os.walk(root) for n in names)
    e, told = sweep(False)
    e.link_bios(True)
    check('a dry run tells and changes nothing', len(told) > 8 and e.linked and before == sorted(os.path.join(p, n) for p, _, names in os.walk(root) for n in names)
          and os.stat(os.path.join(tuned, 'firmware', 'sega_101.bin')).st_nlink == 1)
    handles = [open(os.path.join(opened, 'tomb_track01.iso'), 'rb'), open(os.path.join(locked, 'mednafen.lck'), 'rb')]
    e, _ = sweep(True)
    e.link_bios(False)
    for h in handles:
        h.close()
    for p in gone:
        check(f'gone: {os.path.relpath(p, root)}', not os.path.exists(p))
    for p in stay:
        check(f'stays: {os.path.relpath(p, root)}', os.path.exists(p) and (not os.path.isdir(p) or len(os.listdir(p)) > 1))
    check('a disc among other files goes alone', os.listdir(with_state) == ['notes.md'])
    check('a home with a saved state keeps it and nothing else', os.listdir(saved) == ['mcs'])
    check('the audio a disc linked to is untouched', open(audio).read() == 'music')
    inode = {os.stat(os.path.join(h, 'firmware', 'sega_101.bin')).st_ino for h in (tuned, recent)}
    check('BIOS copies became one file, the same bytes', len(inode) == 1 and medhome.read(os.path.join(tuned, 'firmware', 'sega_101.bin')) == bios['sega_101.bin'])
    check('the seeds keep a BIOS of their own', os.stat(os.path.join(main, 'build', 'trace_home', 'firmware', 'sega_101.bin')).st_nlink == 1)
    check("the PlayStation's BIOS is never linked", os.stat(ps1).st_nlink == 1)
    check('nothing left for a second run', {os.path.normpath(p) for p, _, _ in sweep(False)[1]} == {os.path.normpath(opened), os.path.normpath(locked)})

    # done
    for n in ('t/a.npz', 't/deep/b.mcs', 't/deep/run.py', 't/deep/table.txt', 't/alan_x.mc0', 't/held/c.npz', 't/mine/d.npz', 't/x_home/mcs/s.mc0',
              't/running/e.npz', 'other/a.npz'):
        write('trs_side/build/' + n, age=NOW)
    write('trs_side/build/t/held/KEEP', f'until {date(2)}: compare', NOW)
    write('trs_side/build/t/mine/KEEP', f"until {date(2)}: Alan's", NOW)
    test = os.path.join(side, 'build', 't')
    all_files = lambda: sorted(os.path.relpath(os.path.join(p, n), test).replace(os.sep, '/') for p, _, names in os.walk(test) for n in names)
    was = all_files()
    said = []
    for act in (False, True):
        e = expire.Expiry(main, act, lambda f: 'running' in f, lambda f: False, lambda p, s, w: said.append(p), NOW)
        left = e.done(side, test)
        check('done: ' + ('its captures go at once' if act else 'a dry run changes nothing'),
              all_files() == (sorted(set(was) - {'a.npz', 'deep/b.mcs', 'held/c.npz'}) if act else was) and len(left) == 3)
    check('done: another test keeps its captures', there('trs_side/build/other/a.npz') and len(said) == 6)

    # medhome by itself
    medhome.maintree.MAIN = main
    seed, new = os.path.join(main, 'build', 'trace_home'), os.path.join(root, 'trs_side', 'build', 'new_home')
    medhome.make(new, seed)
    linked = os.path.join(new, 'firmware', 'mpr-17933.bin')
    check('a new home is a copy of the seed with a linked BIOS', medhome.read(linked) == bios['mpr-17933.bin'] and os.stat(linked).st_nlink > 1 and os.path.getmtime(linked) == medhome.AGE
          and medhome.read(os.path.join(new, 'mednafen.cfg')) == medhome.read(os.path.join(seed, 'mednafen.cfg')))
    medhome.make(new, seed)
    write('trs_side/build/new_home/sav/tomb.bkr', 'save')
    check('cleared, its saves stay', medhome.clear(new) and os.listdir(new) == ['sav'] and there('trs_side/build/new_home/sav/tomb.bkr'))
    medhome.make(new, seed)
    check('and it is filled again', os.path.exists(linked) and os.path.exists(os.path.join(new, 'mednafen.cfg')))
    shared = os.path.join(main, 'build', 'shared', 'firmware')
    medhome.MAX_NAMES = os.stat(linked).st_nlink
    medhome.make(os.path.join(root, 'full_home'), seed)
    check('a file out of names gets a second copy', sum('mpr' in n for n in os.listdir(shared)) == 2)
    code = 'import sys; sys.path.insert(0, sys.argv[1]); import medhome; medhome.maintree.MAIN = sys.argv[2]; medhome.make(sys.argv[3], sys.argv[4])'
    shutil.move(shared, shared + '_away')
    runs = [subprocess.Popen([sys.executable, '-c', code, os.path.dirname(os.path.abspath(__file__)), main, os.path.join(root, f'r{i}_home'), seed]) for i in range(8)]
    check('eight runs at once each get a whole home', not any([r.wait() for r in runs])
          and all(medhome.read(os.path.join(root, f'r{i}_home', 'firmware', n)) == bios[n] for i in range(8) for n in bios)
          and len(os.listdir(shared)) == 2)
finally:
    for path, _, names in os.walk(root):
        for n in names:
            os.chmod(os.path.join(path, n), 0o600)
    shutil.rmtree(root, ignore_errors=True)
print(f'\n{len(failures)} failed: {failures}' if failures else '\nall passed')
sys.exit(bool(failures))
