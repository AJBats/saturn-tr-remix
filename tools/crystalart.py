"""The save crystal's picture: what its faces show (saturn/render.cpp
crystalShine).

PS1 TR draws the crystal with each vertex's normal, turned to the camera,
picking a texel of the screen it is drawing (SLUS_001.52 800530b8): u = 128 +
x * 127, v = 128 + y * 127, tinted by 0xff4040 (texel * colour / 128). The
Saturn's VDP1 reads no framebuffer, so each crystal has a picture in its place:
a ring of the rooms all round it, each column as a camera some way behind the
crystal sees it (_ring: 128 x 32 texels, column
c looking along x = sin, z = cos of c / 128 of a turn), tinted, in 15 colours of its own.
The game takes each face's texture from the nearest crystal's every frame as the PS1 takes it
from the screen, its columns turned with the camera, so the faces show what
lies beyond the crystal from wherever it is seen (tools/crystal_view.py shows
the PS1's beside the first way, a still view).

    bake(lvl, sources) -> [(item, texels, colours)] or None

sources: each room texture's (4-bit texels, 16 colours, ...) as
pack_level.TextureTable.sources holds them. texels: 128 x 32, a byte each
(colour 0 .. 14: 15 is VDP1's end code, which stops a face's rows; a byte, as the CPU reads it faster than half
of one), rows from the top;
colours: 16 RGB555 words.
"""
import numpy as np
from PIL import Image

import diet

WIDTH, HEIGHT = 128, 32     # the ring's texels: a turn round, and a quarter turn up and down
TINT = (0x40, 0x40, 0xFF)   # the PS1's colour: red, green, blue, 128 = as it is
VIEW = 64               # each quarter turn's view, square, its texels a side (2 x 2 to a ring texel)
NEAR = 32
TURNS = 16              # views to the ring
BACK, UP = 2048, 384    # the camera's place behind and above the crystal
WALL = 160              # ... kept this far off a wall
ROOM_DEPTH = 3          # rooms through this many portals from the crystal's
CRYSTAL = 83            # common.h ITEM_CRYSTAL


def _rgb(c):
    return ((c & 31) * 255 / 31, ((c >> 5) & 31) * 255 / 31, ((c >> 10) & 31) * 255 / 31)


def _near_rooms(lvl, start):
    seen, edge = [start], [start]
    for _ in range(ROOM_DEPTH):
        nxt = []
        for r in edge:
            for p in lvl.rooms[r].portals:
                if p[0] not in seen:
                    seen.append(p[0])
                    nxt.append(p[0])
        edge = nxt
    return seen


def _centre(lvl, item):
    model = next(m for m in lvl.models if m["type"] == CRYSTAL)
    lift = diet.keyframes(lvl, model, model["anim"])[0]["p"]
    return np.array([item["x"], item["y"] + lift[1] - 100, item["z"]], float)


def _basis(turn):
    """The view turn quarter turns round: right, down, forward (TR's y points down)."""
    a = turn * np.pi / 2
    fwd = np.round([np.sin(a), 0, np.cos(a)], 12)       # (the last bits of a sine are the processor's own)
    right = np.array([fwd[2], 0, -fwd[0]])
    return np.stack([right, np.cross(fwd, right), fwd])


def _clip_near(poly):
    """A polygon of (view xyz, uv, shade) points cut to z >= NEAR."""
    out = []
    for k in range(len(poly)):
        a, b = poly[k], poly[(k + 1) % len(poly)]
        ina, inb = a[0][2] >= NEAR, b[0][2] >= NEAR
        if ina:
            out.append(a)
        if ina != inb:
            t = (NEAR - a[0][2]) / (b[0][2] - a[0][2])
            out.append(tuple(x + (y - x) * t for x, y in zip(a, b)))
    return out


UVS = [(0, 0), (1, 0), (1, 1), (0, 1)]    # a face's corners' texture coordinates
PIXELS_AT_ONCE = 1 << 20                # the most pixels of triangles _raster weighs in one go


def _scene(lvl, sources):
    """What _render draws of the level, the same for every view: per room (or None, with no vertices) its
    vertices' positions and shades, and each face's triangles in turn, a quad's 0 1 2 then 0 2 3: their
    vertices, corners and images (-1: not drawn); and the images, the room textures' RGB texels."""
    textures, images, rooms = {}, [], []
    for room in lvl.rooms:
        if not room.vertices:
            rooms.append(None)
            continue
        pos = np.array([[room.x + v[0], v[1], room.z + v[2]] for v in room.vertices], float)
        shade = np.array([(v[3] & 31) / 16 for v in room.vertices])
        quads = np.array([q[:5] for q in room.quads], np.int64).reshape(-1, 5)
        tris = np.array([t[:4] for t in room.triangles], np.int64).reshape(-1, 4)
        halves = np.array([[0, 1, 2], [0, 2, 3]])
        verts = np.concatenate([quads[:, halves].reshape(-1, 3), tris[:, :3]])
        corner = np.concatenate([np.tile(halves, (len(quads), 1)), np.tile([[0, 1, 2]], (len(tris), 1))])
        tex = np.concatenate([np.repeat(quads[:, 4], 2), tris[:, 3]]).tolist()
        for t in sorted(set(tex)):
            if t not in textures and t < len(lvl.room_textures) and sources[t][0] is not None:
                pixels, colours = sources[t][:2]
                rt = lvl.room_textures[t]
                w, h = rt["w"] * 2, rt["h"] * 2
                nib = np.frombuffer(bytes(pixels), np.uint8)
                idx4 = np.stack([nib >> 4, nib & 15], 1).reshape(h, w)
                textures[t] = len(images)
                images.append(np.array([_rgb(c) for c in colours])[idx4])
        rooms.append((pos, shade, verts, corner, np.array([textures.get(t, -1) for t in tex], np.int64)))
    return rooms, images


def _render(scene, rooms, eye, basis):
    """A view of the rooms: each face's triangles cut to z >= NEAR (_clip_near) and drawn (_raster)."""
    drawn = []                      # per room, the triangles drawn in turn: corners' view xyz, uv, shade; image
    uvs = np.array(UVS, float)
    for ri in rooms:
        if scene[0][ri] is None:
            continue
        pos, shade, verts, corner, image = scene[0][ri]
        off = pos - eye     # (multiplied out: a matrix product's last bits are the processor's own)
        view = off[:, 0, None] * basis[:, 0] + off[:, 1, None] * basis[:, 1] + off[:, 2, None] * basis[:, 2]
        z = view[verts][..., 2]
        # a triangle wholly past NEAR is drawn as it is; one wholly nearer, not at all; the rest cut, in fans
        whole = np.flatnonzero((image >= 0) & (z >= NEAR).all(axis=1))
        part = np.flatnonzero((image >= 0) & (z >= NEAR).any(axis=1) & (z < NEAR).any(axis=1))
        fans, order = [], [whole * 4]
        for n in part:
            poly = _clip_near([(view[i], uvs[k], shade[i]) for i, k in zip(verts[n], corner[n])])
            fans += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
            order.append(n * 4 + np.arange(len(poly) - 2))
        cut = len(fans)
        room_drawn = (np.concatenate([view[verts[whole]], np.array([[p[0] for p in f] for f in fans]).reshape(cut, 3, 3)]),
                      np.concatenate([uvs[corner[whole]], np.array([[p[1] for p in f] for f in fans]).reshape(cut, 3, 2)]),
                      np.concatenate([shade[verts[whole]], np.array([[p[2] for p in f] for f in fans]).reshape(cut, 3)]),
                      np.concatenate([image[whole], image[part].repeat([len(o) for o in order[1:]]) if cut else image[:0]]))
        turn = np.argsort(np.concatenate(order), kind="stable")
        drawn.append(tuple(a[turn] for a in room_drawn))
    if not drawn:
        return np.zeros((VIEW, VIEW, 3)), np.full((VIEW, VIEW), np.inf)
    colour, depth = _raster(*(np.concatenate([d[k] for d in drawn]) for k in range(4)), scene[1])
    return colour, depth


def _raster(corners, uv, shades, image, images):
    """Triangles (view xyz, uv and shade at their three corners, n x 3 x 3, n x 3 x 2, n x 3, and their
    images) drawn into a VIEW x VIEW picture and its depths, each pixel the nearest triangle over it, of
    equals the first: as they would be drawn one at a time over a depth buffer, a pixel taken by a nearer
    one only. All at once, the arithmetic of each pixel of each triangle as drawing it alone had it."""
    colour = np.zeros((VIEW * VIEW, 3))
    depth = np.full(VIEW * VIEW, np.inf)
    if len(corners):
        image = image.astype(np.int64)
        heights = np.array([im.shape[0] for im in images])[image]
        widths = np.array([im.shape[1] for im in images])[image]
        starts = np.cumsum([0] + [im.shape[0] * im.shape[1] for im in images])[image]
        texels = np.concatenate([im.reshape(-1, 3) for im in images])
        h = VIEW / 2    # a quarter turn across: the focal length is half the view
        px = h + h * corners[..., 0] / corners[..., 2]
        py = h + h * corners[..., 1] / corners[..., 2]
        x0 = np.trunc(np.maximum(0, px.min(axis=1))).astype(np.int64)
        x1 = np.trunc(np.minimum(VIEW, px.max(axis=1) + 1)).astype(np.int64)
        y0 = np.trunc(np.maximum(0, py.min(axis=1))).astype(np.int64)
        y1 = np.trunc(np.minimum(VIEW, py.max(axis=1) + 1)).astype(np.int64)
        (ax, bx, cx), (ay, by, cy) = px.T, py.T
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        iz = 1 / corners[..., 2]
        across, down = np.maximum(x1 - x0, 0), np.maximum(y1 - y0, 0)
        ids = np.flatnonzero((x0 < x1) & (y0 < y1) & ~(np.abs(area) < 1e-9))
        sizes = across[ids] * down[ids]
        ends = np.cumsum(sizes)
        first = 0
        while first < len(ids):
            last = max(first + 1, int(np.searchsorted(ends, ends[first] - sizes[first] + PIXELS_AT_ONCE, "right")))
            chunk, counts = ids[first:last], sizes[first:last]
            first = last
            t = np.repeat(chunk, counts)
            o = np.arange(len(t)) - np.repeat(np.cumsum(counts) - counts, counts)
            col, row = x0[t] + o % across[t], y0[t] + o // across[t]
            X, Y = col + 0.5, row + 0.5
            w1 = ((X - ax[t]) * (cy[t] - ay[t]) - (Y - ay[t]) * (cx[t] - ax[t])) / area[t]
            w2 = ((bx[t] - ax[t]) * (Y - ay[t]) - (by[t] - ay[t]) * (X - ax[t])) / area[t]
            w0 = 1 - w1 - w2
            inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
            inv = w0 * iz[t, 0] + w1 * iz[t, 1] + w2 * iz[t, 2]
            z = 1 / np.where(inside, inv, 1)
            keep = inside & (z < np.inf)
            t, col, row, z, w0, w1, w2 = t[keep], col[keep], row[keep], z[keep], w0[keep], w1[keep], w2[keep]
            pw = [w0 * iz[t, 0] * z, w1 * iz[t, 1] * z, w2 * iz[t, 2] * z]
            u = 0 + pw[0] * uv[t, 0, 0] + pw[1] * uv[t, 1, 0] + pw[2] * uv[t, 2, 0]
            v = 0 + pw[0] * uv[t, 0, 1] + pw[1] * uv[t, 1, 1] + pw[2] * uv[t, 2, 1]
            s = 0 + pw[0] * shades[t, 0] + pw[1] * shades[t, 1] + pw[2] * shades[t, 2]
            tx = np.clip((u * widths[t]).astype(int), 0, widths[t] - 1)
            ty = np.clip((v * heights[t]).astype(int), 0, heights[t] - 1)
            pix = row * VIEW + col
            # of this chunk's triangles over each pixel the nearest, of equals the first; it takes the
            # pixel if it is nearer than the earlier chunks' there
            order = np.lexsort((t, z, pix))
            order = order[np.r_[True, pix[order][1:] != pix[order][:-1]]]
            order = order[z[order] < depth[pix[order]]]
            depth[pix[order]] = z[order]
            colour[pix[order]] = texels[starts[t[order]] + ty[order] * widths[t[order]] + tx[order]] * s[order, None]
    return colour.reshape(VIEW, VIEW, 3), depth.reshape(VIEW, VIEW)


def _view_depth(scene, rooms, eye, basis):
    """How far the rooms are straight ahead in a view: the nearest of its middle pixels."""
    seen = _render(scene, rooms, eye, basis)[1]
    mid = VIEW // 2
    return seen[mid - 2:mid + 2, mid - 2:mid + 2].min()


def _ring(lvl, scene, item):
    """A crystal's ring, RGB (scene: _scene's). Column c is what a camera BACK behind the crystal and looking
    along c / 128 of a turn past it sees there, as the PS1's screen shows it, so the lit walls between the camera
    and the crystal are in it too: from the crystal itself one in a dark corner sees the corner alone. Where a wall
    stands nearer behind the crystal the camera stands before it. Each of the TURNS views gives the columns about
    its middle."""
    rooms, eye = _near_rooms(lvl, item["room"]), _centre(lvl, item) - np.array([0, UP, 0])
    across = WIDTH // TURNS
    angles = ((np.arange(4 * across) + 0.5) / 4 - across / 2) * 2 * np.pi / WIDTH      # 4 samples to a column
    cols = (VIEW / 2 * (1 + np.tan(angles))).astype(int)
    strips = []
    for turn in range(TURNS):
        basis = _basis(turn * 4 / TURNS)
        behind = _view_depth(scene, rooms, eye, basis * np.array([[-1], [1], [-1]]))
        back = min(BACK, max(0, behind - WALL))
        view = _render(scene, rooms, eye - back * basis[2], basis)[0]
        strips.append(view[:, cols].reshape(HEIGHT, 2, across, 4, 3).mean((1, 3)))
    # column c looks along c / 128 of a turn: each view's middle at c = turn * across
    return np.roll(np.concatenate(strips, 1), -across // 2, 1)


def _colours(ring):
    tinted = np.clip(ring * np.array(TINT) / 128, 0, 255).astype(np.uint8)
    pic = Image.fromarray(tinted, "RGB").quantize(15, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = pic.getpalette()[:48]
    pal += [0] * (48 - len(pal))
    colours = [0x8000 | (round(pal[3 * k + 2] * 31 / 255) << 10) | (round(pal[3 * k + 1] * 31 / 255) << 5) |
               round(pal[3 * k] * 31 / 255) for k in range(16)]
    return bytes(np.asarray(pic, np.uint8).flatten()), colours, pic.convert("RGB")


def bake(lvl, sources, png=None):
    """Each crystal's ring, in the level's item order: [(item, texels,
    colours)], or None. png: a sheet of them all, to look at."""
    items = [it for it in lvl.items if it["type"] == CRYSTAL]
    if not items or not any(m["type"] == CRYSTAL for m in lvl.models):
        return None
    out, pics = [], []
    scene = _scene(lvl, sources)
    for item in items:
        texels, colours, pic = _colours(_ring(lvl, scene, item))
        out.append((item, texels, colours))
        pics.append(pic)
    if png:
        sheet = Image.new("RGB", (WIDTH * 4, HEIGHT * 4 * len(pics) + 4 * (len(pics) - 1)))
        for k, pic in enumerate(pics):
            sheet.paste(pic.resize((WIDTH * 4, HEIGHT * 4), Image.NEAREST), (0, k * (HEIGHT * 4 + 4)))
        sheet.save(png)
    return out
