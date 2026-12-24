"""The VDP2 floor's and ceiling's cells and palettes on hue rows (tools/planepack.py write_art, HUE).

Its light multiplies, so one set of 16 colours serves at every light, brighter or darker as a whole: a palette
is a set at a light. A palette a texture and light, as the additive light needs, leaves two or three lights a
texture of the palettes the hue rows leave. Three things make them go further:

    textures share a set: their colours are much alike, and 16 chosen among all of them come within a few
        of 255 of each; the fewer sets, the more lights each has;
    a picture may be drawn from its set at lights between two palettes', a few percent brighter or darker, as
        many times as the cells have room for;
    the room left goes to tiles with the light across them drawn in, where it slopes the most.

    art = build(tiles, pictures, colours, palettes, room)

tiles: {key: (texture, turned, column, row, flip_h, flip_v, (light at its four corners as the map has them:
near left, near right, far right, far left))}, a tile 16 x 16 texels; pictures: {(texture, turned): 64 x 64 colour
numbers}; colours: {texture: 16 RGB 555}; room: how many tiles' cells. A light of BASE leaves a colour as it is.
art.palettes: 16 longs each, 0x00BBGGRR; art.cells: 16 x 16 arrays; art.of: {key: (palette, cell)}.
"""
import itertools
import math

import numpy as np

BASE = 13
TILE = 16
LUMA = np.array([3.0, 4.0, 2.0]) / 9
SHARED = 16             # a set's colours (number 0 is a colour like the rest: the plane isn't transparent there)
NOISE = 0.15            # a texel's own colour error against a whole tile's light: the eye takes in the light
VARIANTS = 6            # the most lights a picture is drawn at within a palette's
SLOPE_STEP = 0.05       # a drawn-in light's corners, rounded so (of the light's logarithm)
REACH = 0.18            # the light a set is chosen to reach past its variants', for the drawn-in ones
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])


def rgb(colours):
    return np.array([[(c >> s & 31) * 8 for s in (0, 5, 10)] for c in colours], float)


def apart(a, b):
    return (((a[:, None] - b[None]) ** 2) * LUMA).sum(2)


def choose(x, w, count, rounds=30):
    """count colours for the colours x weighted w: seeded where the error left is most, then k-means; and the
    mean square error."""
    w = w + 1e-9
    at = [x[(w * (x @ LUMA)).argmax()]]
    while len(at) < count:
        at.append(x[(apart(x, np.array(at)).min(1) * w).argmax()])
    at = np.array(at)
    for _ in range(rounds):
        near = apart(x, at).argmin(1)
        for i in range(count):
            m = near == i
            if m.any():
                at[i] = (x[m] * w[m][:, None]).sum(0) / w[m].sum()
    return at, float((apart(x, at).min(1) * w).sum() / w.sum())


def spread(lights, count, variants):
    """count palettes' lights (logarithms) for these, each drawn at variants evenly between two: the mean square
    of what is left, the palettes', the step between two."""
    lo, hi = lights.min(), lights.max()
    best = None
    for a, b in itertools.product(np.linspace(0, .3, 7), repeat=2):
        low, high = lo + a * (hi - lo), hi - b * (hi - lo)
        step = max((high - low) / (count * variants), 1e-6)
        at = low + (np.arange(count * variants) + .5) * step
        left = float((np.abs(lights[:, None] - at[None]).min(1) ** 2).mean())
        if best is None or left < best[0]:
            best = left, low + (np.arange(count) + .5) * step * variants, step * variants
    if variants == 1:       # nothing between them: wherever they serve best
        at = best[1].copy()
        for _ in range(25):
            near = np.abs(lights[:, None] - at[None]).argmin(1)
            at = np.array([lights[near == i].mean() if (near == i).any() else at[i] for i in range(count)])
        left = float((np.abs(lights[:, None] - at[None]).min(1) ** 2).mean())
        if left < best[0]:
            best = left, at, best[2]
    return best


def between(step, variants):
    """The variants' lights about a palette's."""
    return (np.arange(variants) + .5) / variants * step - step / 2


class Sharing:
    """What sets of textures sharing colours cost, by palettes and variants."""

    def __init__(self, tiles, pictures, colours, palettes, room):
        self.palettes, self.room = palettes, room
        self.lights, self.tiles_of = {}, {}
        for tex, turned, col, row, _, _, corners in tiles.values():
            self.lights.setdefault(tex, []).append(math.log(max(sum(corners) / 4, .5) / BASE))
            self.tiles_of.setdefault(tex, set()).add((turned, col, row))
        self.lights = {t: np.array(v) for t, v in self.lights.items()}
        self.colours = {t: rgb(colours[t]) for t in self.lights}
        self.weights = {}
        for t in self.lights:
            w = np.bincount(np.concatenate([p.ravel() for (tex, _), p in pictures.items() if tex == t]), minlength=16)
            self.weights[t] = w / max(w.sum(), 1)
        self.luma = {t: float(self.weights[t] @ self.colours[t] @ LUMA) for t in self.lights}
        self.kept = {}

    def set_of(self, group, at):
        """The group's 16 colours for its pictures at these lights, and their error."""
        key = group, tuple(np.round(at, 2))
        if key not in self.kept:
            reach = [(v, 1.0) for v in at] + [(min(at) - REACH, .2), (max(at) + REACH, .2)]
            x = np.concatenate([self.colours[t] * math.exp(v) for t in group for v, _ in reach])
            w = np.concatenate([self.weights[t] * len(self.lights[t]) * k for t in group for _, k in reach])
            self.kept[key] = choose(x[w > 0], w[w > 0], SHARED)
        return self.kept[key]

    def cost(self, group, palettes, variants):
        key = group, palettes, variants
        if key not in self.kept:
            lights = np.concatenate([self.lights[t] for t in group])
            left, _, step = spread(lights, palettes, variants)
            noise = self.set_of(group, between(step, variants))[1]
            self.kept[key] = sum((left * self.luma[t] ** 2 + NOISE * noise) * np.exp(2 * self.lights[t]).sum() for t in group)
        return self.kept[key]

    def share_out(self, groups):
        """The palettes and variants each group is given, one at a time to where it helps the most."""
        if len(groups) > self.palettes:
            return math.inf, None, None
        n, v = {g: 1 for g in groups}, {g: 1 for g in groups}
        size = {g: sum(len(self.tiles_of[t]) for t in g) for g in groups}
        gain = lambda g: self.cost(g, n[g], v[g]) - self.cost(g, n[g] + 1, v[g])
        for _ in range(self.palettes - len(groups)):
            n[max(groups, key=gain)] += 1
        used = sum(size.values())
        while True:
            more = [((self.cost(g, n[g], v[g]) - self.cost(g, n[g], k)) / (size[g] * (k - v[g])), g, k)
                    for g in groups for k in (v[g] + 1, v[g] + 2) if k <= VARIANTS and used + size[g] * (k - v[g]) <= self.room]
            if not more or max(more)[0] <= 0:
                break
            _, g, k = max(more)
            used += size[g] * (k - v[g])
            v[g] = k
        for _ in range(self.palettes):      # with the variants known, a palette from one to another
            moves = [(gain(b) - (self.cost(a, n[a] - 1, v[a]) - self.cost(a, n[a], v[a])), a, b)
                     for a in groups for b in groups if a != b and n[a] > 1]
            if not moves or max(moves)[0] <= 0:
                break
            _, a, b = max(moves)
            n[a], n[b] = n[a] - 1, n[b] + 1
        return sum(self.cost(g, n[g], v[g]) for g in groups), n, v

    def best(self):
        """The groups, two joined at a time, where the whole costs least: {group: (palettes, variants)}."""
        groups = [(t,) for t in sorted(self.lights)]
        found = self.share_out(groups)
        while len(groups) > 1:
            joined = [[g for g in groups if g not in pair] + [tuple(sorted(pair[0] + pair[1]))]
                      for pair in itertools.combinations(groups, 2)]
            shares = [self.share_out(j) for j in joined]
            i = min(range(len(joined)), key=lambda i: (shares[i][0], i))
            if shares[i][0] == math.inf:    # more groups than palettes yet: the two nearest in colour
                i = min(range(len(joined)), key=lambda i: self.cost(joined[i][-1], 1, 1))
            groups = joined[i]
            if shares[i][0] < found[0]:
                found = shares[i]
        return {g: (found[1][g], found[2][g]) for g in found[1]}


class Art:
    pass


def build(tiles, pictures, colours, palettes, room):
    sharing = Sharing(tiles, pictures, colours, palettes, room)
    art = Art()
    art.palettes, art.cells, art.of, art.groups = [], [], {}, sharing.best()
    numbers = {}

    def cell(texels):
        key = texels.tobytes()
        if key not in numbers:
            numbers[key] = len(art.cells)
            art.cells.append(texels)
        return numbers[key]

    group_of, first, own, at_light, variants = {}, {}, {}, {}, {}
    for g, (n, v) in sorted(art.groups.items()):
        lights = np.concatenate([sharing.lights[t] for t in g])
        _, at, step = spread(lights, n, v)
        variants[g] = between(step, v)
        own[g], _ = sharing.set_of(g, variants[g])
        first[g], at_light[g] = len(art.palettes), at
        for light in at:
            c = np.minimum(np.round(own[g] * math.exp(light)), 255).astype(int)
            art.palettes.append([int(b) << 16 | int(gr) << 8 | int(r) for r, gr, b in c])
        group_of.update({t: g for t in g})

    def drawn(tex, texels, light, dither):
        """Texels (colour numbers) lit by light (a logarithm a texel), as numbers of the set."""
        g = group_of[tex]
        if dither:          # between two of the set's colours, by an ordered pattern
            light = light + (np.tile(BAYER, (4, 4)) + .5 - 8) / 16 * .12
        want = sharing.colours[tex][texels.ravel()] * np.exp(light).reshape(-1, 1)
        return apart(want, own[g]).argmin(1).reshape(TILE, TILE).astype(np.uint8)

    # each picture's variants, and the light each really has (the set's colours come a little off)
    flat = {}
    for tex, turned, col, row, *_ in tiles.values():
        for i, v in enumerate(variants[group_of[tex]]):
            key = tex, turned, col, row, i
            if key not in flat:
                texels = pictures[tex, turned][row * TILE:(row + 1) * TILE, col * TILE:(col + 1) * TILE]
                flat[key] = drawn(tex, texels, np.full((TILE, TILE), v), False)
    real = {}
    for (tex, turned) in pictures:
        if tex not in group_of:
            continue
        for i, v in enumerate(variants[group_of[tex]]):
            pairs = [(k, c) for k, c in flat.items() if k[0] == tex and k[1] == turned and k[4] == i]
            had = want = 0.0
            for k, c in pairs:
                texels = pictures[tex, turned][k[3] * TILE:(k[3] + 1) * TILE, k[2] * TILE:(k[2] + 1) * TILE]
                had += (own[group_of[tex]][c.ravel()] @ LUMA).sum()
                want += (sharing.colours[tex][texels.ravel()] @ LUMA).sum()
            real[tex, turned, i] = math.log(had / want) if had and want else v

    # every tile on the palette and variant nearest its light; what the light across it leaves
    slopes, before = {}, 0.0
    fx, fz = np.meshgrid((np.arange(TILE) + .5) / TILE, (np.arange(TILE) + .5) / TILE)
    pick = {}
    for key, (tex, turned, col, row, flip_h, flip_v, corners) in tiles.items():
        g = group_of[tex]
        light = math.log(max(sum(corners) / 4, .5) / BASE)
        _, p, i = min((abs(at + real[tex, turned, i] - light), p, i)
                      for p, at in enumerate(at_light[g]) for i in range(len(variants[g])))
        pick[key] = first[g] + p, (tex, turned, col, row, i)
        a, b, c, d = corners
        if flip_h:
            a, b, c, d = b, a, d, c
        if flip_v:
            a, b, c, d = d, c, b, a
        logs = [math.log(max(v, .5) / BASE) for v in (a, b, c, d)]
        q = min(range(len(at_light[g])), key=lambda p: abs(at_light[g][p] - (max(logs) + min(logs)) / 2))
        near = [v - at_light[g][q] for v in logs]
        worth = (sharing.luma[tex] * math.exp(light)) ** 2
        has = at_light[g][p] + real[tex, turned, i] - at_light[g][q]
        left = float(((slope(near, fx, fz) - has) ** 2).mean()) * worth
        before += left
        steps = tuple(round(v / SLOPE_STEP) for v in near)
        after = float(((slope(near, fx, fz) - slope([v * SLOPE_STEP for v in steps], fx, fz)) ** 2).mean()) * worth
        slopes.setdefault((tex, turned, col, row, steps), []).append((left - after, key, first[g] + q))

    # the tiles with the light drawn in, by what each brings, till the cells are full
    painted, gone = {}, 0.0
    order = sorted(slopes.items(), key=lambda kv: (-sum(max(v[0], 0) for v in kv[1]), kv[0]))
    count = {}
    for _, name in pick.values():
        count[name] = count.get(name, 0) + 1
    size = len(count)
    for (tex, turned, col, row, steps), users in order:
        users = [u for u in users if u[0] > 0]
        if not users:
            continue
        freed = {}
        for _, key, _ in users:
            freed[pick[key][1]] = freed.get(pick[key][1], 0) + 1
        change = 1 - sum(count[n] == k for n, k in freed.items())
        if size + change > room:
            continue
        size += change
        name = 'slope', tex, turned, col, row, steps
        for gain, key, palette in users:
            count[pick[key][1]] -= 1
            pick[key] = palette, name
            gone += gain
        count[name] = len(users)
        texels = pictures[tex, turned][row * TILE:(row + 1) * TILE, col * TILE:(col + 1) * TILE]
        painted[name] = drawn(tex, texels, slope([v * SLOPE_STEP for v in steps], fx, fz), True)
    for key, (palette, name) in pick.items():
        art.of[key] = palette, cell(painted[name] if name in painted else flat[name])
    worth = sum((sharing.luma[t] ** 2) * np.exp(2 * sharing.lights[t]).sum() for t in sharing.lights)
    art.report = (f"{len(art.palettes)} palettes for {len(sharing.lights)} textures in {len(art.groups)} sets of colours "
                  f"({', '.join(f'{len(g)} textures at {n} lights x {v}' for g, (n, v) in sorted(art.groups.items()))}), "
                  f"{len(painted)} tiles with their light drawn in; a texel's light {100 * math.sqrt(before / worth):.1f}% off "
                  f"without them, {100 * math.sqrt((before - gone) / worth):.1f}% with; {len(art.cells)} tiles of {room}")
    return art


def slope(corners, fx, fz):
    a, b, c, d = corners
    return (a * (1 - fx) + b * fx) * (1 - fz) + (d * (1 - fx) + c * fx) * fz
