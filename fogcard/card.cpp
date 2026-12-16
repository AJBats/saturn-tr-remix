// The fog test card (make fogcard, OPEN_ISSUES 398): room textures from several
// levels drawn by VDP1 under fog from its start (left) to the far cut (right),
// two ways, to judge on the Saturn's own gouraud. A program of its own, on a
// disc of its own; the pages turn every 8 seconds.
//
// Each texture gets two strips of 16 quads side by side, each quad a 16 x 20
// band of the texture at one texel a pixel (four quads a tile), gouraud running
// across it:
//  top     fog as today: gouraud alone, 0 to -16 steps (of 31) over the strip,
//          then the cut (black past it). Channels over 16 never reach black.
//  bottom  the even fade (tools/fogcard.py): the texture's mean brightness falls
//          in a straight line to black at the cut. Each quad draws on a copy of
//          the texture's colour table darkened k steps (each channel
//          clamp(c - k)), k changing where gouraud's 16 steps from the last table
//          run out, which differs from texture to texture; gouraud does the rest.
//          VDP1 clamps at 0 after the add, so a table at k and gouraud -m draw
//          what gouraud -(k + m) would: the strip runs on across the change.
//
// Gouraud on VDP1: a 5-bit value a channel at each corner, 16 adding nothing,
// 0 taking 16 off; the texel's channel plus (value - 16), clamped to 0 .. 31.

#include "platform.h"
#include "hw.h"
#include "font.h"

#define QUADS           16      // tools/fogcard.py's
#define TABLES          4

// How a strip is drawn: by corners and darkened tables; the PlayStation's multiply, quad q flat,
// each colour x (15 - q) / 15; or each quad on its own table (gExplicit), gouraud taking its right
// edge gDelta steps further.
#define STRIP_CURVE     0
#define STRIP_MULTIPLY  1
#define STRIP_EXPLICIT  2
#define STRIP_PALETTE   3       // the texture's 16 colours, then them darkened depths[0] steps

// A strip: the darkness at each quad's edge, each quad's table (into depths), the tables' darkening.
struct Strip
{
    uint8_t mode;                   // STRIP_*
    uint8_t corners[QUADS + 1];
    uint8_t table[QUADS];
    uint8_t depths[TABLES];
};

struct FogTexture
{
    const char* name;
    uint16_t height;
    uint16_t brightest;             // its texels' brightest channel
    Strip strips[2];                // top, bottom
    uint16_t colors[16];
    uint8_t texels[64 * 64 / 2];
};

#include "fogtex.h"

#ifndef TOP_LINE
#define TOP_LINE "top: today, -16 max  bottom: even fade"
#endif
#define TEXTURE_COUNT   int32_t(sizeof(gTextures) / sizeof(gTextures[0]))
#ifdef GROUP_A
#define PER_PAGE        (2 * GROUP_ROWS)    // two groups of rows, one strip a row (tools/fogcard.py FOGCARD=groups)
#define ROW_STEP        22
#else
#define PER_PAGE        4
#endif
#define PAGE_SECONDS    8

#define STRIP_X         56      // the strips' left edge
#define QUAD_W          16      // a quad: a band of a quarter of the texture, a texel a pixel
#define QUAD_H          20
#define FIRST_Y         24      // the first texture's top strip
#define BLOCK_H         48      // from one texture's top strip to the next's
#define STRIP_GAP       22      // from a top strip to its bottom one

#define TEXT_PITCH      512     // VDP2's text bitmap: pixels a line

// VDP1 VRAM: the list, then each quad's gouraud table, the colour tables (each
// texture's TABLES), the textures (each as four columns 16 texels wide).
#define VRAM_LIST       0x00000
#define VRAM_GOURAUD    0x04000
#define VRAM_TABLES     0x08000
#define VRAM_TEXELS     0x10000
#define TABLE_BYTES     32
#define TEXTURE_TABLES  (2 * TABLES + 3 * QUADS)    // each strip's, the multiplied ones, each strip's own
#define TEXTURE_BYTES   (64 * 64 / 2)

static volatile vdp1_cmd_t* const gList = (volatile vdp1_cmd_t*)(VDP1_VRAM + VRAM_LIST);

static uint16_t grey(int32_t value)
{
    value = value < 0 ? 0 : value > 31 ? 31 : value;
    return 0x8000 | (value << 10) | (value << 5) | value;
}

// The texture's 16 colours darkened 'steps' a channel, as the add would.
static void darkenedTable(volatile uint16_t* out, const uint16_t* colors, int32_t steps)
{
    for (int32_t i = 0; i < 16; i++)
    {
        int32_t c = colors[i];
        int32_t r = (c & 31) - steps, g = ((c >> 5) & 31) - steps, b = ((c >> 10) & 31) - steps;
        r = r < 0 ? 0 : r;
        g = g < 0 ? 0 : g;
        b = b < 0 ? 0 : b;
        out[i] = 0x8000 | (b << 10) | (g << 5) | r;
    }
}

// The texture's 16 colours times num / den, rounded, as the PlayStation's multiply leaves them
// (before its dither).
static void multipliedTable(volatile uint16_t* out, const uint16_t* colors, int32_t num, int32_t den)
{
    for (int32_t i = 0; i < 16; i++)
    {
        int32_t c = colors[i];
        int32_t r = ((c & 31) * num * 2 + den) / (2 * den);
        int32_t g = (((c >> 5) & 31) * num * 2 + den) / (2 * den);
        int32_t b = (((c >> 10) & 31) * num * 2 + den) / (2 * den);
        out[i] = 0x8000 | (b << 10) | (g << 5) | r;
    }
}

static void uploadTextures()
{
    for (int32_t t = 0; t < TEXTURE_COUNT; t++)
    {
        const FogTexture& tex = gTextures[t];
        volatile uint16_t* tables = (volatile uint16_t*)(VDP1_VRAM + VRAM_TABLES + t * TEXTURE_TABLES * TABLE_BYTES);
        for (int32_t k = 0; k < 2 * TABLES; k++) {
            darkenedTable(tables + 16 * k, tex.colors, tex.strips[k / TABLES].depths[k % TABLES]);
        }
        for (int32_t q = 0; q < QUADS; q++) {
            multipliedTable(tables + 16 * (2 * TABLES + q), tex.colors, QUADS - 1 - q, QUADS - 1);
        }
        for (int32_t n = 0; n < 2; n++)
        {
            for (int32_t q = 0; q < QUADS; q++)
            {
                volatile uint16_t* out = tables + 16 * (2 * TABLES + QUADS + n * QUADS + q);
                for (int32_t i = 0; i < 16; i++) {
                    out[i] = gExplicit[t][n][q][i];
                }
            }
        }
        // column c: 8 bytes of each row, the columns one after another
        volatile uint16_t* texels = (volatile uint16_t*)(VDP1_VRAM + VRAM_TEXELS + t * TEXTURE_BYTES);
        for (int32_t c = 0; c < 4; c++)
        {
            for (int32_t y = 0; y < tex.height; y++)
            {
                const uint8_t* row = tex.texels + y * 32 + c * 8;
                for (int32_t i = 0; i < 4; i++) {
                    *texels++ = row[2 * i] << 8 | row[2 * i + 1];
                }
            }
        }
    }
}

// --- the labels ---------------------------------------------------------------

static void label(int32_t x, int32_t y, const char* text)
{
    for (int32_t row = 0; row < 8; row++)
    {
        volatile uint16_t* line = (volatile uint16_t*)VDP2_VRAM + (y + row) * TEXT_PITCH + x;
        for (const char* p = text; *p; p++, line += 8)
        {
            char c = *p;
            uint32_t bits = (c >= FONT8_FIRST && c < FONT8_FIRST + FONT8_COUNT) ? gFont8[c - FONT8_FIRST][row] : 0;
            for (int32_t i = 0; i < 8; i++) {
                line[i] = (bits >> i) & 1 ? RGB(31, 31, 31) : 0;
            }
        }
    }
}

static void labelsClear()
{
    volatile uint32_t* p = (volatile uint32_t*)VDP2_VRAM;
    for (int32_t i = 0; i < TEXT_PITCH * 256 / 2; i++) {
        p[i] = 0;
    }
}

static char* putInt(char* p, int32_t v)
{
    if (v >= 10) {
        *p++ = '0' + v / 10;
    }
    *p++ = '0' + v % 10;
    *p = 0;
    return p;
}

// --- the list -----------------------------------------------------------------

static int32_t gCommand;

// A quad of column 'column', its corners left and right darkened that many steps.
static void command(int32_t x, int32_t y, int32_t texture, int32_t table, int32_t column, int32_t band,
                    int32_t left, int32_t right)
{
    const FogTexture& tex = gTextures[texture];
    volatile vdp1_cmd_t& c = gList[gCommand];
    uint32_t grd = VRAM_GOURAUD + gCommand * 8;
    c.ctrl = CMD_DISTORTED_SPRITE;
    c.link = 0;
    c.pmod = PMOD_LUT16 | PMOD_GOURAUD | PMOD_NO_ECD_SPD;
    c.colr = (VRAM_TABLES + (texture * TEXTURE_TABLES + table) * TABLE_BYTES) >> 3;
    c.srca = (VRAM_TEXELS + texture * TEXTURE_BYTES + column * tex.height * 8 + band * 8) >> 3;
    c.size = (16 / 8) << 8 | QUAD_H;
    c.xa = x;
    c.ya = y;
    c.xb = x + QUAD_W - 1;
    c.yb = y;
    c.xc = x + QUAD_W - 1;
    c.yc = y + QUAD_H - 1;
    c.xd = x;
    c.yd = y + QUAD_H - 1;
    c.grda = grd >> 3;
    volatile uint16_t* g = (volatile uint16_t*)(VDP1_VRAM + grd);
    g[0] = grey(16 - left);     // A, B, C, D: top left round to bottom left
    g[1] = grey(16 - right);
    g[2] = grey(16 - right);
    g[3] = grey(16 - left);
    gCommand++;
}

static void page(int32_t first)
{
    labelsClear();
    label(8, 8, "FOG START -> FAR CUT  (ISSUE 398)");
    label(8, 16, TOP_LINE);
    gCommand = 0;
    gList[0].ctrl = CMD_SYSTEM_CLIP;
    gList[0].xc = 351;
    gList[0].yc = 223;
    gList[1].ctrl = CMD_LOCAL_COORD;
    gList[1].xa = 0;
    gList[1].ya = 0;
    gCommand = 2;
    for (int32_t i = 0; i < PER_PAGE && first + i < TEXTURE_COUNT; i++)
    {
        int32_t t = first + i;
        const FogTexture& tex = gTextures[t];
#ifdef GROUP_A
        // a group's heading, then its rows: each the texture's first strip alone
        const int32_t group = i / GROUP_ROWS, groupY = FIRST_Y + group * (10 + GROUP_ROWS * ROW_STEP);
        const int32_t y = groupY + 10 + (i % GROUP_ROWS) * ROW_STEP;
        const int32_t strips = 1;
        if (i % GROUP_ROWS == 0) {
            label(8, groupY, group ? GROUP_B : GROUP_A);
        }
#else
        const int32_t y = FIRST_Y + i * BLOCK_H;
        const int32_t strips = 2;
#endif
        if (tex.strips[0].mode == STRIP_PALETTE)
        {
            const int32_t k = tex.strips[0].depths[0];
            for (int32_t n = 0; n < (k ? 2 : 1); n++)
            {
                for (int32_t i = 0; i < 16; i++)
                {
                    int32_t c = tex.colors[i];
                    if (n)
                    {
                        int32_t r = (c & 31) - k, g = ((c >> 5) & 31) - k, b = ((c >> 10) & 31) - k;
                        c = RGB(r < 0 ? 0 : r, g < 0 ? 0 : g, b < 0 ? 0 : b);
                    }
                    volatile vdp1_cmd_t& p = gList[gCommand++];
                    const int32_t x = STRIP_X + n * 120 + i * 7;
                    p.ctrl = CMD_POLYGON;
                    p.link = 0;
                    p.pmod = PMOD_NO_ECD_SPD;
                    p.colr = 0x8000 | c;
                    p.xa = x;
                    p.ya = y;
                    p.xb = x + 5;
                    p.yb = y;
                    p.xc = x + 5;
                    p.yc = y + QUAD_H - 1;
                    p.xd = x;
                    p.yd = y + QUAD_H - 1;
                }
            }
            label(8, y + 6, tex.name);
            char text[8] = "k ";
            if (k) {
                putInt(text + 2, k);
            } else {
                text[1] = '-';
            }
            label(STRIP_X + 2 * 120, y + 6, text);
            continue;
        }
        int32_t band = (tex.height - QUAD_H) / 2;
        for (int32_t q = 0; q < QUADS; q++)
        {
            int32_t x = STRIP_X + q * QUAD_W;
            for (int32_t n = 0; n < strips; n++)
            {
                const Strip& st = tex.strips[n];
                if (st.mode == STRIP_EXPLICIT)
                {
                    command(x, y + n * STRIP_GAP, t, 2 * TABLES + QUADS + n * QUADS + q, q & 3, band, 0,
                            gDelta[t][n][q]);
                    continue;
                }
                if (st.mode == STRIP_MULTIPLY)
                {
                    command(x, y + n * STRIP_GAP, t, 2 * TABLES + q, q & 3, band, 0, 0);
                    continue;
                }
                int32_t k = st.table[q];
                int32_t depth = st.depths[k];
                command(x, y + n * STRIP_GAP, t, n * TABLES + k, q & 3, band, st.corners[q] - depth,
                        st.corners[q + 1] - depth);
            }
        }
        // the rebase points: a tick over the quad edge where a face must change tables
        for (int32_t q = 0; q < QUADS; q++)
        {
            if (!(gTicks[t] >> q & 1))
                continue;
            volatile vdp1_cmd_t& c = gList[gCommand++];
            const int32_t x = STRIP_X + q * QUAD_W;
            c.ctrl = CMD_POLYGON;
            c.link = 0;
            c.pmod = PMOD_NO_ECD_SPD;
            c.colr = RGB(31, 31, 0);
            c.xa = x;
            c.ya = y - 2;
            c.xb = x + 1;
            c.yb = y - 2;
            c.xc = x + 1;
            c.yc = y + 4;
            c.xd = x;
            c.yd = y + 4;
        }
        label(8, y + 6, tex.name);
        if (strips == 2)
        {
            // the brightest texel's channel
            char text[8] = "max ";
            putInt(text + 4, tex.brightest);
            label(8, y + STRIP_GAP + 6, text);
        }
    }
    gList[gCommand].ctrl = CMD_END;
}

static void waitVblank()
{
    while (VDP2_TVSTAT & TVSTAT_VBLANK);
    while (!(VDP2_TVSTAT & TVSTAT_VBLANK));
}

int main()
{
    platformInit();
    VDP2_PRISA = 6;             // the sprites (VDP1) under the labels (NBG0 at 7)
    VDP1_TVMR = 0;              // 16 bits a pixel
    VDP1_EWDR = 0;              // erased to black...
    VDP1_EWLR = 0;
    VDP1_EWRR = (352 / 8) << 9 | 223;
    VDP1_FBCR = 0;              // ...and the buffers changed every field
    uploadTextures();
    page(0);
    VDP1_PTMR = 2;              // plotted every field
    int32_t pages = (TEXTURE_COUNT + PER_PAGE - 1) / PER_PAGE;
    for (int32_t p = 0;; p = (p + 1) % pages)
    {
        waitVblank();
        page(p * PER_PAGE);
        for (int32_t v = 0; v < 60 * PAGE_SECONDS; v++) {
            waitVblank();
        }
    }
}
