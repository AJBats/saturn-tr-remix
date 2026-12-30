"""Tests tools/satqueue.py with no Saturn touched: python -I tools/test_satqueue.py
A throwaway queue and lock file; the measuring tools stood in for by a function that takes the hold as they do."""
import json
import os
import shutil
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hw  # noqa: E402
import links  # noqa: E402
import satqueue as q  # noqa: E402

failures, events = [], []


def check(what, ok):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok:
        failures.append(what)


root = tempfile.mkdtemp(prefix='test_satqueue_')
hw.LOCK_FILE = os.path.join(root, 'lock.json')
hw.LOCK_GATE = hw.LOCK_FILE + '.gate'
hw.power_off = lambda: events.append('off')
hw.status = lambda: {'apower': 0.0}
hw.deploy = lambda folder, out: events.append(f'deploy {os.path.basename(folder)}')
q.QUEUE = os.path.join(root, 'queue')
q.HOUSEKEEP = os.path.join(root, 'housekeep.py')


def room(code):
    with open(q.HOUSEKEEP, 'w') as f:
        f.write(f'import sys; assert sys.argv[1:3] == ["check", "--adds"]; sys.exit({code})')


room(0)

build = os.path.join(root, 'build')
os.makedirs(os.path.join(build, 'disc'))
for name, text in (('tomb.cue', 'FILE "tomb_track01.iso" BINARY\nFILE "tomb_track02.bin" BINARY\n'),
                   ('tomb_track01.iso', 'one'), ('tomb_track02.bin', 'two')):
    with open(os.path.join(build, 'disc', name), 'w') as f:
        f.write(text)
with open(os.path.join(build, '0MAIN.elf'), 'w') as f:
    f.write('elf')

SCENE = dict(level=2, rooms=5.0, meshes=91.0, faces=1039.0)
answers = {}


def fake_run(where, job):
    with hw.held(hw.run_name('fake', job['tag']), 'a test', wait=0):
        events.append('run ' + job['tag'])
    answer = answers.get(job['tag'], [SCENE])
    scene = answer.pop(0) if len(answer) > 1 else answer[0]
    return ({'summary': scene}, '') if scene else (None, 'the run failed')


q.run_job = fake_run


def add(tag, times=1, expect=None, first=False):
    q.add(types.SimpleNamespace(folder=build, tag=tag, why='test', kind='measure', expect=None, times=times, first=first))
    if expect:
        for p in q.job_paths():
            j = q.read_job(p)
            if j['tag'] == tag:
                j['expect'] = dict(summary=expect)
                q.write_job(p, j)


def states():
    return {q.read_job(p)['tag']: q.read_job(p)['state'] for p in q.job_paths()}


for code, text, queued in ((1, 'no room in the project: nothing is queued', []), (2, 'no check to ask: queued', ['room'])):
    room(code)
    try:
        add('room')
    except SystemExit:
        pass
    check(text, list(states()) == queued)
for p in q.job_paths():
    os.rename(os.path.dirname(p), os.path.join(root, 'aside'))
room(0)


card, saved = os.path.join(root, 'card'), os.path.join(root, 'saved')
os.makedirs(card)
for name, text in (('autoboot.cue', 'FILE "tomb_track01.iso" BINARY\nFILE "tomb_track02.bin" BINARY\n'),
                   ('tomb_track01.iso', 'played'), ('tomb_track02.bin', 'two'), ('another game.bin', 'his')):
    with open(os.path.join(card, name), 'w') as f:
        f.write(text)
q.copy_card(card, saved, lambda: card)


def run(then=saved):
    q.run(types.SimpleNamespace(then=then, until=None))


def refuses(then):
    """No run made and nothing deployed, with this as the backup."""
    before, was = list(events), states()
    try:
        run(then)
    except SystemExit:
        return events == before and states() == was
    return False


check('a backup holds the disc on the card, no other game, and its KEEP',
      sorted(os.listdir(saved)) == ['KEEP', 'autoboot.cue', 'tomb_track01.iso', 'tomb_track02.bin'] and not hw.backup_wrong(saved))
card2 = os.path.join(root, 'card2')
shutil.copytree(card, card2)
with open(os.path.join(card2, 'tomb_track01.iso'), 'w') as f:
    f.write('plaYed')
try:
    q.copy_card(card, os.path.join(root, 'unequal'), lambda: card2)
    refused = False
except SystemExit:
    refused = True
check('a copy that differs from the card is refused and gets no KEEP',
      refused and not os.path.exists(os.path.join(root, 'unequal', 'KEEP')))


add('a', times=2)
with open(os.path.join(build, 'disc', 'tomb_track01.iso'), 'w') as f:
    f.write('built again')
kept = os.path.join(os.path.dirname(q.job_paths()[0]), 'disc', 'tomb_track01.iso')
check("a build after queueing doesn't change the queued disc", open(kept).read() == 'one')
check('no run with no backup', refuses(os.path.join(root, 'gone')))
check('nor with a disc that is not marked as one', refuses(os.path.join(build, 'disc')))
broken = os.path.join(root, 'broken')
shutil.copytree(saved, broken)
with open(os.path.join(broken, 'tomb_track01.iso'), 'w') as f:
    f.write('plaYed')
check('nor with one that has changed', refuses(broken))
os.remove(os.path.join(broken, 'tomb_track01.iso'))
check('nor with one missing a file', refuses(broken))
run()
check('every run done, in turn', states() == {'a_1': 'done', 'a_2': 'done'})
check('the played disc back last, the Saturn off after it', events[-2:] == ['deploy saved', 'off'])
check('the results kept', all(os.path.exists(os.path.join(os.path.dirname(p), 'result.json')) for p in q.job_paths()))

events.clear()
answers['fails'] = [None]
answers['once'] = [None, SCENE]
add('fails')
add('once')
add('after')
run()
s = states()
check('a failing run is tried twice and marked bad', s['fails'] == 'bad' and events.count('run fails') == 2)
check('one that fails once is done on the second try', s['once'] == 'done')
check('the runs after a bad one go on', s['after'] == 'done')
check('finished runs are not run again', 'run a_1' not in events)

add('scene', expect=SCENE)
add('level', expect=SCENE)
answers['scene'] = [dict(SCENE, meshes=60.0)]
answers['level'] = [dict(SCENE, level=9)]
run()
s = states()
check('another scene than Mednafen saw is marked bad', s['scene'] == 'bad')
check('another level is marked bad', s['level'] == 'bad')
add('slipped')
answers['slipped'] = [{**SCENE, 'vdp1 wait': 4.2, 'spare': 11.0}, SCENE]
add('always')
answers['always'] = [{**SCENE, 'vdp1 wait': 9.9, 'spare': 6.8}] * 2
add('full')
answers['full'] = [{**SCENE, 'vdp1 wait': 4.2, 'spare': 0.5}]
events.clear()
run()
check('a run out of step with VDP1 is made again', events.count('run slipped') == 2 and states()['slipped'] == 'done')
check('a scene always out of step is taken on its second run', events.count('run always') == 2 and states()['always'] == 'done')
check('a scene that fills its frames may wait for VDP1', events.count('run full') == 1 and states()['full'] == 'done')
add('unknown', expect=dict(SCENE, level=0))
run()
check('a level Mednafen did not see is not held against the run', states()['unknown'] == 'done')

events.clear()
add('waits')
add('waits_too')
answers['waits'] = [SCENE]
plain = q.run_job


def another_comes(where, job):
    if job['tag'] == 'waits':
        add('ahead', first=True)
    return plain(where, job)


q.run_job = another_comes
run()
q.run_job = plain
check('a run added with first while the queue runs goes next', [e for e in events if e.startswith('run ')] == ['run waits', 'run ahead', 'run waits_too'])

events.clear()
add('late')
q.play(None)
try:
    run()
    refused = False
except SystemExit:
    refused = True
check('no run while someone plays', refused and states()['late'] == 'waiting' and not events)
hw.lock_release(q.PLAYER)

add('later')


def takes_over(where, job, real=fake_run):
    got = real(where, job)
    q.play(None)
    return got


q.run_job = takes_over
events.clear()
run()
check('someone starting to play stops the queue after the run it is in',
      states()['late'] == 'done' and states()['later'] == 'waiting')
check('and nothing is put on the card under them', not any(e.startswith('deploy') for e in events))


hw.lock_release(q.PLAYER)
lost = os.path.join(root, 'lost')
shutil.copytree(saved, lost)


def loses_it(where, job, real=fake_run):
    os.remove(os.path.join(lost, 'tomb_track01.iso'))
    return real(where, job)


q.run_job = loses_it
add('one_more')
events.clear()
try:
    run(lost)
    told = False
except SystemExit as e:
    told = 'NOT BACK' in str(e)
check('a backup lost during the runs stops them before the next, and says the card is not put back',
      told and [e for e in events if e != 'off'] == ['run later'] and states()['one_more'] == 'waiting')


def has_disc(tag):
    return [os.path.isdir(os.path.join(os.path.dirname(p), 'disc')) for p in q.job_paths() if q.read_job(p)['tag'] == tag][0]


def folder(tag):
    return [os.path.dirname(p) for p in q.job_paths() if q.read_job(p)['tag'] == tag][0]


check("a finished run's disc copy is gone, its program, job and result kept",
      not has_disc('a_1') and all(os.path.exists(os.path.join(folder('a_1'), n)) for n in ('0MAIN.elf', 'job.json', 'result.json')))
check('the disc it was copied from is untouched', len(os.listdir(os.path.join(build, 'disc'))) == 3
      and open(os.path.join(build, 'disc', 'tomb_track02.bin')).read() == 'two')
check('a run that failed without a result keeps its disc', has_disc('fails'))
check('a bad run with its result recorded does not', not has_disc('scene'))
check('a waiting run keeps its disc', has_disc('one_more'))

add('held')
add('keep')
add('notes')
add('recorded')
add('linked')
q.ROOT = root
os.makedirs(os.path.join(root, 'build', 'night'))
for tag, state in (('held', 'held'), ('keep', 'done'), ('notes', 'done'), ('recorded', 'done'), ('linked', 'done')):
    where = folder(tag)
    q.write_job(os.path.join(where, 'job.json'), dict(q.read_job(os.path.join(where, 'job.json')), state=state))
    if tag != 'held':
        q.write_job(os.path.join(where, 'result.json'), dict(summary=SCENE))
open(os.path.join(folder('keep'), 'KEEP'), 'w').close()
with open(os.path.join(folder('notes'), 'disc', 'notes.txt'), 'w') as f:
    f.write('mine')
shared = os.path.join(root, 'videos.bin')
with open(shared, 'w') as f:
    f.write('videos')
os.link(shared, os.path.join(folder('recorded'), 'disc', 'tomb_track03.bin'))
links.lock(shared)
night = os.path.join(root, 'build', 'night', 'q_' + os.path.basename(folder('recorded')))
for end in ('.mkv', '.json', '.png'):
    open(night + end, 'w').close()
elsewhere = os.path.join(root, 'elsewhere')
os.rename(os.path.join(folder('linked'), 'disc'), elsewhere)
import subprocess
subprocess.run(['cmd', '/c', 'mklink', '/J', os.path.join(folder('linked'), 'disc').replace('/', '\\'), elsewhere.replace('/', '\\')],
               check=True, capture_output=True)
q.tidy_all(types.SimpleNamespace(dry_run=True))
check('a dry run removes nothing', has_disc('recorded') and os.path.exists(night + '.mkv'))
q.tidy_all(types.SimpleNamespace(dry_run=False))
check('a held run keeps its disc', has_disc('held'))
check('a run with a KEEP file keeps its disc', len(os.listdir(os.path.join(folder('keep'), 'disc'))) == 3)
check('a file that is not part of the disc stays', os.listdir(os.path.join(folder('notes'), 'disc')) == ['notes.txt'])
check('its recording goes, the numbers and the picture stay', not has_disc('recorded') and not os.path.exists(night + '.mkv')
      and os.path.exists(night + '.json') and os.path.exists(night + '.png'))
check('a shared read-only track goes from the run, and stays read-only for the others',
      open(shared).read() == 'videos' and links.locked(shared) and os.stat(shared).st_nlink == 1)
check('nothing goes through a junction', len(os.listdir(elsewhere)) == 3)

before, q.QUEUE_MAX_GB = len(q.job_paths()), 0
try:
    add('over')
    refused = False
except SystemExit:
    refused = True
check("a run past the queue's room is refused, nothing copied", refused and len(q.job_paths()) == before
      and len(os.listdir(q.QUEUE)) == before)
q.QUEUE_MAX_GB = 5
add('fits')
check('one that fits is taken', len(q.job_paths()) == before + 1)

print(f'{len(failures)} failures')
sys.exit(1 if failures else 0)
