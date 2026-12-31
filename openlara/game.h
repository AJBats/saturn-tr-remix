#ifndef H_GAME
#define H_GAME

#include "common.h"
#include "room.h"
#include "camera.h"
#include "item.h"
#include "draw.h"
#include "nav.h"
#include "level.h"
#include "inventory.h"

EWRAM_DATA LevelID gNextLevel = LVL_MAX;
EWRAM_DATA uint32 gLevelStarts;     // levels, saves and cutscenes started: the clock restarts after each
EWRAM_DATA Nav::Cell* gLaraNavCells;  // the players' path searches' cells, a level's boxes each (gameLoadLevel)
static bool gSavePromptDue;     // the level's end asks "Save Game?" before the next loads
static bool gStatsDue;          // and before that shows the finished level's statistics
EWRAM_DATA LevelStats gLevelStats;
#ifdef FLY_TEST
bool gFly;                      // common.h: swim mode, debug builds' START+R
#if defined(TEST_FLY) && !defined(DEBUG_ROWS)
bool gInvincible = true;        // common.h: Makefile FLY=1 from the start
#else
bool gInvincible;
#endif
#endif
#ifdef DEBUG_ROWS
bool gShowFps;
#endif

// Attract demos (retail's StartDemo 06011d48, ProcessDemoInput 06011f48, and
// ControlPhase 0600f66c's demo checks). Left idle, Press START plays the next
// level with a demo after the last level started (Vilcabamba, then Lost
// Valley): Lara with that level's start but her pistols holstered, both
// random seeds as at power-on, and DEMODATA's pad input, a word each tick in
// place of the pad's. Any button (the PlayStation's rule; retail Saturn's
// only START, whose words it keeps), the input's end, or her death (10 s, or
// 2 s at any input) goes back to the title, and the level's start is put back.
EWRAM_DATA bool gDemo;
EWRAM_DATA uint16 gDemoInput;
static const int32* gDemoWords;
static int32 gDemoAt;                   // the next word's
static uint32 gDemoTicks;               // the master's, for the flashing line
static LevelID gDemoLevel;
static StartInfo gDemoKept;             // the level's start, put back after
static LevelID gLastLevel = LVL_TR1_1;  // retail's 06060c28: 1 at boot, then the last level started

#define DEMO_HEADER 7       // Lara's x, y, z, her angles x, y, z, her room
#define DEMO_WORDS  9000    // retail reads no further

void gameStartDemo()
{
    gDemoLevel = (gLastLevel == LVL_TR1_2) ? LVL_TR1_3A : LVL_TR1_2;
    gDemoKept = gProgress.starts[gDemoLevel];
    StartInfo &s = gProgress.starts[gDemoLevel];
    s.ammo[WEAPON_PISTOLS] = 1000;
    s.guns |= 1 << WEAPON_PISTOLS;
    s.gun = WEAPON_PISTOLS;
    s.ready = 0;
    s.available = 1;
    gDemo = true;
    gDemoTicks = 0;
    sndStopTrack();
    gNextLevel = gDemoLevel;
    // the seeds as at power-on before the level is set up, not only after (demoBegin, as retail's StartDemo): its
    // creatures take a random heading as they're made (Enemy, retail's InitialiseCreature), and with the seeds
    // the last demo left each play turned them differently
    gRandSeedLogic = gRandSeedDraw = int32(0xD371F947);
}

void gameDemoEnd()
{
    if (gNextLevel == LVL_MAX) {
        gNextLevel = LVL_TR1_TITLE;
    }
}

// The level loaded: Lara where the demo starts her, its input from the
// first word, the seeds as at power-on.
static void demoBegin()
{
    gDemoWords = osLoadDemo(gLevelID);
    gDemoAt = DEMO_HEADER;
    Lara* lara = players[0];
    if (!gDemoWords || !lara)
    {
        gameDemoEnd();
        return;
    }

    const int32* h = gDemoWords;
    lara->pos = _vec3i(h[0], h[1], h[2]);
    lara->angle = _vec3s(int16(h[3]), int16(h[4]), int16(h[5]));
    if (lara->room != rooms + h[6])
    {
        lara->room->remove(lara);
        rooms[h[6]].add(lara);
    }

    gRandSeedLogic = gRandSeedDraw = int32(0xD371F947);
}

// Retail's input bits (S_UpdateInput, 060374b4) as ours; OPTION (0x100) is
// the pad's, never in the data.
static uint16 demoInput(int32 word)
{
    static const uint16 kBits[13] = {
        IN_UP, IN_DOWN, IN_LEFT, IN_RIGHT, IN_JUMP, IN_WEAPON, IN_ACTION, IN_WALK,
        0, IN_LOOK, IN_STEP_LEFT, IN_STEP_RIGHT, IN_ROLL
    };
    uint16 in = 0;
    for (int32 b = 0; b < 13; b++)
    {
        if (word & (1 << b)) {
            in |= kBits[b];
        }
    }
    return in;
}

#ifdef DEMO_CHECK
// testing: each tick of a demo against the original's (democheck_ref.h: the logic seed and Lara's place), the
// first that parts kept and shown over the demo, with how the demos before it went.
#include "democheck_ref.h"
struct DemoCheck
{
    int32 plays;
    int32 tick;
    int32 bad;          // the first tick apart, -1 none
    uint32 at[4];       // the seed and her place there
    int32 parted[12];   // each play's bad
    int32 last[12];     // and its last tick
};
static DemoCheck gDemoCheck;
#ifdef TRS_HOST
#define DEMO_CHECK_UNCACHED 0
#else
#define DEMO_CHECK_UNCACHED 0x20000000    // the slave writes it, the master draws it
#endif

static void demoCheckTick()
{
    volatile DemoCheck &c = *(volatile DemoCheck*)(uintptr_t(&gDemoCheck) | DEMO_CHECK_UNCACHED);
    const int32 t = gDemoAt - DEMO_HEADER - 1;
    if (t < 0)
    {
        c.plays = c.plays + 1;
        c.bad = -1;
    }
    c.tick = t;
    const int32 play = (c.plays - 1) % 12;
    const bool valley = gLevelID == LVL_TR1_3A;
    const int32 count = valley ? int32(X_COUNT(kDemoRefL)) : int32(X_COUNT(kDemoRefV));
    if (t >= 0 && t < count && c.bad < 0)
    {
        const vec3i &pos = players[0]->pos;
        const uint32 v[4] = { uint32(gRandSeedLogic), uint32(pos.x), uint32(pos.y), uint32(pos.z) };
        uint32 x = 0;
        for (int32 i = 0; i < 4; i++) {
            x = (x * 31) ^ v[i] ^ (v[i] >> 16);
        }
        if (uint16(x ^ (x >> 16)) != (valley ? kDemoRefL : kDemoRefV)[t])
        {
            c.bad = t;
            for (int32 i = 0; i < 4; i++) {
                c.at[i] = v[i];
            }
        }
    }
    c.parted[play] = c.bad;
    c.last[play] = t;
}

static char* demoCheckHex(char* p, uint32 v, int32 digits)
{
    while (digits--) {
        *p++ = "0123456789ABCDEF"[(v >> (digits * 4)) & 15];
    }
    *p++ = ' ';
    *p = 0;
    return p;
}

static char* demoCheckNumber(char* p, int32 v)
{
    if (v < 0) {
        *p++ = '-';
        v = 1;
    }
    for (int32 d = 1000; d; d /= 10) {
        *p++ = char('0' + v / d % 10);
    }
    *p++ = ' ';
    *p = 0;
    return p;
}

static void demoCheckDraw()
{
    const volatile DemoCheck &c = *(const volatile DemoCheck*)(uintptr_t(&gDemoCheck) | DEMO_CHECK_UNCACHED);
    char buf[64];
    strcpy(buf, c.bad < 0 ? "Same as original " : "WRONG from ");
    char* p = buf + strlen(buf);
    if (c.bad >= 0) {
        p = demoCheckNumber(p, c.bad);
    }
    p = demoCheckNumber(p, c.tick);
    if (gProgress.bonus) {
        strcpy(p, "bonus");
    }
    drawText(16, 50, buf, TEXT_ALIGN_LEFT);
    if (c.bad >= 0)
    {
        p = demoCheckHex(buf, c.at[0], 8);
        for (int32 i = 1; i < 4; i++) {
            p = demoCheckHex(p, c.at[i], 5);
        }
        drawText(16, 66, buf, TEXT_ALIGN_LEFT);
    }
    // the demos before it: the last tick each reached, and how it went
    for (int32 i = 0; i < c.plays - 1 && i < 6; i++)
    {
        p = demoCheckNumber(buf, c.last[i]);
        if (c.parted[i] < 0) {
            strcpy(p, "same");
        } else {
            strcpy(p, "WRONG from ");
            demoCheckNumber(p + strlen(p), c.parted[i]);
        }
        drawText(16, 86 + i * 14, buf, TEXT_ALIGN_LEFT);
    }
}
#endif

// A tick's input; false when the demo is over.
static bool demoTick()
{
    if (gNextLevel != LVL_MAX)
        return false;
#ifdef DEMO_CHECK
    demoCheckTick();
#endif
    int32 word = (gDemoAt < DEMO_WORDS) ? gDemoWords[gDemoAt] : -1;
    if (keys || word == -1)
    {
        gameDemoEnd();
        return false;
    }
    gDemoAt++;
    gDemoInput = demoInput(word);
    return true;
}

// A level Lara plays: not the title, nor a cutscene.
static bool isPlayLevel(LevelID id)
{
    return (id != LVL_TR1_TITLE) && (id < LVL_LOAD) && (id != LVL_TR1_CUT_1) && (id != LVL_TR1_CUT_2) &&
           (id != LVL_TR1_CUT_3) && (id != LVL_TR1_CUT_4);
}

// A play level whose statistics and "Save Game?" come before the cutscene
// after it: Natla's Mines, so that CUT3 runs on into Atlantis's video (the
// PlayStation's order, 80028090, and the PC's; retail Saturn's 060163d8 shows
// them after CUT3). Qualopec, Tihocan and Atlantis show theirs after the
// cutscene on every version.
static bool statsBeforeCutscene(LevelID id)
{
    return id == LVL_TR1_10A;
}

uint8 gFinished;    // the game has been finished: by a save read or in this sitting. Every save holds it (os.cpp)

void nextLevel(LevelID next)
{
    // a level's end: what she takes into the next level she plays (retail's
    // CreateStartInfo, past the cutscene between), which is reached now; her
    // position saved before is behind her (retail clears start[21]). Coming
    // into a level from the one before, or its cutscene, "Save Game?" first
    // (the Mines: before its cutscene).
    // the finished play level's statistics, shown on the way to the next
    // play level past any cutscene between (retail's level-complete
    // sequencer, 060163d8), or after the Pyramid before the ending; the
    // Mines' before its cutscene (statsBeforeCutscene)
    if (next > gLevelID && next != LVL_LOAD && isPlayLevel(gLevelID) && gLevelID != LVL_TR1_GYM)
    {
        gLevelStats.time = gSaveGame.time;
        gLevelStats.kills = gSaveGame.kills;
        gLevelStats.pickups = gSaveGame.pickups;
        gLevelStats.secrets = gSaveGame.secrets;
        gLevelStats.level = uint8(gLevelID);
        gStatsDue = true;
    }

    // the Pyramid finished: the bonus game from now, offered to save
    // (retail's stats screen sets the flag, then the save prompt), and the
    // title's New Game+
    if (gLevelID == LVL_TR1_10C && next > gLevelID && next < LVL_LOAD)
    {
        gProgress.bonus = 1;
        gFinished = 1;
        gProgress.position = 0;
        gSavePromptDue = true;
    }

    if (next > gLevelID && next <= LVL_TR1_10C)
    {
        if (isPlayLevel(gLevelID) && gLevelID != LVL_TR1_GYM && players[0])
        {
            startInfoCreate(isPlayLevel(next) ? next : LevelID(next + 1), players[0]->extraL);
            gProgress.position = 0;
        }
        bool fromPlay = isPlayLevel(gLevelID) && gLevelID != LVL_TR1_GYM;
        bool fromFilm = isCutsceneLevel() && !statsBeforeCutscene(LevelID(gLevelID - 1));    // its level's offered before it
        if ((isPlayLevel(next) && (fromPlay || fromFilm)) || statsBeforeCutscene(gLevelID)) {
            gSavePromptDue = true;
        }
    }

#if defined(__SATURN__) // the Saturn has every level, and the ending
    if (next > LVL_TR1_10C && next < LVL_LOAD)
    {
        osGameComplete();
        next = LVL_TR1_TITLE;
    }
#else
    if ((next == LVL_TR1_3A) && (inventory.state == INV_STATE_NONE)) // alpha version
    {
        inventory.open(players[0], INV_PAGE_END);
        return;
    }
#endif
    gNextLevel = next;
}

// A level started afresh from what she reached it with (the passport's
// Restart Level, Start Game, or a level from its Load Game list). In the bonus
// game with every gun, the Caves too: the PlayStation gives them to every level
// as the Pyramid is finished (its statistics, 80028228), retail Saturn only to
// one reached from the level before, which the Caves never are.
void startInfoModify(LevelID id);   // inventory.h (not in common.h: the packer reads that, and would pack every level again)

void gameStartLevel(LevelID id)
{
    if (gProgress.bonus && isPlayLevel(id)) {
        startInfoModify(id);
    }
    gSavePromptDue = false;
    gStatsDue = false;
    gNextLevel = id;
}

// The progress alone, at a level's end: the levels reached, no position.
bool gameSaveProgress()
{
    gProgress.position = 0;
    gSaveGame.dataSize = 0;
    return osSaveGame();
}

#ifndef NO_LEVEL_STARTS
// A level started as the playtest bot reached it in its 100% run (DATA/STARTS.DAT, tools/levelstarts.py): what it
// carried in and the game's seeds then; the Graphics choices stay the player's. For trying any level from the
// title while the game is made: NO_LEVEL_STARTS=1 builds leave it out. False if the file hasn't the level.
static uint32 startWord(const uint8* p)
{
    return (uint32(p[0]) << 24) | (uint32(p[1]) << 16) | (uint32(p[2]) << 8) | p[3];
}

bool levelStartTake(LevelID id)
{
    int32 size;
    const uint8* file = (const uint8*)osLoadStarts(size);
    if (!file || size < 12 || memcmp(file, "TRST", 4) || startWord(file + 4) != sizeof(Progress))
        return false;
    const uint32 count = startWord(file + 8);
    const uint8* e = file + 12;
    for (uint32 i = 0; i < count && e + 12 + sizeof(Progress) <= file + size; i++, e += 12 + sizeof(Progress))
    {
        if (startWord(e) != uint32(id))
            continue;
        const uint8 ps1Colours = gProgress.ps1Colours, shadows = gProgress.shadows;
        memcpy(&gProgress, e + 12, sizeof(Progress));
        gProgress.position = 0;
        gProgress.ps1Colours = ps1Colours;
        gProgress.shadows = shadows;
        gRandSeedLogic = int32(startWord(e + 4));
        gRandSeedDraw = int32(startWord(e + 8));
        return true;
    }
    return false;
}
#endif

// The Graphics choices saved with the progress (gProgress) taken, but for those the player has changed since
// power-on: a saved game's, loaded at its position or at a level's start from the passport's list.
void progressGraphics()
{
    if (!(gGraphicsChanged & GRAPHICS_LIGHTING))
        gPs1ColoursWanted = gProgress.ps1Colours & 1;
    if (!(gGraphicsChanged & GRAPHICS_ANTI_CRUNCH))
        gAntiCrunchWanted = (gProgress.ps1Colours >> 1) & 1;
    gAntiCrunchWanted &= gPs1ColoursWanted;     // Off at Original, whichever choice the load kept
#ifdef HUE_ROWS
    if (!(gGraphicsChanged & GRAPHICS_HUE))
        gHueWanted = (gProgress.ps1Colours >> 2) & 1;
    gHueWanted &= gPs1ColoursWanted & ~gAntiCrunchWanted;
#endif
    if (!(gGraphicsChanged & GRAPHICS_SHADOWS))
        gShadowsOriginal = gProgress.shadows & 1;
    if (!(gGraphicsChanged & GRAPHICS_RESOLUTION))
        gResolutionTall = gProgress.shadows >> 1 & 1;
    renderShadows();
}

// The saved game's progress and level, for the passport's list; the game
// played stays as it is (the file is read whole over the save buffer, whose
// item data is only ever a save's or a load's).
bool readSaveProgress(Progress &progress, uint8 &level)
{
    SaveGame game = gSaveGame;
    Progress keep = gProgress;
    bool ok = osReadSave();
    progress = gProgress;
    level = gSaveGame.level;
    gSaveGame = game;
    gProgress = keep;
    return ok;
}

bool gameSave()
{
    gProgress.position = 1;
    gSaveGame.level = gLevelID;
    gSaveGame.track = gCurTrack;

    memset(gSaveGame.invSlots, 0, sizeof(gSaveGame.invSlots));
    memcpy(gSaveGame.invSlots, inventory.counts, sizeof(inventory.counts));

    uint8* ptr = gSaveData;
    ItemObj* item = items;
    for (int32 i = 0; i < gLevelItemsCount; i++, item++)
    {
        ptr = item->save(ptr);
    }
    for (int32 i = 0; i < level.camerasCount; i++, ptr += 2) {
        *(uint16*)ptr = level.cameras[i].flags;
    }
    gSaveGame.dataSize = ptr - gSaveData;

    return osSaveGame();
}

bool gameLoad()
{
    if (!osLoadGame())
        return false;

    SaveGame tmp = gSaveGame;
    gLevelID = (LevelID)gSaveGame.level;
    startLevel(gLevelID);
    gSaveGame = tmp;

    // the level loads unflipped
    if (gSaveGame.flipped)
    {
        gSaveGame.flipped = 0;
        flipMap();
    }

    inventory.setSlots(gSaveGame.invSlots);
    inventory.replaceGuns();

    ItemObj::sFirstActive = NULL;
    ItemObj::sFirstFree = items + gLevelItemsCount;
    ItemObj::sFreeCount = MAX_ITEMS - gLevelItemsCount;
    gEffectsCount = 0;

    uint8* ptr = gSaveData;
    ItemObj* item = items;
    for (int32 i = 0; i < gLevelItemsCount; i++, item++)
    {
        ptr = item->load(ptr);

        // the saved flags say it was on the active list; the list is empty
        // now, and activate() skips an item whose flag says it's on it
        if (item->flags & ITEM_FLAG_ACTIVE) {
            item->flags &= ~ITEM_FLAG_ACTIVE;
            item->activate();
        }
    }

    // the floor under each, now all are in place, as init() takes it: a
    // creature's next step follows it (with its start's, one stepped down
    // or up and "climbed" into a wall, off the path boxes)
    for (item = items; item < items + gLevelItemsCount; item++) {
        item->roomFloor = item->room->getSector(item->pos.x, item->pos.z)->getFloor(item->pos.x, item->pos.y, item->pos.z);
    }

    // the cameras that look once and have
    for (int32 i = 0; i < level.camerasCount; i++, ptr += 2) {
        level.cameras[i].flags |= *(uint16*)ptr;
    }

    return true;
}

#if defined(START_LEVEL) || defined(TRS_HOST) || defined(TICK_REPLAY)
bool gTestNewGame;
#endif

#if defined(TICK_REPLAY) || defined(TRS_HOST)
// A tick replay's check (make REPLAY, host/host.cpp REPLAY): the game after a
// tick, Lara and a sum over the active items (but the effects that only look),
// alike on the host and the Saturn while the two run alike
// (tools/replaycheck.py sets them side by side).
struct ReplayRec
{
    uint32 tick;
    uint16 level, room;
    int32 x, y, z;
    uint16 yaw, anim, frame;
    int16 health;
    uint32 seed, items;
};

void replayRecord(ReplayRec &r, uint32 tick)
{
    memset(&r, 0, sizeof(r));
    r.tick = tick;
    r.level = uint16(gLevelID);
    if (const ItemObj* lara = players[0])
    {
        r.room = uint16(lara->room - rooms);
        r.x = lara->pos.x;
        r.y = lara->pos.y;
        r.z = lara->pos.z;
        r.yaw = uint16(lara->angle.y);
        r.anim = lara->animIndex;
        r.frame = lara->frameIndex;
        r.health = lara->health;
    }
    // (the effects too, and the draw numbers they take: the 100th effect
    // decides whether the next is made, so they must run as the host's)
    uint32 sum = uint32(gRandSeedDraw);
    for (const ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive)
    {
        sum = sum * 31 + uint32(item->pos.x) + uint32(item->pos.y) * 7 + uint32(item->pos.z) * 13 +
              uint32(item->animIndex) * 17 + item->frameIndex + uint32(item->health) * 19;
    }
    r.items = sum;
    r.seed = uint32(gRandSeedLogic);
}

// A replay that starts at a level of a chained run (tools/perfsoak.py): what
// the run had as that level loaded, from the host's CARRY=1 (host/host.cpp):
// the progress, Lara's start in it, and both random seeds; the run's tick
// after the load's own and, for the Saturn's window, its pair and the tick
// that pair starts at. The Saturn's driver writes it at replayCarryPoint
// (saturn/main.cpp).
struct ReplayCarry
{
    uint32 on;              // +0
    uint32 level;           // +4
    uint32 tick;            // +8
    uint32 at, first;       // +12
    int32 seedLogic;        // +20
    int32 seedDraw;         // +24
    Progress progress;      // +28
};
ReplayCarry gReplayCarry asm("_gReplayCarry");
#ifdef TRS_HOST
ReplayCarry gReplayCarryTaken;      // a level's as it loaded in this run
#endif
void gameUpdate(int32 frames, bool items);
#endif

void gameInit()
{
    drawInit();

    gSaveGame.dataSize = 0;

    inventory.init();

#if defined(START_LEVEL) || defined(TRS_HOST) || defined(TICK_REPLAY)
    // a level started straight from boot (make START_LEVEL) is a test's:
    // every gun, or as a new game starts it (gTestNewGame)
    if (gLevelID != LVL_TR1_TITLE)
    {
#if defined(TICK_REPLAY) || defined(TRS_HOST)
        if (gReplayCarry.on)
        {
            gProgress = gReplayCarry.progress;
            gRandSeedLogic = gReplayCarry.seedLogic;
            gRandSeedDraw = gReplayCarry.seedDraw;
        }
        else
#endif
        if (gTestNewGame) {
            startInfoNewGame();
        } else {
            startInfoTestingKit(gLevelID);
        }
    }
#endif

    startLevel(gLevelID);

#if defined(TICK_REPLAY) || defined(TRS_HOST)
    if (gReplayCarry.on)
    {
        // the load's own tick, as gameUpdate's level change runs it
        gLevelStarts++;
        uint32 held = keys;
        keys = 0;
        gameUpdate(1, true);
        keys = held;
    }
#endif
}

void gameFree()
{
    drawLevelFree();
    drawFree();
}

void resetLara(int32 index, int32 roomIndex, const vec3i &pos, int32 angleY)
{
    Lara* lara = players[index];

    lara->room->remove(lara);

    lara->pos = pos;
    lara->angle.y = angleY;
    lara->health = LARA_MAX_HEALTH;

    lara->extraL->camera.target.pos = lara->pos;
    lara->extraL->camera.target.room = lara->room;
    lara->extraL->camera.view = lara->extraL->camera.target;

    rooms[roomIndex].add(lara);
}

void gameLoadLevel(const void* data)
{
    drawLevelFree();

    memset(&gSaveGame, 0, sizeof(gSaveGame));
    memset(enemiesExtra, 0, ENEMIES_EXTRA_BYTES);
    // every item slot as at power-on: a field an item's constructor doesn't set (Lara's turn speed, a creature's
    // mood, ...) would keep what the last level's item in that slot left, and the attract demos played out
    // differently each time round
    memset((void*)items, 0, sizeof(items));

    ItemObj::sFirstActive = NULL;
    ItemObj::sFirstFree = NULL;

    gCurTrack = -1;

    readLevel((uint8*)data);
    pickupsClear();

    // from the low work RAM the level leaves: the creatures' and Lara's path
    // searches (hers follows water currents), a cell a box each, then all the
    // rest for the rooms' changeable sectors
    Nav::Cell* cells = (Nav::Cell*)osLowAlloc((MAX_ENEMIES + MAX_PLAYERS) * level.boxesCount * sizeof(Nav::Cell));
    for (int32 i = 0; i < MAX_ENEMIES; i++) {
        enemiesExtra[i].nav.cells = cells + i * level.boxesCount;
    }
    gLaraNavCells = cells + MAX_ENEMIES * level.boxesCount;
    void renderLevelLow();      // saturn/render.cpp: the renderer's own, the items' eased light
    renderLevelLow();
#ifdef PAL_BLEND
    void tweenLevel();         // saturn/tween.h
    tweenLevel();
#endif
    dynSectorsCount = 0;
    dynSectorsMax = int32(osLowLeft() / sizeof(Sector));
    dynSectors = (Sector*)osLowAlloc(dynSectorsMax * sizeof(Sector));

    setEffect(FX_NONE, NULL);
    soundLoopsStop();
    soundSlotsClear();

    // a level she plays starts from what she reached it with (her
    // constructor takes her guns from it, the ring is filled from it below)
    bool play = isPlayLevel(gLevelID);

    // prepare rooms
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        rooms[i].reset();
    }

    // prepare items free list
    items[MAX_ITEMS - 1].nextItem = NULL;
    for (int32 i = MAX_ITEMS - 2; i >= level.itemsCount; i--)
    {
        items[i].nextItem = items + i + 1;
    }
        ItemObj::sFirstFree = items + level.itemsCount;
    ItemObj::sFreeCount = MAX_ITEMS - level.itemsCount;
    gEffectsCount = 0;
    gLevelItemsCount = level.itemsCount;

    for (int32 i = 0; i < MAX_PLAYERS; i++)
    {
        players[i] = NULL;
    }

    if (gLevelID == LVL_TR1_TITLE) {
        // init dummy Lara for updateInput()
        items->extraL = playersExtra;
        items->extraL->camera.mode = CAMERA_MODE_FOLLOW;
        inventory.open(items, INV_PAGE_PRESS_START);
    } else {
        inventory.page = INV_PAGE_MAIN;

        // init items
        for (int32 i = 0; i < level.itemsCount; i++)
        {
            const ItemObjInfo* info = level.itemsInfo + i;
            ItemObj* item = items + i;

            item->type = info->type;
            item->intensity = uint8(info->intensity);

            item->pos.x = info->pos.x + (rooms[info->roomIndex].info->x << 8);
            item->pos.y = info->pos.y;
            item->pos.z = info->pos.z + (rooms[info->roomIndex].info->z << 8);

            item->angle.y = ((info->flags >> 14) - 2) * ANGLE_90;
            item->flags = info->flags;

            if (item->type == ITEM_LARA) {
                players[0] = (Lara*)item;
            }

            item->init(rooms + info->roomIndex);
        }

        if (play) {
            inventory.startLevel();
        }

        if (isCutsceneLevel())
        {
            gCinematicCamera.initCinematic();
        }


    // gym
        //resetLara(0, 7, _vec3i(39038, -1280, 51712), ANGLE_90); // start
        //resetLara(0, 8, _vec3i(55994, 0, 52603), ANGLE_90); // piano
        //resetLara(0, 9, _vec3i(47672, 256, 40875), ANGLE_90); // hall
        //resetLara(0, 13, _vec3i(38953, 3328, 63961), ANGLE_90 + ANGLE_45); // pool
    // level 1
        //resetLara(0, 0, _vec3i(74588, 3072, 19673), ANGLE_0); // first darts
        //resetLara(0, 9, _vec3i(49669, 7680, 57891), ANGLE_0); // first door
        //resetLara(0, 10, _vec3i(43063, 7168, 61198), ANGLE_0); // transp
        //resetLara(0, 14, _vec3i(20215, 6656, 52942), ANGLE_90 + ANGLE_45); // bridge
        //resetLara(0, 25, _vec3i(8789, 5632, 80173), 0); // portal
        //resetLara(0, 17, _vec3i(16475, 6656, 59845), ANGLE_90); // bear
        //resetLara(0, 26, _vec3i(24475, 6912, 83505), ANGLE_90); // switch timer 1
        //resetLara(0, 35, _vec3i(35149, 2048, 74189), ANGLE_90); // switch timer 2
    // level 2
        //resetLara(0, 15, _vec3i(66179, 0, 25920), -ANGLE_90 - ANGLE_45); // sprites
        //resetLara(0, 19, _vec3i(61018, 1024, 31214), ANGLE_180); // block
        //resetLara(0, 14, _vec3i(64026, 512, 20806), ANGLE_0); // key and puzzle
        //resetLara(0, 5, _vec3i(55644, 0, 29155), -ANGLE_90); // keyhole
        //resetLara(0, 71, _vec3i(12705, -768, 30195), -ANGLE_90); // puzzle
        //resetLara(0, 63, _vec3i(31055, -2048, 33406), ANGLE_0); // right room
        //resetLara(0, 44, _vec3i(27868, -1024, 29191), -ANGLE_90); // swing blades
    // level 3a
        //resetLara(0, 44, _vec3i(73798, 2304, 9819), ANGLE_90); // uw gears
        //resetLara(0, 51, _vec3i(41015, 3584, 34494), ANGLE_180); // valley
    }

    drawLevelInit();
}

void startLevel(LevelID id)
{
    gLevelTrack = -1;

    sndStop();
    sndFreeSamples();

    const void* data = osLoadLevel(id);
    gameLoadLevel(data);

    if (id == LVL_TR1_TITLE)
    {
        if (gDemo)
        {
            gProgress.starts[gDemoLevel] = gDemoKept;
            gDemo = false;
        }
    }
    else
    {
        gLastLevel = id;
        if (gDemo) {
            demoBegin();
        }
    }

    sndInitSamples();
    if (inventory.page != INV_PAGE_BACKUP) {    // the title's backup pages are silent, as retail's: its track starts with Press START
        sndPlayTrack(getAmbientTrack());
    }
    if (isCutsceneLevel()) {
        sndWaitTrack();     // its pictures keep time with the track (retail's StartSyncedAudio, 0603c794)
    }
}

static bool isEffect(const ItemObj* item)
{
    return isEffectType(item->type);
}

// Retail's ControlPhase: every item's control, then every effect's, newest
// first, so an effect an item makes this tick (a creature's gun flash) runs
// this tick too
void updateItems()
{
    for (int32 pass = 0; pass < 2; pass++)
    {
        ItemObj* item = ItemObj::sFirstActive;
        while (item)
        {
            ItemObj* next = item->nextActive;
#ifdef HOLD_ITEMS   // testing: every item but the effects stays where the level or the save has it
            if (pass == 0)
            {
                item = next;
                continue;
            }
#endif
            if (isEffect(item) == (pass == 1)) {
                item->update();
            }
            item = next;
        }
    }

    if (isCutsceneLevel())
    {
        gCinematicCamera.updateCinematic();
    }
    else
    {
        for (int32 i = 0; i < MAX_PLAYERS; i++)
        {
            if (players[i]) {
                players[i]->update();
            }
        }
    }
}

// Play, as against the inventory, the title, a cutscene or a level ending:
// what the items' update runs in.
bool gameInPlay()
{
    return inventory.page != INV_PAGE_TITLE && inventory.state == INV_STATE_NONE && gNextLevel == LVL_MAX &&
           !isCutsceneLevel() && players[0];
}

// The items' and the level's update for frames ticks: gameUpdate's in play,
// and on the Saturn the slave's for the next frame (saturn/main.cpp).
// The level's sound sources, every tick: those of the rooms as they are,
// unflipped (0x80) or flipped (0x40) (retail's SoundEffects, 06014fbc).
void soundSources()
{
    uint16 mask = gSaveGame.flipped ? 0x40 : 0x80;
    for (int32 i = 0; i < level.soundSourcesCount; i++)
    {
        const SoundSource &s = level.soundSources[i];
        if (s.flags & mask) {
            soundPlay(s.id, &s.pos);
        }
    }
}

#ifdef HW_LOOK
uint32_t debugLookTick(uint32_t pressed);     // saturn/debug.cpp: a tick's keys, a test disc looking by itself
#endif
#ifdef PAL_BLEND
#include "tween.h"
#endif
void gameUpdateItems(int32 frames)
{
#ifdef PAL_BLEND
    tweenBegin();
#endif
    for (int32 i = 0; i < frames; i++)
    {
        if (gDemo && !demoTick())
            break;
#ifdef PAL_BLEND
        if (i == frames - 1) {
            tweenNote();
        }
#endif
#ifdef HW_LOOK
        keys = debugLookTick(keys);
#endif
        updateItems();
        updateEffect();
        soundSources();
    }
    gSaveGame.time += frames;   // the level's time taken (retail's ControlPhase counts each tick)
    updateLevel(frames);
    soundLoopsEnd();
    soundSlotsUpdate();
#ifdef PAL_BLEND
    tweenView();
#endif
}

// What the menus read the pad through: Lara, or with none (a cutscene's end)
// a stand-in holding only her input.
ItemObj* menuLara()
{
    if (players[0])
        return players[0];
    static uint32 standIn[(sizeof(ItemObj) + 3) / 4];
    ItemObj* item = (ItemObj*)standIn;
    item->extraL = playersExtra;
    return item;
}

// The game's update for frames ticks; without the items' if they are updated
// already (items false).
void gameUpdate(int32 frames, bool items = true)
{
    PROFILE(CNT_UPDATE);

    // A+B+C+START: back to the title (retail's soft reset, its vblank handler 0603938c)
    const uint32 reset = IK_A | IK_B | IK_C | IK_SELECT;     // the pad's START is IK_SELECT (saturn/main.cpp)
    if ((keys & reset) == reset && gLevelID != LVL_TR1_TITLE && gNextLevel == LVL_MAX)
    {
        if (inventory.state != INV_STATE_NONE)
        {
            closeBackground();
            inventory.state = INV_STATE_NONE;
        }
        gameStartLevel(LVL_TR1_TITLE);
    }


    if (frames > MAX_UPDATE_FRAMES) {
        frames = MAX_UPDATE_FRAMES;
    }
    gDemoTicks += frames;

    // the title's music loops, from Press START on (none on the backup
    // pages, as retail's); a level has none of its own, only what its
    // triggers play, once (retail plays no level-start track)
    if (gLevelID == LVL_TR1_TITLE && inventory.page != INV_PAGE_BACKUP && !sndTrackIsPlaying()) {
        gCurTrack = -1;
        sndPlayTrack(getAmbientTrack());
    }

    if (inventory.state != INV_STATE_NONE)
    {
        soundLoopsEnd();    // nothing plays them here: the loops stop, as in retail's inventory
        Lara* lara = (Lara*)inventory.lara;
        ASSERT(lara);
        lara->updateInput();
        inventory.update(frames);

        // closed onto the game, the CD plays on (retail's ControlPhase)
        if (inventory.state == INV_STATE_NONE && gNextLevel == LVL_MAX) {
            sndResume();
        }


        if ((inventory.page != INV_PAGE_TITLE) && (inventory.state == INV_STATE_NONE))
        {
            if (lara->useItem(inventory.useSlot)) {
                inventory.useSlot = SLOT_MAX;
            } else {
                lara->collideAfterRing();
            }
        }
    }

    if ((inventory.page != INV_PAGE_TITLE) && (inventory.state == INV_STATE_NONE) && (gNextLevel == LVL_MAX) && items) {
        gameUpdateItems(frames);
    }

    if ((gNextLevel != LVL_MAX) && (inventory.state == INV_STATE_NONE) && gStatsDue &&
        (isPlayLevel(gNextLevel) || gNextLevel == LVL_TR1_TITLE || statsBeforeCutscene(gLevelID)))
    {
        gStatsDue = false;
        osFadeOut();    // retail's stats screen fades to black first (06016558)
        inventory.openStats(menuLara(), gLevelStats);
        return;
    }

    if ((gNextLevel != LVL_MAX) && (inventory.state == INV_STATE_NONE) && gSavePromptDue)
    {
        gSavePromptDue = false;
        if (osBackupOn())
        {
            inventory.openSave(menuLara(), NULL, true);
            return;
        }
    }

    if ((gNextLevel != LVL_MAX) && (inventory.state == INV_STATE_NONE))
    {
        gLevelID = gNextLevel;
        gNextLevel = LVL_MAX;
#ifdef TRS_HOST
        gReplayCarryTaken = { 1, uint32(gLevelID), 0, 0, 0, gRandSeedLogic, gRandSeedDraw, gProgress };
#endif
        if (gLevelID == LVL_LOAD) {
            gameLoad();
        } else {
            startLevel(gLevelID);
        }
        gLevelStarts++;

        // The new level's first tick reads the pad after the load, as retail's
        // ControlPhase does: the press that shut the last menu is not held
        // into it (a player has let go by then; ours would still see it, the
        // load done in the same tick, and Lara hopped at the start).
        uint32 held = keys;
        keys = 0;
        gameUpdate(1);
        keys = held;
    }
}

void gameRender()
{
    {
        PROFILE(CNT_RENDER);

        setViewport(RectMinMax(0, 0, FRAME_WIDTH, FRAME_HEIGHT));

        if (inventory.state == INV_STATE_NONE)
        {
            clear();

            for (int32 i = 0; i < MAX_PLAYERS; i++)
            {
                // TODO set viewports for coop
            #ifndef PROFILE_SOUNDTIME
                if (isCutsceneLevel()) {
                    drawCinematicRooms();
                } else {
                #ifdef DEPTH_STUDY
                    // tools/depthsee.py's views (saturn/render.cpp gStudyView), read as the tool wrote them
                    extern int32 gStudyView[7];
                    const volatile int32* study = (const volatile int32*)(uintptr_t(gStudyView) | 0x20000000);
                    Camera &camera = players[i]->extraL->camera;
                    Room* const seen = camera.view.room;
                    if (study[0])
                    {
                        camera.view.room = rooms + study[1];
                        cameraView(_vec3i(study[2], study[3], study[4]), study[5], study[6]);
                    }
                    drawRooms(&camera);
                    camera.view.room = seen;
                #else
                    drawRooms(&players[i]->extraL->camera);
                #endif
                }
            #endif

                if (players[i])
                {
                    drawHUD(players[i]);
                }

                // retail's StartDemo: "DEMO PLAY" top left, and "Press START
                // button" 16 from the bottom flashing every 20 vblanks
                if (gDemo)
                {
                    drawText(16, 26, STR[STR_DEMO_PLAY], TEXT_ALIGN_LEFT);
#ifdef DEMO_CHECK
                    demoCheckDraw();
#endif
                    if (!((gDemoTicks / 10) & 1)) {
                        drawText(0, LAYOUT_HEIGHT - 16, STR[STR_PRESS_START], TEXT_ALIGN_CENTER);
                    }
                }
            }
        } else {
            inventory.draw();
        }

        //if (inventory.state == INV_STATE_NONE)
        {
            drawFPS();
        }

        flush();
    }

#ifdef PROFILING
    drawProfiling();
    #ifndef PROFILE_SOUNDTIME
        PROFILE_CLEAR();
    #endif
#endif
}

#endif
