// Push blocks as the renderer draws them: what of one nothing can see, and what goes behind what is before it. Compiled
// for size, as only a frame with a block in view runs it.

#include "faces.h"
#include "render.h"

using namespace render;

#define FACE_BLOCK_SHIFT    0       // the draw's flags: what blockFaces gives

// What of a push block isn't drawn, and which of its sides go behind a room's face (renderer/faces.h MESH_HIDDEN_SHIFT's
// bits and MESH_BEHIND_SHIFT's, from FACE_BLOCK_SHIFT).
// Not drawn, as nothing can see it: a side standing against a wall, a ledge or another block at least as tall, both
// ends of the side (a block on its way between two squares has a side against two neighbours), or its lower half
// against one half as tall; and its top, where the ceiling over every corner of it is no higher (a block that
// fills a passage).
// Behind a room's face that hides it, whatever its corners' depths: a side in a dip or along a slope, its foot under the floor before
// it; a side past whose end the floor out from it drops away, with the camera down there, or the ceiling out from it
// hangs lower, with the camera up there: the drop's or the overhang's wall is before the side; and its top, seen
// from over a ledge taller than it.
// Where the block is drawn is its frame's box, which a push carries along the way the block is turned.
//
// A block at rest is read from the level's sectors every fourth frame, and what was found kept: only the camera's
// side of the walls is worked out each frame, and only for a block with such a wall. What stands beside it can move
// three frames before the block's face does.
struct BlockSide
{
    int8 edge, low;             // the floor and the ceiling out from the side, / 256
    uint8 walls[2];             // at its ends, low and high in the mesh's bounds: BEHIND_BELOW, BEHIND_ABOVE, as bits 0, 1
                                // for the drop's wall and 2, 3 for the overhang's; 4: a higher floor there
};
struct BlockKept
{
    const ItemObj* item;
    int32 px, py, pz;           // the item's, as read
    uint16 frameIndex, flipped;
    int16 angle;
    uint8 age;
    uint8 walled;               // the sides with a wall, a bit each; from bit 4, those along a ledge taller than the block
    uint32 bits;                // MESH_HIDDEN's, and BEHIND_FOOT's
    int32 x, z;                 // the middle of the block
    BlockSide sides[4];
};
#define BLOCKS_KEPT     4
#define BLOCK_CODE      __attribute__((section(".blockdraw"), noinline))
static BlockKept gBlocks[BLOCKS_KEPT] __attribute__((section(".blockbss,\"aw\",@nobits!")));

static const int8 kBlockAcross[4][4] = { { 1, 0, 0, 1 }, { 0, 1, -1, 0 }, { -1, 0, 0, -1 }, { 0, -1, 1, 0 } };  // the mesh's x, z in the level
static const int8 kBlockSides[4][2] = { { -1, 0 }, { 1, 0 }, { 0, -1 }, { 0, 1 } };     // the mesh's -x +x -z +z

BLOCK_CODE static const Sector* blockSector(const ItemObj* item, int32 x, int32 y, int32 z)
{
    return item->room->getRoom(x, y, z)->getSector(x, z);
}

// A sector's slope, FLOOR_TYPE_FLOOR's or FLOOR_TYPE_CEILING's: the floor data's word, 0 for a level one.
__attribute__((section(".blockfaces"), noinline)) static uint32 blockSlope(const Sector* sector, uint32 type)
{
    if (!sector->floorIndex)
        return 0;
    const FloorData* fd = level.floors + sector->floorIndex;
    if (FD_FLOOR_TYPE(*fd) == FLOOR_TYPE_FLOOR && type != FLOOR_TYPE_FLOOR)
    {
        if (FD_END(*fd))
            return 0;
        fd += 2;
    }
    return FD_FLOOR_TYPE(*fd) == type ? uint16(fd[1]) : 0;
}

// The middle of a thing's frame in the level: a push and a pull carry Lara and the block along the way they are
// turned, and their places follow once the animation ends.
BLOCK_CODE void blockMiddle(const ItemObj* item, const AABBs &box, int32 &x, int32 &z)
{
    const int32 bx = (box.minX + box.maxX) >> 1, bz = (box.minZ + box.maxZ) >> 1;
    const int8* m = kBlockAcross[uint16(item->angle.y + 0x2000) >> 14];
    x = item->pos.x + m[0] * bx + m[1] * bz;
    z = item->pos.z + m[2] * bx + m[3] * bz;
}

BLOCK_CODE static void blockRead(const ItemObj* item, BlockKept &b)
{
    b.item = item;
    b.px = item->pos.x;
    b.py = item->pos.y;
    b.pz = item->pos.z;
    b.angle = item->angle.y;
    b.frameIndex = item->frameIndex;
    b.flipped = gSaveGame.flipped;
    b.walled = 0;
    const AABBs &box = item->getBoundingBox(true);
    const int8* m = kBlockAcross[uint16(item->angle.y + 0x2000) >> 14];
    int32 x, z;
    blockMiddle(item, box, x, z);
    const int32 floor = item->pos.y + box.maxY, top = floor - 1024 + 16, half = floor - 512;
    b.x = x;
    b.z = z;
    // a glass case round the block (Atlantis's, a static on its very square) has a web over the whole of each of the
    // two sides along the case's x: -1 none, else odd where that is the level's z
    int32 web = -1;
    const RoomInfo* info = item->room->info;
    for (int32 i = 0; i < info->meshesCount; i++)
    {
        const RoomMesh &mesh = item->room->data.meshes[i];
        // within 16 of it both ways: the block's box isn't quite even about it
        if (uint32(((int32(mesh.xy) >> 16) + (info->x << 8) - x + 16) | ((int32(mesh.zf) >> 16) + (info->z << 8) - z + 16)) < 32) {
            web = STATIC_MESH_QUADRANT(mesh.zf);
        }
    }
    uint32 bits = 0;
    for (int32 s = 0; s < 4; s++)
    {
        const int32 nx = m[0] * kBlockSides[s][0] + m[1] * kBlockSides[s][1], nz = m[2] * kBlockSides[s][0] + m[3] * kBlockSides[s][1];
        // how far up the side its two neighbours stand along it (a wall: not counted): at the lowest, and at the highest.
        // A sector's floor is its slope's highest corner, and what the slope leaves open of the side is seen
        int32 ledge = 0x7FFF, crest = -0x7FFF;
        for (int32 end = -1; end <= 1; end += 2)
        {
            const Sector* sector = blockSector(item, x + nx * 640 - nz * end * 448, half, z + nz * 640 + nx * end * 448);
            if (sector->floor == NO_FLOOR)
                continue;
            const uint32 slope = blockSlope(sector, FLOOR_TYPE_FLOOR);
            const int32 sx = FD_SLANT_X(slope), sz = FD_SLANT_Z(slope);
            const int32 across = nx ? sx : sz, along = nx ? sz : sx;
            int32 high = floor - (sector->floor << 8);
            if (across && (across < 0) == (nx + nz < 0)) {
                high -= abs(across) << 8;       // the slope runs down to the block
            }
            crest = X_MAX(crest, high);
            ledge = X_MIN(ledge, high - (abs(along) << 8));
        }
        b.walled |= crest > 1024 + 64 ? 16 << s : 0;
        if (ledge >= 1024 - 16)
        {
            bits |= 1u << s;
            continue;
        }
        const bool lower = ledge >= 512 - 16;
        bits |= lower ? 32u << s : 0;
        if (web >= 0 && (!nx) == (web & 1))
        {
            bits |= BEHIND_WEB << (MESH_HIDDEN_BITS + 3 * s);
            continue;
        }
        const int32 over = ledge - (lower ? 512 : 0);     // what a level floor hides of the lowest quads that show
        if (crest > (lower ? 512 : 0) + 16) {
            bits |= (crest == ledge && uint32(over - 256 + 16) < 32 ? BEHIND_CUT : BEHIND_FOOT) << (MESH_HIDDEN_BITS + 3 * s);
            continue;       // behind the walls at its ends too, which are no farther
        }
        // on its way between two squares it stands on the floor out from the side, which is sorted by its middle: a side as
        // far as the wall at its end would go under that floor
        if ((item->flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_ACTIVE)
            continue;
        const int32 ox = x + nx * 1024, oz = z + nz * 1024;
        const Sector* out = blockSector(item, ox, half, oz);
        if (out->floor == NO_FLOOR)
            continue;
        BlockSide &side = b.sides[s];
        const int32 edge = out->floor << 8, low = out->roomAbove != NO_ROOM ? -0x7F00 : out->ceiling << 8;
        side.edge = int8(edge >> 8);
        side.low = int8(low >> 8);
        for (int32 end = 0; end < 2; end++)
        {
            const int32 way = end ? 1024 : -1024;       // along the side, to the end of the mesh's bounds
            const int32 ax = m[s < 2 ? 1 : 0] * way, az = m[s < 2 ? 3 : 2] * way;
            const Sector* beside = blockSector(item, ox + ax, half, oz + az);
            uint32 walls = 0;
            if (beside->floor != NO_FLOOR)
            {
                const int32 high = beside->roomAbove != NO_ROOM ? -0x7F00 : beside->ceiling << 8;
                if ((beside->floor << 8) > edge + 64) {
                    walls = edge < floor - 64 ? 3 : 1;      // from the floor out from the side down
                }
                if (high < low - 64) {
                    walls |= 12;    // from the ceiling out from it up
                }
                if ((beside->floor << 8) < floor - 64) {
                    walls |= 16;        // the floor there, higher than the block's foot: seen over its edge
                }
            }
            side.walls[end] = uint8(walls);
            b.walled |= walls ? 1 << s : 0;
        }
    }
    bool open = false;
    for (int32 corner = 0; corner < 4 && !open; corner++)
    {
        const Sector* sector = blockSector(item, x + (corner & 1 ? 448 : -448), half, z + (corner & 2 ? 448 : -448));
        open = sector->roomAbove != NO_ROOM || (sector->ceiling << 8) < top - 32 || blockSlope(sector, FLOOR_TYPE_CEILING);
    }
    b.bits = bits | (open ? 0 : MESH_HIDDEN_TOP);
}

// Its bits with the walls that hide a side from where the camera is.
BLOCK_CODE static uint32 blockWalls(const BlockKept &b)
{
    uint32 bits = b.bits;
    const int8* m = kBlockAcross[uint16(b.angle + 0x2000) >> 14];
    const int32 dx = gCameraViewPos.x - b.x, dz = gCameraViewPos.z - b.z, y = gCameraViewPos.y;
    for (int32 s = 0; s < 4; s++)
    {
        if (b.walled >> s & 16)
        {
            const int32 out = kBlockSides[s][0] * (m[0] * dx + m[2] * dz) + kBlockSides[s][1] * (m[1] * dx + m[3] * dz);
            bits |= out > 512 ? 1u << (MESH_OVER + s) : 0;
        }
        if (!(b.walled >> s & 1))
            continue;
        // such a wall faces along the side, away from it: it hides only from past the side's end
        const int32 along = s < 2 ? m[1] * dx + m[3] * dz : m[0] * dx + m[2] * dz;
        if (uint32(along + 512) <= 1024)
            continue;
        const uint32 end = along > 0;
        const BlockSide &side = b.sides[s];
        const uint32 walls = (y > side.edge * 256 ? side.walls[end] & 3 : 0) | (y < side.low * 256 ? side.walls[end] >> 2 & 3 : 0) |
                             (side.walls[end] >> 4);
        if (walls)
        {
            const uint32 shift = MESH_HIDDEN_BITS + 3 * s;
            bits |= (walls * BEHIND_BELOW + end) << shift;
        }
    }
    return bits;
}

#ifdef DEPTH_STUDY
extern int32 gStudyView[7];
#endif

__attribute__((section(".blockfaces"), noinline)) uint32 blockFaces(const ItemObj* item)
{
    // its place, or the next one's turn: each place starts a frame apart, so that two blocks in view aren't read at once
    static uint8 turn __attribute__((section(".blockbss,\"aw\",@nobits!")));
    uint32 k = 0;
    while (k < BLOCKS_KEPT && gBlocks[k].item != item) {
        k++;
    }
    if (k == BLOCKS_KEPT)
    {
        k = turn++ & (BLOCKS_KEPT - 1);
        gBlocks[k].age = uint8(k);
    }
    BlockKept &b = gBlocks[k];
    if (b.item != item || b.px != item->pos.x || b.pz != item->pos.z || b.py != item->pos.y || b.angle != item->angle.y ||
        b.frameIndex != item->frameIndex || b.flipped != gSaveGame.flipped || !(++b.age & 3)) {
        blockRead(item, b);
    }
#ifdef DEPTH_STUDY
    if (*(const volatile int32*)(uintptr_t(gStudyView) | 0x20000000) == 2)
        return 0;       // depthsee.py --missing: every side drawn, each by its own depth
#endif
    return (b.walled ? blockWalls(b) : b.bits) << FACE_BLOCK_SHIFT;
}
