"""Tests tools/hw.py's lock and whole-run hold on a throwaway lock file, no Saturn touched: python -I tools/test_hw.py
Two runs never get the Saturn at once, a run's hold covers it from start to power-off, and a run that lost its
hold never switches off someone else's run."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hw  # noqa: E402

failures = []
switched_off = []


def check(what, ok):
    print(('ok    ' if ok else 'FAIL  ') + what)
    if not ok:
        failures.append(what)


def holder():
    with hw.lock_state() as state:
        return hw.holder_of(state)


root = tempfile.mkdtemp(prefix='test_hw_')
hw.LOCK_FILE = os.path.join(root, 'lock.json')
hw.LOCK_GATE = hw.LOCK_FILE + '.gate'
hw.power_off = lambda: switched_off.append(holder())
hw.status = lambda: {'apower': 0.0}

a, b = hw.run_name('hwtrace', 'x'), hw.run_name('hwtrace', 'x')
check('one run, one name', a == b)
check('two runs of a tool with the same tag in two processes get two names',
      subprocess.run([sys.executable, '-I', '-c', 'import os,sys; sys.path.insert(0, sys.argv[1]); import hw; '
                      'print(hw.run_name("hwtrace", "x"))', os.path.dirname(hw.__file__)],
                     capture_output=True, text=True).stdout.strip() not in ('', a))

with hw.held('run A', 'a test', wait=0):
    check('held: the run holds the Saturn inside the block', holder() == 'run A')
    try:
        hw.lock_take('run B', 'another run', hw.LOCK_MINUTES, 0)
        took = holder() == 'run B'
    except SystemExit:
        took = False
    check('held: another run is refused meanwhile', not took and holder() == 'run A')
check('held: switched off, by its holder, as the block ended', switched_off == ['run A'])
check('held: let go after', holder() is None)

switched_off.clear()
try:
    with hw.held('run C', 'a failing run', wait=0):
        raise RuntimeError('the run failed')
except RuntimeError:
    pass
check('held: a failed run is switched off and let go too', switched_off == ['run C'] and holder() is None)

switched_off.clear()
try:
    with hw.held('run D', 'a run that exits', wait=0):
        hw.fail('a step failed')
except SystemExit:
    pass
check('held: a run stopped by hw.fail is switched off and let go', switched_off == ['run D'] and holder() is None)

switched_off.clear()
with hw.held('run E', 'a run whose hold lapses', wait=0):
    with hw.lock_state() as state:          # E's hold ran out and F took the Saturn
        state.update(who='run F', why='the next run', until=time.time() + 60)
check("held: a run whose hold lapsed leaves the next run's Saturn alone",
      switched_off == [] and holder() == 'run F')

with hw.lock_state() as state:
    state['until'] = 0
with hw.held('run G', 'a run', wait=0):
    try:
        hw.lock_needed('run G')
        kept = True
    except SystemExit:
        kept = False
    check('held: lock_needed under the run\'s own name keeps going', kept)

# a deploy with every step that touches the Saturn or the card stood in for
touched = []


def stop_here():
    touched.append('card')
    raise SystemExit('as far as the card')


hw.BACKUPS = os.path.join(root, 'main', 'build')
hw.card_side = stop_here
hw.shot = lambda out: touched.append('shot')
disc = os.path.join(root, 'disc')


def write(folder, files):
    os.makedirs(folder, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(folder, name), 'w') as f:
            f.write(text)


write(disc, {'tomb.cue': 'FILE "one.iso" BINARY\n', 'one.iso': 'a test disc'})


def reaches_card(call):
    touched.clear()
    try:
        call()
    except SystemExit:
        pass
    return 'card' in touched


def deploy():
    hw.deploy(disc, 'x.png')


def back_up(name, text='played'):
    folder = os.path.join(hw.BACKUPS, name)
    write(folder, {'autoboot.cue': 'FILE "one.iso" BINARY\n', 'one.iso': text})
    sums = {n: hw.checksum(os.path.join(folder, n)) for n in ('autoboot.cue', 'one.iso')}
    write(folder, {'KEEP': json.dumps(sums)})
    return folder


check('deploy: refused with no backup of the card, the card untouched', not reaches_card(deploy))
check('test: refused too, the Saturn not taken',
      not reaches_card(lambda: hw.test(disc, 'run T', '', 0, 0, 0, 'x', 0)) and holder() is None)
old = back_up('card_old')
check('deploy: goes on with a whole backup', reaches_card(deploy))
write(old, {'one.iso': 'plaYed'})
check('deploy: refused with a backup that has changed', not reaches_card(deploy))
new = back_up('card_new')
os.utime(os.path.join(old, 'KEEP'), (1, 1))
check('deploy: the newest backup counts', reaches_card(deploy))
write(new, {'KEEP': ''})
check('deploy: an empty KEEP is no backup', not reaches_card(deploy))

shutil.rmtree(root)
print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
