#ifndef H_DRAW
#define H_DRAW

#include "common.h"
#include "item.h"
#include "trace.h"

//#define TEST_ROOM_CACHE

#ifdef TEST_ROOM_CACHE
RoomVertex roomVert[512];
EWRAM_DATA RoomQuad roomQuads[512];
EWRAM_DATA RoomTriangle roomTri[64];
#endif

void drawInit()
{
    renderInit();

    for (int32 i = 0; i < MAX_RAND_TABLE; i++)
    {
        gRandTable[i] = (rand_draw() >> 5) - 511;
    }

    for (int32 i = 0; i < MAX_CAUSTICS; i++)
    {
        int16 rot = i * (ANGLE_90 * 4) / MAX_CAUSTICS;
        gCaustics[i] = sin(rot) * 768 >> FIXED_SHIFT;
    }
}

void drawFree()
{
    renderFree();
}

void drawLevelInit()
{
    renderLevelInit();

#ifdef TEST_ROOM_CACHE
    Room &room = rooms[14];

    memcpy(roomVert, room.data.vertices, sizeof(RoomVertex) * room.info->verticesCount);
    memcpy(roomQuads, room.data.quads, sizeof(RoomQuad) * room.info->quadsCount);
    memcpy(roomTri, room.data.triangles, sizeof(RoomTriangle) * room.info->trianglesCount);

    room.data.vertices = roomVert;
    room.data.quads = roomQuads;
    room.data.triangles = roomTri;
#endif
}

void drawLevelFree()
{
    renderLevelFree();
}

// The font's glyph widths and the characters' glyphs, retail's (0x06062d6c,
// 0x06062ddc): its punctuation draws the pad's buttons, as the Controls page
// shows them.
const static uint8 char_width[110] = {
    14, 11, 11, 11, 11, 11, 11, 13, 8, 11, 12, 11, 13, 13, 12, 11, 12, 12, 11, 12, 13, 13, 13, 12, 12, 11, // A-Z
    9, 9, 9, 9, 9, 9, 9, 9, 5, 9, 9, 5, 12, 10, 9, 9, 9, 8, 9, 8, 9, 9, 11, 9, 9, 9, // a-z
    12, 8, 10, 10, 10, 10, 10, 9, 10, 10, // 0-9
    5, 5, 5, 11, 9, 10, 8, 6, 6, 7, 7, 3, 11, 8, 13, 16, 9, 4, 12, 12,
    7, 5, 7, 7, 7, 7, 7, 7, 7, 7, 16, 14, 14, 14, 16, 16, 16, 16, 16, 12, 14, 8, 8, 8, 8, 8, 8, 8
};

static const uint8 char_map[102] = {
    0, 64, 66, 76, 77, 74, 78, 79, 108, 109, 92, 75, 63, 71, 62, 68, 52, 53, 54, 55, 56, 57, 58, 59,
    60, 61, 73, 93, 94, 107, 95, 65, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17,
    18, 19, 20, 21, 22, 23, 24, 25, 80, 96, 81, 97, 98, 99, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36,
    37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 100, 101, 102, 106, 0, 0, 0, 0, 0, 0, 0
};

X_INLINE int32 charRemap(char c)
{
    if (c < 11)
        return c + 81;
    if (c < 16)
        return c + 91;
    return char_map[c - 32];
}

// A count in the font's small digits, after "%5d" if width is 5, and a gun's
// letter after it (A shotgun, B magnums, C Uzis) if gun isn't 0: retail's
// MakeAmmoString (06015f34).
void ammoString(char* buf, int32 value, int32 width, char gun)
{
    char num[16];
    int2str(value, num);
    char* p = buf;
    for (int32 pad = width - int32(strlen(num)); pad > 0; pad--) {
        *p++ = ' ';
    }
    for (const char* c = num; *c; c++) {
        *p++ = char(*c - '0' + 1);
    }
    if (gun)
    {
        *p++ = ' ';
        *p++ = char(gun - 'A' + 12);
    }
    *p = 0;
}

int32 getTextWidth(const char* text)
{
    int32 w = 0;

    char c;
    while ((c = *text++) != 0)
    {
        if (c == ' ') {
            w += 6;
            continue;
        }
        w += char_width[charRemap(c)] + 1;
    }

    return w;
}

void drawText(int32 x, int32 y, const char* text, TextAlign align)
{
    if (!text || !*text)
        return;

    if (align == TEXT_ALIGN_CENTER) {
        x += (FRAME_WIDTH - getTextWidth(text)) >> 1;
    }

    if (align == TEXT_ALIGN_RIGHT) {
        x += FRAME_WIDTH - getTextWidth(text);
    }

    int32 index;
    char c;
    while ((c = *text++) != 0)
    {
        if (c == ' ') {
            x += 6;
            continue;
        }

        if (c == '$') { // special char
            index = *text++;
        } else {
            index = charRemap(c);
        }

        int32 iy = y;

        if (c == 'p') { // TODO investigate!
            iy--;
        }

        renderGlyph(x, iy, level.models[ITEM_GLYPHS].start + index);
        x += char_width[index] + 1;
    }
}

// Retail's shadow sizes by type (its object table's +0x2e, set up in
// 0602cf08), less 1; 0: none. The mutants copy the winged one's; the mummy,
// the skateboard, the cutscenes' actors and everything past the sword have none.
static const uint8 kShadowSize[ITEM_TRAP_SWORD + 1] = {
    159, 0, 0, 0, 0, 0, 159,                // Lara; the doppelganger
    127, 127, 127, 84, 84,                  // wolf, bear, bat; crocodiles
    127, 127, 127, 127, 127, 127,           // lions, puma, gorilla, rats
    63, 127, 84, 84, 84, 84,                // T-rex, raptor, mutants, centaur
    0, 0, 0, 127, 127, 0, 127, 127, 127, 127,   // mummy; Larson, Pierre, skater, cowboy, Kold, Natla
    84, 0, 127, 0, 0, 127, 0, 0, 0,         // Adam; the pendulum; darts
    255                                     // the Damocles sword
};

// The item's shadow, on the floor under it.
void drawShadow(const ItemObj* item, int32 size)
{
    const Sector* sector = item->room->getSector(item->pos.x, item->pos.z);
    int32 floor = sector->getFloor(item->pos.x, item->pos.y, item->pos.z);
    renderShadowCall(item, floor, size);
}

void drawSprite(const ItemObj* item)
{
    renderSprite(item->pos.x, item->pos.y, item->pos.z, item->intensity << 5, level.models[item->type].start + item->frameIndex, false);
}

// The renderer tests the model's sphere, poses and lights it, and draws its
// shadow if it is shown.
#ifdef PAL_BLEND
void renderModelTween(const ItemObj* item);     // saturn/render.cpp
#endif
void drawModel(const ItemObj* item)
{
#ifdef PAL_BLEND
    renderModelTween(item);
#else
    renderModel(item);
#endif
    if (item->type <= ITEM_TRAP_SWORD && kShadowSize[item->type]) {
        drawShadow(item, kShadowSize[item->type] + 1);
    }
}

void renderObjectsRoom(int32 room);     // saturn/render.cpp: the room whose objects are drawn (-1 none), its sprites
                                        // fading with it

// The items standing in a room.
static void drawRoomItems(Room* room)
{
    ItemObj* item = room->firstItem;
    while (item)
    {
        if ((item->flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE)
        {
            traceDetailBegin(TR_ITEM, item->type);
            item->draw();
            traceDetailEnd(TR_ITEM, item->type);
        }
        item = item->nextItem;
    }
}

// What stands in a room seen: sprites, static meshes and, unless a cutscene draws them (drawCinematicRooms),
// items.
void drawRoomObjects(Room* room, bool items = true)
{
    setViewport(room->clip);
    renderObjectsRoom(room - rooms);

    const RoomInfo* info = room->info;
    const RoomData& data = room->data;

    int32 rx = info->x << 8;
    int32 ry = info->yTop;
    int32 rz = info->z << 8;

    setPaletteIndex(ROOM_FLAG_WATER(info->flags) ? 1 : 0);

    for (int32 i = 0; i < info->spritesCount; i++)
    {
        const RoomSprite* sprite = data.sprites + i;
        renderRoomSprite(sprite->pos.x + rx, sprite->pos.y, sprite->pos.z + rz, sprite->g << 5, sprite->index, true);
    }

    rx -= gCameraViewPos.x;
    ry = -gCameraViewPos.y;
    rz -= gCameraViewPos.z;

#ifdef NO_STATIC_MESH_PLANTS
    #error "the renderer draws every static mesh"
#endif
    for (int32 i = 0; i < info->meshesCount; i++) {
        renderStatic(data.meshes + i, rx, ry, rz, room - rooms, i);
    }

    if (items) {
        drawRoomItems(room);
    }
    renderObjectsRoom(-1);
}

void drawRooms(Camera* camera)
{
    traceBegin(TRACE_MASTER, TR_VIEW);
    RectMinMax vp = viewport;

    setCameraWater(ROOM_FLAG_WATER(camera->view.room->info->flags));
    // a camera pushed into a wall sees past the rooms' faces, where nothing
    // would draw this frame
    setSceneClear(checkWall(camera->view.room, camera->view.pos.x, camera->view.pos.y + camera->shift, camera->view.pos.z));

    Room** visRoom = renderWalkDoors(camera->view.room);
    traceEnd(TRACE_MASTER, TR_VIEW);

    // Lara before the rooms' objects and whether or not her room is seen, as
    // the original draws her: climbing out of a room, she is still in it
    uint32 laraStatus[MAX_PLAYERS] = {};
    setViewport(vp);
    traceBegin(TRACE_MASTER, TR_LARA);
    for (int32 i = 0; i < MAX_PLAYERS; i++)
    {
        Lara* lara = players[i];
        if (lara)
        {
            laraStatus[i] = lara->flags & ITEM_FLAG_STATUS;
            if (laraStatus[i] != ITEM_FLAG_STATUS_INVISIBLE)
            {
                setPaletteIndex(ROOM_FLAG_WATER(lara->room->info->flags) ? 1 : 0);
                lara->draw();
            }
            lara->flags |= ITEM_FLAG_STATUS_INVISIBLE; // skip drawing in the general pass
        }
    }
    traceEnd(TRACE_MASTER, TR_LARA);

    while (*visRoom)
    {
        Room* room = *visRoom++;
        renderPoll();   // the last list up as soon as VDP1 is done (render.h)
        traceDetailBegin(TR_OBJECTS, room - rooms);
        drawRoomObjects(room);
        traceDetailEnd(TR_OBJECTS, room - rooms);
        room->reset();
    }

    for (int32 i = 0; i < MAX_PLAYERS; i++)
    {
        Lara* lara = players[i];
        if (lara)
        {
            lara->flags = (lara->flags & ~ITEM_FLAG_STATUS) | laraStatus[i];
        }
    }

    setCameraWater(false);
    setPaletteIndex(0);
    setViewport(vp);
}

// A cutscene: the rooms the walk from the camera's sees, and the items of every room (not a flip map's other
// side) on the whole screen, as retail draws them (DrawPhaseCinematic draws every room's objects); nor does the
// renderer test them by the portals their rooms were seen by (saturn/render.cpp itemsAnywhere). An actor's
// room stays the one it starts in as it walks: CUT4's Natla, of room 16, stands in room 15 before a camera
// there that faces away from the door to 16 (frames 473-781).
void drawCinematicRooms()
{
    RectMinMax vp = viewport;
    setCameraWater(ROOM_FLAG_WATER(gCinematicCamera.view.room->info->flags));

    Room** visRoom = renderWalk(gCinematicCamera.view.room);
    while (*visRoom)
    {
        Room* room = *visRoom++;
        drawRoomObjects(room, false);
        room->reset();
    }

    setViewport(vp);
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        Room* room = rooms + i;
        bool other = false;
        for (int32 j = 0; j < level.roomsCount && room->firstItem && !other; j++) {
            other = (rooms[j].alternateRoom == i);
        }
        if (!room->firstItem || other)
            continue;
        renderObjectsRoom(i);
        setPaletteIndex(ROOM_FLAG_WATER(room->info->flags) ? 1 : 0);
        drawRoomItems(room);
    }
    renderObjectsRoom(-1);

    setCameraWater(false);
    setPaletteIndex(0);
    setViewport(vp);
}

// Retail's pickups shown (AddDisplayPickup 060161d0, DrawPickups 060160f8):
// up to three sprites bottom right, 75 ticks each, the first a tenth of the
// width in from the corner, the next each a third more to the left.
struct PickupShown
{
    int16 timer;
    int16 sprite;
};

EWRAM_DATA PickupShown gPickups[3];

void pickupShow(int32 type)
{
    for (int32 i = 0; i < 3; i++)
    {
        if (gPickups[i].timer <= 0)
        {
            gPickups[i].timer = 75;
            gPickups[i].sprite = level.models[type].start;
            return;
        }
    }
}

void pickupsClear()
{
    memset(gPickups, 0, sizeof(gPickups));
}

static void drawPickups()
{
    // the ticks since the last frame, from the level's clock; none drawn
    // after a gap (retail's: 1 to 59)
    static uint32 last;
    uint32 elapsed = gSaveGame.time - last;
    last = gSaveGame.time;
    if (elapsed - 1 >= 59)
        return;

    const int32 step = FRAME_WIDTH / 10;
    int32 x = FRAME_WIDTH - step;
    for (int32 i = 0; i < 3; i++, x -= step * 4 / 3)
    {
        PickupShown &p = gPickups[i];
        p.timer -= int16(elapsed);
        if (p.timer > 0) {
            renderScreenSprite(x, LAYOUT_HEIGHT - step, 0x3000, p.sprite);
        } else {
            p.timer = 0;
        }
    }
}

// Retail's bars, top left (DrawAirBar 06015ed8, DrawHealthBar 06015e50): the
// air's at (32, 16) in water, the health's at (32, 28) below it.
void drawHUD(Lara* lara)
{
    if (lara->waterState == WATER_STATE_SURFACE || lara->waterState == WATER_STATE_UNDER) {
        renderBar(32, 16, 100, X_CLAMP(lara->oxygen, 0, LARA_MAX_OXYGEN) / 18, BAR_OXYGEN);
    }

    if (lara->extraL->healthTimer || lara->extraL->weaponState == WEAPON_STATE_READY) {
        renderBar(32, 28, 100, X_CLAMP(lara->health, 0, LARA_MAX_HEALTH) / 10, BAR_HEALTH);
    }

    drawPickups();

    // the rounds of the gun drawn, but the pistols', and none in the bonus
    // game (retail's DrawAmmoInfo, 06015f8c)
    if (lara->extraL->weaponState == WEAPON_STATE_READY && !gProgress.bonus)
    {
        const ExtraInfoLara* e = lara->extraL;
        char buf[16];
        switch (e->weapon)
        {
            case WEAPON_SHOTGUN : ammoString(buf, e->ammo[WEAPON_SHOTGUN] / 6, 5, 'A'); break;
            case WEAPON_MAGNUMS : ammoString(buf, e->ammo[WEAPON_MAGNUMS], 5, 'B'); break;
            case WEAPON_UZIS    : ammoString(buf, e->ammo[WEAPON_UZIS], 5, 'C'); break;
            default             : return;
        }
        drawText(256, 64, buf, TEXT_ALIGN_LEFT);
    }
}

void drawFPS()
{
#ifdef HW_LOG
    osDrawDebug(); // the debug menu, lines and fps, over the frame on VDP2
#elif defined(DEBUG_ROWS)
    if (gShowFps && inventory.state == INV_STATE_NONE)
    {
        char buf[16];
        int2str(fps, buf);
        drawText(-16, LAYOUT_HEIGHT - 16, buf, TEXT_ALIGN_RIGHT);
    }
#endif
}

#ifdef PROFILING
void drawProfiling()
{
    for (int32 i = 0; i < CNT_MAX; i++)
    {
        char buf[32];
        int2str(gCounters[i], buf);
        drawText(2, 16 + 32 + i * 16, buf, TEXT_ALIGN_LEFT);
    }
    flush();
}
#endif

#endif
