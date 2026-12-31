"""The PlayStation's videos packed by a plan made before: the same FMV.TRK and INDEX.BIN as tools/fmvpack.py's,
byte for byte, for about a seventh of its work. fmvpack.py encodes every group of 12 frames at every setting to
choose one for each; the disc builder (builder/discbuild.py) is given the choices (saturn/fmv_plan.json) and
encodes each group at its own alone.

    fmvplanned.py build PS1TRACK SATFMV PLAN OUTDIR [--ffmpeg DIR] [--jobs N]
    fmvplanned.py plan FMVPACK_OUTDIR PLAN        PLAN from fmvpack.py's plan.json, after it packed them anew

PLAN holds each video's settings, a digit a group: its place in fmvpack.py's LADDER. No game data.
"""
import argparse
import json
import os
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cinepak  # noqa: E402
import fmvpack  # noqa: E402
import lossless  # noqa: E402
import mdec  # noqa: E402

GOP, FPS, LADDER = fmvpack.GOP, fmvpack.FPS, fmvpack.LADDER
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)      # the builder's window has no console for ffmpeg to share


def ffmpeg(ffdir, args, data=None):
    r = subprocess.run([fmvpack.ff(ffdir), '-v', 'error', '-nostdin' if data is None else '-y'] + args, input=data,
                       stdin=subprocess.DEVNULL if data is None else None, capture_output=True, creationflags=NO_WINDOW)
    if r.returncode:
        raise RuntimeError(f'ffmpeg failed ({r.returncode}): {r.stderr.decode(errors="replace")[-1000:]}')
    return r.stdout


def film_sound(data):
    """A retail Saturn FMV's (.CPK) sound, s16 stereo as lossless.load gives it: Sega FILM, its sound chunks 16-bit
    big-endian, the left channel's half and then the right's."""
    head = struct.unpack_from('>I', data, 4)[0]
    at = data.index(b'STAB', 0, head)
    count = struct.unpack_from('>I', data, at + 12)[0]
    parts = []
    for i in range(count):
        offset, size, info = struct.unpack_from('>III', data, at + 16 + 16 * i)
        if info == 0xFFFFFFFF:
            parts.append(np.frombuffer(data, '>i2', size // 2, head + offset).reshape(2, -1).T)
    a = np.concatenate(parts)
    return a[:len(a) // lossless.CHUNK * lossless.CHUNK]


def picture(job):
    """A video's PS1 picture as fmvpack.smoothed makes it, into a file: its frames."""
    ffdir, stream, name, rgb = job
    ffmpeg(ffdir, ['-y', '-f', 'psxstr', '-i', stream, '-an', '-vf', cinepak.picture_crop(name) + ',atadenoise',
                   '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'rgb24', rgb])
    return os.path.getsize(rgb) // (cinepak.W * fmvpack.lines_of(name) * 3)


def group(job):
    """One group encoded as fmvpack.encode does at its setting: its frames' bytes."""
    ffdir, rgb, name, g, setting = job
    q, strips = (int(x) for x in LADDER[setting][1:].split('s'))
    lines = fmvpack.lines_of(name)
    size = cinepak.W * lines * 3
    with open(rgb, 'rb') as f:
        f.seek(g * GOP * size)
        pictures = f.read(GOP * size)
    data = ffmpeg(ffdir, ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{cinepak.W}x{lines}', '-r', str(FPS), '-i', 'pipe:0',
                          '-c:v', 'cinepak', '-q:v', str(q), '-max_strips', str(strips), '-max_extra_cb_iterations', '4',
                          '-g', str(GOP * 2), '-f', 'rawvideo', 'pipe:1'], pictures)
    frames, p = [], 0
    while p < len(data):        # a Cinepak frame begins with its flags and its length
        n = int.from_bytes(data[p + 1:p + 4], 'big')
        frames.append(data[p:p + n])
        p += n
    if len(frames) != len(pictures) // size or p != len(data):
        raise RuntimeError(f'{name}, group {g}: {len(frames)} frames of {len(pictures) // size}')
    return frames


def sound(cpk, frames):
    """fmvpack.sound_of's chunks for so many frames, without ffmpeg."""
    with open(cpk, 'rb') as f:
        pcm = film_sound(f.read())
    want = -(-frames * fmvpack.RATE // FPS // lossless.CHUNK) * lossless.CHUNK
    full = np.zeros((want, 2), np.int16)
    n = min(want, len(pcm))
    full[:n] = pcm[:n]
    enc = lossless.encode(full, fmvpack.SOUND_RESET)
    out, p = [], 0
    while p < len(enc):
        size = struct.unpack_from('>H', enc, p)[0]
        out.append(enc[p:p + size])
        p += size
    return out


def load_plan(path):
    with open(path) as f:
        return {name: [int(c) for c in text] for name, text in json.load(f).items()}


def build(pool, track, satfmv, plan, work, out, ffdir='', step=lambda: None):
    """FMV.TRK and INDEX.BIN into out, the work's files in work; step() after each group encoded."""
    os.makedirs(work, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    names = sorted(plan)
    jobs = []
    for name, raw in mdec.videos(track).items():
        if name in plan:
            stream = os.path.join(work, name + '.str')
            with open(stream, 'wb') as f:
                f.write(raw)
            jobs.append((ffdir, stream, name, os.path.join(work, name + '.rgb')))
    jobs.sort(key=lambda j: j[2])
    if [j[2] for j in jobs] != names:
        raise RuntimeError(f'the disc has {[j[2] for j in jobs]} of the videos {names}')
    counts = dict(zip(names, pool.map(picture, jobs)))
    for name in names:
        if -(-counts[name] // GOP) != len(plan[name]):
            raise RuntimeError(f'{name}: {counts[name]} frames, and a plan for {len(plan[name])} groups')
    sounds = {name: pool.submit(sound, os.path.join(satfmv, name + '.CPK'), counts[name]) for name in names}
    groups = {}
    for name in names:
        for g, setting in enumerate(plan[name]):
            job = groups[name, g] = pool.submit(group, (ffdir, os.path.join(work, name + '.rgb'), name, g, setting))
            job.add_done_callback(lambda _: step())

    track, index = bytearray(fmvpack.TRACK_LEAD * fmvpack.SECTOR), []
    for name in names:
        frames = [f for g in range(len(plan[name])) for f in groups[name, g].result()]
        chunks = sounds[name].result()
        lines = fmvpack.lines_of(name)
        data = fmvpack.stream_bytes(cinepak.W, lines, frames, chunks)
        first, sectors = len(track) // fmvpack.SECTOR, -(-len(data) // fmvpack.SECTOR)
        track += data + bytes(sectors * fmvpack.SECTOR - len(data))
        index.append(struct.pack('>8sIIIHHII', name.encode(), first, sectors, len(frames), cinepak.W, lines, len(chunks), 0))
    with open(os.path.join(out, 'FMV.TRK'), 'wb') as f:
        f.write(track)
    with open(os.path.join(out, 'INDEX.BIN'), 'wb') as f:
        f.write(struct.pack('>4sHH', b'TRSI', 1, len(index)) + b''.join(index))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    for a in ('track', 'satfmv', 'plan', 'out'):
        b.add_argument(a)
    b.add_argument('--ffmpeg', default=os.environ.get('FFMPEG_DIR', ''))
    b.add_argument('--jobs', type=int, default=6)
    p = sub.add_parser('plan')
    p.add_argument('packed')
    p.add_argument('plan')
    args = ap.parse_args()
    if args.cmd == 'plan':
        with open(os.path.join(args.packed, 'plan.json')) as f:
            made = json.load(f)
        with open(args.plan, 'w', newline='\n') as f:
            json.dump({name: ''.join(str(LADDER.index(s)) for s in v['groups']) for name, v in sorted(made.items())}, f, indent=1)
            f.write('\n')
        return
    with ProcessPoolExecutor(args.jobs) as pool:
        build(pool, args.track, args.satfmv, load_plan(args.plan), os.path.join(args.out, 'work'), args.out, args.ffmpeg)


if __name__ == '__main__':
    main()
