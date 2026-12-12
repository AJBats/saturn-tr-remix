// The hue rows test card (make huecard, tools/huecard.py, tools/huerows.py): room textures drawn by
// VDP1 under a light falling from 16 (left) to 0 (right), a level a quad, four ways one under
// another, to judge on the Saturn: the PlayStation's multiply with its dither (a picture worked out
// by tools/huecard.py), the game's shading today, hue rows, and hue rows with VDP2's colour
// calculation darkening each quad. Then floor pages: a floor texture lit as the VDP2 floor is, a
// flat light a tile, in today's steps and in the coarser ones the hue rows' CRAM would leave the
// floors. A program of its own, on a disc of its own; the pages turn every 8 seconds.
//
// Hue rows: a quad's colour table holds palette numbers (row << 5 | entry, MSB 0), which VDP1 writes
// to the frame buffer and VDP2 looks up in CRAM (its 2048-colour mode); gouraud's red field moves a
// texel along its row (green at 16 adds nothing to the row number).
//
// VDP2's darkening: sprite type 4 reads a palette pixel as priority bits 14-13, colour calculation
// ratio bits 12-10 (the bottom of gouraud's blue field) and a 10-bit colour number. Pixels with
// priority bit 13 (priority register 1, priority 5) are mixed with the line colour screen, black,
// inserted under the sprites: kept in the share their ratio register gives, 31/32 down to 1/32, at
// 8 bits a channel. A quad's blue, 16 + n, picks ratio register n for every pixel of it. Other
// pixels (priority register 0, priority 6, RGB pixels too) aren't mixed.

#include "platform.h"
#include "hw.h"
#include "font.h"

struct HueQuad
{
    uint16_t table[16];             // colours (MSB 1) or palette numbers (MSB 0)
    uint16_t left, right;           // gouraud at the quad's left and right edges
};

#include "huetex.h"

#define PAGE_SECONDS    8
#define TEXT_PITCH      512         // VDP2's text bitmap: pixels a line
#define RAMCTL_CRAM_2048 0x1000     // CRAM as 2048 colours of 5 bits a channel
#define SPCTL_TYPE4     0x0004      // sprite type 4: PR 14-13, CC 12-10, DC 9-0
#define SPCTL_CALC_PRI5 0x1500      // colour calculation where the priority number is 5 (SPCCCS 1, SPCCN 5)
#define CCCTL_SPCCEN    0x0040      // colour calculation on sprites, by ratio, the top image's
#define LNCLEN_SPLCEN   0x0020      // the line colour screen inserted under the sprites
#define LINE_COLOUR_ADDR 0x7FFFC    // its table, one word: a CRAM address (single colour)
#define VDP2_CCRS(n)    REG16(0x25F80100 + 2 * (n))
#define PMOD_RGB16      (5 << 3)    // colour mode 5: 16-bit RGB pixels

// VDP1 VRAM: the list, each command's gouraud, this page's tables, its picture, the textures (each as
// four columns 16 texels wide).
#define VRAM_LIST       0x00000
#define VRAM_GOURAUD    0x04000
#define VRAM_TABLES     0x08000
#define VRAM_BITMAP     0x10000
#define VRAM_TEXELS     0x40000
#define TABLE_BYTES     32
#define TEXTURE_BYTES   (64 * 64 / 2)
#define BITMAP_BYTES    (QUAD_W * QUAD_H * 2)

static volatile vdp1_cmd_t* const gList = (volatile vdp1_cmd_t*)(VDP1_VRAM + VRAM_LIST);
static int32_t gCommand;

static void uploadTextures()
{
    for (int32_t t = 0; t < TEXTURES; t++)
    {
        // column c: 8 bytes of each row, the columns one after another
        volatile uint16_t* texels = (volatile uint16_t*)(VDP1_VRAM + VRAM_TEXELS + t * TEXTURE_BYTES);
        for (int32_t c = 0; c < 4; c++)
        {
            for (int32_t y = 0; y < 64; y++)
            {
                const uint8_t* row = gTexels[t] + y * 32 + c * 8;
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

// --- a page -------------------------------------------------------------------

static void quadCommand(int32_t x, int32_t y, uint16_t pmod, uint32_t colr, uint32_t srca, uint16_t left,
                        uint16_t right)
{
    volatile vdp1_cmd_t& c = gList[gCommand];
    const uint32_t grd = VRAM_GOURAUD + gCommand * 8;
    c.ctrl = CMD_DISTORTED_SPRITE;
    c.link = 0;
    c.pmod = pmod;
    c.colr = colr;
    c.srca = srca >> 3;
    c.size = (QUAD_W / 8) << 8 | QUAD_H;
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
    g[0] = left;                // A, B, C, D: top left round to bottom left
    g[1] = right;
    g[2] = right;
    g[3] = left;
    gCommand++;
}

// The light's level over the quad edge where it is, centred on the edge.
static void lightTick(int32_t light)
{
    char text[3];
    text[0] = light >= 10 ? '0' + light / 10 : '0' + light;
    text[1] = light >= 10 ? '0' + light % 10 : 0;
    text[2] = 0;
    const int32_t x = STRIP_X + (16 - light) * QUAD_W - (light >= 10 ? 8 : 4);
    label(x < 0 ? 0 : x > 352 - 16 ? 352 - 16 : x, STRIP_Y - 10, text);
}

static void page(int32_t p)
{
    // this page's CRAM (its entry 0 black: the line colour)
    volatile uint16_t* cram = (volatile uint16_t*)VDP2_CRAM;
    for (int32_t i = gCramStart[p]; i < gCramStart[p + 1]; i++) {
        cram[i - gCramStart[p]] = gCram[i];
    }
    // its tables, a quad's 16 one after another, and its picture
    volatile uint16_t* tables = (volatile uint16_t*)(VDP1_VRAM + VRAM_TABLES);
    for (int32_t s = 0; s < STRIPS; s++)
    {
        for (int32_t q = 0; q < QUADS; q++)
        {
            for (int32_t i = 0; i < 16; i++) {
                tables[(s * QUADS + q) * 16 + i] = gQuads[p][s][q].table[i];
            }
        }
    }
    volatile uint16_t* bitmap = (volatile uint16_t*)(VDP1_VRAM + VRAM_BITMAP);
    for (int32_t q = 0; q < QUADS; q++)
    {
        for (int32_t i = 0; i < QUAD_W * QUAD_H; i++) {
            bitmap[q * QUAD_W * QUAD_H + i] = gBitmaps[p][q][i];
        }
    }

    labelsClear();
    label(8, 4, gPageNames[p]);
    label(8, 14, gLegends[p]);
    static const int32_t ticks[] = { 16, 13, 8, 4, 2, 0 };
    for (int32_t i = 0; i < int32_t(sizeof(ticks) / sizeof(ticks[0])); i++) {
        lightTick(ticks[i]);
    }

    gList[0].ctrl = CMD_SYSTEM_CLIP;
    gList[0].xc = 351;
    gList[0].yc = 223;
    gList[1].ctrl = CMD_LOCAL_COORD;
    gList[1].xa = 0;
    gList[1].ya = 0;
    gCommand = 2;
    const uint32_t texels = VRAM_TEXELS + gPageTexture[p] * TEXTURE_BYTES;
    for (int32_t s = 0; s < gStripCount[p]; s++)
    {
        const int32_t y = STRIP_Y + s * STRIP_STEP;
        for (int32_t q = 0; q < QUADS; q++)
        {
            const int32_t x = STRIP_X + q * QUAD_W;
            if (gKinds[p][s] == 0)
            {
                quadCommand(x, y, PMOD_RGB16 | PMOD_NO_ECD_SPD, 0, VRAM_BITMAP + q * BITMAP_BYTES, 0, 0);
                continue;
            }
            const HueQuad& hq = gQuads[p][s][q];
            quadCommand(x, y, PMOD_LUT16 | PMOD_GOURAUD | PMOD_NO_ECD_SPD,
                        (VRAM_TABLES + (s * QUADS + q) * TABLE_BYTES) >> 3,
                        texels + (q & 3) * 64 * 8 + BAND * 8, hq.left, hq.right);
        }
        label(8, y + QUAD_H / 2 - 4, gStripNames[p][s]);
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
    VDP2_RAMCTL = RAMCTL_VRAMD | RAMCTL_VRBMD | RAMCTL_CRAM_2048;
    VDP2_CRAOFB = 0;            // sprite palette numbers from CRAM's start
    VDP2_SPCTL = SPCTL_SPCLMD | SPCTL_TYPE4 | SPCTL_CALC_PRI5;
    VDP2_PRISA = 5 << 8 | 6;    // priority register 1 (the darkened pixels) 5, register 0 6
    for (int32_t n = 0; n < 4; n++) {
        VDP2_CCRS(n) = uint16_t(gRatios[2 * n + 1] << 8 | gRatios[2 * n]);
    }
    REG16(VDP2_VRAM + LINE_COLOUR_ADDR) = 0;
    VDP2_LCTAU = (LINE_COLOUR_ADDR >> 17) & 7;
    VDP2_LCTAL = (LINE_COLOUR_ADDR >> 1) & 0xFFFF;
    VDP2_LNCLEN = LNCLEN_SPLCEN;
    VDP2_CCCTL = CCCTL_SPCCEN;
    uploadTextures();
    page(0);
    VDP1_PTMR = 2;              // plotted every field
    for (int32_t p = 0;; p = (p + 1) % PAGES)
    {
        waitVblank();
        page(p);
        for (int32_t v = 0; v < 60 * PAGE_SECONDS; v++) {
            waitVblank();
        }
    }
}
