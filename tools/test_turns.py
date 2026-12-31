"""Tests the one line for the Saturn (hw.py lock_take, satqueue.py run) with real processes and no Saturn touched:
    python -I tools/test_turns.py [OLD_HW.PY]
Everything goes on in a throwaway folder (SATURN_RIG, %LOCALAPPDATA%), so the real reservation is never read or written. OLD_HW.PY: another
project's older copy, to check that it and the line get along; without it, the last one from before the line."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = tempfile.mkdtemp(prefix='test_turns_')
os.environ['LOCALAPPDATA'] = ROOT
os.environ['SATURN_RIG'] = os.path.join(ROOT, 'rig.json')
os.environ.pop('TOMB_HW_NAME', None)
sys.path.insert(0, HERE)
import hw  # noqa: E402

assert hw.LOCK_FILE.startswith(ROOT), hw.LOCK_FILE
LOG = os.path.join(ROOT, 'log.txt')
failures = []

COMMON = f'''
import json, os, sys, time
sys.path.insert(0, sys.argv[1])
import hw
assert hw.LOCK_FILE.startswith({ROOT!r})
hw.LINE_GONE_S = 6
ON = {os.path.join(ROOT, 'on')!r}
hw.PLUG_LOOK_S = 1
hw.status = lambda: {{'apower': 8.0 if os.path.exists(ON) else 0.0}}
def say(text):
    with open({LOG!r}, 'a') as f:
        f.write(text + chr(10))
def power_off():
    if os.path.exists(ON):
        os.remove(ON)
        say('off')
hw.power_off = power_off
'''
CLI = COMMON + '''
sys.argv[1:] = sys.argv[2:]
hw.main()
'''
PLAY = COMMON + '''
name, how = sys.argv[2:4]
with hw.held(name, 'a start', 1):
    open(ON, 'w').close()
    say('+' + name)
    if how == 'dies':
        os._exit(1)
    hw.lock_hand_over(name, 'Alan', 'Alan plays: leave it on', 240)
'''
JOB = COMMON + '''
name, seconds, wait = sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
with hw.held(name, 'a test', wait):
    say('+' + name)
    time.sleep(seconds)
    say('-' + name)
'''
TOOL = COMMON + '''
tag = sys.argv[2]
with hw.held(hw.run_name('tool', tag), 'a measure ' + tag, 0):
    say('+' + tag)
    time.sleep(2)
    say('-' + tag)
'''
QUEUE = COMMON + '''
import subprocess, types
import satqueue as q
q.QUEUE = sys.argv[2]
q.tidy = lambda path: None
hw.backup_wrong = lambda folder: ''
hw.deploy = lambda folder, out: say('put back')
def run_job(where, job):
    code = subprocess.run([sys.executable, '-I', sys.argv[3], sys.argv[1], job['tag']]).returncode
    return (dict(summary={}), '') if not code else (None, 'failed')
q.run_job = run_job
q.run(types.SimpleNamespace(then='x', until=None))
'''


def check(what, ok, seen=''):
    print(('ok    ' if ok else 'FAIL  ') + what + ('' if ok else f'   {seen}'))
    if not ok:
        failures.append(what)


def script(name, text):
    path = os.path.join(ROOT, name)
    with open(path, 'w') as f:
        f.write(text)
    return path


job_py, tool_py, queue_py = script('job.py', JOB), script('tool.py', TOOL), script('queue.py', QUEUE)
cli_py, play_py = script('cli.py', CLI), script('play.py', PLAY)
ON = os.path.join(ROOT, 'on')
hw.status = lambda: {'apower': 8.0 if os.path.exists(ON) else 0.0}


def start(*args):
    return subprocess.Popen([sys.executable, '-I', *[str(a) for a in args]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def job(name, seconds, wait=5, copy=HERE):
    return start(job_py, copy, name, seconds, wait)


def cli(*args, copy=HERE):
    r = subprocess.run([sys.executable, '-I', cli_py, copy, 'lock', *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def state():
    with hw.lock_state() as s:
        return dict(s)


def log(fresh=False):
    lines = open(LOG).read().split('\n')[:-1] if os.path.exists(LOG) else []
    if fresh and lines:
        os.remove(LOG)
    return lines


def until(what, seconds=20):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.1)
    return False


def in_line(*names):
    return until(lambda: [w['who'] for w in state().get('line', [])] == list(names))


def one_at_a_time(lines):
    return len(lines) % 2 == 0 and all(a[0] == '+' and b == '-' + a[1:] for a, b in zip(lines[::2], lines[1::2]))


def order(lines):
    return [x[1:] for x in lines if x[0] == '+']


# first come, first served
running = [job('A', 5)]
until(lambda: log() == ['+A'])
for i, name in enumerate('BCD'):
    running.append(job(name, 0.5))
    check(f'{name} waits in line', in_line(*'BCD'[:i + 1]), state())
code, text = cli('status')
check('lock status shows the holder and the line', code == 0 and text.startswith('A holds') and 'in line: B, C, D' in text, text)
code, text = cli('E', '--why', 'no wait')
check('one that will not wait is told and leaves no trace', code == 1 and [w['who'] for w in state()['line']] == ['B', 'C', 'D'], text)
for p in running:
    p.wait()
lines = log(fresh=True)
check('served in the order they came, one at a time', order(lines) == list('ABCD') and one_at_a_time(lines), lines)
check('the line is empty after', state()['line'] == [] and hw.holder_of(state()) is None)
for ask in ([], ['status']):
    code, text = cli(*ask)
    check(f'lock {" ".join(ask)} on a free Saturn takes nothing', 'is free' in text and hw.holder_of(state()) is None, text)

# nobody passes the line in the moment between two holds
with hw.lock_state() as s:
    s['line'] = [dict(id='x', who='X', why='', since=time.time(), seen=time.time())]
code, text = cli('Y', '--why', 'pushing in')
check('a free Saturn that somebody waits for is theirs', code == 1 and 'in line: X' in text, text)
check('a person playing goes ahead of the line', hw.lock_take('person', 'plays', 1, 0, person=True))
hw.lock_release('person')
with hw.lock_state() as s:
    s['line'] = []

# the dead
a, b, c = job('A', 4), None, None
until(lambda: log() == ['+A'])
b = job('B', 0.5)
in_line('B')
c = job('C', 0.5)
in_line('B', 'C')
b.kill()
a.wait()
c.wait()
lines = log(fresh=True)
check('one that dies in line holds up nobody', order(lines) == ['A', 'C'] and one_at_a_time(lines), lines)
a = job('A', 60)
until(lambda: log() == ['+A'])
a.kill()
a.wait()
b = job('B', 0.2)
in_line('B')
time.sleep(3)
check("a dead run's hold stands until its time is over", hw.holder_of(state()) == 'A')
with hw.lock_state() as s:
    s['until'] = time.time() + 1
b.wait()
check('and then the next in line has the Saturn', order(log(fresh=True)) == ['A', 'B'])

# two waiting under one name
a = job('A', 3)
until(lambda: log() == ['+A'])
twins = [job('same', 3), job('same', 3)]
in_line('same', 'same')
said = [p.communicate()[0] for p in [a] + twins]
lines = log(fresh=True)
check('two that wait under one name still go one at a time', order(lines) == ['A', 'same', 'same'] and one_at_a_time(lines), (lines, said))

with hw.lock_state() as s:
    s['line'] = [dict(id=i, who=i, why='', since=5, seen=time.time()) for i in 'ab']
    check('two that come at the same instant have one order', hw.place(s['line'][0]) < hw.place(s['line'][1]))
    s['line'] = []

# giving up
a = job('A', 6)
until(lambda: log() == ['+A'])
check('one whose wait is over leaves the line', not hw.lock_take('T', '', 1, 0.05) and state()['line'] == [])
check('so does one told to give up', not hw.lock_take('T', '', 1, 5, give_up=lambda: True) and state()['line'] == [])
a.wait()
log(fresh=True)

# a Saturn left on
r = start(play_py, HERE, 'R', 'hands over')
out = r.communicate()[0]
check('a run hands its hold over to a player, and leaves the Saturn on', hw.holder_of(state()) == 'Alan' and os.path.exists(ON)
      and 'handed over' in out, out)
with hw.lock_state() as s:
    s['until'] = time.time() - 1
code, text = cli('C', '--why', 'a test')
b = job('B', 0.2)
in_line('B')
check("a game that outlasts its hold is not taken, and why is said", code == 1 and 'somebody may be playing' in text and '--left-on' in text, text)
time.sleep(4)
check('the run in line leaves it alone', os.path.exists(ON) and hw.holder_of(state()) is None and b.poll() is None and log() == ['+R'], log())
os.remove(ON)       # by its own button
b.wait()
check('and has its turn once the Saturn is off', order(log(fresh=True)) == ['R', 'B'])
open(ON, 'w').close()
code, text = cli('C', '--why', 'Alan is done', '--left-on')
check('--left-on takes one that is on', code == 0 and hw.holder_of(state()) == 'C', text)
hw.lock_release('C')
check('a person about to play may have it on', hw.lock_take('person', 'plays', 1, 0, person=True))
hw.lock_release('person')
os.remove(ON)
start(play_py, HERE, 'R', 'dies').wait()
b = job('B', 0.2)
in_line('B')
check("a dead run's Saturn stays on while its hold lasts", os.path.exists(ON) and hw.holder_of(state()) == 'R')
with hw.lock_state() as s:
    s['until'] = time.time() - 1
out = b.communicate()[0]
lines = log(fresh=True)
check('and is switched off by the next in line, which goes on', lines == ['+R', 'off', '+B', '-B'], (lines, out))
real, hw.status = hw.status, lambda: hw.fail('no answer')
check("a plug that doesn't answer: nothing is taken", not hw.lock_take('T', '', 1, 0) and hw.holder_of(state()) is None)
hw.status = real

# satqueue.py's batch, with another project's runs coming
queue = os.path.join(ROOT, 'queue')


def fill(*tags):
    shutil.rmtree(queue, ignore_errors=True)
    for i, tag in enumerate(tags):
        os.makedirs(os.path.join(queue, f'{i + 1:04d}_{tag}'))
        with open(os.path.join(queue, f'{i + 1:04d}_{tag}', 'job.json'), 'w') as f:
            json.dump(dict(tag=tag, kind='trace', state='waiting', tries=0), f)


def ended():
    return [(j['tag'], j['state'], j['tries'], 'started' in j) for j in
            (json.load(open(os.path.join(queue, d, 'job.json'))) for d in sorted(os.listdir(queue)))]


def batch():
    return start(queue_py, HERE, queue, tool_py)


fill('t1', 't2', 't3')
a = batch()
until(lambda: log() == ['+t1'])
others = [job('ark', 1)]
in_line('ark')
others.append(job('daytona', 1))
out = a.communicate()[0]
for p in others:
    p.wait()
lines = log(fresh=True)
back = lines.index('put back') if 'put back' in lines else -1
runs = [x for x in lines if x != 'put back']
check("others in line go between a batch's runs", order(runs) == ['t1', 'ark', 'daytona', 't2', 't3'] and one_at_a_time(runs), lines)
check('the played disc goes back once, after the last', lines.count('put back') == 1 and back == len(lines) - 1, lines)
check('all its runs are done at the first try', ended() == [(t, 'done', 1, False) for t in ('t1', 't2', 't3')], (ended(), out))

fill('t1', 't2', 't3', 't4')
a = job('ark', 3)
until(lambda: log() == ['+ark'])
two = [batch(), batch()]
outs = [p.communicate()[0] for p in two]
a.wait()
lines = [x for x in log(fresh=True) if x != 'put back']
check('a batch started while the Saturn is held waits for it, and two at once make each run once',
      order(lines) == ['ark', 't1', 't2', 't3', 't4'] and one_at_a_time(lines), (lines, outs))
check('and none is spoiled', ended() == [(t, 'done', 1, False) for t in ('t1', 't2', 't3', 't4')], ended())

fill('t1', 't2')
a = job('ark', 60)
until(lambda: log() == ['+ark'])
b = batch()
until(lambda: len(state().get('line', [])) == 1)
with hw.lock_state() as s:      # as satqueue.py play leaves it, once ark has let go
    s.update(who='someone playing', until=time.time() + 60)
out = b.communicate(timeout=30)[0]
a.kill()
check('a batch in line ends when someone plays, with nothing run or put back',
      [e[1:3] for e in ended()] == [('waiting', 0)] * 2 and 'someone is playing' in out and log(fresh=True) == ['+ark'], (ended(), out))
with hw.lock_state() as s:
    s['until'] = 0

# a project with an older copy
old = os.path.join(ROOT, 'old')
os.makedirs(old)
if len(sys.argv) > 1:
    shutil.copy2(sys.argv[1], os.path.join(old, 'hw.py'))
else:
    text = subprocess.run(['git', '-C', HERE, 'show', 'db69906:tools/hw.py'], capture_output=True, check=True).stdout
    with open(os.path.join(old, 'hw.py'), 'wb') as f:
        f.write(text)
for needs in ('maintree.py', 'homerig.py'):
    theirs = os.path.join(os.path.dirname(sys.argv[1]) if len(sys.argv) > 1 else HERE, needs)
    if os.path.exists(theirs):
        shutil.copy2(theirs, old)
code, text = cli('OLD', '--why', 'an older copy', copy=old)
check('an older copy takes a free Saturn', code == 0 and hw.holder_of(state()) == 'OLD', text)
b = job('B', 0.5)
in_line('B')
code, text = cli(copy=old)
check('reads the hold, and leaves the line as it was', 'OLD holds' in text and [w['who'] for w in state()['line']] == ['B'], text)
code, text = cli('OLD2', '--why', 'another', copy=old)
check('is refused while another holds it', code == 1, text)
subprocess.run([sys.executable, '-I', cli_py, old, 'unlock', 'OLD'], capture_output=True)
b.wait()
check('and as it lets go, the line moves on', order(log(fresh=True)) == ['B'])
a = job('A', 3)
until(lambda: log() == ['+A'])
code, text = cli('OLD', '--why', 'an older copy', '--wait', '1', copy=old)
a.wait()
check("an older copy waits for this one's hold", code == 0 and hw.holder_of(state()) == 'OLD', text)
hw.lock_release('OLD')


# Windows gives an app, and all it starts, its own copy of what lies in %LOCALAPPDATA%: an older copy there
APP = os.path.join(ROOT, 'Packages', 'an app', 'LocalCache', 'Local')
THERE = os.path.join(APP, hw.OLD_LOCK)
STALE = dict(who='long gone', why='a hold let go', minutes=30, until=0, since=time.time() - 4 * 86400)


def there():
    with open(THERE, encoding='utf-8') as f:
        return json.load(f)


def put(record):
    with open(THERE, 'w', encoding='utf-8') as f:
        json.dump(record, f)


def old_there(*args):
    r = subprocess.run([sys.executable, '-I', cli_py, old, *args], capture_output=True, text=True,
                       env=dict(os.environ, LOCALAPPDATA=APP))
    return r.returncode, r.stdout + r.stderr


log(fresh=True)
os.makedirs(APP)
for what, record in (('let go', STALE), ('past its time', dict(STALE, until=time.time() - 60)), ('no hold at all', {})):
    put(record)
    code, text = cli()
    check(f'an old hold in an app\'s own copy, {what}: the Saturn is free', 'is free' in text and there() == record, (text, there()))
    check('  and is taken', hw.lock_take('T', '', 1, 0) and hw.holder_of(there()) == 'T')
    hw.lock_release('T')
    check('  and let go there too', hw.holder_of(there()) is None)
code, text = old_there('lock', 'OLD', '--why', 'x')
check('an older copy in the app has the Saturn', code == 0, text)
check('nobody else gets it, and its hold is left as it is', not hw.lock_take('T', '', 1, 0) and hw.holder_of(there()) == 'OLD')
b = job('B', 4)
in_line('B')
code, text = old_there('lock', 'OLD', '--why', 'renewed')
check('it can start its time again', code == 0 and hw.holder_of(state()) == 'OLD', text)
old_there('unlock', 'OLD')
until(lambda: log() == ['+B'])
code, text = old_there('lock', 'OLD', '--why', 'x')
check('once it lets go the line moves on, and it is refused in turn', code == 1 and 'B' in text, text)
c = subprocess.Popen([sys.executable, '-I', job_py, HERE, 'C', '0.2', '5'], env=dict(os.environ, LOCALAPPDATA=APP),
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
in_line('C')
b.wait(), c.wait()
check('a run in the app stands in the same line', log(fresh=True) == ['+B', '-B', '+C', '-C'])
hw.lock_take('T', '', 1, 0)
with open(THERE, encoding='utf-8') as f:
    mine = json.load(f)
put(dict(mine, until=0))        # an older copy let go of what was taken here, under the same name
check('let go by an older copy is let go', hw.holder_of(state()) is None)
hw.lock_take('T', '', 1, 0)
put(dict(STALE, who='other', since=time.time(), until=time.time() + 60))
hw.lock_release('T')
check("a hold of somebody else's there is not let go with ours", hw.holder_of(there()) == 'other' and hw.holder_of(state()) == 'other')
put(STALE)

shutil.rmtree(ROOT, ignore_errors=True)
print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
