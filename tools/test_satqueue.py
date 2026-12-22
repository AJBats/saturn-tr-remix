"""Tests tools/satqueue.py with no Saturn touched: python -I tools/test_satqueue.py
A throwaway queue and lock file; the measuring tools stood in for by a function that takes the hold as they do."""
import json
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hw  # noqa: E402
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
hw.deploy = lambda folder, out: events.append(f'deploy {os.path.basename(os.path.dirname(folder))}')
q.QUEUE = os.path.join(root, 'queue')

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


def run(then=None):
    q.run(types.SimpleNamespace(then=then, until=None))


add('a', times=2)
with open(os.path.join(build, 'disc', 'tomb_track01.iso'), 'w') as f:
    f.write('built again')
kept = os.path.join(os.path.dirname(q.job_paths()[0]), 'disc', 'tomb_track01.iso')
check("a build after queueing doesn't change the queued disc", open(kept).read() == 'one')
run(then=build)
check('every run done, in turn', states() == {'a_1': 'done', 'a_2': 'done'})
check('the played disc back last, the Saturn off after it', events[-2:] == ['deploy build', 'off'])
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
run(then=build)
check('someone starting to play stops the queue after the run it is in',
      states()['late'] == 'done' and states()['later'] == 'waiting')
check('and nothing is put on the card under them', not any(e.startswith('deploy') for e in events))

print(f'{len(failures)} failures')
sys.exit(1 if failures else 0)
