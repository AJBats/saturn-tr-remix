"""Tests tools/hw.py's lock and whole-run hold on a throwaway lock file, no Saturn touched: python -I tools/test_hw.py
Two runs never get the Saturn at once, a run's hold covers it from start to power-off, and a run that lost its
hold never switches off someone else's run."""
import os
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

for f in (hw.LOCK_FILE, hw.LOCK_GATE):
    if os.path.exists(f):
        os.remove(f)
os.rmdir(root)
print(f'\n{len(failures)} failed' if failures else '\nall passed')
sys.exit(1 if failures else 0)
