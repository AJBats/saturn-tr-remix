// The fog test card (make fogcard, OPEN_ISSUES 398): room textures from several
// levels drawn by VDP1 under fog from its start (left) to the far cut (right),
// two ways, to judge on the Saturn's own gouraud. A program of its own, on a
// disc of its own; the pages turn every 8 seconds.
//
// Each texture gets two strips of four quads side by side, each quad a 64 x 20
// band of the texture at one texel a pixel, gouraud running across it:
//  top     fog as today: gouraud alone, 0 to -16 steps (of 31) over the strip,
//          then the cut (black past it). Channels over 16 never reach black.
//  bottom  fog to black by a table change: 0 to -32 steps over the strip. Its
//          left two quads use the texture's own colour table (0 to -16), its
//          right two a copy darkened 16 steps (each channel clamp(c - 16)) and
//          gouraud from there (0 to -16 again). VDP1 clamps at 0 after the add,
//          so the copy at gouraud 0 is the own table at -16: the strip runs on
//          across the change.
//
// Gouraud on VDP1: a 5-bit value a channel at each corner, 16 adding nothing,
// 0 taking 16 off; the texel's channel plus (value - 16), clamped to 0 .. 31.

#include "platform.h"
#include "hw.h"
#include "font.h"

struct FogTexture
{
    const char* name;
    uint16_t height;
    uint16_t colors[16];
    uint8_t texels[64 * 64 / 2];
};

#include "fogtex.h"

#define TEXTURE_COUNT   int32_t(sizeof(gTextures) / sizeof(gTextures[0]))
#define PER_PAGE        4
#define PAGE_SECONDS    8

#define STRIP_X         56      // the strips' left edge
#define QUAD_W          64      // a quad: a band of the texture, a texel a pixel
#define QUAD_H          20
#define QUADS           4
#define FIRST_Y         24      // the first texture's top strip
#define BLOCK_H         48      // from one texture's top strip to the next's
#define STRIP_GAP       22      // from a top strip to its bottom one

#define TEXT_PITCH      512     // VDP2's text bitmap: pixels a line

// VDP1 VRAM: the list, then each quad's gouraud table, the colour tables (each
// texture's own and its darkened copy), the textures.
#define VRAM_LIST       0x00000
#define VRAM_GOURAUD    0x04000
#define VRAM_TABLES     0x08000
#define VRAM_TEXELS     0x10000
#define TABLE_BYTES     32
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

static void uploadTextures()
{
    for (int32_t t = 0; t < TEXTURE_COUNT; t++)
    {
        const FogTexture& tex = gTextures[t];
        volatile uint16_t* own = (volatile uint16_t*)(VDP1_VRAM + VRAM_TABLES + t * 2 * TABLE_BYTES);
        darkenedTable(own, tex.colors, 0);
        darkenedTable(own + 16, tex.colors, 16);
        volatile uint16_t* texels = (volatile uint16_t*)(VDP1_VRAM + VRAM_TEXELS + t * TEXTURE_BYTES);
        int32_t bytes = tex.height * 32;
        for (int32_t i = 0; i < bytes / 2; i++) {
            texels[i] = tex.texels[2 * i] << 8 | tex.texels[2 * i + 1];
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

static void command(int32_t x, int32_t y, int32_t texture, int32_t table, int32_t band,
                    int32_t left, int32_t right)
{
    volatile vdp1_cmd_t& c = gList[gCommand];
    uint32_t grd = VRAM_GOURAUD + gCommand * 8;
    c.ctrl = CMD_DISTORTED_SPRITE;
    c.link = 0;
    c.pmod = PMOD_LUT16 | PMOD_GOURAUD | PMOD_NO_ECD_SPD;
    c.colr = (VRAM_TABLES + (texture * 2 + table) * TABLE_BYTES) >> 3;
    c.srca = (VRAM_TEXELS + texture * TEXTURE_BYTES + band * 32) >> 3;
    c.size = (64 / 8) << 8 | QUAD_H;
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
    label(8, 16, "top: today, -16 max   bottom: to black");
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
        int32_t y = FIRST_Y + i * BLOCK_H;
        int32_t band = (tex.height - QUAD_H) / 2;
        for (int32_t q = 0; q < QUADS; q++)
        {
            int32_t x = STRIP_X + q * QUAD_W;
            // today: 0 .. 16 steps over the strip
            command(x, y, t, 0, band, q * 16 / QUADS, (q + 1) * 16 / QUADS);
            // to black: 0 .. 32 steps, the darkened table from 16 on
            int32_t from = q * 32 / QUADS, to = (q + 1) * 32 / QUADS;
            int32_t k = from >= 16 ? 16 : 0;
            command(x, y + STRIP_GAP, t, k ? 1 : 0, band, from - k, to - k);
        }
        label(8, y + 4, tex.name);
        // the brightest channel: what today's fog leaves of it at the cut
        int32_t brightest = 0;
        for (int32_t c = 0; c < 16; c++)
        {
            int32_t v = tex.colors[c];
            for (int32_t s = 0; s < 15; s += 5)
            {
                int32_t ch = (v >> s) & 31;
                brightest = ch > brightest ? ch : brightest;
            }
        }
        char text[8] = "max ";
        putInt(text + 4, brightest);
        label(8, y + STRIP_GAP + 6, text);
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
