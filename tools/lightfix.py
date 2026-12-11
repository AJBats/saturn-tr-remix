"""lightfix.py: lights placed by hand in the curve tool (tools/levelcurves.html, Lights) to lift a level's dark
places, saved per level as saturn/lights/<LEVEL>.json and added to the room corners' light as the PlayStation's
lighting leaves it (pack_level, PS1_LIGHTING=1: the Remix set; Original keeps the retail light). OPEN_ISSUES 398.

A light: {"room", "x", "y", "z", "radius", "amount", "kind", "length", "yaw", "tilt"}: a line through its middle
(x, y, z), length long, turned yaw degrees from the z axis toward x and tilted tilt degrees up (a point at length 0).
A corner within the radius of that line gains, in levels of light (PS1_BASE its texture's own colour), amount x w
with w = (1 - (d / radius)^2)^2, d its distance from the line, smooth to nothing at the edge;
"lift" scales that by how dark the corner is, max(0, 1 - light / PS1_BASE), so shadows rise and lit places stay.
Lights add, each from the corner's light before any of them; the result is held to 0 .. 31. A light reaches its
room and the rooms joined to it by an opening within its radius of a point along it (every 256 units), and on
through theirs, not rooms behind solid walls, and the flipped map's versions of those rooms. levelcurves.html relights its view by the same rules.
"""
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 13           # planepack.PS1_BASE


def path(name):
    return os.path.join(ROOT, "saturn", "lights", name + ".json")


def load(name):
    """The level's lights, none without a file."""
    p = path(name)
    return json.load(open(p, encoding="utf-8"))["lights"] if os.path.exists(p) else []


def load_rooms(name):
    """The level's rooms whose own lights were changed in the curve tool: {room: {"ambient", "lights": [{"x", "y",
    "z", "intensity", "radius"}]}}, each room's whole list as it is to be packed (the lights Lara and objects take)."""
    p = path(name)
    return {int(r): v for r, v in json.load(open(p, encoding="utf-8")).get("rooms", {}).items()} if os.path.exists(p) else {}


def apply_rooms(lvl, rooms):
    """Puts each changed room's lights and base light (ambient) in place of its own."""
    for r, v in rooms.items():
        room = lvl.rooms[r]
        room.ambient = int(v["ambient"])
        room.lights = [dict(x=int(l["x"]), y=int(l["y"]), z=int(l["z"]), intensity=int(l["intensity"]), intensity2=int(l["intensity"]),
                            radius=int(l["radius"])) for l in v["lights"]]
    if rooms:
        print(f"{lvl.name}: {len(rooms)} rooms' own lights changed in the curve tool (saturn/lights/{lvl.name}.json)")


def portal_boxes(lvl):
    """Each room's openings: (the room beyond, the opening's box in world units, min and max x y z)."""
    out = {}
    for room in lvl.rooms:
        boxes = []
        for other, _, verts in room.portals:
            pts = [(room.x + v[0], v[1], room.z + v[2]) for v in verts]
            boxes.append((other, [min(p[k] for p in pts) for k in range(3)] + [max(p[k] for p in pts) for k in range(3)]))
        out[room.index] = boxes
    return out


def box_distance2(p, b):
    return sum(max(b[k] - p[k], 0, p[k] - b[k + 3]) ** 2 for k in range(3))


def ends(light):
    """The light's two ends: its middle less and plus half its length along its turn and tilt."""
    half = light.get("length", 0) / 2
    yaw, tilt = light.get("yaw", 0) * math.pi / 180, light.get("tilt", 0) * math.pi / 180
    d = (math.cos(tilt) * math.sin(yaw), -math.sin(tilt), math.cos(tilt) * math.cos(yaw))
    c = (light["x"], light["y"], light["z"])
    return [c[k] - d[k] * half for k in range(3)], [c[k] + d[k] * half for k in range(3)]


def distance2(light, p):
    """A point's distance from the light's line, squared."""
    a, b = ends(light)
    ab = [b[k] - a[k] for k in range(3)]
    n = ab[0] ** 2 + ab[1] ** 2 + ab[2] ** 2
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1] + (p[2] - a[2]) * ab[2]) / n)) if n else 0.0
    return (p[0] - a[0] - ab[0] * t) ** 2 + (p[1] - a[1] - ab[1] * t) ** 2 + (p[2] - a[2] - ab[2] * t) ** 2


def samples(light):
    """Points along the light every 256 units, both ends."""
    a, b = ends(light)
    n = max(1, math.ceil(light.get("length", 0) / 256))
    return [[a[k] + (b[k] - a[k]) * i / n for k in range(3)] for i in range(n + 1)]


def reach(boxes, light):
    """The rooms a light reaches: its own, then through every opening within its radius of it."""
    seen, todo = {light["room"]}, [light["room"]]
    r2 = light["radius"] ** 2
    points = samples(light)
    while todo:
        for other, box in boxes.get(todo.pop(), []):
            if other not in seen and any(box_distance2(p, box) <= r2 for p in points):
                seen.add(other)
                todo.append(other)
    return seen


def gain(light, p, before):
    """What the light adds to a corner at p of light before (levels)."""
    t = distance2(light, p) / float(light["radius"]) ** 2
    if t >= 1:
        return 0.0
    w = (1 - t) ** 2
    if light["kind"] == "lift":
        w *= max(0.0, 1 - before / BASE)
    return light["amount"] * w


def apply(lvl, psx, lights):
    """Adds the lights to the rooms' corners: the Saturn's light (after pack_level.ps1_light) and the
    PlayStation's 8-bit one the corner fit reads (tools/cornerfit.py), kept in step. Returns the corners whose
    light changed, as (room, vertex) pairs (the fit leaves them alone with LIGHTS_LAST=1)."""
    touched = set()
    if not lights:
        return touched
    boxes = portal_boxes(lvl)
    rooms = {}
    for light in lights:
        for r in reach(boxes, light):
            rooms.setdefault(r, []).append(light)
            alternate = lvl.rooms[r].alternate
            if alternate >= 0:
                rooms.setdefault(alternate, []).append(light)
    moved = 0
    for r, these in rooms.items():
        room, theirs = lvl.rooms[r], psx.rooms[r].vertices
        paired = len(theirs) == len(room.vertices)
        for i, v in enumerate(room.vertices):
            held = v[3] & 31
            same = paired and tuple(theirs[i][:3]) == tuple(v[:3])       # as levelcurves.py takes the corner's light
            before = theirs[i][3] / 8 if same and abs(theirs[i][3] / 8 - held) <= 1 else held
            p = (room.x + v[0], v[1], room.z + v[2])
            add = sum(gain(light, p, before) for light in these)
            if not add:
                continue
            light8 = max(0, min(255, round((before + add) * 8)))
            if light8 == round(before * 8):
                continue
            touched.add((r, i))
            k = min(31, (light8 + 4) >> 3)
            room.vertices[i] = (*v[:3], (v[3] & 0x8000) | k << 10 | k << 5 | k)
            if same:
                theirs[i] = (*theirs[i][:3], light8)
            moved += 1
    print(f"{lvl.name}: {len(lights)} hand-placed lights move {moved} room corners (saturn/lights/{lvl.name}.json)")
    return touched
