"""A self-tracing disc (HW_TRACE_AT) on the Saturn: played, its playback recorded, read: a stage table of real frames.
python -I tools/hwtrace.py FOLDER TAG [SECONDS=6]    Leaves build/night/TAG.mkv, TAG.json; prints the table.

No fixed waits: the disc is deployed and booted, then a picture taken each second until the trace's playback page is
up (its blue border), and only one pass of the playback recorded (8 vertical blanks a frame: 6 s covers the 7 frames
the rings hold at a busy level; a 127-frame ring needs about 22).

The Saturn is held under this run's own name (tools/hw.py held) from the deploy to the power-off: a run waits its
turn behind any other, and nothing else gets in between its steps."""
import contextlib
import io
import os
import subprocess
import sys
import time

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import hw  # noqa: E402

folder, tag = sys.argv[1:3]
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 6
os.makedirs('build/night', exist_ok=True)
out = f'build/night/{tag}'
PAGE_WAIT = 240     # seconds from the game's first picture for the playback page to come up


def playback_up(path):
    """The playback page's blue border on both sides of the picture, wherever the capture puts the picture."""
    im = Image.open(path).convert('RGB').resize((192, 108))
    px = im.load()
    rows = 0
    for y in range(20, 90):
        blue = [x for x in range(192) if px[x, y][2] > 180 and px[x, y][0] < 90 and px[x, y][1] > 80]
        if blue and blue[-1] - blue[0] > 100 and (blue[0] + blue[-1]) // 2 not in blue:
            rows += 1
    return rows / 70 > 0.5


def page_shot(path):
    """A picture of the screen, quietly; False if OBS didn't give one this time (the next try may)."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            hw.shot(path)
        return True
    except (OSError, ValueError, KeyError, SystemExit) as e:
        print(f'no picture: {e}', flush=True)
        return False


hw.disc_files(folder)       # a bad folder is refused before waiting for the Saturn
name = hw.run_name('hwtrace', tag)
up = False
with hw.held(name, f'a trace ({tag})'):
    hw.deploy(folder, out + '_boot.png')
    t0 = time.time()
    while time.time() - t0 < PAGE_WAIT:
        hw.lock_needed(name)
        if page_shot(out + '_poll.png') and playback_up(out + '_poll.png'):
            up = True
            break
        time.sleep(1)
    print(f'playback page {"up" if up else "never seen"} at {time.time() - t0:.0f} s', flush=True)
    if up:
        hw.lock_needed(name)
        hw.record(seconds, out + '.mkv')
print('off', flush=True)
if not up:
    sys.exit(1)
r = subprocess.run([sys.executable, '-I', 'tools/trace.py', 'video', out + '.mkv', '--out', out + '.json'], capture_output=True, text=True)
print(r.stdout[-3500:], r.stderr[-800:])
