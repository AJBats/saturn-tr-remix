"""Tests tools/housekeep.py on a throwaway repository: python -I tools/test_housekeep.py
Every rule, above all that it never reaches through a link or takes what it should keep."""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'housekeep.py')
OLD = time.time() - 5 * 86400
failures = []
sys.path.insert(0, os.path.dirname(TOOL))
import housekeep  # noqa: E402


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


def disc(folder, age=OLD, extra=(), recorded=True):
    """A disc folder as tools/snapshot.sh leaves it, its audio hard-linked from AUDIO."""
    write(os.path.join(folder, 'tomb_track01.iso'), 'data', age)
    write(os.path.join(folder, 'tomb.cue'), 'cue', age)
    os.makedirs(folder, exist_ok=True)
    os.link(AUDIO, os.path.join(folder, 'tomb_track02.bin'))
    for name in extra:
        write(os.path.join(folder, name), 'x', age)
    if recorded:
        housekeep.record_disc(folder)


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
    level = os.path.join(root, 'levels', 'packing_x')
    write(os.path.join(level, 'LEVEL1.PKD'), 'level')
    os.utime(level, (OLD, OLD))
    check('a shared level just made stays', housekeep.unused_level(level, OLD) is None)
    check('an old one that no checkout has can go', housekeep.unused_level(level, time.time() + 60) == 5)
    real_walk = housekeep.walk

    def walk_and_lose(path):
        yield from real_walk(path)
        shutil.rmtree(path)
    housekeep.walk = walk_and_lose
    check('a level another build moves away meanwhile is passed over', housekeep.unused_level(level, time.time() + 60) is None)
    housekeep.walk = real_walk
    check('so is one gone before it is looked at', housekeep.unused_level(level, time.time() + 60) is None)
    repo = os.path.join(root, 'repo')
    os.makedirs(os.path.join(repo, 'tools'))
    for tool in ('housekeep.py', 'links.py', 'expire.py', 'medhome.py', 'maintree.py'):
        shutil.copy(os.path.join(os.path.dirname(TOOL), tool), os.path.join(repo, 'tools', tool))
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
    disc(os.path.join(b, 'disc_young'), age=time.time() - 1800)
    disc(os.path.join(b, 'disc_tested'), age=time.time() - 4000)
    disc(os.path.join(b, 'disc_marked_today'), age=time.time() - 4000, extra=['KEEP'])
    disc(os.path.join(b, 'disc_running_today'), age=time.time() - 4000)
    for name, state in (('waiting', 'waiting'), ('held', 'held'), ('done', 'done')):
        disc(os.path.join(b, 'disc_q' + name), age=time.time() - 4000)
        write(os.path.join(b, 'satqueue', '0001_' + name, 'job.json'),
              json.dumps({'state': state, 'source': os.path.join(b, 'disc_q' + name)}))
        disc(os.path.join(b, 'satqueue', '0001_' + name, 'disc'))
    disc(os.path.join(b, 'disc_marked'), extra=['KEEP'])
    disc(os.path.join(b, 'disc_state'), extra=['fight.mc0'])
    disc(os.path.join(b, 'disc_running'))
    disc(os.path.join(b, 'disc_running2'))
    disc(os.path.join(b, 'disc_open'))
    disc(os.path.join(b, 'x', 'disc'))
    write(os.path.join(b, 'x', 'obj', 'a.o'))
    disc(os.path.join(b, 'soak', 'disc'))
    write(os.path.join(b, 'soak', 'KEEP'))
    disc(os.path.join(b, 'card_copy'), recorded=False)
    disc(os.path.join(b, 'swapped'))
    write(os.path.join(b, 'swapped', 'tomb_track01.iso'), 'another disc', OLD)
    disc(os.path.join(b, 'original'))
    shutil.copytree(os.path.join(b, 'original'), os.path.join(b, 'backup'))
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

    listed = run()
    due = run('--if-due')
    os.remove(os.path.join(b, 'housekeep.stamp'))
    check('without build/housekeep.on a run only lists', os.path.exists(os.path.join(b, 'disc_old', 'tomb.cue')) and 'would remove' in listed.stdout
          and 'would remove' in due.stdout and not os.path.exists(os.path.join(b, 'housekeep.log')))
    check('a disc nothing recorded is named', any('card_copy' in line and 'would' not in line for line in listed.stdout.splitlines()))
    write(os.path.join(b, 'housekeep.on'))

    held = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', os.path.join(b, 'disc_running', 'tomb.cue').replace('\\', '/')])
    held3 = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', '--cue', 'build/disc_running_today/tomb.cue'])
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
    held3.kill()
    held3.wait()
    held.wait()
    held2.wait()

    e = lambda *p: os.path.exists(os.path.join(b, *p))
    check('an old disc goes', not e('disc_old'))
    check("a tree's own build/disc stays", e('disc', 'tomb.cue'))
    check('a disc just built, its test to come, stays', e('disc_young', 'tomb.cue'))
    check("today's disc goes once its test is over", not e('disc_tested'))
    check("today's disc marked KEEP stays", e('disc_marked_today', 'tomb_track01.iso'))
    check("today's disc a program plays stays", e('disc_running_today', 'tomb_track01.iso'))
    check('a disc queued for the Saturn stays', e('disc_qwaiting', 'tomb.cue') and e('disc_qheld', 'tomb.cue'))
    check('a disc whose run is done goes', not e('disc_qdone'))
    check("the queue's own copies are its own to clear", all(e('satqueue', '0001_' + n, 'disc', 'tomb.cue') for n in ('waiting', 'held', 'done')))
    check('KEEP holds a disc', e('disc_marked', 'tomb.cue'))
    check('a disc no build tool recorded stays', e('card_copy', 'tomb_track01.iso'))
    check('a recorded disc with another put in its place stays', e('swapped', 'tomb_track01.iso'))
    check('a whole copy of a recorded disc stays, the recorded one goes', e('backup', 'tomb_track01.iso') and not e('original'))
    check("KEEP beside a build's disc folder holds the disc", e('soak', 'disc', 'tomb_track01.iso'))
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

    # a worktree's older copy of the script: the run it starts goes by the main checkout's
    older = os.path.join(wt, 'tools', 'housekeep.py')
    with open(older, encoding='utf-8') as f:
        text = f.read()
    write(older, text.replace("def sweep(dry, quiet):", "def sweep(dry, quiet):\n    print('THE OLD RULES')"), None)
    disc(os.path.join(b, 'disc_due3'))
    by_tree = subprocess.run([sys.executable, '-I', older], capture_output=True, text=True, cwd=wt)
    check("a worktree's run goes by the main checkout's rules", 'THE OLD RULES' not in by_tree.stdout and not e('disc_due3') and not by_tree.returncode)
    git('checkout', '--', 'tools/housekeep.py', cwd=wt)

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
    check('the report says why a finished tree stays', 'hkwt_done: written to at' in run('--dry-run').stdout)
    gone_today = run('drop', 'hkwt_done')
    if gone_today.returncode:
        print(gone_today.stdout, gone_today.stderr)
    check('drop takes a finished tree written to today', not os.path.exists(wt5) and 'done' in git('branch', '--list', 'done').stdout)

    # The run by itself: a merged tree goes an hour after it was last written to, and nothing else does.
    def tree(name, commit=True, merge=True):
        path = os.path.join(root, 'hka_' + name)
        git('worktree', 'add', '-q', '-b', 'a_' + name, path)
        write(os.path.join(path, 'build', 'notes.txt'), 'measured ' + name)
        write(os.path.join(path, 'build', 'spot.mc0'), 'a save state')
        write(os.path.join(path, 'build', 'obj', 'a.o'), 'object')
        if commit:
            write(os.path.join(path, name + '.txt'), 'work\n', None)
            git('add', '.', cwd=path)
            git('commit', '-qm', 'work of ' + name, cwd=path)
        if merge and commit:
            git('merge', '-q', '--no-ff', '-m', 'merge ' + name, 'a_' + name)
        return path

    def quiet_for(path, seconds):
        when = time.time() - seconds
        folder = git('rev-parse', '--absolute-git-dir', cwd=path).stdout.strip()
        for top in (path, folder):
            for d, _, names in os.walk(top):
                for n in names:
                    os.utime(os.path.join(d, n), (when, when))

    trees = {n: tree(n) for n in ('gone', 'busy', 'changed', 'staged', 'newfile', 'named', 'inside', 'open', 'keep', 'queued', 'merging')}
    trees['unmerged'] = tree('unmerged', merge=False)
    # paused by its session: on no branch; merged three hours ago and worked in since; with results nothing else holds
    for n in ('nobranch', 'shots', 'capture', 'elsewhere'):
        trees[n] = tree(n)
    git('checkout', '-q', '--detach', cwd=trees['nobranch'])
    write(os.path.join(trees['shots'], 'build', 'look', 'hall.png'), 'a picture')
    write(os.path.join(trees['capture'], 'build', 'bot', 'run.txt'), 'x' * (3 * 1024 * 1024))
    write(os.path.join(trees['elsewhere'], 'build', 'look', 'hall.png'), 'a picture')
    os.link(os.path.join(trees['elsewhere'], 'build', 'look', 'hall.png'), os.path.join(root, 'hall.png'))
    write(os.path.join(trees['elsewhere'], 'build', 'try_home', 'firmware', 'bios.rom'), 'the emulator\'s own')
    disc(os.path.join(trees['elsewhere'], 'build', 'try', 'disc'))
    os.environ['GIT_COMMITTER_DATE'] = f'{int(time.time()) - 10800} +0000'
    trees['paused'] = tree('paused')
    del os.environ['GIT_COMMITTER_DATE']
    trees['new'] = tree('new', commit=False)
    trees['old_base'] = tree('old_base', commit=False)
    write(os.path.join(trees['changed'], 'code.txt'), 'one\nnot committed\n', None)
    write(os.path.join(trees['staged'], 'code.txt'), 'one\nstaged\n', None)
    git('add', '.', cwd=trees['staged'])
    write(os.path.join(trees['newfile'], 'new.cpp'), 'never added')
    write(os.path.join(trees['gone'], 'run.log'), 'a log')
    write(os.path.join(trees['keep'], 'build', 'disc_play', 'KEEP'))
    write(os.path.join(b, 'satqueue', '0002_tree', 'job.json'),
          json.dumps({'state': 'waiting', 'source': os.path.join(trees['queued'], 'build', 'disc')}))
    write(os.path.join(git('rev-parse', '--absolute-git-dir', cwd=trees['merging']).stdout.strip(), 'MERGE_HEAD'), 'x')
    for n, path in trees.items():
        quiet_for(path, {'busy': 1800, 'old_base': 90000}.get(n, 4000))
    # its files' dates were just changed: recorded again, the record itself as old
    housekeep.record_disc(os.path.join(trees['elsewhere'], 'build', 'try', 'disc'))
    os.utime(os.path.join(trees['elsewhere'], 'build', 'made_discs', 'try~disc.json'), (time.time() - 4000,) * 2)
    sleeper = 'import time; time.sleep(120)'
    programs = [subprocess.Popen([sys.executable, '-c', sleeper, trees['named']]), subprocess.Popen([sys.executable, '-c', sleeper], cwd=trees['inside'])]
    handle = open(os.path.join(trees['open'], 'build', 'notes.txt'))
    time.sleep(1)
    would = run('--dry-run')
    check('a dry run drops no tree', all(os.path.isdir(p) for p in trees.values()) and 'would drop the merged worktree hka_gone' in would.stdout)
    auto = run()
    handle.close()
    for p in programs:
        p.kill()
        p.wait()
    if auto.returncode:
        print(auto.stdout, auto.stderr)
    there = {n for n, p in trees.items() if os.path.exists(os.path.join(p, 'code.txt'))}
    check('by itself: a merged tree goes', 'gone' not in there and 'hka_gone' not in git('worktree', 'list').stdout)
    check('by itself: a tree without work of its own goes after a day', 'old_base' not in there)
    kept = os.path.join(b, 'worktree_leftovers', 'hka_gone')
    check('its results and save states are kept, its objects not', os.path.exists(os.path.join(kept, 'build', 'notes.txt'))
          and os.path.exists(os.path.join(kept, 'build', 'spot.mc0')) and os.path.exists(os.path.join(kept, 'run.log'))
          and not os.path.exists(os.path.join(kept, 'build', 'obj')))
    if 'elsewhere' in there:
        print([line for line in would.stdout.splitlines() if 'elsewhere' in line])
    check('by itself: one with only build output and files kept elsewhere goes', 'elsewhere' not in there and os.path.exists(os.path.join(root, 'hall.png')))
    check('each tree that stays is listed with the reason', all(f'hka_{n}: {why}' in would.stdout for n, why in (
        ('nobranch', 'no branch is checked out'), ('paused', 'worked in after its merge'), ('shots', 'results saved nowhere else: 1 files'),
        ('capture', 'results saved nowhere else: 1 files'))))
    check('its branch is kept', 'a_gone' in git('branch', '--list', 'a_gone').stdout)
    for n, why in (('unmerged', 'commits not in main'), ('changed', 'an uncommitted change'), ('staged', 'a staged change'),
                   ('newfile', 'a new file never added'), ('busy', 'a file written within the hour'), ('new', 'no work in it yet'),
                   ('named', 'a program that names it'), ('keep', 'a disc marked KEEP'), ('queued', 'a run queued for the Saturn'),
                   ('merging', 'a merge under way'), ('nobranch', 'no branch checked out'), ('paused', 'work done after its merge'),
                   ('shots', 'a picture saved nowhere else'), ('capture', 'a result too big to be saved')):
        check(f'by itself: a tree with {why} stays', n in there)
    if os.name == 'nt':
        check('by itself: a tree a program works in stays', 'inside' in there)
        check('by itself: a tree with a file open stays', 'open' in there)
    check('drop has no dry run', run('drop', 'hka_busy', '--dry-run').returncode != 0 and os.path.isdir(trees['busy']))

    # build/housekeep.lean: large results and discs nobody marked hold a merged tree for a day, a dated KEEP till its day.
    lean = {n: trees[n] for n in ('shots', 'capture', 'nobranch', 'keep')}
    write(os.path.join(lean['shots'], 'build', 'look', 'hall.tga'), 'a picture no rule for captures takes')
    lean['strange'], lean['marked'] = tree('strange'), tree('marked')
    disc(os.path.join(lean['strange'], 'build', 'copied', 'disc'), recorded=False)
    for n, day in (('keep', '2001-01-01'), ('marked', '2999-01-01')):
        write(os.path.join(lean[n], 'build', 'disc_play', 'KEEP'), f'until {day}: to play')
    write(os.path.join(b, 'housekeep.lean'))
    for path in lean.values():
        quiet_for(path, 80000)
    young = run('--dry-run')
    check('lean: a tree with something to lose has a day', all(f'would drop the merged worktree hka_{n}' not in young.stdout
          for n in ('shots', 'capture', 'nobranch', 'strange')))
    for path in lean.values():
        quiet_for(path, 90000)
    os.remove(os.path.join(b, 'housekeep.lean'))
    off = run('--dry-run')
    check('without the file such a tree stays, and the list says it would go', 'would drop the merged worktree hka_shots' not in off.stdout
          and any('hka_shots' in line and 'would go with build/housekeep.lean' in line for line in off.stdout.splitlines()))
    write(os.path.join(b, 'housekeep.lean'))
    went = run()
    os.remove(os.path.join(b, 'housekeep.lean'))
    for n in ('shots', 'capture', 'nobranch', 'keep', 'strange'):
        check(f'lean: {n} goes after it', not os.path.exists(lean[n]) or print(went.stdout[-3000:], went.stderr))
    check('lean: one marked to a day to come stays', os.path.exists(lean['marked']))
    note = os.path.join(b, 'worktree_leftovers', 'hka_shots', 'not_kept.txt')
    check('what it did not keep is written down', os.path.exists(note) and 'hall.tga' in open(note).read())

    # done: a test's captures at once, from any checkout, only there, and only once the rules are switched on
    test, other = os.path.join(b, 'my_test'), os.path.join(b, 'other_test', 'a.png')
    now = time.time()
    for path in (os.path.join(test, 'run1', 'a.png'), os.path.join(test, 'table.txt'), other):
        write(path, 'x', now)
    check('done only lists without housekeep.lean', 'would clear' in run('done', test).stdout and os.path.exists(os.path.join(test, 'run1', 'a.png')))
    write(os.path.join(b, 'housekeep.lean'))
    check('done has a dry run', 'would clear' in run('done', test, '--dry-run').stdout and os.path.exists(os.path.join(test, 'run1', 'a.png')))
    using = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)', 'build/my_test/run1'])
    check('done leaves what another program names', 'a running program names it' in run('done', test).stdout and os.path.exists(os.path.join(test, 'run1', 'a.png')))
    using.kill()
    using.wait()
    # called from a script whose own command line names the test
    call = 'import subprocess, sys; r = subprocess.run(sys.argv[1:6], capture_output=True, text=True); print(r.stdout)'
    ended = subprocess.run([sys.executable, '-c', call, sys.executable, '-I', os.path.join(repo, 'tools', 'housekeep.py'), 'done',
                            'build/my_test'], capture_output=True, text=True, cwd=repo)
    check('done clears the captures of its test alone', 'cleared' in ended.stdout and not os.path.exists(os.path.join(test, 'run1', 'a.png'))
          and os.path.exists(os.path.join(test, 'table.txt')) and os.path.exists(other))
    check('done is logged', 'test done' in open(os.path.join(b, 'housekeep.log')).read())
    check('done takes no folder but a test\'s', all(run('done', p).returncode for p in (b, repo, os.path.join(b, 'disc'), root, os.path.join(b, 'none'))))
    os.remove(os.path.join(b, 'housekeep.lean'))
    check('and its small results are kept', os.path.exists(os.path.join(b, 'worktree_leftovers', 'hka_capture', 'build', 'notes.txt')))

    # Files shared read-only: what's dropped or cleared leaves the other names as they are.
    entry = os.path.join(b, 'shared', 'levels', 'abc')
    unused = os.path.join(b, 'shared', 'levels', 'def')
    for folder in (entry, unused):
        write(os.path.join(folder, 'LEVEL.PKD'), 'packed')
        os.chmod(os.path.join(folder, 'LEVEL.PKD'), stat.S_IREAD)
        os.utime(folder, (OLD, OLD))
    mine = os.path.join(trees['busy'], 'build', 'data', 'LEVEL1.PKD')
    os.makedirs(os.path.dirname(mine))
    os.link(os.path.join(entry, 'LEVEL.PKD'), mine)
    run()
    check('a shared level a tree links to stays', os.path.exists(os.path.join(entry, 'LEVEL.PKD')))
    check('one made today stays, used or not', os.path.exists(unused))
    dropped = run('drop', 'hka_busy')
    check('a tree with links to it is dropped', not os.path.exists(trees['busy']) or print(dropped.stdout, dropped.stderr))
    check('and the shared level is whole and read-only', open(os.path.join(entry, 'LEVEL.PKD')).read() == 'packed'
          and not os.stat(os.path.join(entry, 'LEVEL.PKD')).st_mode & stat.S_IWRITE)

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
    with open(os.path.join(b, 'bios.bin'), 'wb') as f:
        f.write(os.urandom(512 * 1024))
    for i in range(400):
        os.link(os.path.join(b, 'bios.bin'), os.path.join(b, f'bios{i}.bin'))
    check('and a BIOS with 400 names', total() == 0.1)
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
    for tool_file in ('links.py', 'expire.py', 'medhome.py', 'maintree.py'):
        shutil.copy(os.path.join(os.path.dirname(TOOL), tool_file), plain)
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
    def fmv_tool(tree, *args):
        return subprocess.run([sys.executable, '-I', SHARE] + list(args), cwd=tree).returncode

    share = lambda tree, to: fmv_tool(tree, 'link', fmv, to, 'pack.py')
    own = lambda to: fmv_tool(repo, 'own', to)
    kept = lambda: open(os.path.join(fmv, 'FMV.TRK')).read() == 'pictures'
    made = lambda to: os.path.getmtime(os.path.join(to, 'made'))
    track = os.path.join(out, 'FMV.TRK')
    check('videos from before there were marks count as up to date', share(repo, fmv) == 0 and kept() and made(fmv) > OLD + 60)
    check('a worktree with the same tools links to them', share(wt9, out) == 0
          and ino(track) == ino(os.path.join(fmv, 'FMV.TRK')) and os.path.exists(os.path.join(out, 'INDEX.BIN')))
    check('make finds them up to date', made(out) > os.path.getmtime(os.path.join(wt9, 'pack.py')))
    check('and they are read-only', not os.stat(track).st_mode & stat.S_IWRITE)
    write(os.path.join(wt9, 'pack.py'), 'pack better', time.time())
    check('other tools: packed here, the link left until then', share(wt9, out) == 1 and os.stat(track).st_nlink == 2)
    check('a file of its own to pack into, older than any tool', own(out) == 0 and made(out) == 0 and os.path.getsize(track) == 0)
    write(track, 'new pictures', None)
    fmv_tool(wt9, 'done', out, 'pack.py')
    check("packing here leaves the main checkout's videos alone", kept())
    check('and is up to date after it', share(wt9, out) == 0 and open(track).read() == 'new pictures')
    check('a file with no other name is written over, not replaced', own(out) == 0 and open(track).read() == 'new pictures')
    with open(os.path.join(wt9, 'pack.py'), 'wb') as f:
        f.write(b'pack\n')
    check('the old tools again: linked again', share(wt9, out) == 0 and open(track).read() == 'pictures')
    own(fmv)
    check('the main checkout packing again leaves the worktree its videos', open(track).read() == 'pictures'
          and os.path.getsize(os.path.join(fmv, 'FMV.TRK')) == 0)
    os.remove(os.path.join(out, 'made'))
    check('nothing links to videos being packed', share(wt9, out) == 1)
finally:
    if os.name == 'nt':
        for dp, dn, _ in os.walk(root):
            for d in list(dn):
                p = os.path.join(dp, d)
                if os.lstat(p).st_file_attributes & 0x400:
                    os.rmdir(p)
                    dn.remove(d)
    for dp, _, names in os.walk(root):
        for n in names:
            os.chmod(os.path.join(dp, n), stat.S_IWRITE)
    shutil.rmtree(root, ignore_errors=True)

print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
