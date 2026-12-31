// Faces (faces.h): the commands' list, the hinted meshes' faces, the room
// faces facesroom.s leaves to C (cut by a plane, or near the camera), the
// room materials, the shadows' faces.

#include "faces.h"
#include "platform.h"
#include "hints.h"
#include "hw.h"

#include <stddef.h>
#include <string.h>

namespace render {

#define FRAME_WIDTH     352
#define FRAME_HEIGHT    gFrameHeight    // 224 or 240 lines (saturn/system.h)
#define VDP1_COORD_MIN  -1024
#define VDP1_COORD_MAX  1023
#define CLIP_FRAME      0x01
#define CLIP_LEFT       0x02
#define CLIP_RIGHT      0x04
#define CLIP_TOP        0x08
#define CLIP_BOTTOM     0x10
#define CLIP_DISCARD    0x3E
#define CLIP_EDGES      0x1E    // beyond a frame edge
#define CLIP_PLANE      0x20
#define VIEW_NEAR       64      // a corner's z behind the near plane
#define FAR_BUCKET      1280    // a corner at the far plane: VIEW_MAX_F >> FIXED_SHIFT >> OT_SHIFT
#define CMD_FLIP_H      0x0010
#define CMD_JUMP        0x1000  // JP 001: the next command is at CMDLINK
#define X_CLAMP_5(v)    ((v) < 0 ? 0 : (v) > 31 ? 31 : (v))
#define TEX_ATTR_DIR    0x0030
#define NO_GOURAUD      0xFFF80000  // w1 without its colour calculation and colour

#define FACE_TYPE_SHIFT 14
#define FACE_TYPE_MASK  15
#define FACE_TEXTURE    0x3FFF
enum { FACE_TYPE_SPRITE = 6, FACE_TYPE_FILL_S, FACE_TYPE_LINE_H, FACE_TYPE_LINE_V, FACE_TYPE_VOID = 11 };

void facesListInit(CommandList &list, Command* cmds, uint32_t (*grd)[2], int32_t first, int32_t end,
                   uint16_t* heads, uint16_t* tails, const Material* materials, const uint16_t* shadeGouraud,
                   const uint8_t* shadeLevel, ShadeCache* shade, const Sprite* sprites, int32_t lead)
{
    facesListStart(list, cmds, grd, first, end);
    list.heads = heads + lead;
    list.tails = tails + lead;
    list.materials = materials;
    list.shadeGouraud = shadeGouraud;
    list.shadeLevel = shadeLevel;
    list.shade = shade;
    list.sprites = sprites;
    memset(heads, 0, (OT_BUCKETS + 1) * sizeof(heads[0]));
    memset(tails, 0, (OT_BUCKETS + 1) * sizeof(tails[0]));
}

#ifdef DEPTH_STUDY
uint32_t gDepthStudy[MAX_CMDS][4];

static inline uint32_t* depthStudyAt(const CommandList &list, const uint32_t* cmd)
{
    return (uint32_t*)(list.study + (uintptr_t(cmd) >> 1));
}

// The face's corners' depths beside the command it is about to make at list.cmd.
static inline void depthStudy(const CommandList &list, const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    uint32_t* at = depthStudyAt(list, list.cmd);
    at[0] = (&a->xy)[1];
    at[1] = (&b->xy)[1];
    at[2] = (&c->xy)[1];
    at[3] = (&d->xy)[1];
}

// A face's command moved from one place in the list to another: its depths with it.
static inline void depthStudyMove(const CommandList &list, const uint32_t* from, const uint32_t* to)
{
    const uint32_t* a = depthStudyAt(list, from);
    uint32_t* b = depthStudyAt(list, to);
    for (int32_t i = 0; i < 4; i++) {
        b[i] = a[i];
    }
}
#endif

void facesListStart(CommandList &list, Command* cmds, uint32_t (*grd)[2], int32_t first, int32_t end)
{
#ifdef DEPTH_STUDY
    list.study = uintptr_t(gDepthStudy) - (uintptr_t(cmds) >> 1);
#endif
    list.cmd = cmds[first].w;
    list.end = cmds[end].w;
    list.grd = grd[first];
    list.link = facesLink(first);
    list.grdLink = ((VRAM_GOURAUD_BASE >> 3) + first) << 16;
    list.voidX0 = list.voidY0 = 0x7FFF;
    list.voidX1 = list.voidY1 = -1;
    list.voidArea = 0;
}

static inline const Vertex* corner(const Vertex* vertices, uint32_t offset)
{
    return (const Vertex*)((const uint8_t*)vertices + offset);
}

static inline bool backface(const Vertex* a, const Vertex* b, const Vertex* c)
{
    return (b->x - a->x) * (c->y - a->y) <= (c->x - a->x) * (b->y - a->y);
}

// Wholly beyond a frame edge, or a corner behind the near plane.
static inline bool culled(uint32_t clipAnd, uint32_t clipOr)
{
    return (clipAnd & CLIP_DISCARD) || (clipOr & CLIP_PLANE);
}

// A mesh face's fate (facesmesh.s CULL, .Lvoid) unless its mesh lies inside:
// left wholly beyond a frame edge or with a corner behind the near plane;
// filled behind everything where a plane cuts it otherwise (the far plane);
// else drawn.
enum MeshFace { MESH_FACE_LEFT, MESH_FACE_DRAWN, MESH_FACE_VOID };

static inline MeshFace meshFace(const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    if (a->clip & b->clip & c->clip & d->clip & CLIP_EDGES)
        return MESH_FACE_LEFT;
    if (!((a->clip | b->clip | c->clip | d->clip) & CLIP_PLANE))
        return MESH_FACE_DRAWN;
    bool near = a->z <= VIEW_NEAR || b->z <= VIEW_NEAR || c->z <= VIEW_NEAR || d->z <= VIEW_NEAR;
    return near ? MESH_FACE_LEFT : MESH_FACE_VOID;
}

// A parallelogram triangle's fourth corner, x + y - v0 (its z y's), for its
// fill (facesmesh.s .LtriVoid).
static inline Vertex fourthCorner(const Vertex* v0, const Vertex* x, const Vertex* y)
{
    Vertex v = *y;
    v.x = int16_t(x->x + y->x - v0->x);
    v.y = int16_t(x->y + y->y - v0->y);
    return v;
}

static inline int32_t offFrame(const Vertex* v)
{
    int32_t x = v->x, y = v->y;
    int32_t off = 0;
    if (x < 0) {
        off -= x;
    } else if (x > FRAME_WIDTH) {
        off += x - FRAME_WIDTH;
    }
    if (y < 0) {
        off -= y;
    } else if (y > FRAME_HEIGHT) {
        off += y - FRAME_HEIGHT;
    }
    return off;
}

static inline int32_t coord(int32_t v)
{
    return v < VDP1_COORD_MIN ? VDP1_COORD_MIN : v > VDP1_COORD_MAX ? VDP1_COORD_MAX : v;
}

static inline uint32_t pair(int32_t hi, int32_t lo)
{
    return (uint32_t(hi) << 16) | (lo & 0xFFFF);
}

static inline int32_t max(int32_t a, int32_t b)
{
    return a > b ? a : b;
}

static inline int32_t min(int32_t a, int32_t b)
{
    return a < b ? a : b;
}

// The list's command at link (its VDP1 place / 8): its words.
static inline uint32_t* commandAt(const CommandList &list, uint32_t link)
{
    return list.cmd - (list.link - link) * 2;
}

// The command at list.cmd on to the end of bucket depth's chain (w0 its
// control word, jumping to CMDLINK: nothing yet), so that a bucket's faces are
// drawn in the order made; and the list on to the next.
static inline void linked(CommandList &list, uint32_t w0, int32_t depth)
{
    uint32_t last = list.tails[depth];
    list.cmd[0] = w0;
    list.cmd[7] = list.grdLink;
    list.tails[depth] = list.link;
    if (last) {
        commandAt(list, last)[0] |= list.link;
    } else {
        list.heads[depth] = list.link;
    }
    list.cmd += 8;
    list.grd += 2;
    list.link += sizeof(Command) >> 3;
    list.grdLink += 1 << 16;
}

// A shaded copy of the colour table of w1 for gouraud value g, in the
// list's cache (flush.s .LshadeTable): its address / 8, or 0.
static uint32_t shadedCopy(ShadeCache* cache, uint32_t w1, uint32_t g)
{
    uint32_t table = w1 & 0xFFFF;
    uint32_t key = (table << 15) | g;
    uint32_t slot = ((g << 3) ^ (table >> 2)) & 0xFE;     // tables lie 32 bytes apart: by table / 32
    if (cache->keys[slot] != key)
    {
        slot ^= 1;
        if (cache->keys[slot] != key)
            return cache->miss(cache, key, slot);
    }
    cache->frames[slot] = cache->frame;
    return cache->copies + slot * (SHADE_TABLE_SIZE >> 3);
}

ShadeRebase gShadeRebase asm("_gShadeRebase");
#ifdef DEEP_STATS
// [cache master 0, slave 1][deep faces, one shade, a copy for k, gouraud alone, spare x 4]
extern "C" { volatile uint32_t gDeepModes[2][4]; volatile uint32_t gDeepStats[2][8]; const ShadeCache* gStatMaster; volatile uint32_t gDeepOver[2][32]; volatile uint32_t gDeepLog[2][129][6]; }
#endif
#ifndef FINE_LIGHT
uint16_t gRebaseClasses[REBASE_CLASSES][ROOM_SHADES];
#endif
#ifdef FINE_COMPACT
int8_t gRebaseCompact[REBASE_CLASSES][128];
static uint16_t gConv[66];      // steps off -18 .. 47

static inline int8_t stepsOf(uint32_t e)
{
    return int8_t((e & SHADE_DEEP) ? int32_t(e & 31) : 16 - int32_t(e & 31));
}

void facesCompactInit(int32_t classes)
{
    for (int32_t d = -18; d <= 47; d++) {
        gConv[d + 18] = d > 16 ? SHADE_DEEP | min(d, 31) : uint32_t(16 - max(d, -15)) * 1057;
    }
    for (int32_t c = 0; c < classes; c++)
    {
        for (int32_t s = 0; s < 128; s++) {
            gRebaseCompact[c][s] = stepsOf(gShadeRebase.classes[c * ROOM_SHADES + 128 + s]);
        }
    }
}
#endif
#ifdef FINE_LIGHT
// A near face's corners and the middles between them by the steps they take off, + 16, in quarters: the
// pieces draw what the whole face would.
extern "C" { uint16_t gStepShades[256]; }

static inline uint32_t stepCode(uint32_t e)
{
    return (e & SHADE_DEEP) ? 64 + 4 * (e & 31) : 128 - 4 * (e & 31);
}

void facesStepShades()
{
    for (int32_t c = 0; c < 256; c++)
    {
        const int32_t d = ((c + 2) >> 2) - 16;
        gStepShades[c] = d > 16 ? SHADE_DEEP | min(d, 31) : uint32_t(16 - max(d, -15)) * 1057;
    }
}
#endif
uint8_t gRebaseClassOf[REBASE_SLOTS];
const uint16_t* gRebaseShadeOf[REBASE_TEXTURES];
#ifdef HUE_ROWS

// Hue rows (faces.h HueShading). A step code is 4 x the coarse entries a light lies below light 1.1^10
// (in units of the light that leaves a colour table as it is, PS1_BASE 13): HUE_CODE0 the neutral
// light, 255 black. Each shade's is the level's (tools/huerows.py step_codes, its light curve).
const uint8_t gHueStrengths[HUE_STRENGTHS] = { 32, 22, 15, 10, 7, 5, 3, 2 };
#define HUE_CODE0   40
#define HUE_WHOLE   8           // strength 0's blue: priority register 2 for 1, not mixed
#define HUE_FINE    456         // a quarter coarse entry in fine ones, of 1024: log 1.1 / log 1.055 / 4
static const int16_t kHueStrengthCodes[HUE_STRENGTHS] = { 0, -16, -32, -49, -64, -78, -99, -116 };     // 4 log1.1(s / 32)
static_assert(ROOM_SHADES == 128, "tools/huerows.py ROOM_SHADES: a shade a quarter of a level");
HueShading gHue asm("_gHue");

// A row's words for the n shades or codes whose step codes code gives.
template <class CodeOf> static void hueRow(HueRow* row, int32_t r, int32_t n, uint32_t fine, CodeOf code)
{
    const int32_t b = r ? r - 1 : 0;
    uint16_t* words = (uint16_t*)(row + 1);
    row->delta = fine;
    row->next = r + 1 < HUE_ROWS_EACH ? uint32_t(HUE_ROW_BYTES(n)) : 0;
    row->fine = uint32_t(sizeof(HueRow) + n * 2);
    for (int32_t k = 0; k <= HUE_REACH; k++) {
        row->limit[k] = 0;
    }
    for (int32_t i = 0; i < n; i++)
    {
        // the entries from the strength's light to the code's, rounded; black stays black
        const int32_t c = code(i), q = HUE_CODE0 - c - kHueStrengthCodes[b];
        const uint32_t rest = uint32_t(16 + (b ? b : HUE_WHOLE)) << 10 | 16 << 5;
        const int32_t steps = ((q * HUE_FINE + 512 + (1024 << 10)) >> 10) - 1024;
        words[i] = uint16_t(rest | (c == HUE_CODES - 1 ? 0 : max(0, min(31, 16 + ((q + 2 + 1024) >> 2) - 256))));
        words[n + i] = uint16_t(rest | max(0, min(31, 16 + steps)));
        for (int32_t k = 0; k <= HUE_REACH; k++)
        {
            if (c != HUE_CODES - 1 && 16 + steps >= HUE_LEAST_RED(k)) {
                row->limit[k] = uint8_t(i);
            }
        }
    }
}

LEVEL_START void facesHueInit(uint8_t* memory, const uint8_t* levelCodes, uint32_t rgb, uint32_t fine)
{
    if (!memory)
    {
        gHue = HueShading{};
        return;
    }
    uint8_t* byCode = memory;
    uint8_t* byShade = byCode + HUE_ROWS_EACH * HUE_ROW_BYTES(HUE_CODES);
    uint32_t* codeHeader = (uint32_t*)(byShade + HUE_ROWS_EACH * HUE_ROW_BYTES(ROOM_SHADES));
    const HueRow** codeRows = (const HueRow**)(codeHeader + HUE_HEADER);
    uint32_t* shadeHeader = (uint32_t*)(codeRows + HUE_CODES);
    const HueRow** shadeRows = (const HueRow**)(shadeHeader + HUE_HEADER);
    uint8_t* codes = (uint8_t*)(shadeRows + ROOM_SHADES);
    for (int32_t s = 0; s < ROOM_SHADES; s++) {
        codes[s] = levelCodes[s];
    }
    for (int32_t r = 0; r < HUE_ROWS_EACH; r++)
    {
        hueRow((HueRow*)(byCode + r * HUE_ROW_BYTES(HUE_CODES)), r, HUE_CODES, fine, [](int32_t c) { return c; });
        hueRow((HueRow*)(byShade + r * HUE_ROW_BYTES(ROOM_SHADES)), r, ROOM_SHADES, fine,
               [codes](int32_t s) { return int32_t(codes[s]); });
    }
    // the weakest strength no darker than the code's light (the brightest: the first)
    const auto rowOf = [](int32_t c)
    {
        int32_t b = 0;
        while (b + 1 < HUE_STRENGTHS && kHueStrengthCodes[b + 1] >= HUE_CODE0 - c) {
            b++;
        }
        return c < HUE_CODE0 ? 0 : b + 1;
    };
    for (int32_t c = 0; c < HUE_CODES; c++) {
        codeRows[c] = (const HueRow*)(byCode + rowOf(c) * HUE_ROW_BYTES(HUE_CODES));
    }
    for (int32_t s = 0; s < ROOM_SHADES; s++) {
        shadeRows[s] = (const HueRow*)(byShade + rowOf(codes[s]) * HUE_ROW_BYTES(ROOM_SHADES));
    }
    codeHeader[0] = shadeHeader[0] = rgb;
    gHue.byShade = shadeRows;
    gHue.code = codes;
    gHue.byCode = codeRows;
}
#endif
uint8_t gRebasePicks[REBASE_CLASSES][REBASE_PICKS] asm("_gRebasePicks");

// A room face's table past 16 steps of span, by its texture.
static int32_t pickedSteps(uint32_t w1, int32_t lo, int32_t hi, int32_t k)
{
    const uint32_t slot = ((w1 & 0xFFFF) - gShadeRebase.base8) >> 2;
    if (hi - k <= 16 || slot >= gShadeRebase.slots)
        return k;
    return max(k, gRebasePicks[gShadeRebase.classOf[slot]][min(hi, 31) - 17]);
}

// A copy of w1's colour table darkened k steps (1 .. 31), in the cache: its address / 8,
// or 0. Up to 16 it is the shaded copy a grey of 16 - k makes, shared with those.
static uint32_t darkenedCopy(ShadeCache* cache, uint32_t w1, int32_t k)
{
    uint32_t table = w1 & 0xFFFF;
    uint32_t g = k <= 16 ? uint32_t(16 - k) * 1057 : 0;
    uint32_t key = k <= 16 ? (table << 15) | g : 0x80000000 | (table << 15) | uint32_t(k);
    uint32_t low = k <= 16 ? g : uint32_t(k) | 0x40;
    uint32_t slot = ((low << 3) ^ (table >> 2)) & 0xFE;
    if (cache->keys[slot] != key)
    {
        slot ^= 1;
        if (cache->keys[slot] != key)
            return cache->miss(cache, key, slot);
    }
    cache->frames[slot] = cache->frame;
    return cache->copies + slot * (SHADE_TABLE_SIZE >> 3);
}

// The steps a colour table takes for corners lo .. hi steps down: any from hi - 16 to lo draws the
// same, so 8 or 15 where one of them will do, for few copies of a table; a face that spans more than
// 16 takes its lightest corner's.
static inline int32_t tableSteps(int32_t lo, int32_t hi)
{
    int32_t least = max(0, hi - 16);
    if (least > lo)
        return max(0, lo);
    return least <= 8 && lo >= 8 ? 8 : least <= 15 && lo >= 15 ? 15 : least;
}

// The gouraud table of corners d steps down, k of them taken already.
static void shadeLeft(uint32_t* grd, const int32_t* d, int32_t k)
{
    uint32_t g[4];
    for (int32_t i = 0; i < 4; i++)
    {
        int32_t v = 16 - (d[i] - k);
        v = v < 0 ? 0 : v > 31 ? 31 : v;
        g[i] = uint32_t(v) * 1057;
    }
    grd[0] = (g[0] << 16) | g[1];
    grd[1] = (g[2] << 16) | g[3];
}

// A face whose corners d take more than gouraud's 16 steps down, as rebaseDeep's (facesmesh.s
// .Ldeep for what it can't do itself).
extern "C" __attribute__((optimize("O2"))) void rebaseDeepSteps(uint32_t* cmd, uint32_t* grd, const int32_t* steps, ShadeCache* cache)
{
    int32_t d[4], lo = 99, hi = -99;
    for (int32_t i = 0; i < 4; i++)
    {
        d[i] = steps[i];
        lo = min(lo, d[i]);
        hi = max(hi, d[i]);
    }
    uint32_t w1 = cmd[1];
    uint32_t mode = (w1 >> 16) & 0x3F;
#ifdef DEEP_STATS
    volatile uint32_t* st = gDeepStats[cache == gStatMaster ? 0 : 1];
    st[0]++;
    st[lo == hi ? 1 : hi > 16 && lo > 0 ? 2 : 3]++;
    // faces by the steps their darkest corner is left too bright
    gDeepOver[cache == gStatMaster ? 0 : 1][max(0, min(hi - max(lo, 0) - 16, 31))]++;
    if (hi - max(lo, 0) > 16)
    {
        const uint32_t cpu = cache == gStatMaster ? 0 : 1;
        volatile uint32_t* log = gDeepLog[cpu][1 + gDeepLog[cpu][0][0]++ % 128];
        log[0] = uint32_t(__builtin_return_address(0));
        log[1] = w1;
        log[2] = (uint32_t(d[0] & 255) << 24) | (uint32_t(d[1] & 255) << 16) | (uint32_t(d[2] & 255) << 8) | (d[3] & 255);
        log[3] = cmd[3];
        log[4] = cmd[5];
        log[5] = cmd[2];
    }
#endif
#ifdef DEEP_STATS
    gDeepModes[cache == gStatMaster ? 0 : 1][!(mode & PMOD_GOURAUD) ? 0 : !(mode & 0x38) ? 1 : mode != (PMOD_LUT16 | PMOD_GOURAUD) ? 2 : 3]++;
#endif
    if (!(mode & PMOD_GOURAUD))
        return;                     // its colours as they are
    if (!(mode & 0x38))
    {
        // a polygon of one colour: darkened in place
        int32_t k = lo == hi ? lo : tableSteps(lo, hi);
        uint32_t c = w1 & 0xFFFF;
        uint32_t dark = c & 0x8000;
        for (int32_t s = 0; s < 15; s += 5) {
            dark |= uint32_t(max(0, int32_t((c >> s) & 31) - k)) << s;
        }
        cmd[1] = (w1 & 0xFFFF0000) | dark;
        shadeLeft(grd, d, k);
        return;
    }
    if (mode != (PMOD_LUT16 | PMOD_GOURAUD)) {
        cache = nullptr;            // half transparent: gouraud alone
    }
    if (lo == hi && cache)
    {
        uint32_t copy = darkenedCopy(cache, w1, lo);
        if (copy)
        {
            cmd[1] = (w1 & NO_GOURAUD) | copy;
            return;
        }
    }
    int32_t k = tableSteps(lo, hi);
    k = pickedSteps(w1, lo, hi, k);
    if (k && cache)
    {
        uint32_t copy = darkenedCopy(cache, w1, k);
        // its slots are taken: any other step count that draws the same
        for (int32_t other = max(1, hi - 16); !copy && other <= lo; other++)
        {
            k = other;
            copy = darkenedCopy(cache, w1, k);
        }
        if (copy) {
            cmd[1] = (w1 & 0xFFFF0000) | copy;
        } else {
#ifdef DEEP_STATS
            st[6]++;
            if (hi - max(lo, 0) > 16)
                st[7]++;
#endif
            k = 0;
        }
    }
    else
    {
        k = 0;
    }
    shadeLeft(grd, d, k);
}

extern "C" void rebaseDeep(uint32_t* cmd, uint32_t* grd, const uint32_t* e, ShadeCache* cache)
{
    int32_t d[4];
    for (int32_t i = 0; i < 4; i++) {
        d[i] = (e[i] & SHADE_DEEP) ? int32_t(e[i] & 31) : 16 - int32_t(e[i] & 31);
    }
    rebaseDeepSteps(cmd, grd, d, cache);
}

// A room face's shades by its colour table (w1's): its texture's, or the level's.
static inline const uint16_t* roomShades(uint32_t w1)
{
    const ShadeRebase &r = gShadeRebase;
    uint32_t slot = ((w1 & 0xFFFF) - r.base8) >> 2;
    if (((w1 >> 16) & 0x3F) != (PMOD_LUT16 | PMOD_GOURAUD) || slot >= r.slots)
        return r.global;
    return r.classes + ROOM_SHADES * r.classOf[slot];
}

// Under water red loses 2 steps for every 1024 units beyond the first 1024,
// so distant things fade to teal (render.cpp waterGouraud).
static inline uint32_t waterColour(const CommandList &list, const Vertex* v)
{
#ifdef HUE_ROWS
    int32_t c = (list.shadeLevel ? list.shadeLevel : gHue.levels)[v->g >> SHADE_FINE];
#else
    int32_t c = list.shadeLevel[v->g >> SHADE_FINE];
#endif
    int32_t r = c;
    if (v->z > 1024)
    {
        int32_t fade = ((v->z - 1024) >> 10) << 1;
        r -= fade < 31 ? fade : 31;
        if (r < 0) {
            r = 0;
        }
    }
    return (c << 10) | (c << 5) | r;
}

// How a face's corners shade it (flush.s .Lgouraud on): its gouraud table, or
// a shaded copy of its colour table (w1, when shadeable) where the corners
// share a shade; a far face (one drawn with a mip level) takes their mean
// that way when they lie within 2 levels. Under water, the fading gouraud
// alone.
enum Shading { SHADE_NEAR, SHADE_FAR, SHADE_WATER };

static void shade(CommandList &list, uint32_t w1, bool shadeable, Shading shading, const uint16_t* colour,
                  const Vertex* va, const Vertex* vb, const Vertex* vc, const Vertex* vd)
{
    uint32_t a, b, c, d;
    if (shading == SHADE_WATER)
    {
        a = waterColour(list, va);
        b = waterColour(list, vb);
        c = waterColour(list, vc);
        d = waterColour(list, vd);
    }
    else
    {
        a = colour[va->g];
        b = colour[vb->g];
        c = colour[vc->g];
        d = colour[vd->g];
        if ((a | b | c | d) & SHADE_DEEP)
        {
            uint32_t e[4] = { a, b, c, d };
            if (shading == SHADE_FAR && (a & b & c & d & SHADE_DEEP)
                && max(max(a, b), max(c, d)) - min(min(a, b), min(c, d)) <= 2) {
                e[0] = e[1] = e[2] = e[3] = (a + b + c + d + 2) >> 2;   // about a level, as below
            }
            rebaseDeep(list.cmd, list.grd, e, list.shade);
            return;
        }
        bool one = a == b && a == c && a == d;
        if (shading == SHADE_FAR && list.shade)
        {
            // the shades are greys: a level each
            int32_t la = a & 31, lb = b & 31, lc = c & 31, ld = d & 31;
            if (max(max(la, lb), max(lc, ld)) - min(min(la, lb), min(lc, ld)) <= 2)
            {
                uint32_t mean = (la + lb + lc + ld + 2) >> 2;
                a = b = c = d = (mean << 10) | (mean << 5) | mean;
                one = true;
            }
        }
        if (one && shadeable && list.shade)
        {
            uint32_t copy = shadedCopy(list.shade, w1, a);
            if (copy)
            {
                list.cmd[1] = (w1 & NO_GOURAUD) | copy;
                return;
            }
        }
    }
    list.grd[0] = (a << 16) | b;
    list.grd[1] = (c << 16) | d;
}

static inline void shade(CommandList &list, const Material &m, Shading shading,
                         const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
#ifdef HUE_ROWS
    if (shading == SHADE_WATER && (m.flags & MAT_HUE_WET))
    {
        list.cmd[1] += m.flags >> 16;
    }
    else if ((m.flags & MAT_HUE) && gHue.byShade)
    {
        // facesmesh.s .LhueWords
        const uint16_t* row = (const uint16_t*)(gHue.byShade[min(min(a->g, b->g), min(c->g, d->g))] + 1);
        list.grd[0] = uint32_t(row[a->g]) << 16 | row[b->g];
        list.grd[1] = uint32_t(row[c->g]) << 16 | row[d->g];
        return;
    }
    shade(list, m.w1, m.flags & MAT_SHADEABLE, shading, gHue.byShade ? gHue.greys : list.shadeGouraud, a, b, c, d);
#else
    shade(list, m.w1, m.flags & MAT_SHADEABLE, shading, list.shadeGouraud, a, b, c, d);
#endif
}

// VDP1 draws a quad as lines from edge AD to edge BC, each ending at its
// first pixel past the frame once it has been on it: a quad further off the
// frame on its AD side is drawn as B A D C, mirrored. True when it is.
static inline bool mirrored(const Vertex* &a, const Vertex* &b, const Vertex* &c, const Vertex* &d)
{
    if (!((a->clip | b->clip | c->clip | d->clip) & CLIP_FRAME) ||
        offFrame(a) + offFrame(d) <= offFrame(b) + offFrame(c))
        return false;
    const Vertex* t = a; a = b; b = t;
    t = c; c = d; d = t;
    return true;
}

// A command in at the start of bucket depth's chain, its first word w0
// (unlinked): drawn before what the bucket holds.
static void linkCommand(CommandList &list, uint32_t* cmd, uint32_t w0, uint32_t link, int32_t depth)
{
    uint32_t head = list.heads[depth];
    cmd[0] = w0 | head;
    list.heads[depth] = link;
    if (!head) {
        list.tails[depth] = link;
    }
}

// A command back out of its bucket's chain (render.cpp faceUnlink): its
// newer neighbour, or the head, jumping past it; its newer neighbour the
// first when it was. False if the chain hasn't it: then nothing changed.
static bool unlinkCommand(CommandList &list, uint32_t link, int32_t depth)
{
    uint32_t older = commandAt(list, link)[0] & 0xFFFF;
    if (list.heads[depth] == link)
    {
        list.heads[depth] = older;
        if (!older) {
            list.tails[depth] = 0;
        }
        return true;
    }
    for (uint32_t p = list.heads[depth]; p;)
    {
        uint32_t* c = commandAt(list, p);
        uint32_t next = c[0] & 0xFFFF;
        if (next == link)
        {
            c[0] = (c[0] & 0xFFFF0000) | older;
            if (list.tails[depth] == link) {
                list.tails[depth] = p;
            }
            return true;
        }
        p = next;
    }
    return false;
}

#ifdef DEPTH_STUDY
bool facesUnlink(CommandList &list, uint32_t link, int32_t depth)
{
    return unlinkCommand(list, link, depth);
}
#endif

// A mesh's faces held (facesMeshHinted): its quads as far as the last a hint names, of quads; all of them (and its
// triangles) for a triangle or every face.
static __attribute__((noinline)) int32_t heldQuads(const HintFaces &hints, int32_t quads)
{
    int32_t last = 0;
    for (int32_t e = 0; e < hints.count; e++)
    {
        const uint32_t polygon = hints.polygons[e];
        const int32_t end = polygon & HINT_TRIANGLE ? 0xFFFF : int32_t((polygon & 0xFF) + (polygon >> HINT_RUN_SHIFT)) + 1;
        last = end > last ? end : last;
    }
    return last < quads ? last : quads;
}

// render.cpp renderMeshHinted: the mesh's faces as facesMeshAsm makes them,
// then moved by the buckets, or the faces the hints name, in their order,
// taken back out of their buckets and held. facesMeshAsm makes a command for
// each face its tests keep, in order, and a fill for each a plane cuts but on
// a level whose fills are off (FACE_VOIDS_NONE, .Lvoid): each command's face,
// its polygon and bucket, from those tests here. A command not in the bucket
// worked out stays where facesMeshAsm put it, out of the hints' order but in
// one chain alone (twice linked, VDP1 can go round a loop and never end the
// list). The game's largest mesh has 163 faces; past the limit a mesh's faces
// keep their own buckets.
#ifdef RENDER_LAB
#define MAX_MADE_FACES  512
#else
#define MAX_MADE_FACES  192
#endif
void facesMeshHinted(const FaceSet* set, const Vertex* vertices, uint32_t mode, CommandList &list,
                     const HintFaces &hints, HeldCommand* held, int32_t &count, int32_t room)
{
    struct Made
    {
        uint32_t link;
        int32_t depth;
        uint32_t polygon;
        bool taken;     // held, or a fill (which stays behind everything)
        int32_t mirrored;   // its bucket when drawn mirrored
    };
    static Made made[MAX_MADE_FACES];
    const uint32_t step = sizeof(Command) >> 3;
    uint32_t first = list.link;
    facesMeshAsm(set, vertices, mode, &list);
    uint32_t madeCount = (list.link - first) / step;

    // faces held: the commands found as far as the last quad a hint names (the rest stay where they are)
    const int32_t quads = hints.buckets || hints.hidden ? set->quads : heldQuads(hints, set->quads);

    bool inside = mode & MESH_INSIDE;
    const bool fills = *uncached(&gFacesVoidWay) != FACE_VOIDS_NONE;
    uint32_t n = 0;
    const FaceQuad* q = faceQuads(set);
    for (int32_t i = 0; i < quads && n < madeCount && n < MAX_MADE_FACES; i++, q++)
    {
        const Vertex* a = corner(vertices, q->corners[0]);
        const Vertex* b = corner(vertices, q->corners[1]);
        const Vertex* c = corner(vertices, q->corners[2]);
        const Vertex* d = corner(vertices, q->corners[3]);
        MeshFace fate = inside ? MESH_FACE_DRAWN : meshFace(a, b, c, d);
        if ((i < set->quads - set->cards && backface(a, b, c)) || fate == MESH_FACE_LEFT)
            continue;
        bool fill = fate == MESH_FACE_VOID;
        if (fill && !fills)
            continue;
        made[n] = { first + n * step, fill ? FAR_BUCKET : facesFanMesh(a, c), uint32_t(i), fill, fill ? FAR_BUCKET : facesFanMesh(b, d) };
        n++;
    }
    const FaceTriangle* t = faceTriangles(set);
    for (int32_t i = 0; quads == set->quads && i < (set->triangles & SET_TRIANGLES) && n < madeCount && n < MAX_MADE_FACES; i++, t++)
    {
        const Vertex* a = corner(vertices, t->corners[0]);
        const Vertex* b = corner(vertices, t->corners[1]);
        const Vertex* c = corner(vertices, t->corners[2]);
        MeshFace fate = inside ? MESH_FACE_DRAWN : meshFace(a, b, c, c);
        if (backface(a, b, c) || fate == MESH_FACE_LEFT)
            continue;
        bool fill = fate == MESH_FACE_VOID;
        if (fill && !fills)
            continue;
        // (a parallelogram's isn't held to the frame's edge: facesmesh.s .Lparallelogram)
        const bool whole = t->flags & TRI_PARALLELOGRAM;
        int32_t depth = fill ? FAR_BUCKET : whole ? facesFan(a, c) : facesFanMesh(a, c);
        made[n] = { first + n * step, depth, uint32_t(i) | HINT_TRIANGLE, fill, fill ? FAR_BUCKET : whole ? facesFan(b, c) : facesFanMesh(b, c) };
        n++;
    }

    if (hints.buckets || hints.hidden)
    {
        for (uint32_t k = 0; k < n; k++)
        {
            if (made[k].taken)
                continue;
            uint32_t* cmd = commandAt(list, made[k].link);
            if (!unlinkCommand(list, made[k].link, made[k].depth) && !unlinkCommand(list, made[k].link, made[k].mirrored))
                continue;
            if (hints.hidden && !(made[k].polygon & HINT_TRIANGLE))
            {
                const uint32_t half = faceQuads(set)[made[k].polygon].half, side = QUAD_SIDE(half);
                if (half & QUAD_UPRIGHT ? side && ((hints.hidden >> (side - 1) & 1) ||
                                                   ((half & QUAD_LOW) && (hints.hidden >> (MESH_HIDDEN_LOW + side - 1) & 1)))
                                        : hints.hidden & MESH_HIDDEN_TOP)
                    continue;       // left out of every bucket
            }
            linkCommand(list, cmd, cmd[0] & 0xFFFF0000, made[k].link,
                        hintsBucket(made[k].depth + hints.buckets));
        }
        return;
    }
    for (int32_t e = 0; e < hints.count; e++)
    {
        const uint32_t polygon = hints.polygons[e], first = polygon & ~HINT_RUN, run = (polygon & HINT_RUN) >> HINT_RUN_SHIFT;
        for (uint32_t k = 0; k < n && count < room; k++)
        {
            Made &f = made[k];
            if (f.taken || (polygon != HINT_EVERY && f.polygon - first > run))
                continue;
            f.taken = true;
            uint32_t* cmd = commandAt(list, f.link);
            if (!unlinkCommand(list, f.link, f.depth) && !unlinkCommand(list, f.link, f.mirrored))
                continue;
            held[count++] = { cmd, cmd[0] & 0xFFFF0000, f.link, f.depth, hints.hints[e] };
        }
    }
}

void facesLinkHeld(CommandList &list, const HeldCommand &held, int32_t depth)
{
    linkCommand(list, held.cmd, held.w0, held.link, depth);
}

// --- rooms ------------------------------------------------------------------

// A room face's flags (render.h): its texture or colour, kind, how its
// texture is cached
#define FACE_TRIANGLE       (1u << 31)
#define FACE_WATER          (1u << 30)
#define FACE_DETAIL         (1u << 29)
#define FACE_DETAIL_WHOLE   (1u << 27)
#define FACE_DETAIL_MIP2    (1u << 26)
#define FACE_DETAIL_SLOT_SHIFT  20
#define FACE_DETAIL_TURNED  (1u << 19)
#define FACE_DETAIL_MIP     (1u << 18)
#define FACE_DETAIL_QUAD_SHIFT  18
#define FACE_TYPE_F         1
#define FACE_STEPS          (1u << 22)  // a near piece: its corners' shades are step codes (FACE_STEPPED: with FACE_DETAIL_WHOLE
                                        // the bit is the slot's)
#define FACE_STEPPED(flags) (((flags) & (FACE_STEPS | FACE_DETAIL_WHOLE)) == FACE_STEPS)
#define ROOM_QUAD_FLAGS     0x00FFFFFF  // but the kept decisions
#define ROOM_FACE_KIND      0x0003FFFF  // a room face's record's texture and kind
#define FACE_UNDER_KEPT   (1u << 23)  // in its record: a wall under a floor (facesroom.s FACE_UNDER_BYTE)
#define FACE_UNDER        (1u << 28)  // ... the same in the flags it's drawn with

#define FACE_LID          (1u << 20)  // in both: such a one that is a hall's lid (OT_LID). Its texture is too small for the
                                      // cache, whose flags (FACE_DETAIL) have the bit for the slot

// The flags a room face is drawn with from its record's: its texture and kind, FACE_UNDER, FACE_LID.
static inline uint32_t roomFlags(const RoomQuad &q)
{
    return (q.flags & ROOM_FACE_KIND) | ((q.flags & FACE_UNDER_KEPT) ? FACE_UNDER | (q.flags & FACE_LID) : 0);
}
#define TEX_ATTR_AKILL      0x0001
#ifdef RENDER_LAB
#define TEX_ATTR_SPARSE     0       // the lab's lists are the original's
#else
#define TEX_ATTR_SPARSE     0x0002  // mostly see-through: left out when large
#endif

#define VIEW_FAR        20480   // VIEW_MAX_F >> FIXED_SHIFT
#define NEAR_SPLIT_DIST 2048    // quads whose corner A is nearer go the careful way
#define DETAIL_DIST     4096    // quads crossing the near plane nearer than this split 2x2

static int32_t gViewFar = VIEW_FAR; // facesFar's
extern "C" { volatile int32_t gFacesVoidWay; }
#ifdef SPLIT_TOGGLE
extern "C" { volatile int32_t gSplitsOff; }
#endif
#ifdef SLIVER_TOGGLE
extern "C" { volatile int32_t gSliversOff; }
#endif
void facesFar(int32_t far)
{
    gViewFar = far;
}

// The command words a room face's flags make (render.cpp faceMaterial); a
// texture with see-through texels that the cache missed is left out (a skip).
static void roomMaterial(const RoomTextures &t, uint32_t flags, uint32_t* w)
{
    uint32_t index = flags & FACE_TEXTURE;
    if (((flags >> FACE_TYPE_SHIFT) & FACE_TYPE_MASK) == FACE_TYPE_F)
    {
        w[0] = (CMD_POLYGON | CMD_JUMP) << 16;
        w[1] = pair(PMOD_NO_ECD_SPD | PMOD_GOURAUD, t.palette[index]);
        return;
    }
    const Texture &tex = t.textures[index];
    if (tex.srca || (flags & FACE_DETAIL))
    {
        uint32_t pmod = t.pmod | PMOD_ECD_OFF | (tex.attr & TEX_ATTR_AKILL ? 0 : PMOD_SPD_OFF);
        uint32_t srca = tex.srca;
        uint32_t colr = tex.colr;
        uint32_t size = tex.size;
        if (flags & FACE_DETAIL)
        {
            uint32_t slot = (flags >> FACE_DETAIL_SLOT_SHIFT) & 0x7F;
            if (flags & FACE_DETAIL_WHOLE)
            {
                uint32_t level = flags & FACE_DETAIL_MIP ? (flags & FACE_DETAIL_MIP2 ? 2 : 1) : 0;
                colr += level * 4;  // the level's colour table, after the texture's
                srca = level ? (t.pools[level] + (slot & 0x3F) * (DETAIL_SLOT_SIZE >> 2 * level)) >> 3
                             : (t.pools[0] + slot * DETAIL_SLOT_SIZE) >> 3;
                uint32_t width = (size >> 8) * 16 >> level;
                uint32_t height = (size & 0xFF) * 2 >> level;
                size = flags & FACE_DETAIL_TURNED ? ((height / 8) << 8) | width : ((width / 8) << 8) | height;
            }
            else
            {
                uint32_t quad = (flags >> FACE_DETAIL_QUAD_SHIFT) & 3;
                srca = (t.pools[0] + slot * DETAIL_SLOT_SIZE + quad * (size >> 8) * 4 * (size & 0xFF)) >> 3;
            }
        }
        w[0] = (CMD_DISTORTED_SPRITE | CMD_JUMP | (tex.attr & TEX_ATTR_DIR)) << 16;
        w[1] = pair(pmod, colr);
        w[2] = pair(srca, size);
        return;
    }
    if (tex.attr & TEX_ATTR_AKILL)
    {
        w[0] = (CMD_SKIP | CMD_JUMP) << 16;
        return;
    }
    w[0] = (CMD_POLYGON | CMD_JUMP) << 16;
    w[1] = pair(PMOD_NO_ECD_SPD | PMOD_GOURAUD, tex.color);
}

// A room face's command from its material in the list's next command, and its
// flags and corners (flush.s, render.cpp faceCommand): turned as its texture
// is, mirrored off the frame, shaded.
static void roomCorners(CommandList &list, uint32_t flags, const Vertex* a, const Vertex* b, const Vertex* c,
                        const Vertex* d, int32_t depth)
{
    uint32_t* w = list.cmd;
    if (w[0] & (CMD_SKIP << 16))
    {
        linked(list, w[0], depth);
        return;
    }
    const uint32_t turned = FACE_DETAIL | FACE_DETAIL_WHOLE | FACE_DETAIL_TURNED;
    if ((flags & turned) == turned)
    {
        const Vertex* s = b; b = d; d = s;      // A D C B, along the transposed texture
    }
    if (mirrored(a, b, c, d)) {
        w[0] ^= CMD_FLIP_H << 16;
    }
    w[3] = a->xy;
    w[4] = b->xy;
    w[5] = c->xy;
    w[6] = d->xy;
    // near and far alike: corners about a level take a shaded copy (facesroom.s NEAR_LEVELS, .LfarShade)
    Shading shading = flags & FACE_WATER ? SHADE_WATER : SHADE_FAR;
#ifdef HUE_ROWS
    if (gHue.byShade && shading == SHADE_WATER && !(w[1] & (PMOD_LUT16 << 16))) {
        shading = SHADE_FAR;    // its mean colour alone, a palette number: as in the dry
    }
    if (gHue.byShade && shading == SHADE_WATER) {
        w[1] = (w[1] & ~HUE_REACH) + ((const uint32_t*)gHue.byShade - HUE_HEADER)[0];    // the water's tint adds to the colours: their RGB copy
    }
    if (gHue.byShade && shading != SHADE_WATER)
    {
        // hue rows: the strength the brightest corner takes, each corner's red (facesroom.s .LhueRow)
#ifdef FINE_LIGHT
        const HueRow* const* rows = FACE_STEPPED(flags) ? gHue.byCode : gHue.byShade;
#else
        const HueRow* const* rows = gHue.byShade;
#endif
        const int32_t darkest = max(max(a->g, b->g), max(c->g, d->g));
        const int32_t brightest = min(min(a->g, b->g), min(c->g, d->g));
        const HueRow* of = rows[brightest];
        const uint16_t* row = (const uint16_t*)(of + 1);
        const bool textured = w[1] & (PMOD_LUT16 << 16);    // else its mean colour alone, on the coarse rows
        int32_t flat = textured ? 1 : -1;
        if (textured)
        {
            const int32_t reach = w[1] & HUE_REACH;
            w[1] &= ~HUE_REACH;
            const auto fineOf = [](const HueRow* r) { return (const uint16_t*)((const uint8_t*)r + r->fine); };
            const auto after = [](const HueRow* r) { return (const HueRow*)((const uint8_t*)r + r->next); };
            const HueRow* fine = of;
            while (fine && darkest > fine->limit[reach]) {
                fine = fine->next && (fineOf(after(fine))[brightest] & 31) <= HUE_FINE_RED ? after(fine) : nullptr;
            }
            if (fine)
            {
                w[1] += fine->delta;
                row = fineOf(fine);
                flat = HUE_FINE_FLAT;
            }
            else
            {
                while (of->next && (row[darkest] & 31) <= HUE_DARK_RED)
                {
                    const uint16_t* next = (const uint16_t*)(after(of) + 1);
                    if ((next[brightest] & 31) > HUE_COARSE_RED)
                        break;
                    of = after(of);
                    row = next;
                }
            }
        }
        uint32_t e[4] = { row[a->g], row[b->g], row[c->g], row[d->g] };
        if (list.shade && int32_t(max(max(e[0], e[1]), max(e[2], e[3])) - min(min(e[0], e[1]), min(e[2], e[3]))) <= flat)
        {
            // about one light: its mean, through a copy of the colour table (facesroom.s .LhueRow)
            const uint32_t mean = (e[0] + e[1] + e[2] + e[3] + 2) >> 2;
            const uint32_t copy = shadedCopy(list.shade, w[1], mean);
            if (copy) {
                w[1] = (w[1] & (0xFFFFFFFF << 19)) | copy;
            }
            e[0] = e[1] = e[2] = e[3] = mean;
        }
        list.grd[0] = e[0] << 16 | e[1];
        list.grd[1] = e[2] << 16 | e[3];
#ifdef DEPTH_STUDY
        depthStudy(list, a, b, c, d);
#endif
        linked(list, w[0], depth);
        return;
    }
#endif
    shade(list, w[1], ((w[1] >> 16) & 0x3F) == (PMOD_LUT16 | PMOD_GOURAUD), shading,
#ifdef FINE_LIGHT
          FACE_STEPPED(flags) ? gStepShades :
#endif
          roomShades(w[1]), a, b, c, d);
#ifdef DEPTH_STUDY
    depthStudy(list, a, b, c, d);
#endif
    linked(list, w[0], depth);
}

static void roomCommand(CommandList &list, const RoomTextures &t, uint32_t flags, const Vertex* a,
                        const Vertex* b, const Vertex* c, const Vertex* d, int32_t depth)
{
    if (list.cmd == list.end)
        return;
    roomMaterial(t, flags, list.cmd);
    roomCorners(list, flags, a, b, c, d, depth);
}

// A transparent fill behind everything over the corners' box on the frame,
// where a plane cuts a room's or a mesh's face away.
static void faceVoid(CommandList &list, const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    const int32_t way = *uncached(&gFacesVoidWay);
    if (list.cmd == list.end || way == FACE_VOIDS_NONE)
        return;
    int32_t x0 = max(min(min(a->x, b->x), min(c->x, d->x)), 0);
    int32_t y0 = max(min(min(a->y, b->y), min(c->y, d->y)), 0);
    int32_t x1 = min(max(max(a->x, b->x), max(c->x, d->x)), FRAME_WIDTH - 1);
    int32_t y1 = min(max(max(a->y, b->y), max(c->y, d->y)), FRAME_HEIGHT - 1);
    if (x0 <= x1 && y0 <= y1)
    {
        list.voidX0 = min(list.voidX0, x0);
        list.voidY0 = min(list.voidY0, y0);
        list.voidX1 = max(list.voidX1, x1);
        list.voidY1 = max(list.voidY1, y1);
        list.voidArea += (x1 - x0 + 1) * (y1 - y0 + 1);
    }
    if (way == FACE_VOIDS_BOXED)
        return;
    uint32_t* w = list.cmd;
    w[1] = pair(PMOD_NO_ECD_SPD, 0);
    w[3] = pair(x0, y0);
    w[4] = pair(x1, y0);
    w[5] = pair(x1, y1);
    w[6] = pair(x0, y1);
    // under whatever the far bucket holds
    w[7] = list.grdLink;
    linkCommand(list, w, (CMD_POLYGON | CMD_JUMP | (x0 > x1 || y0 > y1 ? CMD_SKIP : 0)) << 16, list.link, FAR_BUCKET);
    list.cmd += 8;
    list.grd += 2;
    list.link += sizeof(Command) >> 3;
    list.grdLink += 1 << 16;
}

static inline int32_t zMax(const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    return max(max(a->z, b->z), max(c->z, d->z));
}

static inline int32_t zMin(const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    return min(min(a->z, b->z), min(c->z, d->z));
}

// A room face's bucket: its middle's by distance, a wall under a floor (FACE_UNDER) farther by OT_UNDER, a hall's lid
// by OT_LID.
static inline int32_t roomBucket(uint32_t flags, const Vertex* a, const Vertex* b, const Vertex* c, const Vertex* d)
{
    const int32_t bucket = facesFan(a, c);
    if (!(flags & FACE_UNDER))
        return bucket;
    return (flags & (FACE_LID | FACE_DETAIL)) == FACE_LID ? min(bucket + OT_LID, OT_FAN_LIMIT) : bucket + OT_UNDER;
}

static inline int32_t span(const Vertex* a, const Vertex* b)
{
    int32_t dx = a->x - b->x, dy = a->y - b->y;
    return max(dx < 0 ? -dx : dx, dy < 0 ? -dy : dy);
}

// facesroom.s DECIDE's turn: whether a face's lines run along its texture's columns (turned), when that
// makes fewer of them (along: AD and BC's span, against across: AB and DC's). With a decision kept in the
// face's top byte (kept), the other way must save an eighth of the lines, so a face about square on the
// frame keeps its lines' direction (the texels Fast leaves out streak along them).
static inline uint32_t turnedFace(uint32_t kept, int32_t along, int32_t across)
{
    int32_t lines = along;
    if (kept & 8) {
        lines = kept & 1 ? along + (across >> 3) : along - (along >> 3);
    }
    return lines > across;
}

static inline uint32_t detailLevel(uint32_t variant)
{
    return variant < DETAIL_MIP1 || variant > DETAIL_MIP2_TURNED ? 0 : (variant - DETAIL_MIP1) / 2 + 1;
}

static inline uint32_t detailPoolStart(uint32_t level)
{
    return level ? DETAIL_FULL_SLOTS + (level - 1) * DETAIL_MIP_SLOTS : 0;
}

// The texture's slot in its level's pool for the variant, marked drawn this
// frame (taken into the cache if it hasn't it); -1 when not cached.
static int32_t cachedSlot(RoomTextures &t, const Texture &tex, uint32_t variant)
{
    uint32_t key = tex.reserved - 1;
    if (key >= DETAIL_MAX_KEYS)
        return -1;
    int32_t slot = int32_t(t.keys[variant][key]) - 1;
    if (slot < 0)
    {
        slot = t.miss(key, tex.size, variant);
        if (slot < 0)
            return -1;
    }
    t.slots[detailPoolStart(detailLevel(variant)) + slot].frame = t.frame;
    return slot;
}

// faces.s WHOLE: the face's texture whole from the cache, at mip level
// 'level' turned or not (variant: level * 2 + turned), in its flags; with no
// room at that level the next one down, and drawn in its mean colour when
// the cache misses it at all of them.
static uint32_t wholeTexture(RoomTextures &t, uint32_t flags, uint32_t variant)
{
    static const uint8_t kVariants[6] = { DETAIL_WHOLE, DETAIL_TURNED, DETAIL_MIP1, DETAIL_MIP1_TURNED,
                                          DETAIL_MIP2, DETAIL_MIP2_TURNED };
    const Texture &tex = t.textures[flags & FACE_TEXTURE];
    int32_t slot = -1;
    if (tex.reserved)
    {
        const uint32_t mips = tex.size & 7 ? 0 : tex.size & 0x010F ? 1 : 2;
        slot = cachedSlot(t, tex, kVariants[variant]);
        const uint32_t turned = variant & 1;
        const bool small = variant >= 2;
        while (slot < 0 && variant / 2 < mips)
        {
            variant += 2;
            slot = cachedSlot(t, tex, kVariants[variant]);
        }
        if (slot < 0 && small)
        {
            variant = turned;
            slot = cachedSlot(t, tex, kVariants[variant]);
        }
    }
    if (slot < 0)
        return flags;
    flags |= FACE_DETAIL | FACE_DETAIL_WHOLE | (uint32_t(slot) << FACE_DETAIL_SLOT_SHIFT);
    if (variant & 1) {
        flags |= FACE_DETAIL_TURNED;
    }
    if (variant >= 4) {
        flags |= FACE_DETAIL_MIP | FACE_DETAIL_MIP2;
    } else if (variant >= 2) {
        flags |= FACE_DETAIL_MIP;
    }
    return flags;
}

// A texture the cache can take.
static inline bool cacheable(const RoomTextures &t, uint32_t flags)
{
    const Texture &tex = t.textures[flags & FACE_TEXTURE];
    return tex.reserved && tex.reserved - 1 < DETAIL_MAX_KEYS;
}

static const int8_t kWibble[32] = {
    0, 0, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1, 0,
    0, 0, -1, -1, -1, -2, -2, -2, -2, -2, -2, -2, -1, -1, -1, 0
};

static inline int32_t dot3(const int16_t* m, int32_t x, int32_t y, int32_t z, int32_t t)
{
    return t + m[0] * x + m[1] * y + m[2] * z;
}

template <int N>
static inline int32_t asr16(int32_t v)
{
    return int16_t(uint32_t(v) >> N);
}

#ifdef RENDER_LAB

// A point in room space (vertex units times 4) projected as the room's own
// vertices are (rooms.cpp projectRoomPoint), but for the shade.
static void projectRoomPoint(const FaceRoom &room, const RoomSplit &split, int32_t vx, int32_t vy, int32_t vz,
                             Vertex* res)
{
    const int32_t zMin = 64 << 8, zMax = gViewFar << 8;
    int32_t z = dot3(room.m + 6, vx, vy, vz, room.t[2]);
    uint32_t clip = 0;
    if (z <= zMin) {
        clip = CLIP_PLANE;
        z = zMin;
    }
    if (z >= zMax) {
        clip = CLIP_PLANE;
        z = zMax;
    }
    const int32_t limit16 = 0x7FFF << 8;
    int32_t x = dot3(room.m, vx, vy, vz, room.t[0]);
    int32_t y = dot3(room.m + 3, vx, vy, vz, room.t[1]);
    x = asr16<8>(x < -limit16 ? -limit16 : x > limit16 ? limit16 : x);
    y = asr16<8>(y < -limit16 ? -limit16 : y > limit16 ? limit16 : y);
    z = uint32_t(z) >> 8;

    // render.h projectView
    uint32_t dz = uint32_t(z) >> 4;
    if (dz >= 1281) {
        dz = 1280;
    }
    int16_t dd = split.divTable[dz];
    const int32_t limit = 2047 << 12;
    int32_t px = x * dd, py = y * dd;
    int32_t sx = asr16<12>(px < -limit ? -limit : px > limit ? limit : px) + (FRAME_WIDTH >> 1);
    int32_t sy = asr16<12>(py < -limit ? -limit : py > limit ? limit : py) + (FRAME_HEIGHT >> 1);
    if (uint32_t(sx) > FRAME_WIDTH || uint32_t(sy) > FRAME_HEIGHT)
    {
        clip |= CLIP_FRAME;
        sx = coord(sx);
        sy = coord(sy);
    }
    if (sx < room.clip[0]) clip |= 0x02;
    if (sx > room.clip[2]) clip |= 0x04;
    if (sy < room.clip[1]) clip |= 0x08;
    if (sy > room.clip[3]) clip |= 0x10;
    res->clip = clip;
    res->x = sx;
    res->y = sy;
    res->z = z;

    if (room.ripple && !(clip & CLIP_FRAME))
    {
        res->x = sx + kWibble[(room.phase + sx) & 31];
        res->y = sy + kWibble[(room.phase + sy) & 31];
    }
}

// A quarter of a split quad, culled or filled where a plane cuts it.
static void roomQuarter(CommandList &list, const RoomTextures &t, uint32_t flags, const Vertex* a, const Vertex* b,
                        const Vertex* c, const Vertex* d)
{
    uint32_t clipAnd = a->clip & b->clip & c->clip & d->clip;
    if (culled(clipAnd, a->clip | b->clip | c->clip | d->clip))
    {
        if (!(clipAnd & CLIP_DISCARD)) {
            faceVoid(list, a, b, c, d);
        }
        return;
    }
    roomCommand(list, t, flags, a, b, c, d, roomBucket(flags, a, b, c, d));
}

// A quad crossing the near plane split 2x2 (rooms.cpp faceAddRoomQuadDetail),
// each quarter drawn with a quadrant of its texture, the new corners
// projected from room space: false when there's no room or no cached texture.
static bool roomSplit(const FaceRoom &room, RoomTextures &t, RoomSplit &split, CommandList &list,
                      const RoomQuad &q, const Vertex* v0, const Vertex* v1, const Vertex* v2, const Vertex* v3)
{
    if (split.top - 5 < split.bottom || list.cmd + 4 * 8 > list.end)
        return false;
    const Texture &tex = t.textures[q.flags & FACE_TEXTURE];
    int32_t slot = cachedSlot(t, tex, DETAIL_QUADS);
    if (slot < 0)
        return false;

    const RoomVertex* r[4];
    for (int32_t i = 0; i < 4; i++) {
        r[i] = room.points + q.indices[i] / sizeof(Vertex);
    }
    split.top -= 5;
    Vertex* m01 = split.vertices + split.top;
    Vertex* m12 = m01 + 1;
    Vertex* m23 = m01 + 2;
    Vertex* m30 = m01 + 3;
    Vertex* mc = m01 + 4;
    projectRoomPoint(room, split, (r[0]->x + r[1]->x) << 1, (r[0]->y + r[1]->y) << 1, (r[0]->z + r[1]->z) << 1, m01);
    projectRoomPoint(room, split, (r[1]->x + r[2]->x) << 1, (r[1]->y + r[2]->y) << 1, (r[1]->z + r[2]->z) << 1, m12);
    projectRoomPoint(room, split, (r[2]->x + r[3]->x) << 1, (r[2]->y + r[3]->y) << 1, (r[2]->z + r[3]->z) << 1, m23);
    projectRoomPoint(room, split, (r[3]->x + r[0]->x) << 1, (r[3]->y + r[0]->y) << 1, (r[3]->z + r[0]->z) << 1, m30);
    projectRoomPoint(room, split, r[0]->x + r[1]->x + r[2]->x + r[3]->x, r[0]->y + r[1]->y + r[2]->y + r[3]->y,
                     r[0]->z + r[1]->z + r[2]->z + r[3]->z, mc);
    m01->g = (v0->g + v1->g) >> 1;
    m12->g = (v1->g + v2->g) >> 1;
    m23->g = (v2->g + v3->g) >> 1;
    m30->g = (v3->g + v0->g) >> 1;
    mc->g = (v0->g + v1->g + v2->g + v3->g) >> 2;

    uint32_t flags = roomFlags(q) | room.flags | FACE_DETAIL | (uint32_t(slot) << FACE_DETAIL_SLOT_SHIFT);
    roomQuarter(list, t, flags | (0 << FACE_DETAIL_QUAD_SHIFT), v0, m01, mc, m30);
    roomQuarter(list, t, flags | (1 << FACE_DETAIL_QUAD_SHIFT), m01, v1, m12, mc);
    roomQuarter(list, t, flags | (2 << FACE_DETAIL_QUAD_SHIFT), mc, m12, v2, m23);
    roomQuarter(list, t, flags | (3 << FACE_DETAIL_QUAD_SHIFT), m30, mc, m23, v3);
    return true;
}

#else

// The camera on a room quad's front side, worked out in room space: on the
// frame, corners clamped to what VDP1 can address or held at the near plane can
// wind a quad facing the camera the wrong way round, and it would be left out.
static bool roomQuadFacing(const FaceRoom &room, const RoomQuad &q)
{
    const RoomVertex* a = room.points + q.indices[0] / sizeof(Vertex);
    const RoomVertex* b = room.points + q.indices[1] / sizeof(Vertex);
    const RoomVertex* c = room.points + q.indices[2] / sizeof(Vertex);
    int32_t e1x = b->x - a->x, e1y = b->y - a->y, e1z = b->z - a->z;
    int32_t e2x = c->x - a->x, e2y = c->y - a->y, e2z = c->z - a->z;
    // the camera's offset in units of 32: the products, under 2^17 * 2^12,
    // sum within 32 bits (hints.cpp)
    const int32_t corner[3] = { a->x << 8, a->y << 8, a->z << 8 };
    int32_t d[3];
    for (int32_t k = 0; k < 3; k++)
    {
        int32_t v = room.camera[k] - corner[k];
        v = v < -(1 << 17) ? -(1 << 17) : v > (1 << 17) ? 1 << 17 : v;
        d[k] = int16_t(v >> 5);
    }
    return (e1y * e2z - e1z * e2y) * d[0] + (e1z * e2x - e1x * e2z) * d[1] + (e1x * e2y - e1y * e2x) * d[2] < 0;
}

#endif

// A sparse texture (water's flecks, 80% or more see-through) over this many lines
// is left out: VDP1 walks the empty texels as it does the rest, so one such quad
// near the camera can take more than the rest of the frame. As facesroom.s's.
#define SPARSE_LINES    64

#ifdef RENDER_LAB

// The old path the lab's captures were taken with: a quad a plane cuts, or near
// the camera (rooms.cpp faceAddRoomQuads), split or filled where the near plane
// cuts it, else whole, turned when that makes fewer lines, at full res.
static void roomQuadCareful(const FaceRoom &room, RoomTextures &t, RoomSplit &split, CommandList &list,
                            const RoomQuad &q)
{
    const Vertex* a = corner(room.vertices, q.indices[0]);
    const Vertex* b = corner(room.vertices, q.indices[1]);
    const Vertex* c = corner(room.vertices, q.indices[2]);
    const Vertex* d = corner(room.vertices, q.indices[3]);
    uint32_t clipAnd = a->clip & b->clip & c->clip & d->clip;
    uint32_t clipOr = a->clip | b->clip | c->clip | d->clip;
    if ((clipAnd & (CLIP_DISCARD & ~CLIP_PLANE)) || ((clipAnd & CLIP_PLANE) && a->z < gViewFar))
        return;     // wholly beyond a frame edge or behind the near plane
    if (backface(a, b, c))
        return;
    uint32_t flags = roomFlags(q) | room.flags;
    const Texture &tex = t.textures[flags & FACE_TEXTURE];
    if (clipOr & CLIP_PLANE)
    {
        bool near = min(min(a->z, b->z), min(c->z, d->z)) < DETAIL_DIST;
        if (near && (tex.attr & TEX_ATTR_SPARSE))
            return;
        if (!(near && tex.reserved && roomSplit(room, t, split, list, q, a, b, c, d))) {
            faceVoid(list, a, b, c, d);
        }
        return;
    }
    int32_t along = max(span(a, d), span(b, c));
    int32_t across = max(span(a, b), span(d, c));
    if ((tex.attr & TEX_ATTR_SPARSE) && min(along, across) >= SPARSE_LINES)
        return;
    uint32_t variant = across < along;
    roomCommand(list, t, wholeTexture(t, flags, variant), a, b, c, d, roomBucket(flags, a, b, c, d));
}

#else

// --- near the camera, as the original ------------------------------------

// The original has no polygon clipping (0603fcec, 06040038, issue 263). VDP1
// lays a texture evenly across a quad, so a quad is given more corners, each
// where it truly lies: within NEAR_SPLIT, or near the camera or far off the
// frame, four quadrants of its texture; a quadrant near the camera or far off
// the frame, four tiles of it. A corner nearer than the plane is projected
// held at the plane, and only a tile with a corner behind the camera, or that
// comes out facing away, is left out; the hole that makes in the original's
// picture is filled with the tile cut to its true place (nearCut). Each piece
// sorts by its own farthest corner. Past NEAR_SPLIT a quad stays whole, the
// warp too small to see go.
// The pieces are drawn without Fast, as the original's, and so is a quad drawn
// whole within NO_FAST_NEAR: the texels it reads are the pieces' (the original
// splits to 4096; nearer, ours costs VDP1 and the slave less).
//
// facesroom.s does this itself for a quad with every corner in front of the
// plane and in reach of the frame's coordinates, from the corners' screen places
// and depths. This takes the rest, whose corners only room space can place.

#define NEAR_PLANE      80      // phd_InitWindow's
#define NO_FAST_NEAR    4096    // facesroom.s .LnearFastFar's too
#define NEAR_CODE       __attribute__((section(".text.facesnear")))   // out of the hot code's order (saturn.ld)
#define OFF_FRAME_MAX   128     // new corners are held this close to the frame
#define NEAR_TRUST      1000    // a corner's coordinates past it go to C (facesroom.s .LnearTrust)

// A piece's corner's clip flags: the frame's and edges' as a vertex's, and
#define CLIP_NEAR       0x20    // in front of the camera, nearer than the plane
#define CLIP_BEHIND     0x40    // behind it
#define CLIP_HELD       0x80    // over OFF_FRAME_MAX off the frame

#define TEX_NO_TILES    0x0101  // a texture's size: VDP1 takes widths by 8; a tile's texels must start on a byte
#define CUT_MARGIN      8       // a cut piece's sides are this far off the frame (nearCut)
#define CUT_NEAR        2       // and this near the camera

enum NearTest { NEAR_OFF, NEAR_CLEAN, NEAR_SPLIT_AGAIN, NEAR_FLIPPED };

// A piece's corner: where it lies from the camera, << 8, and as drawn.
struct NearPoint
{
    int32_t x, y, z;
    Vertex v;
};

// x, y held near the frame; clip gains what they show.
static inline void nearHold(const FaceRoom &room, int32_t &x, int32_t &y, uint32_t &clip)
{
    if (uint32_t(x) > FRAME_WIDTH || uint32_t(y) > uint32_t(FRAME_HEIGHT)) {
        clip |= CLIP_FRAME;
    }
    if (x < -OFF_FRAME_MAX)
    {
        x = -OFF_FRAME_MAX;
        clip |= CLIP_HELD;
    }
    else if (x > FRAME_WIDTH + OFF_FRAME_MAX)
    {
        x = FRAME_WIDTH + OFF_FRAME_MAX;
        clip |= CLIP_HELD;
    }
    if (y < -OFF_FRAME_MAX)
    {
        y = -OFF_FRAME_MAX;
        clip |= CLIP_HELD;
    }
    else if (y > FRAME_HEIGHT + OFF_FRAME_MAX)
    {
        y = FRAME_HEIGHT + OFF_FRAME_MAX;
        clip |= CLIP_HELD;
    }
    if (x < room.clip[0]) clip |= CLIP_LEFT;
    if (x > room.clip[2]) clip |= CLIP_RIGHT;
    if (y < room.clip[1]) clip |= CLIP_TOP;
    if (y > room.clip[3]) clip |= CLIP_BOTTOM;
}

// A corner on to the frame from where it lies (06040d58).
NEAR_CODE static void nearProject(const FaceRoom &room, const RoomSplit &split, NearPoint &p)
{
    int32_t z = p.z;
    uint32_t clip = 0;
    if (z < NEAR_PLANE << 8)
    {
        clip = z <= 0 ? CLIP_BEHIND : CLIP_NEAR;
        z = NEAR_PLANE << 8;
    }
    const int32_t limit16 = 0x7FFF << 8;
    int32_t x = asr16<8>(p.x < -limit16 ? -limit16 : p.x > limit16 ? limit16 : p.x);
    int32_t y = asr16<8>(p.y < -limit16 ? -limit16 : p.y > limit16 ? limit16 : p.y);
    z = uint32_t(z) >> 8;
    uint32_t dz = uint32_t(z) >> 4;
    int32_t dd;
    if (z < VIEW_EXACT)
    {
        volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
        divider[0] = z;         // DVSR
        divider[1] = 1 << 20;   // DVDNT: divides
        dd = divider[1];
    }
    else
    {
        dd = split.divScaled[dz >= 1281 ? 1280 : dz];   // d << 4, as the rooms' vertices take it
    }
    const int32_t limit = 2047 << 12;
    int32_t px = x * dd, py = y * dd;
    if (z >= VIEW_EXACT)
    {
        px >>= 4;
        py >>= 4;
    }
    int32_t sx = asr16<12>(px < -limit ? -limit : px > limit ? limit : px) + (FRAME_WIDTH >> 1);
    int32_t sy = asr16<12>(py < -limit ? -limit : py > limit ? limit : py) + (FRAME_HEIGHT >> 1);
    nearHold(room, sx, sy, clip);
    if (room.ripple && !(clip & CLIP_FRAME))
    {
        sx += kWibble[(room.phase + sx) & 31];
        sy += kWibble[(room.phase + sy) & 31];
    }
    p.v.x = sx;
    p.v.y = sy;
    p.v.z = z;
    p.v.clip = clip;
}

// A corner of the quad itself: as the rooms' projection left it unless nearer
// than the plane.
NEAR_CODE static void nearCorner(const FaceRoom &room, const RoomSplit &split, uint32_t index, NearPoint &p)
{
    const RoomVertex* r = room.points + index / sizeof(Vertex);
    const Vertex* v = corner(room.vertices, index);
    int32_t vx = r->x * 4, vy = r->y * 4, vz = r->z * 4;
    p.x = dot3(room.m, vx, vy, vz, room.t[0]);
    p.y = dot3(room.m + 3, vx, vy, vz, room.t[1]);
    p.z = dot3(room.m + 6, vx, vy, vz, room.t[2]);
    p.v = *v;
    if (p.z < NEAR_PLANE << 8)
    {
        nearProject(room, split, p);
        return;
    }
    int32_t x = v->x, y = v->y;
    uint32_t clip = 0;
    nearHold(room, x, y, clip);
    p.v.x = x;
    p.v.y = y;
    p.v.clip = clip;
}

static inline void nearMid(const FaceRoom &room, const RoomSplit &split, const NearPoint &a, const NearPoint &b,
                           NearPoint &m)
{
    m.x = (a.x + b.x) >> 1;
    m.y = (a.y + b.y) >> 1;
    m.z = (a.z + b.z) >> 1;
    m.v.g = (a.v.g + b.v.g) >> 1;
    nearProject(room, split, m);
}

// The four edges' midpoints and the centre (06040b08): m[0 .. 4] AB, BC, CD,
// DA, centre.
NEAR_CODE static void nearMids(const FaceRoom &room, const RoomSplit &split, const NearPoint &a, const NearPoint &b,
                     const NearPoint &c, const NearPoint &d, NearPoint* m)
{
    nearMid(room, split, a, b, m[0]);
    nearMid(room, split, b, c, m[1]);
    nearMid(room, split, c, d, m[2]);
    nearMid(room, split, d, a, m[3]);
    m[4].x = (a.x + b.x + c.x + d.x) >> 2;
    m[4].y = (a.y + b.y + c.y + d.y) >> 2;
    m[4].z = (a.z + b.z + c.z + d.z) >> 2;
    m[4].v.g = (a.v.g + b.v.g + c.v.g + d.v.g) >> 2;
    nearProject(room, split, m[4]);
}

// A corner nearer than the plane that shows where it's held: its own place is farther out, so what lies between would be
// left bare.
static inline bool nearShown(const Vertex &v)
{
    return (v.clip & (CLIP_NEAR | CLIP_FRAME)) == CLIP_NEAR;
}

// What's to be done with a piece (060408a4).
NEAR_CODE static NearTest nearTest(const Vertex &a, const Vertex &b, const Vertex &c, const Vertex &d)
{
    uint32_t clipAnd = a.clip & b.clip & c.clip & d.clip;
    uint32_t clipOr = a.clip | b.clip | c.clip | d.clip;
    if (clipAnd & (CLIP_EDGES | CLIP_BEHIND))
        return NEAR_OFF;
    if ((clipOr & CLIP_BEHIND) || backface(&a, &b, &c))
        return NEAR_FLIPPED;
    return clipOr & (CLIP_NEAR | CLIP_HELD) ? NEAR_SPLIT_AGAIN : NEAR_CLEAN;
}

// A piece's command (06040a60, 060409a6): its material w, its texture at srca, this size. Seen edge on or a thin
// strip VDP1 walks dear, as a whole face (roomQuadNear), it's left out. Its bucket: depth, or with 0 its corners'.
NEAR_CODE static void nearCommand(CommandList &list, int32_t edge, const uint32_t* w, uint32_t flags, uint32_t srca, uint32_t size,
                        const NearPoint &a, const NearPoint &b, const NearPoint &c, const NearPoint &d, int32_t depth = 0)
{
    if (list.cmd == list.end)
        return;
    const int32_t lines = max(span(&a.v, &d.v), span(&b.v, &c.v));
    if (lines > edge)
    {
        const int32_t area2 = (c.v.x - a.v.x) * (d.v.y - b.v.y) - (c.v.y - a.v.y) * (d.v.x - b.v.x);
        const int32_t twice = area2 < 0 ? -area2 : area2;
        const int32_t length = max(span(&a.v, &b.v), span(&d.v, &c.v));
        if (twice < lines || (edge == EDGE_LINES && twice < 4 * max(lines, length) && lines * length > 12 * twice))
            return;
    }
    list.cmd[0] = w[0];
    list.cmd[1] = w[1];
    list.cmd[2] = pair(srca >> 3, size);
    roomCorners(list, flags, &a.v, &b.v, &c.v, &d.v, depth ? depth : roomBucket(flags, &a.v, &b.v, &c.v, &d.v));
}

// A piece cut at the camera and the frame's sides, its texture laid over what's left of it: what fills in for a tile left
// out or held at the plane, or a quadrant of the black that closes a hole (pack_level.py black_texture), whose texture is
// too small for tiles and whose corners held near the frame's sides would put it over what it doesn't cover. Drawn
// nearer than the near plane too, as nothing else covers its place there.
NEAR_CODE static void nearCut(const FaceRoom &room, const RoomSplit &split, CommandList &list, int32_t edge,
                              const uint32_t* w, uint32_t flags, uint32_t srca, uint32_t size,
                              const NearPoint* const* corners, int32_t depth)
{
    int32_t points[2][4 + 5][3];    // each plane adds a corner at most; quarters of a unit
    int32_t n = 4;
    for (int32_t i = 0; i < 4; i++)
    {
        points[0][i][0] = asr16<6>(corners[i]->x);
        points[0][i][1] = asr16<6>(corners[i]->y);
        points[0][i][2] = asr16<6>(corners[i]->z);
    }
    for (int32_t plane = 0; plane < 5; plane++)
    {
        const int32_t (*from)[3] = points[plane & 1];
        int32_t (*to)[3] = points[~plane & 1];
        // how far inside the plane: z less the near one, or a side's
        int32_t in[4 + 5];
        for (int32_t i = 0; i < n; i++)
        {
            const int32_t across = from[i][plane >> 1 & 1] * 256;
            in[i] = plane == 4 ? (from[i][2] - CUT_NEAR * 4) * 256
                : from[i][2] * ((plane & 2 ? FRAME_HEIGHT : FRAME_WIDTH) / 2 + CUT_MARGIN) + (plane & 1 ? across : -across);
        }
        int32_t count = 0;
        for (int32_t i = 0; i < n; i++)
        {
            const int32_t next = i + 1 < n ? i + 1 : 0;
            if (in[i] >= 0)
            {
                for (int32_t k = 0; k < 3; k++) {
                    to[count][k] = from[i][k];
                }
                count++;
            }
            if ((in[i] >= 0) != (in[next] >= 0))
            {
                const int32_t here = asr16<8>(in[i]), way = here - asr16<8>(in[next]);
                const int32_t part = way ? (here << 12) / way : 0;
                for (int32_t k = 0; k < 3; k++) {
                    to[count][k] = from[i][k] + (((from[next][k] - from[i][k]) * part) >> 12);
                }
                count++;
            }
        }
        n = count;
        if (n < 3)
            return;
    }
    NearPoint p[4 + 5];
    for (int32_t i = 0; i < n; i++)
    {
        // one nearer than the plane goes out to it along its line of sight, to the same place on the frame
        const int32_t z = max(points[1][i][2], 1), out = max(z, NEAR_PLANE * 4);
        p[i].x = points[1][i][0] * out / z * 64;
        p[i].y = points[1][i][1] * out / z * 64;
        p[i].z = out * 64;
        p[i].v.g = corners[0]->v.g;
        nearProject(room, split, p[i]);
    }
    for (int32_t i = 1; i + 1 < n; i += 2) {
        nearCommand(list, edge, w, flags, srca, size, p[0], p[i], p[i + 1], p[i + 2 < n ? i + 2 : i + 1], depth);
    }
}

// Quadrant 'quarter' in tiles (0604011c); false when there's no having them.
NEAR_CODE static bool nearTiles(const FaceRoom &room, RoomTextures &t, const RoomSplit &split, CommandList &list,
                      const Texture &tex, const uint32_t* w, uint32_t flags, int32_t quarter, const NearPoint &a,
                      const NearPoint &b, const NearPoint &c, const NearPoint &d)
{
    if (tex.size & TEX_NO_TILES)
        return false;
    int32_t slot = cachedSlot(t, tex, DETAIL_TILES);
    if (slot < 0)
        return false;
    NearPoint m[5];
    nearMids(room, split, a, b, c, d, m);
    const uint32_t size = ((tex.size >> 9) << 8) | ((tex.size & 0xFF) >> 1);
    const uint32_t bytes = (size >> 8) * 4 * (size & 0xFF);
    uint32_t srca = t.pools[0] + slot * DETAIL_SLOT_SIZE + quarter * 4 * bytes;
    const NearPoint* tile[4][4] = { { &a, &m[0], &m[4], &m[3] }, { &m[0], &b, &m[1], &m[4] },
                                    { &m[4], &m[1], &c, &m[2] }, { &m[3], &m[4], &m[2], &d } };
    for (int32_t i = 0; i < 4; i++, srca += bytes)
    {
        const NearPoint* const* p = tile[i];
        NearTest test = nearTest(p[0]->v, p[1]->v, p[2]->v, p[3]->v);
        if (test == NEAR_OFF)
            continue;
        // one with a corner behind the camera or facing away is left out, as the original leaves it: held at the plane
        // it would streak across the frame. Its place is filled with the tile cut to it, where the original's shows what
        // lies behind or black (issue 475); so is the one beside a corner held in sight, just behind the held tile
        if (test == NEAR_FLIPPED) {
            nearCut(room, split, list, t.edgeLines, w, flags, srca, size, p, 0);
        } else {
            if (nearShown(p[0]->v) || nearShown(p[1]->v) || nearShown(p[2]->v) || nearShown(p[3]->v)) {
                nearCut(room, split, list, t.edgeLines, w, flags, srca, size, p,
                        roomBucket(flags, &p[0]->v, &p[1]->v, &p[2]->v, &p[3]->v) + 1);
            }
            nearCommand(list, t.edgeLines, w, flags, srca, size, *p[0], *p[1], *p[2], *p[3]);
        }
    }
    return true;
}

// Whether a quad split in quadrants is drawn along its other side (corners A D C B, through the transposed texture's
// quadrants, DETAIL_QUADS_TURNED, in the order the quarters go): when that makes an eighth fewer lines (VDP1 steps a
// line for each pixel along a quad's AD and BC sides, each across the quad; along a short side they're fewer and
// longer, and close lines that redraw each other's pixels go), its texture square, no quarter needing tiles or facing
// away (those stay as they are), the cache having it: facesroom.s .LnearTurn's, for the quads it leaves to C (a
// corner at the near plane, or beyond the frame's coordinates). srca: that variant's slot's place.
NEAR_CODE static bool nearTurned(RoomTextures &t, const Texture &tex, bool triangle, const Vertex &a, const Vertex &b,
                                 const Vertex &c, const Vertex &d, const NearTest* tests, uint32_t &srca)
{
    if (triangle || (tex.size >> 8) * 8 != (tex.size & 0xFF))
        return false;
    const int32_t along = max(span(&a, &d), span(&b, &c));
    const int32_t across = max(span(&a, &b), span(&d, &c));
    if (across >= along - (along >> 3))
        return false;
    for (int32_t i = 0; i < 4; i++)
    {
        if (tests[i] == NEAR_SPLIT_AGAIN || tests[i] == NEAR_FLIPPED)
            return false;
    }
    const int32_t slot = cachedSlot(t, tex, DETAIL_QUADS_TURNED);
    if (slot < 0)
        return false;
    srca = t.pools[0] + slot * DETAIL_SLOT_SIZE;
    return true;
}

// The quad in quadrants (06040038); false when its texture can't have them.
NEAR_CODE static bool nearSplit(const FaceRoom &room, RoomTextures &t, const RoomSplit &split, CommandList &list,
                      const RoomQuad &q, bool triangle)
{
    const Texture &tex = t.textures[q.flags & FACE_TEXTURE];
    int32_t slot = cachedSlot(t, tex, DETAIL_QUADS);
    if (slot < 0)
        return false;
    NearPoint a, b, c, d, m[5];
    nearCorner(room, split, q.indices[0], a);
    nearCorner(room, split, q.indices[1], b);
    nearCorner(room, split, q.indices[2], c);
    if (triangle) {
        d = c;
    } else {
        nearCorner(room, split, q.indices[3], d);
    }
    uint32_t flags = roomFlags(q) | room.flags | FACE_DETAIL;
    uint32_t w[3];
    roomMaterial(t, flags, w);
#ifdef FINE_LIGHT
#ifdef HUE_ROWS
    if (!(flags & FACE_WATER) && gHue.byShade)
    {
        // hue rows: their step codes, the light in entries
        a.v.g = gHue.code[a.v.g];
        b.v.g = gHue.code[b.v.g];
        c.v.g = gHue.code[c.v.g];
        d.v.g = gHue.code[d.v.g];
        flags |= FACE_STEPS;
    }
    else if (!(flags & FACE_WATER))
#else
    if (!(flags & FACE_WATER))
#endif
    {
        const uint16_t* shades = roomShades(w[1]);
        a.v.g = stepCode(shades[a.v.g]);
        b.v.g = stepCode(shades[b.v.g]);
        c.v.g = stepCode(shades[c.v.g]);
        d.v.g = stepCode(shades[d.v.g]);
        flags |= FACE_STEPS;
    }
#endif
    nearMids(room, split, a, b, c, d, m);
    w[1] &= ~(uint32_t(PMOD_HSS) << 16);
    const uint32_t bytes = (tex.size >> 8) * 4 * (tex.size & 0xFF);
    uint32_t srca = t.pools[0] + slot * DETAIL_SLOT_SIZE;
    const NearPoint* quarter[4][4] = { { &a, &m[0], &m[4], &m[3] }, { &m[0], &b, &m[1], &m[4] },
                                       { &m[4], &m[1], &c, &m[2] }, { &m[3], &m[4], &m[2], &d } };
    NearTest tests[4];
    for (int32_t i = 0; i < 4; i++) {
        tests[i] = nearTest(quarter[i][0]->v, quarter[i][1]->v, quarter[i][2]->v, quarter[i][3]->v);
    }
    if (nearTurned(t, tex, triangle, a.v, b.v, c.v, d.v, tests, srca))
    {
        // each quarter along its other side (A D C B) through the transposed texture's quadrant on it
        for (int32_t i = 0; i < 4; i++, srca += bytes)
        {
            const NearPoint* const* p = quarter[i];
            if (tests[i] != NEAR_OFF) {
                nearCommand(list, t.edgeLines, w, flags, srca, tex.size, *p[0], *p[3], *p[2], *p[1]);
            }
        }
        return true;
    }
    for (int32_t i = 0; i < 4; i++, srca += bytes)
    {
        const NearPoint* const* p = quarter[i];
        NearTest test = tests[i];
        if (test == NEAR_OFF)
            continue;
        if (test != NEAR_CLEAN && (tex.size & TEX_NO_TILES)) {
            nearCut(room, split, list, t.edgeLines, w, flags, srca, tex.size, p, 0);
        } else if (test == NEAR_CLEAN || !nearTiles(room, t, split, list, tex, w, flags, i, *p[0], *p[1], *p[2], *p[3])) {
            nearCommand(list, t.edgeLines, w, flags, srca, tex.size, *p[0], *p[1], *p[2], *p[3]);
        }
    }
    return true;
}

// A room face near the camera: split, filled where the far plane cuts it, or
// whole as facesroom.s DECIDE would have drawn it.
NEAR_CODE static void roomQuadNear(const FaceRoom &room, RoomTextures &t, const RoomSplit &split, CommandList &list,
                         const RoomQuad &q, bool triangle)
{
    const Vertex* a = corner(room.vertices, q.indices[0]);
    const Vertex* b = corner(room.vertices, q.indices[1]);
    const Vertex* c = corner(room.vertices, q.indices[2]);
    const Vertex* d = triangle ? c : corner(room.vertices, q.indices[3]);
    if (a->clip & b->clip & c->clip & d->clip & CLIP_EDGES)
        return;
    const uint32_t cut = (a->clip | b->clip | c->clip | d->clip) & CLIP_PLANE;
    if (!roomQuadFacing(room, q))
        return;     // on the frame, a corner held at a limit can turn it over (facesroom.s .LfaceWound)
    const int32_t farthest = zMax(a, b, c, d);
    if (cut && farthest >= gViewFar)
    {
        faceVoid(list, a, b, c, d);
        return;
    }
    const uint32_t flags = roomFlags(q) | room.flags;
    const uint32_t index = flags & FACE_TEXTURE;
    const Texture &tex = t.textures[index];
    const bool near = min(min(a->z, b->z), min(c->z, d->z)) < NEAR_PLANE;
    const bool sparse = tex.attr & TEX_ATTR_SPARSE;
    if (near && sparse)
        return;
    const bool coloured = ((flags >> FACE_TYPE_SHIFT) & FACE_TYPE_MASK) == FACE_TYPE_F;
    const int32_t off = max(max(offFrame(a), offFrame(b)), max(offFrame(c), offFrame(d)));
    const bool wanted = near || farthest <= NEAR_SPLIT || off > OFF_FRAME_MAX;
    if (!sparse && !coloured && tex.reserved && wanted && nearSplit(room, t, split, list, q, triangle))
        return;
    if (cut)
    {
        faceVoid(list, a, b, c, d);
        return;
    }
    const int32_t along = max(span(a, d), span(b, c));
    const int32_t across = max(span(a, b), span(d, c));
    const RoomMaterial &m = t.materials[index];
    const uint32_t turned = turnedFace(q.flags >> 24, along, across);
    const uint32_t want = t.lod * (turned ? along : across);
    uint32_t variant = turned;
    if (t.lod && m.lines[turned] > want && m.mips)
    {
        variant += m.lines[turned] > 2 * want && m.mips > 1 ? 4 : 2;
    }
    if (sparse && variant < 2 && min(along, across) >= SPARSE_LINES)
        return;
    const int32_t lines = turned ? across : along;
    if (lines > t.edgeLines)
    {
        // seen edge on: twice its area under its lines; or a thin strip VDP1 walks dear, as facesroom.s DECIDE's
        const int32_t area2 = (c->x - a->x) * (d->y - b->y) - (c->y - a->y) * (d->x - b->x);
        const int32_t twice = area2 < 0 ? -area2 : area2;
        const int32_t length = turned ? along : across;
        if (twice < lines || (t.edgeLines == EDGE_LINES && twice < 4 * max(lines, length) && lines * length > 12 * twice))
            return;
    }
    if (!coloured && cacheable(t, flags)) {
        const_cast<RoomQuad &>(q).flags = (q.flags & ROOM_QUAD_FLAGS) | ((variant | 8) << 24);
    }
    uint32_t* w = list.cmd;
    roomCommand(list, t, coloured ? flags : wholeTexture(t, flags, variant), a, b, c, d,
                roomBucket(flags, a, b, c, d));
    if (farthest <= NO_FAST_NEAR && w != list.cmd) {
        w[1] &= ~(uint32_t(PMOD_HSS) << 16);    // as facesroom.s .Ltailed
    }
}

#endif

// --- under a floor on VDP2 ------------------------------------------------

#ifndef RENDER_LAB

#define UNDER_MAX       12
#define DIPS_MAX        8
#define OPENING_NEAR    (1 << 8)
#define OPENING_BAND    8       // an outline kept to x and y within this times z of the view's middle: 2048 pixels
#define OPENING_LIMIT   32000
#define COLUMN_SHIFT    4
#define COLUMNS         ((FRAME_WIDTH >> COLUMN_SHIFT) + 1)

static int32_t gFloorY = FACES_NO_FLOOR, gCeilingY = FACES_NO_FLOOR;
// the commands of the rooms under the floor and the dips, each with what it shows through: the openings
// (UnderOnly's) and the dips' mouths, a bit each
static struct { int16_t first, end; uint8_t through, dips; } gUnder[UNDER_MAX];
static int32_t gUnderCount;
static const UnderOnly* gUnderOnly;     // the rooms seen only through the openings, and those
static FloorDip gDips[DIPS_MAX];
static int32_t gDipCount;
#define MASKS_MAX       8
static struct { int16_t first, end; } gMasks[MASKS_MAX];    // the commands of the masks round dips
static int32_t gMaskCount;
static int32_t gDipBox[4];      // x0 y0 x1 y1, round what's drawn under the floor this frame: dips, rooms under it
static int16_t gColumnTop[COLUMNS], gColumnBottom[COLUMNS]; // the rows the openings cover, column by column
static int16_t gColumnLeft[COLUMNS], gColumnRight[COLUMNS]; // and the first and last of its x they cover
static const int32_t* gUnionBox;    // the list's own user clip (frame.cpp frameUnionClip), x0 y0 x1 y1; null: none

// A face moved to the list's end, kept to a clip of its own: the slot it left (w) sets the clip and jumps to it; it
// goes on where the slot went, through a command that sets the list's own clip again when it has one. False, the
// list too full for them.
static bool clipMoved(CommandList &list, uint32_t* w, int32_t x0, int32_t y0, int32_t x1, int32_t y1)
{
    if (list.end - list.cmd < (gUnionBox ? 16 : 8))
        return false;
    uint32_t* face = list.cmd;
    const uint32_t next = w[0] & 0xFFFF;
    face[0] = (face[0] & 0xFFFF0000) | next;
    w[0] = ((CMD_USER_CLIP | CMD_JUMP) << 16) | list.link;
    w[3] = pair(x0, y0);
    w[5] = pair(x1, y1);
    list.cmd += 8;
    list.grd += 2;
    list.link += sizeof(Command) >> 3;
    list.grdLink += 1 << 16;
    if (gUnionBox)
    {
        uint32_t* back = list.cmd;
        face[0] = (face[0] & 0xFFFF0000) | list.link;
        back[0] = ((CMD_USER_CLIP | CMD_JUMP) << 16) | next;
        back[1] = back[2] = back[4] = back[6] = back[7] = 0;
        back[3] = pair(gUnionBox[0], gUnionBox[1]);
        back[5] = pair(gUnionBox[2], gUnionBox[3]);
        list.cmd += 8;
        list.grd += 2;
        list.link += sizeof(Command) >> 3;
        list.grdLink += 1 << 16;
    }
    return true;
}

void facesFloorSet(int32_t y)
{
    gFloorY = y;
}

void facesFloorDips(const FloorDip* dips, int32_t count, int32_t ceilingY)
{
    gDipCount = count < DIPS_MAX ? count : DIPS_MAX;
    for (int32_t i = 0; i < gDipCount; i++) {
        gDips[i] = dips[i];
    }
    gCeilingY = ceilingY;
}

void facesFloorBegin(const UnderOnly* under)
{
    gUnderOnly = under;
    gUnderCount = 0;
    gMaskCount = 0;
    gDipBox[0] = gDipBox[1] = 0x7FFF;
    gDipBox[2] = gDipBox[3] = -0x7FFF;
}

// A command's box on the frame. A polygon or distorted sprite's four corners, as the list makes them.
static inline void commandBox(const uint32_t* w, int32_t &x0, int32_t &y0, int32_t &x1, int32_t &y1)
{
    const int32_t ax = int16_t(w[3] >> 16), ay = int16_t(w[3]), bx = int16_t(w[4] >> 16), by = int16_t(w[4]);
    const int32_t cx = int16_t(w[5] >> 16), cy = int16_t(w[5]), dx = int16_t(w[6] >> 16), dy = int16_t(w[6]);
    x0 = min(min(ax, bx), min(cx, dx));
    y0 = min(min(ay, by), min(cy, dy));
    x1 = max(max(ax, bx), max(cx, dx));
    y1 = max(max(ay, by), max(cy, dy));
}

void facesFloorDip(const Command* cmds, int32_t first, int32_t end)
{
    for (int32_t s = first; s < end; s++)
    {
        int32_t x0, y0, x1, y1;
        commandBox(cmds[s].w, x0, y0, x1, y1);
        gDipBox[0] = min(gDipBox[0], x0);
        gDipBox[1] = min(gDipBox[1], y0);
        gDipBox[2] = max(gDipBox[2], x1);
        gDipBox[3] = max(gDipBox[3], y1);
    }
}

bool facesFloorDipDrawn()
{
    return gDipBox[0] <= gDipBox[2];
}

void facesFloorMasks(int32_t first, int32_t end)
{
    if (first == end || gMaskCount == MASKS_MAX)
        return;
    gMasks[gMaskCount].first = int16_t(first);
    gMasks[gMaskCount].end = int16_t(end);
    gMaskCount++;
}

// Each mask's slot becomes the clip, jumping to its polygon at the list's end, which goes on where it went;
// so the buckets are joined by now.
static void masksDraw(CommandList &list, Command* cmds)
{
    const int32_t bx0 = max(gDipBox[0], 0), by0 = max(gDipBox[1], 0);
    const int32_t bx1 = min(gDipBox[2], FRAME_WIDTH - 1), by1 = min(gDipBox[3], FRAME_HEIGHT - 1);
    for (int32_t i = 0; i < gMaskCount; i++)
    {
        for (int32_t s = gMasks[i].first; s < gMasks[i].end; s++)
        {
            uint32_t* w = cmds[s].w;
            int32_t x0, y0, x1, y1;
            commandBox(w, x0, y0, x1, y1);
            const bool out = x0 > bx1 || x1 < bx0 || y0 > by1 || y1 < by0 || bx0 > bx1 || by0 > by1;
            if (!out && x0 >= bx0 && x1 <= bx1 && y0 >= by0 && y1 <= by1)
                continue;       // within the box: drawn where it lies
            if (out || list.end - list.cmd < (gUnionBox ? 16 : 8))
            {
                w[0] = (w[0] & 0xFFFF) | (CMD_SKIP_JUMP << 16);
                continue;
            }
            uint32_t* face = list.cmd;
            face[0] = (CMD_POLYGON | CMD_JUMP) << 16;
            face[1] = pair(PMOD_NO_ECD_SPD | PMOD_USER_CLIP, 0);
            for (int32_t k = 3; k < 8; k++) {
                face[k] = w[k];
            }
#ifdef DEPTH_STUDY
            depthStudyMove(list, w, face);
#endif
            clipMoved(list, w, bx0, by0, bx1, by1);
        }
    }
}

void facesFloorRoom(const FaceRoom &room, const Command* cmds, int32_t first, int32_t end)
{
    int32_t k = gUnderOnly->count - 1;
    while (k >= 0 && gUnderOnly->rooms[k] != room.room) {
        k--;
    }
    if (first == end || k < 0 || gUnderCount == UNDER_MAX)
        return;
    gUnder[gUnderCount].first = int16_t(first);
    gUnder[gUnderCount].end = int16_t(end);
    gUnder[gUnderCount].through = gUnderOnly->through[k];
    gUnder[gUnderCount].dips = 0;
    gUnderCount++;
    facesFloorDip(cmds, first, end);    // the masks round its openings drawn there
}

void facesFloorDipRoom(const FaceRoom &room, const Command* cmds, int32_t first, int32_t end)
{
    if (first == end)
        return;
    facesFloorDip(cmds, first, end);
    uint32_t dips = 0;
    for (int32_t d = 0; d < gDipCount; d++) {
        dips |= gDips[d].room == room.room ? 1 << d : 0;
    }
    if (!dips || gUnderCount == UNDER_MAX)
        return;
    gUnder[gUnderCount].first = int16_t(first);
    gUnder[gUnderCount].end = int16_t(end);
    gUnder[gUnderCount].through = 0;
    gUnder[gUnderCount].dips = uint8_t(dips);
    gUnderCount++;
}

// a * b / c by the divider, its 64 bit dividend
static inline int32_t mulDiv(int32_t a, int32_t b, int32_t c)
{
    const int64_t n = int64_t(a) * b;
    volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
    divider[0] = c;                 // DVSR
    divider[4] = int32_t(n >> 32);  // DVDNTH
    divider[5] = int32_t(n);        // DVDNTL: divides
    return divider[5];
}

// a * b >> 16
static inline int32_t mulQ16(int32_t a, int32_t b)
{
    int32_t high, low;
    asm volatile("dmuls.l %2, %3\n\tsts mach, %0\n\tsts macl, %1\n\txtrct %0, %1"
                 : "=&r"(high), "=&r"(low) : "r"(a), "r"(b) : "macl", "mach");
    return low;
}

// --- the masks round a dip ----------------------------------------------------

#define MASK_SLACK      32                  // px: a mask past the dips' box by no more is drawn whole, VDP1 clipping it
#define MASK_NEAR       (NEAR_PLANE << 4)   // the near plane in 16ths of a unit
#define MASK_POINTS     10                  // a quad cut at the near plane, then at the box's four edges

static inline bool maskTrusted(const Vertex* v)
{
    return uint32_t(v->x + NEAR_TRUST) <= 2 * NEAR_TRUST && uint32_t(v->y + NEAR_TRUST) <= 2 * NEAR_TRUST;
}

// The polygon in's part on the inner side of a line of the box, along axis 0 (x) or 1 (y): where that
// coordinate is at least 'at', side 1, or at most, side -1. Its corners into out: how many.
NEAR_CODE static int32_t maskSide(const int32_t (*in)[2], int32_t n, int32_t (*out)[2], int32_t axis, int32_t at,
                                  int32_t side)
{
    const int32_t other = axis ^ 1;
    int32_t m = 0;
    for (int32_t i = 0; i < n; i++)
    {
        const int32_t* p = in[i];
        const int32_t* q = in[i + 1 == n ? 0 : i + 1];
        const int32_t dp = (p[axis] - at) * side, dq = (q[axis] - at) * side;
        if (dp >= 0)
        {
            out[m][0] = p[0];
            out[m][1] = p[1];
            m++;
        }
        if ((dp < 0 && dq > 0) || (dp > 0 && dq < 0))
        {
            out[m][axis] = at;
            out[m][other] = p[other] + mulDiv(q[other] - p[other], at - p[axis], q[axis] - p[axis]);
            m++;
        }
    }
    return m;
}

// A corner from the camera, in 16ths, on to the frame: as the rooms' projection, d = 256 / z.
static inline void maskProject(const int32_t* v, int32_t* p)
{
    volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
    divider[0] = v[2];          // DVSR
    divider[1] = v[0] << 8;     // DVDNT: divides
    p[0] = divider[1] + (FRAME_WIDTH >> 1);
    divider[1] = v[1] << 8;
    p[1] = divider[1] + (FRAME_HEIGHT >> 1);
}

// A mask's n corners on the frame into the list, as quads fanned from the first, in bucket depth.
NEAR_CODE static void maskCommands(CommandList &list, const int32_t (*p)[2], int32_t n, int32_t depth)
{
    for (int32_t i = 1; i + 1 < n && list.cmd != list.end; i += 2)
    {
        uint32_t* w = list.cmd;
        const int32_t k = i + 2 < n ? i + 2 : i + 1;
        w[1] = pair(PMOD_NO_ECD_SPD, 0);
        w[3] = pair(p[0][0], p[0][1]);
        w[4] = pair(p[i][0], p[i][1]);
        w[5] = pair(p[i + 1][0], p[i + 1][1]);
        w[6] = pair(p[k][0], p[k][1]);
        linked(list, (CMD_POLYGON | CMD_JUMP) << 16, depth);
    }
}

// A mask whose corners only room space can place: from the camera, cut at the near plane, on to the frame;
// 0 if it lies wholly outside the box's pyramid (box: its edges from the frame's centre). Its farthest corner
// left in front of the camera to depth.
NEAR_CODE static int32_t maskNear(const FaceRoom &room, const RoomQuad &q, const int32_t* box, int32_t (*p)[2],
                                  int32_t &depth)
{
    int32_t v[4][3];
    uint32_t outside = 0x1F;
    for (int32_t k = 0; k < 4; k++)
    {
        const RoomVertex* r = room.points + q.indices[k] / sizeof(Vertex);
        const int32_t vx = r->x * 4, vy = r->y * 4, vz = r->z * 4;
        const int32_t x = dot3(room.m, vx, vy, vz, room.t[0]) >> 4;
        const int32_t y = dot3(room.m + 3, vx, vy, vz, room.t[1]) >> 4;
        const int32_t z = dot3(room.m + 6, vx, vy, vz, room.t[2]) >> 4;
        v[k][0] = x;
        v[k][1] = y;
        v[k][2] = z;
        // each side of the pyramid a half space: outside one with all four corners, outside it
        outside &= (z < MASK_NEAR ? 1 : 0) | ((x << 8) < box[0] * z ? 2 : 0) | ((x << 8) > box[2] * z ? 4 : 0) |
                   ((y << 8) < box[1] * z ? 8 : 0) | ((y << 8) > box[3] * z ? 16 : 0);
    }
    if (outside)
        return 0;
    int32_t n = 0, farthest = MASK_NEAR;
    for (int32_t k = 0; k < 4; k++)
    {
        const int32_t* s = v[k];
        const int32_t* e = v[(k + 1) & 3];
        if (s[2] >= MASK_NEAR)
        {
            maskProject(s, p[n++]);
            farthest = max(farthest, s[2]);
        }
        if ((s[2] >= MASK_NEAR) != (e[2] >= MASK_NEAR))
        {
            const int32_t along = MASK_NEAR - s[2], whole = e[2] - s[2];
            const int32_t cut[3] = { s[0] + mulDiv(e[0] - s[0], along, whole), s[1] + mulDiv(e[1] - s[1], along, whole),
                                     MASK_NEAR };
            maskProject(cut, p[n++]);
        }
    }
    depth = farthest >> 4;
    return n;
}

// The masks of a room, the plane's tiles round a dip, as polygons for masksDraw to draw in colour 0. Only
// where they fall matters: no texture, light or split. A mask in reach of the frame's coordinates stays whole
// unless it reaches well past the box, then it's cut to the box; one with a corner nearer than the plane, or
// past where the screen's places are trusted, is placed from room space and cut to the box. Pieces sort by
// the mask's farthest corner.
NEAR_CODE void facesFloorMasksFlat(const FaceRoom &room, const RoomQuad* masks, int32_t count, CommandList &list)
{
    const int32_t bx0 = max(gDipBox[0], 0), by0 = max(gDipBox[1], 0);
    const int32_t bx1 = min(gDipBox[2], FRAME_WIDTH - 1), by1 = min(gDipBox[3], FRAME_HEIGHT - 1);
    if (bx0 > bx1 || by0 > by1)
        return;
    // a pixel wider each way for the pyramid, the projection rounding
    const int32_t box[4] = { bx0 - 1 - (FRAME_WIDTH >> 1), by0 - 1 - (FRAME_HEIGHT >> 1),
                             bx1 + 1 - (FRAME_WIDTH >> 1), by1 + 1 - (FRAME_HEIGHT >> 1) };
    const int32_t sides[4][3] = { { 0, bx0, 1 }, { 0, bx1, -1 }, { 1, by0, 1 }, { 1, by1, -1 } };
    for (int32_t i = 0; i < count; i++)
    {
        const RoomQuad &q = masks[i];
        const Vertex* a = corner(room.vertices, q.indices[0]);
        const Vertex* b = corner(room.vertices, q.indices[1]);
        const Vertex* c = corner(room.vertices, q.indices[2]);
        const Vertex* d = corner(room.vertices, q.indices[3]);
        if (a->clip & b->clip & c->clip & d->clip & CLIP_EDGES)
            continue;
        int32_t depth = zMax(a, b, c, d);
        if (depth >= gViewFar)
            continue;       // reaching past the far plane: a fill behind everything, as facesroom.s has it
        int32_t p[MASK_POINTS][2], r[MASK_POINTS][2];
        int32_t n;
        if (!((a->clip | b->clip | c->clip | d->clip) & CLIP_PLANE) && maskTrusted(a) && maskTrusted(b) &&
            maskTrusted(c) && maskTrusted(d))
        {
            const int32_t x0 = min(min(a->x, b->x), min(c->x, d->x)), x1 = max(max(a->x, b->x), max(c->x, d->x));
            const int32_t y0 = min(min(a->y, b->y), min(c->y, d->y)), y1 = max(max(a->y, b->y), max(c->y, d->y));
            if (x0 > bx1 || x1 < bx0 || y0 > by1 || y1 < by0 || backface(a, b, c))
                continue;
            const Vertex* v[4] = { a, b, c, d };
            for (int32_t k = 0; k < 4; k++)
            {
                p[k][0] = v[k]->x;
                p[k][1] = v[k]->y;
            }
            n = 4;
            if (x0 >= bx0 - MASK_SLACK && x1 <= bx1 + MASK_SLACK && y0 >= by0 - MASK_SLACK && y1 <= by1 + MASK_SLACK)
            {
                maskCommands(list, p, n, facesFan(a, c));
                continue;
            }
        }
        else
        {
            if (!roomQuadFacing(room, q))
                continue;
            n = maskNear(room, q, box, p, depth);
        }
        // cut at the box's sides it reaches past
        int32_t x0 = 0x7FFFFFFF, y0 = 0x7FFFFFFF, x1 = -0x7FFFFFFF, y1 = -0x7FFFFFFF;
        for (int32_t k = 0; k < n; k++)
        {
            x0 = min(x0, p[k][0]);
            x1 = max(x1, p[k][0]);
            y0 = min(y0, p[k][1]);
            y1 = max(y1, p[k][1]);
        }
        const uint32_t past = (x0 < bx0 ? 1 : 0) | (x1 > bx1 ? 2 : 0) | (y0 < by0 ? 4 : 0) | (y1 > by1 ? 8 : 0);
        int32_t (*from)[2] = p, (*to)[2] = r;
        for (int32_t s = 0; s < 4 && n >= 3; s++)
        {
            if (!(past >> s & 1))
                continue;
            n = maskSide(from, n, to, sides[s][0], sides[s][1], sides[s][2]);
            int32_t (*t)[2] = from;
            from = to;
            to = t;
        }
        maskCommands(list, from, n, uint32_t(depth) * 2 * OT_FAN >> 16);
    }
}

// An edge of an opening's or doorway's outline into the columns it crosses.
static void columnsEdge(int32_t x0, int32_t y0, int32_t x1, int32_t y1)
{
    if (x0 > x1)
    {
        int32_t t = x0; x0 = x1; x1 = t;
        t = y0; y0 = y1; y1 = t;
    }
    if (x1 < 0 || x0 >= FRAME_WIDTH)
        return;
    const int32_t slope = x1 > x0 ? mulDiv(y1 - y0, 1 << 16, x1 - x0) : 0;
    const int32_t first = max(x0, 0) >> COLUMN_SHIFT, last = min(x1, FRAME_WIDTH - 1) >> COLUMN_SHIFT;
    for (int32_t c = first; c <= last; c++)
    {
        const int32_t xa = max(x0, c << COLUMN_SHIFT), xb = min(x1, ((c + 1) << COLUMN_SHIFT) - 1);
        int32_t ya = y0 + mulQ16(slope, xa - x0), yb = x1 > x0 ? y0 + mulQ16(slope, xb - x0) : y1;
        if (ya > yb)
        {
            const int32_t t = ya; ya = yb; yb = t;
        }
        // an edge's end rounds: a row over, whichever way, is a row more kept
        if (ya - 1 < gColumnTop[c]) {
            gColumnTop[c] = int16_t(max(ya - 1, -OPENING_LIMIT));
        }
        if (yb + 1 > gColumnBottom[c]) {
            gColumnBottom[c] = int16_t(min(yb + 1, OPENING_LIMIT));
        }
        gColumnLeft[c] = int16_t(min(int32_t(gColumnLeft[c]), xa - 1));
        gColumnRight[c] = int16_t(max(int32_t(gColumnRight[c]), xb + 1));
    }
}

// The part of an outline, in the view's coordinates, on the kept side of one of the view's sides: 0 to 3,
// x and y within OPENING_BAND times z of its middle; 4, z at least OPENING_NEAR.
static int32_t openingSide(int32_t (*in)[3], int32_t n, int32_t (*out)[3], int32_t side)
{
    const int32_t axis = side >> 1, sign = side & 1 ? -1 : 1;
    int32_t m = 0;
    for (int32_t i = 0; i < n; i++)
    {
        const int32_t* a = in[i];
        const int32_t* b = in[i + 1 == n ? 0 : i + 1];
        const int32_t da = side == 4 ? a[2] - OPENING_NEAR : OPENING_BAND * a[2] - sign * a[axis];
        const int32_t db = side == 4 ? b[2] - OPENING_NEAR : OPENING_BAND * b[2] - sign * b[axis];
        if (da >= 0)
        {
            out[m][0] = a[0];
            out[m][1] = a[1];
            out[m][2] = a[2];
            m++;
        }
        if ((da >= 0) != (db >= 0))
        {
            for (int32_t k = 0; k < 3; k++) {
                out[m][k] = a[k] + mulDiv(b[k] - a[k], da, da - db);
            }
            m++;
        }
    }
    return m;
}

// 256 v / z rounded down, as the rooms' vertices are (z > 0): the outline's edges on the faces' own
static inline int32_t openingProject(int32_t v, int32_t z)
{
    const int64_t n = int64_t(v) * 256 - (v < 0 ? z - 1 : 0);
    volatile int32_t* const divider = (volatile int32_t*)0xFFFFFF00;
    divider[0] = z;                 // DVSR
    divider[4] = int32_t(n >> 32);  // DVDNTH
    divider[5] = int32_t(n);        // DVDNTL: divides
    return divider[5];
}

// An opening's or doorway's corners, in the room's coordinates, onto the frame and into the columns. What
// lies past it shows through all of it in front of the camera, however near: a doorway the camera stands
// in covers the frame.
static void columnsOpening(const FaceRoom &room, const int16_t* corners, int32_t yTop)
{
    int32_t v[2][4 + 5][3];
    for (int32_t i = 0; i < 4; i++)
    {
        // to the unit: a doorway's plane lies a unit short of the sector's edge (1023), which >> 6 would
        // put 63 units off, its outline a few pixels inside the faces' near the camera
        const int32_t px = corners[3 * i], py = corners[3 * i + 1] - yTop, pz = corners[3 * i + 2];
        for (int32_t k = 0; k < 3; k++) {
            v[0][i][k] = room.t[k] + (dot3(room.m + 3 * k, px, py, pz, 0) >> 6);
        }
    }
    int32_t n = 4;
    for (int32_t side = 0; side < 5; side++) {
        n = openingSide(v[side & 1], n, v[~side & 1], side);
    }
    int32_t x[4 + 5], y[4 + 5];
    for (int32_t i = 0; i < n; i++)
    {
        x[i] = openingProject(v[1][i][0], v[1][i][2]) + (FRAME_WIDTH >> 1);
        y[i] = openingProject(v[1][i][1], v[1][i][2]) + (FRAME_HEIGHT >> 1);
    }
    for (int32_t i = 0; n >= 3 && i < n; i++)
    {
        const int32_t j = i + 1 == n ? 0 : i + 1;
        columnsEdge(x[i], y[i], x[j], y[j]);
    }
}

static const FaceRoom* frameRoom(const FaceRoom* rooms, uint32_t count, uint32_t room)
{
    for (uint32_t i = 0; i < count; i++)
    {
        if (rooms[i].room == room)
            return &rooms[i];
    }
    return nullptr;
}

// The rows these openings (a bit each of UnderOnly's) and dips' mouths (gDips') cover; false if the camera's
// on their far side, in a dip or under the floor, or an opening's room isn't the frame's: then all can show.
static bool columnsMake(const FaceRoom* rooms, uint32_t count, const RoomLevel* level, uint32_t through, uint32_t dips)
{
    const int32_t y = rooms[0].camera[1] + level[rooms[0].room].yTop;
    for (int32_t c = 0; c < COLUMNS; c++)
    {
        gColumnTop[c] = gColumnLeft[c] = 0x7FFF;
        gColumnBottom[c] = gColumnRight[c] = -0x7FFF;
    }
    if (through && y >= gFloorY)
        return false;
    for (int32_t o = 0; o < gUnderOnly->openings; o++)
    {
        if (!(through & (1 << o)))
            continue;
        const FaceRoom* room = frameRoom(rooms, count, gUnderOnly->from[o]);
        if (!room)
            return false;
        columnsOpening(*room, gUnderOnly->portal[o] + 4, level[room->room].yTop);
    }
    for (int32_t d = 0; d < gDipCount; d++)
    {
        if (!(dips & (1 << d)))
            continue;
        const FloorDip &dip = gDips[d];
        const int32_t at = dip.ceiling ? gCeilingY : gFloorY;
        const FaceRoom* room = frameRoom(rooms, count, dip.room);
        if (!room || (dip.ceiling ? y <= at : y >= at))
            return false;
        const RoomLevel &r = level[dip.room];
        const int16_t x0 = int16_t((dip.box[0] << 3) - (r.x << 8)), x1 = int16_t((dip.box[2] << 3) - (r.x << 8));
        const int16_t z0 = int16_t((dip.box[1] << 3) - (r.z << 8)), z1 = int16_t((dip.box[3] << 3) - (r.z << 8));
        const int16_t corners[12] = { x0, int16_t(at), z0, x1, int16_t(at), z0, x1, int16_t(at), z1, x0, int16_t(at), z1 };
        columnsOpening(*room, corners, r.yTop);
    }
    return true;
}

// A room's commands kept to the openings and doorways. Its slot becomes the clip, jumping to the face at
// the list's end, which goes on where it went; so the buckets are joined by now.
static void underRoom(CommandList &list, Command* cmds, int32_t first, int32_t end)
{
    for (int32_t s = first; s < end; s++)
    {
        uint32_t* w = cmds[s].w;
        if (w[0] & (CMD_SKIP << 16))
            continue;
        const int32_t ax = int16_t(w[3] >> 16), ay = int16_t(w[3]), bx = int16_t(w[4] >> 16), by = int16_t(w[4]);
        const int32_t cx = int16_t(w[5] >> 16), cy = int16_t(w[5]), dx = int16_t(w[6] >> 16), dy = int16_t(w[6]);
        const int32_t fx0 = max(min(min(ax, bx), min(cx, dx)), 0), fx1 = min(max(max(ax, bx), max(cx, dx)), FRAME_WIDTH - 1);
        const int32_t fy0 = min(min(ay, by), min(cy, dy)), fy1 = max(max(ay, by), max(cy, dy));
        if (fx0 > fx1)
            continue;
        int32_t top = 0x7FFF, bottom = -0x7FFF, left = 0x7FFF, right = -0x7FFF;
        for (int32_t c = fx0 >> COLUMN_SHIFT; c <= fx1 >> COLUMN_SHIFT; c++)
        {
            top = min(top, gColumnTop[c]);
            bottom = max(bottom, gColumnBottom[c]);
            left = min(left, gColumnLeft[c]);
            right = max(right, gColumnRight[c]);
        }
        if (top <= fy0 && bottom >= fy1 && left <= fx0 && right >= fx1)
            continue;       // all of it can show
        top = max(top, fy0);
        bottom = min(bottom, fy1);
        left = max(left, fx0);
        right = min(right, fx1);
        if (top > bottom || left > right)
        {
            w[0] = (w[0] & 0xFFFF) | (CMD_SKIP_JUMP << 16);     // none of it can
            continue;
        }
        if (list.end - list.cmd < (gUnionBox ? 16 : 8))
            continue;
        uint32_t* face = list.cmd;
        for (int32_t i = 0; i < 8; i++) {
            face[i] = w[i];
        }
#ifdef DEPTH_STUDY
        depthStudyMove(list, w, face);
#endif
        face[1] |= PMOD_USER_CLIP << 16;
        clipMoved(list, w, left, max(top, 0), right, min(bottom, FRAME_HEIGHT - 1));
    }
}

// Each set of commands kept to what it shows through, those that show through the same together.
void facesUnderFloor(const FaceRoom* rooms, uint32_t count, const RoomLevel* level, CommandList &list, Command* cmds,
                     const int32_t* unionClip)
{
    gUnionBox = unionClip;
    masksDraw(list, cmds);
    uint32_t done = 0;
    for (int32_t i = 0; i < gUnderCount; i++)
    {
        if (done & (1 << i))
            continue;
        const uint32_t through = gUnder[i].through, dips = gUnder[i].dips;
        const bool kept = columnsMake(rooms, count, level, through, dips);
        for (int32_t j = i; j < gUnderCount; j++)
        {
            if (gUnder[j].through != through || gUnder[j].dips != dips)
                continue;
            done |= 1 << j;
            if (kept) {
                underRoom(list, cmds, gUnder[j].first, gUnder[j].end);
            }
        }
    }
}

#endif

// --- water's shimmers -------------------------------------------------------

#ifndef RENDER_LAB

#define SHIMMER_FAR         gViewFar
#define SHIMMER_ROOM_LEFT   32      // the list's commands they leave for what's kept to a floor's openings
#define PIECES_MAX          16
#define SHIMMER_TABLES      12
#define SHIMMER_BAG         64
#define SHIMMER_BORN_MAX    128     // the most born in a frame
#define SHIMMER_HEIGHTS     16      // of water, in a level
#define SHIMMER_RUNS        32      // of a room and a height, in a generation
#define SHIMMER_LIMIT       (1280 - 5 - 45)     // shimmers.s S_LIMIT: leaves BUCKET_ON within the buckets

struct ShimmerPiece
{
    uint32_t art;                   // srca / 8 << 16 | CMDSIZE
    uint8_t halfW, halfH;           // half its width and height in pixels
    uint8_t w, kind, count, pad;    // its width; which kind; how often the texture has it
    uint32_t pad2;
};
static_assert(sizeof(ShimmerPiece) == 16, "shimmers.s");

// A shimmer, from its birth (shimmers.s).
struct ShimmerLife
{
    int16_t x, z;           // in the world, 8 to a unit
    uint8_t level;          // how dim
    uint8_t piece;          // in gShimmerPieces, in bytes
};
static_assert(sizeof(ShimmerLife) == 6, "shimmers.s");

// A run of a generation's shimmers: they lie in one room, at one height.
struct ShimmerRun
{
    uint8_t count, room;
    uint16_t view;          // in gShimmerViews, in bytes
};
static_assert(sizeof(ShimmerRun) == 4, "shimmers.s");

// The view's rows of world x and z, twice over, and for each the sum for a height of water.
struct ShimmerView
{
    int16_t z0, z1;
    int32_t zSum;
    int16_t x0, x1;
    int32_t xSum;
    int16_t y0, y1;
    int32_t ySum;
};
static_assert(sizeof(ShimmerView) == 24, "shimmers.s");

// By its age, coming and going: half tone, and how many tones dimmer.
static const uint8_t kShimmerAges[8] = { 0x80 | 4, 2, 1, 0, 0, 1, 2, 0x80 | 4 };

#ifndef SHIMMER_ONE_IN
#define SHIMMER_ONE_IN  150
#endif
static ShimmerPiece gShimmerPieces[PIECES_MAX] __attribute__((aligned(16)));
static uint8_t gShimmerBag[SHIMMER_BAG];            // pieces by chance, as offsets into gShimmerPieces
static uint32_t gShimmerW1[8][2 * SHIMMER_TABLES];  // by age, then level: art's first word pair, then a line's
static int32_t gShimmerSpriteDd;                    // from this divTable value, art; below it, a line
static int32_t gShimmerDepth[81];   // z in steps of 256 to sectors owed, for a height of 1, 4 bits of fraction
static ShimmerLife gShimmerLives[8][SHIMMER_BORN_MAX] __attribute__((aligned(16)));    // by the frame they were born, of 8
static ShimmerRun gShimmerRuns[8][SHIMMER_RUNS];
static int32_t gShimmerRunCount[8];
static uint32_t gShimmerLastFrame;
static uint8_t gShimmerSeen[256];                   // by room: the frame's low byte if it's in this frame's walk
static ShimmerView gShimmerViews[SHIMMER_HEIGHTS] __attribute__((aligned(16)));
static int16_t gShimmerHeightY[SHIMMER_HEIGHTS];
static int32_t gShimmerHeightCount;
static int32_t gShimmerSlotZ[SHIMMER_HEIGHTS][8];   // the z past which a sector doesn't owe so many
static int32_t gShimmerSlotOwed[SHIMMER_HEIGHTS];   // ... for what it owes at that height's distance

// An equal share of the bag to dashes and to chunks, each piece as often as the texture has it.
static void shimmersBag(int32_t pieces)
{
    int32_t totals[2] = { 0, 0 };
    for (int32_t p = 0; p < pieces; p++) {
        totals[gShimmerPieces[p].kind >> 1] += gShimmerPieces[p].count;
    }
    const int32_t shares = (totals[0] != 0) + (totals[1] != 0);
    int32_t slot = 0, done = 0;
    for (int32_t k = 0; k < 2; k++)
    {
        if (!totals[k])
            continue;
        done++;
        int32_t sum = 0;
        const int32_t first = slot, room = done * SHIMMER_BAG / shares - first;
        for (int32_t p = 0; p < pieces; p++)
        {
            if (gShimmerPieces[p].kind >> 1 != k)
                continue;
            sum += gShimmerPieces[p].count;
            for (const int32_t upTo = first + sum * room / totals[k]; slot < upTo; slot++) {
                gShimmerBag[slot] = uint8_t(p * sizeof(ShimmerPiece));
            }
        }
    }
    while (slot < SHIMMER_BAG) {
        gShimmerBag[slot++] = 0;
    }
}

LEVEL_START void facesShimmersInit(uint32_t vram, const uint8_t* art)
{
    // the frame's area of a square sector at depth z from a height h is 1024^2 F^2 h / z^3, F^2 about
    // 210 x 256; sectors owe one lit shimmer for so many pixels, and more so as they go off into the distance
    for (int32_t i = 0; i <= 80; i++)
    {
        const int64_t z = (i + (i ? 0 : 1)) * 256 + 128;
        gShimmerDepth[i] = int32_t(((((int64_t(1048576) * 53760 / (z * z)) << 20) / z) * (8192 + z) / 8192) >> 12);
    }
    for (int32_t i = 0; i < 8; i++) {
        gShimmerRunCount[i] = 0;
    }
    gShimmerHeightCount = 0;
    for (int32_t i = 0; i < SHIMMER_HEIGHTS; i++) {
        gShimmerSlotOwed[i] = -1;
    }
    // no room for art: lines alone, of this piece's width
    gShimmerPieces[0].w = 5;
    gShimmerPieces[0].kind = 2;
    gShimmerPieces[0].count = 1;
    gShimmerSpriteDd = 0x7FFFFFFF;
    int32_t made = 0;
    uint32_t tables = 0;
    uint16_t colours[SHIMMER_TABLES] = {};
    if (vram && art)
    {
        uint32_t at = (vram + 7) & ~7u;
        const uint32_t end = vram + SHIMMER_VRAM_BYTES;
        volatile uint16_t* const base = (volatile uint16_t*)VDP1_VRAM;
        const int32_t own = (art[0] << 8) | art[1];
        const int32_t ownR = own & 31, ownG = (own >> 5) & 31, ownB = (own >> 10) & 31;
        tables = at >> 3;
        for (int32_t t = 0; t < SHIMMER_TABLES; t++)
        {
            const int32_t add = 8 - 2 * t;
            const int32_t r = X_CLAMP_5(ownR + add), g = X_CLAMP_5(ownG + add), b = X_CLAMP_5(ownB + add);
            colours[t] = uint16_t(0x8000 | (b << 10) | (g << 5) | r);
            for (int32_t i = 0; i < 16; i++) {
                base[(at + t * 32 + i * 2) >> 1] = i ? colours[t] : 0;
            }
        }
        at += SHIMMER_TABLES * 32;
        const int32_t pieces = min(int32_t(art[2]), PIECES_MAX);
        const uint8_t* source = art + 4;
        for (int32_t p = 0; p < pieces; p++)
        {
            const int32_t w = source[0], h = source[1];
            const int32_t wide = (w + 7) & ~7;
            if (at + wide / 2 * h > end)
                break;
            ShimmerPiece &piece = gShimmerPieces[made];
            piece.w = uint8_t(w);
            piece.kind = source[2];
            piece.count = source[3];
            source += 4;
            for (int32_t y = 0; y < h; y++)
            {
                const int32_t row = (source[2 * y] << 8) | source[2 * y + 1];
                for (int32_t x = 0; x < wide; x += 4)
                {
                    uint32_t word = 0;
                    for (int32_t k = 0; k < 4; k++)
                    {
                        const int32_t xx = x + k;
                        const bool on = xx < w && (row & (0x8000 >> xx));
                        word = (word << 4) | (on ? 1 : 0);
                    }
                    base[(at + y * (wide / 2) + x / 2) >> 1] = uint16_t(word);
                }
            }
            piece.art = ((at >> 3) << 16) | ((wide >> 3) << 8) | h;
            piece.halfW = uint8_t(w >> 1);
            piece.halfH = uint8_t(h >> 1);
            at = (at + wide / 2 * h + 7) & ~7u;
            made++;
            source += 2 * h;
        }
        if (made) {
            gShimmerSpriteDd = 256;     // a pixel of the texture is a quarter of the frame's pixels and more
        }
    }
    shimmersBag(max(made, 1));
    for (int32_t age = 0; age < 8; age++)
    {
        const int32_t dimmer = kShimmerAges[age] & 0x7F;
        const uint32_t mesh = kShimmerAges[age] & 0x80 ? PMOD_MESH : 0;
        for (int32_t level = 0; level < SHIMMER_TABLES; level++)
        {
            const int32_t tone = min(level + dimmer, SHIMMER_TABLES - 1);
            gShimmerW1[age][level] = pair(PMOD_ECD_OFF | PMOD_LUT16 | mesh, tables + tone * 4);
            gShimmerW1[age][SHIMMER_TABLES + level] = pair(PMOD_NO_ECD_SPD, colours[tone]);
        }
    }
}

static inline int32_t absOf(int32_t v)
{
    return v < 0 ? -v : v;
}

static_assert(offsetof(ShimmerSheet, frame) == 32 && offsetof(ShimmerSheet, runs) == 44 &&
              offsetof(ShimmerSheet, wx) == 72 && offsetof(ShimmerSheet, oz) == 96 &&
              offsetof(ShimmerSheet, lineShift) == 124 && offsetof(ShimmerSheet, top) == 176, "shimmers.s");

// One side of the room's clip, for facesShimmersBornAsm: a value linear in a sector's x and z.
static void shimmerSide(ShimmerSide &p, int32_t side, int32_t sign, int32_t o, int32_t e, int32_t f, int32_t oz, int32_t ez, int32_t fz)
{
    p.o = sign * (o - side * (oz >> 8));
    p.e = sign * (e - ((side * ez) >> 8));
    p.f = sign * (f - ((side * fz) >> 8));
    p.past = ((absOf(p.e) + absOf(p.f)) >> 1) + 512;    // 512: what the sums round off
}

// a * b >> 16
static inline int32_t shimmerQ16(int32_t a, int32_t b)
{
    int32_t high, low;
    asm volatile("dmuls.l %2, %3\n\tsts mach, %0\n\tsts macl, %1\n\txtrct %0, %1"
                 : "=&r"(high), "=&r"(low) : "r"(a), "r"(b) : "macl", "mach");
    return low;
}

static inline int16_t shimmerRow(int32_t m)
{
    return int16_t(m >= 16384 ? 32767 : m <= -16384 ? -32767 : m * 2);
}

// A height of water's view: in order of first seen in the level, so shimmers kept can go by it.
static int32_t shimmerHeightAt(int32_t y)
{
    for (int32_t i = 0; i < gShimmerHeightCount; i++)
    {
        if (gShimmerHeightY[i] == y)
            return i * int32_t(sizeof(ShimmerView));
    }
    if (gShimmerHeightCount == SHIMMER_HEIGHTS)
        return -1;
    gShimmerHeightY[gShimmerHeightCount] = int16_t(y);
    return gShimmerHeightCount++ * int32_t(sizeof(ShimmerView));
}

// Who has which of the frame's shimmers: the first to come has the new ones and this frame's
// generation, each older generation whoever takes it; and that the older ones may be begun on.
static uint8_t gShimmerClaims[8] __attribute__((aligned(16)));
static volatile uint32_t gShimmerReady __attribute__((aligned(16)));

void facesShimmersReset()
{
    for (int32_t k = 0; k < 8; k++) {
        *uncached(gShimmerClaims + k) = 0;
    }
    *uncached(&gShimmerReady) = 0;
}

// This frame's new shimmers, the views all generations are drawn by first.
static void shimmersBorn(ShimmerSheet &s, const FaceRoom* rooms, uint32_t count, const RoomLevel* level,
                         const RoomGeometry* geometry, const uint8_t* fades, uint32_t frame)
{
    const int16_t* const m = rooms[0].m;
    for (uint32_t f = gShimmerLastFrame + 1, k = 0; f <= frame && k < 8; f++, k++) {
        gShimmerRunCount[f & 7] = 0;
    }
    gShimmerLastFrame = frame;

    s.depth = gShimmerDepth;
    s.bag = gShimmerBag;

    // the camera in the world
    const RoomLevel &first = level[rooms[0].room];
    const int32_t camX = rooms[0].camera[0] + (first.x << 8);
    const int32_t camY = rooms[0].camera[1] + first.yTop;
    const int32_t camZ = rooms[0].camera[2] + (first.z << 8);
    const int16_t x0 = shimmerRow(m[0]), x1 = shimmerRow(m[2]);
    const int16_t y0 = shimmerRow(m[3]), y1 = shimmerRow(m[5]);
    const int16_t z0 = shimmerRow(m[6]), z1 = shimmerRow(m[8]);
    const int32_t xBase = -int32_t((int64_t(x0) * camX + int64_t(x1) * camZ) >> 3);
    const int32_t yBase = -int32_t((int64_t(y0) * camX + int64_t(y1) * camZ) >> 3);
    const int32_t zBase = -int32_t((int64_t(z0) * camX + int64_t(z1) * camZ) >> 3);

    // each height's view; a height first seen below gets its own as it's seen
    const auto makeView = [&](int32_t h)
    {
        const int32_t dy = gShimmerHeightY[h] - camY;
        ShimmerView &v = gShimmerViews[h];
        v.z0 = z0, v.z1 = z1, v.x0 = x0, v.x1 = x1, v.y0 = y0, v.y1 = y1;
        v.zSum = zBase + ((m[7] * dy) >> 2);
        v.xSum = xBase + ((m[1] * dy) >> 2);
        v.ySum = yBase + ((m[4] * dy) >> 2);
    };
    for (int32_t h = 0; h < gShimmerHeightCount; h++) {
        makeView(h);
    }

    const uint8_t seen = uint8_t(frame);
    for (uint32_t i = 0; i < count; i++) {
        gShimmerSeen[uint8_t(rooms[i].room)] = seen;
    }
    *uncached(&gShimmerReady) = 1;

    // the new ones
    ShimmerRun* const runs = gShimmerRuns[frame & 7];
    int32_t runCount = 0;
    ShimmerLife* const lives = gShimmerLives[frame & 7];
    s.lives = lives;
    s.livesEnd = lives + SHIMMER_BORN_MAX;
    const int32_t owed = (16 * 256) / SHIMMER_ONE_IN;
    bool roomLeft = true;
    for (uint32_t i = 0; i < count; i++)
    {
        const FaceRoom &room = rooms[i];
        const uint16_t* after = (const uint16_t*)geometry[room.room].water;
        if (!after || !after[3] || !roomLeft || (fades && fades[room.room]))
            continue;
        const uint8_t* water = (const uint8_t*)(after + 3);
        const RoomLevel &r = level[room.room];
        const int16_t* const rm = room.m;
        const int32_t ex = rm[0] * 16, ey = rm[3] * 16, ez = rm[6] * 16;    // a sector along x, on the view
        const int32_t fx = rm[2] * 16, fy = rm[5] * 16, fz = rm[8] * 16;    // ... along z
        s.turn = room.room * 97;
        s.wx = (r.x << 5) + 64;
        s.wz = (r.z << 5) + 64;
        s.ez = ez;
        s.fz = fz;
        s.x0 = room.clip[0];
        s.y0 = room.clip[1];
        s.x1 = room.clip[2];
        s.y1 = room.clip[3];
        const int32_t reach = (absOf(ez) + absOf(fz)) >> 1;
        s.reachZ = reach;
        s.nearZ = (NEAR_PLANE << 8) - reach;
        const int32_t farZ = (SHIMMER_FAR << 8) + reach;
        const int32_t cx0 = room.clip[0] - (FRAME_WIDTH >> 1), cy0 = room.clip[1] - (FRAME_HEIGHT >> 1);
        const int32_t cx1 = room.clip[2] - (FRAME_WIDTH >> 1), cy1 = room.clip[3] - (FRAME_HEIGHT >> 1);

        int32_t sheets = (water[0] << 8) | water[1];
        const uint8_t* p = water + 2;
        for (; sheets > 0 && roomLeft; sheets--)
        {
            const int32_t y = int16_t((p[0] << 8) | p[1]);
            const int32_t up = p[2];
            const int32_t bx0 = p[4], bz0 = p[5], bx1 = p[6], bz1 = p[7];
            const uint8_t* const counts = p + 8;
            p += 16;
            int32_t sectors = 0;
            for (int32_t k = 0; k < 8; k++) {
                sectors += counts[k];
            }
            const uint8_t* const list = p;
            p += sectors * 3 + (sectors & 1);
            const int32_t relY = y - r.yTop;
            const int32_t height = room.camera[1] - relY;
            const int32_t known = gShimmerHeightCount;
            const int32_t viewAt = shimmerHeightAt(y);
            if (gShimmerHeightCount != known) {
                makeView(known);
            }
            if ((height < 0) != (up != 0) || viewAt < 0 || runCount == SHIMMER_RUNS)
                continue;
            s.view = (const uint8_t*)gShimmerViews + viewAt;
            s.owed = absOf(height) * owed;
            // for the first 8 slots, the z past which a sector doesn't owe that many: once a frame a height
            const int32_t heightIndex = viewAt / int32_t(sizeof(ShimmerView));
            int32_t* const slotZ = gShimmerSlotZ[heightIndex];
            if (gShimmerSlotOwed[heightIndex] != s.owed)
            {
                gShimmerSlotOwed[heightIndex] = s.owed;
                int32_t step = 80;
                slotZ[0] = SHIMMER_FAR << 8;
                for (int32_t k = 1; k < 8; k++)
                {
                    while (step > 0 && shimmerQ16(gShimmerDepth[step], s.owed) < k << 4) {
                        step--;
                    }
                    slotZ[k] = (step + 1) << 16;
                }
            }
            const int32_t vy = relY >> 6;
            // the sheet's first sector's middle
            const int32_t ox = rm[1] * vy + room.t[0] + ((ex + fx) >> 1);
            const int32_t oy = rm[4] * vy + room.t[1] + ((ey + fy) >> 1);
            s.oz = rm[7] * vy + room.t[2] + ((ez + fz) >> 1);
            shimmerSide(s.right, cx1, 1, ox, ex, fx, s.oz, ez, fz);
            shimmerSide(s.left, cx0, -1, ox, ex, fx, s.oz, ez, fz);
            shimmerSide(s.bottom, cy1, 1, oy, ey, fy, s.oz, ez, fz);
            shimmerSide(s.top, cy0, -1, oy, ey, fy, s.oz, ez, fz);
            const int32_t nearest = s.oz + (ez > 0 ? ez * bx0 : ez * bx1) + (fz > 0 ? fz * bz0 : fz * bz1) - reach;
            ShimmerLife* const from = (ShimmerLife*)s.lives;
            const uint8_t* q = list;
            for (uint32_t k = 0; k < 8 && roomLeft; k++)
            {
                // those starting on this frame in 8: this frame's slot is this one of the first 8
                const int32_t n = counts[k];
                const uint32_t slot = (frame - k) & 7;
                s.oneZ = min(slotZ[slot] + reach, farZ);
                if (n && nearest <= s.oneZ && !facesShimmersBornAsm(&s, q, n, slot)) {
                    roomLeft = false;
                }
                q += n * 3;
            }
            const int32_t born = int32_t((ShimmerLife*)s.lives - from);
            if (born)
            {
                runs[runCount].count = uint8_t(born);
                runs[runCount].room = uint8_t(room.room);
                runs[runCount].view = uint16_t(viewAt);
                runCount++;
            }
        }
    }
    gShimmerRunCount[frame & 7] = runCount;
}

int32_t facesShimmersFrame(const FaceRoom* rooms, uint32_t count, const RoomLevel* level, const RoomGeometry* geometry,
                           const uint8_t* fades, CommandList &list, uint32_t frame)
{
    if (!count)
        return 0;
    ShimmerSheet s;
    s.list = &list;
    s.stop = list.end - SHIMMER_ROOM_LEFT * 8;
    s.divTable = divTable;
    s.pieces = gShimmerPieces;
    s.views = gShimmerViews;
    s.seen = gShimmerSeen;
    s.frame = frame;
    s.spriteDd = gShimmerSpriteDd;
    s.limit = SHIMMER_LIMIT;

    uint32_t* const began = list.cmd;
    const bool first = tasClaim(uncached(gShimmerClaims));
    if (first)
    {
        shimmersBorn(s, rooms, count, level, geometry, fades, frame);
    }
    else
    {
        while (!*uncached(&gShimmerReady)) {
            busPause();
        }
    }
    for (uint32_t age = first ? 0 : 1; age < 8; age++)
    {
        if (age && !tasClaim(uncached(gShimmerClaims + age)))
            continue;
        const uint32_t born = (frame - age) & 7;
        s.runs = gShimmerRunCount[born];
        if (!s.runs)
            continue;
        s.lineShift = (kShimmerAges[age] & 0x80) != 0;
        if (!facesShimmersDrawAsm(&s, gShimmerLives[born], (const uint8_t*)gShimmerRuns[born], gShimmerW1[age]))
            break;
    }
    return (list.cmd - began) / (sizeof(Command) / sizeof(uint32_t));
}

#endif

// --- rooms through facesroom.s ------------------------------------------

static_assert(sizeof(RoomMaterial) == 64 && offsetof(RoomMaterial, key) == 8 &&
              offsetof(RoomMaterial, mips) == 12 && offsetof(RoomMaterial, lines) == 14 &&
              offsetof(RoomMaterial, sizes) == 18 && offsetof(RoomMaterial, frame) == 32 &&
              offsetof(RoomMaterial, w2) == 36 && sizeof(RoomVariant) == 16 &&
              offsetof(RoomVariant, shading) == 14 && offsetof(RoomRun, parity) == 16 &&
              offsetof(RoomRun, list) == 44 && offsetof(RoomRun, plain) == 56 &&
              offsetof(RoomRun, variants) == 60 && offsetof(RoomRun, room) == 64 &&
              offsetof(RoomRun, farBucket) == 268 && offsetof(RoomRun, carefulTri) == 272 &&
              offsetof(RoomRun, quads) == 276 && offsetof(RoomRun, pieceW0) == 292 &&
              offsetof(RoomRun, pieceMaterial) == 300 && offsetof(RoomRun, wibble) == 304 &&
              offsetof(RoomRun, phase) == 308 && offsetof(RoomRun, window) == 312 &&
              offsetof(RoomRun, tiles) == 328 && offsetof(RoomRun, near) == 332 &&
              offsetof(RoomRun, voidWay) == 336 &&
              offsetof(RoomRun, boxNear) == 340 && offsetof(RoomRun, boxCount) == 344 &&
              offsetof(RoomRun, boxes) == 348 && offsetof(RoomRun, points) == 352 &&
              offsetof(RoomRun, fullOut) == 356 && offsetof(RoomRun, shadeOf) == 360 &&
              offsetof(RoomRun, edgeLines) == 364 &&
#ifdef HUE_ROWS
              offsetof(RoomRun, hue) == 368 && offsetof(RoomRun, water) == 372 &&
              offsetof(HueShading, greys) == 12 && offsetof(HueShading, levels) == 16 &&
              offsetof(RoomRun, centre) == 376 && offsetof(RoomRun, fan) == 378 && offsetof(RoomRun, fanLimit) == 380 &&
#else
              offsetof(RoomRun, centre) == 368 && offsetof(RoomRun, fan) == 370 && offsetof(RoomRun, fanLimit) == 372 &&
#endif
              sizeof(RoomBox) == 20 && offsetof(RoomBox, lo) == 8 && offsetof(RoomBox, hi) == 14 &&
              offsetof(CommandList, voidX0) == 48 &&
              offsetof(CommandList, voidArea) == 64 &&
              offsetof(RoomMaterial, quadrant) == 30 && offsetof(RoomMaterial, quads) == 60 &&
              offsetof(FaceRoom, points) == 8 && offsetof(FaceRoom, quadsCount) == 16 &&
              offsetof(FaceRoom, facing) == 20 && offsetof(FaceRoom, camera) == 32 &&
              offsetof(DetailSlot, frame) == 4 && sizeof(DetailSlot) == 8, "facesroom.s's layouts");
#ifndef RENDER_LAB
static_assert(DETAIL_TILES == 7 && DETAIL_QUADS_TURNED == 8, "facesroom.s's variants");
#endif

void facesRoomMaterials(const RoomTextures &t, RoomMaterial* materials, int32_t count)
{
    for (int32_t i = 0; i < count; i++)
    {
        const Texture &tex = t.textures[i];
        RoomMaterial &m = materials[i];
        uint32_t w[3];
        const uint32_t cached = FACE_DETAIL | FACE_DETAIL_WHOLE;
        roomMaterial(t, i | cached, w);
        m.w0 = w[0];
        m.w1 = w[1];
        m.key = cacheable(t, i) ? tex.reserved - 1 : -1;
        m.colour = tex.color;
        m.mips = tex.size & 7 ? 0 : tex.size & 0x010F ? 1 : 2;
        m.skip = ((tex.attr & TEX_ATTR_AKILL) != 0) | (tex.attr & TEX_ATTR_SPARSE) | (63 << 2);
        m.lines[0] = (tex.size >> 8) << 6;
        m.lines[1] = (tex.size & 0xFF) << 3;
        for (uint32_t v = 0; v < 6; v++)
        {
            uint32_t level = v >> 1;
            uint32_t flags = i | cached | (v & 1 ? FACE_DETAIL_TURNED : 0) |
                             (level ? FACE_DETAIL_MIP : 0) | (level == 2 ? FACE_DETAIL_MIP2 : 0);
            roomMaterial(t, flags, w);
            m.sizes[v] = w[2] & 0xFFFF;
            m.w2[v] = 0;
        }
        m.quadrant = (tex.size >> 8) * (tex.size & 0xFF) / 2;
        m.frame = ~t.frame;
        m.quads = 0;
    }
}

#ifdef RENDER_LAB
static void roomCareful(RoomRun* run, const RoomQuad* q)
{
    roomQuadCareful(*run->room, *run->textures, *run->split, *run->list, *q);
}
#else
NEAR_CODE static void roomCareful(RoomRun* run, const RoomQuad* q)
{
    roomQuadNear(*run->room, *run->textures, *run->split, *run->list, *q, false);
}

NEAR_CODE static void roomCarefulTri(RoomRun* run, const RoomQuad* q)
{
    roomQuadNear(*run->room, *run->textures, *run->split, *run->list, *q, true);
}

NEAR_CODE static int32_t roomTiles(RoomRun* run, uint32_t key, uint32_t size, uint32_t variant)
{
    RoomTextures &t = *run->textures;
    int32_t slot = int32_t(t.keys[variant][key]) - 1;
    if (slot < 0)
    {
        slot = t.miss(key, size, variant);
        if (slot < 0)
            return 0;
    }
    t.slots[slot].frame = t.frame;
    return (t.pools[0] + slot * DETAIL_SLOT_SIZE) >> 3;
}
#endif

void facesRoomsBegin(RoomRun &run, RoomTextures &t, RoomSplit &split, CommandList &list)
{
    static const uint8_t kVariants[6] = { DETAIL_WHOLE, DETAIL_TURNED, DETAIL_MIP1, DETAIL_MIP1_TURNED,
                                          DETAIL_MIP2, DETAIL_MIP2_TURNED };
    run.materials = t.materials;
    run.frame = t.frame;
    run.lod = t.lod;
    run.edgeLines = t.edgeLines;
    run.centre = -OT_CENTRE;
    run.fan = OT_FAN;
    run.fanLimit = OT_FAN_LIMIT;
#ifdef SLIVER_TOGGLE
    if (t.edgeLines == EDGE_SLIVERS && *(volatile int32_t*)uncached(&gSliversOff)) {
        run.edgeLines = EDGE_ON;
    }
#endif
    run.fullOut = ~t.frame;
    run.end = list.end;
    run.heads = list.heads;
#ifdef DEPTH_STUDY
    run.study = list.study;
#endif
    run.tails = list.tails;
    // the level's shades as they stand (the ring's fade), beside the textures' (facesroom.s)
#ifdef FINE_LIGHT
    if (gShadeRebase.global[0] != list.shadeGouraud[SHADE_PLAIN] ||
        gShadeRebase.global[ROOM_SHADES * 5 / 8] != list.shadeGouraud[SHADE_PLAIN + 20])
#endif
    {
        for (int32_t g = 0; g < ROOM_SHADES; g++) {
            gShadeRebase.global[g] = list.shadeGouraud[SHADE_PLAIN + (g >> SHADE_FINE)];
        }
#ifdef FINE_COMPACT
        for (int32_t s = 0; s < 128; s++) {
            gRebaseCompact[0][s] = stepsOf(gShadeRebase.global[128 + s]);
        }
#endif
    }
#ifdef FINE_COMPACT
    run.compact = &gRebaseCompact[0][0];
    run.conv = gConv + 18;
#endif
    run.shadeGouraud = (const uint16_t*)&gShadeRebase;
    run.shadeOf = gRebaseShadeOf;
#ifdef HUE_ROWS
    run.hue = gHue.byShade ? &gHue : nullptr;
#endif
    run.shade = list.shade;
    run.shadeLevel = list.shadeLevel;
    run.list = &list;
    run.miss = t.miss;
    run.careful = roomCareful;
#ifdef RENDER_LAB
    run.carefulTri = nullptr;
    run.near = nullptr;
#else
    run.carefulTri = roomCarefulTri;
    run.near = facesRoomNear;
    run.quads.keys = t.keys[DETAIL_QUADS];
    run.quads.frames = &t.slots[0].frame;
    run.quads.pool = t.pools[0] >> 3;
    run.quads.step = DETAIL_SLOT_SIZE >> 3;
    run.quads.variant = DETAIL_QUADS;
    run.tiles = roomTiles;
#endif
    for (uint32_t v = 0; v < 6; v++)
    {
        RoomVariant &rv = run.dry[v];
        uint32_t level = v >> 1;
        rv.keys = t.keys[kVariants[v]];
        rv.frames = &t.slots[detailPoolStart(level)].frame;
        rv.pool = t.pools[level] >> 3;
        rv.step = (DETAIL_SLOT_SIZE >> 2 * level) >> 3;
        rv.size = offsetof(RoomMaterial, sizes) + 2 * v;
        rv.turned = v & 1;
#ifdef HUE_ROWS
        rv.shading = run.hue ? SHADING_HUE : level ? SHADING_FAR : SHADING_NEAR;
#else
        rv.shading = level ? SHADING_FAR : SHADING_NEAR;
#endif
        rv.variant = kVariants[v];
        run.wet[v] = rv;
        run.wet[v].shading = SHADING_WATER;
    }
    run.textures = &t;
    run.split = &split;
    run.farBucket = gViewFar >> OT_SHIFT;
    run.voidWay = *uncached(&gFacesVoidWay);
    run.boxes = run.roomBoxes;
    run.seen = nullptr;
    run.seenCount = 0;
}

#ifdef STEPWISE
StepMark gStepMarks[2][STEP_MARKS];
uint32_t gStepHead[2], gStepUploaded[2];
#endif

// A room point's coordinate is its byte << 8, so past a side at v is a byte over
// roomByteUnder(v) or under roomByteOver(v), held to what's beyond any byte.
#define ROOM_BYTES  256

static inline int32_t roomByteUnder(int32_t v)
{
    v >>= 8;
    return v < -1 ? -1 : v > ROOM_BYTES ? ROOM_BYTES : v;
}

static inline int32_t roomByteOver(int32_t v)
{
    v = -(-v >> 8);
    return v < -1 ? -1 : v > ROOM_BYTES ? ROOM_BYTES : v;
}

// The frame's boxes over the room's window that some of it can lie behind.
static void facesRoomBoxes(const FaceRoom &room, RoomRun &run)
{
    int32_t n = 0, nearest = 0x7FFF;
    const int32_t* w = room.clip;
    for (int32_t i = 0; i < run.seenCount; i++)
    {
        const BoxSeen &s = run.seen[i];
        if (s.x1 < w[0] || s.x0 > w[2] || s.y1 < w[1] || s.y0 > w[3])
            continue;
        RoomBox &b = run.roomBoxes[n];
        bool some = true;
        for (int32_t k = 0; k < 3; k++)
        {
            int32_t lo = roomByteUnder(s.lo[k] + room.camera[k]);
            int32_t hi = roomByteOver(s.hi[k] + room.camera[k]);
            some = some && lo < ROOM_BYTES - 1 && hi > 0;
            b.lo[k] = int16_t(lo);
            b.hi[k] = int16_t(hi);
        }
        if (!some)
            continue;
        b.x0 = s.x0;
        b.y0 = s.y0;
        b.x1 = s.x1;
        b.y1 = s.y1;
        nearest = s.near < nearest ? s.near : nearest;
        n++;
    }
    run.boxCount = n;
    // every face to .Lbehind, which passes the marked over (rooms.cpp jobsMake)
    run.boxNear = room.phase < 0 ? -0x8000 : nearest;
}

void facesRoom(const FaceRoom &room, RoomRun &run)
{
#ifdef STEPWISE
    stepMark(0, *run.list, STEP_ROOM | room.room);
#endif
    bool water = room.flags & FACE_WATER;
    run.vertices = room.vertices;
#ifdef HUE_ROWS
    run.plain = water ? SHADING_WATER : run.hue ? SHADING_HUE : SHADING_PLAIN;
    run.water = water ? -1 : 0;
#else
    run.plain = water ? SHADING_WATER : SHADING_PLAIN;
#endif
    run.variants = water ? run.wet : run.dry;
    run.room = &room;
    run.wibble = room.ripple ? kWibble : nullptr;
    run.phase = room.phase;
    for (int32_t i = 0; i < 4; i++) {
        run.window[i] = room.clip[i];
    }
    run.points = room.points;
    facesRoomBoxes(room, run);
    facesRoomAsm(&room, &run);
}

const FaceSet* facesShadow()
{
    struct Shadow
    {
        FaceSet set;
        FaceQuad quads[3];
    };
    static const Shadow shadow = {
        { 3, 0, 0, 0 },
        { { { 0 * 8, 1 * 8, 2 * 8, 7 * 8 }, MAT_SHADOW, 0 },
          { { 7 * 8, 2 * 8, 3 * 8, 6 * 8 }, MAT_SHADOW, 0 },
          { { 6 * 8, 3 * 8, 4 * 8, 5 * 8 }, MAT_SHADOW, 0 } }
    };
    return &shadow.set;
}

// facesother.s's layouts
static_assert(offsetof(CommandList, sprites) == 44 && offsetof(Face, indices) == 8 && sizeof(Sprite) == 16 &&
              offsetof(Sprite, attr) == 6, "facesother.s's layouts");

void facesOtherFan(const Face* face, const Vertex* half, int32_t depth, CommandList* list)
{
#ifdef DEPTH_STUDY
    const Vertex* v = (const Vertex*)((const uint8_t*)half + face->indices[0]);
    if (face->flags >> FACE_TYPE_SHIFT == 6 && depth > 2 && list->cmd != list->end) {
        depthStudy(*list, v, v, v, v);
    }
#endif
    // (the menus' layers, 0 to 2, as they are: a layer's step is less than a bucket's)
    if (uint32_t(depth - 3) < OT_SIZE - 1 - 3) {
        depth = facesFanPoint(((const Vertex*)((const uint8_t*)half + face->indices[0]))->x, depth);
    }
    facesOtherAsm(face, half, depth, list);
}

}

#ifdef RENDER_LAB
#include "labfaces.inc"
#endif
