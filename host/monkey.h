// MONKEY=N: every N ticks of a replay (in play, Lara alive) the run forks a copy that leaves it there and plays on as
// a player who doesn't know the way would: runs, turns, jumps, grabs, shoots, swims, rolls and pushes at random, for
// MONKEY_TICKS ticks (3000). After each tick what must never be is looked for, and told a line a kind a fork:
//
//   mk KIND LEVEL TICK+LATER SEED DETAIL
//
// and the fork's pad is kept (MONKEY_DIR/LEVEL_TICK_SEED.tail, replay lines), to play it again anywhere
// (tools/monkey.py). MONKEY_SHARD=K: K ticks past them; MONKEY_SEED=S: other random numbers. The replay itself is
// looked over the same way (seed 0).

#include <stdarg.h>

struct Monkey
{
    int32 from, seed;       // the tick it left the run, its random numbers
    int32 later;            // ticks since
    uint32 told;            // the kinds told, a bit each
    int32 still;            // ticks Lara hasn't moved an inch nor an angle
    vec3i pos;
    int16 yaw;
    int32 streak[8];        // ticks on end of what may be for a tick or two
    int32 freeLeast, sectorsLeast;
};
static Monkey gMonkey;
static uint32 gMonkeyRand;

static int32 monkeyRand(int32 n)
{
    gMonkeyRand ^= gMonkeyRand << 13;
    gMonkeyRand ^= gMonkeyRand >> 17;
    gMonkeyRand ^= gMonkeyRand << 5;
    return int32((gMonkeyRand >> 4) % uint32(n));
}

enum { MK_LARA_ROOM, MK_LARA_WALL, MK_LARA_UNDER, MK_STUCK, MK_ITEM_LIST, MK_ITEM_ROOM, MK_ITEM_WALL, MK_ACTIVE_LIST, MK_CAMERA_WALL,
       MK_CAMERA_ROOM, MK_POOL_ITEMS, MK_POOL_SECTORS, MK_AI, MK_KINDS };
static const char* const kMonkeyKinds[] = { "lara-room", "lara-wall", "lara-under", "stuck", "item-list", "item-room", "item-wall",
    "active-list", "camera-wall", "camera-room", "pool-items", "pool-sectors", "ai-slots" };

static void monkeyTell(int32 kind, const char* format, ...)
{
    if (gMonkey.told & (1 << kind))
        return;
    gMonkey.told |= 1 << kind;
    char detail[256];
    va_list args;
    va_start(args, format);
    vsnprintf(detail, sizeof(detail), format, args);
    va_end(args);
    printf("mk %s %s %d+%d %d %s\n", kMonkeyKinds[kind], (const char*)gLevelInfo[gLevelID].data, gMonkey.from, gMonkey.later,
           gMonkey.seed, detail);
}

static bool monkeyInRoom(const Room* room, const vec3i &p)
{
    const RoomInfo* info = room->info;
    const int32 x = p.x - (info->x << 8), z = p.z - (info->z << 8);
    return x >= 0 && z >= 0 && x < (info->xSectors << 10) && z < (info->zSectors << 10);
}

// true once it has been so for n ticks on end
static bool monkeyStreak(int32 i, bool so, int32 n)
{
    gMonkey.streak[i] = so ? gMonkey.streak[i] + 1 : 0;
    return gMonkey.streak[i] == n;
}

static void monkeyLook()
{
    if (!gameInPlay())
        return;
    const Lara* l = players[0];
    const int32 room = int32(l->room - rooms);
    if (room < 0 || room >= level.roomsCount)
    {
        monkeyTell(MK_LARA_ROOM, "room %d", room);
        return;
    }
    if (monkeyStreak(0, !monkeyInRoom(l->room, l->pos), 3)) {
        monkeyTell(MK_LARA_ROOM, "room %d pos %d %d %d state %d", room, l->pos.x, l->pos.y, l->pos.z, l->state);
    }
    const Sector* s = l->room->getSector(l->pos.x, l->pos.z);
    const int32 floor = s->getFloor(l->pos.x, l->pos.y, l->pos.z);
    // (a block she pulls comes over her place, and she climbs from under a ledge's edge)
    const bool among = l->state == Lara::STATE_BLOCK_PUSH || l->state == Lara::STATE_BLOCK_PULL || l->state == Lara::STATE_HANG_UP ||
                       l->state == Lara::STATE_HANDSTAND;
    if (monkeyStreak(1, floor == WALL && !among, 3)) {
        monkeyTell(MK_LARA_WALL, "room %d pos %d %d %d state %d health %d", room, l->pos.x, l->pos.y, l->pos.z, l->state, l->health);
    }
    if (monkeyStreak(2, floor != WALL && !among && l->pos.y > floor + 256, 5)) {
        monkeyTell(MK_LARA_UNDER, "room %d pos %d %d %d floor %d state %d health %d", room, l->pos.x, l->pos.y, l->pos.z, floor, l->state, l->health);
    }

    const bool moved = l->pos.x != gMonkey.pos.x || l->pos.y != gMonkey.pos.y || l->pos.z != gMonkey.pos.z || l->angle.y != gMonkey.yaw;
    gMonkey.still = moved || l->health <= 0 || !gMonkey.seed ? 0 : gMonkey.still + 1;
    gMonkey.pos = l->pos;
    gMonkey.yaw = l->angle.y;
    if (gMonkey.still == 450) {
        monkeyTell(MK_STUCK, "room %d pos %d %d %d state %d anim %d gun %d", room, l->pos.x, l->pos.y, l->pos.z, l->state, l->animIndex, l->extraL->weaponState);
    }

    // each room's items: a list that ends, of items that say they are there
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        int32 n = 0;
        for (const ItemObj* o = rooms[r].firstItem; o; o = o->nextItem)
        {
            if (o < items || o >= items + MAX_ITEMS || ++n > MAX_ITEMS || o->room != rooms + r)
            {
                monkeyTell(MK_ITEM_LIST, "room %d item %d type %d", r, int32(o - items), n > MAX_ITEMS ? -1 : o->type);
                break;
            }
        }
    }
    int32 n = 0, thinking = 0;
    for (const ItemObj* o = ItemObj::sFirstActive; o; o = o->nextActive)
    {
        if (o < items || o >= items + MAX_ITEMS || ++n > MAX_ITEMS || !(o->flags & ITEM_FLAG_ACTIVE))
        {
            monkeyTell(MK_ACTIVE_LIST, "item %d", int32(o - items));
            break;
        }
        const int32 i = int32(o - items), or_ = int32(o->room - rooms);
        if (or_ < 0 || or_ >= level.roomsCount) {
            monkeyTell(MK_ITEM_ROOM, "item %d type %d room %d", i, o->type, or_);
            continue;
        }
        // a creature that lives
        if (o->type == ITEM_LARA || o->health == NOT_ENEMY || o->health <= 0 || o->extra == NULL)
            continue;
        thinking++;
        if (!monkeyInRoom(o->room, o->pos)) {
            monkeyTell(MK_ITEM_ROOM, "item %d type %d room %d pos %d %d %d", i, o->type, or_, o->pos.x, o->pos.y, o->pos.z);
        } else if (o->room->getSector(o->pos.x, o->pos.z)->getFloor(o->pos.x, o->pos.y, o->pos.z) == WALL) {
            monkeyTell(MK_ITEM_WALL, "item %d type %d room %d pos %d %d %d state %d", i, o->type, or_, o->pos.x, o->pos.y, o->pos.z, o->state);
        }
    }

    Location view = l->extraL->camera.view;
    view.pos.y += l->extraL->camera.shift;      // as it is drawn from
    const int32 vr = int32(view.room - rooms);
    if (vr < 0 || vr >= level.roomsCount) {
        monkeyTell(MK_CAMERA_ROOM, "room %d", vr);
    } else {
        const bool inside = monkeyInRoom(view.room, view.pos);
        if (monkeyStreak(3, !inside, 3)) {
            monkeyTell(MK_CAMERA_ROOM, "room %d pos %d %d %d mode %d lara room %d", vr, view.pos.x, view.pos.y, view.pos.z, l->extraL->camera.mode, room);
        }
        int32 cf = WALL, cc = WALL;
        if (inside)
        {
            const Sector* cs = view.room->getSector(view.pos.x, view.pos.z);
            cf = cs->getFloor(view.pos.x, view.pos.y, view.pos.z);
            cc = cs->getCeiling(view.pos.x, view.pos.y, view.pos.z);
        }
        if (monkeyStreak(4, inside && (cf == WALL || view.pos.y > cf + 64 || view.pos.y < cc - 64), 3)) {
            monkeyTell(MK_CAMERA_WALL, "room %d pos %d %d %d floor %d ceiling %d mode %d lara room %d pos %d %d %d", vr, view.pos.x, view.pos.y,
                       view.pos.z, cf, cc, l->extraL->camera.mode, room, l->pos.x, l->pos.y, l->pos.z);
        }
    }

    gMonkey.freeLeast = X_MIN(gMonkey.freeLeast, ItemObj::sFreeCount);
    gMonkey.sectorsLeast = X_MIN(gMonkey.sectorsLeast, dynSectorsMax - dynSectorsCount);
    if (ItemObj::sFreeCount <= 0) {
        monkeyTell(MK_POOL_ITEMS, "effects %d", gEffectsCount);
    }
}

// What the hands hold for the next while: a player's moves, by how often one makes them.
static uint32 gMonkeyLog[1 << 15];

static uint32 monkeyKeys()
{
    static int32 left, tapLeft;
    static uint32 hold, tap;
    if (left <= 0)
    {
        static const struct { uint32 keys; int32 least, most, often; } moves[] = {
            { IK_UP, 10, 70, 22 }, { IK_UP | IK_LEFT, 4, 30, 10 }, { IK_UP | IK_RIGHT, 4, 30, 10 },
            { IK_LEFT, 3, 25, 5 }, { IK_RIGHT, 3, 25, 5 }, { IK_DOWN, 4, 25, 4 },
            { IK_UP | IK_A, 8, 40, 9 }, { IK_UP | IK_A | IK_B, 15, 60, 9 }, { IK_UP | IK_B, 15, 70, 7 }, { IK_B, 10, 60, 6 },
            { IK_A, 5, 30, 3 }, { IK_A | IK_B, 15, 50, 3 }, { IK_A | IK_LEFT, 5, 20, 2 }, { IK_A | IK_RIGHT, 5, 20, 2 }, { IK_A | IK_DOWN, 5, 20, 2 },
            { IK_L | IK_UP, 15, 60, 4 }, { IK_L | IK_DOWN, 10, 40, 2 }, { IK_X, 5, 25, 1 }, { IK_Z, 5, 25, 1 },
            { IK_DOWN | IK_B, 20, 60, 4 }, { IK_LEFT | IK_B, 15, 50, 2 }, { IK_RIGHT | IK_B, 15, 50, 2 },
            { IK_R, 10, 40, 1 }, { 0, 5, 40, 3 },
        };
        int32 sum = 0;
        for (uint32 i = 0; i < X_COUNT(moves); i++) {
            sum += moves[i].often;
        }
        int32 r = monkeyRand(sum);
        uint32 i = 0;
        while (r >= moves[i].often) {
            r -= moves[i++].often;
        }
        hold = moves[i].keys;
        left = moves[i].least + monkeyRand(moves[i].most - moves[i].least + 1);
        if (monkeyRand(12) == 0)        // a tap with it: the guns, a roll
        {
            tap = monkeyRand(3) ? IK_C : IK_Y;
            tapLeft = 3;
        }
    }
    left--;
    return hold | (tapLeft-- > 0 ? tap : 0);
}

static void monkeyTail(int32 ticks)
{
    const char* dir = getenv("MONKEY_DIR");
    if (!dir)
        return;
    char path[512];
    snprintf(path, sizeof(path), "%s/%s_%d_%d.tail", dir, (const char*)gLevelInfo[gLevelID].data, gMonkey.from, gMonkey.seed);
    FILE* f = fopen(path, "wb");
    if (!f)
        return;
    for (int32 i = 0; i < ticks;)
    {
        int32 j = i;
        while (j < ticks && gMonkeyLog[j] == gMonkeyLog[i]) {
            j++;
        }
        static const struct { const char* name; uint32 key; } names[] = { { "UP", IK_UP }, { "DOWN", IK_DOWN }, { "LEFT", IK_LEFT },
            { "RIGHT", IK_RIGHT }, { "A", IK_A }, { "B", IK_B }, { "C", IK_C }, { "X", IK_X }, { "Y", IK_Y }, { "Z", IK_Z }, { "L", IK_L }, { "R", IK_R } };
        fprintf(f, "%d ", j - i);
        const char* plus = "";
        for (uint32 n = 0; n < X_COUNT(names); n++) {
            if (gMonkeyLog[i] & names[n].key) {
                fprintf(f, "%s%s", plus, names[n].name);
                plus = "+";
            }
        }
        fprintf(f, "%s\n", *plus ? "" : "-");
        i = j;
    }
    fclose(f);
}

static void monkeyDied(int sig)
{
    printf("mk %s %s %d+%d %d signal %d\n", sig == SIGALRM ? "hang" : "crash", (const char*)gLevelInfo[gLevelID].data, gMonkey.from,
           gMonkey.later, gMonkey.seed, sig);
    fflush(stdout);
    monkeyTail(gMonkey.later + 1);
    crashed(sig);
}

static void monkeyReset(int32 tick, int32 seed)
{
    memset(&gMonkey, 0, sizeof(gMonkey));
    gMonkey.from = tick;
    gMonkey.seed = seed;
    gMonkey.freeLeast = gMonkey.sectorsLeast = 0x7FFFFFFF;
}

static void monkeyRun(int32 tick, int32 seed, int32 ticks)
{
    monkeyReset(tick, seed);
    gMonkeyRand = uint32(tick) * 2654435761u ^ uint32(seed) * 40503u ^ 0x5bd1e995u;
    gMonkeyRand += !gMonkeyRand;
    signal(SIGSEGV, monkeyDied);
    signal(SIGBUS, monkeyDied);
    signal(SIGFPE, monkeyDied);
    signal(SIGILL, monkeyDied);
    signal(SIGABRT, monkeyDied);
    signal(SIGALRM, monkeyDied);
    const LevelID was = gLevelID;
    int32 dead = 0;
    const char* end = "played";
    int32 i = 0;
    for (; i < ticks; i++)
    {
        gMonkey.later = i;
        gMonkeyLog[i] = monkeyKeys();
        alarm(20);      // a tick takes well under a millisecond
        hostTick(tick + 1 + i, gMonkeyLog[i]);
        if (gNextLevel != LVL_MAX || gLevelID != was) {
            end = "left";
            break;
        }
        monkeyLook();
        if (players[0]->health <= 0 && ++dead > 90) {
            end = "died";
            break;
        }
    }
    alarm(0);
    const Lara* l = players[0];
    printf("mkdone %s %d %d ticks %d %s at %d %d %d %d free %d sectors %d\n", (const char*)gLevelInfo[was].data, tick, seed, i, end,
           l ? int32(l->room - rooms) : -1, l ? l->pos.x : 0, l ? l->pos.y : 0, l ? l->pos.z : 0, gMonkey.freeLeast, gMonkey.sectorsLeast);
    if (gMonkey.told) {
        monkeyTail(X_MIN(i + 1, ticks));
    }
}

static void monkeyTest(int32 tick)
{
    static const int32 every = getenv("MONKEY") ? atoi(getenv("MONKEY")) : 0;
    static int32 due = getenv("MONKEY_SHARD") ? atoi(getenv("MONKEY_SHARD")) : 0;
    static const int32 seed = getenv("MONKEY_SEED") ? atoi(getenv("MONKEY_SEED")) : 1;
    static const int32 length = X_MIN(getenv("MONKEY_TICKS") ? atoi(getenv("MONKEY_TICKS")) : 3000, int32(X_COUNT(gMonkeyLog)));
    static LevelID looked = LVL_MAX;
    if (!every)
        return;
    if (looked != gLevelID) {
        looked = gLevelID;
        monkeyReset(0, 0);
    }
    gMonkey.later = tick;
    monkeyLook();
    if (tick < due || !gameInPlay() || players[0]->health <= 0)
        return;
    while (due <= tick) {
        due += every;
    }
    fflush(stdout);
    pid_t child = fork();
    if (child == 0)
    {
        setvbuf(stdout, NULL, _IOFBF, 1 << 16);
        // MONKEY_LOAD=1: from a save made and loaded there, where a crystal would take one
        if (getenv("MONKEY_LOAD"))
        {
            const Lara* lara = players[0];
            if (lara->state != Lara::STATE_STOP || (lara->flags & ITEM_FLAG_GRAVITY) || lara->extraL->weaponState != WEAPON_STATE_FREE)
                _exit(0);
            gHostSaveReal = true;
            alarm(60);
            saveLoadHere();
            saveLater();
            monkeyReset(0, 0);
        }
        monkeyRun(tick, seed, length);
        fflush(stdout);
        _exit(0);
    }
    int status = 0;
    waitpid(child, &status, 0);
}
