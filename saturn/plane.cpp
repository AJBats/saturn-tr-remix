// A screen point (H, V) looks along H x + V y + F z in the world, x, y and z the view's
// axes, F the focal length. It meets a plane at the camera plus that ray times t, where t
// brings its y to the plane. Without roll t depends on the line alone, so VDP2's line
// scale carries it and its matrix the rest:
//
//   Xs = k (A (H - Px) + B (V - Py) + C (Zst - Pz)) + Cx + Mx
//
// with Zst - Pz = -256, so that C is the z row times F / 256, the matrix MATRIX_TIMES those
// rows, k = t / (16 MATRIX_TIMES) (16 world units a texel), and M the camera's place on the
// map. A ceiling meets the same rays above the horizon: only t differs.
//
// k comes from a table that never changes, Sonic Jam's way: 8,192 entries, entry i for a
// ray's down / height = 1.6 i (down in 2^14), so that on a line the entry is linear in the
// line, and each frame only where each set starts reading it and its step a line. An entry
// holds k = 2^24 / (down / height), which holds whatever the focal length; the far cut in its
// top bit; and in its next 7 bits the ray's depth in steps of 256.
//
// The game's fog, and under water its fading red, darken the plane by depth. The room shades take
// a texel down by steps off each channel that its texture's curve sets by its light (render.cpp
// rebaseCurve), the fog taking its light down a level each 256 units; the plane takes the same
// steps off every pixel at a depth, so the packer gives each set the steps its tiles lose at each
// level of fog, on average over their lights and curves. Two ways, planes.txt's `fog` choosing:
//
// The line colour screen: colour offset A (screen.cpp), which only the plane takes, holds the
// level's fixed steps (Info lineSteps) off, and each pixel's depth, the table's 7 bits, picks a
// line colour that VDP2 adds back: what its fog leaves of them. Nothing for the CPU while the
// picture's drawn, but the add stops at 31, so a channel brighter than 31 less the steps is cut.
//
// By line (`fog lines`): without roll a line's depth is one depth too, so offset A alone is set
// again at each line where the fog changes, in the hblank before it (system.cpp atLines): every
// colour kept. Where the fog changes on every line, near the horizon, the offset changes every
// third line (fogThin), and a line late or early, as a step of 8 (of 255) off.
//
// As with a face, water's colour goes by the room or the camera: a floor flooded shows it from
// above the water too, the dry ceiling over it only with the camera under. So each set's lines
// take the fog dry or wet.
//
// A set reads the table from line 0, and looking up that's far above a floor's horizon: its
// start lies before the table, by as many entries as the lines above the horizon come to. An
// address below 0 doesn't wrap on the Saturn: the floor's lines then read elsewhere, so the table
// sits as high in its 16 bits of address as bank B0 allows, and a camera nearer the floor than
// that leaves room for is taken for further off.

#include "plane.h"
#include "hw.h"
#include "screen.h"
#include "system.h"

#include <stdint.h>

extern "C" int32_t gFocalScale, gFocalScaleY;

#define CELLS_AT        0x40000     // bank B0: the cells, the table, each line's line colour word, the parameters
#define LINE_WORDS_AT   0x5FD00     // past the table: the line colour screen's word for each line, its set's colours
#define PARAMS_AT       0x5FF00
#define TABLE_AT        0x57D00     // tools/planepack.py TABLE_AT
#define TABLE_ROOM      ((TABLE_AT - CELLS_AT) / 4)     // entries below it in the address's 16 bits
#define SET_B_LONGS     (0x80 / 4)
#define NAMES_AT        0x60000     // bank B1: the names, 4 KB a page
#define NAMES_PAGE      0x1000
#define B1_END          0x7FF00

#define RAMCTL_TEXT     0x0300      // banks split, none for rotation (screen.cpp)
#define RAMCTL_RBG0     0x13B0      // ... 2048 colours, B0 RBG0's cells, B1 its names
#define NO_ACCESS       0xFFFF
#define CPU_ACCESS      0xEEEE
#define CHCTLB_R0       0x0100      // RBG0: 16 colours, 2 x 2 cells
#define PNCR_TWO_WORD   0x0000
#define KTCTL_FIXED     0x1111      // coefficients, both sets: a line's, two words, kx = ky, the depth on top
#ifdef HUE_ROWS
#define KTCTL_HUE       0x0101      // ... no line colour of the table's: on hue rows it's black everywhere
#endif
#define RBG0_PRIORITY   1           // under the picture (2) and the frames (6)
#define RPMD_A          0
#define RPMD_B          1
#define RPMD_WINDOW     3
#define WCTLD_RPW1      0x0008      // inside window 1 is set B
#define LAST_DOT_X      702         // in half dots, at 352 wide

#define PLANE_NONE      0x7FFFFFFF  // a height the level hasn't: tools/planepack.py NO_PLANE
#define NO_ORIGIN       -32768      // tools/planepack.py's: a set's map repeats
#define PLSZ_OVER_A     10          // set A's screen-over: 0 repeat the map, 2 transparent past it
#define PLSZ_OVER_B     14          // ... set B's
#define OVER_TRANSPARENT 2
#define SECTOR_SHIFT    10
#define MAP_REACH       (62 << SECTOR_SHIFT)    // a camera further from a map than this sees none of it
                                                // (the far cut is 20 sectors, the map 32), and VDP2's
                                                // map coordinates hold no more than 8192 texels
#define PALETTES        112         // tools/planepack.py PALETTES
#define LINE_FLOOR      0x0700      // in CRAM, past them: the floor's line colours, one a depth step
#define LINE_CEILING    0x0780      // ... the ceiling's
#define LINE_COLOURS    128         // ... the table's 7 bits of depth
#define LCTAU_BY_LINE   0x8000      // a word for each line
#define LNCLEN_R0       0x0010      // RBG0's colour calculation takes the line colour screen
#ifdef HUE_ROWS
#define RAMCTL_RBG0_HUE 0x23B0      // ... CRAM as 1024 colours of 8 bits a channel
#endif
#define CCCTL_ADD_R0    0x0110      // ... added, RBG0 alone

#define CENTER_X        176
#define CENTER_Y        (SCREEN_HEIGHT / 2)
#define FOCAL           256
#define LAST_LINE       (SCREEN_HEIGHT - 1)
#define MATRIX_TIMES    4           // the matrix's 10 fraction bits go furthest big
#define WORLD_TEXEL_SHIFT 4         // 16 world units a texel
#define ROW_TIMES       (MATRIX_TIMES * 4)  // rows 1 << 14, as VDP2 reads 16.16

#define DEPTH_ENTRIES   8192
#define DEPTH_BYTES     (DEPTH_ENTRIES * 4)
#define DEPTH_K         10485760    // 2^24 / 1.6: k at entry 1
#define DEPTH_Z         2147840     // focal length (209.75, retail's camera) x 2^14 / 1.6: a ray's depth at entry 1
#define DEPTH_SCALE     13424       // that focal length as gFocalScale has it
#define DEPTH_FAR       20480       // the renderer's farthest far cut (planeFar)
#define DEPTH_LIMIT_SHIFT 16        // down / height no more than 8192 x 8 / 5: a height no less than down x 5 >> 16
#define TABLE_TIMES_5   5           // entries for down / height: 5 / 8
#define TABLE_OVER_8    8
#define KA_FRACTION     10          // bits of KAst and DKAst, the top 26 of their 16.16
#define DEPTH_STEP_SHIFT 8          // the table's depths in steps of 256
#define DEPTH_STEPS     81          // ... to the far cut

#define FOG_MIN         12288       // the renderer's: past it a shade darker each 256 units
#define FOG_LEVELS      32          // the fog's levels: the room shades' light, which reaches 0 at the far cut
#define FOG_STEPS       31          // the most steps of 8 (of 255) the plane's fog darkens it by
#define FOG_CHANGES     48          // the most changes in the fog by depth: 31 dry, under water its red too
#define FOG_LINES       64          // the most lines a frame's fog changes at: both sets'
#define FOG_THIN        3           // the fewest lines between the line interrupt's changes of it
#ifdef HUE_ROWS
#define FOG_THIN_HUE    3           // ... on hue rows, whose fog has more steps
#endif

#define DVSR            REG32(0xFFFFFF00)
#define DVDNTH          REG32(0xFFFFFF10)
#define DVDNTL          REG32(0xFFFFFF14)

// A frame's parameters: the rest of the table never changes. Its fog: from each of lines on,
// the plane's red and its green and blue darker by that many steps of 8.
struct Frame
{
    int32_t matrix[6];      // +1C A .. +30 F
    int32_t map[2][2];      // each set's +44 Mx, +48 My
    uint32_t reads[2][2];   // each set's +54 KAst, +58 DKAst
    int16_t ceilingBelow;   // the lines above this are the ceiling's, the rest the floor's
    uint8_t wet;            // the fog under water: 1 the floor's, 2 the ceiling's
    uint8_t fogCount;
    LineFog fog[FOG_LINES];
};

// The fog by the table's entries, dry or wet: entries past each change's (nearer) take its fog,
#ifdef HUE_ROWS
// till the next; those before the first take the far one's: how much it takes (gInfo.fog) and, under water, the
// steps more its red loses.
struct Fog
{
    struct { int16_t entry; uint8_t amount, water; } changes[FOG_CHANGES];
    int32_t count;
    uint8_t farAmount, farWater;
#else
// till the next; those before the first take the far one's. Its levels and, under water, the
// steps more its red loses.
struct Fog
{
    struct { int16_t entry; uint8_t level, water; } changes[FOG_CHANGES];
    int32_t count;
    uint8_t farLevel, farWater;
#endif
};

// Info.flags (tools/planepack.py FLOODS, UNION_CLIP): the flip map puts the floor under water; the level keeps the
// union clip (planes.txt clips union).
#define PLANE_FLOODS        1
#define PLANE_UNION_CLIP    2
#ifdef HUE_ROWS
#define PLANE_HUE           4       // tools/planepack.py HUE: its colours after the hue rows', 8 bits a channel; its fog multiplies
#endif

// tools/planepack.py's, at the end of the .PLC.
struct Info
{
    int32_t floorY, ceilingY;
    int32_t flags;          // PLANE_FLOODS, PLANE_UNION_CLIP
    int32_t lineSteps;      // the fog by the line colour screen: the steps of 8 offset A holds off; 0, by line
    uint8_t maps[2][16];    // each set's planes' pages
    int16_t origin[2][2];   // each set's map's first sector, x and z; NO_ORIGIN: it repeats across the level
    uint8_t fog[2][FOG_LEVELS];     // each set's steps of 8 off at each level of fog
    PlaneDip dips[PLANE_DIPS];      // room 0xFF: none
};

static bool gLevel;
static bool gBankOurs;
static uint32_t gCellsEnd;  // VRAM
static uint32_t gNamesEnd;
static Info gInfo;
static bool gWater;
static Frame gMade;         // the last view's
static Frame gPending;      // the list made's, till its plot
static Frame gLists[4];     // the lists' by their plots
#ifdef HUE_ROWS
static Fog gFog[2][2];      // the floor's and the ceiling's, dry and wet
#else
static Fog gFog[2];         // dry, wet
#endif
static int32_t gFogScale;   // the camera's focal length the fog was made for
static int32_t gWordsBelow; // the line colour screen's: where its words go from the ceiling's colours to the floor's,
static uint8_t gColoursWet; // ... the wet its colours were written for (Frame wet),
static int32_t gColoursScale;  // ... and the focal length; 0, to write

static inline volatile uint32_t* vram32(uint32_t at)
{
    return (volatile uint32_t*)(VDP2_VRAM + at);
}

// The line colour screen's word for each line, the ceiling's colours above `below`, the floor's from it: those
// between the last turn and this.
static void lineWordsWrite(int32_t below)
{
    volatile uint16_t* words = (volatile uint16_t*)(VDP2_VRAM + LINE_WORDS_AT);
    const int32_t end = below < gWordsBelow ? gWordsBelow : below;
    for (int32_t line = below < gWordsBelow ? below : gWordsBelow; line < end; line++) {
        words[line] = line < below ? LINE_CEILING : LINE_FLOOR;
    }
    gWordsBelow = below;
}

// Set s's line colours, dry or wet: at each of the table's depths what its fog leaves of the fixed steps, its
// red under water as much less again as fogWrite has it, the depths in retail's camera's proportion to the
// focal length's.
static void lineColoursWrite(int32_t s, uint32_t wet)
{
    volatile uint16_t* colours = (volatile uint16_t*)VDP2_CRAM + (s ? LINE_CEILING : LINE_FLOOR);
    const int32_t most = gInfo.lineSteps;
    for (int32_t i = 0; i < LINE_COLOURS; i++)
    {
        const int32_t z = (i << DEPTH_STEP_SHIFT) * gFogScale / DEPTH_SCALE;
        int32_t level = (z - FOG_MIN) >> DEPTH_STEP_SHIFT;
        level = level < 0 ? 0 : level > FOG_LEVELS - 1 ? FOG_LEVELS - 1 : level;
        int32_t greenBlue = gInfo.fog[s][level];
        int32_t red = wet && z > 1024 ? greenBlue + (((z - 1024) >> 10) << 1) : greenBlue;
        greenBlue = most - (greenBlue < most ? greenBlue : most);
        red = most - (red < most ? red : most);
        colours[i] = uint16_t((greenBlue << 10) | (greenBlue << 5) | red);
    }
}

// The buffers are changing to this list's frame, in this vertical blank.
static void listChanging(uint32_t plot)
{
    const Frame &f = gLists[plot & 3];
    volatile uint32_t* a = vram32(PARAMS_AT);
    volatile uint32_t* b = a + SET_B_LONGS;
    for (int32_t i = 0; i < 6; i++) {
        a[7 + i] = b[7 + i] = uint32_t(f.matrix[i]);
    }
    a[17] = uint32_t(f.map[0][0]);
    a[18] = uint32_t(f.map[0][1]);
    b[17] = uint32_t(f.map[1][0]);
    b[18] = uint32_t(f.map[1][1]);
    a[21] = f.reads[0][0];
    a[22] = f.reads[0][1];
    b[21] = f.reads[1][0];
    b[22] = f.reads[1][1];
    if (f.ceilingBelow <= 0)
    {
        VDP2_RPMD = RPMD_A;
    }
    else if (f.ceilingBelow >= SCREEN_HEIGHT)
    {
        VDP2_RPMD = RPMD_B;
    }
    else
    {
        VDP2_WPEY1 = uint16_t(f.ceilingBelow - 1);
        VDP2_RPMD = RPMD_WINDOW;
    }
    if (!gInfo.lineSteps)
    {
        atLines(f.fog, f.fogCount);
        return;
    }
    lineWordsWrite(f.ceilingBelow);
    for (int32_t s = 0; s < 2; s++)
    {
        if (gColoursScale != gFogScale || ((f.wet ^ gColoursWet) >> s & 1)) {
            lineColoursWrite(s, f.wet >> s & 1);
        }
    }
    gColoursWet = f.wet;
    gColoursScale = gFogScale;
}

void* planeCellsAt()
{
    return (void*)(VDP2_VRAM + CELLS_AT);
}

void* planeNamesAt()
{
    return (void*)(VDP2_VRAM + NAMES_AT);
}

bool planeLevel()
{
    return gLevel;
}

#ifdef HUE_ROWS
bool planeHue()
{
    return gLevel && (gInfo.flags & PLANE_HUE);
}

#endif
bool planeUnionClip()
{
    return gLevel && (gInfo.flags & PLANE_UNION_CLIP);
}

int32_t planeLineSteps()
{
    return gLevel ? gInfo.lineSteps : 0;
}

int32_t planeFloorY()
{
    return gLevel && gInfo.floorY != PLANE_NONE ? gInfo.floorY : 0x7FFFFFFF;
}

int32_t planeCeilingY()
{
    return gLevel && gInfo.ceilingY != PLANE_NONE ? gInfo.ceilingY : 0x7FFFFFFF;
}

const PlaneDip* planeDips(int32_t &count)
{
    count = 0;
    while (gLevel && count < PLANE_DIPS && gInfo.dips[count].room != 0xFF) {
        count++;
    }
    return gInfo.dips;
}

uint8_t* planeItemsAt(uint32_t bytes)
{
    if (!gLevel) {
        return (uint8_t*)(VDP2_BANK_B_END - bytes);
    }
    if (gNamesEnd + bytes <= B1_END) {
        return (uint8_t*)(VDP2_VRAM + B1_END - bytes);
    }
    if (gCellsEnd + bytes <= TABLE_AT) {
        return (uint8_t*)(VDP2_VRAM + TABLE_AT - bytes);
    }
    return nullptr;
}

// Room for bytes more beside the item textures at items, or none.
uint8_t* planeRingAt(const uint8_t* items, uint32_t bytes)
{
    const uint32_t at = uint32_t(items) - VDP2_VRAM;
    if (!gLevel) {
        return at >= VDP2_BANK_B - VDP2_VRAM + bytes ? (uint8_t*)(items - bytes) : nullptr;
    }
    const bool high = at >= NAMES_AT;       // the textures past the names
    if (at >= (high ? gNamesEnd : gCellsEnd) + bytes) {
        return (uint8_t*)(items - bytes);
    }
    return high && gCellsEnd + bytes <= TABLE_AT ? (uint8_t*)(VDP2_VRAM + TABLE_AT - bytes)
         : !high && gNamesEnd + bytes <= B1_END ? (uint8_t*)(VDP2_VRAM + B1_END - bytes) : nullptr;
}

static int32_t gFar = DEPTH_FAR;    // the level's far cut

// The table of k, far cut and depth.
static void depthTableWrite()
{
    volatile uint32_t* table = vram32(TABLE_AT);
    for (int32_t i = 0; i < DEPTH_ENTRIES; i++)
    {
        int32_t z = i ? DEPTH_Z / i : DEPTH_FAR;
        if (z >= gFar)
        {
            table[i] = 0x80000000;
            continue;
        }
        table[i] = (uint32_t(z >> DEPTH_STEP_SHIFT) << 24) | uint32_t(DEPTH_K / i);
    }
}

void planeFar(int32_t far)
{
    if (far == gFar)
        return;
    gFar = far;
#if defined(HW_LOG) || defined(PERF_SOAK)
    if (gBankOurs) {    // changed in play, for a test: the bank is the plane's by now, whatever comes of it
        depthTableWrite();
    }
#endif
}

// The fog by depth as the renderer's shades go, for the table's depths in retail's camera's
// proportion to this focal length's: past FOG_MIN a level of light less each 256 units, and under
// water its red less by the fade faces.cpp waterColour has.
static void fogWrite(int32_t scale)
{
    gFogScale = scale;
#ifdef HUE_ROWS
    // on hue rows in half steps, the steps' own amounts between: a whole one is a fifth of the light where little is left
    const int32_t shift = gInfo.flags & PLANE_HUE ? DEPTH_STEP_SHIFT - 1 : DEPTH_STEP_SHIFT;
    const int32_t steps = DEPTH_STEPS << (DEPTH_STEP_SHIFT - shift);
    for (int32_t i = 0; i < 4; i++)
    {
        const int32_t s = i >> 1, wet = i & 1;
        const uint8_t* amounts = gInfo.fog[s];
        Fog &t = gFog[s][wet];
        t.count = 0;
        int32_t last = 0, water = 0;
        for (int32_t d = steps - 1; d >= 0; d--)
        {
            const int32_t z = (d << shift) * scale / DEPTH_SCALE;
            int32_t fog = (z - FOG_MIN) >> shift;
            const int32_t most = ((FOG_LEVELS - 1) << DEPTH_STEP_SHIFT) >> shift;
            fog = fog < 0 ? 0 : fog > most ? most : fog;
            const int32_t amount = shift == DEPTH_STEP_SHIFT ? amounts[fog] : (amounts[fog >> 1] + amounts[(fog + 1) >> 1] + 1) >> 1;
#else
    for (int32_t wet = 0; wet < 2; wet++)
    {
        Fog &t = gFog[wet];
        t.count = 0;
        int32_t level = 0, water = 0;
        for (int32_t i = DEPTH_STEPS - 1; i >= 0; i--)
        {
            const int32_t z = (i << DEPTH_STEP_SHIFT) * scale / DEPTH_SCALE;
            int32_t fog = (z - FOG_MIN) >> DEPTH_STEP_SHIFT;
            fog = fog < 0 ? 0 : fog > FOG_LEVELS - 1 ? FOG_LEVELS - 1 : fog;
#endif
            int32_t w = 0;
            if (wet && z > 1024)
            {
                w = ((z - 1024) >> 10) << 1;
                w = w > FOG_STEPS ? FOG_STEPS : w;
            }
#ifdef HUE_ROWS
            if (d == steps - 1)
            {
                t.farAmount = uint8_t(amount);
                t.farWater = uint8_t(w);
            }
            else if ((amount != last || w != water) && t.count < FOG_CHANGES)
            {
                // entries past this one's are at depth step d or nearer
                t.changes[t.count].entry = int16_t(DEPTH_Z / ((d + 1) << shift));
                t.changes[t.count].amount = uint8_t(amount);
                t.changes[t.count].water = uint8_t(w);
                t.count++;
            }
            last = amount;
#else
            if (i == DEPTH_STEPS - 1)
            {
                t.farLevel = uint8_t(fog);
                t.farWater = uint8_t(w);
            }
            else if ((fog != level || w != water) && t.count < FOG_CHANGES)
            {
                // entries past this one's are at depth step i or nearer
                t.changes[t.count].entry = int16_t(DEPTH_Z / ((i + 1) << DEPTH_STEP_SHIFT));
                t.changes[t.count].level = uint8_t(fog);
                t.changes[t.count].water = uint8_t(w);
                t.count++;
            }
            level = fog;
#endif
            water = w;
        }
    }
}

// The parameters that never change: both sets' the same, but where they read.
static void paramsWrite()
{
    uint32_t p[24];
    for (int32_t i = 0; i < 24; i++) {
        p[i] = 0;
    }
    p[4] = 0x10000;                     // +10 DYst: a line on
    p[5] = 0x10000;                     // +14 DX: a pixel on
    p[13] = (CENTER_X << 16) | CENTER_Y;    // +34 Px Py
    p[14] = uint32_t(FOCAL) << 16;          // +38 Pz
    p[15] = (CENTER_X << 16) | CENTER_Y;    // +3C Cx Cy
    p[16] = uint32_t(FOCAL) << 16;          // +40 Cz
    p[19] = 0x10000;                    // +4C kx (the coefficients replace them)
    p[20] = 0x10000;                    // +50 ky
    volatile uint32_t* a = vram32(PARAMS_AT);
    for (int32_t i = 0; i < 24; i++) {
        a[i] = a[SET_B_LONGS + i] = p[i];
    }
}

static inline uint32_t tableBase()
{
    return ((TABLE_AT >> 2) & 0xFFFF) << 16;
}

// No view yet: both sets read the far end of the table, transparent.
static void frameBlank(Frame &f)
{
    for (int32_t i = 0; i < 6; i++) {
        f.matrix[i] = 0;
    }
    f.map[0][0] = f.map[0][1] = f.map[1][0] = f.map[1][1] = 0;
    f.reads[0][0] = f.reads[1][0] = tableBase();
    f.reads[0][1] = f.reads[1][1] = 0;
    f.ceilingBelow = 0;
    f.wet = 0;
    f.fogCount = 0;
}

void planeLoaded(uint32_t cellBytes, uint32_t nameBytes)
{
    gLevel = cellBytes != 0;
    gWater = false;
    if (!gLevel)
        return;

    const uint32_t colourBytes = PALETTES * 16 * 2;
    const uint32_t cellsOnly = cellBytes - colourBytes - sizeof(Info);
    volatile uint32_t* from = vram32(CELLS_AT + cellsOnly + colourBytes);
    uint32_t* info = (uint32_t*)&gInfo;
    for (uint32_t i = 0; i < sizeof(Info) / 4; i++) {
        info[i] = from[i];
    }

#ifdef HUE_ROWS
    if (gInfo.flags & PLANE_HUE)
    {
        // CRAM's the 1024 colours' way already, the hue rows' (render.cpp renderHueLoaded): the plane's after them
        volatile uint32_t* colours = vram32(CELLS_AT + cellsOnly);
        volatile uint32_t* cram = (volatile uint32_t*)VDP2_CRAM + colours[0];
        for (uint32_t i = 0; i < colours[1]; i++) {
            cram[i] = colours[2 + i];
        }
    }
    else
    {
        // CRAM's the 2048 colours' way before it's written
        VDP2_RAMCTL = RAMCTL_TEXT | 0x1000;
        volatile uint16_t* colours = (volatile uint16_t*)(VDP2_VRAM + CELLS_AT + cellsOnly);
        volatile uint16_t* cram = (volatile uint16_t*)VDP2_CRAM;
        for (uint32_t i = 0; i < colourBytes / 2; i++) {
            cram[i] = colours[i];
        }
#else
    // CRAM's the 2048 colours' way before it's written
    VDP2_RAMCTL = RAMCTL_TEXT | 0x1000;
    volatile uint16_t* colours = (volatile uint16_t*)(VDP2_VRAM + CELLS_AT + cellsOnly);
    volatile uint16_t* cram = (volatile uint16_t*)VDP2_CRAM;
    for (uint32_t i = 0; i < colourBytes / 2; i++) {
        cram[i] = colours[i];
#endif
    }

    gCellsEnd = CELLS_AT + cellsOnly;
    gNamesEnd = NAMES_AT + nameBytes;
    depthTableWrite();
    fogWrite(DEPTH_SCALE);
    paramsWrite();

    frameBlank(gMade);
    gPending = gMade;
    for (int32_t i = 0; i < 4; i++) {
        gLists[i] = gMade;
    }

    VDP2_CHCTLB = CHCTLB_R0;
    VDP2_PNCR = PNCR_TWO_WORD;
    // both sets: planes of a page; a map placed in the level transparent past its edges, one
    // repeating across it as it is
    VDP2_PLSZ = (gInfo.origin[0][0] != NO_ORIGIN ? OVER_TRANSPARENT << PLSZ_OVER_A : 0) |
                (gInfo.origin[1][0] != NO_ORIGIN ? OVER_TRANSPARENT << PLSZ_OVER_B : 0);
    VDP2_MPOFR = (NAMES_AT / NAMES_PAGE >> 6) * 0x11;   // each set's map: the pages' top bits
    const uint32_t first = NAMES_AT / NAMES_PAGE & 0x3F;
    for (int32_t s = 0; s < 2; s++)
    {
        volatile uint16_t* map = s ? &VDP2_MPABRB : &VDP2_MPABRA;
        for (int32_t i = 0; i < 16; i += 2) {
            map[i / 2] = uint16_t(((first + gInfo.maps[s][i + 1]) << 8) | (first + gInfo.maps[s][i]));
        }
    }
    VDP2_RPRCTL = 0;
#ifdef HUE_ROWS
    VDP2_KTCTL = gInfo.flags & PLANE_HUE ? KTCTL_HUE : KTCTL_FIXED;
#else
    VDP2_KTCTL = KTCTL_FIXED;
#endif
    VDP2_KTAOF = (CELLS_AT >> 18) * 0x0101;
    VDP2_WPSX1 = 0;                     // lines 0 to the horizon, whole, in listChanging
    VDP2_WPSY1 = 0;
    VDP2_WPEX1 = LAST_DOT_X;
    VDP2_WPEY1 = 0;
    VDP2_WCTLD = WCTLD_RPW1;
    VDP2_RPTAU = PARAMS_AT >> 17;
    VDP2_RPTAL = (PARAMS_AT >> 1) & 0xFFFF;
    VDP2_RPMD = RPMD_A;
    VDP2_CRAOFB = 0;
    VDP2_PRIR = RBG0_PRIORITY;
    gColoursScale = 0;
    if (gInfo.lineSteps)
    {
        gWordsBelow = gPal ? SCREEN_LINES_PAL : SCREEN_LINES_TALL;   // every height's lines: a switch leaves them as they are
        lineWordsWrite(0);
        VDP2_LCTAU = LCTAU_BY_LINE | (LINE_WORDS_AT >> 17);
        VDP2_LCTAL = (LINE_WORDS_AT >> 1) & 0xFFFF;
        VDP2_LNCLEN = LNCLEN_R0;
        VDP2_CCCTL = CCCTL_ADD_R0;
    }
}

void planeReady()
{
    if (!gLevel)
        return;
    waitVblank();
#ifdef HUE_ROWS
    VDP2_RAMCTL = planeHue() ? RAMCTL_RBG0_HUE : RAMCTL_RBG0;
#else
    VDP2_RAMCTL = RAMCTL_RBG0;
#endif
    VDP2_CYCB0L = VDP2_CYCB0U = VDP2_CYCB1L = VDP2_CYCB1U = NO_ACCESS;
    gBankOurs = true;
    vdp1OnChange(listChanging);
}

void planeOff()
{
    gLevel = false;
    if (!gBankOurs)
        return;
    gBankOurs = false;
    vdp1OnChange(nullptr);
    atLines(nullptr, 0);
    VDP2_LNCLEN = 0;
    VDP2_CCCTL = 0;
    VDP2_WCTLD = 0;
    VDP2_RAMCTL = RAMCTL_TEXT;
    VDP2_CYCB0L = VDP2_CYCB0U = VDP2_CYCB1L = VDP2_CYCB1U = CPU_ACCESS;
}

void planeWater(bool under)
{
    gWater = under;
}

// value x 5 / (height x 8) in the coefficient address's fraction bits, as VDP2 reads it.
static inline uint32_t tableStep(int32_t value, int32_t height)
{
    DVSR = height * TABLE_OVER_8;
    const int64_t n = int64_t(value) * TABLE_TIMES_5 * (1 << KA_FRACTION);
    DVDNTH = int32_t(n >> 32);
    DVDNTL = uint32_t(n);
    return uint32_t(int32_t(DVDNTL)) << (16 - KA_FRACTION);
}

// How far a plane is for the table: the table ends at a depth of about 262, where a ray
// looks steeply and the camera is near, and there the near floor is slightly off. No nearer than
// leaves a reading from line 0 room before the table, if it starts above the horizon.
static inline int32_t tableHeight(int32_t height, int32_t downMost, int32_t downFirst)
{
    int32_t least = (downMost * TABLE_TIMES_5 >> DEPTH_LIMIT_SHIFT) + 1;
    if (downFirst < 0)
    {
        const int32_t room = -downFirst * TABLE_TIMES_5 / (TABLE_OVER_8 * TABLE_ROOM) + 1;
        least = room > least ? room : least;
    }
    return height > least ? height : least;
}

#ifdef HUE_ROWS
// From line y on, the fog takes this much (gInfo.fog's), its red that much more under water: one more of the
// frame's fog lines, unless it changes nothing.
static inline __attribute__((always_inline)) void fogAt(Frame &f, int32_t y, uint32_t amount, uint32_t water)
{
    // on hue rows its fog is a ratio with black, as the walls' light, the water's red still an offset
    const bool hue = gInfo.flags & PLANE_HUE;
    const uint32_t ratio = hue ? amount : 0;
    const uint32_t greenBlue = hue ? 0 : amount;
    const uint32_t red = greenBlue + water > FOG_STEPS ? FOG_STEPS : greenBlue + water;
    int32_t n = f.fogCount;
    if (n && f.fog[n - 1].red == red && f.fog[n - 1].greenBlue == greenBlue && f.fog[n - 1].ratio == ratio)
#else
// From line y on, set s's fog is at this level, its red that much more under water: one more of the
// frame's fog lines, unless it changes nothing.
static inline __attribute__((always_inline)) void fogAt(Frame &f, int32_t y, int32_t s, uint32_t level, uint32_t water)
{
    const uint32_t greenBlue = gInfo.fog[s][level];
    const uint32_t red = greenBlue + water > FOG_STEPS ? FOG_STEPS : greenBlue + water;
    int32_t n = f.fogCount;
    if (n && f.fog[n - 1].red == red && f.fog[n - 1].greenBlue == greenBlue)
#endif
        return;
    if (n && f.fog[n - 1].line == y) {
        n--;
    } else if (n == FOG_LINES) {
        return;
    }
#ifdef HUE_ROWS
    f.fog[n] = { uint8_t(y), uint8_t(red), uint8_t(greenBlue), uint8_t(ratio) };
#else
    f.fog[n] = { uint8_t(y), uint8_t(red), uint8_t(greenBlue) };
#endif
    f.fogCount = uint8_t(n + 1);
}

// A set's fog down its lines y0 .. y1 - 1, which read the table from read at line 0, step a line on (as
// VDP2 does: 16.16, the table's place in the integer part): where each line's entry passes a change.
// Going down the floor's lines its entries rise, nearer; the ceiling's fall, further. The lines from one
// division, a step's reciprocal: a line off at most, as a step of 8 off on it.
#ifdef HUE_ROWS
static void fogLines(Frame &f, const Fog &t, uint32_t read, uint32_t step, int32_t y0, int32_t y1)
#else
static void fogLines(Frame &f, const Fog &t, int32_t s, uint32_t read, uint32_t step, int32_t y0, int32_t y1)
#endif
{
    if (y0 >= y1 || !step)
        return;     // none of its lines, or no plane on them: the table's far end, transparent
    const int32_t first = int32_t(read - tableBase()) + y0 * int32_t(step);    // the first line's entry
    const int32_t by = int32_t(step);
    const uint32_t per = 0xFFFFFFFFu / uint32_t(by > 0 ? by : -by);    // lines a 2^32 of entry, 16.16
    int32_t k = 0;      // the changes at or before the first line's entry
    while (k < t.count && (int32_t(t.changes[k].entry) + 1) << 16 <= first) {
        k++;
    }
#ifdef HUE_ROWS
    fogAt(f, y0, k ? t.changes[k - 1].amount : t.farAmount, k ? t.changes[k - 1].water : t.farWater);
#else
    fogAt(f, y0, s, k ? t.changes[k - 1].level : t.farLevel, k ? t.changes[k - 1].water : t.farWater);
#endif
    if (by > 0)
    {
        for (; k < t.count; k++)
        {
            const uint32_t gap = uint32_t(((int32_t(t.changes[k].entry) + 1) << 16) - first);
            const int32_t y = y0 + int32_t((uint64_t(gap) * per) >> 32) + 1;
            if (y >= y1)
                break;
#ifdef HUE_ROWS
            fogAt(f, y, t.changes[k].amount, t.changes[k].water);
#else
            fogAt(f, y, s, t.changes[k].level, t.changes[k].water);
#endif
        }
    }
    else
    {
        for (k--; k >= 0; k--)
        {
            const uint32_t gap = uint32_t(first - ((int32_t(t.changes[k].entry) + 1) << 16));
            const int32_t y = y0 + int32_t((uint64_t(gap) * per) >> 32) + 1;
            if (y >= y1)
                break;
#ifdef HUE_ROWS
            fogAt(f, y, k ? t.changes[k - 1].amount : t.farAmount, k ? t.changes[k - 1].water : t.farWater);
#else
            fogAt(f, y, s, k ? t.changes[k - 1].level : t.farLevel, k ? t.changes[k - 1].water : t.farWater);
#endif
        }
    }
}

// The frame's fog lines at least FOG_THIN apart, each interrupt's offset holding till the next: where the
// fog changes on every line, near the horizon, each takes its value at the middle of its lines, a step off
// at most on the others. A change on its own comes a line early.
static void fogThin(Frame &f)
{
#ifdef HUE_ROWS
    const int32_t apart = gInfo.flags & PLANE_HUE ? FOG_THIN_HUE : FOG_THIN;
    const int32_t count = f.fogCount;
    int32_t n = 0, last = -apart, at = 0;
    LineFog thin[FOG_LINES];
    for (int32_t i = 0; i < count; i++)
    {
        int32_t y = f.fog[i].line - apart / 2;
        y = y < last + apart ? last + apart : y < 0 ? 0 : y;
        while (at + 1 < count && f.fog[at + 1].line <= y + apart / 2) {    // the fog at y's middle line
            at++;
        }
        if (y >= SCREEN_HEIGHT || (n && thin[n - 1].red == f.fog[at].red && thin[n - 1].greenBlue == f.fog[at].greenBlue &&
                                      thin[n - 1].ratio == f.fog[at].ratio))
            continue;
        thin[n] = { uint8_t(y), f.fog[at].red, f.fog[at].greenBlue, f.fog[at].ratio };
#else
    const int32_t count = f.fogCount;
    int32_t n = 0, last = -FOG_THIN, at = 0;
    LineFog thin[FOG_LINES];
    for (int32_t i = 0; i < count; i++)
    {
        int32_t y = f.fog[i].line - FOG_THIN / 2;
        y = y < last + FOG_THIN ? last + FOG_THIN : y < 0 ? 0 : y;
        while (at + 1 < count && f.fog[at + 1].line <= y + FOG_THIN / 2) {    // the fog at y's middle line
            at++;
        }
        if (y >= SCREEN_HEIGHT || (n && thin[n - 1].red == f.fog[at].red && thin[n - 1].greenBlue == f.fog[at].greenBlue))
            continue;
        thin[n] = { uint8_t(y), f.fog[at].red, f.fog[at].greenBlue };
#endif
        n++;
        last = y;
    }
    for (int32_t i = 0; i < n; i++) {
        f.fog[i] = thin[i];
    }
    f.fogCount = uint8_t(n);
}

void planeView(const int32_t camera[3], const int32_t view[12], bool flipped)
{
    if (!gLevel)
        return;

    // the x row as if unnarrowed, the y row as if narrowed by F / FY (its own focal length FY, longer at 240
    // lines: a line on is less of the world), the z row times F / 256
    const int32_t scale = gFocalScale;
    const int32_t wider = (1 << 28) / scale;
    const int32_t widerY = (1 << 28) / gFocalScaleY * scale / gFocalScaleY;
    if (scale != gFogScale) {
        fogWrite(scale);
    }
    int32_t r[9];
    for (int32_t row = 0; row < 3; row++)
    {
        for (int32_t c = 0; c < 3; c++)
        {
            const int32_t v = view[row * 4 + c];
            r[row * 3 + c] = row == 2 ? (v * scale) >> 14 : (v * (row ? widerY : wider)) >> 14;
        }
    }

    Frame &f = gMade;
    f.matrix[0] = r[0] * ROW_TIMES;     // A: world x by the screen's x
    f.matrix[1] = r[3] * ROW_TIMES;     // B: ... by its y
    f.matrix[2] = -r[6] * ROW_TIMES;    // C: ... by its depth, Zst - Pz being -FOCAL
    f.matrix[3] = r[2] * ROW_TIMES;     // D: world z
    f.matrix[4] = r[5] * ROW_TIMES;     // E
    f.matrix[5] = -r[8] * ROW_TIMES;    // F
    for (int32_t s = 0; s < 2; s++)
    {
        int32_t x = camera[0] & 0xFFFF, z = camera[2] & 0xFFFF;
        if (gInfo.origin[s][0] != NO_ORIGIN)
        {
            x = camera[0] - (int32_t(gInfo.origin[s][0]) << SECTOR_SHIFT);
            z = camera[2] - (int32_t(gInfo.origin[s][1]) << SECTOR_SHIFT);
            x = x < -MAP_REACH ? -MAP_REACH : x > MAP_REACH ? MAP_REACH : x;
            z = z < -MAP_REACH ? -MAP_REACH : z > MAP_REACH ? MAP_REACH : z;
        }
        f.map[s][0] = (x << (16 - WORLD_TEXEL_SHIFT)) - (CENTER_X << 16);
        f.map[s][1] = (z << (16 - WORLD_TEXEL_SHIFT)) - (CENTER_Y << 16);
    }

    // a ray's world y on the first and last lines, 1 << 14
    const int32_t downTop = r[4] * -CENTER_Y + r[7] * FOCAL;
    const int32_t downLast = downTop + r[4] * LAST_LINE;
    const uint32_t base = tableBase();

    // a plane the camera isn't on the right side of reads the table's far end: transparent
    const int32_t toFloor = gInfo.floorY == PLANE_NONE ? 0 : gInfo.floorY - camera[1];
    if (toFloor > 0)
    {
        const int32_t height = tableHeight(toFloor, downLast, downTop);
        f.reads[0][0] = base + tableStep(downTop, height);
        f.reads[0][1] = tableStep(r[4], height);
    }
    else
    {
        f.reads[0][0] = base;
        f.reads[0][1] = 0;
    }
    const int32_t toCeiling = gInfo.ceilingY == PLANE_NONE ? 0 : camera[1] - gInfo.ceilingY;
    if (toCeiling > 0)
    {
        const int32_t height = tableHeight(toCeiling, -downTop, 0);
        f.reads[1][0] = base + tableStep(-downTop, height);
        f.reads[1][1] = tableStep(-r[4], height);
    }
    else
    {
        f.reads[1][0] = base;
        f.reads[1][1] = 0;
    }

    // the rays turn from up to down at this line: the ceiling's above it, the floor's below
    int32_t below = SCREEN_HEIGHT;
    if (downTop > 0)
    {
        below = 0;
    }
    else if (r[4] > 0)
    {
        DVSR = r[4];
        DVDNTH = 0;
        DVDNTL = uint32_t(-downTop);
        const int32_t turn = int32_t(DVDNTL) + 1;
        below = turn < SCREEN_HEIGHT ? turn : SCREEN_HEIGHT;
    }
    f.ceilingBelow = int16_t(below);

    // the fog: the line colour screen's sets dry or wet, or down the lines, the ceiling's, then the floor's
    const bool floorWet = gWater || (flipped && (gInfo.flags & PLANE_FLOODS));
    f.wet = uint8_t((floorWet ? 1 : 0) | (gWater ? 2 : 0));
    f.fogCount = 0;
    if (gInfo.lineSteps)
        return;
#ifdef HUE_ROWS
    fogLines(f, gFog[1][gWater], f.reads[1][0], f.reads[1][1], 0, below);
    fogLines(f, gFog[0][floorWet], f.reads[0][0], f.reads[0][1], below, SCREEN_HEIGHT);
#else
    fogLines(f, gFog[gWater], 1, f.reads[1][0], f.reads[1][1], 0, below);
    fogLines(f, gFog[floorWet], 0, f.reads[0][0], f.reads[0][1], below, SCREEN_HEIGHT);
#endif
    fogThin(f);
}

void planeLines()
{
    if (!gLevel)
        return;
    volatile uint32_t* a = vram32(PARAMS_AT);
    a[13] = a[SET_B_LONGS + 13] = (CENTER_X << 16) | CENTER_Y;    // +34 Px Py
    a[15] = a[SET_B_LONGS + 15] = (CENTER_X << 16) | CENTER_Y;    // +3C Cx Cy
}

void planeListMade()
{
    if (gLevel) {
        gPending = gMade;
    }
}

void planeListPlot(uint32_t plot)
{
    if (gLevel) {
        gLists[plot & 3] = gPending;
    }
}
