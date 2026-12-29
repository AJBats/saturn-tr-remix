"""One Mednafen run, fingerprinted at steps, to check that another PC plays it the same.

    python -I tools/emucheck.py EXE HOME CUE REFERENCE.json [--write] [--frames 6000]

HOME holds mednafen.cfg and firmware/. Every STEP vertical blanks from power-on: the cycle count and the SHA-256 of both work
RAMs, VDP1's and VDP2's memory, the palette and the picture. The game's own record of its frames' times (gPerfRing,
where the disc is a PERF_SOAK one) is in high work RAM, so it is covered. --write makes the reference; without it the run
is compared with it and the first difference is named. Needs nothing but Python.
"""
import argparse, ctypes, hashlib, json, os, shutil, subprocess, sys, tempfile, time

STEP = 600
AREAS = {'low RAM': (0x00200000, 0x100000), 'high RAM': (0x06000000, 0x100000), 'VDP1 VRAM': (0x05C00000, 0x80000),
         'VDP2 VRAM': (0x05E00000, 0x80000), 'colours': (0x05F00000, 0x1000)}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('exe'), p.add_argument('home'), p.add_argument('cue'), p.add_argument('reference')
    p.add_argument('--write', action='store_true')
    p.add_argument('--frames', type=int, default=6000)
    p.add_argument('--everyday', action='store_true', help='the emulator without draw last, the disc held in memory')
    a = p.parse_args()
    exe, home, cue = (os.path.abspath(v) for v in (a.exe, a.home, a.cue))
    folder = os.path.dirname(cue)
    inputs = {'emulator': sha(exe), 'settings': sha(os.path.join(home, 'mednafen.cfg'))}
    for name in sorted(os.listdir(os.path.join(home, 'firmware'))):
        inputs['firmware ' + name] = sha(os.path.join(home, 'firmware', name))
    for name in sorted(os.listdir(folder)):
        inputs['disc ' + name] = sha(os.path.join(folder, name))
    ipc = tempfile.mkdtemp(prefix='primeref_')
    seed, home = home, os.path.join(ipc, 'home')        # the emulator writes its settings anew as it ends
    shutil.copytree(seed, home, copy_function=shutil.copyfile)
    action, ack = os.path.join(ipc, 'mednafen_action.txt'), os.path.join(ipc, 'mednafen_ack.txt')
    err = open(os.path.join(ipc, 'stderr.txt'), 'w')
    proc = subprocess.Popen([exe, '--sound', '0', '-nothrottle', '1', '-cd.image_memcache', '1' if a.everyday else '0', '--automation', ipc, cue],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err,
                            env=dict(os.environ, MEDNAFEN_HOME=home), creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    # hidden windows are throttled otherwise
    class State(ctypes.Structure):
        _fields_ = [('Version', ctypes.c_ulong), ('ControlMask', ctypes.c_ulong), ('StateMask', ctypes.c_ulong)]
    s = State(1, 5, 0)
    ctypes.windll.kernel32.SetProcessInformation(ctypes.c_void_p(int(proc._handle)), 4, ctypes.byref(s), ctypes.sizeof(s))

    def reply():
        try:
            with open(ack) as f:
                return f.read()
        except OSError:
            return ''

    count = [0]

    def send(cmd, expect, timeout=600):
        before = reply()
        count[0] += 1
        with open(action + '.tmp', 'w', newline='\n') as f:
            f.write(f'# {count[0]}{"." * (count[0] % 16)}\n{cmd}\n')
        for _ in range(100):
            try:
                os.replace(action + '.tmp', action)
                break
            except PermissionError:
                time.sleep(0.02)
        end = time.time() + timeout
        while time.time() < end:
            r = reply()
            if r and r != before and expect in r:
                return r
            if proc.poll() is not None:
                sys.exit(f'{cmd}: the emulator ended with code {proc.returncode}, see {ipc}')
            time.sleep(0.005)
        proc.kill()
        sys.exit(f'{cmd}: no answer (last: {reply()})')

    end = time.time() + 90
    while 'ready' not in reply():
        if proc.poll() is not None or time.time() > end:
            code = proc.poll()
            proc.kill()
            with open(err.name, encoding='utf-8', errors='replace') as f:
                sys.exit(f'the emulator did not start (exit code {code}, folder {ipc}): {f.read().strip()}')
        time.sleep(0.1)
    steps, start = [], time.time()
    try:
        if not a.everyday:
            send('draw last 1', 'ok draw', 10)
        send('deterministic', 'deterministic', 10)
        for frame in range(STEP, a.frames + 1, STEP):
            send(f'frame_advance {STEP}', 'done frame_advance')
            row = {'vertical blank': frame,
                   'cycles': int(send('dump_cycle', 'ok dump_cycle').split('value=')[1].split()[0])}
            for name, (at, size) in AREAS.items():
                h = hashlib.sha256()
                for part in range(at, at + size, 0x10000):
                    n, out = min(0x10000, at + size - part), os.path.join(ipc, 'part.bin')
                    if os.path.exists(out):
                        os.remove(out)
                    send(f'dump_mem_bin {part:x} {n:x} {out.replace(os.sep, "/")}', 'dump_mem_bin', 30)
                    for _ in range(1000):
                        if os.path.exists(out) and os.path.getsize(out) == n:
                            break
                        time.sleep(0.005)
                    with open(out, 'rb') as f:
                        h.update(f.read())
                row[name] = h.hexdigest()
            shot = os.path.join(ipc, f'{frame:06}.png')
            send(f'screenshot {shot.replace(os.sep, "/")}', 'screenshot', 30)
            size = -1
            while not os.path.exists(shot) or os.path.getsize(shot) != size or not size:
                size = os.path.getsize(shot) if os.path.exists(shot) else -1
                time.sleep(0.05)
            row['picture'] = sha(shot)
            steps.append(row)
            print(frame, row['cycles'], row['high RAM'][:12], row['picture'][:12], flush=True)
    finally:
        if proc.poll() is None:
            try:
                send('quit', 'quit', 5)
                proc.wait(timeout=15)
            except (SystemExit, subprocess.TimeoutExpired):
                proc.kill()
    print(f'{len(steps) * STEP} vertical blanks in {time.time() - start:.1f} s; pictures in {ipc}')
    made = {'inputs': inputs, 'step': STEP, 'steps': steps}
    if a.write:
        with open(a.reference, 'w', newline='\n') as f:
            json.dump(made, f, indent=1)
        return
    with open(os.path.splitext(a.reference)[0] + '_got.json', 'w', newline='\n') as f:
        json.dump(made, f, indent=1)
    with open(a.reference) as f:
        want = json.load(f)
    wrong = [f'input {k}' for k in sorted(set(inputs) | set(want['inputs'])) if inputs.get(k) != want['inputs'].get(k)]
    for got, ref in zip(steps, want['steps']):
        wrong += [f'vertical blank {ref["vertical blank"]}: {k}' for k in ref if got[k] != ref[k]]
    if len(steps) != len(want['steps']):
        wrong.append(f'{len(steps)} steps, the reference has {len(want["steps"])}')
    print('SAME in everything' if not wrong else 'DIFFERENT: ' + '; '.join(wrong[:8]))
    sys.exit(1 if wrong else 0)


main()
