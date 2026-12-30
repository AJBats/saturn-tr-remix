"""The Saturn on the desk, driven from here. There's one, and any number of sessions wanting it; it's
for final checks and numbers nothing else can give, Mednafen is for everything else. Whatever changes
it (power on|off|cycle, card pc|saturn, deploy, boot, record) takes --as NAME, your session's name, and
needs the lock held under that name, unless test does it all for you:

    hw.py test FOLDER --as NAME --why "what for" [--settle S] [--shots N] [--every S] [--out PREFIX] [--wait MIN]
        a whole run with nobody at the machine: waits in line up to --wait minutes for the lock (default 0:
        says who has it and stops), takes it, deploys, lets the game run --settle seconds after its first
        picture (the disc must get itself there: no pad), saves --shots pictures --every seconds apart
        (build/hw_test_1.png ...), switches it off and lets the lock go
    hw.py lock, or hw.py lock status
        who holds the Saturn, what for, and who waits in line; takes nothing
    hw.py lock NAME --why "what for" [--minutes N] [--wait MIN] [--left-on]
        takes it for N minutes (default 15; each command under it starts the time again, so a session
        that dies only blocks the others that long); held by another, or others in line, says so and exits
        with 1 once --wait is over. Every project waits in the one line, first come, first served. Hold it for
        one run, not a batch: line up again for the next, and others get their turn in between. A Saturn that is
        on with nobody holding it may be somebody's game, and is nobody's to take till it's off; --left-on takes
        it, for when whoever played has said they're done
    hw.py unlock NAME
        lets it go; only the holder can
    hw.py power
        whether the Saturn's smart plug is on, and what it draws
    hw.py power off
        cuts the power; returns once the plug reads nothing drawn and the
        Saturn's power supply has drained
    hw.py power on
        restores it, and checks the Saturn starts drawing (it only does with
        its own power button pressed in)
    hw.py power cycle
        off, then on
    hw.py shot [--out PNG]
        saves what the capture card shows right now (build/hw_shot.png); needs no lock
    hw.py record SECONDS [--out MKV]
        records that long as OBS is set up to, moved from OBS's folder to
        build/hw_record.mkv; refuses if OBS is already recording
    hw.py card
        which side the SD mux holds the card on: pc or saturn
    hw.py card pc|saturn
        moves the card there and checks Windows saw it arrive or leave; refuses
        while the Saturn draws power, since it may be using the card. Windows
        writes out all it holds for the card before the card leaves the PC
    hw.py deploy [FOLDER] [--out PNG]
        puts a built disc (build/disc) on the card as the game it starts by
        itself, and starts it: cuts the power, moves the card to the PC, copies
        the tracks that differ in size or time and the cue as autoboot.cue,
        compares every file with what's on the card, redoing any that differ,
        moves the card back, powers on and saves the screen 30 s later. If the
        files won't come out right, the Saturn stays off and the card on the PC.
        Refuses without a whole backup of the card's own disc (satqueue.py backup)
        Now and then the Satiator misses at power-on and the Saturn sits in its
        CD player with no disc: that's seen on the screen, and power cycled
    hw.py boot [--out PNG]
        the same from power-on, for the disc already on the card

Exits with 1 if the plug doesn't answer or the reading isn't what it should
be. The plug is a Shelly Plug US Gen4 on the home network. Windows finds its
name (mDNS) only most of the time, so its address is kept beside the lock
(tomb_hw_plug.json in %LOCALAPPDATA%) and checked by the plug's own id, which
~/.saturn-rig.json gives (tools/homerig.py: never in the repository); when
neither that address nor the name answers, the home network is searched for it,
and a call that fails is tried again before giving up.
OBS holds the capture card, so pictures come through its WebSocket server
(Tools > WebSocket Server Settings, on), with the password from OBS's config.
The SD mux is an SDWire, driven through Windows' own FTDI driver; the chip's
CBUS0 pin was set to general I/O once, which holds until someone changes it.
Its card reader reports a write fault every 100 MB or so, which Windows
retries, so what's written through it has to be read back.
"""

import argparse
import base64
import contextlib
import ctypes
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import homerig  # noqa: E402
import maintree  # noqa: E402

PLUG_CACHE = os.path.expandvars(r'%LOCALAPPDATA%\tomb_hw_plug.json')   # its last address, for every project
PLUG_TRIES = 4      # calls before giving up; from the third on, the plug is looked for again

OFF_WATTS = 1.0     # less than this is nothing drawn
ON_WATTS = 2.0      # more than this is the Saturn running
READING_S = 5       # how long the plug's reading gets to reach either
DRAIN_S = 5         # the power supply's capacitors, after the reading falls

OBS_CONFIG = os.path.expandvars(r'%APPDATA%\obs-studio\plugin_config\obs-websocket\config.json')
OBS_CAPTURE_KIND = 'dshow_input'    # OBS's Video Capture Device
RELEASE_S = 30      # how long a stopped recording's file gets to be let go

MUX_SERIAL = b'DP04I386'        # the SD mux's FTDI chip
CARD_READER = '000000264001'    # the serial Windows shows for the mux's card reader
FT_OPEN_BY_SERIAL = 1
FT_CBUS_BITBANG = 0x20
CARD_MOVE_S = 15    # how long Windows gets to see the card arrive or leave

GENERIC_READ_WRITE = 0xC0000000
FILE_SHARE_READ_WRITE = 3
OPEN_EXISTING = 3
FSCTL_LOCK_VOLUME = 0x00090018
FSCTL_DISMOUNT_VOLUME = 0x00090020

# who holds the Saturn and who waits: beside the settings file, where every program sees the same one. Beside it lies a
# .gate, held for the moment of reading and writing
LOCK_FILE = os.path.join(os.path.dirname(homerig.FILE), '.saturn-rig-lock.json')
OLD_LOCK = 'tomb_hw_saturn.json'    # its name where older copies of this file keep it (old_places)
LOCK_MINUTES = 15
TURN_MINUTES = 12 * 60      # how long a run with nobody at the machine waits for its turn
LINE_LOOK_S = 2             # how often one in line looks whether it's its turn
LINE_GONE_S = 30            # one in line that hasn't looked for this long has died, and holds up nobody
PLUG_LOOK_S = 15            # how often the plug is asked whether a Saturn left on is off by now
GIVEN_NAME = 'TOMB_HW_NAME'     # in the environment: the name satqueue.py holds the Saturn under for the run it starts
SATURN_WRITES_S = 20    # after power-on, how long the Satiator's menu may be writing to the card
BOOT_S = 30             # from power-on to the game's first picture
BOOT_TRIES = 6          # the Satiator missing at power-on, how many times before giving up
CD_PLAYER_BAR = (600, 20, 1320, 130)    # on the capture: the BIOS CD player's track and time, in cyan
CD_PLAYER_SHARE = 0.3   # that much of it cyan: 0.73 to 0.75 on the player, 0.03 at most on 1,041 other pictures
COPY_CHUNK = 1 << 20
COPY_TRIES = 3
BACKUPS = os.path.join(maintree.MAIN, 'build')     # for every worktree


def fail(message):
    print(f'hw.py: {message}', file=sys.stderr)
    sys.exit(1)


def patiently(step):
    """What step() returns, tried for a while: a virus scanner may have the lock's file open for a moment."""
    deadline = time.monotonic() + 5
    while True:
        try:
            return step()
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)


def old_places():
    """Where copies of this file from before the record moved keep theirs: %LOCALAPPDATA%. Windows gives some apps, and all
    they start, a private copy of a file there: a program sees its own app's, or the real one. Each is looked for by
    every way there is, the real one through the PC's own share too, which leads past a private copy."""
    local = os.path.expandvars('%LOCALAPPDATA%')
    drive, rest = os.path.splitdrive(local)
    folders = [local]
    if len(drive) == 2:
        folders.append(f'\\\\localhost\\{drive[0]}${rest}')
    paths = [os.path.join(folder, OLD_LOCK) for folder in folders]
    return paths + glob.glob(os.path.join(glob.escape(local), 'Packages', '*', 'LocalCache', 'Local', OLD_LOCK))


def gate_shut(gate):
    """Holds the gate's file for this program alone."""
    import msvcrt

    deadline = time.monotonic() + 10
    while True:
        try:
            gate.seek(0)
            return msvcrt.locking(gate.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            if time.monotonic() > deadline:
                fail('another hw.py has held the lock file for 10 s')
            time.sleep(0.05)


def gate_open(gate):
    import msvcrt

    gate.seek(0)
    msvcrt.locking(gate.fileno(), msvcrt.LK_UNLCK, 1)


out_of_reach = set()    # old places that can't be opened: said once


def lock_places(gates):
    """The record's file and the old ones, each once whatever its names, their gates held till gates ends. This file
    always takes them in this order, the new one first; older copies take only their own."""
    places, seen = [], set()
    for path in [LOCK_FILE] + [p for p in old_places() if p not in out_of_reach]:
        try:
            gate = gates.enter_context(patiently(lambda: open(path + '.gate', 'a+')))
        except OSError as e:
            if path == LOCK_FILE:
                raise
            out_of_reach.add(path)
            print(f"hw.py: can't look for an older copy's hold on the Saturn in {path}: {e}", file=sys.stderr)
            continue
        which = os.fstat(gate.fileno())
        if (which.st_dev, which.st_ino) not in seen:
            seen.add((which.st_dev, which.st_ino))
            gate_shut(gate)
            gates.callback(gate_open, gate)
            places.append(path)
    return places


def read_record(path):
    try:
        with open(path, encoding='utf-8') as f:
            record = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    return record if isinstance(record, dict) else {}


def write_record(path, record):
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(record, f)
    os.replace(path + '.tmp', path)


def hold_in(record):
    return {k: v for k, v in record.items() if k != 'line'}


def one_record(records):
    """What the records (this file's own first, then the old places') say together: the hold that is on, if any is,
    else the last one; and everyone in line."""
    def same(a, b):
        return (a.get('who'), a.get('since')) == (b.get('who'), b.get('since'))

    # let go in one place is let go: an older copy lets go only in its own
    live = [r for r in records if holder_of(r) and not any(same(r, q) and not q.get('until') for q in records)]
    if live:
        first = records[0] if records[0] in live else max(live, key=lambda r: r['until'])
        hold = max((r for r in live if r['who'] == first['who']), key=lambda r: r['until'])
    else:
        hold = max(records, key=lambda r: (r.get('since', 0), not r.get('until')))
    line = {}
    for w in (w for r in records for w in r.get('line', [])):
        if w['id'] not in line or w['seen'] > line[w['id']]['seen']:
            line[w['id']] = w
    return dict(hold_in(hold), line=list(line.values()))


@contextlib.contextmanager
def lock_state():
    """The lock's record, to read and change; what the block changed is written as it ends, in the old places too, so
    that an older copy sees a hold taken here. A hold that somebody else has in an old place is left as it is."""
    if 'WindowsApps' in sys.base_prefix:
        fail("run it with the PC's own Python, not the Microsoft Store's: that one sees files of its own in place of the PC's")

    with contextlib.ExitStack() as gates:
        places = lock_places(gates)
        records = [patiently(lambda: read_record(path)) for path in places]
        state = one_record(records)
        before = json.loads(json.dumps(state))
        yield state
        for path, record in zip(places, records):
            changed = dict(record)
            if hold_in(state) != hold_in(before) and (holder_of(record) or state.get('who')) in (before.get('who'), state.get('who')):
                changed = dict(hold_in(state), line=record.get('line', []))
            if state['line'] != before['line']:
                changed['line'] = state['line']
            if changed != record:
                patiently(lambda: write_record(path, changed))


def holder_of(state):
    """Who holds the lock, or None: a hold past its time is no hold."""
    return state.get('who') if state.get('until', 0) > time.time() else None


def held_text(state):
    left = (state['until'] - time.time()) / 60
    return (f"{state['who']} holds the Saturn: {state.get('why') or 'no reason given'}; it lets go when it's done, or if "
            f'it has died, in {left:.0f} min')


def place(waiter):
    """Two that come at the same instant still have one order: without it each would wait for the other."""
    return waiter['since'], waiter['id']


def line_of(state):
    """Those waiting for the Saturn, the next one first. Kept in the lock's record, which older copies of this file in
    other projects write back whole: they don't stand in line, but don't break it either."""
    return sorted((w for w in state.get('line', []) if abs(time.time() - w['seen']) < LINE_GONE_S), key=place)


def state_text(state):
    text = held_text(state) if holder_of(state) else 'the Saturn is free'
    line = line_of(state)
    return text + (f'; in line: {", ".join(w["who"] for w in line)}' if line else '')


def unattended():
    """Why a Saturn that nobody holds is left alone all the same, or ''."""
    try:
        watts = status()['apower']
    except SystemExit:
        return "its plug doesn't answer, so there's no telling whether it's on"
    return f'it is on ({watts} W) and somebody may be playing' if watts >= OFF_WATTS else ''


def died_on_it(state):
    """Whether the last hold was a run's that never let go: what it left on is nobody's game. Bound to the name, since
    older copies of this file change the other fields and leave this one."""
    return state.get('until', 0) > 0 and holder_of(state) is None and state.get('run') == state.get('who')


def lock_take(name, why, minutes, wait, person=False, left_on=False, run=False, give_up=None):
    """Takes the lock, waiting in line up to wait minutes for it; False if it can't, or once give_up() says so. Under the
    name that holds it already, starts its time again. A Saturn that is on though nobody holds it may be somebody's game:
    it's waited for as if it were held, till it's off. person: somebody about to play, who goes ahead of the line, and
    whose Saturn may be on. left_on: whoever left it on is known to be done. run: a run with nobody at the machine;
    should it die, the next to take the Saturn switches it off."""
    deadline = time.monotonic() + wait * 60
    me = dict(id=f'{os.getpid()} {time.time_ns()}', who=name, why=why, since=0 if person else time.time())
    told = None
    waited = False
    try:
        while True:
            over = time.monotonic() >= deadline or bool(give_up and give_up())
            blocked, checked = '', person or left_on
            while True:
                with lock_state() as state:
                    who = holder_of(state)
                    others = [w for w in line_of(state) if w['id'] != me['id']]
                    ahead = [w['who'] for w in others if place(w) < place(me)]
                    # a hold under this name found on arriving is ours, to start again; one that began meanwhile is another's
                    ours = who == name and not waited
                    free = who is None and not ahead
                    dead = died_on_it(state) and blocked.startswith('it is on')
                    if ours or (free and checked and not (blocked and not dead)):
                        state.update(who=name, why=why or state.get('why', ''), minutes=minutes, since=time.time(),
                                     until=time.time() + minutes * 60, line=others)
                        if run:
                            state['run'] = name
                        waited = False
                        break
                    if not over:
                        seen = [w['seen'] for w in state.get('line', []) if w['id'] == me['id']]
                        if not seen or time.time() - seen[0] > LINE_GONE_S / 3:
                            seen = [time.time()]
                        state['line'] = others + [dict(me, seen=seen[0])]
                        waited = True
                    text = state_text(dict(state, line=others))
                if checked or not free:
                    ours = None
                    break
                blocked, checked = unattended(), True       # asked of the plug with the lock's file free for others
            if ours is not None:
                if blocked and not ours:
                    print(f'the run that died left the Saturn on ({state.get("run")}): switching it off', flush=True)
                    try:
                        power_off()
                    except BaseException:
                        lock_release(name)
                        raise
                return True
            if free and blocked:
                text = (f'nobody holds the Saturn, but {blocked}: left alone till it\'s off. If nobody is: '
                        'hw.py lock NAME --why "..." --left-on, then power off')
            if over:
                print(text, file=sys.stderr)
                return False
            if (who, ahead, blocked) != told:
                print(f'{text}; waiting, {len(ahead)} ahead in line', flush=True)
                told = who, ahead, blocked
            time.sleep(PLUG_LOOK_S if free and blocked else LINE_LOOK_S)
    finally:
        if waited:
            with lock_state() as state:
                state['line'] = [w for w in line_of(state) if w['id'] != me['id']]


def lock_hand_over(name, to, why, minutes):
    """The hold passes from name to another, in one step that nobody in line can get between: to a person about to play
    what a run has started, say. held() then leaves the Saturn on."""
    with lock_state() as state:
        if holder_of(state) != name:
            fail(f'{name} has no hold to hand over: {state_text(state)}')
        state.update(who=to, why=why, minutes=minutes, since=time.time(), until=time.time() + minutes * 60, handed=[name, to])


def lock_release(name):
    with lock_state() as state:
        who = holder_of(state)
        if who is None:
            print('the Saturn is free')
        elif who != name:
            fail(f'{held_text(state)}: only the holder can let it go')
        else:
            state['until'] = 0
            print('let go')


def lock_needed(name):
    """Stops unless name holds the lock; starts its time again if it does."""
    with lock_state() as state:
        who = holder_of(state)
        if who is None:
            fail('the Saturn has to be held first: hw.py lock NAME --why "what for"')
        if who != name:
            fail(held_text(state))
        state['until'] = time.time() + state.get('minutes', LOCK_MINUTES) * 60


def run_name(tool, tag):
    """A run's own name to hold the Saturn under: two runs never share one, so the lock keeps them apart. A run that
    satqueue.py starts goes on under the hold satqueue.py stood in line for."""
    return os.environ.get(GIVEN_NAME) or f'{tool} {tag} pid {os.getpid()}'


@contextlib.contextmanager
def held(name, why, wait=TURN_MINUTES):
    """The Saturn held under name from the block's start to its end, then switched off and let go however the
    block ends (a 30 year old machine is never left on). One hold for the whole run, so no other run gets in
    between its steps. A step that waits calls lock_needed(name) as it goes, which keeps the hold from lapsing."""
    if not lock_take(name, why, LOCK_MINUTES, wait, run=True):
        fail(f'no turn on the Saturn in {wait:.0f} min')
    try:
        yield
    finally:
        with lock_state() as state:
            who = holder_of(state)
        if who == name:
            try:
                power_off()
            finally:
                lock_release(name)
        elif who and state.get('handed') == [name, who]:
            print(f'handed over, and left on: {held_text(state)}')
        else:
            print(f'hw.py: the hold under {name} lapsed: the Saturn is left as it is', file=sys.stderr)


def plug_id():
    """What the plug says it is (Shelly.GetDeviceInfo); its name on the network is this with .local."""
    return homerig.setting('plug_id')


def plug_get(host, method, query='', timeout=5):
    with urllib.request.urlopen(f'http://{host}/rpc/{method}?{query}', timeout=timeout) as r:
        return json.load(r)


def plug_is_ours(host, timeout=5):
    ours = plug_id()
    try:
        return plug_get(host, 'Shelly.GetDeviceInfo', timeout=timeout).get('id') == ours
    except (urllib.error.URLError, OSError, ValueError):
        return False


def plug_remembered():
    try:
        with open(PLUG_CACHE) as f:
            return json.load(f).get('ip')
    except (OSError, ValueError):
        return None


def plug_remember(ip):
    try:
        with open(PLUG_CACHE + '.tmp', 'w') as f:
            json.dump({'ip': ip, 'id': plug_id(), 'seen': time.time()}, f)
        os.replace(PLUG_CACHE + '.tmp', PLUG_CACHE)
    except OSError:
        pass


def plug_by_name():
    try:
        return socket.getaddrinfo(plug_id() + '.local', 80, socket.AF_INET)[0][4][0]
    except OSError:
        return None


def plug_search():
    """The plug's address on this PC's own network (its /24), asked of every address at once; None if none says it."""
    from concurrent.futures import ThreadPoolExecutor
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1', 9))         # (no packet: only picks the interface the home network is on)
            mine = s.getsockname()[0]
    except OSError:
        return None
    net = mine.rsplit('.', 1)[0]
    hosts = [f'{net}.{k}' for k in range(1, 255) if f'{net}.{k}' != mine]
    with ThreadPoolExecutor(64) as pool:
        for host, ours in zip(hosts, pool.map(lambda h: plug_is_ours(h, timeout=1), hosts)):
            if ours:
                return host
    return None


plug_known = None   # the address this run checked: the plug's own id answered there


def plug_address(look_again):
    """Where the plug is: the address this run checked, else the remembered one, else the one its name gives, each
    checked by the plug's id, else the network searched (look_again: start from the name and the search)."""
    global plug_known
    if plug_known and not look_again:
        return plug_known
    tried = set()
    for find in ((plug_by_name, plug_search) if look_again else (plug_remembered, plug_by_name, plug_search)):
        ip = find()
        if ip and ip not in tried:
            tried.add(ip)
            if find is plug_search or plug_is_ours(ip):
                if ip != plug_remembered():
                    plug_remember(ip)
                plug_known = ip
                return ip
    return None


def plug(method, **params):
    global plug_known
    query = urllib.parse.urlencode(params)
    errors = []
    for attempt in range(PLUG_TRIES):
        host = plug_address(look_again=attempt >= 2)
        if host is None:
            errors.append('not found (by name or on the network)')
        else:
            try:
                return plug_get(host, method, query)
            except (urllib.error.URLError, OSError, ValueError) as e:
                errors.append(f'{host}: {e}')
                plug_known = None
        time.sleep(1 + attempt)
    fail(f'the plug {plug_id()} did not answer, {PLUG_TRIES} tries: ' + '; '.join(errors))


def status():
    return plug('Switch.GetStatus', id=0)


def wait_for_watts(reached):
    """The plug's reading once reached(watts) holds, None if it doesn't in time."""
    deadline = time.monotonic() + READING_S
    while True:
        watts = status()['apower']
        if reached(watts):
            return watts
        if time.monotonic() > deadline:
            return None
        time.sleep(0.25)


def power_off():
    plug('Switch.Set', id=0, on='false')
    watts = wait_for_watts(lambda w: w < OFF_WATTS)
    if watts is None:
        fail(f"switched off, but it still draws {status()['apower']} W")
    time.sleep(DRAIN_S)
    print(f'off: {watts} W, drained')


def power_on():
    plug('Switch.Set', id=0, on='true')
    watts = wait_for_watts(lambda w: w > ON_WATTS)
    if watts is None:
        fail("switched on, but nothing draws power: is the Saturn's button pressed in?")
    print(f'on: {watts} W')


def power(action):
    if action == 'off':
        power_off()
    elif action == 'on':
        power_on()
    elif action == 'cycle':
        power_off()
        power_on()
    else:
        s = status()
        print(f"{'on' if s['output'] else 'off'}: {s['apower']} W")


def b64_sha256(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


class Obs:
    """A connection to OBS's WebSocket server (protocol 5, JSON)."""

    def __init__(self):
        with open(OBS_CONFIG, encoding='utf-8') as f:
            config = json.load(f)
        try:
            self.sock = socket.create_connection(('127.0.0.1', config['server_port']), timeout=10)
        except OSError as e:
            fail(f'OBS does not answer (is it running, with its WebSocket server on?): {e}')
        self.file = self.sock.makefile('rb')
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            'GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
            f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n'
            'Sec-WebSocket-Protocol: obswebsocket.json\r\n\r\n').encode())
        status = self.file.readline()
        if b' 101 ' not in status:
            fail(f'OBS refused the WebSocket: {status!r}')
        while self.file.readline().strip():
            pass

        identify = {'rpcVersion': 1, 'eventSubscriptions': 0}
        auth = self.receive()['d'].get('authentication')
        if auth:
            secret = b64_sha256(config['server_password'] + auth['salt'])
            identify['authentication'] = b64_sha256(secret + auth['challenge'])
        self.send(1, identify)
        self.receive()

    def frame(self, opcode, payload):
        mask = os.urandom(4)
        n = len(payload)
        length = bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack('>H', n)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
        self.sock.sendall(bytes([0x80 | opcode]) + length + mask + masked)

    def send(self, op, data):
        self.frame(1, json.dumps({'op': op, 'd': data}).encode())

    def receive(self):
        message = b''
        while True:
            head = self.file.read(2)
            if len(head) < 2:
                fail('OBS closed the connection')
            size = head[1] & 0x7F
            if size == 126:
                size = struct.unpack('>H', self.file.read(2))[0]
            elif size == 127:
                size = struct.unpack('>Q', self.file.read(8))[0]
            payload = self.file.read(size)
            opcode = head[0] & 0x0F
            if opcode == 8:
                fail(f'OBS closed the connection: {payload[:2].hex()} {payload[2:].decode(errors="replace")}')
            if opcode == 9:
                self.frame(10, payload)
            elif opcode <= 2:
                message += payload
                if head[0] & 0x80:
                    return json.loads(message)

    def request(self, kind, **data):
        self.send(6, {'requestType': kind, 'requestId': kind, 'requestData': data})
        reply = self.receive()['d']
        if not reply['requestStatus']['result']:
            fail(f"OBS refused {kind}: {reply['requestStatus']}")
        return reply.get('responseData', {})


def shot(out):
    obs = Obs()
    inputs = obs.request('GetInputList', inputKind=OBS_CAPTURE_KIND)['inputs']
    if len(inputs) != 1:
        fail(f'expected one capture source in OBS, found {[i["inputName"] for i in inputs]}')
    image = obs.request('GetSourceScreenshot', sourceName=inputs[0]['inputName'], imageFormat='png')['imageData']
    with open(out, 'wb') as f:
        f.write(base64.b64decode(image.split(',', 1)[1]))
    print(out)


def record(seconds, out):
    obs = Obs()
    if obs.request('GetRecordStatus')['outputActive']:
        fail('OBS is already recording')
    obs.request('StartRecord')
    try:
        time.sleep(seconds)
    finally:
        # a new connection: a long wait doesn't answer the server's pings
        path = Obs().request('StopRecord')['outputPath']

    # OBS holds the file for a moment after it reports stopping
    deadline = time.monotonic() + RELEASE_S
    while True:
        try:
            os.replace(path, out)
            break
        except PermissionError:
            if time.monotonic() > deadline:
                fail(f'OBS still holds {path}')
            time.sleep(0.25)
    print(out)


def mux_pin(high):
    """Drives the mux's control pin: high puts the card on the PC, low on the Saturn."""
    ftd2xx = ctypes.WinDLL('ftd2xx.dll')
    handle = ctypes.c_void_p()
    if ftd2xx.FT_OpenEx(MUX_SERIAL, FT_OPEN_BY_SERIAL, ctypes.byref(handle)):
        fail('the SD mux is not on USB')
    try:
        if ftd2xx.FT_SetBitMode(handle, 0xF0 | high, FT_CBUS_BITBANG):
            fail('the SD mux refused the switch')
    finally:
        ftd2xx.FT_Close(handle)


def powershell(script):
    return subprocess.run(['powershell', '-NoProfile', '-Command', script],
                          capture_output=True, text=True).stdout.strip()


def card_side():
    """Where Windows sees the card: 'pc', 'saturn' (its reader is empty, as with an empty
    socket too), or None with the mux off USB."""
    return powershell(f"$d = Get-Disk | Where-Object SerialNumber -eq '{CARD_READER}';"
                      "if ($d) { if ($d.Size) { 'pc' } else { 'saturn' } }") or None


def card_letter():
    """The card's drive letter, empty while Windows hasn't mounted it."""
    return powershell(f"$d = Get-Disk | Where-Object SerialNumber -eq '{CARD_READER}';"
                      "if ($d.Size) { (Get-Partition -DiskNumber $d.Number -ErrorAction SilentlyContinue"
                      " | Where-Object DriveLetter).DriveLetter }")


def card_root():
    """The card's root folder, once Windows has mounted it."""
    deadline = time.monotonic() + CARD_MOVE_S
    while True:
        letter = card_letter()
        if letter and os.path.exists(f'{letter}:\\'):
            return f'{letter}:\\'
        if time.monotonic() > deadline:
            fail('Windows never mounted the card')
        time.sleep(0.25)


@contextlib.contextmanager
def card_released(letter):
    """Windows writes out all it holds for the card and forgets it, so anything read after
    this comes from the card itself; it can't mount the card again until the block ends."""
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                     ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel32.FlushFileBuffers.argtypes = [ctypes.c_void_p]
    kernel32.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                         ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32),
                                         ctypes.c_void_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]

    def control(code):
        returned = ctypes.c_uint32()
        return kernel32.DeviceIoControl(volume, code, None, 0, None, 0, ctypes.byref(returned), None)

    volume = kernel32.CreateFileW(f'\\\\.\\{letter}:', GENERIC_READ_WRITE, FILE_SHARE_READ_WRITE, None,
                                  OPEN_EXISTING, 0, None)
    if volume == ctypes.c_void_p(-1).value:
        fail(f'Windows would not open the card at {letter}: (error {ctypes.get_last_error()})')
    try:
        if not kernel32.FlushFileBuffers(volume):
            fail(f'Windows could not write out what it holds for the card (error {ctypes.get_last_error()})')
        # the lock refuses while something has a file open, which the flush has already made safe
        control(FSCTL_LOCK_VOLUME)
        if not control(FSCTL_DISMOUNT_VOLUME):
            fail(f'Windows would not let go of the card (error {ctypes.get_last_error()})')
        yield
    finally:
        kernel32.CloseHandle(volume)


def card(side):
    if side is None:
        # the pin reads low until first driven, with the card on the PC, so ask Windows
        where = card_side()
        if where is None:
            fail('the SD mux is not on USB')
        print(where)
        return
    watts = status()['apower']
    if watts >= OFF_WATTS:
        fail(f'the Saturn draws {watts} W: power it off first')
    letter = card_letter() if side == 'saturn' else ''
    if letter:
        with card_released(letter):
            mux_pin(0)
    else:
        mux_pin(int(side == 'pc'))
    deadline = time.monotonic() + CARD_MOVE_S
    while card_side() != side:
        if time.monotonic() > deadline:
            fail(f'the mux switched, but Windows {"never saw the card" if side == "pc" else "still has the card"}')
        time.sleep(0.25)
    print(side)


def unchanged(source, target):
    """Whether the card's file looks the same as the source's, by size and time."""
    try:
        a, b = os.stat(source), os.stat(target)
    except OSError:
        return False
    return a.st_size == b.st_size and abs(a.st_mtime - b.st_mtime) < 2


def copy_to_card(source, target):
    """A file of the same size goes over the old one's own space, which leaves the card's
    directory and allocation tables unwritten. A failure is left for the compare to find."""
    try:
        keep_space = os.path.exists(target) and os.path.getsize(target) == os.path.getsize(source)
        with open(source, 'rb') as a, open(target, 'r+b' if keep_space else 'wb') as b:
            shutil.copyfileobj(a, b, COPY_CHUNK)
            b.flush()
            os.fsync(b.fileno())
        stat = os.stat(source)
        os.utime(target, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    except OSError as e:
        print(f'{target}: {e}')


def same_bytes(source, target):
    try:
        with open(source, 'rb') as a, open(target, 'rb') as b:
            while True:
                chunk = a.read(COPY_CHUNK)
                if chunk != b.read(COPY_CHUNK):
                    return False
                if not chunk:
                    return True
    except OSError:
        return False


def disc_files(folder):
    """What goes on the card, as {name on the card: source}."""
    cues = glob.glob(os.path.join(glob.escape(folder), '*.cue'))
    if len(cues) != 1:
        fail(f'{folder} should hold one cue, and holds {len(cues)}')
    with open(cues[0]) as f:
        tracks = re.findall(r'FILE "([^"]+)"', f.read())
    files = {'autoboot.cue': cues[0], **{t: os.path.join(folder, t) for t in tracks}}
    missing = [t for t in tracks if not os.path.exists(files[t])]
    if not tracks or missing:
        fail(f'{cues[0]} names {len(tracks)} tracks; not in the folder: {missing}')
    return files


def checksum(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while chunk := f.read(COPY_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def backup_wrong(folder):
    """Why a folder is no backup to write over the card with, or ''."""
    try:
        with open(os.path.join(folder, 'KEEP'), encoding='utf-8') as f:
            sums = json.load(f)
        if 'autoboot.cue' not in sums or len(sums) < 2:
            return 'its KEEP lists no disc'
        changed = [n for n, want in sums.items() if checksum(os.path.join(folder, n)) != want]
    except (OSError, ValueError, AttributeError, TypeError) as e:
        return f'{e}'
    return f'changed since it was made: {" ".join(changed)}' if changed else ''


def card_backup():
    """The newest backup of the card's own disc, a folder that satqueue.py backup made; None without one."""
    marks = glob.glob(os.path.join(glob.escape(BACKUPS), 'card_*', 'KEEP'))
    return os.path.dirname(max(marks, key=os.path.getmtime)) if marks else None


def backup_needed():
    """Stops unless a whole backup of the card's own disc exists: a deploy writes over that disc."""
    folder = card_backup()
    wrong = backup_wrong(folder) if folder else f'there is none at {BACKUPS}'
    if wrong:
        fail(f"nothing written to the card: no whole backup of the disc on it ({wrong}); "
             'satqueue.py backup FOLDER makes one, a folder card_NAME there')


def deploy(folder, out):
    files = disc_files(folder)
    backup_needed()
    if card_side() is None:
        fail('the SD mux is not on USB')

    s = status()
    if s['apower'] >= OFF_WATTS and not s['aenergy']['by_minute'][1]:
        print('on for under two minutes: leaving the Satiator time to finish writing')
        time.sleep(SATURN_WRITES_S)
    power_off()
    card('pc')
    root = card_root()
    if not os.path.exists(root + 'menu.bin'):
        fail(f'{root} has no menu.bin at its root, so it is not the card to write to')

    copying = [name for name, source in files.items() if not unchanged(source, root + name)]
    for _ in range(COPY_TRIES):
        start = time.monotonic()
        for name in copying:
            copy_to_card(files[name], root + name)
        print(f'copied {len(copying)} of {len(files)} files in {time.monotonic() - start:.0f} s')

        with card_released(root[0]):
            pass
        root = card_root()
        start = time.monotonic()
        copying = [name for name, source in files.items() if not same_bytes(source, root + name)]
        if not copying:
            print(f'all {len(files)} files on the card are equal to {folder} ({time.monotonic() - start:.0f} s)')
            break
        print(f'different on the card: {" ".join(copying)}')
    else:
        fail(f'the card still differs after {COPY_TRIES} tries: the Saturn stays off and the card on the PC')

    card('saturn')
    boot(out)


def cd_player_showing(path):
    """Whether a picture is the BIOS's CD player: past BOOT_S, the Satiator has missed."""
    from PIL import Image

    with Image.open(path) as image:
        bar = image.convert('RGB').crop(CD_PLAYER_BAR).resize((72, 11)).tobytes()
    cyan = sum(1 for i in range(0, len(bar), 3) if bar[i] < 130 and bar[i + 1] > 150 and bar[i + 2] > 140)
    return cyan / (len(bar) // 3) > CD_PLAYER_SHARE


def boot(out):
    """Powers on, and on again if the Satiator misses, until the game is on the screen."""
    for attempt in range(BOOT_TRIES):
        power_on()
        time.sleep(BOOT_S)
        shot(out)
        if not cd_player_showing(out):
            return
        print(f'no disc: the BIOS CD player is up, try {attempt + 1} of {BOOT_TRIES}', flush=True)
        power_off()
    fail(f'the Satiator missed {BOOT_TRIES} times running: the Saturn stays off')


def test(folder, name, why, settle, shots, every, out, wait):
    disc_files(folder)      # a bad folder, or no backup, is refused before anyone waits for the Saturn
    backup_needed()
    with held(name, why, wait):
        deploy(folder, f'{out}_boot.png')
        lock_needed(name)
        time.sleep(settle)
        for i in range(shots):
            if i:
                time.sleep(every)
            shot(f'{out}_{i + 1}.png')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('test')
    p.add_argument('folder')
    p.add_argument('--as', dest='name', required=True)
    p.add_argument('--why', default='')
    p.add_argument('--settle', type=float, default=30)
    p.add_argument('--shots', type=int, default=3)
    p.add_argument('--every', type=float, default=5)
    p.add_argument('--out', default='build/hw_test')
    p.add_argument('--wait', type=float, default=0)
    p = sub.add_parser('lock')
    p.add_argument('name', nargs='?')
    p.add_argument('--why', default='')
    p.add_argument('--minutes', type=float, default=LOCK_MINUTES)
    p.add_argument('--wait', type=float, default=0)
    p.add_argument('--left-on', action='store_true')
    p = sub.add_parser('unlock')
    p.add_argument('name')
    p = sub.add_parser('power')
    p.add_argument('action', nargs='?', choices=['on', 'off', 'cycle'])
    p.add_argument('--as', dest='name')
    p = sub.add_parser('shot')
    p.add_argument('--out', default='build/hw_shot.png')
    p = sub.add_parser('record')
    p.add_argument('seconds', type=float)
    p.add_argument('--out', default='build/hw_record.mkv')
    p.add_argument('--as', dest='name')
    p = sub.add_parser('card')
    p.add_argument('side', nargs='?', choices=['pc', 'saturn'])
    p.add_argument('--as', dest='name')
    p = sub.add_parser('deploy')
    p.add_argument('folder', nargs='?', default='build/disc')
    p.add_argument('--out', default='build/hw_shot.png')
    p.add_argument('--as', dest='name')
    p = sub.add_parser('boot')
    p.add_argument('--out', default='build/hw_shot.png')
    p.add_argument('--as', dest='name')
    args = ap.parse_args()
    if args.command == 'lock':
        if args.name and args.name != 'status':
            if not lock_take(args.name, args.why, args.minutes, args.wait, left_on=args.left_on):
                sys.exit(1)
        with lock_state() as state:
            print(state_text(state))
        return
    if args.command == 'unlock':
        lock_release(args.name)
        if left := unattended():
            print(f'but {left}: runs wait till it is off')
        return
    if args.command == 'test':
        test(args.folder, args.name, args.why, args.settle, args.shots, args.every, args.out, args.wait)
        return
    changes = args.command in ('deploy', 'boot', 'record') or (args.command == 'power' and args.action) or \
        (args.command == 'card' and args.side)
    if changes:
        lock_needed(args.name)
    if args.command == 'power':
        power(args.action)
    elif args.command == 'shot':
        shot(args.out)
    elif args.command == 'card':
        card(args.side)
    elif args.command == 'deploy':
        deploy(args.folder, args.out)
    elif args.command == 'boot':
        power_off()
        boot(args.out)
    else:
        record(args.seconds, args.out)


if __name__ == '__main__':
    main()
