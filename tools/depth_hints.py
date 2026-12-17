"""saturn/depth_hints.txt to a C header: depth_hints.py IN OUT

parse(path) gives the hints as tuples in render.cpp DepthHint's order, the
level by name: the lab packs its level's (tools/labscene.py). The "under"
lines go to tables of their own (render.cpp UnderHint, UnderWay), each item's
ways worked out from the level's rooms (DATA, the original disc's) and its
floor on VDP2 (PLANES, saturn/planes.txt):

    depth_hints.py IN OUT [DATA PLANES]"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trsat  # noqa: E402

WHERE = r'(?:(\d+)\s+(\d+)\s+(\d+)|(\*))'
THING = r'(?:item\s+(\d+)|static\s+(\d+):(\d+))'
FACES = r'((?:[qt]\d+\s*)+)'
RUN_SHIFT = 8   # render.cpp DepthHint.polygon: the run of polygons after the first
LINE = re.compile(rf'(LVL_\w+)\s+{WHERE}\s+{THING}\s+'
                  rf'(?:([+-]?\d+)|(?:m(\d+)\s+([qt])(\d+)(?:-(\d+))?\s+)?behind\s+room\s+(\d+)\s+{FACES})$')
UNDER = re.compile(r'(LVL_\w+)\s+\*\s+item\s+(\d+)\s+under$')
TRIANGLE = 0x8000
ANYWHERE = 0xFF
WHOLE = 0xFF


def polygon(face):
    return int(face[1:]) | (TRIANGLE if face[0] == 't' else 0)


def parse(src):
    """(level, room, bx, bz, kind, owner, index, buckets, node, behind room,
    polygon, behind) each, kind 0 an item, 1 a static."""
    hints = []
    for n, line in enumerate(open(src), 1):
        line = line.split('#')[0].strip()
        if not line or line.endswith(' under'):
            continue
        m = LINE.match(line)
        if not m:
            sys.exit(f'{src}:{n}: not "level WHERE THING buckets" or "level WHERE THING [mN qN|tN|qN-M] '
                     f'behind room R qN|tN...": {line}')
        (level, room, bx, bz, anywhere, item, owner, static, buckets,
         node, kind, index, last, behind_room, faces) = m.groups()
        room, bx, bz = (ANYWHERE, 0, 0) if anywhere else (int(room), int(bx), int(bz))
        thing = (0, 0, int(item)) if item is not None else (1, int(owner), int(static))
        if buckets is not None:
            if int(buckets) == 0:
                sys.exit(f'{src}:{n}: 0 buckets: {line}')
            hints.append((level, room, bx, bz, *thing, int(buckets), 0, 0, 0, 0))
            continue
        own = (WHOLE, 0)
        if node is not None:
            run = int(last) - int(index) if last is not None else 0
            if not 0 <= run < 128 or int(index) > 255:
                sys.exit(f'{src}:{n}: a run of faces is up to 128 from one at most 255: {line}')
            own = (int(node), polygon(kind + index) | run << RUN_SHIFT)
        for face in faces.split():
            hints.append((level, room, bx, bz, *thing, 0, own[0], int(behind_room), own[1], polygon(face)))
    return hints


def parse_under(src):
    """(level, item) each "under" line."""
    under = []
    for n, line in enumerate(open(src), 1):
        line = line.split('#')[0].strip()
        if not line.endswith(' under'):
            continue
        m = UNDER.match(line)
        if not m:
            sys.exit(f'{src}:{n}: not "level * item N under" (anywhere, an item): {line}')
        under.append((m.group(1), int(m.group(2))))
    return under


def under_ways(lvl, floor, room):
    """The ways into the rooms wholly under the floor joined to room: the portals from them to a room that
    isn't, each (axis, at, lo0, lo1, hi0, hi1) as render.cpp UnderWay: the axis it lies across (0 x, 1 y, 2 z),
    where on it, its rectangle on the other two in their order, in the world."""
    rooms = lvl.rooms
    under = [r.y_top >= floor - 2 for r in rooms]
    if not under[room]:
        return None
    joined, order, ways = {room}, [room], []
    for k in order:
        r = rooms[k]
        for to, normal, verts in r.portals:
            if to in joined:
                continue
            if under[to]:
                joined.add(to)
                order.append(to)
                continue
            axis = 0 if normal[0] else 1 if normal[1] else 2
            base = (r.x, 0, r.z)
            lo = [min(base[j] + v[j] for v in verts) for j in range(3)]
            hi = [max(base[j] + v[j] for v in verts) for j in range(3)]
            other = [j for j in range(3) if j != axis]
            ways.append((axis, lo[axis], lo[other[0]], lo[other[1]], hi[other[0]], hi[other[1]]))
    return ways


def floors(planes):
    """Each level's floor on VDP2 by its file's name, from saturn/planes.txt."""
    out = {}
    for line in open(planes):
        m = re.match(r'(LEVEL\w+)\s.*\bfloor\s+(-?\d+)', line.split('#')[0])
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def under_tables(src, data, planes):
    """render.cpp's gUnderHints and gUnderWays as C lines: each item's level, index, room and ways, the ways
    one set a room."""
    hints, ways, rooms = [], [], {}
    levels, floor = {}, floors(planes) if planes else {}
    for level, item in parse_under(src):
        name = 'LEVEL' + level[len('LVL_TR1_'):]
        if name not in floor:
            sys.exit(f'{src}: {level} item {item} under: no floor on VDP2 for {name} in {planes}')
        if name not in levels:
            levels[name] = trsat.load(data, name)
        lvl = levels[name]
        room = lvl.items[item]['room']
        if (name, room) not in rooms:
            found = under_ways(lvl, floor[name], room)
            if found is None:
                sys.exit(f'{src}: {level} item {item} under: its room {room} isn\'t wholly under the floor')
            rooms[(name, room)] = (len(ways), len(found))
            ways += found
        first, count = rooms[(name, room)]
        hints.append(f'    {{ {level}, {room}, {first}, {count}, {item} }},')
    return hints, [f'    {{ {w[0]}, {w[1]}, {{ {w[2]}, {w[3]} }}, {{ {w[4]}, {w[5]} }} }},' for w in ways]


def main():
    src, out = sys.argv[1], sys.argv[2]
    data, planes = (sys.argv[3], sys.argv[4]) if len(sys.argv) > 4 else (None, None)
    kinds = ('DEPTH_HINT_ITEM', 'DEPTH_HINT_STATIC')
    hints = [f'    {{ {h[0]}, {h[1]}, {h[2]}, {h[3]}, {kinds[h[4]]}, {h[5]}, {h[6]}, {h[7]}, {h[8]}, {h[9]}, '
             f'{h[10]:#x}, {h[11]:#x} }},' for h in parse(src)]

    with open(out, 'w', newline='\n') as f:
        f.write(f'// Made from {src} by tools/depth_hints.py\n')
        f.write('static const DepthHint gDepthHints[] = {\n')
        # with none, one for no level: an empty table lets GCC prove the
        # active hints null and turn their uses into traps, which need abort
        f.write('\n'.join(hints) + '\n' if hints else '    { 0xFF },\n')
        f.write('};\n')
        if parse_under(src) and not data:
            sys.exit(f'{src}: "under" hints need the level data and planes.txt')
        under, ways = under_tables(src, data, planes) if data else ([], [])
        f.write('static const UnderHint gUnderHints[] = {\n')
        f.write('\n'.join(under) + '\n' if under else '    { 0xFF },\n')
        f.write('};\n')
        f.write('static const UnderWay gUnderWays[] = {\n')
        f.write('\n'.join(ways) + '\n' if ways else '    { 0 },\n')
        f.write('};\n')


if __name__ == '__main__':
    main()
