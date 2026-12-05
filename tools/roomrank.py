"""A level's rooms walked from a view, for the tools that model what a view
needs (tools/roomstream.py): much as the renderer walks them (renderer/rooms.s:
portals facing the camera, each room's window the union of those it is seen
through, a portal cut by the near plane opening to the frame's edges), and
random views about a level (a place in a room, a heading, a pitch).

Portals lead to a room, never to its alternate (flip maps swap the two's
faces in place), so a walk never lists an alternate.
"""
import math

W, H = 352, 224
F = 220.0               # focal length, pixels: about the game's
VIEW_MAX = 1024 * 20    # the draw distance
VIEWS = 2000


class _Walk:
    """The rooms one view sees: each room entered again only when its window
    grew (rooms.s)."""

    def __init__(self, rooms, cam, rot):
        self.rooms, self.cam, self.rot = rooms, cam, rot
        self.clip = {}
        self.listed = set()
        self.depth = 0

    def view(self, p):
        d = [p[k] - self.cam[k] for k in range(3)]
        r = self.rot
        return [r[i][0] * d[0] + r[i][1] * d[1] + r[i][2] * d[2] for i in range(3)]

    def check(self, index, portal):
        room = self.rooms[index]
        target, n, corners = portal
        ox, oz = room.x, room.z
        c0 = (corners[0][0] + ox, corners[0][1], corners[0][2] + oz)
        if n[0] * (c0[0] - self.cam[0]) + n[1] * (c0[1] - self.cam[1]) + n[2] * (c0[2] - self.cam[2]) >= 0:
            return False
        x0, y0, x1, y1 = math.inf, math.inf, -math.inf, -math.inf
        behind = far = 0
        for c in corners:
            v = self.view((c[0] + ox, c[1], c[2] + oz))
            z = v[2]
            if z <= 0:
                behind += 1
                continue
            if z > VIEW_MAX:
                far += 1
                z = VIEW_MAX
            sx, sy = v[0] / z * F + W / 2, v[1] / z * F + H / 2
            x0, x1, y0, y1 = min(x0, sx), max(x1, sx), min(y0, sy), max(y1, sy)
        if behind == 4 or far == 4:
            return False
        if behind:
            x0, y0, x1, y1 = min(x0, 0), min(y0, 0), max(x1, W), max(y1, H)
        cx0, cy0, cx1, cy1 = self.clip[index]
        x0, y0, x1, y1 = max(x0, cx0), max(y0, cy0), min(x1, cx1), min(y1, cy1)
        if not (x0 < x1 and y0 < y1):
            return False
        nx0, ny0, nx1, ny1 = self.clip.get(target, (math.inf, math.inf, -math.inf, -math.inf))
        self.clip[target] = (min(nx0, x0), min(ny0, y0), max(nx1, x1), max(ny1, y1))
        return x0 < nx0 or y0 < ny0 or x1 > nx1 or y1 > ny1

    def visit(self, index):
        self.depth += 1
        if self.depth > 300:
            raise RecursionError    # a walk that loops: the view is dropped
        for portal in self.rooms[index].portals:
            if self.check(index, portal):
                self.visit(portal[0])
                self.listed.add(portal[0])
        self.depth -= 1

    def run(self, camera_room):
        self.clip[camera_room] = (0, 0, W, H)
        self.listed.add(camera_room)
        self.visit(camera_room)
        return self.listed


def _random_view(rng, rooms, places):
    index = rng.choice(places)
    room = rooms[index]
    x = room.x + rng.uniform(1024, (room.x_sectors - 1) * 1024)
    z = room.z + rng.uniform(1024, (room.z_sectors - 1) * 1024)
    if room.y_bottom - room.y_top > 600:
        y = rng.uniform(room.y_top + 256, room.y_bottom - 256)
    else:
        y = (room.y_top + room.y_bottom) / 2
    yaw = rng.uniform(0, 2 * math.pi)
    pitch = rng.uniform(-0.5, 0.5)
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    fwd = (sy * cp, sp, cy * cp)
    right = (cy, 0, -sy)
    down = (fwd[1] * right[2] - fwd[2] * right[1], fwd[2] * right[0] - fwd[0] * right[2],
            fwd[0] * right[1] - fwd[1] * right[0])
    if down[1] < 0:
        down = tuple(-c for c in down)
    return index, (x, y, z), (right, down, fwd)
