// The hue rows test card (make huecard, tools/huecard.py, tools/huerows.py): room textures drawn by
// VDP1 under a light falling from 16 (left) to 0 (right), a level a quad, four ways one under
// another, to judge on the Saturn: the PlayStation's multiply with its dither (a picture worked out
// by tools/huecard.py), the game's shading today, and hue rows with CRAM at 5 and at 8 bits a
// channel. Then floor pages: a floor texture lit as the VDP2 floor is, a flat light a tile, in
// today's steps and in the coarser ones the hue rows' CRAM would leave the floors. A program of its
// own, on a disc of its own; the pages turn every 8 seconds.
//
// Hue rows: a quad's colour table holds palette numbers (row << 5 | entry, MSB 0), which VDP1 writes
// to the frame buffer and VDP2 looks up in CRAM; gouraud's red field moves a texel along its row
// (green and blue at 16 add nothing to the row number). CRAM runs in its 1024-colour mode, 8 bits a
// channel; the 5-bit strips' entries have their low 3 bits 0, as the 2048-colour mode shows them.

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
#define RAMCTL_CRAM_RGB8 0x2000     // CRAM as 1024 colours of 8 bits a channel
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
    // this page's CRAM: 32 bits an entry, blue in the high half
    volatile uint16_t* cram = (volatile uint16_t*)VDP2_CRAM;
    for (int32_t i = gCramStart[p]; i < gCramStart[p + 1]; i++)
    {
        const int32_t e = i - gCramStart[p];
        cram[2 * e] = uint16_t(gCram[i] >> 16);
        cram[2 * e + 1] = uint16_t(gCram[i]);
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
    for (int32_t s = 0; s < STRIPS; s++)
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
    VDP2_RAMCTL = RAMCTL_VRAMD | RAMCTL_VRBMD | RAMCTL_CRAM_RGB8;
    VDP2_CRAOFB = 0;            // sprite palette numbers from CRAM's start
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
