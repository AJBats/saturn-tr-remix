"""Tests tools/housekeep.py on a throwaway repository: python -I tools/test_housekeep.py
Every rule, above all that it never reaches through a link or takes what it should keep."""
import os
import shutil
import subprocess
import sys
import tempfile
import time

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housekeep.py')
OLD = time.time() - 5 * 86400
failures = []


def check(what, ok):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok:
        failures.append(what)


def write(path, text='x', age=OLD):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)
    if age:
        os.utime(path, (age, age))


def disc(folder, age=OLD, extra=()):
    """A disc folder as tools/snapshot.sh leaves it, its audio hard-linked from AUDIO."""
    write(os.path.join(folder, 'tomb_track01.iso'), 'data', age)
    write(os.path.join(folder, 'tomb.cue'), 'cue', age)
    os.makedirs(folder, exist_ok=True)
    os.link(AUDIO, os.path.join(folder, 'tomb_track02.bin'))
    for name in extra:
        write(os.path.join(folder, name), 'x', age)


def link_dir(link, target):
    os.makedirs(os.path.dirname(link), exist_ok=True)
    if os.name == 'nt':
        subprocess.run(['cmd', '/c', 'mklink', '/J', link, target], check=True, capture_output=True)
    else:
        os.symlink(target, link)


def age_tree(tree):
    for path, _, names in os.walk(tree):
        for n in names:
            os.utime(os.path.join(path, n), (OLD, OLD))


def run(*args):
    return subprocess.run([sys.executable, '-I', os.path.join(repo, 'tools', 'housekeep.py')] + list(args), capture_output=True, text=True, cwd=repo)


def git(*args, cwd=None):
    return subprocess.run(['git', '-C', cwd or repo, '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'core.autocrlf=false'] + list(args), capture_output=True, text=True)


root = tempfile.mkdtemp(prefix='hk')
try:
    repo = os.path.join(root, 'repo')
    os.makedirs(os.path.join(repo, 'tools'))
    shutil.copy(TOOL, os.path.join(repo, 'tools', 'housekeep.py'))
    write(os.path.join(repo, '.gitignore'), 'build/\nexternal_resources/\n', None)
    write(os.path.join(repo, 'code.txt'), 'one\n', None)
    git('init', '-q', '-b', 'main')
    git('add', '.')
    git('commit', '-qm', 'first')

    res = os.path.join(repo, 'external_resources')
    write(os.path.join(res, 'retail.bin'), 'retail disc')
    AUDIO = os.path.join(res, 'audio.bin')
    write(AUDIO, 'audio')
    # The retail disc: a data track and two audio tracks of different lengths.
    retail = os.path.join(res, 'tomb_raider_usa')
    write(os.path.join(retail, 'Tomb Raider (USA).cue'),
          'FILE "Tomb Raider (USA) (Track 01).bin" BINARY\nFILE "Tomb Raider (USA) (Track 02).bin" BINARY\n'
          'FILE "Tomb Raider (USA) (Track 03).bin" BINARY\n')
    write(os.path.join(retail, 'Tomb Raider (USA) (Track 01).bin'), 'retail data track')
    TRACK2 = os.path.join(retail, 'Tomb Raider (USA) (Track 02).bin')
    TRACK3 = os.path.join(retail, 'Tomb Raider (USA) (Track 03).bin')
    write(TRACK2, 'track two music')
    write(TRACK3, 'track three, longer music')
    ino = lambda p: (os.stat(p).st_dev, os.stat(p).st_ino)

    b = os.path.join(repo, 'build')
    disc(os.path.join(b, 'disc'))
    disc(os.path.join(b, 'disc_old'), extra=['0MAIN.elf', '0MAIN.map'])
    disc(os.path.join(b, 'disc_young'), age=time.time() - 3600)
    disc(os.path.join(b, 'disc_marked'), extra=['KEEP'])
    disc(os.path.join(b, 'disc_state'), extra=['fight.mc0'])
    disc(os.path.join(b, 'disc_running'))
    disc(os.path.join(b, 'disc_running2'))
    disc(os.path.join(b, 'disc_open'))
    disc(os.path.join(b, 'x', 'disc'))
    write(os.path.join(b, 'x', 'obj', 'a.o'))
    write(os.path.join(b, 'disc_nocue', 'tomb_track01.iso'), 'data')
    disc(os.path.join(b, 'disc_linked'))
    link_dir(os.path.join(b, 'disc_linked', 'res'), res)

    outside = os.path.join(root, 'outside')
    big = os.path.join(outside, 'huge.txt')
    os.makedirs(outside)
    disc(os.path.join(outside, 'disc_out'))
    with open(big, 'wb') as f:
        f.truncate(200 * 1024 * 1024)
    os.utime(big, (OLD, OLD))
    link_dir(os.path.join(b, 'captures'), outside)
    for name, age in (('old', OLD), ('young', time.time() - 3600)):
        path = os.path.join(b, 'night', name + '.trace.txt')
        write(path, '', None)
        with open(path, 'wb') as f:
            f.truncate(101 * 1024 * 1024)
        os.utime(path, (age, age))
    with open(os.path.join(b, 'small.txt'), 'w') as f:
        f.write('notes')
    os.utime(os.path.join(b, 'small.txt'), (OLD, OLD))
    write(os.path.join(b, 'night', 'read.mkv'))
    write(os.path.join(b, 'night', 'read.json'))
    write(os.path.join(b, 'night', 'unread.mkv'))
    write(os.path.join(b, 'data', 'LEVEL1.PKD'))

    # Audio tracks copied rather than linked, in discs of every kind; files that only look like them.
    young = time.time() - 3600
    write(os.path.join(b, 'disc_copied', 'tomb_track01.iso'), 'data', young)
    write(os.path.join(b, 'disc_copied', 'tomb.cue'), 'cue', young)
    shutil.copy(TRACK2, os.path.join(b, 'disc_copied', 'tomb_track02.bin'))
    shutil.copy(TRACK3, os.path.join(b, 'disc_copied', 'tomb_track03.bin'))
    shutil.copy(TRACK2, os.path.join(b, 'disc_marked', 'tomb_track09.bin'))
    os.makedirs(os.path.join(b, 'deep', 'er'))
    shutil.copy(TRACK2, os.path.join(b, 'deep', 'er', 'music.bin'))
    write(os.path.join(b, 'disc_copied', 'same_size.bin'), 'track two MUSIC', young)
    write(os.path.join(b, 'disc_copied', 'same_bytes.iso'), 'track two music', young)
    shutil.copy(TRACK2, os.path.join(b, 'disc_copied', 'held_open.bin'))
    write(os.path.join(b, 'disc_copied', 'tomb_track05.bin.housekeep-link'), 'a link left by a stopped run', young)
    os.makedirs(os.path.join(root, 'outside_audio'))
    shutil.copy(TRACK2, os.path.join(root, 'outside_audio', 'tomb_track02.bin'))
    link_dir(os.path.join(b, 'audio_link'), os.path.join(root, 'outside_audio'))
    full = []
    if os.name == 'nt':
        # NTFS gives a file 1023 names: track 3 is given them all, so a copy of it can't link to it.
        names = os.path.join(res, 'names')
        os.makedirs(names)
        for i in range(1022):
            os.link(TRACK3, os.path.join(names, str(i)))
        full = [os.path.join(b, 'disc_full', n) for n in ('a_track03.bin', 'b_track03.bin', 'c_track03.bin')]
        os.makedirs(os.path.join(b, 'disc_full'))
        for f in full:
            shutil.copy(TRACK3, f)
        os.remove(os.path.join(b, 'disc_copied', 'tomb_track03.bin'))

    # A worktree, its own disc swept like the main checkout's, its link to the resources left alone.
    wt = os.path.join(root, 'hkwt_side')
    git('worktree', 'add', '-q', '-b', 'side', wt)
    link_dir(os.path.join(wt, 'external_resources'), res)
    disc(os.path.join(wt, 'build', 'disc_tree'))
    disc(os.path.join(wt, 'builds', 'video'))

    dry = run('--dry-run')
    check('dry run clears nothing', os.path.exists(os.path.join(b, 'disc_old', 'tomb.cue')) and 'would remove' in dry.stdout)
    check('dry run links nothing', ino(os.path.join(b, 'disc_copied', 'tomb_track02.bin')) != ino(TRACK2)
          and 'would make' in dry.stdout)

    held = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', os.path.join(b, 'disc_running', 'tomb.cue').replace('\\', '/')])
    held2 = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', 'hw.py', 'test', os.path.relpath(os.path.join(b, 'disc_running2'), root)])
    handle = open(os.path.join(b, 'disc_open', 'tomb_track01.iso'), 'rb')
    handle2 = open(os.path.join(b, 'disc_copied', 'held_open.bin'), 'rb')
    out = run()
    if out.returncode:
        print(out.stdout, out.stderr)
    handle.close()
    handle2.close()
    held.kill()
    held2.kill()
    held.wait()
    held2.wait()

    e = lambda *p: os.path.exists(os.path.join(b, *p))
    check('an old disc goes', not e('disc_old'))
    check("a tree's own build/disc stays", e('disc', 'tomb.cue'))
    check('a recent disc stays', e('disc_young', 'tomb.cue'))
    check('KEEP holds a disc', e('disc_marked', 'tomb.cue'))
    check('a save state holds a disc', e('disc_state', 'fight.mc0') and e('disc_state', 'tomb_track01.iso'))
    check('a disc named by a running program stays', e('disc_running', 'tomb.cue'))
    check('a disc named by a relative path stays', e('disc_running2', 'tomb.cue'))
    if os.name == 'nt':
        check('a disc with a file open stays whole', e('disc_open', 'tomb.cue') and e('disc_open', 'tomb_track01.iso'))
    check("a build's disc goes, its objects stay", not e('x', 'disc') and e('x', 'obj', 'a.o'))
    check('a folder with no cue is not taken for a disc', e('disc_nocue', 'tomb_track01.iso'))
    check('a folder holding a link stays', e('disc_linked', 'tomb.cue'))
    check('resources behind links are intact', open(os.path.join(res, 'retail.bin')).read() == 'retail disc')
    check('the hard-linked audio survives', open(AUDIO).read() == 'audio')
    check('nothing is taken through a link: disc', os.path.exists(os.path.join(outside, 'disc_out', 'tomb.cue')))
    check('nothing is taken through a link: trace', os.path.exists(big))
    check('an old trace dump goes', not e('night', 'old.trace.txt'))
    check('a recent trace dump stays', e('night', 'young.trace.txt'))
    check('a small text file stays', e('small.txt'))
    check('a recording goes once read', not e('night', 'read.mkv') and e('night', 'read.json'))
    check('a recording nothing read stays', e('night', 'unread.mkv'))
    check('other build output stays', e('data', 'LEVEL1.PKD'))
    check("a worktree's disc goes", not os.path.exists(os.path.join(wt, 'build', 'disc_tree')))
    check('builds/ is left alone', os.path.exists(os.path.join(wt, 'builds', 'video', 'tomb.cue')))
    c = lambda *p: os.path.join(b, 'disc_copied', *p)
    check('a copied audio track becomes a link to the retail track', ino(c('tomb_track02.bin')) == ino(TRACK2)
          and open(c('tomb_track02.bin')).read() == 'track two music')
    if os.name != 'nt':
        check('each track links to its own retail track', ino(c('tomb_track03.bin')) == ino(TRACK3))
    check('a copy in a held disc is linked too, the disc kept', ino(os.path.join(b, 'disc_marked', 'tomb_track09.bin')) == ino(TRACK2)
          and e('disc_marked', 'KEEP'))
    check('a copy anywhere under build/ is linked', ino(os.path.join(b, 'deep', 'er', 'music.bin')) == ino(TRACK2))
    check('same size, other bytes: left alone', ino(c('same_size.bin')) != ino(TRACK2) and open(c('same_size.bin')).read() == 'track two MUSIC')
    check('only .bin files are linked', ino(c('same_bytes.iso')) != ino(TRACK2))
    check('nothing is linked through a link', ino(os.path.join(root, 'outside_audio', 'tomb_track02.bin')) != ino(TRACK2))
    check('a link left by a stopped run is cleared', not e('disc_copied', 'tomb_track05.bin.housekeep-link'))
    check('the retail tracks are intact', open(TRACK2).read() == 'track two music' and open(TRACK3).read() == 'track three, longer music')
    check('no link left beside a copy', not [n for n in os.listdir(c()) if n.endswith('.housekeep-link')])
    if os.name == 'nt':
        check('a copy held open stays a copy', ino(c('held_open.bin')) != ino(TRACK2) and open(c('held_open.bin')).read() == 'track two music')
        check('a full retail track: the first copy keeps its bytes', ino(full[0]) != ino(TRACK3) and open(full[0]).read() == 'track three, longer music')
        check('a full retail track: later copies link to the first', ino(full[1]) == ino(full[0]) and ino(full[2]) == ino(full[0]))
    log = open(os.path.join(b, 'housekeep.log')).read()
    check('every removal is logged', 'disc_old' in log and 'old.trace.txt' in log and 'read.mkv' in log)
    check('the linking is logged', 'retail audio copies made links' in log)
    again = run('--dry-run')
    left = 'would make 1 copies' if os.name == 'nt' else 'would make'      # the copy that was held open
    check('a second run finds no more to link than the copy held open', (left in again.stdout) == (os.name == 'nt'))
    check('no half-deleted folder left', not [n for n in os.listdir(b) if n.endswith('.housekeep-del')])

    disc(os.path.join(b, 'disc_due'))
    run('--if-due')
    check('--if-due clears when due', not e('disc_due'))
    disc(os.path.join(b, 'disc_due2'))
    quiet = run('--if-due')
    check('--if-due waits an hour', e('disc_due2', 'tomb.cue') and not quiet.stdout.strip())

    # drop
    check('drop refuses the main checkout', run('drop', 'repo').returncode != 0 and os.path.exists(os.path.join(repo, 'code.txt')))
    write(os.path.join(wt, 'code.txt'), 'one\nchanged\n', None)
    young = run('drop', 'hkwt_side')
    check('drop refuses an unfinished tree written to today', 'written to within a day' in young.stderr and os.path.exists(os.path.join(wt, 'code.txt')))
    write(os.path.join(wt, 'run.log'), 'log')
    age_tree(wt)
    busy = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', wt])
    named = run('drop', 'hkwt_side')
    busy.kill()
    busy.wait()
    check('drop refuses a tree a running program names', 'a running program names it' in named.stderr and os.path.exists(os.path.join(wt, 'code.txt')))
    done = run('drop', 'hkwt_side')
    if done.returncode:
        print(done.stdout, done.stderr)
    check('drop takes the worktree away', not os.path.exists(wt) and 'hkwt_side' not in git('worktree', 'list').stdout)
    check('drop leaves the resources whole', open(os.path.join(res, 'retail.bin')).read() == 'retail disc' and os.path.exists(AUDIO))
    check('drop keeps uncommitted changes as a patch', 'changed' in open(os.path.join(b, 'worktree_leftovers', 'hkwt_side.patch')).read())
    check('drop keeps untracked files', os.path.exists(os.path.join(b, 'worktree_leftovers', 'hkwt_side', 'run.log')))
    check('drop keeps the branch', 'side' in git('branch', '--list', 'side').stdout)

    # A finished tree, its branch merged and nothing uncommitted, goes the day it is written to.
    wt5 = os.path.join(root, 'hkwt_done')
    git('worktree', 'add', '-q', '-b', 'done', wt5)
    write(os.path.join(wt5, 'feature.txt'), 'feature\n', None)
    git('add', '.', cwd=wt5)
    git('commit', '-qm', 'the feature', cwd=wt5)
    unmerged = run('drop', 'hkwt_done')
    check('drop refuses a fresh tree whose commit is not in main', 'not finished' in unmerged.stderr and os.path.exists(wt5))
    git('merge', '-q', '--no-ff', '-m', 'merge done', 'done')
    write(os.path.join(wt5, 'build', 'out.txt'), 'today', None)
    check('the report lists a finished tree', 'hkwt_done' in run('--dry-run').stdout.split('worktrees finished')[-1].splitlines()[0])
    gone_today = run('drop', 'hkwt_done')
    if gone_today.returncode:
        print(gone_today.stdout, gone_today.stderr)
    check('drop takes a finished tree written to today', not os.path.exists(wt5) and 'done' in git('branch', '--list', 'done').stdout)

    # Log watchers a session left running (tail -f, by full path and by a path from inside the tree) don't hold a tree.
    tail = shutil.which('tail')
    if tail:
        wt6 = os.path.join(root, 'hkwt_watched')
        git('worktree', 'add', '-q', '--detach', wt6)
        write(os.path.join(wt6, 'top.log'), 'top', None)
        write(os.path.join(wt6, 'build', 'run.log'), 'run', None)
        quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        watchers = [subprocess.Popen([tail, '-n', '+1', '-f', os.path.join(wt6, 'top.log').replace('\\', '/')], **quiet),
                    subprocess.Popen([tail, '-n', '+1', '-F', 'build/run.log'], cwd=wt6, **quiet)]
        time.sleep(1)
        watched = run('drop', 'hkwt_watched')
        if watched.returncode:
            print(watched.stdout, watched.stderr)
        sweep = run()
        for w in watchers:
            w.kill()
            w.wait()
        check('drop takes a finished tree that log watchers follow', not os.path.exists(wt6))
        check("drop keeps a watched file that wasn't build output", open(os.path.join(b, 'worktree_leftovers', 'hkwt_watched', 'top.log')).read() == 'top')
        check('a sweep runs with log watchers about', sweep.returncode == 0)
    else:
        print('skip  no tail here: log watchers untested')

    # A detached commit main doesn't have would be lost, so it is refused.
    wt2 = os.path.join(root, 'hkwt_two')
    git('worktree', 'add', '-q', '--detach', wt2)
    write(os.path.join(wt2, 'new.txt'), 'new\n', None)
    git('add', '.', cwd=wt2)
    git('commit', '-qm', 'only here', cwd=wt2)
    age_tree(wt2)
    check('drop refuses a commit on no branch', 'on no branch' in run('drop', 'hkwt_two').stderr and os.path.exists(os.path.join(wt2, 'new.txt')))

    # A big untracked file can't be kept aside, so it is refused.
    wt3 = os.path.join(root, 'hkwt_three')
    git('worktree', 'add', '-q', '--detach', wt3)
    with open(os.path.join(wt3, 'big.dat'), 'wb') as f:
        f.truncate(11 * 1024 * 1024)
    age_tree(wt3)
    check('drop refuses big untracked files', 'too big' in run('drop', 'hkwt_three').stderr and os.path.exists(os.path.join(wt3, 'big.dat')))

    # The user asked (--asked): an unfinished tree written to today goes, big untracked files with it; its unmerged
    # branch stays even with --branch, and a merged one goes with --branch.
    wt7 = os.path.join(root, 'hkwt_asked')
    git('worktree', 'add', '-q', '-b', 'asked', wt7)
    write(os.path.join(wt7, 'switch.txt'), 'measuring\n', None)
    git('add', '.', cwd=wt7)
    git('commit', '-qm', 'measuring only', cwd=wt7)
    with open(os.path.join(wt7, 'huge.dat'), 'wb') as f:
        f.truncate(11 * 1024 * 1024)
    write(os.path.join(wt7, 'note.txt'), 'note', None)
    check('drop without --asked still refuses it', 'written to within a day' in run('drop', 'hkwt_asked').stderr and os.path.exists(wt7))
    asked = run('drop', 'hkwt_asked', '--asked', '--branch')
    if asked.returncode:
        print(asked.stdout, asked.stderr)
    check('drop --asked takes an unfinished tree written to today', not os.path.exists(wt7) and 'hkwt_asked' not in git('worktree', 'list').stdout)
    check('drop --asked keeps small untracked files aside', os.path.exists(os.path.join(b, 'worktree_leftovers', 'hkwt_asked', 'note.txt')))
    check("drop --asked doesn't keep big untracked files", not os.path.exists(os.path.join(b, 'worktree_leftovers', 'hkwt_asked', 'huge.dat')))
    check('drop --asked logs the big files it took', 'huge.dat' in open(os.path.join(b, 'housekeep.log')).read())
    check('drop --branch keeps an unmerged branch', 'asked' in git('branch', '--list', 'asked').stdout and 'branch kept' in asked.stdout)
    wt8 = os.path.join(root, 'hkwt_merged')
    git('worktree', 'add', '-q', '-b', 'merged', wt8)
    write(os.path.join(wt8, 'fix.txt'), 'fix\n', None)
    git('add', '.', cwd=wt8)
    git('commit', '-qm', 'the fix', cwd=wt8)
    git('merge', '-q', '--no-ff', '-m', 'merge fix', 'merged')
    merged = run('drop', 'hkwt_merged', '--branch')
    if merged.returncode:
        print(merged.stdout, merged.stderr)
    check('drop --branch takes a merged branch with its tree', not os.path.exists(wt8) and not git('branch', '--list', 'merged').stdout.strip())

    # The project's limit, lowered to 0.05 GB in the copy under test: check, usage, and what counts how.
    tool = os.path.join(repo, 'tools', 'housekeep.py')
    text = open(tool, encoding='utf-8').read()
    check('the limits are where the test looks for them', all(text.count(t) == 1 for t in ('LIMIT_GB = 100 ', 'WARN_GB = 80 ', 'TREE_GB = 1.5 ')))
    open(tool, 'w', encoding='utf-8').write(text.replace('LIMIT_GB = 100 ', 'LIMIT_GB = 0.05 ').replace('WARN_GB = 80 ', 'WARN_GB = 0.0001 '))

    def sized(path, mb):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(os.urandom(1024) * 1024 * mb)

    def total():
        return float(run('usage').stdout.strip().splitlines()[-1].split()[0])

    for name in ('young.trace.txt',):
        with open(os.path.join(b, 'night', name), 'wb'):
            pass
    wt9 = os.path.join(root, 'hkwt_nine')
    git('worktree', 'add', '-q', '--detach', wt9)
    check('check passes below the limit', run('check', '--adds', '0.01').returncode == 0)
    link_dir(os.path.join(wt9, 'build', 'far'), outside)
    check('usage enters no link', total() < 0.1)
    sized(os.path.join(wt9, 'build', 'big.bin'), 100)
    os.link(os.path.join(wt9, 'build', 'big.bin'), os.path.join(b, 'big_too.bin'))
    check('usage counts a file with two names once', total() == 0.1)
    full = run('check')
    check('check refuses at the limit and says what is largest', full.returncode == 1 and 'refused' in full.stderr and 'hkwt_nine' in full.stdout)
    disc(os.path.join(b, 'disc_again'))
    over = run('check', '--over', os.path.join(b, 'disc_again'))
    check('check lets a disc be written over', over.returncode == 0 and 'going on' in over.stdout)
    check('check refuses a new disc folder', run('check', '--over', os.path.join(b, 'disc_brand_new')).returncode == 1)
    nested = os.path.join(b, 'inner')
    git('worktree', 'add', '-q', '--detach', nested)
    sized(os.path.join(nested, 'build', 'more.bin'), 100)
    check('a worktree inside a checkout counts once', total() == 0.2)
    sized(os.path.join(wt9, 'build', 'big.bin'), 0)
    sized(os.path.join(nested, 'build', 'more.bin'), 0)
    run('usage')
    near = run('check', '--adds', '0.001')
    check('close to the limit, check passes with a warning', near.returncode == 0 and 'warning: the project' in near.stdout)
    run('usage')
    for _ in range(4):
        added = run('check', '--adds', '0.02')
    check('discs passed one after another add up without a new measurement', added.returncode == 1)
    own_tool = os.path.join(wt9, 'tools', 'housekeep.py')
    os.makedirs(os.path.dirname(own_tool), exist_ok=True)
    open(own_tool, 'w', encoding='utf-8').write(text.replace('TREE_GB = 1.5 ', 'TREE_GB = 0.01 '))
    sized(os.path.join(wt9, 'build', 'big.bin'), 20)
    run('usage')
    fat = subprocess.run([sys.executable, '-I', own_tool, 'check'], capture_output=True, text=True)
    check('a worktree over its share is told', fat.returncode == 0 and 'hkwt_nine takes' in fat.stdout)
    sized(os.path.join(wt9, 'build', 'big.bin'), 0)
    plain = os.path.join(root, 'plain', 'tools')
    os.makedirs(plain)
    shutil.copy(tool, plain)
    alone = subprocess.run([sys.executable, '-I', os.path.join(plain, 'housekeep.py'), 'check'], capture_output=True, text=True)
    check('check passes outside a git checkout', alone.returncode == 0)

    # The videos' shared track: a copy links to it only in a tree whose mkdisc.py won't write over a link.
    track = os.path.join(b, 'shared', 'track_x.bin')
    unused = os.path.join(b, 'shared', 'track_unused.bin')
    fresh = os.path.join(b, 'shared', 'track_fresh.bin')
    write(track, 'the videos, all of them')
    write(unused, 'videos of an old build')
    write(fresh, 'videos packed just now, no disc yet', None)
    mine, theirs = os.path.join(b, 'v', 'tomb_track58.bin'), os.path.join(wt9, 'build', 'v', 'tomb_track58.bin')
    for p in (mine, theirs):
        write(p, 'the videos, all of them', time.time())
    write(os.path.join(repo, 'tools', 'mkdisc.py'), 'def place_track(): pass')
    run()
    check("a disc's copy of the videos becomes a link to the shared one", ino(mine) == ino(track))
    check('not in a tree whose mkdisc.py writes over it', ino(theirs) != ino(track))
    check('a shared track no disc uses goes after a day', not os.path.exists(unused) and os.path.exists(fresh) and os.path.exists(track))

    # tools/sharefmv.py: a worktree with the main checkout's video tools links to its videos.
    SHARE = os.path.join(os.path.dirname(TOOL), 'sharefmv.py')
    fmv, out = os.path.join(b, 'fmv'), os.path.join(wt9, 'build', 'fmv')
    write(os.path.join(repo, 'pack.py'), 'pack\n')
    with open(os.path.join(wt9, 'pack.py'), 'wb') as f:
        f.write(b'pack\n')
    write(os.path.join(fmv, 'FMV.TRK'), 'pictures', OLD + 60)
    write(os.path.join(fmv, 'INDEX.BIN'), 'index', OLD + 60)
    share = lambda tree, to: subprocess.run([sys.executable, '-I', SHARE, fmv, to, 'pack.py'], cwd=tree).returncode
    kept = lambda: open(os.path.join(fmv, 'FMV.TRK')).read() == 'pictures'
    check('a worktree with the same tools links to the videos', share(wt9, out) == 0
          and ino(os.path.join(out, 'FMV.TRK')) == ino(os.path.join(fmv, 'FMV.TRK')) and os.path.exists(os.path.join(out, 'INDEX.BIN')))
    check('make finds them up to date', os.path.getmtime(os.path.join(out, 'FMV.TRK')) > os.path.getmtime(os.path.join(wt9, 'pack.py')))
    own = lambda to: subprocess.run([sys.executable, '-I', SHARE, '--own', to]).returncode
    check('the main checkout packs its own', share(repo, fmv) == 1 and kept())
    write(os.path.join(wt9, 'pack.py'), 'pack better', time.time())
    check('other tools: packed here, the link left until then', share(wt9, out) == 1 and os.stat(os.path.join(out, 'FMV.TRK')).st_nlink == 2)
    check('a file of its own to pack into, older than any tool', own(out) == 0 and os.path.getmtime(os.path.join(out, 'FMV.TRK')) == 0)
    write(os.path.join(out, 'FMV.TRK'), 'new pictures', None)
    check("packing here leaves the main checkout's videos alone", kept())
    check('a file with no other name is left as it is', own(out) == 0 and open(os.path.join(out, 'FMV.TRK')).read() == 'new pictures')
    with open(os.path.join(wt9, 'pack.py'), 'wb') as f:
        f.write(b'pack\n')
    share(wt9, out)
    own(fmv)
    check('the main checkout packing again leaves the worktree its videos', open(os.path.join(out, 'FMV.TRK')).read() == 'pictures')
    check('nothing links to videos being packed', share(wt9, out) == 1)
finally:
    if os.name == 'nt':
        for dp, dn, _ in os.walk(root):
            for d in list(dn):
                p = os.path.join(dp, d)
                if os.lstat(p).st_file_attributes & 0x400:
                    os.rmdir(p)
                    dn.remove(d)
    shutil.rmtree(root, ignore_errors=True)

print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
