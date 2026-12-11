"""lightfix.py: lights placed by hand in the curve tool (tools/levelcurves.html, Lights) to lift a level's dark
places, saved per level as saturn/lights/<LEVEL>.json and added to the room corners' light as the PlayStation's
lighting leaves it (pack_level, PS1_LIGHTING=1: the Remix set; Original keeps the retail light). OPEN_ISSUES 398.

A light: {"room", "x", "y", "z", "radius", "amount", "kind"}. A corner within the radius gains, in levels of light
(PS1_BASE its texture's own colour), amount x w with w = (1 - (d / radius)^2)^2, smooth to nothing at the edge;
"lift" scales that by how dark the corner is, max(0, 1 - light / PS1_BASE), so shadows rise and lit places stay.
Lights add, each from the corner's light before any of them; the result is held to 0 .. 31. A light reaches its
room and the rooms joined to it by an opening within its radius (and on through theirs), not rooms behind solid
walls, and the flipped map's versions of those rooms. levelcurves.html relights its view by the same rules.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 13           # planepack.PS1_BASE


def path(name):
    return os.path.join(ROOT, "saturn", "lights", name + ".json")


def load(name):
    """The level's lights, none without a file."""
    p = path(name)
    return json.load(open(p, encoding="utf-8"))["lights"] if os.path.exists(p) else []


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


def reach(boxes, light):
    """The rooms a light reaches: its own, then through every opening within its radius."""
    seen, todo = {light["room"]}, [light["room"]]
    r2 = light["radius"] ** 2
    p = (light["x"], light["y"], light["z"])
    while todo:
        for other, box in boxes.get(todo.pop(), []):
            if other not in seen and box_distance2(p, box) <= r2:
                seen.add(other)
                todo.append(other)
    return seen


def gain(light, p, before):
    """What the light adds to a corner at p of light before (levels)."""
    d2 = sum((p[k] - (light["x"], light["y"], light["z"])[k]) ** 2 for k in range(3))
    t = d2 / float(light["radius"]) ** 2
    if t >= 1:
        return 0.0
    w = (1 - t) ** 2
    if light["kind"] == "lift":
        w *= max(0.0, 1 - before / BASE)
    return light["amount"] * w


def apply(lvl, psx, lights):
    """Adds the lights to the rooms' corners: the Saturn's light (after pack_level.ps1_light) and the
    PlayStation's 8-bit one the corner fit reads (tools/cornerfit.py), kept in step."""
    if not lights:
        return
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
            k = min(31, (light8 + 4) >> 3)
            room.vertices[i] = (*v[:3], (v[3] & 0x8000) | k << 10 | k << 5 | k)
            if same:
                theirs[i] = (*theirs[i][:3], light8)
            moved += 1
    print(f"{lvl.name}: {len(lights)} hand-placed lights move {moved} room corners (saturn/lights/{lvl.name}.json)")
