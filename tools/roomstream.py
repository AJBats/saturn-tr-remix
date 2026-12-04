"""A model of keeping only the rooms near the view in high work RAM.

Every room's vertices and faces sit in low work RAM, in the level's file as
it loaded. This plays the bot's whole game (the camera after every tick, from
the logic build's VIEW=1) through the room walk and through a cache of rooms
in high work RAM, and says how big the cache must be and what it costs:

  - what one view needs: the bytes of the rooms it sees (vertices and faces),
    and of two walks in a row (the frame drawn and the next, both held);
  - the least cache no room ever fails to fit in (the room seen longest ago
    out first), as one run of memory with first fit and with its rooms packed
    together as needed; and for it the rooms copied a tick (those a walk sees
    that aren't there: a copy inside the frame), with rooms about the view
    copied ahead in spare time or not;
  - for the CD later: the rooms seen in any two minutes.

The walk is tools/roomrank.py's, which lacks the renderer's solid boxes, dark
rooms and tiny windows: it sees a little more than the game does.

    python tools/roomstream.py views        the bot's run through the logic build (WSL)
    python tools/roomstream.py              the report, every level
    python tools/roomstream.py LEVEL7A      one level
    python tools/roomstream.py sight [LEVEL..]
                                            the sight rule: rooms copied once a view lists them
                                            and kept a while after, with no cache size
"""
import math
import os
import pickle
import random
import struct
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import roomrank  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'roomstream')
VIEWS = os.path.join(OUT, 'views.txt')
CHAIN = 'build/bot/CHAIN_ab8a.rpl'
LEVELS = {2: 'LEVEL1', 3: 'LEVEL2', 4: 'LEVEL3A', 5: 'LEVEL3B', 7: 'LEVEL4', 8: 'LEVEL5', 9: 'LEVEL6', 10: 'LEVEL7A',
          11: 'LEVEL7B', 13: 'LEVEL8A', 14: 'LEVEL8B', 15: 'LEVEL8C', 16: 'LEVEL10A', 18: 'LEVEL10B', 20: 'LEVEL10C'}
ROOM_INFO = struct.Struct('>4h4H4B4B6H8I')
NO_ROOM = 0xFF
TWO_MINUTES = 30 * 120
AHEAD_BYTES = (0, 2048, 8192)   # copied ahead a tick, in spare time
DEPTHS = (1, 2)                 # portals past the rooms seen that copying ahead reaches


class Room:
    pass


def read_level(name):
    """The level's rooms from its packed file: place, portals, the bytes of
    its vertices and faces; and the same with the flip map on."""
    data = open(os.path.join(ROOT, 'build', 'data', name + '.PKD'), 'rb').read()
    count = struct.unpack_from('>H', data, 6)[0]
    infos = struct.unpack_from('>I', data, 44)[0]
    rooms = []
    for i in range(count):
        f = ROOM_INFO.unpack_from(data, infos + i * ROOM_INFO.size)
        r = Room()
        r.x, r.z, r.y_bottom, r.y_top = f[0] * 256, f[1] * 256, f[2], f[3]
        quads, triangles, vertices = f[4], f[5], f[6]
        r.x_sectors, r.z_sectors, r.alternate = f[12], f[13], f[14]
        r.bytes = (vertices * 4 + (quads + triangles) * 12 + 15) & ~15
        r.portals = []
        at = f[26]
        for k in range(f[8]):
            p = struct.unpack_from('>H15h', data, at + k * 32)
            r.portals.append((p[0], p[1:4], [p[4 + 3 * c:7 + 3 * c] for c in range(4)]))
        rooms.append(r)
    flipped = list(rooms)
    for i, r in enumerate(rooms):
        if r.alternate != NO_ROOM:
            flipped[i], flipped[r.alternate] = rooms[r.alternate], r
    return rooms, flipped


def read_counts(name):
    """Each room's vertices and faces, as counts."""
    data = open(os.path.join(ROOT, 'build', 'data', name + '.PKD'), 'rb').read()
    count = struct.unpack_from('>H', data, 6)[0]
    infos = struct.unpack_from('>I', data, 44)[0]
    out = []
    for i in range(count):
        f = ROOM_INFO.unpack_from(data, infos + i * ROOM_INFO.size)
        out.append((f[6], f[4] + f[5]))
    return out


def rotation(pos, target):
    f = [target[k] - pos[k] for k in range(3)]
    n = math.sqrt(sum(c * c for c in f)) or 1.0
    f = [c / n for c in f]
    across = math.hypot(f[0], f[2])
    right = (f[2] / across, 0.0, -f[0] / across) if across > 1e-6 else (1.0, 0.0, 0.0)
    down = (f[1] * right[2] - f[2] * right[1], f[2] * right[0] - f[0] * right[2], f[0] * right[1] - f[1] * right[0])
    if down[1] < 0:
        down = tuple(-c for c in down)
    return right, down, tuple(f)


def walk(rooms, room, pos, rot):
    try:
        return frozenset(roomrank._Walk(rooms, pos, rot).run(room))
    except RecursionError:
        return None


def level_views(level):
    """The rooms seen after each of the bot's ticks in the level, and whether
    the flip map was on."""
    name = LEVELS[level]
    cache = os.path.join(OUT, name + '.walks')
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(VIEWS):
        return pickle.load(open(cache, 'rb'))
    both = read_level(name)
    seen, memo = [], {}
    want = f' {level} '
    for line in open(VIEWS):
        if want not in line[:16]:
            continue
        w = line.split()
        if int(w[2]) != level:
            continue
        key = tuple(int(v) for v in w[3:])
        if key not in memo:
            rooms = both[key[7]]
            memo[key] = walk(rooms, key[0], key[1:4], rotation(key[1:4], key[4:7]))
        if memo[key] is not None:
            seen.append((memo[key], key[7]))
    pickle.dump(seen, open(cache, 'wb'))
    return seen


class Cache:
    """One run of memory: first fit, the room seen longest ago out first."""

    def __init__(self, size, packed=False):
        self.size = size
        self.packed = packed    # rooms moved together as needed: any free bytes will do
        self.at = {}        # room -> (offset, bytes)
        self.used = {}      # room -> the last tick a walk saw it
        self.failed = 0     # rooms that did not fit with every room not held out
        self.peak = 0

    def hole(self, need):
        if self.packed:
            return 0 if self.size - sum(s for _, s in self.at.values()) >= need else None
        at = 0
        for offset, size in sorted(self.at.values()):
            if offset - at >= need:
                return at
            at = offset + size
        return at if self.size - at >= need else None

    def drop(self, room):
        del self.at[room]
        del self.used[room]

    def place(self, room, need, tick, held):
        """Room in, others out as needed. False if it can't be had."""
        while True:
            at = self.hole(need)
            if at is not None:
                self.at[room] = (at, need)
                self.used[room] = tick
                self.peak = max(self.peak, sum(s for _, s in self.at.values()))
                return True
            out = [r for r in self.at if r not in held]
            if not out:
                return False
            self.drop(min(out, key=lambda r: self.used[r]))


def about(rooms, seen, depth):
    """The rooms within depth portals of those seen, nearest first."""
    order, have, edge = [], set(seen), list(seen)
    for _ in range(depth):
        after = []
        for r in edge:
            for portal in rooms[r].portals:
                if portal[0] not in have:
                    have.add(portal[0])
                    after.append(portal[0])
        order += after
        edge = after
    return order


def play(both, seen, size, depth, ahead, packed=False):
    """The bot's run through a cache: ticks with a copy at the walk, the rooms
    and bytes of those copies, the most in one tick, rooms that failed."""
    cache = Cache(size, packed)
    ticks = rooms_in = bytes_in = worst = 0
    last, flip, left = frozenset(), 0, 0
    for tick, (now, flipped) in enumerate(seen):
        rooms = both[flipped]
        if flipped != flip:
            flip = flipped
            for r in [r for r in cache.at if rooms[r].alternate != NO_ROOM]:
                cache.drop(r)       # a flipped room's copy is the other's
        held = now | last
        copied = 0
        for r in now:
            if r in cache.at:
                cache.used[r] = tick
            elif cache.place(r, rooms[r].bytes, tick, held):
                rooms_in += 1
                copied += rooms[r].bytes
            else:
                cache.failed += 1
        if copied:
            ticks += 1
            bytes_in += copied
            worst = max(worst, copied)
        if ahead:
            # a room's copy goes on over as many ticks as it takes
            left = min(left + ahead, 1 << 20)
            for r in about(rooms, now, depth):
                if r in cache.at:
                    continue
                if rooms[r].bytes > left:
                    break
                # never at the cost of a room seen in the last second
                keep = held | {k for k, t in cache.used.items() if tick - t < 30}
                if not cache.place(r, rooms[r].bytes, tick - 30, keep):
                    left = 0
                    break
                left -= rooms[r].bytes
            else:
                left = 0    # nothing waits: spare time isn't saved up
        last = now
    return ticks, rooms_in, bytes_in, worst, cache.failed, cache.peak


def random_worst(rooms):
    """The most a view from anywhere needs: roomrank's random views."""
    places = [i for i, r in enumerate(rooms) if r.x_sectors >= 3 and r.z_sectors >= 3 and r.portals]
    rng = random.Random(1)
    worst = 0
    for _ in range(roomrank.VIEWS):
        room, cam, rot = roomrank._random_view(rng, rooms, places)
        v = walk(rooms, room, cam, rot)
        if v:
            worst = max(worst, sum(rooms[r].bytes for r in v))
    return worst


def report(level):
    name = LEVELS[level]
    both = read_level(name)
    seen = level_views(level)
    out = [f'{name}: {len(seen)} ticks, {len(both[0])} rooms']
    alternates = {r.alternate for r in both[0]}
    total = sum(r.bytes for i, r in enumerate(both[0]) if i not in alternates)
    cost = [sum(both[f][r].bytes for r in v) for v, f in seen]
    pair = [sum(both[seen[i][1]][r].bytes for r in seen[i][0] | seen[i - 1][0]) for i in range(1, len(seen))]
    cost.sort()
    held = max(pair)
    out.append(f'  all rooms {total / 1024:.1f} KB; a view: median {cost[len(cost) // 2] / 1024:.1f}, '
               f'99% {cost[len(cost) * 99 // 100] / 1024:.1f}, most {cost[-1] / 1024:.1f} KB '
               f'({max(len(v) for v, f in seen)} rooms); two walks held: most {held / 1024:.1f} KB; '
               f'a random view anywhere: most {random_worst(both[0]) / 1024:.1f} KB')

    # the rooms seen in any two minutes
    count, live, most = {}, 0, 0
    for i, (v, f) in enumerate(seen):
        for r in v:
            if not count.get(r):
                live += both[f][r].bytes
            count[r] = count.get(r, 0) + 1
        if i >= TWO_MINUTES:
            old, of = seen[i - TWO_MINUTES]
            for r in old:
                count[r] -= 1
                if not count[r]:
                    live -= both[of][r].bytes
        most = max(most, live)
    out.append(f'  seen in any two minutes: most {most / 1024:.1f} KB ({100 * most // total}% of the level)')

    # what high work RAM holds today: every room's vertices, and the faces of each but the
    # alternates (the larger of a pair's)
    info = read_counts(name)
    today = sum(v * 4 for v, f in info)
    for i, r in enumerate(both[0]):
        if i not in alternates:
            today += max(info[i][1], info[r.alternate][1] if r.alternate != NO_ROOM else 0) * 12
    out.append(f'  in high work RAM today: {today / 1024:.1f} KB')

    def least(packed):
        low, high = held, held * 3      # the least cache no room ever fails to fit in
        while high - low > 1024:
            mid = (low + high) // 2
            if play(both, seen, mid, 0, 0, packed)[4]:
                low = mid
            else:
                high = mid
        return (high + 1023) & ~1023

    out.append('  cache     |  KB | freed KB | copied ahead a tick, depth | ticks copying at the walk | '
               'KB a such tick, mean / most | rooms not fitted')
    for packed in (False, True):
        size = least(packed)
        for ahead in AHEAD_BYTES:
            for depth in DEPTHS if ahead else (0,):
                ticks, rooms_in, bytes_in, worst, failed, peak = play(both, seen, size, depth, ahead, packed)
                out.append(f'  {"packed" if packed else "first fit":9} | {size / 1024:3.0f} | {(today - size) / 1024:5.1f} | '
                           f'{ahead / 1024:2.0f} KB, {depth} | {ticks:6d} ({100 * ticks / len(seen):5.2f}%) | '
                           f'{bytes_in / max(ticks, 1) / 1024:5.1f} / {worst / 1024:5.1f} | {failed}')
    return '\n'.join(out)


SIGHT_KEEP = (0, 2, 5, 10, 30)     # seconds a room stays after the view last listed it
SIGHT_SPEED = (2, 8, 20)           # KB copied a tick (0.24 ms a KB on the Saturn: copybench)


def sight(both, seen, speed, keep):
    """The sight rule: a room is copied in once a view first lists it, in turn and speed bytes a
    tick, and thrown out keep ticks after a view last listed it; until its copy is done it is not
    drawn. No cache size: what is held is the result. The first view's rooms come with the level.
    Returns (most bytes held, rooms late, the longest wait in ticks, ticks with a room not drawn)."""
    held, last, wanted, queue = {}, {}, {}, []
    left = most = late = longest = missing = 0
    for tick, (now, flipped) in enumerate(seen):
        rooms = both[flipped]
        for r in now:
            last[r] = tick
            if r not in held and r not in wanted:
                if tick == 0:
                    held[r] = rooms[r].bytes
                else:
                    wanted[r] = tick
                    queue.append(r)
        left += speed
        while queue and rooms[queue[0]].bytes <= left:
            r = queue.pop(0)
            left -= rooms[r].bytes
            held[r] = rooms[r].bytes
            wait = tick - wanted.pop(r)
            if wait:
                late += 1
                longest = max(longest, wait)
        if not queue:
            left = 0
        missing += bool(queue)
        for r in [r for r in held if tick - last[r] > keep]:
            del held[r]
        most = max(most, sum(held.values()))
    return most, late, longest, missing


def sight_report(level):
    both = read_level(LEVELS[level])
    seen = level_views(level)
    total = sum(r.bytes for r in both[0])
    lines = ['%s: %d ticks, all rooms %.1f KB' % (LEVELS[level], len(seen), total / 1024)]
    lines.append('  kept for | most held KB (freed) at 8 KB a tick')
    for keep in SIGHT_KEEP:
        most = sight(both, seen, 8 * 1024, keep * 30)[0]
        lines.append('  %6d s | %6.1f (%5.1f)' % (keep, most / 1024, (total - most) / 1024))
    lines.append('  KB a tick | rooms late | longest wait, ticks | ticks with a room not drawn (kept 5 s)')
    for speed in SIGHT_SPEED:
        most, late, longest, missing = sight(both, seen, speed * 1024, 150)
        lines.append('  %9d | %10d | %19d | %d (%.2f%%)' % (speed, late, longest, missing, 100 * missing / len(seen)))
    return '\n'.join(lines)


def views():
    os.makedirs(OUT, exist_ok=True)
    cmd = (f'HOST_OUT=build/roomstream sh host/build.sh && export VIEW=1 REPLAY={CHAIN} && '
           f'qemu-ppc build/roomstream/logic build/data - 0 | grep "^view" > build/roomstream/views.txt')
    run = subprocess.run(['wsl.exe', '-d', 'Ubuntu-24.04', '--cd', ROOT.replace('\\', '/'), '--', 'sh', '-c', cmd],
                         env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    sys.exit(run.returncode)


def main():
    if sys.argv[1:] == ['views']:
        views()
    if not os.path.exists(VIEWS):
        sys.exit('no views: python tools/roomstream.py views')
    names = sys.argv[1:]
    by_sight = names[:1] == ['sight']
    names = names[by_sight:]
    levels = [k for k, v in LEVELS.items() if not names or v in names]
    with Pool(min(len(levels), os.cpu_count() or 1)) as pool:
        for text in pool.imap(sight_report if by_sight else report, levels):
            print(text, flush=True)


if __name__ == '__main__':
    main()
