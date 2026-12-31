// The game's logic alone, headless: a level loaded from its Saturn pack, run
// tick by tick with the pad given, no picture and no sound. Built as the
// Saturn build is (host/build.sh: __SATURN__ structures, big-endian 32-bit),
// so the packs load unchanged; what the logic asks of the Saturn's hardware
// is stubbed here.
//
//   logic DATA_DIR LEVEL TICKS [KEYS@FIRST-LAST ...] [ACTION@TICK ...]
//         [--items] [--items-end] [--list-end]
//
// REPLAY=FILE in the environment takes the level and the pad from a tick
// replay (tools/replay.py), TICKS 0 its length; REC=1 prints the game after
// every tick as a replay build keeps it (tools/replaycheck.py). BOT=ROUTE
// plays a route (host/bot.h) and writes its run as a replay to BOT_OUT.
//
// KEYS: UP, DOWN, LEFT, RIGHT, A, B, C, X, Y, Z, L, R, START joined by '+',
// held from tick FIRST to LAST. ACTION: hit:ITEM:DAMAGE, flag:ITEM:HEX or
// wake:ITEM (actsAt). Lara's state is printed every 30 ticks (EVERY in the
// environment); --items prints every item slot before the first tick,
// --items-end after the last, --list-end the items in rooms after the last.

#include "game.h"

#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/mman.h>
#include <signal.h>
#include <unistd.h>
#include <execinfo.h>

// TINFO=ITEM: that creature's view of Lara each tick, as its state code sees it
void hostTargetInfo(const ItemObj* enemy)
{
    static int32 watched = getenv("TINFO") ? atoi(getenv("TINFO")) : -1;
    if (enemy - items != watched)
        return;
    printf("     tinfo %d: dist %d angle %d front %d behind %d bite %d zone %d/%d box %d/%d mood %d state %d goal %d next %d hit %08x\n",
           watched, tinfo.dist, tinfo.angle, tinfo.front, tinfo.behind, tinfo.canAttack, tinfo.zoneIndex, tinfo.zoneIndexTarget,
           tinfo.boxIndex, tinfo.boxIndexTarget, ((const Enemy*)enemy)->mood, enemy->state, enemy->goalState, enemy->nextState,
           enemy->hitMask);
    const Nav &nav = enemy->extraE->nav;
    printf("     nav %d: waypoint %d %d %d target %d %d %d end %d next %d head %d tail %d weight %d maxturn %d seed %08x\n",
           watched, tinfo.waypoint.x, tinfo.waypoint.y, tinfo.waypoint.z, nav.pos.x, nav.pos.y, nav.pos.z,
           int16(nav.endBox), int16(nav.nextBox), int16(nav.headBox), int16(nav.tailBox), nav.weight,
           enemy->extraE->maxTurn, gRandSeedLogic);
    static bool cells = getenv("TCELLS") != NULL;   // TCELLS=1: its path search's table too, each box's exit, weight and next
    if (cells)
    {
        printf("     cells %d:", watched);
        for (int32 i = 0; i < level.boxesCount; i++) {
            printf(" %04x%04x%04x", nav.cells[i].end & 0xFFFF, nav.cells[i].weight & 0xFFFF, nav.cells[i].next & 0xFFFF);
        }
        printf("\n");
    }
}

// RNG=1: each logic random number, its caller (addr2line -e build/host/logic)
// and the seed it leaves
void hostRandLogic(void* caller)
{
    static bool on = getenv("RNG") != NULL;
    if (on) {
        printf("     rng %p from seed %08x (enemy at %d %d %d)\n", caller, gRandSeedLogic, tinfo.pos.x, tinfo.pos.y, tinfo.pos.z);
    }
}

// NOBUBBLES=1: Lara makes no bubbles. Their count is retail's draw random
// numbers, which its drawing takes too, so retail's effects fill to their 100
// at other ticks than ours; with none on either side (tools/retailrun.py
// --no-bubbles) they fill alike
bool hostNoBubbles()
{
    static bool on = getenv("NOBUBBLES") != NULL;
    return on;
}

// NOBUBBLES=1 too: the earthquake tests its stomp on a logic random number,
// not a draw one (retail's DrawLightning and gun flashes take those), as
// tools/retailrun.py --no-bubbles patches retail's
bool hostQuakeLogic()
{
    return hostNoBubbles();
}

// WATCHDOG=SECONDS: a run still going then prints where it is (addresses for
// addr2line -e build/host/logic) and stops
static void watchdog(int)
{
    void* frames[32];
    int32 count = backtrace(frames, 32);
    fprintf(stderr, "watchdog: still running, stack:");
    for (int32 i = 0; i < count; i++) {
        fprintf(stderr, " %p", frames[i]);
    }
    fprintf(stderr, "\n");
    _exit(3);
}

// a crash: where (addresses for addr2line -e build/host/logic), then out
static void crashed(int sig)
{
    void* frames[32];
    int32 count = backtrace(frames, 32);
    fprintf(stderr, "logic: signal %d, stack:", sig);
    for (int32 i = 0; i < count; i++) {
        fprintf(stderr, " %p", frames[i]);
    }
    fprintf(stderr, "\n");
    _exit(4);
}

int32 fps;
CpuState gHostCpuState;
extern "C" { int32 gFocalScale = 1 << 14, gFocalScaleY = 1 << 14; int32_t gFrameHeight = 224; }
bool gPal;
bool gListPending;
int32 gLookSlopes = 2;      // openlara/camera.h: LOOK_SLOPES

// what newlib gives the Saturn build (host_platform.h)
char* itoa(int value, char* str, int base)
{
    sprintf(str, base == 16 ? "%x" : "%d", value);
    return str;
}

// Low work RAM where the Saturn has it: the level's pack loads at its bottom
// (saturn/os.cpp LEVEL_ADDR), the creatures' path searches sit at its top
// (enemy.h enemiesExtra), so the game's addresses are the Saturn's.
#define LOW_RAM     0x00200000
#define LEVEL_ADDR  ((uint8*)LOW_RAM)
#define LEVEL_MAX   (LOW_LEVEL_TOP - uint32(LOW_RAM))

static uint8* gLowFree;     // as saturn/os.cpp's: what the level leaves of low work RAM

void* osLowAlloc(uint32 bytes)
{
    bytes = (bytes + 15) & ~15;
    if (bytes > osLowLeft()) {
        fprintf(stderr, "low work RAM: %u bytes more than the level leaves\n", bytes);
        exit(1);
    }
    uint8* p = gLowFree;
    gLowFree += bytes;
    return p;
}

uint32 osLowLeft()
{
    return LOW_LEVEL_TOP - uint32(gLowFree);
}

static const char* gDataDir = ".";

static void lowRamMap()
{
    void* p = mmap((void*)LOW_RAM, 0x100000, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    if (p != (void*)LOW_RAM) {
        fprintf(stderr, "can't map low work RAM at %08x\n", LOW_RAM);
        exit(1);
    }
    if (const char* fill = getenv("POISON")) {      // POISON=N: not zeros but that byte, as a console's at power-on may be
        memset(p, atoi(fill), 0x100000);
    }
}

const void* osLoadLevel(LevelID id)
{
    char path[512];
    snprintf(path, sizeof(path), "%s/%s.PKD", gDataDir, (const char*)gLevelInfo[id].data);
    FILE* f = fopen(path, "rb");
    if (!f) {
        fprintf(stderr, "can't open %s\n", path);
        exit(1);
    }
    size_t n = fread(LEVEL_ADDR, 1, LEVEL_MAX, f);
    fclose(f);
    gLowFree = LEVEL_ADDR + ((n + 15) & ~15);
    if (n == LEVEL_MAX) {
        fprintf(stderr, "%s is bigger than low work RAM leaves\n", path);
        exit(1);
    }
    return LEVEL_ADDR;
}

const void* osLoadScreen(LevelID id) { return NULL; }
const void* osPressStart() { return NULL; }

// DEMO_DIR (default the disc's files) holds DEMODATA's
const int32* osLoadDemo(LevelID id)
{
    static uint32 words[9000];
    char path[512];
    const char* dir = getenv("DEMO_DIR") ? getenv("DEMO_DIR") : "external_resources/disc/files/DEMODATA";
    snprintf(path, sizeof(path), "%s/%s.DEM", dir, (const char*)gLevelInfo[id].data);
    FILE* f = fopen(path, "rb");
    if (!f)
        return NULL;
    size_t n = fread(words, 4, X_COUNT(words), f);
    fclose(f);
    for (size_t i = 0; i < n; i++) {
        words[i] = swap32(words[i]);
    }
    return n >= 8 ? (const int32*)words : NULL;
}
#ifndef NO_LEVEL_STARTS
// STARTS (default build/data's) holds DATA/STARTS.DAT
const void* osLoadStarts(int32 &size)
{
    static uint8 bytes[24 * 1024];
    const char* path = getenv("STARTS") ? getenv("STARTS") : "build/data/STARTS.DAT";
    FILE* f = fopen(path, "rb");
    size = f ? int32(fread(bytes, 1, sizeof(bytes), f)) : 0;
    if (f) {
        fclose(f);
    }
    return size > 0 ? bytes : NULL;
}
#endif
int32 osGetSystemTimeMS() { return 0; }     // as the Saturn's (saturn/os.cpp)
void osGameComplete() {}
void osDrawDebug() {}
void osJoyVibrate(int32 index, int32 L, int32 R) {}
void osSetPalette(const uint16* palette) {}

// settings and the saved game: none in backup RAM, as a fresh Saturn, till a
// game is saved; then the passport opens on its Load Game page, as retail's
// (nothing loads it)
static bool gHostSaved;
void osSetGamma(int32) {}
bool osPs1Colours() { return false; }
bool osAntiCrunch() { return false; }
void osDimTitle(bool) {}
void osFadeOut() {}
bool osCheckSave() { return gHostSaved; }
static bool hostSaveWrite();     // host/savetest.h
static bool hostSaveRead();
bool osSaveGame() { gHostSaved = true; return hostSaveWrite(); }
bool osLoadGame() { return hostSaveRead(); }
bool osReadSave() { return hostSaveRead(); }
void osMarkFinished() {}
BackupState osBackupState(int32, uint32*) { return BACKUP_READY; }
void osBackupUse(int32) {}
bool osBackupOn() { return true; }

// sound: none; SOUNDS=1 prints what the game plays and stops, by tick
static int32 gHostTick;

// A check of the game's own (ASSERT) that failed: told the first time each does and every thousandth after.
void hostAssert(const char* file, int line, const char* what)
{
    static struct { const char* file; int32 line, count; } seen[128];
    int32 i = 0;
    while (seen[i].line && (seen[i].line != line || seen[i].file != file)) {
        i++;
    }
    seen[i].file = file;
    seen[i].line = line;
    if (seen[i].count++ % 1000 == 0) {
        printf("ASSERT tick %d %s:%d %s (%d so far)\n", gHostTick, file, line, what, seen[i].count);
    }
}

// CALLS=1: every sound the game asks for, heard or not, as tools/retailrun.py --sounds has retail's
void hostSoundCall(int32 id, const vec3i* pos, int32 where, void* caller)
{
    static const bool on = getenv("CALLS");
    const uint8* at = (const uint8*)pos;
    if (at >= (const uint8*)level.soundSources && at < (const uint8*)(level.soundSources + level.soundSourcesCount))
        return;     // the sound sources', every tick: retail's data lost their places
    if (on) {
        printf("call %d %d %d %d %d %d %d %p\n", gHostTick, id, where, pos != NULL, pos ? pos->x : 0, pos ? pos->y : 0, pos ? pos->z : 0, caller);
    }
}

void sndInitSamples() {}
void sndFreeSamples() {}
// voices as the Saturn's: a play lasts its sample's length (a loop till
// stopped), its handle stale once it ends
static struct { int32 sample, ends, gen; bool loop; int32 from; uint32 load, tl; } gHostVoices[8];

// SHED=1: the voices given up as saturn/sound.cpp's sndPlaySample does, past what the sound CPU can decode
// (SHED=N: N cycles a second for it in place of DECODE_BUDGET), and each sound lost printed:
//   shed TICK refused|cut|novoice SAMPLE TL LOAD TOTAL | left of TICKS    (cut: ticks it still had to play)
static uint32 hostTL(int32 index, int32 volume)
{
    static uint8 table[65];
    if (!table[0]) {
        table[0] = 255;
        for (int32 i = 1; i <= 64; i++) {
            table[i] = uint8(X_MIN(int32(20.0 * log10(64.0 / i) / 0.375 + 0.5), 255));
        }
    }
    const uint32 atten = (uint32(level.soundOffsets[index * 2]) >> 24) & 0x3F;
    return X_MIN(table[X_CLAMP(volume, 0, 64)] + atten, 255u);
}

static bool hostShed(int32 index, uint32 load, uint32 tl)
{
    static const uint32 limit = !getenv("SHED") ? 0 : (atoi(getenv("SHED")) > 1 ? atoi(getenv("SHED")) : 9000000);
    if (!limit || !load)
        return true;
    uint32 total = 0;
    for (int32 k = 0; k < 8; k++) {
        total += (gHostVoices[k].ends > gHostTick) ? gHostVoices[k].load : 0;
    }
    while (total + load > limit)
    {
        int32 q = -1;
        for (int32 k = 0; k < 8; k++) {
            if (gHostVoices[k].ends > gHostTick && gHostVoices[k].load && (q < 0 || gHostVoices[k].tl > gHostVoices[q].tl)) {
                q = k;
            }
        }
        if (q < 0 || gHostVoices[q].tl <= tl) {
            printf("shed %d refused %d %u %u %u\n", gHostTick, index, tl, load, total);
            return false;
        }
        printf("shed %d cut %d %u %u %u | %d of %d\n", gHostTick, gHostVoices[q].sample, gHostVoices[q].tl, gHostVoices[q].load, total,
               gHostVoices[q].loop ? -1 : gHostVoices[q].ends - gHostTick, gHostVoices[q].ends - gHostVoices[q].from);
        total -= gHostVoices[q].load;
        gHostVoices[q].ends = 0;
    }
    return true;
}

// VOICES=1: the voices sounding as each play starts, the play's pitch first:
//   voices TICK PITCH SAMPLE:TL ...
static void hostVoicesPrint(int32 pitch)
{
    static const bool on = getenv("VOICES");
    if (!on)
        return;
    printf("voices %d %d", gHostTick, pitch);
    for (int32 v = 0; v < 8; v++) {
        if (gHostVoices[v].ends > gHostTick) {
            printf(" %d:%u%s", gHostVoices[v].sample, gHostVoices[v].tl, gHostVoices[v].from == gHostTick ? "*" : "");
        }
    }
    printf("\n");
}

int32 sndPlaySample(int32 index, int32 volume, int32 pitch, int32 mode, int32 pan)
{
    if (getenv("SOUNDS")) {
        printf("tick %4d: sample %3d level %2d pitch %3d mode %d pan %02x\n", gHostTick, index, volume, pitch, mode, pan);
    }
    if (index < 0 || index >= level.soundOffsetsCount)
        return -1;
    for (int32 v = 0; v < 8; v++)
    {
        if (mode == LOOP && gHostVoices[v].loop && gHostVoices[v].sample == index && gHostVoices[v].ends > gHostTick)
            return v | (gHostVoices[v].gen << 8);
    }
    const uint32 size = uint32(level.soundOffsets[index * 2 + 1]);
    const bool adpcm = (uint32(level.soundOffsets[index * 2]) >> 30) == 2;      // SOUND_FORMAT_ADPCM (saturn/sound.h)
    const uint32 load = adpcm ? (size >> 24) * 2 * 11025 * uint32(X_MAX(pitch, 1)) / 128 : 0;
    const uint32 tl = hostTL(index, volume);
    if (!hostShed(index, load, tl))
        return -1;
    for (int32 v = 0; v < 8; v++)
    {
        if (gHostVoices[v].ends <= gHostTick)
        {
            const uint32 bytes = size & 0x00FFFFFF;     // SOUND_LENGTH_MASK
            const uint32 entry = uint32(level.soundOffsets[index * 2]);
            const uint32 samples = (adpcm ? bytes * 28 / 16 : (entry >> 30) == 1 ? bytes : bytes / 2) << ((entry >> 22 & 3) == 3); // SOUND_FORMAT_PCM8, SOUND_RATE_HALF
            gHostVoices[v].from = gHostTick;
            gHostVoices[v].load = load;
            gHostVoices[v].tl = tl;
            gHostVoices[v].sample = index;
            gHostVoices[v].loop = (mode == LOOP);
            gHostVoices[v].ends = (mode == LOOP) ? 0x7FFFFFFF : gHostTick + 1 + int32(samples / 368);    // 11025 Hz
            gHostVoices[v].gen = (gHostVoices[v].gen + 1) & 0xFF;
            hostVoicesPrint(pitch);
            return v | (gHostVoices[v].gen << 8);
        }
    }
    if (getenv("SHED")) {
        printf("shed %d novoice %d %u %u 0\n", gHostTick, index, tl, load);
    }
    return -1;
}

static int32 hostVoice(int32 handle)
{
    int32 v = handle & 0xFF;
    return (handle >= 0 && v < 8 && gHostVoices[v].ends > gHostTick && gHostVoices[v].gen == (handle >> 8)) ? v : -1;
}

void sndSetSample(int32 handle, int32 volume, int32 pan)
{
    int32 v = hostVoice(handle);
    if (v >= 0 && getenv("SOUNDS")) {
        printf("tick %4d: sample %3d set level %2d pan %02x\n", gHostTick, gHostVoices[v].sample, volume, pan);
    }
    if (v >= 0) {
        gHostVoices[v].tl = hostTL(gHostVoices[v].sample, volume);
    }
}

bool sndSamplePlaying(int32 handle)
{
    return hostVoice(handle) >= 0;
}

void sndStopHandle(int32 handle)
{
    int32 v = hostVoice(handle);
    if (v >= 0) {
        if (getenv("SOUNDS")) {
            printf("tick %4d: sample %3d stopped\n", gHostTick, gHostVoices[v].sample);
        }
        gHostVoices[v].ends = 0;
    }
}
void sndPlayTrack(int32 track) {}
bool sndTrackIsPlaying() { return true; }
void sndStopTrack() {}
void sndStopSample(int32 index)
{
    if (getenv("SOUNDS")) {
        printf("tick %4d: sample %3d stopped\n", gHostTick, index);
    }
    for (int32 v = 0; v < 8; v++)
    {
        if (gHostVoices[v].sample == index) {
            gHostVoices[v].ends = 0;
        }
    }
}
void sndStop()
{
    for (int32 v = 0; v < 8; v++) {
        gHostVoices[v].ends = 0;
    }
}
void sndPause()
{
    sndStop();
}
void sndResume() {}
bool sndWaitTrack() { return true; }

// the renderer: none
void renderInit() {}
void renderFree() {}
void renderLevelInit() {}
void renderLevelFree() {}
void renderUploadReady() {}
void renderRoomsFlipped() {}
void renderTexturesShifted() {}
static Room* gNoRooms[1];
Room** renderWalk(Room* cameraRoom) { return gNoRooms; }
Room** renderWalkDoors(Room* cameraRoom) { return gNoRooms; }
void renderModel(const ItemObj* item) {}
void renderModelUnder(const ItemObj* item) {}
void renderMesh(int32 mesh, int32 ambient, int32 range, bool onTop) {}
void renderMeshSwap(int32 a, int32 b) {}
void renderBolt(int32 x1, int32 y1, int32 z1, int32 x2, int32 y2, int32 z2, int32 width) {}
void renderShadowCall(const ItemObj* item, int32 floor, int32 size) {}
void renderShadows() {}
void renderStatic(const RoomMesh* mesh, int32 rx, int32 ry, int32 rz, int32 room, int32 index) {}
void renderSprite(int32 vx, int32 vy, int32 vz, int32 vg, int32 index, bool room) {}
void renderRoomSprite(int32 vx, int32 vy, int32 vz, int32 vg, int32 index, bool room) {}
void renderObjectsRoom(int32 room) {}
bool renderItemUnseen(int32 item) { return false; }
void renderPickupNear(const ItemObj* item) {}
void renderLevelLow() {}
void renderGlyph(int32 vx, int32 vy, int32 index) {}
void renderScreenSprite(int32 vx, int32 vy, int32 scale, int32 index, bool glyph) {}
void renderFill(int32 x, int32 y, int32 width, int32 height, int32 shade, int32 z) {}
void renderBorder(int32 x, int32 y, int32 width, int32 height, int32 color1, int32 color2, int32 z) {}
void renderGlow(int32 x, int32 y, int32 width, int32 height, int32 glow, int32 z) {}
void renderGlowEdge(int32 x, int32 y, int32 width, int32 height, int32 glow, int32 z) {}
void renderBar(int32 x, int32 y, int32 width, int32 filled, BarType type) {}
bool renderBackground(const void* background) { return false; }
void* copyBackground() { return NULL; }
void closeBackground() {}
void setViewport(const RectMinMax &vp) {}
void setPaletteIndex(int32 index) {}
void setCameraWater(bool water) {}
void setSceneClear(bool clear) {}
void clear() {}
void flush_c() {}

// The pad, as tick ranges of held keys.
struct Hold
{
    uint32 keys;
    int32 first, last;
};
static Hold gHolds[64];
static int32 gHoldCount;

static uint32 parseKeys(const char* s)
{
    static const struct { const char* name; uint32 key; } names[] = {
        { "UP", IK_UP }, { "DOWN", IK_DOWN }, { "LEFT", IK_LEFT }, { "RIGHT", IK_RIGHT },
        { "A", IK_A }, { "B", IK_B }, { "C", IK_C }, { "X", IK_X }, { "Y", IK_Y }, { "Z", IK_Z },
        { "L", IK_L }, { "R", IK_R }, { "START", IK_SELECT }    // inventory, as saturn/main.cpp maps it
    };
    uint32 k = 0;
    char buf[64];
    snprintf(buf, sizeof(buf), "%s", s);
    for (char* t = strtok(buf, "+"); t; t = strtok(NULL, "+"))
    {
        bool found = false;
        for (uint32 i = 0; i < sizeof(names) / sizeof(names[0]); i++)
        {
            if (!strcmp(t, names[i].name)) {
                k |= names[i].key;
                found = true;
            }
        }
        if (!found) {
            fprintf(stderr, "no key %s\n", t);
            exit(1);
        }
    }
    return k;
}

// Test actions on an item at a tick, before that tick's update:
//   hit:ITEM:DAMAGE@TICK    the item hit (ItemObj::hit at its own position)
//   flag:ITEM:HEX@TICK      flag bits set (0x100 ONCE, as a spent trigger leaves it)
//   clear:ITEM:HEX@TICK     flag bits cleared (0x3E00 the code bits, as an antipad clears them)
//   wake:ITEM@TICK          its code bits completed and triggered, as a trigger's object action
//   fx:EFFECT@TICK          the level effect started, as a trigger's flip starts it
//   next:LEVEL@TICK         nextLevel to that LevelID, as a level's end (its "Save Game?" answered by A),
//                           or from the title a new game
//   give:TYPE@TICK          the pickup of that item type, as Lara picking it up
//   use:SLOT@TICK           that ring slot used, as chosen in the ring (a gun, a medipack)
struct Act
{
    char kind;
    int32 item, value, tick;
};
static Act gActs[64];
static int32 gActCount;

static bool parseAct(const char* arg)
{
    Act a;
    a.kind = arg[0];
    if (gActCount == X_COUNT(gActs) || (sscanf(arg, "hit:%d:%d@%d", &a.item, &a.value, &a.tick) != 3 &&
        sscanf(arg, "flag:%d:%x@%d", &a.item, &a.value, &a.tick) != 3 &&
        (a.kind = 'c', sscanf(arg, "clear:%d:%x@%d", &a.item, &a.value, &a.tick) != 3) &&
        (a.value = 0, a.kind = 'w', sscanf(arg, "wake:%d@%d", &a.item, &a.tick) != 2) &&
        (a.item = 0, a.kind = 'x', sscanf(arg, "fx:%d@%d", &a.value, &a.tick) != 2) &&
        (a.kind = 'n', sscanf(arg, "next:%d@%d", &a.value, &a.tick) != 2) &&
        (a.kind = 'g', sscanf(arg, "give:%d@%d", &a.value, &a.tick) != 2) &&
        (a.kind = 'u', sscanf(arg, "use:%d@%d", &a.value, &a.tick) != 2))) {
        return false;
    }
    gActs[gActCount++] = a;
    return true;
}

static void actsAt(int32 tick)
{
    for (int32 i = 0; i < gActCount; i++)
    {
        const Act &a = gActs[i];
        if (a.tick != tick)
            continue;
        ItemObj* item = items + a.item;
        if (a.kind == 'h') {
            item->hit(a.value, item->pos, 0);
        } else if (a.kind == 'f') {
            item->flags |= a.value;
        } else if (a.kind == 'c') {
            item->flags &= ~a.value;
        } else if (a.kind == 'x') {
            setEffect(a.value, players[0]);
        } else if (a.kind == 'u') {
            players[0]->useItem(InvSlot(a.value));
        } else if (a.kind == 'g') {
            inventory.add(ItemType(a.value));
        } else if (a.kind == 'n') {
            if (gLevelID == LVL_TR1_TITLE) {
                startInfoNewGame();     // the passport's Start Game
            }
            nextLevel(LevelID(a.value));
            inventory.state = INV_STATE_NONE;   // the ring shut, as its passport shuts it
        } else if (!(item->flags & ITEM_FLAG_ACTIVE)) {
            item->flags |= ITEM_FLAG_MASK;
            item->trigger();
        }
    }
}

// The items in rooms: index, type, room, position, status, health.
static void listItems()
{
    static const char* status[] = { "none", "active", "inactive", "invisible" };
    for (int32 i = 0; i < MAX_ITEMS; i++)
    {
        const ItemObj* item = items + i;
        if (!item->room)
            continue;
        printf("item %3d: type %3d room %3d pos %6d %6d %6d yaw %5d status %-9s health %d timer %d\n", i, item->type,
               int32(item->room - rooms), item->pos.x, item->pos.y, item->pos.z, uint16(item->angle.y),
               status[(item->flags & ITEM_FLAG_STATUS) >> ITEM_FLAGS_STATUS_SHIFT], item->health, item->timer);
    }
}

// REPLAY=FILE: the pad a tick at a time from FILE (tools/replay.py has its
// form), its start line the level and how it starts, in place of the holds.
struct ReplayRun
{
    int32 first;
    uint32 keys;
};
static ReplayRun gReplay[1 << 20];
static int32 gReplayRuns = -1;      // none read
static int32 gReplayEnd;            // the tick after its last
static char gReplayLevel[32];

static void readReplay(const char* path, bool startOnly = false)
{
    FILE* f = fopen(path, "r");
    if (!f) {
        fprintf(stderr, "can't open %s\n", path);
        exit(1);
    }
    static char line[4096];
    char a[64], b[64];
    gReplayRuns = 0;
    while (fgets(line, sizeof(line), f))
    {
        if (char* hash = strchr(line, '#')) {
            *hash = 0;
        }
        if (sscanf(line, " start %31s %63s", gReplayLevel, a) == 2)
        {
            gTestNewGame = !strcmp(a, "newgame");
            continue;
        }
        // carry TICK SEED_LOGIC SEED_DRAW PROGRESS: a level of a chained run (CARRY=1 printed it), started as it
        // loaded there, its pairs from TICK on
        uint32 tick, seedLogic, seedDraw;
        int32 used = 0;
        if (sscanf(line, " carry %u %x %x %n", &tick, &seedLogic, &seedDraw, &used) == 3 && used)
        {
            gReplayCarry.on = 1;
            gReplayCarry.tick = tick;
            gReplayCarry.seedLogic = int32(seedLogic);
            gReplayCarry.seedDraw = int32(seedDraw);
            uint8* p = (uint8*)&gReplayCarry.progress;
            const char* h = line + used;
            for (uint32 i = 0; i < sizeof(Progress); i++, h += 2)
            {
                unsigned v;
                if (sscanf(h, "%2x", &v) != 1) {
                    fprintf(stderr, "%s: a short carry line\n", path);
                    exit(1);
                }
                p[i] = uint8(v);
            }
            continue;
        }
        if (startOnly || sscanf(line, "%63s %63s", a, b) != 2)
            continue;
        if (gReplayRuns == X_COUNT(gReplay)) {
            fprintf(stderr, "%s: more than %d runs\n", path, int32(X_COUNT(gReplay)));
            exit(1);
        }
        gReplay[gReplayRuns].first = gReplayEnd;
        gReplay[gReplayRuns].keys = strcmp(b, "-") ? parseKeys(b) : 0;
        gReplayRuns++;
        gReplayEnd += atoi(a);
    }
    fclose(f);
    if (!gReplayLevel[0]) {
        fprintf(stderr, "%s: no start line\n", path);
        exit(1);
    }
}

static uint32 keysAt(int32 tick)
{
    if (gReplayRuns >= 0)
    {
        static int32 at;
        if (tick >= gReplayEnd)
            return 0;
        while (at + 1 < gReplayRuns && tick >= gReplay[at + 1].first) {
            at++;
        }
        return gReplay[at].keys;
    }
    uint32 k = 0;
    for (int32 i = 0; i < gHoldCount; i++)
    {
        if (tick >= gHolds[i].first && tick <= gHolds[i].last) {
            k |= gHolds[i].keys;
        }
    }
    return k;
}

// One tick with these keys, as saturn/main.cpp runs a frame: the first
// frame's update whole; after it, while in play, the items' update a frame
// ahead (the slave's), then the rest at the frame's top.
static bool gHanded;

static void hostTick(int32 tick, uint32 k)
{
    gHostTick = tick;
    keys = k;
    actsAt(tick);
    bool done = false;
    // DELTA=N: N ticks a frame, as the Saturn's when it falls behind (printed ticks are then frames)
    static int32 delta = getenv("DELTA") ? atoi(getenv("DELTA")) : 1;
    // DELTAS=SEED: 1 to 5 ticks a frame, another number each frame
    static uint32 deltas = getenv("DELTAS") ? atoi(getenv("DELTAS")) : 0;
    if (deltas)
    {
        deltas = deltas * 1103515245 + 12345;
        delta = 1 + (deltas >> 16) % 5;
    }
    if (gHanded)
    {
        gameUpdateItems(delta);
        done = true;
    }
    levelCommit();
    gameUpdate(delta, !done);
    levelCommit();
    gHanded = gameInPlay();
}

#include "bot.h"
#include "savetest.h"
#include "monkey.h"
#include "deathtest.h"
#include "looktest.h"
#include "gonetest.h"

static void printLara(int32 tick)
{
    const Lara* lara = players[0];
    if (!lara) {
        printf("tick %4d: no Lara\n", tick);
        return;
    }
    printf("tick %4d: room %3d pos %6d %6d %6d angle %6d anim %3d frame %4d state %2d goal %2d health %4d water %d\n",
           tick, int32(lara->room - rooms), lara->pos.x, lara->pos.y, lara->pos.z, uint16(lara->angle.y),
           lara->animIndex, lara->frameIndex, lara->state, lara->goalState, lara->health, lara->waterState);
    if (getenv("TINFO")) {
        printf("     seed %08x\n", gRandSeedLogic);
    }
    if (getenv("MOTION")) {     // MOTION=1: her speeds, pitch, roll and move angle
        printf("     motion hspeed %d vspeed %d pitch %d roll %d move %d flags %04x\n", lara->hSpeed, lara->vSpeed,
               lara->angle.x, lara->angle.z, uint16(lara->extraL->moveAngle), lara->flags);
    }
    if (getenv("INV"))      // INV=1: the level, the ring's counts and her rounds
    {
        printf("     level %d inv state %d page %d ring", gLevelID, inventory.state, inventory.page);
        for (int32 i = 0; i < SLOT_PASSPORT; i++) {
            if (inventory.counts[i]) {
                printf(" %d:%d", i, inventory.counts[i]);
            }
        }
        printf(" rounds %d %d %d %d%s\n", lara->extraL->ammo[0], lara->extraL->ammo[1], lara->extraL->ammo[2], lara->extraL->ammo[3],
               gProgress.bonus ? " bonus" : "");
    }
    if (getenv("GUNS"))     // GUNS=1: her weapon, its state and her target
    {
        const ItemObj* target = lara->extraL->armR.target;
        printf("     head %d %d torso %d %d\n", lara->extraL->head.angle.x, lara->extraL->head.angle.y, lara->extraL->torso.angle.x, lara->extraL->torso.angle.y);
        printf("     weapon %d state %d goal %d target %d arm %d:%d aim %d\n", lara->extraL->weapon, lara->extraL->weaponState,
               lara->extraL->goalWeapon, target ? int32(target - items) : -1, lara->extraL->armR.animIndex,
               level.anims[lara->extraL->armR.animIndex].frameBegin + lara->extraL->armR.frameIndex, lara->extraL->armR.aim);
    }
}

// Every item slot's bytes, the pointers in them as indices (they differ from
// the Saturn's addresses): host/satitems.py prints the Saturn's the same way.
static int32 itemIndex(const ItemObj* p)
{
    return p ? int32(p - items) : -1;
}

static void printItems()
{
    printf("layout size %d room %d extra %d next %d active %d sizeof(Room) %d items %d\n",
           int32(sizeof(ItemObj)), int32(offsetof(ItemObj, room)), int32(offsetof(ItemObj, extra)),
           int32(offsetof(ItemObj, nextItem)), int32(offsetof(ItemObj, nextActive)), int32(sizeof(Room)),
           level.itemsCount);
    for (int32 i = 0; i < MAX_ITEMS; i++)
    {
        const ItemObj* item = items + i;
        uint8 raw[sizeof(ItemObj)];
        memcpy(raw, item, sizeof(raw));
        memset(raw, 0, 4);      // the vtable
        memset(raw + offsetof(ItemObj, room), 0, 4);
        memset(raw + offsetof(ItemObj, extra), 0, 4);
        memset(raw + offsetof(ItemObj, nextItem), 0, 4);
        memset(raw + offsetof(ItemObj, nextActive), 0, 4);
        printf("item %3d: room %3d extra %d next %3d active %3d raw ", i, item->room ? int32(item->room - rooms) : -1,
               item->extra ? 1 : 0, itemIndex(item->nextItem), itemIndex(item->nextActive));
        for (uint32 j = 0; j < sizeof(raw); j++) {
            printf("%02x", raw[j]);
        }
        printf("\n");
    }
}

int main(int argc, char** argv)
{
    if (argc < 4) {
        fprintf(stderr, "usage: logic DATA_DIR LEVEL TICKS [KEYS@FIRST-LAST ...] [--items]\n");
        return 1;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);   // a line at a time, so a run that hangs still shows where
    signal(SIGSEGV, crashed);
    if (getenv("WATCHDOG")) {
        signal(SIGALRM, watchdog);
        alarm(atoi(getenv("WATCHDOG")));
    }
    gDataDir = argv[1];
    int32 ticks = atoi(argv[3]);
    bool itemsDump = false, itemsEnd = false, listEnd = false;
    for (int32 i = 4; i < argc; i++)
    {
        if (!strcmp(argv[i], "--items")) {
            itemsDump = true;
            continue;
        }
        if (!strcmp(argv[i], "--items-end")) {
            itemsEnd = true;
            continue;
        }
        if (!strcmp(argv[i], "--list-end")) {
            listEnd = true;
            continue;
        }
        if (strchr(argv[i], ':')) {
            if (!parseAct(argv[i])) {
                fprintf(stderr, "bad action %s\n", argv[i]);
                return 1;
            }
            continue;
        }
        char* at = strchr(argv[i], '@');
        if (!at || gHoldCount == X_COUNT(gHolds)) {
            fprintf(stderr, "bad hold %s\n", argv[i]);
            return 1;
        }
        *at = 0;
        Hold &h = gHolds[gHoldCount++];
        h.keys = parseKeys(argv[i]);
        h.first = h.last = atoi(at + 1);
        if (const char* dash = strchr(at + 1, '-')) {
            h.last = atoi(dash + 1);
        }
    }

    const char* levelName = argv[2];
    if (getenv("BOT"))
    {
        // BOT=ROUTE[,ROUTE...]: the first's start line (host/bot.h)
        char first[512];
        snprintf(first, sizeof(first), "%s", getenv("BOT"));
        if (char* comma = strchr(first, ',')) {
            *comma = 0;
        }
        readReplay(first, true);
        gReplayRuns = -1;
        levelName = gReplayLevel;
    }
    else if (getenv("REPLAY"))
    {
        readReplay(getenv("REPLAY"));
        levelName = gReplayLevel;
        if (ticks <= 0) {
            ticks = gReplayEnd;     // TICKS 0: the replay's own length
        }
    }
    gLevelID = LVL_MAX;
    for (int32 i = 0; i < LVL_MAX; i++)
    {
        const char* name = (const char*)gLevelInfo[i].data;
        if (name && !strcmp(name, levelName)) {
            gLevelID = LevelID(i);
        }
    }
    if (gLevelID == LVL_MAX) {
        fprintf(stderr, "no level %s\n", levelName);
        return 1;
    }

    lowRamMap();

    // the master's CPU state, as saturn/slave.cpp cpuInit
    gHostCpuState.slave = false;
    gHostCpuState.matrixPtr = gHostCpuState.matrixStack;

    if (getenv("BONUS")) {
        gProgress.bonus = 1;    // BONUS=1: the bonus game, as after the Pyramid
    }
    if (getenv("DEMO")) {
        gDemo = true;     // DEMO=1: the level's attract demo plays, its input in place of the holds
    }
    gameInit();
    if (gReplayCarry.on) {
        gHanded = gameInPlay();     // as the run's level change left it: the next tick's items a frame ahead
    }
    if (itemsDump) {
        printItems();
    }
    for (const char* m = getenv("MODELS"); m && *m; m = strchr(m, ',') ? strchr(m, ',') + 1 : "")
    {
        const Model &model = level.models[atoi(m)];     // MODELS=TYPE,TYPE...: their models
        printf("model %3d: count %d start %d node %d anim %d", atoi(m), model.count, model.start, model.nodeIndex, model.animIndex);
        if (model.count > 0 && model.animIndex != 0xFFFF)
        {
            const Anim &anim = level.anims[model.animIndex];
            printf(" (frames %d-%d rate %d)", anim.frameBegin, anim.frameEnd, anim.frameRate);
        }
        for (int32 i = 1; i < model.count; i++)     // the nodes turned by the item's own angles
        {
            int32 f = level.nodes[model.nodeIndex + i - 1].flags;
            if (f & 0x1C) {
                printf(" node %d rot%s%s%s", i, (f & 8) ? "Y" : "", (f & 4) ? "X" : "", (f & 16) ? "Z" : "");
            }
        }
        printf("\n");
    }
    for (const char* m = getenv("ANIMS"); m && *m; m = strchr(m, ',') ? strchr(m, ',') + 1 : "")
    {
        const Anim &anim = level.anims[atoi(m)];       // ANIMS=INDEX,INDEX...: those animations and their state changes
        printf("anim %3d: state %d frames %d-%d rate %d speed %d accel %d next %d:%d changes", atoi(m), anim.state,
               anim.frameBegin, anim.frameEnd, anim.frameRate, anim.speed, anim.accel, anim.nextAnimIndex, anim.nextFrameIndex);
        for (int32 i = 0; i < anim.statesCount; i++)
        {
            const AnimState &s = level.animStates[anim.statesStart + i];
            for (int32 j = 0; j < s.rangesCount; j++)
            {
                const AnimRange &r = level.animRanges[s.rangesStart + j];
                printf(" [%d: %d-%d -> %d:%d]", s.state, r.frameBegin, r.frameEnd, r.nextAnimIndex, r.nextFrameIndex);
            }
        }
        printf("\n");
    }

    // MAP=ROOM,ROOM...: those rooms' sectors, rows of z, each its floor in
    // clicks below the room's top (W a wall) and box, for writing routes
    for (const char* m = getenv("MAP"); m && *m; m = strchr(m, ',') ? strchr(m, ',') + 1 : "")
    {
        const Room &room = rooms[atoi(m)];
        const RoomInfo* info = room.info;
        printf("room %d: x %d z %d, %d x %d sectors, top %d bottom %d%s\n", atoi(m), info->x << 8, info->z << 8,
               info->xSectors, info->zSectors, info->yTop, info->yBottom, ROOM_FLAG_WATER(info->flags) ? " water" : "");
        for (int32 sz = info->zSectors - 1; sz >= 0; sz--)
        {
            printf("  z %6d:", (info->z << 8) + sz * 1024 + 512);
            for (int32 sx = 0; sx < info->xSectors; sx++)
            {
                const Sector &s = room.sectors[sx * info->zSectors + sz];
                if (s.floor == NO_FLOOR) {
                    printf("     W    ");
                } else {
                    printf(" %3d%c/%-4d", s.floor, s.roomBelow != NO_ROOM ? 'v' : (s.roomAbove != NO_ROOM ? '^' : ' '),
                           (s.boxIndex & NAV_INDEX) == NAV_INDEX ? -1 : s.boxIndex);
                }
            }
            printf("\n");
        }
        printf("  x:      ");
        for (int32 sx = 0; sx < info->xSectors; sx++) {
            printf(" %6d   ", (info->x << 8) + sx * 1024 + 512);
        }
        printf("\n");
    }

    // PROBE=ROOM:X0:Z0:X1:Z1:STEP: the floor (and ceiling) at points across
    // that area, slopes and all, as Lara's collision reads them
    if (const char* p = getenv("PROBE"))
    {
        int32 r, x0, z0, x1, z1, st;
        if (sscanf(p, "%d:%d:%d:%d:%d:%d", &r, &x0, &z0, &x1, &z1, &st) == 6 && st > 0)
        {
            Room* room = rooms + r;
            int32 y = (room->info->yTop + room->info->yBottom) / 2;
            printf("floor/ceiling in room %d (y's of room %d's middle):\n        ", r, r);
            for (int32 x = x0; x <= x1; x += st) {
                printf(" %11d", x);
            }
            printf("\n");
            for (int32 z = z1; z >= z0; z -= st)
            {
                printf("%7d:", z);
                for (int32 x = x0; x <= x1; x += st)
                {
                    Room* rr = room->getRoom(x, y, z);
                    const Sector* s = rr->getSector(x, z);
                    int32 f = s->getFloor(x, y, z), c = s->getCeiling(x, y, z);
                    if (f == WALL) {
                        printf("        wall");
                    } else {
                        printf(" %5d/%-5d", f, c);
                    }
                }
                printf("\n");
            }
        }
    }

    if (getenv("BOT"))
    {
        char out[512];
        snprintf(out, sizeof(out), "%s", getenv("BOT_OUT") ? getenv("BOT_OUT") : "build/bot/run.rpl");
        clock_t t0 = clock();
        int32 r = bot::run(getenv("BOT"), out, levelName, gTestNewGame);
        fprintf(stderr, "bot: %d ticks in %.1f s\n", bot::gTick, double(clock() - t0) / CLOCKS_PER_SEC);
        return r;
    }

    clock_t t0 = clock();
    const int32 base = gReplayCarry.on ? int32(gReplayCarry.tick) : 0;     // a level's of a run: the run's ticks
    static bool carryOn = getenv("CARRY") != NULL;
    for (int32 tick = 0; tick < ticks; tick++)
    {
        // DEMO_AFTER=N: play stops at tick N and the level with a demo that comes next plays it, as from the title
        static int32 demoAfter = getenv("DEMO_AFTER") ? atoi(getenv("DEMO_AFTER")) : -1;
        if (tick == demoAfter)
        {
            inventory.state = INV_STATE_NONE;
            gameStartDemo();
        }
        hostTick(tick, demoAfter >= 0 && tick >= demoAfter ? 0 : keysAt(tick));
        saveTest(tick);
        monkeyTest(tick);
        deathTest(tick);
        if (lookTest(tick))
            break;

        // CARRY=1: each level as it loaded (a replay's carry line, its pairs from the tick after this one)
        if (carryOn && gReplayCarryTaken.on)
        {
            const ReplayCarry &c = gReplayCarryTaken;
            printf("carry %d %s %u %08x %08x ", base + tick + 1, (const char*)gLevelInfo[c.level].data, c.level,
                   uint32(c.seedLogic), uint32(c.seedDraw));
            const uint8* p = (const uint8*)&c.progress;
            for (uint32 i = 0; i < sizeof(Progress); i++) {
                printf("%02x", p[i]);
            }
            printf("\n");
            gReplayCarryTaken.on = 0;
        }

        if (getenv("REC"))      // REC=1: the game after the tick, as a replay build keeps it (tools/replaycheck.py)
        {
            ReplayRec r;
            replayRecord(r, base + tick);
            // (inv: the inventory is open after it; tools/retailrun.py follows retail's apart; the
            // level's statistics so far after it)
            printf("rec %d level %d room %d pos %d %d %d yaw %d anim %d frame %d health %d seed %08x items %08x inv %d "
                   "kills %d pickups %d secrets %02x\n",
                   r.tick, r.level, r.room, r.x, r.y, r.z, r.yaw, r.anim, r.frame, r.health, r.seed, r.items,
                   inventory.state != INV_STATE_NONE, gSaveGame.kills, gSaveGame.pickups, gSaveGame.secrets);
        }

        // ARMS=FIRST: from that tick on, her arms after each tick (as retail's
        // g_Lara.left_arm / right_arm: frame in the arm's frames, lock, y and x)
        static int32 armsFrom = getenv("ARMS") ? atoi(getenv("ARMS")) : -1;
        if (armsFrom >= 0 && tick >= armsFrom && players[0])
        {
            const ExtraInfoLara* e = players[0]->extraL;
            int32 base = level.anims[level.models[ITEM_LARA_PISTOLS].animIndex].frameBegin;
            printf("     arms %d: R frame %d lock %d y %d x %d  L frame %d lock %d y %d x %d  target %d gun %d\n", tick,
                   int32(level.anims[e->armR.animIndex].frameBegin + e->armR.frameIndex) - base, e->armR.aim, e->armR.angle.y,
                   e->armR.angle.x, int32(level.anims[e->armL.animIndex].frameBegin + e->armL.frameIndex) - base, e->armL.aim,
                   e->armL.angle.y, e->armL.angle.x, e->armR.target ? int32(e->armR.target - items) : -1, e->weaponState);
        }

        // CAM=FIRST: from that tick on, the camera after each tick (as retail's
        // g_Camera: position, target, bounce)
        static int32 camFrom = getenv("CAM") ? atoi(getenv("CAM")) : -1;
        if (camFrom >= 0 && tick >= camFrom && players[0])
        {
            const Camera &c = players[0]->extraL->camera;
            printf("     cam %d: %d %d %d target %d %d %d bounce %d\n", tick, c.view.pos.x, c.view.pos.y, c.view.pos.z, c.target.pos.x,
                   c.target.pos.y, c.target.pos.z, c.bounce);
        }

        // VIEW=1: what the renderer would walk from after each tick (tools/roomstream.py):
        // the level, the camera's room, position and target, the flip map's state
        static bool viewOn = getenv("VIEW") != NULL;
        if (viewOn && players[0])
        {
            const Camera &c = players[0]->extraL->camera;
            printf("view %d %d %d %d %d %d %d %d %d %d\n", tick, int32(gLevelID), int32(c.view.room - rooms), c.view.pos.x,
                   c.view.pos.y, c.view.pos.z, c.target.pos.x, c.target.pos.y, c.target.pos.z, int32(gSaveGame.flipped));
        }

        static bool goneOn = getenv("GONE") != NULL;      // GONE=1: host/gonetest.h
        if (goneOn && players[0]) {
            goneTell(tick);
        }

        if (getenv("BOUNCE") && players[0] && players[0]->extraL->camera.bounce) {
            printf("tick %4d: camera bounce %d\n", tick, players[0]->extraL->camera.bounce);
        }

        if (tick % (getenv("EVERY") ? atoi(getenv("EVERY")) : 30) == 0 || tick == ticks - 1) {
            printLara(tick);
            if (getenv("CINFO")) {    // CINFO=1: her last collision as the logic left it
                printf("     cinfo: type %d offset %d %d %d pos %d %d %d quadrant %d angle %d radius %d static %d front %d/%d left %d/%d right %d/%d mid %d/%d\n",
                       cinfo.type, cinfo.offset.x, cinfo.offset.y, cinfo.offset.z, cinfo.pos.x, cinfo.pos.y, cinfo.pos.z, cinfo.quadrant,
                       uint16(cinfo.angle), cinfo.radius, cinfo.staticHit, cinfo.f.floor, cinfo.f.ceiling, cinfo.l.floor, cinfo.l.ceiling,
                       cinfo.r.floor, cinfo.r.ceiling, cinfo.m.floor, cinfo.m.ceiling);
            }
            for (const char* w = getenv("WATCH"); w && *w; w = strchr(w, ',') ? strchr(w, ',') + 1 : "")
            {
                const ItemObj* item = items + atoi(w);    // WATCH=ITEM,ITEM...: those too
                printf("     item %3d: room %3d pos %6d %6d %6d yaw %5d anim %3d frame %4d state %2d goal %2d flags %04x floor %6d health %d turn %d pitch %d roll %d%s\n",
                       atoi(w), item->room ? int32(item->room - rooms) : -1, item->pos.x, item->pos.y, item->pos.z,
                       uint16(item->angle.y), item->animIndex, item->frameIndex, item->state, item->goalState, item->flags, item->roomFloor,
                       item->health, item->turnSpeed, item->angle.x, item->angle.z, item->extra ? "" : " no AI");
            }
        }
    }
    double s = double(clock() - t0) / CLOCKS_PER_SEC;
    if (itemsEnd) {
        printItems();
    }
    if (listEnd) {
        listItems();
    }
    if (getenv("DYN")) {
        printf("dynamic sectors %d of %d\n", dynSectorsCount, dynSectorsMax);
    }
    fprintf(stderr, "%d ticks in %.3f s: %.0f ticks a second\n", ticks, s, s > 0 ? ticks / s : 0.0);
#ifdef DEMO_CHECK
    printf("demo check: tick %d, first apart %d\n", gDemoCheck.tick, gDemoCheck.bad);
#endif
    return 0;
}
