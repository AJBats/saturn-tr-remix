"""lightfix.py: the level's own lights as changed in the curve tool (tools/levelcurves.html, Lights), saved per level
as saturn/lights/<LEVEL>.json {"level", "rooms": {room: {"ambient", "lights": [{"x", "y", "z", "intensity",
"radius"}], "darken"}}}, each changed room's whole list. OPEN_ISSUES 398. The Remix set only (PS1_LIGHTING); Original keeps
the retail lights.

They light Lara and every object as the game does (object.h draw, pose.s poseLightAsm): the room's brightest light at
the object, halved with the room's base light. And a change lights the room's surfaces by the same rule: each corner
moves by what an object standing at it would gain or lose by its room's light; a corner several rooms share (at an
opening) takes its first room's, as the corner fit (tools/cornerfit.py) keeps one light for it. The curve tool softens
the step a change makes at an opening by raising or lowering the neighbour's own lights there (saved as that room's
list, marked "auto"), adding none. A room's "darken" (levels of 31) takes that much more off its surfaces' corners
alone, not off Lara or the objects (its lights do that), and the corner fit leaves those corners as they are: for the
rooms meant to be very dark. Corners of rooms not changed stay as baked.
levelcurves.html relights its view by the same sums.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def path(name):
    return os.path.join(ROOT, "saturn", "lights", name + ".json")


def load_rooms(name):
    """The level's rooms whose own lights were changed: {room: {"ambient", "lights": [...]}}."""
    p = path(name)
    return {int(r): v for r, v in json.load(open(p, encoding="utf-8")).get("rooms", {}).items()} if os.path.exists(p) else {}


def object_bright(lights, ambient, p):
    """The brightness, 0 .. 8191, an object at p takes from a room with these lights and ambient (darkness): its
    base light, plus half its brightest light there, in the packed precision (intensity and ambient in 32nds,
    reach in 256 units); continuous in p."""
    base = 8191 - ((ambient >> 5) << 5)
    if not lights:
        return base
    top = 0.0
    for l in lights:
        reach = min(255, l["radius"] >> 8) << 8
        att = reach * reach / 4096
        dist = ((p[0] - l["x"]) ** 2 + (p[1] - l["y"]) ** 2 + (p[2] - l["z"]) ** 2) / 4096
        top = max(top, (min(255, max(0, l["intensity"]) >> 5) << 5) * att / (dist + att) if dist + att else 0.0)
    return base + top / 2


def relight_rooms(lvl, psx, rooms, darkened=None):
    """Moves the rooms' corners by the changed lights (before apply_rooms puts the lists in place): the Saturn's
    light (after pack_level.ps1_light) and the PlayStation's 8-bit one the corner fit reads, kept in step, and a
    room's darken off its own. Returns the corners whose light changed, as (room, vertex) pairs; the darkened ones
    go in darkened (a set) too."""
    touched = set()
    if not rooms:
        return touched
    spare = {r.alternate for r in lvl.rooms}
    shared = {}
    for room in lvl.rooms:
        if room.index not in spare:
            for i, v in enumerate(room.vertices):
                shared.setdefault((room.x + v[0], v[1], room.z + v[2], v[3] & 31), set()).add(room.index)

    def change(q, p):
        if q not in rooms:
            return 0.0
        now, was = rooms[q], lvl.rooms[q]
        return (object_bright(now["lights"], now["ambient"], p) - object_bright(was.lights, was.ambient, p)) / 256             - float(now.get("darken", 0))

    adds = {key: change(min(rs), key[:3]) for key, rs in shared.items() if min(rs) in rooms}
    dark = {key for key, rs in shared.items() if min(rs) in rooms and rooms[min(rs)].get("darken")}
    for room in lvl.rooms:
        theirs = psx.rooms[room.index].vertices
        paired = len(theirs) == len(room.vertices)
        for i, v in enumerate(room.vertices):
            key = (room.x + v[0], v[1], room.z + v[2], v[3] & 31)
            add = adds.get(key)
            if add is None:
                continue
            if darkened is not None and key in dark:
                darkened.add((room.index, i))       # kept as set, the black ones too
            held = v[3] & 31
            same = paired and tuple(theirs[i][:3]) == tuple(v[:3])       # as levelcurves.py takes the corner's light
            before = theirs[i][3] / 8 if same and abs(theirs[i][3] / 8 - held) <= 1 else held
            light8 = max(0, min(255, math.floor((before + add) * 8 + 0.5)))
            if light8 == math.floor(before * 8 + 0.5):
                continue
            touched.add((room.index, i))
            k = min(31, (light8 + 4) >> 3)
            room.vertices[i] = (*v[:3], (v[3] & 0x8000) | k << 10 | k << 5 | k)
            if same:
                theirs[i] = (*theirs[i][:3], light8)
    print(f"{lvl.name}: {len(rooms)} rooms' own lights changed in the curve tool move {len(touched)} room corners (saturn/lights/{lvl.name}.json)")
    return touched


def apply_rooms(lvl, rooms):
    """Puts each changed room's lights and base light (ambient) in place of its own, for Lara and the objects."""
    for r, v in rooms.items():
        room = lvl.rooms[r]
        room.ambient = int(v["ambient"])
        room.lights = [dict(x=int(l["x"]), y=int(l["y"]), z=int(l["z"]), intensity=int(l["intensity"]), intensity2=int(l["intensity"]),
                            radius=int(l["radius"])) for l in v["lights"]]
