// SAVETEST=N: every N ticks of a run (in play, Lara alive), in a fork of it, the game saved and loaded again as the
// passport does, and what the load didn't bring back printed, a line a field:
//
//   sv TICK LEVEL item INDEX TYPE FIELD BEFORE AFTER
//   sv TICK LEVEL room|box|camera|lara|game INDEX - FIELD BEFORE AFTER
//
// tools/savesweep.py runs it over the bot's whole game and sorts the lines. The run itself goes on untouched.
// SAVEAT=TICK saves and loads in the run itself at that tick, which plays on from the load.

#include <sys/mman.h>
#include <sys/wait.h>

#include "../saturn/savepack.h"

static uint8 gHostSaveFile[SAVE_FILE_BYTES];
static bool gHostSaveReal;      // a save is kept and loads (SAVETEST, SAVEAT); without, as a Saturn with nothing to load

static bool hostSaveWrite()
{
    if (!gHostSaveReal)
        return true;
    uint32 used = sizeof(SaveFile) + gSaveGame.dataSize;     // as osSaveGame (saturn/os.cpp)
    if (used > SAVEGAME_SIZE)
        return false;
    printf("svsize %s %u\n", (const char*)gLevelInfo[gLevelID].data, used);
    if (const char* dir = getenv("SAVEDUMP"))    // SAVEDUMP=DIR: the file as it is, and each item's place and type in the level, for sizing it
    {
        char path[512];
        snprintf(path, sizeof(path), "%s/%s_%d.sav", dir, (const char*)gLevelInfo[gLevelID].data, gHostTick);
        if (FILE* f = fopen(path, "wb"))
        {
            const int32 head[] = { int32(sizeof(SaveFile)), int32(gSaveGame.dataSize), gLevelItemsCount, level.itemsCount, level.camerasCount };
            fwrite(head, sizeof(head), 1, f);
            for (int32 i = 0; i < gLevelItemsCount; i++)
            {
                const ItemObjInfo o = i < level.itemsCount ? level.itemsInfo[i] : ItemObjInfo();
                const Model &m = level.models[items[i].type];
                const int32 anim = m.count > 0 ? m.animIndex : 0;
                const int32 row[] = { items[i].type, o.type, o.roomIndex, o.pos.x, o.pos.y, o.pos.z, o.flags, anim,
                                      m.count > 0 ? level.anims[anim].frameBegin : 0, m.count > 0 ? level.anims[anim].state : 0,
                                      items[i].health != NOT_ENEMY };
                fwrite(row, sizeof(row), 1, f);
            }
            fwrite(&gSaveFile, sizeof(SaveFile), 1, f);
            fwrite(gSaveData, gSaveGame.dataSize, 1, f);
            fclose(f);
        }
    }
    // as osSaveGame and osReadSave (saturn/os.cpp)
    uint8* area = (uint8*)SAVE_AREA_ADDR;
    uint8* top = area + SAVEGAME_SIZE;
    memcpy(area, &gSaveFile, sizeof(SaveFile));
    memmove(top - used, area, used);
    used = savePack(top - used, top, area) - area;
    printf("svpacked %s %u\n", (const char*)gLevelInfo[gLevelID].data, used);
    if (used > SAVE_FILE_BYTES) {
        printf("sv %d %s game 0 - toolong %u %u\n", gHostTick, (const char*)gLevelInfo[gLevelID].data, used, SAVE_FILE_BYTES);
        return false;
    }
    memset(area + used, 0, SAVE_FILE_BYTES - used);
    memcpy(gHostSaveFile, area, SAVE_FILE_BYTES);
    return true;
}

static bool hostSaveRead()
{
    if (!gHostSaveReal)
        return false;
    uint8* area = (uint8*)SAVE_AREA_ADDR;
    uint8* top = area + SAVEGAME_SIZE;
    memset(area, 0xA5, SAVEGAME_SIZE);
    memcpy(top - SAVE_FILE_BYTES, gHostSaveFile, SAVE_FILE_BYTES);
    saveUnpack(top - SAVE_FILE_BYTES, top, area);
    memcpy(&gSaveFile, area, sizeof(SaveFile));
    return true;
}

struct SaveView
{
    struct Item {
        int32 type, room, x, y, z, ax, ay, az, flags, vSpeed, hSpeed, anim, frame, state, next, goal, water, head, aggression,
              health, timer, mood, turn, floor, listed, ai, intensity, there;
    } items[MAX_ITEMS];
    int32 itemsCount;
    struct Sec { int32 floorIndex, box, below, floor, above, ceiling; };
    Sec* sectors[MAX_ROOMS];
    int32 sectorsCount[MAX_ROOMS];
    int32 overlap[MAX_BOXES], cameraFlags[MAX_CAMERAS];
    int32 lara[32], game[8 + 64 + 64 + MAX_FLIPMAPS];
};

static const char* const kItemFields[] = { "type", "room", "x", "y", "z", "ax", "ay", "az", "flags", "vSpeed", "hSpeed", "anim",
    "frame", "state", "next", "goal", "water", "headOffset", "aggression", "health", "timer", "mood", "turnSpeed", "roomFloor",
    "listed", "ai", "intensity", "there" };

static const char* const kLaraFields[] = { "swimTimer", "weaponState", "moveAngle", "hitFrame", "hitTimer", "weapon", "goalWeapon",
    "headX", "headY", "torsoX", "torsoY", "armRanim", "armRframe", "armLanim", "armLframe", "targetR", "ammo0", "ammo1", "ammo2",
    "ammo3", "healthTimer", "dozy", "flowSink", "meshes", "lastInput" };

static SaveView gSaveBefore, gSaveAfter;
static uint8* gSaveArena;       // the views' sectors are taken from here: memory the forks share

static SaveView::Sec* saveSectors(int32 n)
{
    SaveView::Sec* at = (SaveView::Sec*)gSaveArena;
    gSaveArena += n * sizeof(SaveView::Sec);
    return at;
}

static void saveView(SaveView &v)
{
    memset(&v, 0, sizeof(v));
    v.itemsCount = gLevelItemsCount;
    for (int32 i = 0; i < gLevelItemsCount; i++)
    {
        const ItemObj &o = items[i];
        SaveView::Item &s = v.items[i];
        s = { o.type, o.room ? int32(o.room - rooms) : -1, o.pos.x, o.pos.y, o.pos.z, o.angle.x, o.angle.y, o.angle.z,
              o.flags, o.vSpeed, o.hSpeed, o.animIndex, o.frameIndex, o.state, o.nextState, o.goalState, o.waterState, o.headOffset,
              o.aggression, o.health, o.timer, o.type == ITEM_LARA ? 0 : o.mood, o.turnSpeed, o.roomFloor, 0, o.extra != NULL, o.intensity, 0 };
    }
    // there to be drawn or touched: on its room's list, and not invisible (draw.h, Lara's collideObjects)
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        for (const ItemObj* o = rooms[r].firstItem; o; o = o->nextItem)
        {
            if (o - items < gLevelItemsCount && (o->flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
                v.items[o - items].there++;
            }
        }
    }
    for (const ItemObj* o = ItemObj::sFirstActive; o; o = o->nextActive)
    {
        if (o - items < gLevelItemsCount) {
            v.items[o - items].listed++;
        }
    }
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        const Room &room = rooms[r];
        int32 n = v.sectorsCount[r] = room.info->xSectors * room.info->zSectors;
        v.sectors[r] = saveSectors(n);
        for (int32 i = 0; i < n; i++)
        {
            const Sector &s = room.sectors[i];
            v.sectors[r][i] = { s.floorIndex, s.boxIndex, s.roomBelow, s.floor, s.roomAbove, s.ceiling };
        }
    }
    for (int32 i = 0; i < level.boxesCount; i++) {
        v.overlap[i] = level.boxes[i].overlap;
    }
    for (int32 i = 0; i < level.camerasCount; i++) {
        v.cameraFlags[i] = level.cameras[i].flags;
    }
    const ExtraInfoLara &e = *players[0]->extraL;
    uint32 meshSum = 0;
    for (int32 i = 0; i < JOINT_MAX; i++) {
        meshSum = meshSum * 31 + e.meshes[i];
    }
    const int32 lara[] = { e.swimTimer, e.weaponState, e.moveAngle, e.hitFrame, e.hitTimer, e.weapon, e.goalWeapon, e.head.angle.x,
        e.head.angle.y, e.torso.angle.x, e.torso.angle.y, e.armR.animIndex, e.armR.frameIndex, e.armL.animIndex, e.armL.frameIndex,
        e.armR.target ? int32(e.armR.target - items) : -1, e.ammo[0], e.ammo[1], e.ammo[2], e.ammo[3], e.healthTimer, e.dozy,
        e.flowSink ? int32(e.flowSink - level.cameras) : -1, int32(meshSum), e.lastInput };
    memcpy(v.lara, lara, sizeof(lara));
    int32* g = v.game;
    *g++ = gLevelItemsCount;
    *g++ = gEffect;
    *g++ = gEffectTimer;
    *g++ = gCurTrack;
    *g++ = gSaveGame.flipped;
    *g++ = gSaveGame.secrets | gSaveGame.pickups << 8 | gSaveGame.kills << 16;
    *g++ = gSaveGame.time;
    *g++ = dynSectorsCount;
    for (int32 i = 0; i < 64; i++) *g++ = gSaveGame.tracks[i];
    for (int32 i = 0; i < 64; i++) *g++ = i < int32(X_COUNT(inventory.counts)) ? inventory.counts[i] : 0;
    for (int32 i = 0; i < MAX_FLIPMAPS; i++) *g++ = gSaveGame.flipmaps[i];
}

static const char* gSaveTag = "sv";      // the start of each line told
static void saveDiff(int32 tick)
{
    const char* name = (const char*)gLevelInfo[gLevelID].data;
    const SaveView &a = gSaveBefore, &b = gSaveAfter;
    for (int32 i = 0; i < a.itemsCount; i++)
    {
        const int32 *p = &a.items[i].type, *q = &b.items[i].type;
        for (uint32 f = 0; f < X_COUNT(kItemFields); f++) {
            if (p[f] != q[f]) {
                printf("%s %d %s item %d %d %s %d %d\n", gSaveTag, tick, name, i, a.items[i].type, kItemFields[f], p[f], q[f]);
            }
        }
    }
    static const char* const secFields[] = { "floorIndex", "box", "below", "floor", "above", "ceiling" };
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        if (a.sectorsCount[r] != b.sectorsCount[r]) {
            printf("%s %d %s room %d - sectors %d %d\n", gSaveTag, tick, name, r, a.sectorsCount[r], b.sectorsCount[r]);
            continue;
        }
        const int32 zs = rooms[r].info->zSectors;
        for (int32 i = 0; i < a.sectorsCount[r]; i++) {
            const int32 *p = &a.sectors[r][i].floorIndex, *q = &b.sectors[r][i].floorIndex;
            for (int32 f = 0; f < 6; f++) {
                if (p[f] != q[f]) {
                    printf("%s %d %s room %d %d,%d sector.%s %d %d\n", gSaveTag, tick, name, r, i / zs, i % zs, secFields[f], p[f], q[f]);
                }
            }
        }
    }
    for (int32 i = 0; i < level.boxesCount; i++) {
        if (a.overlap[i] != b.overlap[i]) {
            printf("%s %d %s box %d - overlap %x %x\n", gSaveTag, tick, name, i, a.overlap[i], b.overlap[i]);
        }
    }
    for (int32 i = 0; i < level.camerasCount; i++) {
        if (a.cameraFlags[i] != b.cameraFlags[i]) {
            printf("%s %d %s camera %d - flags %x %x\n", gSaveTag, tick, name, i, a.cameraFlags[i], b.cameraFlags[i]);
        }
    }
    for (uint32 f = 0; f < X_COUNT(kLaraFields); f++) {
        if (a.lara[f] != b.lara[f]) {
            printf("%s %d %s lara 0 - %s %d %d\n", gSaveTag, tick, name, kLaraFields[f], a.lara[f], b.lara[f]);
        }
    }
    static const char* const gameFields[] = { "levelItems", "effect", "effectTimer", "track", "flipped", "stats", "time", "dynSectors" };
    for (uint32 i = 0; i < X_COUNT(a.game); i++)
    {
        if (a.game[i] == b.game[i])
            continue;
        if (i < 8) {
            printf("%s %d %s game 0 - %s %d %d\n", gSaveTag, tick, name, gameFields[i], a.game[i], b.game[i]);
        } else {
            int32 k = i - 8;
            printf("%s %d %s game %d - %s %d %d\n", gSaveTag, tick, name, k < 128 ? k & 63 : k - 128, k < 64 ? "trackFlags" : k < 128 ? "ring" : "flipmap",
                   a.game[i], b.game[i]);
        }
    }
}

// two ticks on, no button held
static void saveLater()
{
    keys = 0;
    for (int32 i = 0; i < 2; i++) {
        gameUpdate(1, true);
        levelCommit();
    }
}

// saved at a crystal and loaded from the passport: gameUpdate's own way (the level change to LVL_LOAD), less its
// first tick. The doors, bridges and falling floors that are on put their sectors and boxes right as they next run:
// those are looked at two ticks on, beside the same two ticks without the load (in a fork of their own).
static void saveLoadHere()
{
    gSaveArena = (uint8*)mmap(NULL, 16 << 20, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    SaveView* control = (SaveView*)gSaveArena;
    gSaveArena += sizeof(SaveView);

    saveView(gSaveBefore);
    uint8* mine = gSaveArena;
    pid_t child = fork();
    if (child == 0)
    {
        gSaveArena = mine + (8 << 20);
        saveLater();
        saveView(*control);
        _exit(0);
    }
    waitpid(child, NULL, 0);

    if (!gameSave())
        return;
    gLevelID = LVL_LOAD;
    if (!gameLoad())
        return;
    levelCommit();
    saveView(gSaveAfter);

    saveLater();
    static SaveView later;
    saveView(later);
    memcpy(gSaveBefore.sectors, control->sectors, sizeof(later.sectors));
    memcpy(gSaveBefore.overlap, control->overlap, sizeof(later.overlap));
    memcpy(gSaveAfter.sectors, later.sectors, sizeof(later.sectors));
    memcpy(gSaveAfter.overlap, later.overlap, sizeof(later.overlap));
    gHanded = false;
}

// as a crystal takes a save: Lara standing on the ground, her hands free (object.h Crystal)
static bool saveSpot()
{
    const Lara* lara = players[0];
    return gameInPlay() && gLevelID != LVL_TR1_GYM && lara->health > 0 && lara->state == Lara::STATE_STOP &&
           !(lara->flags & ITEM_FLAG_GRAVITY) && lara->extraL->weaponState == WEAPON_STATE_FREE;
}

// PICKUPS=1: the pickups with a trigger under them (it marks one taken as used, where another stays invisible). The
// floor data is read end to end, not by the rooms' sectors: a closed door blanks those in front of it.
static void savePickups()
{
    // up to the next of the level's tables: it holds no count of its own
    const void* const tables[] = { level.roomsInfo, level.meshes, level.meshOffsets, level.anims, level.animStates, level.animRanges,
        level.animCommands, level.nodes, level.animFrames, level.models, level.staticMeshes, level.boxes, level.overlaps, level.itemsInfo };
    const FloorData* end = NULL;
    for (uint32 i = 0; i < X_COUNT(tables); i++)
    {
        const FloorData* t = (const FloorData*)tables[i];
        if (t > level.floors && (!end || t < end)) {
            end = t;
        }
    }
    for (const FloorData* fd = level.floors + 1; fd < end;)
    {
        const uint32 cmd = *fd++;
        const int32 type = FD_FLOOR_TYPE(cmd);
        if (type != FLOOR_TYPE_TRIGGER)
        {
            fd += type != FLOOR_TYPE_LAVA;
            continue;
        }
        fd++;
        const int32 item = FD_ARGS(*fd);
        if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_PICKUP && item < level.itemsCount) {
            printf("pickup %s item %d type %d\n", (const char*)gLevelInfo[gLevelID].data, item, items[item].type);
        }
        uint32 action;
        do {
            action = *fd++;
            if (FD_ACTION(action) == TRIGGER_ACTION_ACTIVATE_CAMERA || FD_ACTION(action) == TRIGGER_ACTION_FLYBY) {
                action = *fd++;
            }
        } while (!FD_END(action) && fd < end);
    }
}

static void saveTest(int32 tick)
{
    static LevelID listed = getenv("PICKUPS") ? LVL_TR1_TITLE : LVL_MAX;
    if (listed != LVL_MAX && listed != gLevelID && isPlayLevel(gLevelID)) {
        listed = gLevelID;
        savePickups();
    }
    static const int32 every = getenv("SAVETEST") ? atoi(getenv("SAVETEST")) : 0;
    static int32 due = getenv("SAVESHARD") ? atoi(getenv("SAVESHARD")) : 0;     // SAVESHARD=K: ticks K past them
    static const int32 at = getenv("SAVEAT") ? atoi(getenv("SAVEAT")) : -1;
    if (!every && at < 0)
        return;
    const bool ok = saveSpot();
    if (every > 0 && tick >= due && ok)
    {
        while (due <= tick) {
            due += every;
        }
        fflush(stdout);
        pid_t child = fork();
        if (child == 0)
        {
            setvbuf(stdout, NULL, _IOFBF, 1 << 16);
            gHostSaveReal = true;
            alarm(60);
            saveLoadHere();
            saveDiff(tick);
            printf("svdone %d %s\n", tick, (const char*)gLevelInfo[gLevelID].data);
            fflush(stdout);
            _exit(0);
        }
        int status = 0;
        waitpid(child, &status, 0);
        if (!WIFEXITED(status) || WEXITSTATUS(status)) {
            printf("svdied %d status %x\n", tick, status);
        }
    }
    if (tick == at && ok)
    {
        gHostSaveReal = true;
        saveLoadHere();
        saveDiff(tick);
    }
}
