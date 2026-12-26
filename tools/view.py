"""A Mednafen window on a disc for the user to play, beside any other
running: its own automation and home folders (build/view_NAME_ipc, _home; the
home a copy of the main checkout's settings and firmware), sound on.

    python -I tools/view.py NAME CUE [--state FILE] [--shot FRAME FILE | --mute] [--home DIR]

--home: the settings and firmware to copy instead (the PlayStation's: the main checkout's build/ps1/home).

--state: starts from this save state instead of booting. Several places to play need one disc of a build and a state
each, not a disc each: a disc built to start elsewhere differs in a few sectors, and its state plays on the first disc.

--mute: a window without sound (a second one beside the first). With --shot, no window to play: runs to FRAME, saves a screenshot and quits.
The window stays until the user closes it; this script returns once the game
runs.
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import medhome  # noqa: E402
from maintree import MAIN  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE = os.path.join(MAIN, 'tools', 'mednafen', 'src', 'mednafen.exe')
SHARED_HOME = os.path.join(MAIN, 'build', 'mednafen_home')


def main():
    name, cue = sys.argv[1], os.path.abspath(sys.argv[2]).replace('\\', '/')
    shot = sys.argv[sys.argv.index('--shot') + 1:][:2] if '--shot' in sys.argv else None
    seed = sys.argv[sys.argv.index('--home') + 1] if '--home' in sys.argv else SHARED_HOME
    # Mednafen titles its window after the cue: a copy named for this window, beside the disc's own
    titled = os.path.join(os.path.dirname(cue), name + '.cue')
    if os.path.basename(cue) != name + '.cue':
        shutil.copy(cue, titled)
        cue = titled.replace('\\', '/')
    ipc = os.path.join(ROOT, 'build', f'view_{name}_ipc')
    home = os.path.join(ROOT, 'build', f'view_{name}_home')
    lock = os.path.join(home, 'mednafen.lck')
    try:
        if os.path.exists(lock):
            os.remove(lock)
    except PermissionError:
        sys.exit(f'a Mednafen is already running on {home}')
    os.makedirs(ipc, exist_ok=True)
    medhome.make(home, seed)
    action, ack_file = os.path.join(ipc, 'mednafen_action.txt'), os.path.join(ipc, 'mednafen_ack.txt')
    for f in (action, ack_file):
        if os.path.exists(f):
            os.remove(f)
    stderr_path = os.path.join(ROOT, 'build', f'view_{name}_stderr.txt')
    with open(stderr_path, 'w') as stderr:
        proc = subprocess.Popen([EXE, '--sound', '0' if shot or '--mute' in sys.argv else '1', '-cd.image_memcache', '1',
                                 '-filesys.fname_sav', '%f.%x',     # one save memory a window, whatever the build (not one a disc image)
                                 '--automation', ipc, cue],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr,
                                env=dict(os.environ, MEDNAFEN_HOME=home),
                                creationflags=getattr(subprocess, 'DETACHED_PROCESS', 0))

    def ack():
        try:
            with open(ack_file) as f:
                return f.read().strip()
        except OSError:
            return ''

    seq = [0]

    def send(cmd, expect, timeout=120):
        seq[0] += 1
        before = ack()
        with open(action + '.tmp', 'w', newline='\n') as f:
            f.write(f'# {seq[0]}{"." * (seq[0] % 16)}\n{cmd}\n')
        os.replace(action + '.tmp', action)
        deadline = time.time() + timeout
        while time.time() < deadline:
            reply = ack()
            if not expect and time.time() > deadline - timeout + 1:
                return ''
            if reply and reply != before and expect in reply:
                return reply
            if proc.poll() is not None:
                sys.exit(f'{cmd}: Mednafen exited: {open(stderr_path, encoding="utf-8", errors="replace").read().strip()}')
            time.sleep(0.02)
        sys.exit(f'{cmd}: no reply with "{expect}" (last: {ack()})')

    deadline = time.time() + 60
    while 'ready' not in ack():
        if proc.poll() is not None:
            sys.exit(f'Mednafen exited: {open(stderr_path, encoding="utf-8", errors="replace").read().strip()}')
        if time.time() > deadline:
            sys.exit('Mednafen was not ready in 60 s')
        time.sleep(0.2)
    if '--state' in sys.argv:
        state = os.path.abspath(sys.argv[sys.argv.index('--state') + 1]).replace('\\', '/')
        send(f'load_state {state}', 'ok load_state')
    if shot:
        send(f'run_to_frame {shot[0]}', 'done run_to_frame', 600)
        if os.path.exists(shot[1]):     # Mednafen leaves a file that is there as it is
            os.remove(shot[1])
        send(f'screenshot {os.path.abspath(shot[1]).replace(chr(92), "/")}', 'screenshot')
        time.sleep(0.5)
        send('frame_advance 1', 'done frame_advance')
        time.sleep(0.5)
        send('quit', 'quit', 10)
    else:
        send('run', '', 5)      # free running, Mednafen writes no reply to it
        send('status', 'paused=false')
        send('show_window', 'ok show_window')   # automation starts it hidden
        print(f'{name}: running, pid {proc.pid}')


if __name__ == '__main__':
    main()
