"""VDP1 VRAM in every level: what fills it, and what is left for the shaded copies (OPEN_ISSUES 435).

    python -I tools/vramstudy.py layout [--levels LEVEL6,LEVEL5] [--out build/vramstudy/layout.json]

layout packs each play level as make packs the Remix set (tools/pack_level.py in this process, its
outputs to a scratch folder, the game's data untouched), with the level's texture blob followed segment
by segment as the packer adds them, then lays VDP1 VRAM out as the game does at level load:
    the frame's command list and gouraud tables, the clear texture (saturn/vram.h);
    the level's blob from VRAM_TEX_BASE (DATA/<level>.TEX): objects' textures, the room textures'
        colour tables (ROOM_TABLES each), sprites, then what the packer adds as it goes (turned copies of
        tall object textures, the diet's cards, the crystal's textures);
    the room texture cache to the end (saturn/detail.cpp detailInit): the mip pools when the level has
        mips and the full-res pool keeps DETAIL_MIN_FULL_SLOTS, the full-res pool the rest;
    taken off the top of the full-res pool at level load, as it can spare them above that floor
        (saturn/render.cpp renderLevelInit): the shimmers' 1 KB, then the shaded copies' 16 KB;
    the inventory's item textures (DATA/<level>.ITX) over the bottom of the full-res pool while it is open.

    python -I tools/vramstudy.py demand [--soak vram]

demand reads what a VRAM_STUDY soak kept of every frame (make disc BUILD=build/ps_vram REPLAY=CHAIN PERF_SOAK=1
VRAM_STUDY=1, then tools/perfsoak.py run build/ps_vram CHAIN vram): the commands in the list, the room texture
cache's slots drawn from by pool and the textures it had no slot for, the shaded copies drawn from by each CPU,
those darker than gouraud's 16 steps, those live (this frame's or the last's, not to be replaced) and the copies
refused for want of a slot. A VRAM_STUDY build gives every level the shaded copies, off the full-res pool.
"""
import argparse
import contextlib
import io
import json
import multiprocessing
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maintree  # noqa: E402
# the data a make in the main checkout uses (a worktree has none of its own)
MAIN = ROOT if os.path.exists(os.path.join(ROOT, 'external_resources', 'disc')) else maintree.MAIN
DATA = os.path.join(MAIN, 'external_resources', 'disc', 'files', 'DATA')
PSXDATA = os.path.join(MAIN, 'external_resources', 'ps1', 'files', 'files', 'PSXDATA')

PLAY_LEVELS = ['GYM', 'LEVEL1', 'LEVEL2', 'LEVEL3A', 'LEVEL3B', 'LEVEL4', 'LEVEL5', 'LEVEL6', 'LEVEL7A', 'LEVEL7B',
               'LEVEL8A', 'LEVEL8B', 'LEVEL8C', 'LEVEL10A', 'LEVEL10B', 'LEVEL10C']
NAMES = {'GYM': "Lara's home", 'LEVEL1': 'Caves', 'LEVEL2': 'Vilcabamba', 'LEVEL3A': 'Lost Valley',
         'LEVEL3B': 'Qualopec', 'LEVEL4': "St Francis' Folly", 'LEVEL5': 'Colosseum', 'LEVEL6': 'Palace Midas',
         'LEVEL7A': 'Cistern', 'LEVEL7B': 'Tihocan', 'LEVEL8A': 'Khamoon', 'LEVEL8B': 'Obelisk',
         'LEVEL8C': 'Sanctuary', 'LEVEL10A': "Natla's Mines", 'LEVEL10B': 'Atlantis', 'LEVEL10C': 'Great Pyramid'}


def header_define(path, name):
    src = open(os.path.join(ROOT, path)).read()
    m = re.search(rf'#define\s+{name}\s+(.*)', src)
    return int(eval(m.group(1).split('//')[0], {}, {}))


VRAM_BYTES = 0x80000
MAX_CMDS = header_define('saturn/vram.h', 'VRAM_MAX_CMDS')
VRAM_FRAME_CMDS = 0x60
VRAM_TEX_BASE = header_define('saturn/vram.h', 'VRAM_TEX_BASE')
SLOT = header_define('renderer/types.h', 'DETAIL_SLOT_SIZE')
FULL_SLOTS = header_define('renderer/types.h', 'DETAIL_FULL_SLOTS')
MIP_SLOTS = header_define('renderer/types.h', 'DETAIL_MIP_SLOTS')
MIN_FULL = header_define('saturn/detail.h', 'DETAIL_MIN_FULL_SLOTS')
UNIT = header_define('saturn/detail.h', 'DETAIL_UNIT')
SHIMMERS = header_define('renderer/faces.h', 'SHIMMER_VRAM_BYTES')
TABLE = 32
COPIES = 2 * 256 * TABLE        # saturn/render.cpp renderLevelInit: two caches of 256 tables
MIP_BYTES = MIP_SLOTS * (SLOT // 4 + SLOT // 16)


def pack(level):
    """The level packed as make packs the Remix set; its blob's segments in order, (what, bytes)."""
    os.environ.update(FINE_LIGHT='1', FINE_STEPS='4', PS1_PALETTE='1', PS1_LIGHTING='1', CRUNCH_LAB='0',
                      OBJECT_ART='0')
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import pack_level
    plain = pack_level.TextureTable.add_segment
    names = {'add_turned': 'turned copies of tall object textures',
             'custom': "the diet's cards", 'dynamic': "the crystal's textures"}
    firsts = ['objects\' textures', 'room textures\' colour tables', 'sprites']
    tables = []

    def add_segment(self, data):
        if not hasattr(self, 'study'):
            self.study = []
            tables.append(self)
        caller = sys._getframe(1).f_code.co_name
        what = names.get(caller) or (firsts[sum(1 for x, _ in self.study if x != 'alignment')] if caller == '__init__' else caller)
        pad = (-len(self.blob)) & 31
        if self.study and pad:
            self.study.append(('alignment', pad))
        self.study.append((what, len(data)))
        return plain(self, data)

    pack_level.TextureTable.add_segment = add_segment
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, level + '.PKD')
        sys.argv = ['pack_level.py', DATA, level, out, PSXDATA]
        with contextlib.redirect_stdout(io.StringIO()):
            pack_level.main()
        blob = os.path.getsize(os.path.join(tmp, level + '.TEX'))
        with open(os.path.join(tmp, level + '.SUB'), 'rb') as f:
            sub = f.read()
        sub = len(sub) - int.from_bytes(sub[-4:], 'big')    # without its shades' tables (planepack.shade_tables)
        items = os.path.getsize(os.path.join(tmp, level + '.ITX'))
    written = [t for t in tables if len(t.blob) == blob]
    segments = written[-1].study
    # drop_unread cuts the objects' segment to what the entries read (the diet's meshes leave some unread)
    whole = dict(segments)[firsts[0]]
    segments = [(w, blob - sum(n for x, n in segments if x != firsts[0]) if w == firsts[0] else n) for w, n in segments]
    merged = []
    for what, n in segments:
        if merged and merged[-1][0] == what:
            merged[-1] = (what, merged[-1][1] + n)
        else:
            merged.append((what, n))
    return dict(level=level, segments=merged, blob=blob, sub=sub, items=items, objects_whole=whole)


def type_names():
    """The game's object types by number (openlara/common.h's list)."""
    src = open(os.path.join(ROOT, 'openlara', 'common.h')).read()
    start = src.index('E( LARA')
    return re.findall(r'E\(\s*([A-Z0-9_]+)\s*\)', src[start:start + 20000])


def rgb555(c, see_through):
    if see_through and (c & 0x7FFF) == 0:
        return (0, 0, 0, 0)
    return ((c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31, 255)


def picture(blob, pix, w, h, lut):
    """A 4-bit texture w x h at blob offset pix in the colour table at lut, as RGBA rows."""
    import struct
    table = struct.unpack_from('>16H', blob, lut)
    colours = [rgb555(c, i == 0) for i, c in enumerate(table)]
    rows = []
    for y in range(h):
        row = []
        for x in range(0, w, 2):
            b = blob[pix + (y * w + x) // 2] if pix + (y * w + x) // 2 < len(blob) else 0
            row += [colours[b >> 4], colours[b & 15]]
        rows.append(row[:w])
    return rows


def atlas(pictures, path, scale=2, width=560):
    """Pictures (RGBA rows) side by side in shelves, each scale x, to a PNG."""
    from PIL import Image
    gap = 4
    x = y = shelf = 0
    places = []
    for rows in pictures:
        w, h = len(rows[0]) * scale, len(rows) * scale
        if x and x + w > width:
            x, y, shelf = 0, y + shelf + gap, 0
        places.append((x, y))
        x += w + gap
        shelf = max(shelf, h)
    W = max((px + len(r[0]) * scale for (px, _), r in zip(places, pictures)), default=1)
    H = y + shelf
    img = Image.new('RGBA', (max(W, 1), max(H, 1)), (0, 0, 0, 0))
    for (px, py), rows in zip(places, pictures):
        tile = Image.new('RGBA', (len(rows[0]), len(rows)))
        tile.putdata([c for row in rows for c in row])
        img.paste(tile.resize((len(rows[0]) * scale, len(rows) * scale), Image.NEAREST), (px, py))
    img.save(path)
    return img.size


# The game draws only some joints of Lara's other models (openlara/lara.h meshSwap): the weapons' hands and
# holsters, the shotgun's torso (on her back), the Uzis' head (her face firing); her special model whole in the
# Gym (tracksuit), Midas (gold) and Lost Valley (the T-rex), nowhere else.
LARA_JOINTS = ['hips', 'left thigh', 'left shin', 'left foot', 'right thigh', 'right shin', 'right foot', 'torso',
               'right upper arm', 'right forearm', 'right hand', 'left upper arm', 'left forearm', 'left hand', 'head']
SWAPPED = {'LARA_PISTOLS': {1, 4, 10, 13}, 'LARA_MAGNUMS': {1, 4, 10, 13}, 'LARA_UZIS': {1, 4, 10, 13, 14},
           'LARA_SHOTGUN': {7, 10, 13}}
SPEC_LEVELS = {'GYM', 'LEVEL6', 'LEVEL3A'}


def contents(level, out):
    """What the level's blob holds of objects' textures and sprites, by who draws them: each model, scenery
    mesh and sprite sequence with the bytes only it reads and its share of those several read, the bytes only
    meshes the game never draws read, and its textures as pictures (OUT/LEVEL/*.png, contents.json)."""
    import collections
    import hashlib
    os.environ.update(FINE_LIGHT='1', FINE_STEPS='4', PS1_PALETTE='1', PS1_LIGHTING='1', CRUNCH_LAB='0',
                      OBJECT_ART='0')
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import pack_level
    T, P = pack_level.TextureTable, pack_level.Packer
    uses = []           # (mesh index or None, entry)
    current = [None]
    packers = []

    def recorded(f):
        def g(self, *a):
            i = f(self, *a)
            uses.append((current[0], i))
            return i
        return g
    T.object, T.turned_entry = recorded(T.object), recorded(T.turned_entry)
    plain_init, plain_record, plain_records, plain_diet = P.__init__, P.mesh_record, P.mesh_records, P.diet_mesh

    def init(self, *a, **k):
        packers.append(self)
        plain_init(self, *a, **k)

    def mesh_record(self, index, mesh):
        current[0] = index
        try:
            return plain_record(self, index, mesh)
        finally:
            current[0] = None

    def mesh_records(self, simplified):
        self.study_diet = {id(dm): i for i, dm in simplified.items()}
        return plain_records(self, simplified)

    def diet_mesh(self, dm):
        current[0] = self.study_diet.get(id(dm))
        try:
            return plain_diet(self, dm)
        finally:
            current[0] = None
    P.__init__, P.mesh_record, P.mesh_records, P.diet_mesh = init, mesh_record, mesh_records, diet_mesh
    with tempfile.TemporaryDirectory() as tmp:
        sys.argv = ['pack_level.py', DATA, level, os.path.join(tmp, level + '.PKD'), PSXDATA]
        with contextlib.redirect_stdout(io.StringIO()):
            pack_level.main()
    packer = packers[-1]
    tt, lvl = packer.textures, packer.lvl
    blob = bytes(tt.blob)
    names = type_names()

    def type_name(t):
        return names[t] if t < len(names) else f'TYPE_{t}'

    # each mesh's owners (the models whose joint it is, the scenery placed with it) and whether the game draws
    # it; meshes sharing data share their record (mesh_records packs it once)
    mesh_owners = collections.defaultdict(set)
    drawn = {}
    for m in lvl.models:
        name = type_name(m['type'])
        for k in range(m['count']):
            i = m['start'] + k
            mesh_owners[i].add(('model', m['type']))
            if name == 'LARA_SPEC':
                use = level in SPEC_LEVELS
            elif name in SWAPPED:
                use = k in SWAPPED[name]
            else:
                use = True
            drawn[i] = drawn.get(i, False) or use
    for s in lvl.static_meshes:
        mesh_owners[s['mesh']].add(('static', s['id']))
        drawn[s['mesh']] = True
    same = collections.defaultdict(list)
    for i, off in enumerate(lvl.mesh_offsets):
        same[off].append(i)
    simplified = set(getattr(packer, 'study_diet', {}).values())

    def meshes_of(i):
        if i is None:
            return [None]
        return [i] if i in simplified else same[lvl.mesh_offsets[i]]

    entry_meshes = collections.defaultdict(set)
    for i, e in uses:
        entry_meshes[e] |= set(meshes_of(i))

    # the objects' segment: each byte's reading meshes
    end = tt.room_off
    readers = [set() for _ in range(end)]
    spans_of = collections.defaultdict(set)     # mesh -> its textures (pix, w, h, lut)
    texel_spans = {}
    for e, meshes in entry_meshes.items():
        srca, colr, size = tt.entries[e][:3]
        w, h = (size >> 8) * 8, size & 0xFF
        pix, lut = (srca << 3) - VRAM_TEX_BASE, (colr << 3) - VRAM_TEX_BASE
        spans = [(lut, lut + TABLE)]
        if 0 <= pix < end and w and h:
            spans.append((pix, pix + w * h // 2))
            texel_spans[(pix, w * h // 2)] = True
        for a, b in spans:
            for x in range(max(a, 0), min(b, end)):
                readers[x] |= meshes
        if w and h:
            for i in meshes:
                spans_of[i].add((pix, w, h, lut))

    def owners(meshes):
        found = set()
        for i in meshes:
            found |= mesh_owners.get(i, {('other', 0)}) if i is not None else {('other', 0)}
        return found

    rows = collections.defaultdict(lambda: dict(own=0, share=0.0, unused=0, textures={}, joints=collections.defaultdict(lambda: dict(own=0, textures={}))))
    unused_total = unread = 0
    for x in range(end):
        r = readers[x]
        if not r:
            unread += 1
            continue
        os_ = owners(r)
        never = not any(drawn.get(i, True) for i in r if i is not None)
        unused_total += never
        for o in os_:
            if len(os_) == 1:
                rows[o]['own'] += 1
            else:
                rows[o]['share'] += 1 / len(os_)
            rows[o]['unused'] += never / len(os_)
        if len(os_) == 1:
            o = next(iter(os_))
            if o[0] == 'model' and type_name(o[1]).startswith('LARA'):
                m = next(m for m in lvl.models if m['type'] == o[1])
                ks = {i - m['start'] for i in r if i is not None and 0 <= i - m['start'] < m['count']}
                if len(ks) == 1:
                    rows[o]['joints'][ks.pop()]['own'] += 1
    for i, spans in spans_of.items():
        for o in owners([i]):
            for s in spans:
                rows[o]['textures'][s] = True
            if o[0] == 'model' and type_name(o[1]).startswith('LARA'):
                m = next(m for m in lvl.models if m['type'] == o[1])
                if 0 <= i - m['start'] < m['count']:
                    for s in spans:
                        rows[o]['joints'][i - m['start']]['textures'][s] = True

    # the same picture stored twice
    seen = {}
    duplicate = 0
    copy_of = {}        # a texel block's offset -> the first block with the same texels
    drawn_copies = collections.Counter()    # identical blocks some drawn mesh reads, by content
    block_size = {}
    for (pix, n) in sorted(texel_spans):
        h = hashlib.sha1(blob[pix:pix + n]).digest()
        if h in seen:
            duplicate += n
            copy_of[pix] = seen[h]
        else:
            seen[h] = pix
        block_size[h] = n
        drawn_copies[h] += any(drawn.get(i, True) for i in readers[pix] if i is not None)
    # freed with no change on screen: what only never-drawn meshes read, and each picture stored once
    once = sum(max(c - 1, 0) * block_size[h] for h, c in drawn_copies.items())

    def copies(textures, me):
        # the bytes of these textures that repeat a block stored earlier, and whose that block is
        found, total = collections.Counter(), 0
        for pix, w, h, _ in textures:
            if pix in copy_of:
                total += w * h // 2
                for o in owners(readers[copy_of[pix]]):
                    if o != me:
                        found[type_name(o[1]) if o[0] == 'model' else f'scenery {o[1]}' if o[0] == 'static' else o[0]] += w * h // 2
        return total, [k for k, _ in found.most_common(3)]

    # the sprites' segment
    spr = tt.spr_off
    spr_len = len(lvl.sprite_tex_data)
    spr_readers = [set() for _ in range(spr_len)]
    room_sprites = collections.Counter(t for r in lvl.rooms for _, t in r.sprites)
    sprite_rows = collections.defaultdict(lambda: dict(own=0, share=0.0, textures={}))
    for stype, count, first in lvl.sprite_sequences:
        for k in range(max(count, 1)):
            if first + k >= len(lvl.sprite_textures):
                continue
            s = lvl.sprite_textures[first + k]
            pix, lut = s['tile'] * 8, s['clut'] * 8
            for a, b in ((pix, pix + s['w'] * s['h'] // 2), (lut, lut + TABLE)):
                for x in range(a, min(b, spr_len)):
                    spr_readers[x].add(stype)
            if s['w'] and s['h']:
                sprite_rows[stype]['textures'][(spr + pix, s['w'], s['h'], spr + lut)] = True
    spr_unread = 0
    for r in spr_readers:
        if not r:
            spr_unread += 1
        for t in r:
            if len(r) == 1:
                sprite_rows[t]['own'] += 1
            else:
                sprite_rows[t]['share'] += 1 / len(r)

    placed = collections.Counter(it['type'] for it in lvl.items)
    statics_placed = collections.Counter(s['mesh_id'] for r in lvl.rooms for s in r.static_meshes)
    folder = os.path.join(out, level)
    os.makedirs(folder, exist_ok=True)

    def draw(textures, file):
        pics = [picture(blob, pix, w, h, lut) for pix, w, h, lut in textures]
        return atlas(pics, os.path.join(folder, file)) if pics else (0, 0)

    out_rows = []
    for (kind, t), r in rows.items():
        name = type_name(t) if kind == 'model' else f'scenery {t}' if kind == 'static' else kind
        file = f'{kind}_{t}.png'
        size = draw(list(r['textures']), file)
        joints = []
        for k, j in sorted(r['joints'].items()):
            jf = f'{kind}_{t}_j{k}.png'
            js = draw(list(j['textures']), jf)
            m = next(m for m in lvl.models if m['type'] == t)
            joints.append(dict(joint=k, name=LARA_JOINTS[k] if k < len(LARA_JOINTS) else str(k), own=j['own'],
                               drawn=drawn.get(m['start'] + k, True), picture=jf, size=js, textures=len(j['textures'])))
        dup, dup_of = copies(list(r['textures']), (kind, t))
        out_rows.append(dict(kind=kind, type=t, name=name, own=r['own'], share=round(r['share']),
                             unused=round(r['unused']), textures=len(r['textures']), picture=file, size=size,
                             placed=placed.get(t, 0) if kind == 'model' else statics_placed.get(t, 0),
                             joints=joints, repeats=dup, repeats_of=dup_of))
    for t, r in sprite_rows.items():
        file = f'sprite_{t}.png'
        size = draw(list(r['textures']), file)
        out_rows.append(dict(kind='sprite', type=t, name=type_name(t), own=r['own'], share=round(r['share']),
                             unused=0, textures=len(r['textures']), picture=file, size=size,
                             placed=placed.get(t, 0) + room_sprites.get(t, 0), joints=[], repeats=0, repeats_of=[]))
    report = dict(level=level, objects=end, sprites=spr_len, unread=unread, sprites_unread=spr_unread,
                  never_drawn=unused_total, duplicate_texels=duplicate, stored_once_saves=once, rows=out_rows)
    json.dump(report, open(os.path.join(folder, 'contents.json'), 'w'), indent=1)
    print(f'{level}: objects {end} bytes ({unread} read by nothing, {unused_total} read only by meshes never drawn, '
          f'{duplicate} texels stored twice, {once} more freed by storing each drawn picture once), '
          f'sprites {spr_len} ({spr_unread} read by nothing), {len(out_rows)} owners')
    for r in sorted(out_rows, key=lambda r: -(r['own'] + r['share'])):
        print(f"  {r['kind']:7s} {r['name']:24s} own {r['own']:7d} + share {r['share']:6d}  never drawn {r['unused']:6d}"
              f"  {r['textures']:4d} textures  placed {r['placed']}  repeats {r['repeats']} of {r['repeats_of']}")
        for j in r['joints']:
            if j['own']:
                print(f"            {j['name']:16s} {j['own']:6d} {'drawn' if j['drawn'] else 'NEVER DRAWN'}")


def layout(p):
    """VDP1 VRAM at level load for packed level p, as the game lays it out."""
    cmds = MAX_CMDS * 32
    gouraud = MAX_CMDS * 8
    fixed = [('clipping and the first commands', VRAM_FRAME_CMDS), ('command list (1792 commands)', cmds),
             ('gouraud tables (one a command)', gouraud), ('clear texture', 32)]
    assert sum(n for _, n in fixed) == VRAM_TEX_BASE, sum(n for _, n in fixed)
    start = (VRAM_TEX_BASE + p['blob'] + 31) & ~31
    slots = (VRAM_BYTES - start) // SLOT
    full = p['sub'] // 21 * 16
    mips = full % UNIT == 0 and full // 16 * 21 == p['sub']
    mip_bytes = 0
    if mips and slots - MIP_BYTES // SLOT >= MIN_FULL:
        slots -= MIP_BYTES // SLOT
        mip_bytes = MIP_BYTES
    pool = min(slots, FULL_SLOTS)
    pool_bytes_unused = (VRAM_BYTES - start - mip_bytes) - pool * SLOT     # rounding past the last slot, or past 128
    reserved = []
    spare = max(pool - MIN_FULL, 0) * SLOT
    if spare >= SHIMMERS:
        n = -(-SHIMMERS // SLOT)
        pool -= n
        reserved.append(('shimmers', n * SLOT))
        spare = max(pool - MIN_FULL, 0) * SLOT
    copies = spare >= COPIES
    if copies:
        n = COPIES // SLOT
        pool -= n
        reserved.append(('shaded copies', COPIES))
    return dict(fixed=fixed, blob_start=VRAM_TEX_BASE, cache_start=start, mips=mip_bytes, pool_slots=pool,
                pool_rounding=pool_bytes_unused, reserved=reserved, copies=copies,
                spare_above_floor=max(pool - MIN_FULL, 0) * SLOT, items_slots=-(-p['items'] // SLOT),
                short_for_copies=0 if copies else COPIES - spare)


def one(level):
    p = pack(level)
    return dict(p, layout=layout(p))


def kb(n):
    return f'{n / 1024:6.1f}'


def report(rows):
    print(f'VDP1 VRAM, {VRAM_BYTES // 1024} KB. Fixed at the bottom: '
          f'{", ".join(f"{w} {kb(n).strip()} KB" for w, n in rows[0]["layout"]["fixed"])}; '
          f'{VRAM_TEX_BASE / 1024:.1f} KB in all.')
    whats = []
    for r in rows:
        for w, _ in r['segments']:
            if w not in whats:
                whats.append(w)
    print('\nThe level\'s blob (KB), then the room texture cache (KB) and what it can spare:')
    head = f'{"level":16s}' + ''.join(f'{w[:12]:>13s}' for w in whats) + f'{"blob":>8s}{"mips":>7s}{"pool":>11s}{"items":>7s}{"spare":>7s}  copies'
    print(head)
    for r in rows:
        seg = dict()
        for w, n in r['segments']:
            seg[w] = seg.get(w, 0) + n
        lay = r['layout']
        print(f'{NAMES[r["level"]]:16s}' + ''.join(f'{kb(seg.get(w, 0)):>13s}' for w in whats) +
              f'{kb(r["blob"]):>8s}{kb(lay["mips"]):>7s}{lay["pool_slots"]:4d} slots{-(-r["items"] // SLOT):4d} sl'
              f'{kb(lay["spare_above_floor"]):>7s}  {"yes" if lay["copies"] else "NO, " + kb(lay["short_for_copies"]).strip() + " KB short"}')


COLUMNS = ['faces', 'full', 'mip1', 'mip2', 'uploads', 'refusedFull', 'refusedMip', 'refusedQueue', 'fullSlots',
           'copiesM', 'copiesS', 'deepM', 'deepS', 'liveM', 'liveS', 'refusedM', 'refusedS',
           'refusedDeepM', 'refusedDeepS']   # saturn/render.cpp VramFrame (soaks before dc9e9e2: no refusedDeep)


def demand(name):
    """Each level's frames as a VRAM_STUDY soak kept them (tools/perfsoak.py NAME: build/perfsoak/NAME/LEVEL_vram.npy)."""
    import numpy as np
    folder = os.path.join(ROOT, 'build', 'perfsoak', name)
    out = {}
    print(f'Frame by frame, the whole chain played level by level ({folder}). Each: most, then 99.9th and 99th percentile.')
    print(f'{"level":16s}{"frames":>8s}{"commands":>17s}{"full-res slots":>19s}{"of":>4s}{"mip 1":>14s}{"mip 2":>14s}'
          f'{"refused":>10s}{"copies m":>14s}{"copies s":>14s}{"live m+s":>10s}{"deep m+s":>10s}{"refused":>16s}')
    for level in PLAY_LEVELS:
        path = os.path.join(folder, f'{level}_vram.npy')
        if not os.path.exists(path):
            continue
        a = np.load(path).astype(np.int64)
        if not len(a):
            continue
        c = {k: a[:, i] for i, k in enumerate(COLUMNS[:a.shape[1]])}

        def most(v):
            return f'{int(v.max()):5d}{int(np.percentile(v, 99.9)):5d}{int(np.percentile(v, 99)):5d}'
        refused_tex = int(c['refusedFull'].sum() + c['refusedMip'].sum() + c['refusedQueue'].sum())
        refused_copies = c['refusedM'] + c['refusedS']
        out[level] = {k: dict(most=int(v.max()), p999=float(np.percentile(v, 99.9)), p99=float(np.percentile(v, 99)),
                              mean=float(v.mean()), total=int(v.sum())) for k, v in c.items()}
        out[level]['frames'] = len(a)
        out[level]['framesCopiesRefused'] = int((refused_copies > 0).sum())
        out[level]['framesTexturesRefused'] = int(((c['refusedFull'] + c['refusedMip'] + c['refusedQueue']) > 0).sum())
        if 'refusedDeepM' in c:
            out[level]['framesDeepRefused'] = int(((c['refusedDeepM'] + c['refusedDeepS']) > 0).sum())
        print(f'{NAMES[level]:16s}{len(a):8d}  {most(c["faces"])}  {most(c["full"])}{int(c["fullSlots"].max()):4d}'
              f' {most(c["mip1"])} {most(c["mip2"])}{refused_tex:10d} {most(c["copiesM"])} {most(c["copiesS"])}'
              f'{int((c["liveM"] + c["liveS"]).max()):10d}{int((c["deepM"] + c["deepS"]).max()):10d}'
              f'{int(refused_copies.sum()):8d} in{out[level]["framesCopiesRefused"]:6d}')
    json.dump(out, open(os.path.join(folder, 'demand.json'), 'w'), indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=['layout', 'demand', 'contents'])
    ap.add_argument('--levels', default=','.join(PLAY_LEVELS))
    ap.add_argument('--out', default=os.path.join(MAIN, 'build', 'vramstudy', 'layout.json'))
    ap.add_argument('--soak', default='vram', help='demand: the soak\'s name (tools/perfsoak.py run ... NAME)')
    a = ap.parse_args()
    if a.what == 'demand':
        demand(a.soak)
        return
    if a.what == 'contents':
        for level in a.levels.split(','):
            contents(level, os.path.join(MAIN, 'build', 'vramstudy'))
        return
    levels = a.levels.split(',')
    with multiprocessing.Pool(min(8, len(levels)), maxtasksperchild=1) as pool:
        rows = pool.map(one, levels)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(rows, open(a.out, 'w'), indent=1)
    report(rows)


if __name__ == '__main__':
    main()
