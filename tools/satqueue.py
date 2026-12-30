"""Saturn runs lined up while someone plays on it, run one after another with nobody at the machine once it's free.

    python -I tools/satqueue.py add FOLDER TAG --why "..." [--kind measure|trace] [--expect NAME] [--times N] [--first]
        FOLDER: a built disc and its program (build/X with disc/ and 0MAIN.elf, or the two side by side). The disc is
        copied into the queue, so the tree can be built again at once; refused past QUEUE_MAX_GB of copies,
        or if the whole project has no room for them (tools/housekeep.py check).
        measure: a MEASURE=1 disc, read by relmeasure.py sat (about 3 min); trace: an HW_TRACE_AT disc, by hwtrace.py.
        --expect: build/satmodel/NAME.json, Mednafen's run of the same disc: the Saturn's report must show the same
        level and, on a scene that holds still, the same rooms, meshes and faces, or the run is marked bad
        --first: before the runs already waiting, a queue that is running too
    python -I tools/satqueue.py list
    python -I tools/satqueue.py backup FOLDER
        the disc on the card, copied to a new folder, card_NAME in the main checkout's build/, with nothing written to
        the card, compared with the card and marked KEEP, which also holds each file's checksum
    python -I tools/satqueue.py run --then FOLDER [--until HH:MM]
        every waiting run in turn, each by its own tool, which holds the Saturn from the deploy to the power-off. Each
        run waits in hw.py's line for its own turn, so another project's run that waits goes between two of these;
        one that fails is tried once more and the rest go on. --then: this disc, a `backup` of the one being played, goes
        back on the card at the end, the Saturn left off; nothing is written to the card unless it is whole. --until: no run starts
        after that time. Refuses while someone is playing (`play`)
    python -I tools/satqueue.py play      someone is playing: no run by any session starts till `done`
    python -I tools/satqueue.py done      they have finished: the Saturn is switched off, and the runs go on
    python -I tools/satqueue.py stop      `run` ends after the run it is in
    python -I tools/satqueue.py tidy [--dry-run]
        the disc copies of the runs whose result is recorded, cleared (`run` does it after each run by itself). Its
        program, job, log and result stay, and the pictures; a file called KEEP beside job.json keeps the disc too

The queue is the main checkout's build/satqueue, one for every worktree. Results: each run's result.json there."""
import argparse
import contextlib
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import hw  # noqa: E402
import maintree  # noqa: E402

QUEUE = os.path.join(maintree.MAIN, 'build', 'satqueue')
PLAYER = 'someone playing'
PLAY_MINUTES = 7 * 24 * 60
HOUSEKEEP = os.path.join(maintree.MAIN, 'tools', 'housekeep.py')
TURN_DAYS = 7        # how long a run waits in line; the queue's own stops (playing, stop, --until) end the wait
RUN_MINUTES = 30     # a run started longer ago than this without an end has died: its turn comes again
QUEUE_MAX_GB = 2     # of disc copies waiting: 8 to 24 runs
SLIP_MS, SLIP_SPARE_MS = 1.0, 3.4
SLIPPED = 'out of step with VDP1'
HELD_SCENE = dict(rooms=0.6, meshes=0.6, faces=1.5)  # how far a still scene's may differ a frame (faces: the water's
                                                    # shimmers come and go, and Mednafen counts fewer frames)


def job_paths():
    return sorted(glob.glob(os.path.join(QUEUE, '*', 'job.json')))


def read_job(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def next_job():
    """The waiting run whose turn it is, those added with --first before the rest; None with none left. One that
    another `run` is in the middle of isn't waiting."""
    waiting = [p for p in job_paths() if (j := read_job(p))['state'] == 'waiting'
               and time.time() - j.get('started', 0) > RUN_MINUTES * 60]
    return min(waiting, key=lambda p: (not read_job(p).get('first'), p), default=None)


def write_job(path, job):
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(job, f, indent=1)
    os.replace(path + '.tmp', path)


def disc_of(folder):
    folder = folder.rstrip('/\\')
    disc = os.path.join(folder, 'disc') if os.path.isdir(os.path.join(folder, 'disc')) else folder
    return disc, os.path.join(folder, '0MAIN.elf')


def queue_bytes():
    """What the queue's folders take on the drive (a sound track linked elsewhere takes nothing here)."""
    return sum(s.st_size for d, _, names in os.walk(QUEUE) for s in (os.lstat(os.path.join(d, n)) for n in names)
               if s.st_nlink == 1)


def add(a):
    disc, elf = disc_of(a.folder)
    files = hw.disc_files(disc)
    if not os.path.exists(elf):
        sys.exit(f'{elf} is missing: the queue keeps the program with its disc')
    more = a.times * sum(os.path.getsize(f) for n, f in files.items() if not n.endswith('.bin'))
    if queue_bytes() + more > QUEUE_MAX_GB * 1e9:
        sys.exit(f'the queue holds {queue_bytes() / 1e9:.1f} GB and these runs {more / 1e9:.1f} more, over its '
                 f'{QUEUE_MAX_GB} GB: let the waiting ones run first')
    # (a main checkout whose housekeep.py has no `check` yet answers 2: nothing to go by)
    if subprocess.run([sys.executable, '-I', HOUSEKEEP, 'check', '--adds', f'{more / 1e9:.3f}']).returncode == 1:
        sys.exit('nothing queued: the project has no room for the copies')
    expect = None
    if a.expect:
        with open(os.path.join(ROOT, 'build', 'satmodel', a.expect + '.json'), encoding='utf-8') as f:
            expect = json.load(f)
    tree = os.path.dirname(os.path.abspath(elf))
    commit = subprocess.run(['git', '-C', tree, 'describe', '--always', '--dirty'], capture_output=True, text=True).stdout.strip()
    os.makedirs(QUEUE, exist_ok=True)
    for i in range(a.times):
        n = 1 + max([int(os.path.basename(os.path.dirname(p)).split('_')[0]) for p in job_paths()], default=0)
        tag = a.tag + (f'_{i + 1}' if a.times > 1 else '')
        where = os.path.join(QUEUE, f'{n:04d}_{tag}')
        os.makedirs(os.path.join(where, 'disc'))
        for name, source in files.items():
            target = os.path.join(where, 'disc', 'tomb.cue' if name == 'autoboot.cue' else name)
            # the sound tracks are the same in every disc: linked; the game's own track is written over by a build
            if name.endswith('.bin'):
                try:
                    os.link(source, target)
                    continue
                except OSError:
                    pass
            shutil.copy2(source, target)
        shutil.copy2(elf, where)
        write_job(os.path.join(where, 'job.json'), dict(
            tag=tag, kind=a.kind, why=a.why, source=os.path.abspath(a.folder), tree=commit, expect=expect,
            added=time.strftime('%Y-%m-%d %H:%M'), state='waiting', tries=0, first=a.first))
        print(f'queued {n:04d}_{tag} ({a.kind})')


def show(_):
    for p in job_paths():
        j = read_job(p)
        print(f'{os.path.basename(os.path.dirname(p)):32} {j["state"]:8} {j["kind"]:8} {j["why"]}'
              + (f'  [{j["note"]}]' if j.get('note') else ''))
    with hw.lock_state() as state:
        print(hw.state_text(state))


def check(job, result):
    """What is wrong with a measured run, or ''."""
    want, got = (job.get('expect') or {}).get('summary'), result['summary']
    # a frame loop that starts half a frame off VDP1 stays so while it has 3 ms over (render.cpp renderTickSlip): its
    # work is split another way, so it can't stand beside a run in step. One disc does either, by chance; another's
    # scene always does it, so a second run the same way is taken, with its note
    if got.get('vdp1 wait', 0) > SLIP_MS and got.get('spare', 0) > SLIP_SPARE_MS:
        return f'{SLIPPED}: the master waited {got["vdp1 wait"]:.1f} ms for it with {got["spare"]:.1f} to spare'
    if not want:
        return ''
    if want['level'] and want['level'] != got['level']:      # 0: Mednafen's run was read before the disc set it
        return f'level {got["level"]}, not {want["level"]}'
    still = job['expect'].get('still', True)
    off = [f'{k} {got[k]:.1f}, not {want[k]:.1f}' for k, far in HELD_SCENE.items() if abs(got[k] - want[k]) > far]
    return 'another scene: ' + ', '.join(off) if still and off else ''


def run_job(where, job):
    """One run by its own tool; (its result or None, what went wrong)."""
    tag = 'q_' + os.path.basename(where)
    disc = os.path.join(where, 'disc')
    tool = ['relmeasure.py', 'sat', disc, tag] if job['kind'] == 'measure' else ['hwtrace.py', disc, tag]
    with open(os.path.join(where, 'log.txt'), 'a', encoding='utf-8') as log:
        log.write(f'\n== {time.strftime("%Y-%m-%d %H:%M:%S")}\n')
        log.flush()
        code = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', tool[0])] + tool[1:],
                              cwd=ROOT, stdout=log, stderr=log).returncode
    out = os.path.join(ROOT, 'build', 'night', tag + ('_measure.json' if job['kind'] == 'measure' else '.json'))
    if code or not os.path.exists(out):
        return None, f'the run failed (exit {code}): log.txt'
    with open(out, encoding='utf-8') as f:
        return json.load(f), ''


def copy_card(root, folder, reread):
    """The disc at the card's root copied to a new folder, compared with the card read afresh (reread gives its root
    again), then marked KEEP with the files' checksums. Only reads the card."""
    os.makedirs(folder)
    shutil.copy2(os.path.join(root, 'autoboot.cue'), folder)
    with open(os.path.join(folder, 'autoboot.cue')) as f:
        names = ['autoboot.cue'] + re.findall(r'FILE "([^"]+)"', f.read())
    for name in names[1:]:
        shutil.copy2(os.path.join(root, name), folder)
    root = reread()
    different = [n for n in names if not hw.same_bytes(os.path.join(root, n), os.path.join(folder, n))]
    if different or len(names) < 2:
        sys.exit(f'{folder} is no backup, and has no KEEP: {len(names)} files, different from the card: {different}')
    sums = {n: hw.checksum(os.path.join(folder, n)) for n in names}
    with open(os.path.join(folder, 'KEEP'), 'w', encoding='utf-8') as f:
        json.dump(sums, f, indent=1)
    return names


def backup(a):
    def reread():
        with hw.card_released(hw.card_root()[0]):
            pass
        return hw.card_root()

    where, name = os.path.split(os.path.abspath(a.folder))
    if os.path.normcase(where) != os.path.normcase(hw.BACKUPS) or not name.startswith('card_'):
        sys.exit(f'a backup goes in {hw.BACKUPS} as card_NAME, where hw.py looks for it')
    if os.path.exists(a.folder):
        sys.exit(f'{a.folder} is there already')
    with hw.held(hw.run_name('satqueue', 'backup'), "a copy of the card's disc, only reading the card", 0):
        hw.power_off()
        hw.card('pc')
        try:
            names = copy_card(hw.card_root(), a.folder, reread)
        finally:
            hw.card('saturn')
    print(f'{a.folder}: {len(names)} files, all equal to the card')


def someone_plays():
    with hw.lock_state() as state:
        return hw.holder_of(state) == PLAYER


@contextlib.contextmanager
def turn(why, give_up):
    """The Saturn held from its turn in line on, for one run: whatever tool the block starts goes on under this hold and
    lets it go as it ends. False if give_up() ended the wait."""
    name = hw.run_name('satqueue', why)
    if not hw.lock_take(name, why, hw.LOCK_MINUTES, TURN_DAYS * 24 * 60, run=True, give_up=give_up):
        yield False
        return
    os.environ[hw.GIVEN_NAME] = name
    try:
        yield True
    finally:
        del os.environ[hw.GIVEN_NAME]
        with hw.lock_state() as state:
            left = hw.holder_of(state) == name
        if left:        # the tool never took it over, or died with it
            try:
                hw.power_off()
            finally:
                hw.lock_release(name)


def run(a):
    stop = os.path.join(QUEUE, 'stop')
    asked = os.path.getmtime(stop) if os.path.exists(stop) else 0
    if wrong := hw.backup_wrong(a.then):
        sys.exit(f'nothing written to the card: {a.then} is no whole backup of its disc ({wrong}); '
                 'satqueue.py backup FOLDER makes one')
    until = None
    if a.until:
        at = datetime.time.fromisoformat(a.until)
        until = datetime.datetime.combine(datetime.date.today(), at)
        if until < datetime.datetime.now():
            until += datetime.timedelta(days=1)
    if someone_plays():
        sys.exit('someone is playing: satqueue.py done once they have finished')

    def over():
        if someone_plays():
            return 'someone is playing'
        if os.path.exists(stop) and os.path.getmtime(stop) > asked:
            return 'asked to stop'
        return f'it is past {a.until}' if until and datetime.datetime.now() >= until else ''

    done = bad = 0
    ended = ''
    while next_job():
        ended = over()
        if not ended and (wrong := hw.backup_wrong(a.then)):
            ended = f'the backup is no longer whole ({wrong})'
        if ended:
            break
        with turn("Tomb Raider's next run", over) as ours:
            path = ours and next_job()      # looked up now: another `run` may have made the last, or one been added
            if path:
                where, job = os.path.dirname(path), read_job(path)
                job['tries'] += 1
                job['started'] = time.time()
                write_job(path, job)
                result, wrong = run_job(where, job)
                del job['started']
        if not ours:
            ended = over()
            break
        if not path:
            continue
        if result and job['kind'] == 'measure':
            wrong = check(job, result)
        if result:
            write_job(os.path.join(where, 'result.json'), result)       # a bad run's too, to look into
        steady = wrong.startswith(SLIPPED) and job.get('note', '').startswith(SLIPPED)
        if result and (not wrong or steady):
            job.update(state='done', note=wrong and 'both runs ' + wrong)
            done += 1
        else:
            job.update(state='bad' if job['tries'] >= 2 else 'waiting', note=wrong)
            bad += job['state'] == 'bad'
        job['ran'] = time.strftime('%Y-%m-%d %H:%M')
        write_job(path, job)
        print(f'{os.path.basename(where)}: {job["state"]} {job.get("note", "")}', flush=True)
        tidy(path)
    with turn('the played disc back on the card', someone_plays) as ours:
        if not ours:
            print('the played disc not put back: someone has the Saturn', flush=True)
        elif wrong := hw.backup_wrong(a.then):
            sys.exit(f'THE PLAYED DISC IS NOT BACK ON THE CARD: {a.then} is no longer whole ({wrong})')
        else:
            with hw.held(hw.run_name('satqueue', 'put back'), 'the played disc back on the card'):
                hw.deploy(a.then, os.path.join(QUEUE, 'put_back.png'))
            print(f'{a.then} is on the card again, the Saturn off', flush=True)
    print(f'{done} runs done, {bad} bad' + (f'; ended early: {ended}' if ended else ''), flush=True)


def leftovers(path):
    """The files a run no longer needs: its disc's copy, and its recording in this tree, once its result is recorded."""
    where = os.path.dirname(path)
    result = os.path.join(where, 'result.json')
    if read_job(path)['state'] not in ('done', 'bad') or os.path.exists(os.path.join(where, 'KEEP')):
        return []
    try:
        with open(result, encoding='utf-8') as f:
            if not json.load(f):
                return []
    except (OSError, ValueError):
        return []
    disc = os.path.join(where, 'disc')
    files = []
    if os.path.isdir(disc) and not getattr(os.lstat(disc), 'st_reparse_tag', 0):     # never through a link or junction
        files = [e.path for e in os.scandir(disc) if e.is_file(follow_symlinks=False)
                 and os.path.splitext(e.name)[1] in ('.cue', '.iso', '.bin')]
    night = os.path.join(ROOT, 'build', 'night', 'q_' + os.path.basename(where))
    if os.path.exists(night + '.json') and os.path.exists(night + '.mkv'):
        files.append(night + '.mkv')
    return files


def discard(path):
    """Takes a file away; a track shared with other discs is read-only, which the main checkout's tools/links.py knows of."""
    try:
        os.remove(path)
    except PermissionError:
        sys.path.append(os.path.dirname(HOUSEKEEP))
        try:
            import links
        except ImportError:
            raise PermissionError(0, 'read-only') from None
        links.discard(path)


def tidy(path, dry=False):
    """Clears a run's leftovers; the bytes that frees (a sound track linked elsewhere frees none)."""
    freed = 0
    for f in leftovers(path):
        try:
            s = os.stat(f)
            if not dry:
                discard(f)
            freed += s.st_size if s.st_nlink == 1 else 0
        except OSError as e:
            print(f'{f} stays: {e.strerror}', flush=True)
    disc = os.path.join(os.path.dirname(path), 'disc')
    if not dry and os.path.isdir(disc) and not os.listdir(disc):
        os.rmdir(disc)
    return freed


def tidy_all(a):
    total = 0
    for p in job_paths():
        if freed := tidy(p, a.dry_run):
            total += freed
            print(f'{os.path.basename(os.path.dirname(p)):32} {freed / 1e6:6.0f} MB')
    print(f'{total / 1e9:.1f} GB ' + ('would go' if a.dry_run else 'freed'))


def play(_):
    if not hw.lock_take(PLAYER, 'a person is playing on it', PLAY_MINUTES, 0, person=True):
        sys.exit(1)
    print('held for playing: no run starts till satqueue.py done')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('add')
    s.add_argument('folder')
    s.add_argument('tag')
    s.add_argument('--why', required=True)
    s.add_argument('--kind', choices=['measure', 'trace'], default='measure')
    s.add_argument('--expect')
    s.add_argument('--times', type=int, default=1)
    s.add_argument('--first', action='store_true')
    sub.add_parser('list')
    s = sub.add_parser('run')
    s.add_argument('--then', required=True)
    s.add_argument('--until')
    s = sub.add_parser('backup')
    s.add_argument('folder')
    s = sub.add_parser('tidy')
    s.add_argument('--dry-run', action='store_true')
    for name in ('play', 'done', 'stop'):
        sub.add_parser(name)
    a = p.parse_args()
    if a.cmd == 'done':
        if someone_plays():
            hw.power_off()      # left on, it would look like somebody still playing
        hw.lock_release(PLAYER)
    elif a.cmd == 'stop':
        os.makedirs(QUEUE, exist_ok=True)
        with open(os.path.join(QUEUE, 'stop'), 'w') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S\n'))
        print('the queue ends after the run it is in')
    else:
        {'add': add, 'list': show, 'run': run, 'backup': backup, 'play': play, 'tidy': tidy_all}[a.cmd](a)


if __name__ == '__main__':
    main()
