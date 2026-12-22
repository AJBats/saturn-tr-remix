// The playtest bot (host/host.cpp BOT=ROUTE): Lara played through a level by
// a route of goals, each met by closed-loop control (she is steered by what
// the game says of her each tick, so a route keeps working as the logic
// changes) and, where a move needs it, by trials: the host forks, the child
// tries a variant and reports, and the parent plays the best one for real.
// The run's pad, tick by tick, is written as a tick replay (tools/replay.py)
// that a replay build plays the same on Mednafen and the Saturn.
//
// A route, one step a line ('#' starts a comment):
//   start LEVEL newgame|kit       the level and how it starts (as a replay's)
//   goto ROOM X Z [walk] [RADIUS] to that spot (within RADIUS units, 96 if none)
//   goto3 ROOM X Y Z [RADIUS]     to the floor at height Y there (a bridge's top)
//   face DEGREES                  turned to that heading (0 is +z, 90 is +x)
//   keys KEYS TICKS               those keys held (UP+A ...), for a move by hand
//   jumpkeys KEYS                 those keys held till she's in the air, then none
//                                 till she stands again (jumps chained tile to tile)
//   wait TICKS                    no key held
//   pickup ITEM                   walked to it and picked it up
//   pickupdrop TYPE               the same for an item a creature dropped, by its
//                                 type (its slot depends on what came before); none
//                                 lying: taken already
//   switch ITEM                   stood at it and pulled it
//   lever ITEM                    an underwater lever, swum to and pulled
//   usehole ITEM                  its key or puzzle item put in, from the ring
//                                 (Midas's hand: a lead bar turned to gold)
//   rush ROOM X Z [X Z ...]       a dash by running jumps (a timed door)
//   race ROOM X Z [X Z ...]       run through up to 8 spots turning on the
//                                 run (two timed switches far apart)
//   collapse ITEM [DEG]           a break-away tile brought down (stepped onto heading DEG)
//   timed ROOM X Z [MAXWAIT] [straight]  to that spot past swinging blades:
//                                 each wait first tried, the one losing least
//                                 health played (straight: run straight there,
//                                 by running jumps where it's long)
//   push|pull ITEM DEGREES TIMES  a movable block moved that way, a sector a time
//   swimto ROOM X Y Z             to a spot in the water
//   swim X Y Z                    straight to a spot in the water (no planning)
//   draw                          guns out
//   weapon pistols|shotgun|magnums|uzis   that one taken from the ring
//   endlevel ROOM X Z             to the level's end there, through its
//                                 statistics and "Save Game?" to the next level
//   use small|big [BELOW]         a medipack from the ring, if her health is
//                                 under BELOW (they're also used by
//                                 themselves when she's low)
//   safe ITEM [ROOM X Z]          that creature (awake) shot dead from a spot
//                                 it can't reach, that one or the bot's pick
//   shoot ITEM [TICKS]            shot at from where she stands till it's dead
//   shootfrom ITEM ROOM X Z [X Z [X Z]]  shot at from the best of those spots
//   dodge ITEM [TICKS]            shot at, her jumping side to side facing it
//                                 (a centaur's rockets fly to where she was)
//   fight [RANGE]                 guns drawn, every creature awake within
//                                 RANGE (4096 if none) shot dead
//   kite ITEM X0 Z0 X1 Z1 [NEAR]  shot at from afar: nearer than NEAR (3584) she
//                                 runs to the box's corner farthest from it
//   aimedfire on|off              from here on `fight` fires only with a gun
//                                 aimed (a flier out of aim no longer empties
//                                 the guns into the air)
//   lures eager|far               from here on `safe` lures a creature also when
//                                 it runs from her or stays out of her aim (far:
//                                 only when it's far off, as before)
//   attempt ROOM X Z [TRIES]      the lines to `end` (keys, wait, face, goto, creep, rush)
//   ...                           tried with their keys' ticks varied, till
//   end                           she stands on that sector (a move by hand)
//   expect room ROOM | secrets N | pickups N | kills N | alive
//                                 the run fails unless it is so
//   untilfar ITEM DIST X Z [MAXTICKS]  no key held till that creature is DIST
//                                 or more from (X, Z) (out of sight of a dash)
//   hop DEG OFF MOVE ROOM X Z [glitch]
//                                 a jump by hand onto that sector (see hopTry)
//   reach ROOM X Z [glitch]       a way there by hops, searched; prints the
//                                 hop lines it played; glitch: retail's wall
//                                 glitch allowed (thrown up onto a floor)
//   probe                         every hop from where she stands, and where
//                                 each leaves her (writing a route by hand)

#include <sys/mman.h>
#include <sys/wait.h>
#include <math.h>
#include <setjmp.h>
#include <signal.h>
#include <errno.h>

namespace bot {

#define BOT_MAX_TICKS   (30 * 60 * 60 * 16) // sixteen hours of play: the whole game at the bot's pace
#define BOT_TRIAL_TICKS 8192

static uint32 gLog[BOT_MAX_TICKS];  // the run's keys, by tick
static int32 gTick;                 // the ticks run
static int32 gLine;                 // the route's line being played
static int32 gDepth;                // trials inside trials

// what a trial's child reports to its parent
struct TrialOut
{
    int32 score;                    // < 0: failed
    int32 ticks;
    uint32 keys[BOT_TRIAL_TICKS];
};
static TrialOut* gTrialOut[4];
static int32 gTrialStart[4];        // the tick each trial (by depth) began at
static uint32 gJumpBest[BOT_TRIAL_TICKS];

static Lara* lara()
{
    return players[0];
}

// The level's end, wherever a step reaches it (an end trigger, a creature
// whose death ends it): the route's steps for the level stop there.
static jmp_buf gLevelEndJump;
static bool gLevelEndArmed;         // a route step is running: the end jumps back to the route
static bool gInLevelEnd;
static int32 gLastHealth;
static void throughLevelEnd();

// A tick with these keys held.
static void step(uint32 k)
{
    if (gTick >= BOT_MAX_TICKS) {
        fprintf(stderr, "bot: out of ticks\n");
        exit(2);
    }
    hostTick(gTick, k);
    gLog[gTick++] = k;
    if (players[0] && gNextLevel == LVL_MAX) {
        gLastHealth = players[0]->health;
    }
    if (!gInLevelEnd && (gNextLevel != LVL_MAX || !players[0]))
    {
        if (gDepth > 0)
        {
            // a trial that ends the level: done, her health as it ended
            TrialOut* out = gTrialOut[gDepth - 1];
            out->ticks = X_MIN(gTick - gTrialStart[gDepth - 1], BOT_TRIAL_TICKS);
            memcpy(out->keys, gLog + gTrialStart[gDepth - 1], out->ticks * sizeof(uint32));
            out->score = gLastHealth;
            _exit(0);
        }
        throughLevelEnd();
        if (gLevelEndArmed)
            longjmp(gLevelEndJump, 1);
    }
    // BOT_TRACE=N: Lara every N ticks, her guns, the creatures awake, and
    // WATCH=ITEM,ITEM... those items (BOT_TRACE_FROM=TICK: from that tick on)
    static int32 every = getenv("BOT_TRACE") ? atoi(getenv("BOT_TRACE")) : 0;
    static int32 traceFrom = getenv("BOT_TRACE_FROM") ? atoi(getenv("BOT_TRACE_FROM")) : 0;
    if (every && gTick % every == 0 && gTick >= traceFrom && players[0])
    {
        const Lara* l = players[0];
        const ExtraInfoLara* e = l->extraL;
        printf("  tick %5d keys %04x room %3d pos %6d %6d %6d yaw %5d pitch %6d state %2d anim %3d:%d speed %3d vspeed %3d water %d "
               "health %4d gun %d/%d target %d aim %d arm %d:%d flipped %d\n",
               gTick, k, int32(l->room - rooms), l->pos.x, l->pos.y, l->pos.z, uint16(l->angle.y), l->angle.x, l->state, l->animIndex,
               l->frameIndex, l->hSpeed, l->vSpeed, l->waterState, l->health, e->weapon, e->weaponState,
               e->armR.target ? int32(e->armR.target - items) : -1, e->armR.aim, e->armR.animIndex, e->armR.frameIndex, gSaveGame.flipped);
        if (l->state == Lara::STATE_HANG || getenv("BOT_CINFO")) {
            printf("     hang: front %d/%d left %d/%d right %d/%d mid %d/%d static %d type %d\n", cinfo.f.floor, cinfo.f.ceiling,
                   cinfo.l.floor, cinfo.l.ceiling, cinfo.r.floor, cinfo.r.ceiling, cinfo.m.floor, cinfo.m.ceiling, cinfo.staticHit,
                   cinfo.type);
        }
        for (const ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive)
        {
            if (item->type >= ITEM_WOLF && item->type <= ITEM_ADAM) {
                printf("     awake %3d: type %3d room %3d pos %6d %6d %6d state %2d health %d flags %04x\n", int32(item - items),
                       item->type, int32(item->room - rooms), item->pos.x, item->pos.y, item->pos.z, item->state, item->health,
                       item->flags);
            }
        }
        for (const char* w = getenv("WATCH"); w && *w; w = strchr(w, ',') ? strchr(w, ',') + 1 : "")
        {
            const ItemObj* item = items + atoi(w);
            printf("     item %3d: room %3d pos %6d %6d %6d state %2d frame %4d health %d flags %04x", atoi(w),
                   item->room ? int32(item->room - rooms) : -1, item->pos.x, item->pos.y, item->pos.z, item->state,
                   item->frameIndex, item->health, item->flags);
            if (item->extraE && item->type != ITEM_LARA) {
                const Enemy* e = (const Enemy*)item;
                printf(" mood %d target %d %d %d", e->mood, item->extraE->waypointX, item->extraE->waypointY, item->extraE->waypointZ);
            }
            printf("\n");
        }
    }
}

static void fail(const char* why)
{
    const Lara* l = lara();
    printf("FAIL line %d tick %d: %s (room %d pos %d %d %d yaw %d state %d health %d)\n", gLine, gTick, why,
           l ? int32(l->room - rooms) : -1, l ? l->pos.x : 0, l ? l->pos.y : 0, l ? l->pos.z : 0,
           l ? uint16(l->angle.y) : 0, l ? l->state : -1, l ? l->health : 0);
}

// f run in a child from here on: its score (< 0 failed) and keys come back,
// this process as it was. play() then runs those keys here for real.
template <class F> int32 trial(F f, uint32* keys, int32* ticks)
{
    if (gDepth == X_COUNT(gTrialOut)) {
        fprintf(stderr, "bot: trials too deep\n");
        exit(2);
    }
    TrialOut* out = gTrialOut[gDepth];
    fflush(stdout);
    pid_t pid;
    // a fork refused is waited out, never taken for a failed try
    for (int32 wait = 0; (pid = fork()) < 0; wait++)
    {
        if (wait % 50 == 0) {
            fprintf(stderr, "bot: fork refused at tick %d, waiting\n", gTick);
        }
        usleep(100000);
    }
    if (pid == 0)
    {
        int32 start = gTick;
        gTrialStart[gDepth] = start;
        gDepth++;
        static bool childOut = getenv("BOT_CHILD_OUT") != NULL;     // debugging: the trials' traces too
        if (!childOut && !freopen("/dev/null", "w", stdout)) {
            _exit(2);
        }
        int32 score = f();
        out->ticks = X_MIN(gTick - start, BOT_TRIAL_TICKS);
        memcpy(out->keys, gLog + start, out->ticks * sizeof(uint32));
        out->score = score;
        _exit(0);
    }
    int status = 0;
    out->score = -1;
    out->ticks = 0;
    waitpid(pid, &status, 0);
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0)
    {
        fprintf(stderr, "bot: a trial's child ended badly (status %x) at tick %d\n", status, gTick);
        return -1;
    }
    if (keys) {
        memcpy(keys, out->keys, out->ticks * sizeof(uint32));
    }
    if (ticks) {
        *ticks = out->ticks;
    }
    return out->score;
}

static void play(const uint32* keys, int32 ticks)
{
    for (int32 i = 0; i < ticks; i++) {
        step(keys[i]);
    }
}

// What the level still holds: the creatures alive, the pickups lying, the
// secrets found (a bit each). A pickup taken is invisible, or inactive once
// a pickup trigger has had it.
static void printLeft()
{
    // the level's items and those added since (a statue's centaur, Pierre's
    // drops), not the slots on the free list (their old contents linger)
    static bool spare[MAX_ITEMS];
    memset(spare, 0, sizeof(spare));
    for (const ItemObj* item = ItemObj::sFirstFree; item; item = item->nextItem) {
        spare[item - items] = true;
    }
    for (int32 i = 0; i < MAX_ITEMS; i++)
    {
        const ItemObj* item = items + i;
        uint16 status = item->flags & ITEM_FLAG_STATUS;
        if (spare[i] || !item->room || status == ITEM_FLAG_STATUS_INVISIBLE)
            continue;
        bool creature = item->type >= ITEM_WOLF && item->type <= ITEM_ADAM && item->type != ITEM_SKATEBOARD && item->health > 0;
        bool lying = inventory.remapToInv(ItemType(item->type)) != ItemType(item->type) && status != ITEM_FLAG_STATUS_INACTIVE;
        if (creature || lying) {
            printf("  left: item %3d %s type %3d room %3d pos %6d %6d %6d\n", i, creature ? "alive" : "lying", item->type,
                   int32(item->room - rooms), item->pos.x, item->pos.y, item->pos.z);
        }
    }
    printf("  left: secrets found %02x\n", gSaveGame.secrets);
}

// An added item of that type lying in the level (one a creature dropped: its
// slot is whichever was free), the highest slot first; -1 if none.
static int32 droppedItem(int32 type)
{
    static bool spare[MAX_ITEMS];
    memset(spare, 0, sizeof(spare));
    for (const ItemObj* item = ItemObj::sFirstFree; item; item = item->nextItem) {
        spare[item - items] = true;
    }
    for (int32 i = MAX_ITEMS - 1; i >= level.itemsCount; i--)
    {
        const ItemObj* item = items + i;
        uint16 status = item->flags & ITEM_FLAG_STATUS;
        if (!spare[i] && item->room && item->type == type && status != ITEM_FLAG_STATUS_INVISIBLE)
            return i;
    }
    return -1;
}

// On from the level's end to the next level she plays (or, the game
// finished, the title): Action through the
// statistics (and any film between), No at "Save Game?" (a QA run leaves the
// backup memory alone).
static void throughLevelEnd()
{
    printLeft();
    gInLevelEnd = true;
    LevelID was = gLevelID;
    for (int32 i = 0; i < 30 * 600 && gLevelID != LVL_TR1_TITLE && (gLevelID == was || !players[0] || !isPlayLevel(gLevelID)); i++)
    {
        bool ask = inventory.state != INV_STATE_NONE && inventory.page == INV_PAGE_SAVE && inventory.optionIndex == 0;
        step((i % 8) == 0 ? (ask ? IK_RIGHT : IK_A) : 0);
    }
    gInLevelEnd = false;
    printf("  level %d up after %d ticks\n", gLevelID, gTick);
}

// Headings: the game's (0 is +z, 0x4000 +x), as phd_atan gives them.
static int16 headingTo(int32 x, int32 z)
{
    const Lara* l = lara();
    return int16(phd_atan(z - l->pos.z, x - l->pos.x));
}

static int32 distTo(int32 x, int32 z)
{
    const Lara* l = lara();
    double dx = x - l->pos.x, dz = z - l->pos.z;
    return int32(sqrt(dx * dx + dz * dz));
}

static bool standing()
{
    return lara()->state == Lara::STATE_STOP;
}

// No key till she stands still (a run or a pickup ends, a turn's speed runs
// out: it keeps turning her a few ticks after the key, into a run-up too) in
// a standing animation (a landing's own takes no key for 40 ticks).
static bool settle(int32 maxTicks = 90)
{
    for (int32 i = 0; i < maxTicks; i++)
    {
        int32 anim = lara()->animIndex;     // Lara's animations come first
        if (standing() && lara()->hSpeed == 0 && lara()->turnSpeed == 0 && (anim == Lara::ANIM_STAND || anim == Lara::ANIM_STAND_NORMAL))
            return true;
        step(0);
    }
    return standing();
}

// Turned on the spot to within tol of heading.
static bool turnTo(int16 heading, int32 tol = ANGLE(2))
{
    int32 flips = 0, lastSign = 0;
    for (int32 tries = 0; tries < 40; tries++)
    {
        if (!settle())
            return false;
        int16 d = int16(heading - lara()->angle.y);
        if (abs(d) <= tol)
            return true;
        int32 sign = d > 0 ? 1 : -1;
        if (lastSign && sign != lastSign && ++flips >= 6)
            return false;   // each turn overshoots the other way (guns out she turns fast): no nearer
        lastSign = sign;
        uint32 k = (d > 0) ? IK_RIGHT : IK_LEFT;
        if (abs(d) > ANGLE(20))
        {
            // held till near, then let go: the turn runs on a little
            for (int32 i = 0; i < 90 && abs(int16(heading - lara()->angle.y)) > ANGLE(12); i++) {
                step(k);
            }
        } else {
            // held n ticks: from standing a turn of 45 n (n + 1) / 2 units
            int32 n = 1;
            if (lara()->extraL->weaponState == WEAPON_STATE_READY)
            {
                // guns out, the third tick on is the fast turn: 135 + 1092
                // (n - 1) units in all, or 2 ticks, about 135, at a time
                n = (abs(d) + tol / 2 - 135) / 1092 + 1;
                if (n < 3) {
                    n = 2;
                }
            }
            else
            {
                while (n < 12 && 45 * n * (n + 1) / 2 < abs(d) * 3 / 4) {
                    n++;
                }
            }
            for (int32 i = 0; i < n; i++) {
                step(k);
            }
        }
    }
    return false;
}

// Run (or walk) straight at a point, steering; true once within radius.
static ItemObj* nearestFoe(int32 range);
static bool gThreatsOnly;   // while she's on her way: nearestFoe() sees threats only
static bool gFleeing;       // on her way to a safe spot: nearestFoe() sees none
static ItemObj* gKeepsOff;  // a creature no fight could touch (it kept off her), left alone a while
static int32 gKeepsOffUntil, gKeepsOffHealth;
static bool gWatchSwords;   // on her way through Damocles swords: stopped the tick one starts to fall

// a Damocles sword falling (it falls at her and drifts to where she was)
static bool swordFalling()
{
    for (ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive)
    {
        if (item->type == ITEM_TRAP_SWORD && (item->flags & ITEM_FLAG_GRAVITY))
            return true;
    }
    return false;
}

static bool gDashJump;      // a dash by running jumps (rush): over a timed door's stretch

static bool goStraight(int32 x, int32 z, int32 radius, bool walk, int32 maxTicks = 30 * 120, bool wary = false)
{
    int32 best = distTo(x, z), since = 0;
    for (int32 i = 0; i < maxTicks; i++)
    {
        if (wary && nearestFoe(3072))
            return false;
        if (gWatchSwords && swordFalling())
            return false;
        if (gNextLevel != LVL_MAX)
            return true;    // the level's end took over
        int32 dist = distTo(x, z);
        if (dist <= radius)
            return true;
        if (dist < best - 32) {
            best = dist;
            since = 0;
        } else if (++since > 45) {
            return false;   // stuck
        }
        int16 d = int16(headingTo(x, z) - lara()->angle.y);
        if (abs(d) > ANGLE(35) && !(gDashJump && (lara()->state == Lara::STATE_RUN || lara()->state == Lara::STATE_JUMP)))
        {
            // (a rush on the run turns running; a turn that can't come within
            // 4 degrees, near enough to run and steer)
            if (!turnTo(headingTo(x, z), ANGLE(4)) && !turnTo(headingTo(x, z), ANGLE(30)))
                return false;
            continue;
        }
        uint32 k = IK_UP | (walk ? IK_L : 0);
        if (gDashJump && dist > 1800 && abs(d) <= ANGLE(8) && lara()->state == Lara::STATE_RUN) {
            k |= IK_A;  // running jumps: three fifths again as fast as a run
        }
        if (d > ANGLE(2)) {
            k |= IK_RIGHT;
        } else if (d < -ANGLE(2)) {
            k |= IK_LEFT;
        }
        step(k);
    }
    return false;
}

// The level as Lara walks it: a grid of sectors (1024 units) with their
// floors as her collision reads them, slopes and all, rooms crossed through
// their portals. A sector beside another is a walk if its floor is within a
// click, a drop if it is up to BOT_MAX_DROP lower (run off), a climb if it is
// two clicks to seven and a half higher (stood at the wall, forward and
// Action). A straight run between two points is taken where every point
// along it, and either side of it by her width, is a walk from the last.
#define BOT_MAX_DROP    2048
#define BOT_SAFE_DROP   1664       // run off, she lands below 140 a tick: no harm (more: 66 at seven clicks, 395 at 7.5)
#define BOT_MAX_HANG_DROP 3584     // hung from the edge first: her height and reach off the fall
#define BOT_MAX_CLIMB   1920
#define BOT_CELLS       16384

struct Spot
{
    Room* room;
    int32 floor;    // WALL if none
    int32 ceiling;
};

// The floor and ceiling at x, z, reached from a room at height y.
static Spot spotAt(Room* from, int32 x, int32 y, int32 z)
{
    Spot sp;
    sp.room = from->getRoom(x, y, z);
    const Sector* sector = sp.room->getSector(x, z);
    sp.floor = sector->getFloor(x, y, z);
    sp.ceiling = sector->getCeiling(x, y, z);
    return sp;
}

// What stands in her way that the floor doesn't show: the rooms' static
// meshes that collide (statues, columns, the mummy) and save crystals, as
// boxes grown by her radius.
struct Obstacle
{
    int32 minX, maxX, minY, maxY, minZ, maxZ;
    // turned (a body): x, z also inside its own box, lx/lz, about cx, cz by
    // the turn's sin and cos (0, 0: not turned)
    int32 cx, cz, s, c;
    int32 lminX, lmaxX, lminZ, lmaxZ;
};
static Obstacle gObstacles[1024];
static int32 gObstaclesCount;

// Break-away tiles still up (shaking counts: it falls whoever is on it):
// the planner never has her stand on one.
struct Trap
{
    int32 sx, sz, top;
    bool spikes;
};
static Trap gTraps[256];
static int32 gTrapsCount;
static bool gWalkSpikes;    // a walk through spikes (slow: they don't hurt), as a route asks

// Lava floors (the floor data's lava function: death on touching it), by world
// sector, the floor's height there; read once a level.
#define BOT_LAVA_SECTORS 160
static int16 gLavaTop[BOT_LAVA_SECTORS][BOT_LAVA_SECTORS];
static int32 gLavaLevel = -1;

static void lavaFind()
{
    if (gLavaLevel == int32(gLevelID))
        return;
    gLavaLevel = int32(gLevelID);
    for (int32 x = 0; x < BOT_LAVA_SECTORS; x++) {
        for (int32 z = 0; z < BOT_LAVA_SECTORS; z++) {
            gLavaTop[x][z] = int16(-32768);
        }
    }
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        const RoomInfo* info = rooms[r].info;
        for (int32 i = 0; i < info->xSectors; i++)
        {
            for (int32 j = 0; j < info->zSectors; j++)
            {
                const Sector &sc = rooms[r].sectors[i * info->zSectors + j];
                if (!sc.floorIndex || sc.roomBelow != NO_ROOM)
                    continue;
                const FloorData* fd = level.floors + sc.floorIndex;
                bool lava = false;
                for (int32 n = 0; n < 32; n++)
                {
                    uint16 cmd = *fd++;
                    int32 type = FD_FLOOR_TYPE(cmd);
                    if (type == FLOOR_TYPE_LAVA) {
                        lava = true;
                    } else if (type == FLOOR_TYPE_TRIGGER) {
                        fd++;
                        uint16 action;
                        do {
                            action = *fd++;
                            if (FD_ACTION(action) == TRIGGER_ACTION_ACTIVATE_CAMERA)
                                action = *fd++;
                        } while (!FD_END(action));
                    } else {
                        fd++;   // a portal, floor or ceiling slope: one word
                    }
                    if (FD_END(cmd))
                        break;
                }
                int32 sx = ((info->x << 8) >> 10) + i, sz = ((info->z << 8) >> 10) + j;
                if (lava && sx >= 0 && sz >= 0 && sx < BOT_LAVA_SECTORS && sz < BOT_LAVA_SECTORS) {
                    gLavaTop[sx][sz] = int16(sc.floor * 256);
                }
            }
        }
    }
}

static bool lavaAt(int32 sx, int32 sz, int32 floor)
{
    return sx >= 0 && sz >= 0 && sx < BOT_LAVA_SECTORS && sz < BOT_LAVA_SECTORS && gLavaTop[sx][sz] != -32768 &&
           abs(gLavaTop[sx][sz] - floor) < 128;
}

static bool trapAt(int32 sx, int32 sz, int32 floor)
{
    if (lavaAt(sx, sz, floor))
        return true;
    for (int32 i = 0; i < gTrapsCount; i++)
    {
        const Trap &t = gTraps[i];
        if (t.sx == sx && t.sz == sz && abs(t.top - floor) < 64 && !(t.spikes && gWalkSpikes))
            return true;
    }
    return false;
}

// One obstacle in the way of her standing at x, z on that floor.
static bool inObstacle(const Obstacle &o, int32 x, int32 floor, int32 z)
{
    if (x <= o.minX || x >= o.maxX || z <= o.minZ || z >= o.maxZ || o.maxY <= floor - LARA_HEIGHT || o.minY >= floor - 64)
        return false;
    if (!o.s && !o.c)
        return true;
    int32 dx = x - o.cx, dz = z - o.cz;
    int32 lx = (dx * o.c - dz * o.s) >> FIXED_SHIFT, lz = (dz * o.c + dx * o.s) >> FIXED_SHIFT;
    return lx > o.lminX && lx < o.lmaxX && lz > o.lminZ && lz < o.lmaxZ;
}

static void obstaclesFind()
{
    lavaFind();
    gTrapsCount = 0;
    for (int32 i = 0; i < level.itemsCount && gTrapsCount < int32(X_COUNT(gTraps)); i++)
    {
        const ItemObj* item = items + i;
        // spikes too (on the floor they stand on): never landed on
        bool spikes = item->type == ITEM_TRAP_SPIKES;
        if ((item->type != ITEM_TRAP_FLOOR || item->state > 1) && !spikes)
            continue;
        if (!item->room)
            continue;
        Trap &t = gTraps[gTrapsCount++];
        t.sx = item->pos.x >> 10;
        t.sz = item->pos.z >> 10;
        t.top = spikes ? item->pos.y : item->pos.y - 512;
        t.spikes = spikes;
    }
    // the rooms a flip map isn't showing: an alternate's slot holds whichever
    // version is off (flipMap swaps their contents), its statics aren't there
    static bool off[1024];
    memset(off, 0, sizeof(off));
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        if (rooms[r].alternateRoom != NO_ROOM && rooms[r].alternateRoom < int32(X_COUNT(off))) {
            off[rooms[r].alternateRoom] = true;
        }
    }
    gObstaclesCount = 0;
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        const Room &room = rooms[r];
        if (r < int32(X_COUNT(off)) && off[r])
            continue;
        for (int32 i = 0; i < room.info->meshesCount && gObstaclesCount < int32(X_COUNT(gObstacles)); i++)
        {
            const RoomMesh* mesh = room.data.meshes + i;
            const StaticMesh* sm = level.staticMeshes + STATIC_MESH_ID(mesh->zf);
            if (sm->flags & STATIC_MESH_FLAG_NO_COLLISION)
                continue;
            AABBi box(sm->cbox);
            boxRotateYQ(box, STATIC_MESH_QUADRANT(mesh->zf));
            int32 x = (room.info->x << 8) + (int32(mesh->xy) >> 16);
            int32 y = int32(mesh->xy) << 16 >> 16;
            int32 z = (room.info->z << 8) + (int32(mesh->zf) >> 16);
            if ((box.maxX - box.minX < 32 || box.maxZ - box.minZ < 32) && getenv("BOT_THIN") == NULL)
                continue;
            Obstacle &o = gObstacles[gObstaclesCount++] = Obstacle();
            o.minX = x + box.minX - LARA_RADIUS;
            o.maxX = x + box.maxX + LARA_RADIUS;
            o.minY = y + box.minY;
            o.maxY = y + box.maxY;
            o.minZ = z + box.minZ - LARA_RADIUS;
            o.maxZ = z + box.maxZ + LARA_RADIUS;
        }
    }
    for (int32 i = 0; i < level.itemsCount && gObstaclesCount < int32(X_COUNT(gObstacles)); i++)
    {
        const ItemObj* item = items + i;
        if (item->type != ITEM_CRYSTAL || !item->room)
            continue;
        Obstacle &o = gObstacles[gObstaclesCount++] = Obstacle();
        o.minX = item->pos.x - 160 - LARA_RADIUS;
        o.maxX = item->pos.x + 160 + LARA_RADIUS;
        o.minY = item->pos.y - 1024;
        o.maxY = item->pos.y;
        o.minZ = item->pos.z - 160 - LARA_RADIUS;
        o.maxZ = item->pos.z + 160 + LARA_RADIUS;
    }
    // Damocles swords that have come down: stuck in the floor where they fell
    for (int32 i = 0; i < level.itemsCount && gObstaclesCount < int32(X_COUNT(gObstacles)); i++)
    {
        const ItemObj* item = items + i;
        if (item->type != ITEM_TRAP_SWORD || !item->room || item->pos.y < item->roomFloor)
            continue;
        // (its blade's box turned as it lies, her radius round it)
        const AABBs &box = item->getBoundingBox(false);
        int32 s = sinRetail(item->angle.y), c = cosRetail(item->angle.y);
        Obstacle &o = gObstacles[gObstaclesCount++] = Obstacle();
        o.cx = item->pos.x;
        o.cz = item->pos.z;
        o.s = s;
        o.c = c;
        o.lminX = box.minX - LARA_RADIUS;
        o.lmaxX = box.maxX + LARA_RADIUS;
        o.lminZ = box.minZ - LARA_RADIUS;
        o.lmaxZ = box.maxZ + LARA_RADIUS;
        o.minX = item->pos.x - 323;
        o.maxX = item->pos.x + 323;
        o.minZ = item->pos.z - 323;
        o.maxZ = item->pos.z + 323;
        o.minY = item->pos.y - 1024;
        o.maxY = item->pos.y;
    }
    // the big dead: a body pushes her to the edge of its box (retail's
    // CreatureCollision), and one too long to be pushed round (the T-rex's)
    // stalls her walking into it; small ones she slides past
    for (int32 i = 0; i < level.itemsCount && gObstaclesCount < int32(X_COUNT(gObstacles)); i++)
    {
        const ItemObj* item = items + i;
        if (item->type < ITEM_WOLF || item->type > ITEM_ADAM || item->type == ITEM_SKATEBOARD || !item->room || item->health > 0)
            continue;
        const AABBs &box = item->getBoundingBox(false);
        if (X_MAX(box.maxX - box.minX, box.maxZ - box.minZ) < 1536)
            continue;
        int32 s = sinRetail(item->angle.y), c = cosRetail(item->angle.y);
        Obstacle &o = gObstacles[gObstaclesCount++] = Obstacle();
        o.cx = item->pos.x;
        o.cz = item->pos.z;
        o.s = s;
        o.c = c;
        o.lminX = box.minX - 64;
        o.lmaxX = box.maxX + 64;
        o.lminZ = box.minZ - 64;
        o.lmaxZ = box.maxZ + 64;
        o.minX = o.minZ = 0x7FFFFFFF;
        o.maxX = o.maxZ = -0x7FFFFFFF;
        for (int32 k = 0; k < 4; k++)
        {
            int32 lx = (k & 1) ? box.maxX : box.minX, lz = (k & 2) ? box.maxZ : box.minZ;
            int32 wx = item->pos.x + ((lx * c + lz * s) >> FIXED_SHIFT);
            int32 wz = item->pos.z + ((lz * c - lx * s) >> FIXED_SHIFT);
            o.minX = X_MIN(o.minX, wx - 64);
            o.maxX = X_MAX(o.maxX, wx + 64);
            o.minZ = X_MIN(o.minZ, wz - 64);
            o.maxZ = X_MAX(o.maxZ, wz + 64);
        }
        o.minY = item->pos.y + box.minY;
        o.maxY = item->pos.y + box.maxY;
        // her own spot in its box: what stops her is its body, not all its
        // box (a tail's reach), so there's room there; this plan goes without it
        if (lara() && inObstacle(o, lara()->pos.x, lara()->pos.y, lara()->pos.z)) {
            gObstaclesCount--;
        }
    }
}

// In the way of her standing at x, z on that floor.
static bool blocked(int32 x, int32 floor, int32 z)
{
    for (int32 i = 0; i < gObstaclesCount; i++)
    {
        if (inObstacle(gObstacles[i], x, floor, z))
            return true;
    }
    return false;
}

struct Cell
{
    int16 sx, sz;
    int32 floor;    // a water cell's: its water's bottom
    int32 top;      // a water cell's: its water's top (the surface, or a ceiling)
    bool water;
    bool air;       // a water cell's: air above its top (a surface to come up to)
    Room* room;
    int32 px, pz;   // where she stands in it: its middle, or a spot round what stands there
    int32 cost, from;
    int8 move;      // how it was reached from `from` (Move)
    bool done;
};

static Cell gCells[BOT_CELLS];
static int32 gCellsCount;
static int32 gCellHash[BOT_CELLS * 2];

static int32 cellX(const Cell &c)
{
    return (c.sx << 10) + 512;
}

static int32 cellZ(const Cell &c)
{
    return (c.sz << 10) + 512;
}

static int32 cellFind(int32 sx, int32 sz, int32 floor, bool add, Room* room, bool water = false)
{
    uint32 h = (uint32(sx) * 73856093u ^ uint32(sz) * 19349663u ^ uint32(floor >> 7) * 83492791u) & (BOT_CELLS * 2 - 1);
    while (gCellHash[h] >= 0)
    {
        const Cell &c = gCells[gCellHash[h]];
        if (c.sx == sx && c.sz == sz && abs(c.floor - floor) < 128 && c.water == water)
            return gCellHash[h];
        h = (h + 1) & (BOT_CELLS * 2 - 1);
    }
    if (!add || gCellsCount == BOT_CELLS)
        return -1;
    Cell &c = gCells[gCellsCount];
    c.sx = int16(sx);
    c.sz = int16(sz);
    c.floor = floor;
    c.top = floor;
    c.water = water;
    c.air = false;
    c.room = room->getRoom((sx << 10) + 512, floor - 64, (sz << 10) + 512);    // the room she stands in there
    c.px = (sx << 10) + 512;
    c.pz = (sz << 10) + 512;
    c.cost = 0x7FFFFFFF;
    c.from = -1;
    c.move = -1;
    c.done = false;
    gCellHash[h] = gCellsCount;
    return gCellsCount++;
}

enum Move { MOVE_WALK, MOVE_DROP, MOVE_HANG_DROP, MOVE_CLIMB, MOVE_JUMP, MOVE_WATER_IN, MOVE_SWIM, MOVE_WATER_OUT, MOVE_NONE };

// A slope too steep to stand on: the floor's slant there more than two clicks
// a sector either way, as Lara slides (her collision reads the same slant).
static bool steepAt(Room* room, int32 x, int32 y, int32 z)
{
    Room* r = room->getRoom(x, y, z);
    if (r->getSector(x, z)->getFloor(x, y, z) == WALL)
        return false;
    return abs(FD_SLANT_X(gLastFloorSlant)) > 2 || abs(FD_SLANT_Z(gLastFloorSlant)) > 2;
}

// How Lara gets from a's sector to its neighbour at b's: b filled in. Onto a
// steep slope is a drop (she slides down it), never up one.
static Move moveBetweenFlat(const Cell &a, int32 dx, int32 dz, Spot &b);

static Move moveBetween(const Cell &a, int32 dx, int32 dz, Spot &b)
{
    Move m = moveBetweenFlat(a, dx, dz, b);
    if (m == MOVE_WALK || m == MOVE_CLIMB)
    {
        int32 nx = (a.sx << 10) + 512 + dx * 1024, nz = (a.sz << 10) + 512 + dz * 1024;
        if (steepAt(b.room, nx, b.floor - 640, nz))
            return (m == MOVE_WALK && b.floor >= a.floor - 64) ? MOVE_DROP : MOVE_NONE;
    }
    return m;
}

static Move moveBetweenFlat(const Cell &a, int32 dx, int32 dz, Spot &b)
{
    int32 cx = (a.sx << 10) + 512, cz = (a.sz << 10) + 512;
    int32 nx = cx + dx * 1024, nz = cz + dz * 1024;
    int32 y = a.floor - 640;     // above a bridge up to 2.5 clicks higher, so its floor is seen
    // the side between them first: a wall there or a step not seen at the centres
    Spot side = spotAt(a.room, cx + dx * 448, y, cz + dz * 448);
    if (side.floor == WALL)
        return MOVE_NONE;
    Spot edge = spotAt(side.room, cx + dx * 576, y, cz + dz * 576);
    b = spotAt(edge.room, nx, y, nz);
    if (edge.floor == WALL || b.floor == WALL)
        return MOVE_NONE;
    if (b.floor - b.ceiling < LARA_HEIGHT)
        return MOVE_NONE;
    int32 up = a.floor - X_MIN(b.floor, edge.floor);   // > 0: higher
    int32 down = b.floor - a.floor;
    if (abs(side.floor - a.floor) <= 256 && abs(edge.floor - side.floor) <= 256 && abs(b.floor - edge.floor) <= 256)
        return MOVE_WALK;
    if (up > 256 && up <= BOT_MAX_CLIMB && abs(b.floor - edge.floor) <= 256 && b.floor - b.ceiling >= LARA_HEIGHT)
    {
        int32 ex = cx + dx * 544, ez = cz + dz * 544;
        Spot l = spotAt(edge.room, ex + dz * 72, y - 2048, ez + dx * 72);
        Spot r = spotAt(edge.room, ex - dz * 72, y - 2048, ez - dx * 72);
        if (l.floor != WALL && r.floor != WALL && abs(l.floor - r.floor) < LARA_HANG_SLANT)
            return MOVE_CLIMB;
        return MOVE_NONE;
    }
    // the wall a little past the sides (a rock's lip): her floor runs on, the
    // higher one seen a third of a sector into the neighbour
    if (abs(side.floor - a.floor) <= 256 && abs(edge.floor - side.floor) <= 256 && b.floor < a.floor - 256 &&
        a.floor - b.floor <= BOT_MAX_CLIMB && b.floor - b.ceiling >= LARA_HEIGHT)
    {
        Spot far = spotAt(edge.room, cx + dx * 832, y, cz + dz * 832);
        if (far.floor != WALL && abs(b.floor - far.floor) <= 256)
        {
            int32 ex = cx + dx * 800, ez = cz + dz * 800;
            Spot l = spotAt(far.room, ex + dz * 72, y - 2048, ez + dx * 72);
            Spot r = spotAt(far.room, ex - dz * 72, y - 2048, ez - dx * 72);
            if (l.floor != WALL && r.floor != WALL && abs(l.floor - r.floor) < LARA_HANG_SLANT)
                return MOVE_CLIMB;
        }
    }
    // a floor under water is no floor to drop onto (waterMoves: into the water)
    if (ROOM_FLAG_WATER(b.room->getRoom(nx, b.floor - 32, nz)->info->flags))
        return MOVE_NONE;
    // a fall that would hurt from a level edge is hung from first
    bool level = abs(side.floor - a.floor) <= 64;
    if (down > BOT_SAFE_DROP && down <= BOT_MAX_HANG_DROP && level && edge.floor >= side.floor - 256)
        return MOVE_HANG_DROP;
    if (down > 256 && down <= BOT_MAX_DROP && edge.floor >= side.floor - 256)
        return MOVE_DROP;
    return MOVE_NONE;
}

// A climb onto a floor above the neighbour's, seen from above (a bridge, a
// ledge over open floor): the highest floor there within reach, level across
// its edge, with room to stand on; b filled in.
static bool climbBetween(const Cell &a, int32 dx, int32 dz, const Spot &low, Spot &b)
{
    int32 cx = (a.sx << 10) + 512, cz = (a.sz << 10) + 512;
    int32 y = a.floor - 640;     // above a bridge up to 2.5 clicks higher, so its floor is seen
    Spot side = spotAt(a.room, cx + dx * 448, y, cz + dz * 448);
    if (side.floor == WALL || abs(side.floor - a.floor) > 64)
        return false;
    int32 high = a.floor - BOT_MAX_CLIMB - 64;
    Spot over = spotAt(a.room, cx + dx * 448, high, cz + dz * 448);
    if (abs(over.floor - a.floor) > 64)
        return false;   // something over her at the edge (under a bridge): no wall to climb
    Spot hs = spotAt(over.room, cx + dx * 576, high, cz + dz * 576);
    if (hs.floor == WALL)
        return false;
    b = spotAt(hs.room, cx + dx * 1024, high, cz + dz * 1024);
    if (b.floor == WALL || b.floor > a.floor - 384 || b.floor < a.floor - BOT_MAX_CLIMB)
        return false;
    if (low.floor != WALL && b.floor >= low.floor - 256 && low.floor > a.floor - 384)
        return false;   // the same floor the low look sees: moveBetween's (a step up of 1.5 clicks is a climb)
    if (abs(hs.floor - b.floor) > 256 || b.floor - b.ceiling < LARA_HEIGHT)
        return false;
    int32 ex = cx + dx * 544, ez = cz + dz * 544;
    Spot l = spotAt(hs.room, ex + dz * 72, high, ez + dx * 72);
    Spot r = spotAt(hs.room, ex - dz * 72, high, ez - dx * 72);
    return l.floor != WALL && r.floor != WALL && abs(l.floor - r.floor) < LARA_HANG_SLANT;
}

// The stretch of water at x, y, z, reached from a room at height y: its
// bottom, its top (up through the water rooms above), and whether there's air
// over that top. False if there's no water there.
struct WaterCol
{
    Room* room;
    int32 top, bottom;
    bool air;
};

static bool waterAt(Room* from, int32 x, int32 y, int32 z, WaterCol &w)
{
    Room* room = from->getRoom(x, y, z);
    if (!ROOM_FLAG_WATER(room->info->flags))
        return false;
    const Sector* sector = room->getSector(x, z);
    if (sector->floor == NO_FLOOR)
        return false;
    w.room = room;
    w.bottom = sector->getFloor(x, y, z);
    Room* r = room;
    const Sector* sc = sector;
    while (sc->roomAbove != NO_ROOM && ROOM_FLAG_WATER(rooms[sc->roomAbove].info->flags))
    {
        r = rooms + sc->roomAbove;
        sc = r->getSector(x, z);
    }
    w.top = sc->ceiling << 8;
    w.air = sc->roomAbove != NO_ROOM;
    // a shut trapdoor over it (its own sector and the one ahead) is a lid, not air
    for (int32 i = 0; w.air && i < level.itemsCount; i++)
    {
        const ItemObj* item = items + i;
        if ((item->type == ITEM_TRAP_DOOR_1 || item->type == ITEM_TRAP_DOOR_2) && item->room &&
            item->state == 0 && item->getTrapDoorFloor(x, z) != WALL && abs(item->pos.y - w.top) < 512) {
            w.air = false;
        }
    }
    return w.bottom - w.top >= 400;
}

// The argument of that action in the trigger on the floor there; -1 if it
// has none.
static int32 triggerArg(Room* from, int32 x, int32 y, int32 z, int32 what)
{
    Room* room = from->getRoom(x, y, z);
    room->getSector(x, z)->getFloor(x, y, z);
    const FloorData* fd = gLastFloorData;
    if (!fd)
        return -1;
    if (FD_FLOOR_TYPE(*fd) == FLOOR_TYPE_LAVA)
    {
        if (FD_END(*fd))
            return -1;
        fd++;
    }
    uint16 cmd = *fd++;
    fd++;   // timer and mask
    if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH || FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_KEY ||
        FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_PICKUP) {
        fd++;
    }
    for (int32 i = 0; i < 16; i++)
    {
        uint16 action = *fd++;
        if (FD_ACTION(action) == what)
            return FD_ARGS(action);
        if (FD_ACTION(action) == TRIGGER_ACTION_ACTIVATE_CAMERA) {
            action = *fd++;     // the camera's own word ends the list if any does
        }
        if (FD_END(action))
            break;
    }
    return -1;
}

// A current not with her way into the water at x, z (heading dx, dz): a
// flow trigger on its floor carries her to its sink (a stream over its
// falls), so she swims only the way it goes (within 60 degrees of its sink),
// never across or against it.
static bool againstFlow(Room* from, int32 x, int32 y, int32 z, int32 dx, int32 dz)
{
    int32 sink = triggerArg(from, x, y, z, TRIGGER_ACTION_FLOW);
    if (sink < 0 || getenv("BOT_NOFLOW"))
        return false;
    const FixedCamera &cam = level.cameras[sink];
    double vx = cam.pos.x - x, vz = cam.pos.z - z;
    return vx * dx + vz * dz <= 0.5 * sqrt(vx * vx + vz * vz);
}

// moves that failed when tried, left out of the next plan (walks and ways
// into the water apart from the rest: a climb that failed leaves the walk
// that way open)
struct Blocked
{
    int16 sx, sz, dx, dz;
    bool walk, water;
};
static Blocked gBlocked[64];
static int32 gBlockedCount;

static bool isBlocked(const Cell &a, int32 dx, int32 dz, bool walk = false, bool water = false)
{
    for (int32 i = 0; i < gBlockedCount; i++)
    {
        const Blocked &b = gBlocked[i];
        if (b.sx == a.sx && b.sz == a.sz && b.dx == dx && b.dz == dz && b.walk == walk && b.water == water)
            return true;
    }
    return false;
}

// spots beside something in a sector's middle where a climb up failed (too
// near a wall to pull up), left out of the next plan
static int32 gFailedX[16], gFailedZ[16], gFailedCount;

static bool failedSpot(int32 x, int32 z)
{
    for (int32 i = 0; i < gFailedCount; i++)
    {
        if (abs(gFailedX[i] - x) < 32 && abs(gFailedZ[i] - z) < 32)
            return true;
    }
    return false;
}

static void block(const Cell &a, int32 dx, int32 dz, bool walk = false, bool water = false)
{
    if (gBlockedCount < int32(X_COUNT(gBlocked)))
    {
        Blocked &b = gBlocked[gBlockedCount++];
        b.sx = a.sx;
        b.sz = a.sz;
        b.dx = int16(dx);
        b.dz = int16(dz);
        b.walk = walk;
        b.water = water;
    }
}

static const int32 kDirX[4] = { 1, -1, 0, 0 };
static const int32 kDirZ[4] = { 0, 0, 1, -1 };
// jumps: along the grid, then diagonally
static const int32 kJumpX[8] = { 1, -1, 0, 0, 1, 1, -1, -1 };
static const int32 kJumpZ[8] = { 0, 0, 1, -1, 1, -1, 1, -1 };

// A jump from a's sector across `gap` sectors of pit (open above her) onto
// the sector beyond, along the grid or diagonally: b filled in. Along the
// grid the far floor can be up to five clicks higher (grabbed and pulled up
// onto) or lower; diagonally no more than a click higher, with the two
// sectors beside every corner she crosses open and no higher than either
// end. `high`: the far floor looked for from five and a half clicks up, as a
// ledge over open floor is seen (from below, its underside is a ceiling).
static bool jumpBetween(const Cell &a, int32 dx, int32 dz, int32 gap, Spot &b, bool high = false)
{
    int32 cx = (a.sx << 10) + 512, cz = (a.sz << 10) + 512;
    int32 y = a.floor - 640;     // above a bridge up to 2.5 clicks higher, so its floor is seen
    Room* way[6];                // the room of each sector along the way
    way[0] = a.room;
    if (gap > 5 || (dx && dz && gap > 2))
        return false;
    Spot side = spotAt(a.room, cx + dx * 448, y, cz + dz * 448);
    if (side.floor == WALL || abs(side.floor - a.floor) > 256)
        return false;
    // break-away tiles level with her first (run across: along the grid,
    // two at most), then no more than three sectors of pit (two diagonally)
    Room* room = side.room;
    int32 tiles = 0;
    for (int32 g = 1; g <= gap; g++)
    {
        Spot mid = spotAt(room, cx + dx * 1024 * g, y, cz + dz * 1024 * g);
        if (mid.floor == WALL || mid.ceiling > a.floor - 1280)
            return false;
        if (mid.floor >= a.floor - 64 && mid.floor <= a.floor + 64 && trapAt(a.sx + dx * g, a.sz + dz * g, mid.floor) &&
            tiles == g - 1 && tiles < 2 && !(dx && dz)) {
            tiles++;
        } else if (mid.floor <= a.floor + 512) {
            return false;
        }
        room = way[g] = mid.room;
    }
    if (gap - tiles > 3 || (dx && dz && gap > 2))
        return false;
    if (high)
    {
        int32 yh = a.floor - 1408;
        room = spotAt(a.room, cx, yh, cz).room;
        for (int32 g = 1; g <= gap; g++)
        {
            Spot mid = spotAt(room, cx + dx * 1024 * g, yh, cz + dz * 1024 * g);
            if (mid.floor == WALL)
                return false;
            room = mid.room;
        }
        b = spotAt(room, cx + dx * 1024 * (gap + 1), yh, cz + dz * 1024 * (gap + 1));
    } else {
        b = spotAt(room, cx + dx * 1024 * (gap + 1), y, cz + dz * 1024 * (gap + 1));
    }
    if (b.floor == WALL || b.floor < a.floor - 1280 || b.floor > a.floor + 1280 || b.floor - b.ceiling < LARA_HEIGHT)
        return false;
    if (dx && dz)
    {
        if (b.floor < a.floor - 256)
            return false;
        int32 top = X_MIN(a.floor, b.floor);
        for (int32 k = 0; k <= gap; k++)
        {
            for (int32 s = 0; s < 2; s++)
            {
                int32 nx = cx + dx * 1024 * (k + (s == 0)), nz = cz + dz * 1024 * (k + (s == 1));
                Spot n = spotAt(way[k], nx, y, nz);
                if (n.floor == WALL || n.floor < top - 64 || n.ceiling > top - LARA_HEIGHT - 256)
                    return false;
            }
        }
    }
    return true;
}

static void reach(int32 c, int32 n, int32 cost, Move m)
{
    if (n < 0 || gCells[n].done)
        return;
    if (gCells[c].cost + cost < gCells[n].cost)
    {
        gCells[n].cost = gCells[c].cost + cost;
        gCells[n].from = c;
        gCells[n].move = int8(m);
    }
}

// From a land cell into water beside it (a surface below her feet, up to
// four sectors down); from a water cell on along the water (a stretch beside
// it meeting this one by half a sector of height), or out onto a floor up
// to two clicks over the surface. True if c is a water cell (no land moves).
// A stretch of water's roof and bed where it meets the next sector: a sloping
// tunnel's, its slopes' own heights there (its middle's can miss the next
// sector's altogether); open above, its surface.
static void waterEdge(Room* from, int32 x, int32 y, int32 z, int32 top, int32 &edgeTop, int32 &edgeBottom)
{
    Room* r = from->getRoom(x, y, z);
    const Sector* sc = r->getSector(x, z);
    edgeBottom = sc->getFloor(x, y, z);
    edgeTop = (sc->roomAbove != NO_ROOM && ROOM_FLAG_WATER(rooms[sc->roomAbove].info->flags)) ? top : sc->getCeiling(x, y, z);
}

static bool waterMoves(int32 c, int32 gsx, int32 gsz)
{
    const Cell a = gCells[c];
    int32 cx = (a.sx << 10) + 512, cz = (a.sz << 10) + 512;
    for (int32 d = 0; d < 4; d++)
    {
        int32 dx = kDirX[d], dz = kDirZ[d];
        int32 nsx = a.sx + dx, nsz = a.sz + dz;
        int32 nx = cx + dx * 1024, nz = cz + dz * 1024;
        if (!a.water)
        {
            WaterCol w;
            Spot side = spotAt(a.room, cx + dx * 448, a.floor - 256, cz + dz * 448);
            if (side.floor == WALL)
                continue;
            // water below her feet there: looked for a click at a time down to four sectors
            bool wet = false;
            for (int32 y = a.floor + 128; y <= a.floor + 4096 && !wet; y += 256) {
                wet = waterAt(side.room, nx, y, nz, w);
            }
            if (!wet || !w.air || isBlocked(a, dx, dz, false, true))
                continue;
            if (w.top < a.floor - 64 || w.top > a.floor + 4096 || againstFlow(w.room, nx, w.bottom - 64, nz, dx, dz))
                continue;
            // room to run in over it, not under a rock that hangs low over the water
            Spot over = spotAt(side.room, nx, a.floor - 256, nz);
            if (over.ceiling != WALL && over.ceiling > a.floor - LARA_HEIGHT)
                continue;
            int32 n = cellFind(nsx, nsz, w.bottom, true, w.room, true);
            if (n >= 0) {
                gCells[n].top = w.top;
                gCells[n].air = w.air;
            }
            reach(c, n, 2048, MOVE_WATER_IN);
            continue;
        }
        // on through the water: the neighbour's stretch looked for at heights down this one
        // (every stretch down the neighbour's column: a tunnel can run under a hall),
        // and a little below it (a tunnel sloping down)
        for (int32 y = a.top + 200; y < a.floor + 128; y += 256)
        {
            Spot side = spotAt(a.room, cx + dx * 448, X_MIN(y, a.floor - 64), cz + dz * 448);
            if (side.floor == WALL)
                continue;
            WaterCol w;
            if (!waterAt(side.room, nx, y, nz, w))
                continue;
            int32 lo = X_MAX(w.top, a.top), hi = X_MIN(w.bottom, a.floor);
            y = X_MAX(y, w.bottom - 256);   // on below this stretch
            if (hi - lo < 300)
            {
                // room to swim through where they meet (a sloping tunnel
                // overlaps by less than its height middle to middle)
                int32 aTop, aBottom, wTop, wBottom;
                waterEdge(a.room, cx + dx * 500, (a.top + a.floor) / 2, cz + dz * 500, a.top, aTop, aBottom);
                waterEdge(w.room, cx + dx * 524, (w.top + w.bottom) / 2, cz + dz * 524, w.top, wTop, wBottom);
                lo = X_MAX(aTop, wTop);
                hi = X_MIN(aBottom, wBottom);
            }
            if (hi - lo < 300 || againstFlow(w.room, nx, w.bottom - 64, nz, dx, dz))
                continue;
            int32 n = cellFind(nsx, nsz, w.bottom, true, w.room, true);
            if (n >= 0) {
                gCells[n].top = w.top;
                gCells[n].air = w.air;
            }
            reach(c, n, 1024, MOVE_SWIM);
        }
        // out onto a floor beside the surface
        if (a.air)
        {
            // looked for from the room over the surface (a shaft up from a
            // tunnel opens into a room the water's own room doesn't reach)
            Room* air = a.room->getRoom(cx, a.top - 64, cz);
            Spot b = spotAt(air, nx, a.top - 640, nz);
            Spot edge = spotAt(air, cx + dx * 576, a.top - 640, cz + dz * 576);
            if (b.floor != WALL && edge.floor != WALL && !ROOM_FLAG_WATER(b.room->info->flags) &&
                b.floor >= a.top - 512 && b.floor <= a.top + 100 && b.floor - b.ceiling >= LARA_HEIGHT &&
                !blocked(nx, b.floor, nz) && !trapAt(nsx, nsz, b.floor)) {
                reach(c, cellFind(nsx, nsz, b.floor, true, b.room), 2048, MOVE_WATER_OUT);
            }
        }
    }
    return a.water;
}

// The sectors from Lara's to the one holding x, z in a room, the cheapest way
// (walks by their length, drops and climbs dearer); none: 0.
// A goal in the water: its height (NO_GOAL_Y: a goal on a floor).
#define NO_GOAL_Y (-0x7FFFFFFF)
static int32 gGoalY = NO_GOAL_Y;
static int32 gGoalFloorY = NO_GOAL_Y;   // a goal on a floor at this height (a bridge, a ledge over a floor); none: the room's middle's
static bool gGoalAir;   // the goal: the nearest water with air over it

// Nothing standing on the line between two spots (looked at every eighth).
static bool lineClear(int32 x0, int32 z0, int32 x1, int32 z1, int32 floor)
{
    for (int32 t = 1; t < 8; t++)
    {
        if (blocked(x0 + (x1 - x0) * t / 8, floor, z0 + (z1 - z0) * t / 8))
            return false;
    }
    return true;
}

static const int8 kAround[8][2] = { { 1, 1 }, { 1, -1 }, { -1, 1 }, { -1, -1 }, { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } };

static int32 sectorPath(int32 roomIndex, int32 x, int32 z, int32* path, int32 maxLen)
{
    Lara* l = lara();
    Room* goalRoom = rooms + roomIndex;
    Spot goal = spotAt(goalRoom, x, gGoalFloorY != NO_GOAL_Y ? gGoalFloorY - 128 : (goalRoom->info->yTop + goalRoom->info->yBottom) / 2, z);
    WaterCol gw;
    bool waterGoal = gGoalY != NO_GOAL_Y && waterAt(goalRoom, x, gGoalY, z, gw);
    gCellsCount = 0;
    for (int32 i = 0; i < BOT_CELLS * 2; i++) {
        gCellHash[i] = -1;
    }
    int32 start;
    WaterCol sw;
    if (l->waterState != WATER_STATE_ABOVE && waterAt(l->room, l->pos.x, l->pos.y, l->pos.z, sw))
    {
        start = cellFind(l->pos.x >> 10, l->pos.z >> 10, sw.bottom, true, sw.room, true);
        gCells[start].top = sw.top;
        gCells[start].air = sw.air;
    } else {
        start = cellFind(l->pos.x >> 10, l->pos.z >> 10, l->pos.y, true, l->room);
    }
    // (a static in the middle of the sector she starts in: from her own spot)
    if (blocked(gCells[start].px, gCells[start].floor, gCells[start].pz))
    {
        gCells[start].px = l->pos.x;
        gCells[start].pz = l->pos.z;
    }
    gCells[start].cost = 0;
    int32 gsx = x >> 10, gsz = z >> 10, found = -1;
    while (1)
    {
        int32 c = -1, best = 0x7FFFFFFF;
        for (int32 i = 0; i < gCellsCount; i++)
        {
            const Cell &cl = gCells[i];
            if (cl.done || cl.cost == 0x7FFFFFFF)
                continue;
            int32 f = cl.cost + (gGoalAir ? 0 : (abs(cl.sx - gsx) + abs(cl.sz - gsz)) * 1024);
            if (f < best) {
                best = f;
                c = i;
            }
        }
        if (c < 0)
            break;
        gCells[c].done = true;
        bool atGoal = waterGoal ? (gCells[c].water && abs(gCells[c].floor - gw.bottom) < 128)
                                : (abs(gCells[c].floor - goal.floor) < 384 && !gCells[c].water);
        if (gGoalAir ? (gCells[c].water && gCells[c].air) : (gCells[c].sx == gsx && gCells[c].sz == gsz && atGoal)) {
            found = c;
            break;
        }
        if (waterMoves(c, gsx, gsz))
            continue;
        // stood off its middle (something stands there): walks on only, and
        // drops run off from there along a clear line (a save crystal on a
        // block)
        bool offMiddle = gCells[c].cost != 0 && (gCells[c].px != cellX(gCells[c]) || gCells[c].pz != cellZ(gCells[c]));
        for (int32 d = 0; d < 4; d++)
        {
            for (int32 look = 0; look < 2; look++)
            {
                Spot low, b;
                Move m = moveBetween(gCells[c], kDirX[d], kDirZ[d], low);
                b = low;
                if (look == 1)
                {
                    if (!climbBetween(gCells[c], kDirX[d], kDirZ[d], low, b))
                        continue;
                    m = MOVE_CLIMB;
                }
                if (m == MOVE_NONE || isBlocked(gCells[c], kDirX[d], kDirZ[d], m == MOVE_WALK))
                    continue;
                if (offMiddle && m == MOVE_DROP)
                {
                    const Cell &a = gCells[c];
                    int32 toEdge = kDirX[d] ? (kDirX[d] > 0 ? ((a.sx + 1) << 10) - a.px : a.px - (a.sx << 10))
                                            : (kDirZ[d] > 0 ? ((a.sz + 1) << 10) - a.pz : a.pz - (a.sz << 10));
                    bool clearRun = true;
                    for (int32 t = 64; t < toEdge && clearRun; t += 64) {
                        clearRun = !blocked(a.px + kDirX[d] * t, a.floor, a.pz + kDirZ[d] * t);
                    }
                    if (!clearRun)
                        continue;
                } else if (m != MOVE_WALK && m != MOVE_CLIMB && offMiddle) {
                    continue;
                }
                int32 nsx = gCells[c].sx + kDirX[d], nsz = gCells[c].sz + kDirZ[d];
                bool goalCell = nsx == gsx && nsz == gsz;
                if (trapAt(nsx, nsz, b.floor) && !goalCell)
                    continue;
                // where she'd stand in it: its middle, with no wall of a static
                // between (a bridge's rail); walked into, a spot round what
                // stands in its middle if that's the way (a save crystal in a
                // corridor's turn); climbed onto, a spot along the edge beside
                // it (a statue in an alcove)
                const Cell &a = gCells[c];
                int32 lineFloor = X_MIN(b.floor, a.floor);
                int32 px = (nsx << 10) + 512, pz = (nsz << 10) + 512;
                bool clear = !blocked(px, b.floor, pz) && (m == MOVE_CLIMB || lineClear(a.px, a.pz, px, pz, lineFloor));
                for (int32 k = 0; k < 8 && !clear && m == MOVE_WALK; k++)
                {
                    px = (nsx << 10) + 512 + kAround[k][0] * 320;
                    pz = (nsz << 10) + 512 + kAround[k][1] * 320;
                    Spot sp = spotAt(b.room, px, b.floor - 256, pz);
                    clear = sp.floor != WALL && abs(sp.floor - b.floor) < 192 && sp.floor - sp.ceiling >= LARA_HEIGHT &&
                            !blocked(px, b.floor, pz) && lineClear(a.px, a.pz, px, pz, lineFloor);
                }
                // (the side of it the goal is on first, if it's the goal's sector)
                static const int32 kAlong[6] = { 320, -320, 360, -360, 400, -400 };
                int32 side = 1;
                if (goalCell && (kDirZ[d] ? x - ((nsx << 10) + 512) : z - ((nsz << 10) + 512)) < 0) {
                    side = -1;
                }
                for (int32 k = 0; k < 6 && !clear && m == MOVE_CLIMB; k++)
                {
                    px = (nsx << 10) + 512 + abs(kDirZ[d]) * kAlong[k] * side;
                    pz = (nsz << 10) + 512 + abs(kDirX[d]) * kAlong[k] * side;
                    Spot sp = spotAt(b.room, px, b.floor - 256, pz);
                    clear = sp.floor != WALL && abs(sp.floor - b.floor) < 192 && sp.floor - sp.ceiling >= LARA_HEIGHT &&
                            !blocked(px, b.floor, pz) && !failedSpot(px, pz);
                }
                if (!clear)
                {
                    if (!goalCell)
                        continue;
                    px = (nsx << 10) + 512;
                    pz = (nsz << 10) + 512;
                }
                // a climb from beside something in her sector's middle: the
                // spot she jumps from (climbAt's, short of the edge) clear of it
                if (offMiddle && m == MOVE_CLIMB)
                {
                    int32 along = (px - ((nsx << 10) + 512)) * abs(kDirZ[d]) + (pz - ((nsz << 10) + 512)) * abs(kDirX[d]);
                    int32 jx = cellX(a) + kDirX[d] * (512 - 200) + abs(kDirZ[d]) * along;
                    int32 jz = cellZ(a) + kDirZ[d] * (512 - 200) + abs(kDirX[d]) * along;
                    if (blocked(jx, a.floor, jz))
                        continue;
                }
                int32 n = cellFind(nsx, nsz, b.floor, true, b.room);
                if (n < 0 || gCells[n].done)
                    continue;
                // (a drop or a climb from beside something in her sector's
                // middle only where there's no other way: it's a squeeze)
                int32 cost = gCells[c].cost + 1024 + ((offMiddle && m != MOVE_WALK) ? 16384 : 0);
                if (m == MOVE_DROP) {
                    cost += 2048 + (b.floor - gCells[c].floor) + (b.floor - gCells[c].floor > BOT_SAFE_DROP ? 16384 : 0);
                } else if (m == MOVE_HANG_DROP) {
                    cost += 4096 + (b.floor - gCells[c].floor);
                } else if (m == MOVE_CLIMB) {
                    cost += 2048 + (gCells[c].floor - b.floor) * 2;
                }
                if (cost < gCells[n].cost) {
                    gCells[n].cost = cost;
                    gCells[n].from = c;
                    gCells[n].move = int8(m);
                    gCells[n].px = px;
                    gCells[n].pz = pz;
                }
            }
        }
        for (int32 d = 0; d < 8 && !offMiddle; d++)
        {
            for (int32 gap = 1; gap <= 5; gap++)
            {
                int32 lowFloor = WALL;
                for (int32 look = 0; look < 2; look++)
                {
                Spot b;
                if (!jumpBetween(gCells[c], kJumpX[d], kJumpZ[d], gap, b, look == 1) ||
                    isBlocked(gCells[c], kJumpX[d] * (gap + 1), kJumpZ[d] * (gap + 1)))
                    continue;
                if (look == 0) {
                    lowFloor = b.floor;
                } else if (abs(b.floor - lowFloor) < 128) {
                    continue;   // the same floor both looks see
                }
                int32 jsx = gCells[c].sx + kJumpX[d] * (gap + 1), jsz = gCells[c].sz + kJumpZ[d] * (gap + 1);
                if (trapAt(jsx, jsz, b.floor) && !(jsx == gsx && jsz == gsz))
                    continue;
                // landed in its middle, or (something standing there: a save
                // crystal) along the grid at its near edge, walked on from there
                int32 px = (jsx << 10) + 512, pz = (jsz << 10) + 512;
                if (blocked(px, b.floor, pz))
                {
                    if (kJumpX[d] && kJumpZ[d])
                        continue;
                    px -= kJumpX[d] * 384;
                    pz -= kJumpZ[d] * 384;
                    if (blocked(px, b.floor, pz))
                        continue;
                }
                int32 n = cellFind(jsx, jsz, b.floor, true, b.room);
                if (n < 0 || gCells[n].done)
                    continue;
                // a jump takes as long as a run of eight sectors or so (the run-up, the
                // landing); onto the edge beside something only where there's no other way
                int32 cost = gCells[c].cost + 8192 + gap * ((kJumpX[d] && kJumpZ[d]) ? 1448 : 1024) +
                             ((px != cellX(gCells[c]) + kJumpX[d] * (gap + 1) * 1024 || pz != cellZ(gCells[c]) + kJumpZ[d] * (gap + 1) * 1024) ? 16384 : 0);
                if (cost < gCells[n].cost) {
                    gCells[n].cost = cost;
                    gCells[n].from = c;
                    gCells[n].move = MOVE_JUMP;
                    gCells[n].px = px;
                    gCells[n].pz = pz;
                }
                }
            }
        }
    }
    static bool plan = getenv("BOT_PLAN") != NULL;
    if (plan) {
        printf("  plan: %d cells looked at, %s\n", gCellsCount, found < 0 ? "no way" : "a way");
    }
    if (found < 0)
    {
        if (plan && getenv("BOT_PLAN")[0] == '2')
        {
            for (int32 i = 0; i < gCellsCount; i++) {
                printf("    seen %d,%d floor %d room %d%s cost %d", gCells[i].sx << 10, gCells[i].sz << 10, gCells[i].floor,
                       int32(gCells[i].room - rooms), gCells[i].water ? " water" : "", gCells[i].cost);
                if (gCells[i].water) {
                    printf(" top %d%s", gCells[i].top, gCells[i].air ? " air" : "");
                }
                printf("\n");
            }
        }
        return 0;
    }
    int32 len = 0;
    for (int32 c = found; c >= 0; c = gCells[c].from) {
        len++;
    }
    if (plan) {
        for (int32 c = found; c >= 0; c = gCells[c].from) {
            printf("    %d,%d floor %d room %d move %d", gCells[c].sx << 10, gCells[c].sz << 10, gCells[c].floor,
                   int32(gCells[c].room - rooms), gCells[c].move);
            if (gCells[c].px != cellX(gCells[c]) || gCells[c].pz != cellZ(gCells[c])) {
                printf(" (stood at %d,%d)", gCells[c].px, gCells[c].pz);
            }
            printf("\n");
        }
    }
    if (len > maxLen)
        return 0;
    for (int32 i = len - 1, c = found; i >= 0; i--, c = gCells[c].from) {
        path[i] = c;
    }
    return len;
}

// A straight walk from Lara to x, z: every 64 units along it, and her width
// either side, a walk from the point before.
static bool clearWalk(int32 x, int32 z)
{
    Lara* l = lara();
    int32 dx = x - l->pos.x, dz = z - l->pos.z;
    int32 len = int32(sqrt(double(dx) * dx + double(dz) * dz));
    if (len < 64)
        return true;
    int32 px = -dz * 128 / len, pz = dx * 128 / len;     // her width, across the way
    for (int32 side = -1; side <= 1; side++)
    {
        Room* room = l->room;
        int32 floor = l->pos.y;
        for (int32 t = 64; t <= len; t += 64)
        {
            int32 sx = l->pos.x + dx * t / len + px * side, sz = l->pos.z + dz * t / len + pz * side;
            Spot sp = spotAt(room, sx, floor - 256, sz);
            if (sp.floor == WALL || abs(sp.floor - floor) > 192 || sp.floor - sp.ceiling < LARA_HEIGHT)
                return false;
            if ((side == 0 && blocked(sx, sp.floor, sz)) || trapAt(sx >> 10, sz >> 10, sp.floor))
                return false;
            room = sp.room;
            floor = sp.floor;
        }
    }
    return true;
}

// Up onto the sector beyond the side at x, z (heading across it): stood square
// at the wall, forward and Action held, as a player climbs (two or three
// clicks) or jumps up, grabs and pulls up (to seven and a half); or, at a
// ledge over open floor, walked to the edge first.
// Straight to x, z, round an obstacle in the way (a save crystal in a narrow
// passage): first aside, as far as there's floor, then on.
static bool goStraightAround(int32 x, int32 z, int32 radius, bool walk)
{
    const Lara* l = lara();
    int32 dx = x - l->pos.x, dz = z - l->pos.z;
    int32 len = int32(sqrt(double(dx) * dx + double(dz) * dz));
    bool hit = false;
    for (int32 t = 64; t < len && !hit; t += 64) {
        hit = blocked(l->pos.x + dx * t / len, l->pos.y, l->pos.z + dz * t / len);
    }
    if (hit && len > 0)
    {
        // aside on whichever side has floor level with hers, then on past it
        for (int32 side = -1; side <= 1; side += 2)
        {
            int32 px = l->pos.x - dz * 400 * side / len, pz = l->pos.z + dx * 400 * side / len;
            Spot sp = spotAt(l->room, px, l->pos.y - 256, pz);
            if (sp.floor == WALL || abs(sp.floor - l->pos.y) > 128 || blocked(px, sp.floor, pz))
                continue;
            if (goStraight(px, pz, 64, true) && settle() && goStraight(x - dz * 400 * side / len, z + dx * 400 * side / len, 96, true))
                break;
        }
    }
    return goStraight(x, z, radius, walk);
}

static void holster();

static bool climbAt(int16 heading, int32 x, int32 z, int32 floor)
{
    int32 bx = x - (sinRetail(heading) * 200 >> FIXED_SHIFT);
    int32 bz = z - (cosRetail(heading) * 200 >> FIXED_SHIFT);
    if (!goStraightAround(bx, bz, 64, true) || !settle() || !turnTo(heading, ANGLE(2))) {
        fail("couldn't stand at the climb");
        return false;
    }
    if (lara()->extraL->weaponState != WEAPON_STATE_FREE) {
        holster();  // no climb or grab with her guns out
    }
    static uint32 keys[BOT_TRIAL_TICKS];
    for (int32 way = 0; way < 4; way++)
    {
        int32 ticks = 0;
        int32 score = trial([&]() -> int32 {
            if (way == 2)
            {
                // walked on till she stops at the edge, then straight up
                for (int32 i = 0; i < 60 && !(i > 4 && standing() && lara()->hSpeed == 0); i++) {
                    step(IK_UP | IK_L);
                }
            }
            if (way == 3)
            {
                // nothing stops her at the edge (a doorway under the ledge):
                // stood just short of it, then straight up
                int32 nx = x - (sinRetail(heading) * 120 >> FIXED_SHIFT), nz = z - (cosRetail(heading) * 120 >> FIXED_SHIFT);
                if (!goStraight(nx, nz, 24, true) || !settle() || !turnTo(heading, ANGLE(2)))
                    return -1;
            }
            for (int32 i = 0; i < 240; i++)     // (a second jump, then the pull-up)
            {
                const Lara* l = lara();
                if (standing() && abs(l->pos.y - floor) < 320 && i > 10)
                    return l->health;
                if (l->health <= 0)
                    return -1;
                uint32 k = IK_UP | IK_B;
                if (way != 0) {
                    // straight up with Action, then forward to pull up once hanging
                    k = (l->state == Lara::STATE_HANG || l->state == Lara::STATE_HANG_UP) ? (IK_UP | IK_B) : (IK_A | IK_B);
                }
                step(k);
            }
            return -1;
        }, keys, &ticks);
        if (score >= 0)
        {
            play(keys, ticks);
            return true;
        }
    }
    fail("couldn't climb up");
    return false;
}

// One way of jumping from a's sector over the gap: from `back` units short of
// its edge, forward held `run` ticks before Jump is added (0: a standing
// jump), grabbing or not; true once she stands on the far sector.
static bool jumpTry(const Cell &a, int32 dx, int32 dz, int32 gap, int32 floor, int32 back, int32 run, bool grab)
{
    int16 heading = int16(phd_atan(dz, dx));
    // break-away tiles first: run across them (a sector in 22 ticks or so)
    for (int32 g = 1; g <= 2 && !(dx && dz); g++)
    {
        int32 tx = a.sx + dx * g, tz = a.sz + dz * g;
        Spot t = spotAt(a.room, (tx << 10) + 512, a.floor - 640, (tz << 10) + 512);
        if (t.floor == WALL || abs(t.floor - a.floor) > 64 || !trapAt(tx, tz, t.floor))
            break;
        run += 22;
    }
    bool diagonal = dx && dz;
    int32 ex = cellX(a) + dx * 440, ez = cellZ(a) + dz * 440;     // diagonally: near the corner
    int32 unit = diagonal ? 724 : 1024;
    int32 sx = ex - dx * back * unit / 1024, sz = ez - dz * back * unit / 1024;
    static bool tell = getenv("BOT_JUMPS") != NULL;
    // to the run-up's start by way of the sector's middle, square to the gap
    int32 stage = 0;
    if (!settle() || (stage = 1, !goStraight(cellX(a), cellZ(a), 64, true)) || (stage = 2, !settle()) ||
        (stage = 3, !goStraight(sx, sz, 48, true)) || (stage = 4, !settle()) || (stage = 5, !turnTo(heading, ANGLE(1))))
    {
        if (tell) {
            fprintf(stderr, "  no take-off at %d,%d (stage %d): Lara at %d,%d yaw %d state %d hspeed %d turn %d\n", sx, sz, stage,
                    lara()->pos.x, lara()->pos.z, uint16(lara()->angle.y), lara()->state, lara()->hSpeed, lara()->turnSpeed);
            fprintf(stderr, "     cinfo: front %d/%d left %d/%d right %d/%d mid %d/%d static %d type %d\n", cinfo.f.floor, cinfo.f.ceiling,
                    cinfo.l.floor, cinfo.l.ceiling, cinfo.r.floor, cinfo.r.ceiling, cinfo.m.floor, cinfo.m.ceiling, cinfo.staticHit, cinfo.type);
        }
        return false;
    }
    // landed: on the far side's floor, past the gap and no more than two
    // sectors further, within a sector of the line jumped along (measured in
    // sectors along and across it: a diagonal step counts two along)
    int32 near = (gap + 1) * (diagonal ? 2 : 1);
    for (int32 i = 0; i < 300; i++)
    {
        const Lara* l = lara();
        int32 ox = (l->pos.x >> 10) - a.sx, oz = (l->pos.z >> 10) - a.sz;
        int32 past = ox * dx + oz * dz - near, side = ox * dz - oz * dx;
        bool there = past >= (diagonal ? -1 : 0) && past <= (diagonal ? 3 : 2) && abs(side) <= 1 && abs(l->pos.y - floor) < 128;
        if (there && standing())
        {
            // and still there at rest (landed against a wall she smashes
            // into it and steps back, off a narrow ledge)
            settle(30);
            l = lara();
            ox = (l->pos.x >> 10) - a.sx;
            oz = (l->pos.z >> 10) - a.sz;
            past = ox * dx + oz * dz - near;
            side = ox * dz - oz * dx;
            return standing() && past >= (diagonal ? -1 : 0) && past <= (diagonal ? 3 : 2) && abs(side) <= 1 &&
                   abs(l->pos.y - floor) < 128;
        }
        if (l->health <= 0)
            return false;
        uint32 k = (i < run) ? IK_UP : (IK_UP | IK_A | (grab ? IK_B : 0));
        // hanging: pull up; landed: let go to stand
        if (l->state == Lara::STATE_HANG) {
            k = IK_UP | IK_B;
        } else if (there) {
            k = 0;
        }
        step(k);
    }
    if (tell) {
        fprintf(stderr, "  not landed: Lara at %d,%d,%d room %d state %d health %d\n", lara()->pos.x, lara()->pos.y, lara()->pos.z,
                lara()->room ? int32(lara()->room - rooms) : -1, lara()->state, lara()->health);
    }
    return false;
}

static bool jumpAcross(const Cell &a, int32 dx, int32 dz, int32 gap, int32 floor)
{
    static const int32 kBack[] = { 0, 200, 400, 600, 800, 1000, 1200 };
    static const int32 kRun[] = { 0, 3, 6, 9, 12, 16 };
    static uint32 keys[BOT_TRIAL_TICKS];
    int32 bestScore = -1, bestTicks = 0;
    for (int32 grab = 0; grab < 2 && bestScore < 0; grab++)
    {
        for (int32 v = 0; v < int32(X_COUNT(kBack)); v++)
        {
            for (int32 r = 0; r < int32(X_COUNT(kRun)); r++)
            {
                int32 back = kBack[v], run = kRun[r];
                int32 ticks = 0;
                int32 score = trial([&]() { return jumpTry(a, dx, dz, gap, floor, back, run, grab != 0) ? lara()->health : -1; },
                                    keys, &ticks);
                static bool tell = getenv("BOT_JUMPS") != NULL;
                if (tell) {
                    fprintf(stderr, "jump from %d,%d by %d,%d gap %d: back %d run %d grab %d -> %d\n", cellX(a), cellZ(a), dx, dz, gap,
                            back, run, grab, score);
                }
                // the most health, then the fewest ticks
                if (score > bestScore || (score == bestScore && score >= 0 && ticks < bestTicks))
                {
                    bestScore = score;
                    bestTicks = ticks;
                    memcpy(gJumpBest, keys, ticks * sizeof(uint32));
                }
            }
        }
    }
    if (bestScore < 0)
        return false;
    printf("  jump: %d sectors, health %d\n", gap, bestScore);
    play(gJumpBest, bestTicks);
    return true;
}

// A jump from the sector she stands in to the spot (x, z) whatever its
// heading (the planner's jumps run along the eight sector lines only): from
// her sector's edge on the line to it (turned `turn` off that line), back
// `back` units, forward held `run` ticks before Jump; true once she stands on
// the spot's floor within a sector of it.
static bool leapTry(int32 x, int32 z, int32 floor, int16 turn, int32 back, int32 run, bool grab)
{
    const Lara* l = lara();
    int32 cx = ((l->pos.x >> 10) << 10) + 512, cz = ((l->pos.z >> 10) << 10) + 512;
    int16 heading = int16(phd_atan(z - cz, x - cx) + turn);
    int32 dx = sinRetail(heading), dz = cosRetail(heading);     // FIXED_SHIFT units
    // from the middle along the line to the sector's edge, a little short of it
    int32 tx = dx ? (512 << FIXED_SHIFT) / abs(dx) : 0x7FFFFFFF;
    int32 tz = dz ? (512 << FIXED_SHIFT) / abs(dz) : 0x7FFFFFFF;
    int32 edge = X_MIN(tx, tz) - 80;
    int32 sx = cx + ((edge - back) * dx >> FIXED_SHIFT), sz = cz + ((edge - back) * dz >> FIXED_SHIFT);
    if (!settle() || !goStraight(cx, cz, 64, true) || !settle() || !goStraight(sx, sz, 48, true) || !settle() ||
        !turnTo(heading, ANGLE(1)))
        return false;
    for (int32 i = 0; i < 300; i++)
    {
        l = lara();
        bool there = abs(l->pos.x - x) < 1024 && abs(l->pos.z - z) < 1024 && abs(l->pos.y - floor) < 128;
        if (there && standing())
        {
            settle(30);     // and still there at rest
            l = lara();
            return standing() && abs(l->pos.x - x) < 1024 && abs(l->pos.z - z) < 1024 && abs(l->pos.y - floor) < 128;
        }
        if (l->health <= 0)
            return false;
        uint32 k = (i < run) ? IK_UP : (IK_UP | IK_A | (grab ? IK_B : 0));
        if (l->state == Lara::STATE_HANG) {
            k = IK_UP | IK_B;
        } else if (there) {
            k = 0;
        }
        step(k);
    }
    return false;
}

static bool leap(Room* room, int32 x, int32 z, int32 floor = NO_GOAL_Y)
{
    static const int32 kTurn[] = { 0, -3, 3, -6, 6, -10, 10 };     // degrees
    static const int32 kBack[] = { 0, 200, 400, 600, 800 };
    static const int32 kRun[] = { 0, 3, 6, 9, 12, 16 };
    static uint32 keys[BOT_TRIAL_TICKS];
    Spot to = spotAt(room, x, lara()->pos.y - 1024, z);
    if (floor != NO_GOAL_Y) {
        to.floor = floor;   // the route's (a pillar's top the room seen from her height misses)
    }
    int32 bestScore = -1, bestTicks = 0;
    for (int32 grab = 0; grab < 2 && bestScore < 0; grab++)
    {
        for (int32 t = 0; t < int32(X_COUNT(kTurn)); t++)
        {
            for (int32 v = 0; v < int32(X_COUNT(kBack)); v++)
            {
                for (int32 r = 0; r < int32(X_COUNT(kRun)); r++)
                {
                    int32 ticks = 0;
                    int16 turn = int16(kTurn[t] * 0x10000 / 360);
                    int32 back = kBack[v], run = kRun[r];
                    int32 score = trial([&]() { return leapTry(x, z, to.floor, turn, back, run, grab != 0) ? lara()->health : -1; },
                                        keys, &ticks);
                    if (score > bestScore || (score == bestScore && score >= 0 && ticks < bestTicks))
                    {
                        bestScore = score;
                        bestTicks = ticks;
                        memcpy(gJumpBest, keys, ticks * sizeof(uint32));
                    }
                }
            }
        }
    }
    if (bestScore < 0)
    {
        fail("no jump got there");
        return false;
    }
    printf("  leap: health %d\n", bestScore);
    play(gJumpBest, bestTicks);
    return true;
}

// A jump by hand from the sector she stands in: from a spot on the line
// from its middle along `heading` (off 0: just short of its edge, 1: 300
// back from there, 2: the middle; 3 and 4: off 0's spot 300 to the left or
// right; 5: just short of the edge behind her, a running jump's run-up),
// turned to `heading`, then
//   move 0: a standing jump forward, Action held (a grab)
//   move 1: straight up, Action held
//   move 2: a running jump (8 ticks' run), Action held
//   move 3: a running jump (16 ticks' run), no grab
//   move 4: move 3 with forward and Jump held till she lands
// hanging, pulled up; where she comes to rest standing, or false (fallen
// far, hurt to death, or not at rest in 300 ticks).
static int32 gHopNudge[2];  // hop's tries: the spot moved forward, right of the line
static bool gHopGlitch;     // hops may use retail's wall glitch (the route says so)

static bool hopTry(int16 heading, int32 off, int32 move)
{
    const Lara* l = lara();
    int32 cx = ((l->pos.x >> 10) << 10) + 512, cz = ((l->pos.z >> 10) << 10) + 512;
    int32 dx = sinRetail(heading), dz = cosRetail(heading);
    int32 tx = dx ? (512 << FIXED_SHIFT) / abs(dx) : 0x7FFFFFFF;
    int32 tz = dz ? (512 << FIXED_SHIFT) / abs(dz) : 0x7FFFFFFF;
    int32 edge = X_MIN(tx, tz) - 80;
    int32 back = off == 1 ? 300 : off == 2 ? edge : off == 5 ? 2 * edge : 0;
    int32 sx = cx + ((edge - back) * dx >> FIXED_SHIFT), sz = cz + ((edge - back) * dz >> FIXED_SHIFT);
    if (off == 3 || off == 4)
    {
        // 3, 4: just short of the edge, 300 to her left or right of the line
        int32 side = off == 3 ? -300 : 300;
        sx += side * dz >> FIXED_SHIFT;
        sz -= side * dx >> FIXED_SHIFT;
        if ((sx >> 10) != (cx >> 10) || (sz >> 10) != (cz >> 10))
            return false;
    }
    sx += (gHopNudge[0] * dx + gHopNudge[1] * dz) >> FIXED_SHIFT;
    sz += (gHopNudge[0] * dz - gHopNudge[1] * dx) >> FIXED_SHIFT;
    if (!settle() || !goStraight(cx, cz, 64, true) || !settle() || !goStraight(sx, sz, 24, true) || !settle() ||
        !turnTo(heading, ANGLE(1)))
        return false;
    int32 run = move == 2 ? 8 : move >= 3 ? 16 : 0;
    uint32 grab = move >= 3 ? 0 : IK_B;
    int32 rest = 0;
    bool aloft = false;   // in the air once: the jump's keys let go
    bool wasAir = false;
    int32 lastY = l->pos.y;
    for (int32 i = 0; i < 300; i++)
    {
        l = lara();
        if (l->health <= 0)
            return false;
        if (wasAir && l->pos.y < lastY - 400 && !gHopGlitch)
            return false;   // thrown up out of the air onto a floor far over her (retail's wall glitch): only if the route allows it
        wasAir = (l->flags & ITEM_FLAG_GRAVITY) != 0;
        lastY = l->pos.y;
        if (wasAir) {
            aloft = true;
        }
        if (aloft && standing() && l->hSpeed == 0) {
            if (++rest >= 30)
                return true;
        } else {
            rest = 0;
        }
        if (!aloft && i > run + 40)
            return false;   // never left the ground
        uint32 k;
        if (l->state == Lara::STATE_HANG || l->state == Lara::STATE_HANG_UP) {
            k = IK_UP | IK_B;
        } else if (aloft) {
            k = rest > 0 ? 0 : move == 4 ? (IK_UP | IK_A) : grab;
        } else if (i < run) {
            k = IK_UP;
        } else {
            k = (move == 1 ? 0 : IK_UP) | IK_A | grab;
        }
        step(k);
    }
    return false;
}

// Where a hop left her, packed in a trial's score: sector x, z (7 bits
// each), height in 64ths (10 bits), health in tenths (4 bits).
static int32 hopWhere()
{
    const Lara* l = lara();
    return ((l->pos.x >> 10) & 127) << 23 | ((l->pos.z >> 10) & 127) << 16 | (((l->pos.y >> 6) + 512) & 1023) << 4 |
           X_MIN(l->health / 100, 15);
}

#define HOP_HEADINGS 16
#define HOP_SPOTS    5      // probe and reach leave spot 5 out (a hop line can name it)
#define HOP_MOVES    5
#define HOP_COUNT    (HOP_HEADINGS * HOP_SPOTS * HOP_MOVES)

static bool hopPlay(int32 code)
{
    return hopTry(int16((code / (HOP_SPOTS * HOP_MOVES)) * (0x10000 / HOP_HEADINGS)), (code / HOP_MOVES) % HOP_SPOTS, code % HOP_MOVES);
}

static void hopPrint(const char* what, int32 code)
{
    int32 tenths = (code / (HOP_SPOTS * HOP_MOVES)) * 3600 / HOP_HEADINGS;    // degrees, to the tenth
    printf("%s %d.%d %d %d", what, tenths / 10, tenths % 10, (code / HOP_MOVES) % HOP_SPOTS, code % HOP_MOVES);
}

// probe: every hop tried from where she stands, each place she comes to
// rest listed once with the first hop that gets there (for writing a route
// by hand).
static void probe()
{
    static uint32 keys[BOT_TRIAL_TICKS];
    static int32 seen[HOP_COUNT];
    int32 count = 0;
    const Lara* l0 = lara();
    printf("  probe from room %d sector %d,%d floor %d:\n", int32(l0->room - rooms), l0->pos.x >> 10, l0->pos.z >> 10, l0->pos.y);
    for (int32 code = 0; code < HOP_COUNT; code++)
    {
        int32 ticks = 0;
        int32 score = trial([&]() -> int32 { return hopPlay(code) ? hopWhere() : -1; },
                            keys, &ticks);
        if (score < 0)
            continue;
        int32 where = (score >> 4) & ~1;    // to 128ths
        bool dup = false;
        for (int32 i = 0; i < count && !dup; i++) {
            dup = seen[i] == where;
        }
        if (dup)
            continue;
        seen[count++] = where;
        hopPrint("    hop", code);
        printf(": sector %d,%d floor ~%d health %d0%%\n", (where >> 19) & 127, (where >> 12) & 127, ((where & 1023) - 512) << 6,
               score & 15);
    }
}

// reach ROOM X Z: a way by hops (as probe tries them) from where she stands
// to the sector at X, Z, at ROOM's floor there: searched breadth
// first over the places hops leave her (each a sector and height), till one
// is that sector or one the planner finds a way on from; the hops printed
// as hop lines and played, then the planner's way.
#define REACH_NODES 256
static bool goTo(int32 roomIndex, int32 x, int32 z, bool walk, int32 radius);
static int32* gReachOut;    // a place's hops' outcomes, written by the trial that plays its way

static bool reach(Room* room, int32 x, int32 z)
{
    struct Node { int32 where, parent, code, depth; };
    static Node nodes[REACH_NODES];
    static uint32 keys[BOT_TRIAL_TICKS];
    static int32 path[16];
    Spot to = spotAt(room, x, room->info->yTop + 1, z);     // the room's floor there, from its top
    int32 rootY = lara()->pos.y, rootSX = lara()->pos.x >> 10, rootSZ = lara()->pos.z >> 10;
    static bool gReachLog = getenv("BOT_REACH") != NULL;
    int32 count = 1;
    nodes[0].where = hopWhere() >> 5;
    nodes[0].parent = -1;
    nodes[0].code = -1;
    nodes[0].depth = 0;
    int32 found = -1;
    bool walkOn = false;    // the planner takes her the rest of the way from the place found
    int32 targetRoom = int32(room - rooms);
    static int32 planBuf[1024];
    auto plannable = [&]() -> bool {
        gGoalFloorY = to.floor;
        bool ok = sectorPath(targetRoom, x, z, planBuf, X_COUNT(planBuf)) > 0;
        gGoalFloorY = NO_GOAL_Y;
        return ok;
    };
    // the planner's way there played out in a trial: what it plans it can't
    // always do (a jump it misjudges)
    auto walksThere = [&](const int32* way, int32 wayLen) -> bool {
        return trial([&]() -> int32 {
            for (int32 i = wayLen - 1; i >= 0; i--) {
                hopPlay(way[i]);
            }
            gGoalFloorY = to.floor;
            bool ok = goTo(targetRoom, x, z, false, 96);
            gGoalFloorY = NO_GOAL_Y;
            return ok ? 1 : -1;
        }, NULL, NULL) > 0;
    };
    if (plannable() && walksThere(path, 0)) {
        found = 0;
        walkOn = true;
    }
    for (int32 n = 0; n < count && found < 0; n++)
    {
        if (nodes[n].depth >= 6)
            continue;
        int32 len = 0;
        for (int32 k = n; k > 0; k = nodes[k].parent) {
            path[len++] = nodes[k].code;
        }
        // the place's way played once, every hop tried from there
        if (!gReachOut) {
            gReachOut = (int32*)mmap(NULL, 2 * HOP_COUNT * sizeof(int32), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
        }
        int32* walks = gReachOut + HOP_COUNT;   // the planner's way on from there
        for (int32 code = 0; code < HOP_COUNT; code++) {
            gReachOut[code] = -1;
            walks[code] = 0;
        }
        int32 ticks = 0;
        trial([&]() -> int32 {
            for (int32 i = len - 1; i >= 0; i--) {
                hopPlay(path[i]);
            }
            int32 before = lara()->health;
            for (int32 code = 0; code < HOP_COUNT; code++)
            {
                gReachOut[code] = trial([&]() -> int32 {
                    if (!hopPlay(code))
                        return -1;
                    if (lara()->health < before - 100)
                        return -1;  // a fall that hurts: not a way
                    walks[code] = plannable();
                    return hopWhere();
                }, NULL, NULL);
            }
            return 0;
        }, keys, &ticks);
        for (int32 code = 0; code < HOP_COUNT && found < 0 && count < REACH_NODES; code++)
        {
            int32 score = gReachOut[code];
            if (score < 0)
                continue;
            int32 where = score >> 5;   // sector and height in 128ths
            if ((((where << 1) & 1023) - 512) << 6 > X_MAX(rootY, to.floor) + 64)
                continue;   // below both where the search began and the goal: not on the way
            int32 wsx = (where >> 18) & 127, wsz = (where >> 11) & 127;
            if (wsx < X_MIN(rootSX, x >> 10) - 3 || wsx > X_MAX(rootSX, x >> 10) + 3 ||
                wsz < X_MIN(rootSZ, z >> 10) - 3 || wsz > X_MAX(rootSZ, z >> 10) + 3)
                continue;   // off away from the way there
            bool dup = false;
            for (int32 i = 0; i < count && !dup; i++) {
                dup = nodes[i].where == where;
            }
            if (dup)
                continue;
            nodes[count].where = where;
            nodes[count].parent = n;
            nodes[count].code = code;
            nodes[count].depth = nodes[n].depth + 1;
            int32 wy = (((where << 1) & 1023) - 512) << 6;
            if (gReachLog) {
                printf("  reach: place %d: sector %d,%d floor ~%d from place %d by", count, (where >> 18) & 127, (where >> 11) & 127,
                       wy, n);
                hopPrint("", code);
                printf("\n");
            }
            if (((where >> 18) & 127) == (x >> 10) && ((where >> 11) & 127) == (z >> 10) && abs(wy - to.floor) < 256) {
                found = count;
            } else if (walks[code])
            {
                int32 wayLen = 0;
                static int32 way[16];
                way[wayLen++] = code;
                for (int32 k = n; k > 0; k = nodes[k].parent) {
                    way[wayLen++] = nodes[k].code;
                }
                if (walksThere(way, wayLen)) {
                    found = count;
                    walkOn = true;
                }
            }
            count++;
        }
    }
    printf("  reach: %d places\n", count);
    if (found < 0) {
        fail("no way by hops");
        return false;
    }
    int32 len = 0;
    for (int32 k = found; k > 0; k = nodes[k].parent) {
        path[len++] = nodes[k].code;
    }
    for (int32 i = len - 1; i >= 0; i--)
    {
        hopPlay(path[i]);
        const Lara* l = lara();
        hopPrint("  reach: hop", path[i]);
        printf(" %d %d %d\n", int32(l->room - rooms), ((l->pos.x >> 10) << 10) + 512, ((l->pos.z >> 10) << 10) + 512);
    }
    if (walkOn)
    {
        printf("  reach: on by the planner\n");
        gGoalFloorY = to.floor;
        bool ok = goTo(targetRoom, x, z, false, 96);
        gGoalFloorY = NO_GOAL_Y;
        return ok;
    }
    return true;
}

// hop DEGREES OFF MOVE ROOM X Z: that hop (as probe lists it) played, its
// heading moved a degree or two and its spot a little if need be, till she
// stands on the sector at X, Z (at ROOM's floor there).
static bool hop(int16 heading, int32 off, int32 move, Room* room, int32 x, int32 z)
{
    static const int32 kTurn[] = { 0, -1, 1, -2, 2, -4, 4 };
    static uint32 keys[BOT_TRIAL_TICKS];
    Spot to = spotAt(room, x, room->info->yTop + 1, z);     // the room's floor there, from its top
    // its spot moved up to 40 (a glitch's hop: 100) each way, in steps
    int32 reachOff = gHopGlitch ? 100 : 40, stepOff = gHopGlitch ? 25 : 40;
    int32 side = reachOff / stepOff * 2 + 1;
    for (int32 t = 0; t < int32(X_COUNT(kTurn)) * side * side; t++)
    {
        int32 ticks = 0;
        int32 n = t / X_COUNT(kTurn);
        int16 h = int16(heading + kTurn[t % X_COUNT(kTurn)] * 0x10000 / 360);
        // nearest first: 0, -s, +s, -2s, +2s... on each axis
        int32 i = n % side, j = n / side;
        gHopNudge[0] = ((i + 1) / 2) * stepOff * ((i & 1) ? -1 : 1);
        gHopNudge[1] = ((j + 1) / 2) * stepOff * ((j & 1) ? -1 : 1);
        int32 score = trial([&]() -> int32 {
            if (!hopTry(h, off, move))
                return -1;
            const Lara* l = lara();
            bool there = (l->pos.x >> 10) == (x >> 10) && (l->pos.z >> 10) == (z >> 10) && abs(l->pos.y - to.floor) < 768;
            return there ? l->health : -1;
        }, keys, &ticks);
        if (score >= 0)
        {
            gHopNudge[0] = gHopNudge[1] = 0;
            play(keys, ticks);
            return true;
        }
    }
    gHopNudge[0] = gHopNudge[1] = 0;
    fail("no hop got there");
    return false;
}

// Down a drop too deep to fall: stood at the edge with her back to it, a
// step back with Action held hangs her from it, then let go. Stood off from
// the sector's middle by off (toward the drop); her health at the bottom, or
// -1. Off an edge that is a slope she slides instead: her health with
// kElsewhere if she comes to rest alive (the way planned again from there).
static const int32 kElsewhere = 0x100000;

static int32 hangTry(const Cell &a, int32 dx, int32 dz, int32 floor, int32 off)
{
    int16 heading = int16(phd_atan(-dz, -dx));     // facing away from the drop
    int32 sx = cellX(a) + dx * off, sz = cellZ(a) + dz * off;
    if (!goStraight(sx, sz, 48, true) || !settle() || !turnTo(heading, ANGLE(3)))
        return -1;
    static bool tell = getenv("BOT_JUMPS") != NULL;
    if (tell) {
        fprintf(stderr, "hang from %d,%d by %d,%d off %d: at the edge %d,%d,%d yaw %d\n", cellX(a), cellZ(a), dx, dz, off,
                lara()->pos.x, lara()->pos.y, lara()->pos.z, uint16(lara()->angle.y));
    }
    for (int32 i = 0; i < 60 && lara()->state != Lara::STATE_HANG; i++) {
        step(IK_DOWN | IK_B);
    }
    if (lara()->state != Lara::STATE_HANG)
    {
        for (int32 i = 0; i < 150 && !(standing() && lara()->hSpeed == 0) && lara()->health > 0; i++) {
            step(0);
        }
        if (tell) {
            fprintf(stderr, "  no hang: at rest %d,%d,%d state %d health %d\n", lara()->pos.x, lara()->pos.y, lara()->pos.z,
                    lara()->state, lara()->health);
        }
        return (lara()->health > 0) ? (lara()->health | kElsewhere) : -1;     // still sliding: goToOnce sees her out of it
    }
    for (int32 i = 0; i < 90; i++)
    {
        if (standing() && abs(lara()->pos.y - floor) < 128)
            return lara()->health;
        step(0);
    }
    if (tell) {
        fprintf(stderr, "  hung, not down: %d,%d,%d state %d (floor %d)\n", lara()->pos.x, lara()->pos.y, lara()->pos.z, lara()->state,
                floor);
    }
    return -1;
}

// The edge's stand-off tried a few ways, the first that hangs her and lands
// her played (1); else the slide that leaves her the most health (2: plan
// again from where she is); 0 if none.
static int32 hangDrop(const Cell &a, int32 dx, int32 dz, int32 floor)
{
    static const int32 kOff[] = { 380, 330, 430, 280, 470 };
    int32 slide = -1, slideOff = 0;
    for (int32 v = 0; v < int32(X_COUNT(kOff)); v++)
    {
        int32 ticks = 0;
        int32 score = trial([&]() { return hangTry(a, dx, dz, floor, kOff[v]); }, gJumpBest, &ticks);
        if (score >= 0 && !(score & kElsewhere))
        {
            play(gJumpBest, ticks);
            return 1;
        }
        if (score >= 0 && (score & ~kElsewhere) > slide) {
            slide = score & ~kElsewhere;
            slideOff = kOff[v];
        }
    }
    if (slide < 0) {
        fail("didn't hang from the edge and drop");
        return 0;
    }
    int32 ticks = 0;
    trial([&]() { return hangTry(a, dx, dz, floor, slideOff); }, gJumpBest, &ticks);
    play(gJumpBest, ticks);
    printf("  slid down off the edge, health %d\n", lara()->health);
    return 2;
}

// Along an edge hanging (a crevice, a ledge's face): stood at x, z facing
// heading, hung from it (her back to the drop, a step back with Action held;
// or, grab, facing the wall under it, a jump up with Action held), left or
// right with Action till she's within 64 of tx, tz, then let go (or, up,
// pulled up at the first stop within 400 of it where she can). True once she
// stands again.
static bool goTo(int32 roomIndex, int32 x, int32 z, bool walk, int32 radius);

static bool traverseTry(int32 roomIndex, int32 x, int32 z, int16 heading, bool left, int32 tx, int32 tz, bool up, bool grab)
{
    // stood within 16 of the spot: where she grabs sets where her shimmies stop
    if (!goTo(roomIndex, x, z, true, 48) || !settle() || !goStraight(x, z, 16, true) || !settle() || !turnTo(heading, ANGLE(2))) {
        fail("couldn't stand at the edge to traverse");
        return false;
    }
    for (int32 i = 0; i < 60 && lara()->state != Lara::STATE_HANG; i++) {
        step(grab ? ((i < 2 ? IK_A : 0) | IK_B) : (IK_DOWN | IK_B));
    }
    if (lara()->state != Lara::STATE_HANG) {
        fail("didn't hang from the edge to traverse");
        return false;
    }
    int32 best = distTo(tx, tz), since = 0;
    int32 triedX = 0x7FFFFFFF, triedZ = 0;
    static uint32 upKeys[BOT_TRIAL_TICKS];
    for (int32 i = 0; i < 30 * 60; i++)
    {
        int32 st = lara()->state;
        if (st != Lara::STATE_HANG && st != Lara::STATE_HANG_LEFT && st != Lara::STATE_HANG_RIGHT) {
            fail("let go of the edge traversing");
            return false;
        }
        int32 d = distTo(tx, tz);
        if (d < 64)
            break;
        if (up && d < 400 && abs(lara()->pos.x - triedX) + abs(lara()->pos.z - triedZ) > 100)
        {
            // near: at each stop between her shimmies, a pull-up tried
            for (int32 k = 0; k < 30 && lara()->state != Lara::STATE_HANG; k++) {
                step(IK_B);
            }
            triedX = lara()->pos.x;
            triedZ = lara()->pos.z;
            int32 ticks = 0;
            int32 score = trial([&]() -> int32 {
                for (int32 k = 0; k < 150 && !(standing() && lara()->hSpeed == 0); k++) {
                    step(IK_UP | IK_B);
                }
                return (standing() && lara()->health > 0) ? lara()->health : -1;
            }, upKeys, &ticks);
            if (score >= 0)
            {
                play(upKeys, ticks);
                return true;
            }
            best = distTo(tx, tz);
            since = 0;
            continue;
        }
        if (d < best - 8) {
            best = d;
            since = 0;
        } else if (++since > 60) {
            fail("stuck traversing");
            return false;
        }
        step(IK_B | (left ? IK_LEFT : IK_RIGHT));
    }
    // still, then up or down
    for (int32 i = 0; i < 30 && lara()->state != Lara::STATE_HANG; i++) {
        step(IK_B);
    }
    for (int32 i = 0; i < 150 && !(standing() && lara()->hSpeed == 0); i++) {
        step(up ? (IK_UP | IK_B) : 0);
    }
    if (!standing() || lara()->health <= 0) {
        fail("didn't come to stand after the traverse");
        return false;
    }
    return true;
}

// The traverse tried stood at the spot, then a little off it each way (the
// grab, and where her shimmies stop, shift with it), the first that works
// played.
static bool traverse(int32 roomIndex, int32 x, int32 z, int16 heading, bool left, int32 tx, int32 tz, bool up, bool grab)
{
    static const int16 kAlong[] = { 0, -100, 100, -200, 200, -300, 300 };     // along the edge
    static const int16 kOut[] = { 0, -50, 50 };                                 // to and from it
    static uint32 keys[BOT_TRIAL_TICKS];
    int32 ax = cosRetail(heading), az = -sinRetail(heading);    // along: to her right
    int32 ox = sinRetail(heading), oz = cosRetail(heading);     // out: the way she faces
    for (int32 i = 0; i < int32(X_COUNT(kAlong) * X_COUNT(kOut)); i++)
    {
        int32 ticks = 0;
        int32 a = kAlong[i % X_COUNT(kAlong)], o = kOut[i / X_COUNT(kAlong)];
        int32 sx = x + ((a * ax + o * ox) >> FIXED_SHIFT), sz = z + ((a * az + o * oz) >> FIXED_SHIFT);
        int32 score = trial([&]() -> int32 {
            return traverseTry(roomIndex, sx, sz, heading, left, tx, tz, up, grab) ? lara()->health : -1;
        }, keys, &ticks);
        if (score >= 0)
        {
            play(keys, ticks);
            return true;
        }
    }
    fail("no traverse got there");
    return false;
}

// An item of the ring used, as a player does it: START opens the ring, left
// turns it till the item is in front, Action takes it and uses it.
// Action on the ring's item; then nothing till the ring has shut (a press on
// the way out reaches her as a jump), but the lead bar waits, shown, for a
// second Action (as retail's ring), given once it has come to rest
static void ringTake(InvSlot slot)
{
    step(IK_A);
    int32 still = 0;
    bool again = (slot != SLOT_LEADBAR);
    for (int32 i = 0; i < 200 && inventory.state != INV_STATE_NONE; i++)
    {
        still = (inventory.state == INV_STATE_SHOW && inventory.nextState == INV_STATE_NONE &&
                 inventory.frameIndex == inventory.frameTarget) ? still + 1 : 0;
        bool press = !again && still >= 2;
        step(press ? IK_A : 0);
        again = again || press;
    }
}

static bool ringUse(InvSlot slot)
{
    if (!inventory.counts[slot] || lara()->health <= 0)
        return false;
    int32 had = inventory.counts[slot];
    for (int32 i = 0; i < 30 && inventory.state == INV_STATE_NONE; i++) {
        step(i == 0 ? IK_SELECT : 0);
    }
    for (int32 i = 0; i < 90 && inventory.state != INV_STATE_READY; i++) {
        step(0);
    }
    for (int32 t = 0; t < inventory.itemsCount + 1 && inventory.itemsList[inventory.itemIndex] != slot; t++)
    {
        step(IK_LEFT);
        for (int32 i = 0; i < 30 && inventory.state != INV_STATE_READY; i++) {
            step(0);
        }
    }
    if (inventory.itemsList[inventory.itemIndex] != slot)
    {
        for (int32 i = 0; i < 60 && inventory.state != INV_STATE_NONE; i++) {
            step((i & 1) ? 0 : IK_SELECT);
        }
        fail("the item isn't on the ring's page");
        return false;
    }
    ringTake(slot);
    settle(60);
    // a weapon is taken in hand, not used up
    return inventory.counts[slot] < had || (slot >= SLOT_PISTOLS && slot <= SLOT_AMMO_UZIS);
}

// A medipack used when she's low: a small one under 500, a large one under
// 250 or when no small one is left.
static void heal()
{
    int32 h = lara()->health;
    if (h <= 0)
        return;
    if (h < 250 && inventory.counts[SLOT_MEDIKIT_BIG]) {
        ringUse(SLOT_MEDIKIT_BIG);
    } else if (h < 500 && inventory.counts[SLOT_MEDIKIT_SMALL]) {
        ringUse(SLOT_MEDIKIT_SMALL);
    } else if (h < 500 && inventory.counts[SLOT_MEDIKIT_BIG]) {
        ringUse(SLOT_MEDIKIT_BIG);
    }
}

// Swum to x, y, z within radius: under water, Jump held to swim, left and
// right to turn, up and down to pitch toward it; at the surface, forward and
// a turn, or Jump held a moment to dive when it lies deeper.
static bool swimTo(int32 x, int32 y, int32 z, int32 radius, int32 maxTicks = 30 * 40)
{
    int32 best = 0x7FFFFFFF, since = 0;
    for (int32 i = 0; i < maxTicks; i++)
    {
        Lara* l = lara();
        if (l->health <= 0)
            return false;
        int32 dx = x - l->pos.x, dy = y - l->pos.y, dz = z - l->pos.z;
        int32 dh = int32(sqrt(double(dx) * dx + double(dz) * dz));
        int32 dist = int32(sqrt(double(dh) * dh + double(dy) * dy));
        if (dist <= radius)
            return true;
        if (dist < best - 32) {
            best = dist;
            since = 0;
        } else if (++since > 90) {
            return false;   // stuck
        }
        int16 dyaw = int16(phd_atan(dz, dx) - l->angle.y);
        uint32 k = 0;
        if (l->waterState == WATER_STATE_SURFACE)
        {
            if (dy > 384 && dh < 1536)
            {
                k = IK_A;   // held: a dive
            } else {
                if (dyaw > ANGLE(4)) {
                    k |= IK_RIGHT;
                } else if (dyaw < -ANGLE(4)) {
                    k |= IK_LEFT;
                }
                if (abs(dyaw) < ANGLE(45)) {
                    k |= IK_UP;
                }
            }
        }
        else if (l->waterState == WATER_STATE_UNDER)
        {
            int16 pitch = int16(phd_atan(dh, -dy));     // up is positive, as angle.x
            int32 dpitch = int32(pitch) - l->angle.x;      // unwrapped: her pitch goes to 100 degrees, past straight up or down
            bool overhead = dh < 384 && abs(dy) > 600;     // straight up or down: no heading to turn to
            if (overhead) {
                dyaw = 0;
            } else if (dyaw > ANGLE(3)) {
                k |= IK_RIGHT;
            } else if (dyaw < -ANGLE(3)) {
                k |= IK_LEFT;
            }
            if (dpitch > ANGLE(3)) {
                k |= IK_DOWN;   // nose up
            } else if (dpitch < -ANGLE(3)) {
                k |= IK_UP;     // nose down
            }
            // strokes while far or slow; near it a glide, so she doesn't overshoot
            bool aimed = overhead ? (abs(dpitch) < ANGLE(30)) : (abs(dyaw) < ANGLE(60));
            if (aimed && (dist > 900 || l->vSpeed < 48)) {
                k |= IK_A;
            }
        }
        else
        {
            return false;   // out of the water
        }
        step(k);
    }
    return false;
}

// Out of the water onto the floor beyond the side heading across: up to the
// surface at it, square to it, forward and Action.
static bool climbOutAt(int16 heading, int32 x, int32 z, int32 surface)
{
    int32 bx = x - (sinRetail(heading) * 300 >> FIXED_SHIFT);
    int32 bz = z - (cosRetail(heading) * 300 >> FIXED_SHIFT);
    if (lara()->waterState == WATER_STATE_UNDER && !swimTo(bx, surface + 100, bz, 384)) {
        fail("couldn't swim up to the edge");
        return false;
    }
    for (int32 i = 0; i < 90 && lara()->waterState == WATER_STATE_UNDER; i++) {
        step(IK_DOWN | IK_A);   // nose up, swimming: to the surface
    }
    if (lara()->waterState != WATER_STATE_SURFACE) {
        fail("didn't come up at the edge");
        return false;
    }
    for (int32 i = 0; i < 360; i++)   // (the climb out's animation takes a while)
    {
        Lara* l = lara();
        if (l->waterState == WATER_STATE_ABOVE && standing())
            return true;
        int16 d = int16(heading - l->angle.y);
        uint32 k = IK_UP | IK_B;
        if (abs(d) > ANGLE(2)) {
            k = (d > 0) ? IK_RIGHT : IK_LEFT;
        }
        step(l->waterState == WATER_STATE_ABOVE ? 0 : k);
    }
    fail("couldn't climb out of the water");
    return false;
}

// One way of swimming from stretch a to stretch b beside it:
//   0: at the depth she's at where both have room, up or down within a first
//   1: at the middle of the height both share, by a's middle
//   2: at that middle, straight for b's middle
//   3: high in what both share, by a's middle
// (the surface, if both have air over them and meet there and she's at it)
static bool swimTry(const Cell &a, const Cell &b, int32 way)
{
    int32 lo = X_MAX(a.top, b.top), hi = X_MIN(a.floor, b.floor);
    bool surface = a.air && b.air && lara()->waterState == WATER_STATE_SURFACE && abs(a.top - b.top) < 64;
    int32 mid = X_MIN(X_MAX((lo + hi) / 2, lo + 250), hi - 200);
    int32 y = surface ? b.top : (way == 0) ? X_MIN(X_MAX(lara()->pos.y, lo + 250), hi - 200) : (way == 3) ? X_MIN(lo + 250, hi - 200) : mid;
    int32 hx = cellX(a) - lara()->pos.x, hz = cellZ(a) - lara()->pos.z;
    bool byMiddle = way != 2 && (hx * hx + hz * hz > 500 * 500 || (!surface && abs(lara()->pos.y - y) > 300));
    if (byMiddle && !swimTo(cellX(a), surface ? a.top : y, cellZ(a), 300))
        return false;
    return swimTo(cellX(b), y, cellZ(b), 350);
}

// A stretch swum: each way tried, the quickest that gets there played.
static bool swimStep(const Cell &a, const Cell &b)
{
    static uint32 keys[BOT_TRIAL_TICKS];
    static uint32 best[BOT_TRIAL_TICKS];
    int32 bestTicks = -1;
    for (int32 way = 0; way < 4; way++)
    {
        int32 ticks = 0;
        int32 score = trial([&]() -> int32 { return swimTry(a, b, way) ? lara()->health : -1; }, keys, &ticks);
        if (score >= 0 && (bestTicks < 0 || ticks < bestTicks))
        {
            bestTicks = ticks;
            memcpy(best, keys, ticks * sizeof(uint32));
        }
    }
    if (bestTicks < 0)
        return false;
    play(best, bestTicks);
    return true;
}

static bool fightBest(int32 range = 4096);
static ItemObj* nearestFoe(int32 range);

// To a spot in a room: along the sectors, straight runs where they are clear,
// climbs and drops where the way has them; the last of it walked. A climb
// that fails is left out and the way planned again; a creature awake near
// her is fought first.
static bool goToOnce(int32 roomIndex, int32 x, int32 z, bool walk, int32 radius, bool &again);

static int32 gNoWayWaits;
static int32 gStuckX, gStuckZ;  // where she last got stuck on a walk

static bool goTo(int32 roomIndex, int32 x, int32 z, bool walk, int32 radius = 96)
{
    gBlockedCount = 0;
    gNoWayWaits = 0;
    gStuckX = gStuckZ = -0x40000000;
    gFailedCount = 0;
    bool threatsOnly = gThreatsOnly;
    gThreatsOnly = true;
    bool ok = false;
    int32 tries = 0;
    for (; tries < 24 && !ok; tries++)
    {
        heal();
        bool again = false;
        ok = goToOnce(roomIndex, x, z, walk, radius, again);
        if (!ok && (!again || lara()->health <= 0 || (gWatchSwords && swordFalling())))
            break;
        if (!ok) {
            settle(120);
        }
    }
    gThreatsOnly = threatsOnly;
    if (!ok && tries == 24) {
        fail("gave up planning the way");
    }
    return ok;
}

static bool goToOnce(int32 roomIndex, int32 x, int32 z, bool walk, int32 radius, bool &again)
{
    static int32 path[1024];
    // sliding or falling (a drop that went on down a slope): to rest first; a
    // slide wedged against a wall (no way on) left with a jump
    vec3i last = lara()->pos;
    int32 still = 0;
    for (int32 i = 0; i < 300 && lara()->waterState == WATER_STATE_ABOVE && !standing() && lara()->health > 0; i++)
    {
        int32 st = lara()->state;
        if (st != Lara::STATE_SLIDE && st != Lara::STATE_SLIDE_BACK && st != Lara::STATE_FALL && st != Lara::STATE_FALL_BACK)
            break;
        still = (lara()->pos.x == last.x && lara()->pos.z == last.z) ? still + 1 : 0;
        last = lara()->pos;
        step(still > 30 && (st == Lara::STATE_SLIDE || st == Lara::STATE_SLIDE_BACK) ? IK_A : 0);
    }
    if (nearestFoe(3072))
    {
        if (!fightBest())
            return false;
        // moves that failed with it about may work now
        gBlockedCount = 0;
        again = true;
        return false;
    }
    obstaclesFind();
    int32 len = sectorPath(roomIndex, x, z, path, X_COUNT(path));
    if (!len)
    {
        // a door a switch just opened may still be opening: a few looks, a second apart
        if (gNoWayWaits < 4 && gBlockedCount == 0)
        {
            gNoWayWaits++;
            for (int32 i = 0; i < 30; i++) {
                step(0);
            }
            again = true;
            return false;
        }
        fail("no way there");
        return false;
    }
    int32 i = 0;
    while (i < len - 1)
    {
        const Cell &a = gCells[path[i]], &b = gCells[path[i + 1]];
        int32 dx = b.sx - a.sx, dz = b.sz - a.sz;
        // a creature on her before a jump, a climb or a drop (a bat that came
        // down on the way; not one keeping its distance, as Larson): fought
        // first, the rest planned again
        if (i > 0 && b.move != MOVE_WALK && lara()->waterState == WATER_STATE_ABOVE && nearestFoe(1536))
        {
            again = true;
            return false;
        }
        // low before a drop or a jump (a fall of seven clicks takes a fifth
        // of her health): a medipack first
        if ((abs(dx) + abs(dz) > 1 || b.move == MOVE_DROP || b.move == MOVE_HANG_DROP) && lara()->health < 500 && settle()) {
            heal();
        }
        if (abs(dx) + abs(dz) > 1)
        {
            int32 gap = X_MAX(abs(dx), abs(dz)) - 1;
            int32 ux = (dx > 0) - (dx < 0), uz = (dz > 0) - (dz < 0);
            if (!jumpAcross(a, ux, uz, gap, b.floor))
            {
                block(a, dx, dz);
                again = true;
                return false;
            }
            if ((lara()->pos.x >> 10) != b.sx || (lara()->pos.z >> 10) != b.sz)
            {
                again = true;   // landed further on: the rest planned from there
                return false;
            }
            i++;
            continue;
        }
        Move m = Move(b.move);
        if (m == MOVE_WATER_IN)
        {
            // run in off the side, then plan again from the water
            if (!goStraight(cellX(a), cellZ(a), 256, walk) || !settle() || !turnTo(int16(phd_atan(dz, dx)), ANGLE(4))) {
                fail("couldn't stand at the water");
                block(a, dx, dz);
                again = true;
                return false;
            }
            for (int32 t = 0; t < 120 && lara()->waterState == WATER_STATE_ABOVE; t++) {
                step(IK_UP);
            }
            for (int32 t = 0; t < 20; t++) {
                step(0);
            }
            if (lara()->waterState == WATER_STATE_ABOVE) {
                fail("didn't get into the water");
                block(a, dx, dz, false, true);  // (a railing along the edge): planned again without that way in
                again = true;
                return false;
            }
            again = true;
            return false;
        }
        if (m == MOVE_SWIM && !gGoalAir && lara()->waterState == WATER_STATE_UNDER)
        {
            // the next air along the way; none (a goal under water): the way
            // there (the next step checks again, and a lever often opens air)
            int32 ahead = len - 1 - i;
            for (int32 k = i + 1; k < len; k++)
            {
                const Cell &q = gCells[path[k]];
                if (!q.water || q.air) {
                    ahead = k - i;
                    break;
                }
            }
            // (with her air all but full there's nothing better to do than go)
            if (lara()->oxygen < ahead * 30 * 13 / 10 + 200 && lara()->oxygen < LARA_MAX_OXYGEN - 150)
            {
                gGoalAir = true;
                bool breathed = goTo(0, 0, 0, false);
                gGoalAir = false;
                if (!breathed) {
                    fail("couldn't get to air");
                    return false;
                }
                again = true;
                return false;
            }
        }
        if (m == MOVE_SWIM)
        {
            if (!swimStep(a, b))
            {
                block(a, dx, dz);
                again = true;
                return false;
            }
            i++;
            continue;
        }
        if (m == MOVE_WATER_OUT)
        {
            int16 heading = int16(phd_atan(dz, dx));
            if (!climbOutAt(heading, cellX(a) + dx * 512, cellZ(a) + dz * 512, a.top))
                return false;
            again = true;
            return false;
        }
        if (m == MOVE_CLIMB)
        {
            // at the middle of the edge, or along it level with where she'll stand
            int16 heading = int16(phd_atan(dz, dx));
            int32 along = (b.px - cellX(b)) * abs(dz) + (b.pz - cellZ(b)) * abs(dx);
            if (!climbAt(heading, cellX(a) + dx * 512 + abs(dz) * along, cellZ(a) + dz * 512 + abs(dx) * along, b.floor))
            {
                // knocked off the sector before the climb (back into the
                // water, by a creature): planned again from there, the climb
                // left open
                const Lara* l = lara();
                bool onA = (l->pos.x >> 10) == a.sx && (l->pos.z >> 10) == a.sz && abs(l->pos.y - a.floor) < 128 &&
                           l->waterState == WATER_STATE_ABOVE;
                if (onA)
                {
                    // beside something in the middle: another spot along the edge next
                    if (along && gFailedCount < int32(X_COUNT(gFailedX)))
                    {
                        gFailedX[gFailedCount] = b.px;
                        gFailedZ[gFailedCount++] = b.pz;
                    } else {
                        block(a, dx, dz);
                    }
                }
                again = true;
                return false;
            }
            i++;
            continue;
        }
        if (m == MOVE_HANG_DROP)
        {
            // not as planned (slid off it somewhere): not tried again from there
            if (hangDrop(a, dx, dz, b.floor) != 1)
            {
                block(a, dx, dz);
                again = true;
                return false;
            }
            i++;
            continue;
        }
        if (m == MOVE_DROP)
        {
            // run off it, straight across the side; then plan again from
            // where she comes to rest (a slope slides her on)
            // (from where she stands in it if something stands in its middle)
            bool off = a.px != cellX(a) || a.pz != cellZ(a);
            if (!goStraight(a.px, a.pz, off ? 64 : 256, walk) || !settle() || !turnTo(int16(phd_atan(dz, dx)), ANGLE(4))) {
                fail("couldn't stand at the drop");
                block(a, dx, dz);
                again = true;
                return false;
            }
            for (int32 t = 0; t < 90 && (lara()->pos.x >> 10) == a.sx && (lara()->pos.z >> 10) == a.sz; t++) {
                step(IK_UP);
            }
            if (!settle(150) && lara()->health > 0 && lara()->waterState == WATER_STATE_ABOVE) {     // in water: planned on from there
                fail("didn't come to rest after the drop");
                return false;
            }
            again = true;
            return false;
        }
        // the furthest sector ahead along walks that is clear in a straight line
        int32 j = i + 1;
        for (int32 k = i + 2; k < len; k++)
        {
            const Cell &q = gCells[path[k]];
            if (q.move != MOVE_WALK)
                break;
            int32 tx = (k == len - 1) ? x : q.px, tz = (k == len - 1) ? z : q.pz;
            if (!clearWalk(tx, tz))
                break;
            j = k;
        }
        int32 tx = (j == len - 1) ? x : gCells[path[j]].px, tz = (j == len - 1) ? z : gCells[path[j]].pz;
        if (!goStraight(tx, tz, (j == len - 1) ? X_MAX(radius, 256) : 256, walk, 30 * 120, true)) {
            // a creature to fight, or stuck (against one, or a corner): plan
            // again from here (goTo's tries run out if it keeps happening)
            if (!nearestFoe(3072) && !(gWatchSwords && swordFalling())) {
                fail("stuck on the way, planning again");
                // stuck at the same spot twice: the walk on from the sector
                // she's in left out of the plans (a body across a tunnel's
                // mouth: the way round)
                const Lara* l = lara();
                if (abs(l->pos.x - gStuckX) < 256 && abs(l->pos.z - gStuckZ) < 256)
                {
                    for (int32 k = i; k < j; k++)
                    {
                        const Cell &q = gCells[path[k]], &r = gCells[path[k + 1]];
                        if (q.sx == (l->pos.x >> 10) && q.sz == (l->pos.z >> 10)) {
                            block(q, r.sx - q.sx, r.sz - q.sz, true);
                        }
                    }
                }
                gStuckX = l->pos.x;
                gStuckZ = l->pos.z;
                settle(30);
                // off the line between sectors' middles (a corner of a static
                // in the way): back to the middle of hers first
                int32 cx = ((lara()->pos.x >> 10) << 10) + 512, cz = ((lara()->pos.z >> 10) << 10) + 512;
                if (!blocked(cx, lara()->pos.y, cz) && distTo(cx, cz) > 128) {
                    goStraight(cx, cz, 96, true, 90);
                    settle(30);
                }
            }
            again = true;
            return false;
        }
        // on to the sector she's in, if past it
        i = j;
    }
    if (gGoalAir)
    {
        const Cell &e = gCells[path[len - 1]];
        if (lara()->waterState == WATER_STATE_UNDER && !swimTo(cellX(e), e.top + 150, cellZ(e), 300)) {
            fail("couldn't swim up for air");
            return false;
        }
        for (int32 i = 0; i < 120 && lara()->waterState == WATER_STATE_UNDER; i++) {
            step(IK_DOWN | IK_A);   // nose up, swimming
        }
        for (int32 i = 0; i < 240 && lara()->waterState == WATER_STATE_SURFACE && lara()->oxygen < LARA_MAX_OXYGEN - 50; i++) {
            step(0);
        }
        return lara()->waterState != WATER_STATE_UNDER;
    }
    if (gGoalY != NO_GOAL_Y)
    {
        if (!swimTo(x, gGoalY, z, X_MAX(radius, 160))) {
            fail("couldn't swim to the spot");
            return false;
        }
        return true;
    }
    // (a creature on her here: fought, then on again)
    if (!goStraight(x, z, X_MAX(radius, 256), walk, 30 * 120, true)) {
        again = nearestFoe(3072) != NULL;
        if (!again) {
            fail("stuck near the spot");
        }
        return false;
    }
    if (!settle()) {
        fail("didn't stop");
        return false;
    }
    if (distTo(x, z) > radius && !goStraight(x, z, radius, true, 30 * 120, true)) {
        again = nearestFoe(3072) != NULL;
        if (!again) {
            fail("couldn't walk onto the spot");
        }
        return false;
    }
    return settle();
}

static uint32 parseBotKeys(const char* s)
{
    return strcmp(s, "-") ? parseKeys(s) : 0;
}

// From standing, the keys held till she's in the air (a landing takes no key
// for a while: the jump goes the moment it can), then none till she stands
// again: break-away tiles jumped one to the next before they fall.
static bool jumpKeys(uint32 k)
{
    int32 i = 0;
    for (; i < 90 && !(lara()->flags & ITEM_FLAG_GRAVITY); i++) {
        step(k);
    }
    for (; i < 180 && ((lara()->flags & ITEM_FLAG_GRAVITY) || lara()->state != Lara::STATE_STOP); i++) {
        step(0);
    }
    return lara()->state == Lara::STATE_STOP && lara()->health > 0;
}

// Picked up: walked onto it, Action till she bends for it.
static void holster();

// One on a pedestal (Qualopec's piece of the Scion, 640 over her floor):
// stood 200 to 350 short of it, square to it from the side nearest her,
// facing it, hands free, then Action (her own animation, the camera's cut).
static bool pickupRaised(ItemObj* item, int32 floor)
{
    uint8 before = gSaveGame.pickups;
    obstaclesFind();
    int32 bestDir = -1, bestDist = 0x7FFFFFFF;
    for (int32 dir = 0; dir < 4; dir++)
    {
        int32 sx = item->pos.x + kDirX[dir] * 330, sz = item->pos.z + kDirZ[dir] * 330;
        Spot sp = spotAt(item->room, sx, floor - 256, sz);
        if (sp.floor == WALL || abs(sp.floor - floor) > 64 || blocked(sx, floor, sz))
            continue;
        int32 d = distTo(sx, sz);
        if (d < bestDist) {
            bestDist = d;
            bestDir = dir;
        }
    }
    if (bestDir < 0) {
        fail("no side of it to stand at");
        return false;
    }
    int32 sx = item->pos.x + kDirX[bestDir] * 330, sz = item->pos.z + kDirZ[bestDir] * 330;
    gGoalFloorY = floor;
    bool there = goTo(int32(item->room - rooms), sx, sz, true, 32);
    gGoalFloorY = NO_GOAL_Y;
    if (!there || !settle() || !turnTo(int16(phd_atan(-kDirZ[bestDir], -kDirX[bestDir])), ANGLE(2))) {
        fail("couldn't stand facing it");
        return false;
    }
    holster();
    for (int32 i = 0; i < 30 && lara()->state != Lara::STATE_PICKUP; i++) {
        step(IK_B);
    }
    if (lara()->state != Lara::STATE_PICKUP) {
        fail("Action didn't take it");
        return false;
    }
    for (int32 i = 0; i < 300 && lara()->state == Lara::STATE_PICKUP; i++) {
        step(0);
    }
    if (gSaveGame.pickups == before) {
        fail("took nothing");
        return false;
    }
    return true;
}

// picked up: gone from its room's list (invisible, or set inactive since by a
// pick-up trigger that names it, as retail's PickupTrigger does)
static bool pickedUp(const ItemObj* item)
{
    if (!item->room)
        return false;
    for (const ItemObj* it = item->room->firstItem; it; it = it->nextItem)
    {
        if (it == item)
            return false;
    }
    return true;
}

// taken already: picked up with another on its spot (one pick-up takes all
// the items there, as retail's)
static bool takenWithSpot(const ItemObj* item)
{
    if (!pickedUp(item))
        return false;
    for (int32 i = 0; i < level.itemsCount; i++)
    {
        const ItemObj* other = items + i;
        if (other != item && other->pos == item->pos && pickedUp(other)) {
            return true;
        }
    }
    return false;
}

static bool pickup(int32 index)
{
    ItemObj* item = items + index;
    if (takenWithSpot(item)) {
        printf("  pickup: item %d went with the one on its spot\n", index);
        return true;
    }
    // taken on the way: action held beside it (a grab for a ledge) picks it up
    if (pickedUp(item)) {
        printf("  pickup: item %d taken already\n", index);
        return true;
    }
    if (!item->room || (item->flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE) {
        fail("no such item to pick up");
        return false;
    }
    if (item->type == ITEM_SCION_PICKUP_QUALOPEC) {
        return pickupRaised(item, item->pos.y + 640);
    }
    uint8 before = gSaveGame.pickups;
    if (ROOM_FLAG_WATER(item->room->info->flags))
    {
        // under water: swum to just above it, at rest, then Action (facing it)
        int32 y = item->pos.y - 200;
        gGoalY = y;
        bool there = goTo(int32(item->room - rooms), item->pos.x, item->pos.z, false, 200);
        gGoalY = NO_GOAL_Y;
        if (!there)
            return false;
        for (int32 tries = 0; tries < 6; tries++)
        {
            for (int32 i = 0; i < 60 && lara()->vSpeed > 0; i++) {
                step(0);
            }
            int32 ddx = item->pos.x - lara()->pos.x, ddy = y - lara()->pos.y, ddz = item->pos.z - lara()->pos.z;
            if (sqrt(double(ddx) * ddx + double(ddy) * ddy + double(ddz) * ddz) < 300)
                break;
            swimTo(item->pos.x, y, item->pos.z, 120);
        }
        for (int32 i = 0; i < 150 && gSaveGame.pickups == before; i++)
        {
            int16 d = int16(headingTo(item->pos.x, item->pos.z) - lara()->angle.y);
            uint32 k = IK_B;
            if (d > ANGLE(10)) {
                k |= IK_RIGHT;
            } else if (d < -ANGLE(10)) {
                k |= IK_LEFT;
            }
            step(k);
        }
        for (int32 i = 0; i < 180 && lara()->state != Lara::STATE_UW_TREAD; i++) {
            step(0);
        }
        // over it, not before it (swum straight down onto it): levelled and
        // turned the way it faces, as retail's pickup under water wants her
        // within 45 degrees of its turn and level
        for (int32 i = 0; i < 150 && gSaveGame.pickups == before; i++)
        {
            int16 d = int16(item->angle.y - lara()->angle.y);
            uint32 k = IK_B;
            if (lara()->angle.x > ANGLE(30)) {
                k = IK_UP;
            } else if (lara()->angle.x < -ANGLE(30)) {
                k = IK_DOWN;
            } else if (d > ANGLE(10)) {
                k |= IK_RIGHT;
            } else if (d < -ANGLE(10)) {
                k |= IK_LEFT;
            }
            step(k);
        }
        for (int32 i = 0; i < 180 && lara()->state != Lara::STATE_UW_TREAD; i++) {
            step(0);
        }
        if (gSaveGame.pickups == before) {
            fail("couldn't pick it up under water");
            return false;
        }
        return true;
    }
    // stood just short of it, facing it: it must lie in front of her (to 256
    // ahead, 100 behind, 256 aside); walked to, by an edge or a break-away
    // tile (a run's stop slides her on over it)
    bool edge = false;
    obstaclesFind();
    for (int32 dir = 0; dir < 4 && !edge; dir++)
    {
        int32 ex = item->pos.x + kDirX[dir] * 384, ez = item->pos.z + kDirZ[dir] * 384;
        Spot sp = spotAt(item->room, ex, item->pos.y - 256, ez);
        edge = sp.floor != WALL && (sp.floor > item->pos.y + 256 || trapAt(ex >> 10, ez >> 10, sp.floor));
    }
    gGoalFloorY = item->pos.y;
    bool there = goTo(int32(item->room - rooms), item->pos.x, item->pos.z, edge, 200);
    gGoalFloorY = NO_GOAL_Y;
    if (!there)
        return false;
    if (distTo(item->pos.x, item->pos.z) > 32 && !turnTo(headingTo(item->pos.x, item->pos.z), ANGLE(4))) {
        fail("couldn't face the item");
        return false;
    }
    for (int32 i = 0; i < 60 && distTo(item->pos.x, item->pos.z) > 160; i++) {
        step(IK_UP | IK_L);
    }
    if (lara()->extraL->weaponState == WEAPON_STATE_READY) {
        holster();  // with guns out Action fires them
    }
    settle();
    for (int32 i = 0; i < 30 && lara()->state != Lara::STATE_PICKUP && gSaveGame.pickups == before; i++) {
        step(IK_B);
    }
    if (lara()->state != Lara::STATE_PICKUP && gSaveGame.pickups == before) {
        // (the climb up to it can have Action held as she lands by it: picked up on the way)
        fail("Action didn't pick it up");
        return false;
    }
    settle(120);
    if (gSaveGame.pickups == before) {
        fail("picked up nothing");
        return false;
    }
    return true;
}

// Pulled: stood in front of it, facing as it does, then Action.
static bool pullSwitch(int32 index)
{
    ItemObj* item = items + index;
    int16 yaw = item->angle.y;
    int32 x = item->pos.x + (sinRetail(yaw) * 400 >> FIXED_SHIFT);
    int32 z = item->pos.z + (cosRetail(yaw) * 400 >> FIXED_SHIFT);
    gGoalFloorY = item->pos.y;
    bool there = goTo(int32(item->room - rooms), x, z, false, 64);
    gGoalFloorY = NO_GOAL_Y;
    if (!there)
        return false;
    if (!turnTo(yaw, ANGLE(3))) {
        fail("couldn't face the switch");
        return false;
    }
    int32 state = item->state;
    for (int32 i = 0; i < 30 && lara()->state != Lara::STATE_SWITCH_DOWN && lara()->state != Lara::STATE_SWITCH_UP; i++) {
        step(IK_B);
    }
    if (lara()->state != Lara::STATE_SWITCH_DOWN && lara()->state != Lara::STATE_SWITCH_UP) {
        fail("Action didn't pull it");
        return false;
    }
    settle(120);
    if (item->state == state && item->goalState == state) {
        fail("the switch didn't move");
        return false;
    }
    return true;
}

// An underwater lever pulled: swum to in front of it, turned to face as it
// does, Action till it moves.
static bool pullLever(int32 index)
{
    ItemObj* item = items + index;
    int16 yaw = item->angle.y;
    int32 x = item->pos.x + (sinRetail(yaw) * 300 >> FIXED_SHIFT);
    int32 z = item->pos.z + (cosRetail(yaw) * 300 >> FIXED_SHIFT);
    gGoalY = item->pos.y - 256;
    bool there = goTo(int32(item->room - rooms), x, z, false, 160);
    gGoalY = NO_GOAL_Y;
    if (!there)
        return false;
    // a lever just under the surface: she treads at the top over it (too
    // near it for a dive), so down to its height (it's pulled under water)
    int32 y = item->pos.y - 256;
    bool shallow = lara()->waterState == WATER_STATE_SURFACE && y - lara()->pos.y <= 384;
    if (shallow) {
        y = item->pos.y + 64;
    }
    // at rest in front of it: let the glide die, come back, till she stops close
    for (int32 tries = 0; tries < 6; tries++)
    {
        for (int32 i = 0; i < 60 && lara()->vSpeed > 0; i++) {
            step(0);
        }
        int32 ddx = x - lara()->pos.x, ddy = y - lara()->pos.y, ddz = z - lara()->pos.z;
        int32 off = int32(sqrt(double(ddx) * ddx + double(ddy) * ddy + double(ddz) * ddz));
        if (off < 320 && (!shallow || lara()->waterState == WATER_STATE_UNDER))
            break;
        swimTo(x, y, z, 120);
    }
    int32 state = item->state;
    for (int32 i = 0; i < 120; i++)
    {
        if (item->state != state || item->goalState != state)
            break;
        // levelled first: steeper than 80 degrees the lever can't be pulled
        // (and treading keeps the pitch she swam up or down at)
        int16 d = int16(yaw - lara()->angle.y);
        uint32 k = IK_B;
        if (lara()->angle.x > ANGLE(30)) {
            k = IK_UP;
        } else if (lara()->angle.x < -ANGLE(30)) {
            k = IK_DOWN;
        } else if (d > ANGLE(6)) {
            k = IK_RIGHT;
        } else if (d < -ANGLE(6)) {
            k = IK_LEFT;
        }
        step(k);
    }
    // the pull's animation played out (she treads water again)
    for (int32 i = 0; i < 30; i++) {
        step(0);
    }
    for (int32 i = 0; i < 180 && lara()->state != Lara::STATE_UW_TREAD; i++) {
        step(0);
    }
    if (item->state == state && item->goalState == state) {
        fail("the lever didn't move");
        return false;
    }
    return true;
}

// A movable block moved a sector at a time `times` times toward heading (a
// quarter turn): pushed, Lara behind it facing that way, or pulled, Lara in
// front facing back; Action held till she takes hold, then forward or back.
static bool moveBlock(int32 index, int16 heading, int32 times, bool pull)
{
    ItemObj* block = items + index;
    for (int32 t = 0; t < times; t++)
    {
        int32 dx = sinRetail(heading) >> (FIXED_SHIFT - 10), dz = cosRetail(heading) >> (FIXED_SHIFT - 10);  // 1024 a sector
        int32 side = pull ? 1 : -1;
        int32 sx = block->pos.x + side * dx * 600 / 1024, sz = block->pos.z + side * dz * 600 / 1024;
        int16 face = pull ? int16(heading + ANGLE_180) : heading;
        int32 bx = block->pos.x, bz = block->pos.z;
        if (!goTo(int32(block->room - rooms), sx, sz, false, 48) || !turnTo(face, ANGLE(1))) {
            fail("couldn't stand at the block");
            return false;
        }
        for (int32 i = 0; i < 40 && lara()->state != Lara::STATE_BLOCK_READY; i++) {
            step(IK_B);
        }
        if (lara()->state != Lara::STATE_BLOCK_READY) {
            fail("couldn't take hold of the block");
            return false;
        }
        for (int32 i = 0; i < 200 && block->pos.x == bx && block->pos.z == bz; i++) {
            step(IK_B | (pull ? IK_DOWN : IK_UP));
        }
        for (int32 i = 0; i < 200 && (block->flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_ACTIVE; i++) {
            step(IK_B);     // the move played out
        }
        settle(60);
        if (abs(block->pos.x - bx) + abs(block->pos.z - bz) < 1000) {
            fail("the block didn't move");
            return false;
        }
    }
    return true;
}

// A key or puzzle item put in its hole: stood in front of it as at a
// switch, Action opens the ring on what can be used there, left turns it to
// the item that fits, Action uses it.
static bool useHole(int32 index)
{
    ItemObj* hole = items + index;
    InvSlot slot;
    // Midas's hand: a lead bar, from 620 off, facing it (within 512 of it she
    // turns to gold)
    bool midas = hole->type == ITEM_MIDAS_HAND;
    if (hole->type >= ITEM_KEYHOLE_1 && hole->type <= ITEM_KEYHOLE_4) {
        slot = InvSlot(SLOT_KEY_ITEM_1 + (hole->type - ITEM_KEYHOLE_1));
    } else if (hole->type >= ITEM_PUZZLEHOLE_1 && hole->type <= ITEM_PUZZLEHOLE_4) {
        slot = InvSlot(SLOT_PUZZLE_1 - (hole->type - ITEM_PUZZLEHOLE_1));
    } else if (midas) {
        slot = SLOT_LEADBAR;
    } else {
        fail("not a keyhole or a puzzle hole");
        return false;
    }
    if (!inventory.counts[slot]) {
        fail("nothing to put in it");
        return false;
    }
    int32 had = inventory.counts[slot];
    int16 yaw = hole->angle.y;
    bool there = false;
    for (int32 side = 0; side < (midas ? 4 : 1) && !there; side++)
    {
        // (Midas's hand: whichever side of it she can reach)
        if (side) {
            yaw += ANGLE_90;
        }
        int32 off = midas ? 620 : 400;
        int32 x = hole->pos.x + (sinRetail(yaw) * off >> FIXED_SHIFT);
        int32 z = hole->pos.z + (cosRetail(yaw) * off >> FIXED_SHIFT);
        gGoalFloorY = midas ? NO_GOAL_Y : hole->pos.y;
        there = goTo(int32(hole->room - rooms), x, z, false, midas ? 48 : 64);
        gGoalFloorY = NO_GOAL_Y;
    }
    if (!there || !turnTo(midas ? int16(yaw + ANGLE_180) : yaw, ANGLE(3))) {
        fail("couldn't stand at the hole");
        return false;
    }
    for (int32 i = 0; i < 30 && inventory.state == INV_STATE_NONE; i++) {
        step(IK_B);
    }
    for (int32 i = 0; i < 90 && inventory.state != INV_STATE_READY; i++) {
        step(0);
    }
    for (int32 t = 0; t < inventory.itemsCount + 1 && inventory.itemsList[inventory.itemIndex] != slot; t++)
    {
        step(IK_LEFT);
        for (int32 i = 0; i < 30 && inventory.state != INV_STATE_READY; i++) {
            step(0);
        }
    }
    if (inventory.itemsList[inventory.itemIndex] != slot) {
        fail("the item isn't on the ring");
        return false;
    }
    // Action once on the item; then nothing till the ring has shut, or a
    // press on the way out reaches her as a jump
    ringTake(slot);
    // in: the item gone from the ring (the hole's own status is cleared again
    // when what it opens is triggered)
    for (int32 i = 0; i < 200 && inventory.counts[slot] == had; i++) {
        step(0);
    }
    settle(150);
    if (inventory.counts[slot] == had) {
        fail("the item didn't go in");
        return false;
    }
    return true;
}

// A break-away tile brought down: stood on the sector beside it (the side
// she steps onto it from heading DEG, or any she can reach), a walk onto it
// starts it shaking and she gets back off before it falls; tried a few ways.
static bool collapse(int32 index, int32 deg)
{
    ItemObj* tile = items + index;
    if (tile->type != ITEM_TRAP_FLOOR) {
        fail("not a break-away tile");
        return false;
    }
    int32 tsx = tile->pos.x >> 10, tsz = tile->pos.z >> 10, top = tile->pos.y - 512;
    static int32 path[1024];
    static uint32 keys[BOT_TRIAL_TICKS];
    for (int32 d = 0; d < 4 && tile->state == 0; d++)
    {
        int32 dx = kDirX[d], dz = kDirZ[d];     // from the tile to the side she stands on
        int16 heading = int16(phd_atan(-dz, -dx));
        if (deg >= 0 && abs(int16(heading - int16(deg * 0x10000 / 360))) > ANGLE(10))
            continue;
        int32 sx = ((tsx + dx) << 10) + 512, sz = ((tsz + dz) << 10) + 512;
        Spot side = spotAt(tile->room, sx, top - 256, sz);
        obstaclesFind();
        if (side.floor == WALL || abs(side.floor - top) > 64 || trapAt(tsx + dx, tsz + dz, side.floor) ||
            !sectorPath(int32(side.room - rooms), sx, sz, path, X_COUNT(path)))
            continue;
        if (!goTo(int32(side.room - rooms), sx, sz, true, 64) || !settle() || !turnTo(heading, ANGLE(3)))
            return false;
        int32 bestScore = -1, bestTicks = 0;
        for (int32 way = 0; way < 3; way++)
        {
            int32 ticks = 0;
            int32 score = trial([&]() -> int32 {
                int32 i = 0;
                for (; i < 120 && tile->state == 0; i++) {
                    step(IK_UP | IK_L);
                }
                if (way != 1)
                {
                    for (int32 t = 0; t < 30 && !standing(); t++) {
                        step(0);
                    }
                }
                for (int32 t = 0; t < 60 && ((lara()->pos.x >> 10) != tsx + dx || (lara()->pos.z >> 10) != tsz + dz); t++) {
                    step(way == 2 ? IK_DOWN : (IK_DOWN | IK_A));
                }
                for (int32 t = 0; t < 150 && tile->state < 2; t++) {
                    step(0);
                }
                settle();
                // back on her floor, on that side (a hop back may land a sector further)
                const Lara* l = lara();
                int32 back = ((l->pos.x >> 10) - tsx) * dx + ((l->pos.z >> 10) - tsz) * dz;
                if (tile->state < 2 || !standing() || back < 1 || back > 2 || abs(l->pos.y - side.floor) > 64)
                    return -1;
                return l->health;
            }, keys, &ticks);
            if (score > bestScore || (score == bestScore && score >= 0 && ticks < bestTicks))
            {
                bestScore = score;
                bestTicks = ticks;
                memcpy(gJumpBest, keys, ticks * sizeof(uint32));
            }
        }
        if (bestScore >= 0)
        {
            play(gJumpBest, bestTicks);
            return true;
        }
    }
    if (tile->state != 0)
        return true;
    fail("couldn't bring the tile down");
    return false;
}

// A run that doesn't stop, straight from spot to spot, over break-away tiles
// (each falls a while after she steps on it): turned to the first spot
// stood, then forward held through them all; true once she stands at the
// last on its floor. walk: walked instead, spot to spot close (round a
// boulder resting in a corridor's turn, where the planner sees no way).
// A race through spots (two timed switches far apart): run on without a stop,
// turned on the run toward the next spot from 400 short of each, so a corner
// costs little speed; no trial, played as it goes. True once at the last.
static bool race(const int32* xz, int32 count)
{
    holster();
    if (!turnTo(headingTo(xz[0], xz[1]), ANGLE(5)))
        return false;
    int32 k = 0;
    for (int32 i = 0; i < 30 * 60 && k < count && lara()->health > 0; i++)
    {
        const Lara* l = lara();
        if (distTo(xz[k * 2], xz[k * 2 + 1]) < (k == count - 1 ? 200 : 400))
        {
            k++;
            continue;
        }
        int16 err = int16(headingTo(xz[k * 2], xz[k * 2 + 1]) - l->angle.y);
        uint32 keys = IK_UP;
        if (err > ANGLE(3)) {
            keys |= IK_RIGHT;
        } else if (err < -ANGLE(3)) {
            keys |= IK_LEFT;
        }
        step(keys);
    }
    for (int32 i = 0; i < 40 && !(standing() && lara()->hSpeed == 0); i++) {
        step(0);
    }
    return k >= count && lara()->health > 0;
}

static bool dash(Room* room, const int32* xz, int32 count, bool walk = false)
{
    static uint32 keys[BOT_TRIAL_TICKS];
    int32 lx = xz[count * 2 - 2], lz = xz[count * 2 - 1];
    Spot to = spotAt(room, lx, lara()->pos.y - 1024, lz);
    int32 ticks = 0;
    int32 score = trial([&]() -> int32 {
        static bool tell = getenv("BOT_DASH") != NULL;     // debugging: where a dash or creep went
        if (!gDashJump) {
            holster();
        }
        // a rush goes as she stands (a timer runs): turned roughly, off at once
        if ((!gDashJump && !settle()) || !turnTo(headingTo(xz[0], xz[1]), gDashJump ? ANGLE(30) : ANGLE(2)))
        {
            if (tell) {
                fprintf(stderr, "  dash: didn't stand turned: Lara at %d,%d state %d gun %d\n", lara()->pos.x, lara()->pos.z, lara()->state,
                        lara()->extraL->weaponState);
            }
            return -1;
        }
        for (int32 k = 0; k < count; k++)
        {
            if (!goStraight(xz[k * 2], xz[k * 2 + 1], walk ? (k == count - 1 ? 96 : 48) : (k == count - 1 ? 128 : 256), walk, 30 * 20))
            {
                if (tell) {
                    fprintf(stderr, "  dash: not to spot %d: Lara at %d,%d state %d\n", k, lara()->pos.x, lara()->pos.z, lara()->state);
                }
                return -1;
            }
            if (tell) {
                fprintf(stderr, "  dash: spot %d at tick %d: Lara at %d,%d\n", k, gTick, lara()->pos.x, lara()->pos.z);
            }
        }
        if (gDashJump)
            return lara()->health > 0 ? lara()->health : -1;    // a rush ends on the run, at the last spot
        if (!settle())
            return -1;
        const Lara* l = lara();
        bool there = (l->pos.x >> 10) == (lx >> 10) && (l->pos.z >> 10) == (lz >> 10) && abs(l->pos.y - to.floor) < 128;
        if (tell && !there) {
            fprintf(stderr, "  dash: ended at %d,%d,%d (floor %d)\n", l->pos.x, l->pos.y, l->pos.z, to.floor);
        }
        return (there && l->health > 0) ? l->health : -1;
    }, keys, &ticks);
    if (score < 0)
    {
        fail("the run didn't get there");
        return false;
    }
    play(keys, ticks);
    return true;
}

// To a spot past something that swings or sweeps (blades): stood still a
// while first, each wait up to MAXWAIT tried; the one that gets her there
// with the most health, then soonest, is played.
static bool timed(int32 roomIndex, int32 x, int32 z, int32 maxWait, bool straight)
{
    static uint32 keys[BOT_TRIAL_TICKS];
    int32 bestScore = -1, bestTicks = 0;
    for (int32 w = 0; w <= maxWait; w += 3)
    {
        int32 ticks = 0;
        int32 score = trial([&]() -> int32 {
            for (int32 i = 0; i < w; i++) {
                step(0);
            }
            if (!straight) {
                return goTo(roomIndex, x, z, false, 160) ? lara()->health : -1;
            }
            gDashJump = true;   // by running jumps where the way is long (a jump past both chomping blades)
            bool ran = turnTo(headingTo(x, z), ANGLE(4)) && goStraight(x, z, 160, false);
            gDashJump = false;
            if (!ran || !settle())
                return -1;
            return lara()->health > 0 ? lara()->health : -1;
        }, keys, &ticks);
        if (score > bestScore || (score == bestScore && score >= 0 && ticks < bestTicks))
        {
            bestScore = score;
            bestTicks = ticks;
            memcpy(gJumpBest, keys, ticks * sizeof(uint32));
        }
    }
    if (bestScore < 0) {
        fail("no wait got her there");
        return false;
    }
    play(gJumpBest, bestTicks);
    return true;
}

// To a spot through a hall of Damocles swords: walked there; the tick one
// starts to fall (at her, drifting to where she stood) a hop back, still
// till it's down, then on (Stella: a step at a time, listening for them).
static bool swordsTo(int32 roomIndex, int32 x, int32 z)
{
    for (int32 round = 0; round < 40; round++)
    {
        gWatchSwords = true;
        bool there = goTo(roomIndex, x, z, true, 320);
        gWatchSwords = false;
        if (there)
            return true;
        if (lara()->health <= 0)
            return false;
        if (!swordFalling())
        {
            // no way the planner sees: a sword come down in a doorway. Walked
            // round it (beside it, each side tried), then on
            const ItemObj* sword = NULL;
            for (int32 i = 0; i < level.itemsCount; i++)
            {
                const ItemObj* item = items + i;
                if (item->type == ITEM_TRAP_SWORD && item->room && item->pos.y >= item->roomFloor &&
                    distTo(item->pos.x, item->pos.z) < 1536 && (!sword || distTo(item->pos.x, item->pos.z) < distTo(sword->pos.x, sword->pos.z)))
                    sword = item;
            }
            if (!sword)
                return false;
            // to a spot round it from which the planner sees a way on (the
            // nearest the goal of those she gets to with the most health)
            static uint32 keys[BOT_TRIAL_TICKS];
            static int32 path[1024];
            int32 bestScore = -1, bestTicks = 0, bestDist = 0;
            int32 gx = x - sword->pos.x, gz = z - sword->pos.z;
            double glen = X_MAX(1.0, sqrt(double(gx) * gx + double(gz) * gz));
            for (int32 dir = 0; dir < 16; dir++)
            {
                for (int32 r = 192; r <= 768; r += 64)
                {
                  // straight there, or by way of a spot back from it (away
                  // from the goal: round the blade from behind)
                  for (int32 staged = 0; staged < 2; staged++)
                  {
                    int32 bx = sword->pos.x + (sinRetail(int16(dir * 0x1000)) * r >> FIXED_SHIFT);
                    int32 bz = sword->pos.z + (cosRetail(int16(dir * 0x1000)) * r >> FIXED_SHIFT);
                    int32 sx = bx - int32(gx * 768 / glen), sz = bz - int32(gz * 768 / glen);
                    int32 ticks = 0;
                    int32 score = trial([&]() -> int32 {
                        if (staged && (!goTo(int32(lara()->room - rooms), sx, sz, true, 64) || swordFalling()))
                            return -1;
                        if (!goStraight(bx, bz, 48, true, 30 * 10) || !settle() || swordFalling())
                            return -1;
                        obstaclesFind();
                        return sectorPath(roomIndex, x, z, path, X_COUNT(path)) ? lara()->health : -1;
                    }, keys, &ticks);
                    int32 d = int32(sqrt(double(bx - x) * (bx - x) + double(bz - z) * (bz - z)));
                    if (score > bestScore || (score == bestScore && score >= 0 && d < bestDist))
                    {
                        bestScore = score;
                        bestTicks = ticks;
                        bestDist = d;
                        memcpy(gJumpBest, keys, ticks * sizeof(uint32));
                    }
                  }
                }
            }
            if (bestScore < 0)
            {
                fail("couldn't get round the sword");
                if (getenv("BOT_SWORDS"))
                {
                    obstaclesFind();
                    for (int32 i = 0; i < gObstaclesCount; i++)
                    {
                        const Obstacle &o = gObstacles[i];
                        if (o.maxX > lara()->pos.x - 2048 && o.minX < lara()->pos.x + 2048 && o.maxZ > lara()->pos.z - 2048 &&
                            o.minZ < lara()->pos.z + 2048)
                            fprintf(stderr, "  obstacle x %d..%d z %d..%d y %d..%d turned %d,%d about %d,%d: %d..%d %d..%d\n", o.minX,
                                    o.maxX, o.minZ, o.maxZ, o.minY, o.maxY, o.s, o.c, o.cx, o.cz, o.lminX, o.lmaxX, o.lminZ, o.lmaxZ);
                    }
                }
                return false;
            }
            play(gJumpBest, bestTicks);
            continue;
        }
        for (int32 i = 0; i < 14; i++) {
            step(IK_DOWN);
        }
        for (int32 i = 0; i < 120 && swordFalling(); i++) {
            step(0);
        }
        settle();
    }
    fail("the swords kept falling");
    return false;
}

static bool isCreature(const ItemObj* item)
{
    return item->type >= ITEM_WOLF && item->type <= ITEM_ADAM && item->type != ITEM_SKATEBOARD;
}

// The nearest creature awake and alive, or none.
// A threat to her where she is: one that flies or shoots, or one on her level
// (within four clicks); a bear pacing a floor far below her is no threat.
static bool isThreat(const ItemObj* item)
{
    switch (item->type)
    {
        case ITEM_BAT:
            // one circling high (bored or stalking, it may never come down)
            // is left alone till it dives
            return abs(item->pos.y - lara()->pos.y) <= 1536;
        case ITEM_MUTANT_1: case ITEM_MUTANT_2: case ITEM_CENTAUR: case ITEM_LARSON: case ITEM_PIERRE:
        case ITEM_SKATER: case ITEM_COWBOY: case ITEM_MR_T: case ITEM_NATLA:
            return true;
        default:
            return abs(item->pos.y - lara()->pos.y) <= 1024;
    }
}

static ItemObj* nearestFoe(int32 range)
{
    ItemObj* best = NULL;
    int32 bestDist = range;
    if (gFleeing)
        return NULL;
    for (ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive)
    {
        if (!isCreature(item) || item->health <= 0 || (gThreatsOnly && !isThreat(item)))
            continue;
        // left alone for half a minute while it keeps off her (till it hurts her)
        if (item == gKeepsOff && gTick < gKeepsOffUntil && lara()->health >= gKeepsOffHealth)
            continue;
        int32 d = distTo(item->pos.x, item->pos.z);
        if (d < bestDist) {
            best = item;
            bestDist = d;
        }
    }
    return best;
}

// Room behind her for a jump back: no drop, no wall, for dist.
static bool clearBehind(int32 dist)
{
    const Lara* l = lara();
    int32 x = l->pos.x - (sinRetail(l->angle.y) * dist >> FIXED_SHIFT);
    int32 z = l->pos.z - (cosRetail(l->angle.y) * dist >> FIXED_SHIFT);
    return clearWalk(x, z);
}

// Guns out, turned toward her target (or the nearest creature awake), Action
// held while she aims at it; a target she can't aim at for a while let go
// (Action released a tick), so she takes the best in front. Till none is
// left within range.
static bool gAimedFire;     // the route said `aimedfire on`: fights fire only aimed

struct FightStyle
{
    int32 deadband;     // turned toward the foe past this
    int32 tooClose;     // a jump back when the foe is nearer than this
    int32 letGo;        // ticks unaimed before a new target
};

static const FightStyle kFightStyles[] = {
    { ANGLE(8), 384, 20 }, { ANGLE(15), 384, 20 }, { ANGLE(8), 512, 12 }, { ANGLE(4), 256, 30 },
    { ANGLE(25), 0, 20 }, { ANGLE(8), 640, 20 }, { ANGLE(12), 384, 8 }, { ANGLE(6), 448, 40 },
};

static bool goStraight(int32 x, int32 z, int32 radius, bool walk, int32 maxTicks, bool wary);

static bool fight(const FightStyle &st, int32 range = 4096, int32 maxTicks = 30 * 90)
{
    ExtraInfoLara* e = lara()->extraL;
    int32 quiet = 0, unaimed = 0, untargeted = 0;
    for (int32 i = 0; i < maxTicks; i++)
    {
        if (lara()->health <= 0) {
            fail("died fighting");
            return false;
        }
        ItemObj* foe = nearestFoe(range);
        if (!foe)
        {
            if (++quiet > 30)
                break;
            step(0);
            continue;
        }
        quiet = 0;
        if (e->weaponState == WEAPON_STATE_FREE) {
            step(IK_C);     // draw
            step(0);
            continue;
        }
        if (lara()->health < 250 && standing() && (inventory.counts[SLOT_MEDIKIT_SMALL] || inventory.counts[SLOT_MEDIKIT_BIG]))
        {
            heal();
            continue;
        }
        ItemObj* target = e->armR.target;
        if (target && target->health > 0) {
            foe = target;
        }
        // on top of her (a bat at her head, too steep to aim at): a jump back
        // puts it in front
        if (distTo(foe->pos.x, foe->pos.z) < st.tooClose && abs(foe->pos.y - lara()->pos.y) < 1024 && standing() &&
            clearBehind(1536))
        {
            for (int32 j = 0; j < 12; j++) {
                step(IK_DOWN | IK_A | IK_B);
            }
            continue;
        }
        // no aim for two seconds with it near (over her, against a wall, no
        // room to jump back): two sectors off the way it's clear, then on
        untargeted = (!target && distTo(foe->pos.x, foe->pos.z) < 2048) ? untargeted + 1 : 0;
        if (untargeted > 60 && standing())
        {
            untargeted = 0;
            const Lara* l = lara();
            for (int32 q = 0; q < 4; q++)
            {
                int16 a = int16(l->angle.y + ANGLE_180 + q * ANGLE_90);
                int32 tx = l->pos.x + (sinRetail(a) * 2048 >> FIXED_SHIFT), tz = l->pos.z + (cosRetail(a) * 2048 >> FIXED_SHIFT);
                if (clearWalk(tx, tz))
                {
                    goStraight(tx, tz, 256, false, 90, false);
                    break;
                }
            }
            continue;
        }
        uint32 k = 0;
        int16 d = int16(headingTo(foe->pos.x, foe->pos.z) - lara()->angle.y);
        if (d > st.deadband) {
            k |= IK_RIGHT;
        } else if (d < -st.deadband) {
            k |= IK_LEFT;
        }
        // aimed at nothing, or still at one that's dead (the lock holds while
        // Action is held): let go a moment for a new target
        bool aimed = e->armR.aim || e->armL.aim;
        unaimed = (target && (!aimed || target->health <= 0)) ? unaimed + 1 : 0;
        if (e->weaponState == WEAPON_STATE_READY && unaimed < st.letGo &&
            (!gAimedFire || (target && aimed && target->health > 0))) {
            k |= IK_B;
        } else if (unaimed >= st.letGo) {
            unaimed = 0;    // let go a tick: a new target
        }
        step(k);
    }
    if (e->weaponState != WEAPON_STATE_FREE)
    {
        step(IK_C);     // holster
        step(0);
        settle(60);
    }
    return nearestFoe(range) == NULL;
}

// A fight played each way in kFightStyles in a trial, the one that leaves
// her the most health played for real.
// One tick of shooting from where she stands: guns drawn, turned to it,
// Action while it's near (let go now and then for a new aim).
static uint32 shootKeys(ItemObj* foe, int32 i)
{
    ExtraInfoLara* e = lara()->extraL;
    if (e->weaponState == WEAPON_STATE_FREE)
        return (i & 1) ? 0 : IK_C;
    uint32 k = 0;
    int16 d = int16(headingTo(foe->pos.x, foe->pos.z) - lara()->angle.y);
    if (d > ANGLE(8)) {
        k |= IK_RIGHT;
    } else if (d < -ANGLE(8)) {
        k |= IK_LEFT;
    }
    ItemObj* target = e->armR.target;
    bool aimed = (e->armR.aim || e->armL.aim) && target && target->health > 0;
    if (e->weaponState == WEAPON_STATE_READY && distTo(foe->pos.x, foe->pos.z) < 8192 && (aimed || (i & 15) < 12)) {
        k |= IK_B;
    }
    if (!aimed && distTo(foe->pos.x, foe->pos.z) < 512 && foe->pos.y < lara()->pos.y - 400) {
        k = IK_DOWN | IK_L;     // over her head (a bat biting) the guns can't reach it: walked back from under it
    }
    return k;
}

// Whether a side jump lands where she stands now, not down off a ledge: the
// floor along its way (a jump covers about 2,000) no lower than a click, or a
// wall that stops her first.
static bool sideJumpLands(bool left)
{
    const Lara* l = lara();
    int16 a = int16(l->angle.y + (left ? -ANGLE_90 : ANGLE_90));
    for (int32 d = 512; d <= 2048; d += 512)
    {
        int32 x = l->pos.x + (sinRetail(a) * d >> FIXED_SHIFT), z = l->pos.z + (cosRetail(a) * d >> FIXED_SHIFT);
        Spot sp = spotAt(l->room, x, l->pos.y - 256, z);
        if (sp.floor == WALL || sp.floor < l->pos.y - 256)
            return true;
        if (sp.floor > l->pos.y + 256)
            return false;
    }
    return true;
}

// Shot at while she jumps side to side facing it, as Stella fights the
// centaur: a rocket flies to where she was when it fired. Turned to it
// between jumps; a jump that met a wall (straight up) sends the next one the
// other way, and one that would take her off a ledge goes the other way (or
// not at all). Only an aimed gun fires (the uzis' ammo is short).
static bool dodge(ItemObj* foe, int32 most)
{
    bool left = true;
    int32 was = -1;
    for (int32 i = 0; i < most && foe->health > 0 && lara()->health > 0; i++)
    {
        const Lara* l = lara();
        const ExtraInfoLara* e = l->extraL;
        if (l->state != was) {
            if (l->state == Lara::STATE_JUMP_LEFT) {
                left = false;
            } else if (l->state == Lara::STATE_JUMP_RIGHT) {
                left = true;
            } else if (l->state == Lara::STATE_JUMP_UP) {
                left = !left;
            }
            was = l->state;
        }
        if (e->weaponState == WEAPON_STATE_FREE) {
            step((i & 1) ? 0 : IK_C);
            continue;
        }
        uint32 k = 0;
        bool aimed = (e->armR.aim || e->armL.aim) && e->armR.target == foe;
        if (e->weaponState == WEAPON_STATE_READY && aimed) {
            k |= IK_B;
        }
        bool turning = l->state == Lara::STATE_TURN_LEFT || l->state == Lara::STATE_TURN_RIGHT || l->state == Lara::STATE_TURN_FAST;
        if (l->state == Lara::STATE_STOP || turning) {
            int16 d = int16(headingTo(foe->pos.x, foe->pos.z) - l->angle.y);
            if (abs(d) > ANGLE(turning ? 8 : 20)) {
                k |= d > 0 ? IK_RIGHT : IK_LEFT;
            } else if (l->state == Lara::STATE_STOP && distTo(foe->pos.x, foe->pos.z) < 8192) {
                if (!sideJumpLands(left)) {
                    left = !left;
                }
                if (sideJumpLands(left)) {
                    k |= IK_A | (left ? IK_LEFT : IK_RIGHT);
                }
            }
        } else if (l->state == Lara::STATE_COMPRESS) {
            k |= IK_A | (left ? IK_LEFT : IK_RIGHT);    // the jump's way is read as she crouches
        }
        step(k);
    }
    for (int32 i = 0; i < 60 && !standing(); i++) {
        step(0);
    }
    return foe->health <= 0;
}

// Shot at from as far off as a box lets her keep (the Great Pyramid's
// mutant: slow, a grab that kills up close): nearer than `near` she runs to
// the box's corner farthest from it, else turns to it and fires aimed.
static bool kite(ItemObj* foe, int32 x0, int32 z0, int32 x1, int32 z1, int32 near, int32 most, bool untilEmpty = false)
{
    int32 tx = 0, tz = 0;
    bool fleeing = false;
    const int32 gun = lara()->extraL->weapon;
    for (int32 i = 0; i < most && foe->health > 0 && lara()->health > 0; i++)
    {
        // empty: done once the gun drawn at the start has no rounds left
        // (the route takes another and kites on)
        if (untilEmpty && playersExtra[0].ammo[gun] <= 0 && !fleeing)
            return true;
        // healed above 500: the great mutant (retail's AbortionControl)
        // chooses its grab only when she's at 500 or less, and its touch
        // takes 5 a tick before it chooses, so she's healed at 700
        if (lara()->health <= 700)
        {
            InvSlot slot = inventory.counts[SLOT_MEDIKIT_SMALL] ? SLOT_MEDIKIT_SMALL : SLOT_MEDIKIT_BIG;
            if (inventory.counts[slot] && ringUse(slot)) {
                printf("  kite: a medipack, health %d\n", lara()->health);
                continue;
            }
        }
        const Lara* l = lara();
        const ExtraInfoLara* e = l->extraL;
        int32 d = distTo(foe->pos.x, foe->pos.z);
        // once it has chosen its grab (its state 6) the grab kills at its
        // touch whatever her health: run from it wherever it is
        const bool grabbing = foe->type == ITEM_ADAM && foe->state == 6;
        if (!fleeing && (d < near || grabbing))
        {
            // of the corners she isn't at, the one whose way there keeps
            // farthest from it (cornered, she runs on along an edge, not
            // past it across the box)
            double best = -1;
            for (int32 c = 0; c < 4; c++)
            {
                int32 cx = (c & 1) ? x1 : x0, cz = (c & 2) ? z1 : z0;
                if (distTo(cx, cz) < 300)
                    continue;
                double sx = cx - l->pos.x, sz = cz - l->pos.z;
                double fx = foe->pos.x - l->pos.x, fz = foe->pos.z - l->pos.z;
                double t = (fx * sx + fz * sz) / (sx * sx + sz * sz);
                t = t < 0 ? 0 : (t > 1 ? 1 : t);
                double clear = hypot(fx - t * sx, fz - t * sz);
                if (clear > best) {
                    best = clear;
                    tx = cx;
                    tz = cz;
                }
            }
            fleeing = true;
        }
        if (fleeing)
        {
            if (distTo(tx, tz) < 300)
            {
                fleeing = false;
                continue;
            }
            int16 err = int16(headingTo(tx, tz) - l->angle.y);
            uint32 k = abs(err) > ANGLE(60) ? 0 : IK_UP;
            // walked the last sector: a run's stop would carry her past the
            // corner, off the platform's edge
            if (k && distTo(tx, tz) < 1024) {
                k |= IK_L;
            }
            if (err > ANGLE(10)) {
                k |= IK_RIGHT;
            } else if (err < -ANGLE(10)) {
                k |= IK_LEFT;
            }
            step(k);
            continue;
        }
        if (e->weaponState == WEAPON_STATE_FREE)
        {
            step((i & 1) ? 0 : IK_C);
            continue;
        }
        uint32 k = 0;
        int16 dh = int16(headingTo(foe->pos.x, foe->pos.z) - l->angle.y);
        if (dh > ANGLE(8)) {
            k |= IK_RIGHT;
        } else if (dh < -ANGLE(8)) {
            k |= IK_LEFT;
        }
        bool aimed = (e->armR.aim || e->armL.aim) && e->armR.target == foe;
        if (e->weaponState == WEAPON_STATE_READY && aimed) {
            k |= IK_B;
        }
        step(k);
    }
    return foe->health <= 0;
}

static void holster()
{
    for (int32 i = 0; i < 60 && lara()->extraL->weaponState != WEAPON_STATE_FREE; i++) {
        step(i == 0 ? IK_C : 0);
    }
}

// The sector of its zone nearest her by the planner's way, on the ground
// (in the water for a creature of the water, y the depth she swims at): where
// she goes to be in its reach (false if none).
static bool lureSpot(ItemObj* foe, int32 &room, int32 &x, int32 &z, int32 &y)
{
    if (!foe->extraE)
        return false;   // no AI slot: it comes to nothing
    const Nav &nav = foe->extraE->nav;
    const uint16* zones = level.zones[gSaveGame.flipped][nav.zoneType];
    uint16 zone = zones[foe->room->getSector(foe->pos.x, foe->pos.z)->boxIndex];
    static int32 path[1024];
    obstaclesFind();
    sectorPath(int32(lara()->room - rooms), -0x400000, -0x400000, path, X_COUNT(path));
    bool swims = foe->type == ITEM_CROCODILE_WATER || foe->type == ITEM_RAT_WATER;
    int32 best = -1;
    for (int32 i = 0; i < gCellsCount; i++)
    {
        const Cell &c = gCells[i];
        if (c.water != swims || c.cost == 0x7FFFFFFF)
            continue;
        uint16 box = c.room->getSector(cellX(c), cellZ(c))->boxIndex;
        if (box == NO_BOX || zones[box] != zone || (level.boxes[box].overlap & nav.mask))
            continue;
        if (best < 0 || c.cost < gCells[best].cost)
            best = i;
    }
    if (best < 0)
        return false;
    room = int32(gCells[best].room - rooms);
    x = cellX(gCells[best]);
    z = cellZ(gCells[best]);
    y = swims ? X_MIN(gCells[best].top + 300, gCells[best].floor - 200) : NO_GOAL_Y;
    return true;
}

// A lure: into its zone, shot at as it comes, back to the spot before it's
// within near. Its score: her health, with 32 for each hit on it; < 0 if she
// didn't get back, it wasn't hit, or it cost her more than a fifth of her
// health (a bite: the next lure is safer).
static int32 lureTry(ItemObj* foe, int32 lroom, int32 lx, int32 ly, int32 lz, int32 sroom, int32 sx, int32 sz, int32 near)
{
    int32 hp = foe->health, health = lara()->health;
    holster();
    gFleeing = true;
    gGoalY = ly;    // in the water, the depth she waits at
    bool ok = goTo(lroom, lx, lz, false, 256);
    gGoalY = NO_GOAL_Y;
    for (int32 i = 0; ok && i < 30 * 60 && foe->health > 0 && distTo(foe->pos.x, foe->pos.z) >= near; i++)
    {
        if (lara()->health <= 0)
            return -1;
        step(ly == NO_GOAL_Y ? shootKeys(foe, i) : 0);
    }
    holster();
    ok = ok && goTo(sroom, sx, sz, false, 256);
    gFleeing = false;
    for (int32 i = 0; ok && i < (ly == NO_GOAL_Y ? 150 : 450); i++) {
        step(shootKeys(foe, i));    // (one of the water comes on after her a while)
    }
    int32 hits = hp - X_MAX(foe->health, 0);
    if (!ok || lara()->health <= 0 || hits <= 0 || health - lara()->health > 200)
        return -1;
    return hits * 32 + lara()->health;
}

// Stood where it can't reach her: turned to it and shot whenever it's near,
// up to 40 minutes. A creature hit while she's out of its zone runs from her
// till she's in it again (retail's Creature_Mood: escape, then attack only
// when she's in its zone), so after 15 quiet seconds (it far off; with
// `lures eager`, also running from her out of her aim, or out of her aim 45
// seconds: under her, too steep for the guns) she lures it (lureTry, the
// nearest it may come tried three ways, the best played).
static bool gLuresEager;    // the route said `lures eager` (the levels before it keep the far-off rule alone)

static bool shootFromHere(ItemObj* foe)
{
    int32 t0 = gTick;
    int32 sroom = int32(lara()->room - rooms), sx = lara()->pos.x, sz = lara()->pos.z;
    int32 lroom = 0, lx = 0, ly = NO_GOAL_Y, lz = 0;
    bool lure = lureSpot(foe, lroom, lx, lz, ly);
    if (lure) {
        printf("  lure spot: %d,%d room %d\n", lx, lz, lroom);
    }
    static uint32 keys[BOT_TRIAL_TICKS];
    // how near it may come before she's back: one of the water is fast there
    // (in and straight out again is tried first)
    static const int32 kNear[] = { 8192, 6144, 4096 }, kNearSwim[] = { 1 << 20, 12288, 8192 };
    const int32* nears = ly == NO_GOAL_Y ? kNear : kNearSwim;
    int32 quiet = 0, unaimed = 0;
    for (int32 i = 0; gTick - t0 < 30 * 60 * 40 && foe->health > 0; i++)
    {
        if (lara()->health <= 0) {
            fail("died at the safe spot");
            return false;
        }
        // shot at where she stands (Pierre, a gunman): a medipack while she has them
        if (lara()->health < 400 && standing() && (inventory.counts[SLOT_MEDIKIT_SMALL] || inventory.counts[SLOT_MEDIKIT_BIG])) {
            ringUse(inventory.counts[SLOT_MEDIKIT_SMALL] ? SLOT_MEDIKIT_SMALL : SLOT_MEDIKIT_BIG);
            continue;
        }
        const ExtraInfoLara* e = lara()->extraL;
        bool aimed = (e->armR.aim || e->armL.aim) && e->armR.target == foe;
        unaimed = aimed ? 0 : unaimed + 1;
        bool away = distTo(foe->pos.x, foe->pos.z) >= 8192 || (gLuresEager && ((foe->mood == MOOD_ESCAPE && !aimed) || unaimed > 30 * 45));
        quiet = away ? quiet + 1 : 0;
        if (lure && quiet > 30 * 15)
        {
            quiet = 0;
            int32 best = -1, bestNear = 0;
            for (int32 n = 0; n < int32(X_COUNT(kNear)); n++)
            {
                int32 near = nears[n];
                int32 score = trial([&]() { return lureTry(foe, lroom, lx, ly, lz, sroom, sx, sz, near); }, NULL, NULL);
                if (score > best) {
                    best = score;
                    bestNear = near;
                }
            }
            if (best >= 0)
            {
                int32 ticks = 0, hp = foe->health;
                trial([&]() { return lureTry(foe, lroom, lx, ly, lz, sroom, sx, sz, bestNear); }, keys, &ticks);
                play(keys, ticks);
                printf("  lure: back as it came within %d, %d hits on it, her health %d\n", bestNear, hp - X_MAX(foe->health, 0),
                       lara()->health);
            }
            continue;
        }
        step(shootKeys(foe, i));
    }
    if (foe->health > 0) {
        fail("couldn't kill it from the safe spot");
        return false;
    }
    printf("  fight from safety: %d s, health %d\n", (gTick - t0) / 30, lara()->health);
    // guns away (a switch wants her hands free)
    holster();
    settle(60);
    heal();
    return true;
}

// A creature too strong to fight in the open (the T-rex) fought from where
// it can't follow: a sector she can reach that lies in no box the creature
// walks (its zone, as its own pathfinding sees it) and two sectors from every
// one of them: the one whose way there crosses least of its ground, then with
// the most of its ground within shot (2 to 6 sectors off), then the nearest;
// run to, then shot from, standing.
static bool fightFromSafety(ItemObj* foe, int32 range)
{
    if (!foe->extraE || foe->extraE->nav.zoneType == ZONE_FLY)
        return false;
    const Nav &nav = foe->extraE->nav;
    const uint16* zones = level.zones[gSaveGame.flipped][nav.zoneType];
    uint16 zone = zones[foe->room->getSector(foe->pos.x, foe->pos.z)->boxIndex];
    // every sector she can reach: the planner's search with nowhere to stop
    static int32 path[1024];
    obstaclesFind();
    sectorPath(int32(lara()->room - rooms), -0x400000, -0x400000, path, X_COUNT(path));
    // how many of the sectors on her way to each lie in its zone (the fewer,
    // the less she meets it on the way)
    static int16 exposure[BOT_CELLS];
    for (int32 i = 0; i < gCellsCount; i++) {
        exposure[i] = -1;
    }
    for (int32 i = 0; i < gCellsCount; i++)
    {
        int32 chain[256], n = 0, c = i;
        while (c >= 0 && exposure[c] < 0 && n < 256)
        {
            chain[n++] = c;
            c = gCells[c].from;
        }
        int32 e = (c >= 0 && exposure[c] >= 0) ? exposure[c] : 0;
        while (n > 0)
        {
            const Cell &q = gCells[chain[--n]];
            uint16 box = q.room->getSector(cellX(q), cellZ(q))->boxIndex;
            e += (!q.water && box != NO_BOX && zones[box] == zone) ? 1 : 0;
            exposure[chain[n]] = int16(X_MIN(e, 0x7FFF));
        }
    }
    int32 best = -1, bestSeen = 0;
    for (int32 i = 0; i < gCellsCount; i++)
    {
        const Cell &c = gCells[i];
        if (c.water || c.cost == 0x7FFFFFFF || c.cost > 60 * 1024)
            continue;
        int32 cx = cellX(c), cz = cellZ(c);
        // out of its reach: two sectors from its ground, or past its bite
        // (1500, as the T-rex's) from its head at its ground's edge (the
        // T-rex's 2000 units ahead of it)
        int32 margin = X_MAX(2048, foe->headOffset + 1536);
        int32 nearest = 0x7FFFFFFF, seen = 0;
        for (int32 b = 0; b < level.boxesCount && nearest >= margin; b++)
        {
            const Box &box = level.boxes[b];
            if (zones[b] != zone || (box.overlap & nav.mask))
                continue;
            int32 dx = X_MAX(0, X_MAX((box.minX << 10) - cx, cx - (box.maxX << 10)));
            int32 dz = X_MAX(0, X_MAX((box.minZ << 10) - cz, cz - (box.maxZ << 10)));
            int32 d = X_MAX(dx, dz);
            // a ledge two clicks over its floor is out of its reach from
            // below (a bite reaches under a click up: retail's
            // CreatureAIInfo; a ground creature steps a click)
            if (c.floor > box.floor - 512) {
                nearest = X_MIN(nearest, d);
            }
            // (from high over it only what's far enough off to aim down at:
            // her guns go no steeper than 60 degrees, a 4:7 slope)
            int32 below = (box.floor - c.floor) * 4 / 7;
            if (d <= 6144 && (below <= 512 || d >= below)) {
                seen += (box.maxX - box.minX) * (box.maxZ - box.minZ);
            }
        }
        static bool tellSafe = getenv("BOT_SAFE") != NULL;
        if (tellSafe && nearest >= 2048) {
            fprintf(stderr, "  safe? %d,%d floor %d room %d: nearest %d seen %d exposure %d cost %d\n", cx, cz, c.floor,
                    int32(c.room - rooms), nearest, seen, exposure[i], c.cost);
        }
        if (nearest < margin || seen == 0)
            continue;
        if (best < 0 || exposure[i] < exposure[best] ||
            (exposure[i] == exposure[best] && (seen > bestSeen || (seen == bestSeen && c.cost < gCells[best].cost))))
        {
            best = i;
            bestSeen = seen;
        }
    }
    if (best < 0) {
        fail("no safe spot to fight it from");
        return false;
    }
    const Cell target = gCells[best];
    printf("  safe spot: %d,%d floor %d room %d (%d sectors of its ground within shot, %d of it on the way)\n", cellX(target),
           cellZ(target), target.floor, int32(target.room - rooms), bestSeen, exposure[best]);
    gFleeing = true;
    bool there = goTo(int32(target.room - rooms), cellX(target), cellZ(target), false, 256);
    gFleeing = false;
    if (!there)
        return false;
    return shootFromHere(foe);
}

// A creature that keeps off where her guns don't reach it (a bat hung in a
// shaft it can't come down): the nearest place she can get to that sees its
// aim point within her guns' range and no steeper than they aim (60 degrees,
// a 4:7 slope), and shot from there.
static bool hunt(ItemObj* foe)
{
    const AABBs &box = foe->getBoundingBox(false);
    int32 s, c;
    sincos(foe->angle.y, s, c);
    vec3i p = _vec3i((box.minX + box.maxX) / 2, box.minY + (box.maxY - box.minY) / 3, (box.minZ + box.maxZ) / 2);
    X_ROTXY(p.x, p.z, -s, c);
    Location to;
    to.pos = foe->pos + p;
    to.room = foe->room;

    static int32 path[1024];
    obstaclesFind();
    sectorPath(int32(lara()->room - rooms), -0x400000, -0x400000, path, X_COUNT(path));
    // from a sector's middle; where none sees it, from nearer a sector's
    // edges (a creature in the water under a grating is seen only from just
    // off the grating's hole)
    static const int16 kOff[][2] = { { 0, 0 },     { 192, 0 },   { -192, 0 },  { 0, 192 },    { 0, -192 },
                                     { 384, 0 },   { -384, 0 },  { 0, 384 },   { 0, -384 },   { 384, 384 },
                                     { -384, 384 }, { 384, -384 }, { -384, -384 } };
    int32 best = -1, bestOff = 0;
    for (int32 o = 0; o < int32(X_COUNT(kOff)) && best < 0; o++)
    {
        for (int32 i = 0; i < gCellsCount; i++)
        {
            const Cell &q = gCells[i];
            if (q.water || q.cost == 0x7FFFFFFF || (best >= 0 && q.cost >= gCells[best].cost))
                continue;
            Location from;
            from.pos = _vec3i(cellX(q) + kOff[o][0], q.floor - LARA_AIM_HEIGHT, cellZ(q) + kOff[o][1]);
            from.room = q.room->getRoom(from.pos.x, from.pos.y, from.pos.z);
            vec3i d = to.pos - from.pos;
            int32 flat = phd_sqrt(X_SQR(d.x) + X_SQR(d.z));
            if (X_SQR(flat) + X_SQR(d.y) > X_SQR(8192 - 512) || abs(d.y) * 4 > flat * 7)
                continue;
            Location seen = to;
            if (trace(from, seen)) {
                best = i;
                bestOff = o;
            }
        }
    }
    if (best < 0) {
        fail("nowhere in reach sees it");
        return false;
    }
    const Cell spot = gCells[best];
    int32 sx = cellX(spot) + kOff[bestOff][0], sz = cellZ(spot) + kOff[bestOff][1];
    printf("  hunt %d from %d,%d floor %d room %d\n", int32(foe - items), sx, sz, spot.floor, int32(spot.room - rooms));
    if (!goTo(int32(spot.room - rooms), sx, sz, false, bestOff ? 48 : 128))
        return false;
    gKeepsOff = NULL;
    return shootFromHere(foe);
}

// The hit points left in the creatures awake within range of her.
static int32 foesHealth(int32 range)
{
    int32 sum = 0;
    for (ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive)
    {
        if (isCreature(item) && item->health > 0 && distTo(item->pos.x, item->pos.z) < range)
            sum += item->health;
    }
    return sum;
}

static bool fightBest(int32 range)
{
    static uint32 keys[BOT_TRIAL_TICKS];
    static int32 depth;     // fights picked up again after one that only wore the creatures down
    int32 best = -1, bestTicks = 0, bestScore = -1;
    int32 health = lara()->health;
    int32 foes = foesHealth(range);
    int32 worn = -1, wornScore = 0x7FFFFFFF;    // the trial out of time that left them least, her at half or more
    bool untouched = false;     // a fight lost only by running out of time, not a scratch on her
    for (int32 v = 0; v < int32(X_COUNT(kFightStyles)); v++)
    {
        int32 ticks = 0;
        int32 score = trial([v, range, health, foes]() -> int32 {
            bool won = fight(kFightStyles[v], range);
            static bool tell = getenv("BOT_FIGHTS") != NULL;
            if (tell) {
                const ItemObj* foe = nearestFoe(range);
                fprintf(stderr, "  fight style %d at tick %d: %s, health %d, foe %d (health %d)%s%s\n", v, gTick, won ? "won" : "lost",
                        lara()->health, foe ? int32(foe - items) : -1, foe ? foe->health : 0, gFleeing ? " (fleeing)" : "",
                        gThreatsOnly ? " (threats only)" : "");
            }
            if (won)
                return lara()->health;
            int32 left = foesHealth(range);
            if (left < foes && lara()->health >= LARA_MAX_HEALTH / 2)
                return -1000 - left;    // worn down, not beaten
            return lara()->health >= health ? -2 : -1;
        }, NULL, NULL);
        untouched = untouched || score == -2;
        if (score <= -1000 && -1000 - score < wornScore) {
            wornScore = -1000 - score;
            worn = v;
        }
        if (score < 0) {
            score = -1;
        }
        if (score > bestScore)
        {
            bestScore = score;
            best = v;
            trial([v, range]() { return fight(kFightStyles[v], range) ? lara()->health : -1; }, keys, &ticks);
            bestTicks = ticks;
        }
    }
    if (best < 0 && worn >= 0 && depth < 4)
    {
        // none won in time, one wore them down: that one played, then again
        int32 ticks = 0;
        trial([worn, range]() { return fight(kFightStyles[worn], range) ? lara()->health : -1; }, keys, &ticks);
        play(keys, ticks);
        printf("  fight: style %d wore them down to %d hit points, health %d; again\n", worn, foesHealth(range), lara()->health);
        depth++;
        bool ok = fightBest(range);
        depth--;
        return ok;
    }
    if (best < 0)
    {
        ItemObj* foe = nearestFoe(range);
        // one that keeps its distance (a bat circling below, out of aim) and
        // in one of them never touches her: no fight, her way goes on
        if (untouched && foe)
        {
            printf("  no fight: %d keeps off\n", int32(foe - items));
            gKeepsOff = foe;
            gKeepsOffUntil = gTick + 30 * 30;
            gKeepsOffHealth = lara()->health;
            return true;
        }
        // every way died with her well down: a medipack (the small ones
        // while they do) and every way again
        InvSlot slot = (lara()->health > LARA_MAX_HEALTH / 2 || !inventory.counts[SLOT_MEDIKIT_BIG]) ? SLOT_MEDIKIT_SMALL : SLOT_MEDIKIT_BIG;
        if (foe && lara()->health < 700 && inventory.counts[slot] && ringUse(slot))
        {
            printf("  every way died: a medipack, health %d\n", lara()->health);
            return fightBest(range);
        }
        if (foe && fightFromSafety(foe, X_MAX(range, 8192)))
            return true;
        fail("every way of fighting died");
        return false;
    }
    printf("  fight: style %d of %d, health %d\n", best, int32(X_COUNT(kFightStyles)), bestScore);
    play(keys, bestTicks);
    return true;
}

// Guns out, standing.
static bool draw()
{
    ExtraInfoLara* e = lara()->extraL;
    if (!settle())
        return false;
    for (int32 i = 0; i < 60 && e->weaponState != WEAPON_STATE_READY; i++) {
        step(i == 0 ? IK_C : 0);
    }
    if (e->weaponState != WEAPON_STATE_READY) {
        fail("couldn't draw");
        return false;
    }
    return true;
}

// A tick replay (writeReplay's runs of keys) played from its first tick on,
// to the run's tick `until`: no level-end handling of the bot's own (the
// replay has the presses that took that run through it).
static bool playReplay(const char* path, int32 until)
{
    FILE* f = fopen(path, "r");
    if (!f) {
        fail("can't open the replay");
        return false;
    }
    char line[128];
    int32 at = 0;
    bool inLevelEnd = gInLevelEnd;
    gInLevelEnd = true;
    while (gTick < until && fgets(line, sizeof(line), f))
    {
        int32 count;
        char k[96];
        if (line[0] == '#' || sscanf(line, "%d %95s", &count, k) != 2)
            continue;   // the comment and start lines
        uint32 keys = parseBotKeys(k);
        for (int32 i = 0; i < count && gTick < until; i++, at++)
        {
            if (at == 0)
                continue;   // the run's first tick: run() steps it before the routes
            step(keys);
        }
    }
    fclose(f);
    gInLevelEnd = inLevelEnd;
    return true;
}

static bool expect(const char* what, int32 value)
{
    char why[96];
    bool ok;
    int32 have;
    if (!strcmp(what, "room")) {
        have = int32(lara()->room - rooms);
    } else if (!strcmp(what, "secrets")) {
        have = 0;
        for (int32 b = 0; b < 8; b++) {
            have += (gSaveGame.secrets >> b) & 1;
        }
    } else if (!strcmp(what, "pickups")) {
        have = gSaveGame.pickups;
    } else if (!strcmp(what, "kills")) {
        have = gSaveGame.kills;
    } else if (!strcmp(what, "alive")) {
        have = lara()->health > 0;
        value = 1;
    } else {
        fail("no such expectation");
        return false;
    }
    ok = (have == value);
    if (!ok)
    {
        snprintf(why, sizeof(why), "expected %s %d, have %d", what, value, have);
        fail(why);
    }
    return ok;
}

// An attempt block (attempt ROOM X Z [TRIES] ... end): a few steps by hand
// (keys, wait, face, goto, creep, rush) tried in trials, each `keys` line's ticks moved by
// up to three either way in all but the first try; the try that leaves her
// standing on the sector at X, Z in ROOM with the most health, then the
// fewest ticks, is played.
#define BOT_BLOCK_LINES 32
static char gBlock[BOT_BLOCK_LINES][256];
static int32 gBlockCount;

static bool blockTry(int32 roomIndex, int32 x, int32 z, int32 floor, int32 variant)
{
    int32 keysLine = 0;
    for (int32 i = 0; i < gBlockCount; i++)
    {
        char cmd[32], a[64], b[64], c[64];
        int32 n = sscanf(gBlock[i], "%31s %63s %63s %63s", cmd, a, b, c);
        if (n <= 0)
            continue;
        if (!strcmp(cmd, "keys") && n >= 3)
        {
            int32 ticks = atoi(b);
            if (variant > 0) {
                ticks += int32((uint32(variant) * 7919u + uint32(keysLine) * 104729u) % 7u) - 3;
            }
            keysLine++;
            uint32 k = parseBotKeys(a);
            for (int32 t = 0; t < ticks; t++) {
                step(k);
            }
        } else if (!strcmp(cmd, "wait") && n >= 2) {
            for (int32 t = atoi(a); t > 0; t--) {
                step(0);
            }
        } else if (!strcmp(cmd, "jumpkeys") && n >= 2) {
            if (!jumpKeys(parseBotKeys(a)))
                return false;
        } else if (!strcmp(cmd, "face") && n >= 2) {
            if (!turnTo(int16(atoi(a) * 0x10000 / 360)))
                return false;
        } else if (!strcmp(cmd, "goto") && n >= 4) {
            char d[64] = "", e[64] = "";
            sscanf(gBlock[i], "%*s %*s %*s %*s %63s %63s", d, e);
            bool walk = !strcmp(d, "walk");
            int32 radius = atoi(walk ? e : d);
            if (!goTo(atoi(a), atoi(b), atoi(c), walk, radius > 0 ? radius : 96))
                return false;
        } else if (!strcmp(cmd, "creep") && n >= 4) {
            // creep ROOM X Z: walked straight to within 24 of the spot (a hand move's start)
            if (!goStraight(atoi(b), atoi(c), 24, true) || !settle())
                return false;
        } else if (!strcmp(cmd, "rush") && n >= 4) {
            // a rush's spots run straight, as the route command's (no trial of its own)
            int32 xz[8];
            int32 count = sscanf(gBlock[i], "%*s %*s %d %d %d %d %d %d", xz, xz + 1, xz + 2, xz + 3, xz + 4, xz + 5) / 2;
            gDashJump = true;
            bool ran = count > 0 && turnTo(headingTo(xz[0], xz[1]), ANGLE(30));
            for (int32 k = 0; ran && k < count; k++) {
                ran = goStraight(xz[k * 2], xz[k * 2 + 1], k == count - 1 ? 128 : 256, false, 30 * 20);
            }
            gDashJump = false;
            if (!ran)
                return false;
        } else {
            return false;
        }
    }
    settle(150);
    const Lara* l = lara();
    return standing() && (l->pos.x >> 10) == (x >> 10) && (l->pos.z >> 10) == (z >> 10) && abs(l->pos.y - floor) < 128 &&
           l->health > 0;
}

static bool attempt(int32 roomIndex, int32 x, int32 z, int32 tries)
{
    Room* r = rooms + roomIndex;
    int32 floor = spotAt(r, x, (r->info->yTop + r->info->yBottom) / 2, z).floor;
    static uint32 keys[BOT_TRIAL_TICKS];
    static uint32 best[BOT_TRIAL_TICKS];
    int32 bestScore = -1, bestTicks = 0;
    for (int32 v = 0; v < tries; v++)
    {
        int32 ticks = 0;
        int32 score = trial([&]() -> int32 { return blockTry(roomIndex, x, z, floor, v) ? lara()->health : -1; }, keys, &ticks);
        if (score > bestScore || (score == bestScore && score >= 0 && ticks < bestTicks))
        {
            bestScore = score;
            bestTicks = ticks;
            memcpy(best, keys, ticks * sizeof(uint32));
        }
    }
    if (bestScore < 0) {
        fail("no try of the attempt got there");
        return false;
    }
    play(best, bestTicks);
    return true;
}

static void writeReplay(const char* path, const char* levelName, bool newGame)
{
    static const struct { const char* name; uint32 key; } names[] = {
        { "UP", IK_UP }, { "DOWN", IK_DOWN }, { "LEFT", IK_LEFT }, { "RIGHT", IK_RIGHT },
        { "A", IK_A }, { "B", IK_B }, { "C", IK_C }, { "X", IK_X }, { "Y", IK_Y }, { "Z", IK_Z },
        { "L", IK_L }, { "R", IK_R }, { "START", IK_SELECT }
    };
    FILE* f = fopen(path, "w");
    if (!f) {
        fprintf(stderr, "bot: can't write %s\n", path);
        return;
    }
    fprintf(f, "# the playtest bot's run (host/bot.h), %d ticks\n", gTick);
    fprintf(f, "start %s %s\n", levelName, newGame ? "newgame" : "kit");
    for (int32 i = 0; i < gTick;)
    {
        int32 j = i;
        while (j < gTick && gLog[j] == gLog[i]) {
            j++;
        }
        char k[96] = "";
        for (uint32 n = 0; n < X_COUNT(names); n++)
        {
            if (gLog[i] & names[n].key) {
                if (k[0]) {
                    strcat(k, "+");
                }
                strcat(k, names[n].name);
            }
        }
        fprintf(f, "%d %s\n", j - i, k[0] ? k : "-");
        i = j;
    }
    fclose(f);
}

// Spare runs: at a step's start, where Lara stands still, the run forks a copy of itself that sleeps there. When a
// step fails, the last copy with tries left is woken and plays on in the failed run's place, a moment later than it
// did (other creatures' moves, other rolls of the dice); with none left the route has failed. The last SPARE_KEPT
// steps have one, each woken SPARE_TRIES times at most. BOT_SPARES=0: none.
#define SPARE_KEPT  12
#define SPARE_TRIES 6
#define SPARE_WAKES 60      // a level's in all

struct SpareShared
{
    volatile int32 done, code, tick;
    volatile pid_t playing;         // the process the run is in now
    int32 wakes;
    uint8 used[8192];               // times woken, by the route's line
};
static SpareShared* gSpareShared;

struct Spare
{
    pid_t pid;
    int fd, line;
};
static Spare gSpares[SPARE_KEPT];
static int32 gSparesCount;

static void spareDrop(int32 i)
{
    kill(gSpares[i].pid, SIGKILL);
    waitpid(gSpares[i].pid, NULL, 0);
    close(gSpares[i].fd);
    gSparesCount--;
    memmove(gSpares + i, gSpares + i + 1, (gSparesCount - i) * sizeof(Spare));
}

static void sparesClear()
{
    while (gSparesCount) {
        spareDrop(gSparesCount - 1);
    }
    gSpareShared->wakes = 0;
    memset(gSpareShared->used, 0, sizeof(gSpareShared->used));
}

// a spare left at this step; a woken one comes out of here too, leaving another in its place first
static void spareLeave()
{
    int32 wait = 0;
    for (;;)
    {
        if (gSparesCount == SPARE_KEPT) {
            spareDrop(0);
        }
        int p[2];
        if (pipe(p) != 0)
            return;
        fflush(stdout);
        pid_t pid = fork();
        if (pid < 0)
        {
            close(p[0]);
            close(p[1]);
            break;
        }
        if (pid > 0)
        {
            close(p[0]);
            gSpares[gSparesCount++] = { pid, p[1], gLine };
            break;
        }
        close(p[1]);
        if (read(p[0], &wait, sizeof(wait)) != int(sizeof(wait))) {
            _exit(0);
        }
        close(p[0]);
        printf("AGAIN line %d tick %d: %d ticks later\n", gLine, gTick, wait);
    }
    for (; wait > 0; wait--) {
        step(0);
    }
}

// a step has failed: a spare plays on in this process's place (it doesn't come back), or false
static bool spareWake()
{
    static const int32 kWaits[SPARE_TRIES] = { 11, 37, 83, 4, 160, 290 };
    while (gSparesCount && gSpareShared->wakes < SPARE_WAKES)
    {
        const Spare s = gSpares[gSparesCount - 1];
        uint8 &used = gSpareShared->used[s.line];
        if (used == SPARE_TRIES)
        {
            spareDrop(gSparesCount - 1);
            continue;
        }
        const int32 wait = kWaits[used++];
        gSpareShared->wakes++;
        gSpareShared->playing = s.pid;
        fflush(stdout);
        if (write(s.fd, &wait, sizeof(wait)) == int(sizeof(wait))) {
            _exit(0);
        }
        spareDrop(gSparesCount - 1);
    }
    return false;
}

// a step a spare can be left at: Lara standing at rest, no sequence of keys under way
static bool spareHere(const char* cmd, const char* last)
{
    static const bool on = !getenv("BOT_SPARES") || atoi(getenv("BOT_SPARES"));
    static const char* const kNot[] = { "keys", "jumpkeys", "wait", "until", "untilfar", "expect", "face", "draw", "weapon",
                                        "aimedfire", "ignore", "lures", "probe", "explain" };
    const Lara* l = lara();
    if (!on || !l || l->health <= 0 || l->state != Lara::STATE_STOP || (l->flags & ITEM_FLAG_GRAVITY))
        return false;
    for (uint32 i = 0; i < X_COUNT(kNot); i++)
    {
        if (!strcmp(cmd, kNot[i]) || (i < 7 && i != 5 && !strcmp(last, kNot[i])))
            return false;
    }
    return true;
}

static int32 runRoutes(const char* routePaths, const char* outPath, const char* levelName, bool newGame);

// the routes, played in a process of their own that spares can take the place of
static int32 run(const char* routePaths, const char* outPath, const char* levelName, bool newGame)
{
    gSpareShared = (SpareShared*)mmap(NULL, sizeof(SpareShared), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    fflush(stdout);
    pid_t pid = fork();
    if (pid == 0)
    {
        gSpareShared->playing = getpid();
        int32 code = runRoutes(routePaths, outPath, levelName, newGame);
        sparesClear();
        fflush(stdout);
        gSpareShared->code = code;
        gSpareShared->tick = gTick;
        gSpareShared->done = 1;
        _exit(0);
    }
    while (!gSpareShared->done)
    {
        usleep(50000);
        waitpid(pid, NULL, WNOHANG);
        if (gSpareShared->playing && !gSpareShared->done && kill(gSpareShared->playing, 0) != 0 && errno == ESRCH)
        {
            usleep(200000);
            if (!gSpareShared->done && kill(gSpareShared->playing, 0) != 0)
            {
                printf("ROUTE FAILED: the game crashed or stopped\n");
                return 3;
            }
        }
    }
    gTick = gSpareShared->tick;
    return gSpareShared->code;
}

// The routes played from the first's level's start (already loaded), each on
// from where the last left her (its endlevel took her into the next level;
// the start line is the first's alone): 0 if every step was met.
static int32 runRoutes(const char* routePaths, const char* outPath, const char* levelName, bool newGame)
{
    for (int32 d = 0; d < int32(X_COUNT(gTrialOut)); d++)
    {
        gTrialOut[d] = (TrialOut*)mmap(NULL, sizeof(TrialOut), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
        if (gTrialOut[d] == MAP_FAILED) {
            fprintf(stderr, "bot: no shared memory\n");
            return 2;
        }
    }
    // the level's first tick, as the host's loop starts
    step(0);
    bool ok = true;
    for (const char* rp = routePaths; ok && *rp; rp = strchr(rp, ',') ? strchr(rp, ',') + 1 : "")
    {
    char routePath[512];
    snprintf(routePath, sizeof(routePath), "%.*s", int(strchr(rp, ',') ? strchr(rp, ',') - rp : strlen(rp)), rp);
    FILE* f = fopen(routePath, "r");
    if (!f) {
        fprintf(stderr, "bot: can't open %s\n", routePath);
        return 2;
    }
    printf("route %s from tick %d: medipacks %d big %d small, shotgun shells %d, magnum shots %d, uzi shots %d\n", routePath,
           gTick, inventory.counts[SLOT_MEDIKIT_BIG], inventory.counts[SLOT_MEDIKIT_SMALL], playersExtra[0].ammo[WEAPON_SHOTGUN] / 6,
           playersExtra[0].ammo[WEAPON_MAGNUMS], playersExtra[0].ammo[WEAPON_UZIS]);
    // the route in this process's own memory: the spares read on from it, each at its own place
    static char text[1 << 18];
    size_t length = fread(text, 1, sizeof(text), f);
    fclose(f);
    f = fmemopen(text, length, "r");
    sparesClear();
    char last[32] = "";
    char line[2048];    // a carry line holds the whole Progress in hex
    gLine = 0;
    bool levelEnded = false;
    while (ok && fgets(line, sizeof(line), f))
    {
        gLine++;
        if (char* hash = strchr(line, '#')) {
            *hash = 0;
        }
        char cmd[32], a[64], b[64], c[64], d[64], e[64], a6[64], a7[64], a8[64];
        int32 n = sscanf(line, "%31s %63s %63s %63s %63s %63s %63s %63s %63s", cmd, a, b, c, d, e, a6, a7, a8);
        if (n <= 0 || !strcmp(cmd, "start") || !strcmp(cmd, "carry"))     // the host reads both (a level's carry)
            continue;
        if (spareHere(cmd, last)) {
            spareLeave();
        }
        strcpy(last, cmd);
        int32 t0 = gTick;
        // (the level's end, reached in the step, jumps back here)
        bool ended = false;
        if (setjmp(gLevelEndJump)) {
            ended = true;
            ok = true;
            // what the step left set, jumped out of (a goto's threats-only fights)
            gThreatsOnly = false;
            gFleeing = false;
            gWalkSpikes = false;
            gGoalY = gGoalFloorY = NO_GOAL_Y;
            gGoalAir = false;
        }
        gLevelEndArmed = !ended;
        if (!ended && strcmp(cmd, "keys") && strcmp(cmd, "wait") && strcmp(cmd, "expect") && strcmp(cmd, "until")) {
            heal();
        }
        if (ended) {
        } else if (!strcmp(cmd, "goto") && n >= 4) {
            // goto ROOM X Z [walk|spikes] [RADIUS]: spikes, a walk through
            // spikes (walked, they don't hurt)
            gWalkSpikes = n >= 5 && !strcmp(d, "spikes");
            bool walk = n >= 5 && (!strcmp(d, "walk") || gWalkSpikes);
            int32 radius = (n >= 5 && !walk) ? atoi(d) : (n >= 6 ? atoi(e) : 0);
            ok = goTo(atoi(a), atoi(b), atoi(c), walk, radius > 0 ? radius : 96);
            gWalkSpikes = false;
        } else if (!strcmp(cmd, "goto3") && n >= 5) {
            // goto3 ROOM X Y Z [RADIUS]: to the floor at that height there
            gGoalFloorY = atoi(c);
            ok = goTo(atoi(a), atoi(b), atoi(d), false, n >= 6 && atoi(e) > 0 ? atoi(e) : 96);
            gGoalFloorY = NO_GOAL_Y;
        } else if (!strcmp(cmd, "face") && n >= 2) {
            ok = turnTo(int16(atoi(a) * 0x10000 / 360));
            if (!ok) {
                fail("couldn't turn");
            }
        } else if (!strcmp(cmd, "keys") && n >= 3) {
            uint32 k = parseBotKeys(a);
            for (int32 i = atoi(b); i > 0; i--) {
                step(k);
            }
        } else if (!strcmp(cmd, "jumpkeys") && n >= 2) {
            ok = jumpKeys(parseBotKeys(a));
            if (!ok) {
                fail("the jump didn't land her standing");
            }
        } else if (!strcmp(cmd, "wait") && n >= 2) {
            for (int32 i = atoi(a); i > 0; i--) {
                step(0);
            }
        } else if (!strcmp(cmd, "pickup") && n >= 2) {
            ok = pickup(atoi(a));
        } else if (!strcmp(cmd, "pickupdrop") && n >= 2) {
            // (none lying: taken already, with another from the same spot)
            int32 index = droppedItem(atoi(a));
            ok = index < 0 || pickup(index);
        } else if (!strcmp(cmd, "switch") && n >= 2) {
            ok = pullSwitch(atoi(a));
        } else if (!strcmp(cmd, "explain") && n >= 5) {
            // explain ROOM X Y Z: the moves the planner sees from that sector (Y above its floor)
            Spot sp = spotAt(rooms + atoi(a), atoi(b), atoi(c), atoi(d));
            Cell cl;
            cl.sx = int16(atoi(b) >> 10);
            cl.sz = int16(atoi(d) >> 10);
            cl.floor = sp.floor;
            cl.room = sp.room;
            printf("  explain %d,%d floor %d room %d:\n", cl.sx << 10, cl.sz << 10, cl.floor, int32(cl.room - rooms));
            for (int32 dir = 0; dir < 4; dir++)
            {
                Spot low, hi;
                Move m = moveBetween(cl, kDirX[dir], kDirZ[dir], low);
                bool climb = climbBetween(cl, kDirX[dir], kDirZ[dir], low, hi);
                printf("    dir %d,%d: move %d to floor %d ceiling %d room %d; climb %s %d\n", kDirX[dir], kDirZ[dir], m, low.floor,
                       low.ceiling, low.room ? int32(low.room - rooms) : -1, climb ? "yes" : "no", climb ? hi.floor : 0);
            }
            for (int32 dir = 0; dir < 8; dir++)
            {
                for (int32 gap = 1; gap <= 5; gap++)
                {
                    for (int32 look = 0; look < 2; look++)
                    {
                        Spot jb;
                        bool j = jumpBetween(cl, kJumpX[dir], kJumpZ[dir], gap, jb, look == 1);
                        int32 jx = (cl.sx + kJumpX[dir] * (gap + 1)) << 10, jz = (cl.sz + kJumpZ[dir] * (gap + 1)) << 10;
                        if (j) {
                            printf("    jump %d,%d gap %d%s: floor %d%s\n", kJumpX[dir], kJumpZ[dir], gap, look ? " (from above)" : "",
                                   jb.floor, blocked(jx + 512, jb.floor, jz + 512) ? " (in the way of something)" : "");
                        }
                    }
                }
            }
        } else if (!strcmp(cmd, "explainwater") && n >= 5) {
            // explainwater ROOM X Y Z: the water moves from that sector's stretch of water
            WaterCol w;
            if (!waterAt(rooms + atoi(a), atoi(b), atoi(c), atoi(d), w)) {
                printf("  no water there\n");
            } else {
                gCellsCount = 0;
                for (int32 i = 0; i < BOT_CELLS * 2; i++) {
                    gCellHash[i] = -1;
                }
                int32 c0 = cellFind(atoi(b) >> 10, atoi(d) >> 10, w.bottom, true, w.room, true);
                gCells[c0].top = w.top;
                gCells[c0].air = w.air;
                gCells[c0].cost = 0;
                waterMoves(c0, -1, -1);
                printf("  water at %d,%d room %d top %d bottom %d air %d:\n", atoi(b) >> 10 << 10, atoi(d) >> 10 << 10,
                       int32(w.room - rooms), w.top, w.bottom, w.air);
                for (int32 i = 1; i < gCellsCount; i++) {
                    printf("    to %d,%d %s floor %d top %d room %d move %d\n", gCells[i].sx << 10, gCells[i].sz << 10,
                           gCells[i].water ? "water" : "land", gCells[i].floor, gCells[i].top, int32(gCells[i].room - rooms),
                           gCells[i].move);
                }
            }
        } else if (!strcmp(cmd, "sector") && n >= 4) {
            // sector ROOM SX SZ: debugging, its raw fields and floor data
            const Room &room = rooms[atoi(a)];
            const Sector* sc = room.sectors + atoi(b) * room.info->zSectors + atoi(c);
            printf("    sector %d,%d of room %d: floorIndex %d box %d floor %d ceiling %d above %d below %d; data", atoi(b), atoi(c), atoi(a),
                   sc->floorIndex, sc->boxIndex, sc->floor, sc->ceiling, sc->roomAbove, sc->roomBelow);
            for (int32 k = 0; sc->floorIndex && k < 8; k++) {
                printf(" %04x", level.floors[sc->floorIndex + k]);
            }
            printf("\n");
        } else if (!strcmp(cmd, "portals") && n >= 2) {
            // portals ROOM: debugging, its sectors that lead on (sideways, up, down)
            const Room &room = rooms[atoi(a)];
            const RoomInfo* ri = room.info;
            for (int32 sz = 0; sz < ri->zSectors; sz++)
            {
                for (int32 sx = 0; sx < ri->xSectors; sx++)
                {
                    const Sector* sc = room.sectors + sx * ri->zSectors + sz;
                    Room* next = sc->getNextRoom();
                    if (next || sc->roomAbove != NO_ROOM || sc->roomBelow != NO_ROOM)
                        printf("    sector %d,%d (x %d z %d): floor %d ceiling %d side %d above %d below %d\n", sx, sz, (ri->x << 8) + (sx << 10),
                               (ri->z << 8) + (sz << 10), sc->floor << 8, sc->ceiling << 8, next ? int32(next - rooms) : -1,
                               sc->roomAbove == NO_ROOM ? -1 : sc->roomAbove, sc->roomBelow == NO_ROOM ? -1 : sc->roomBelow);
                }
            }
        } else if (!strcmp(cmd, "rooms") && n >= 4) {
            // rooms X Y Z: debugging, every room whose box holds the point, its sector there
            int32 x = atoi(a), y = atoi(b), z = atoi(c);
            for (int32 r = 0; r < level.roomsCount; r++)
            {
                const RoomInfo* ri = rooms[r].info;
                if (x < (ri->x << 8) || z < (ri->z << 8) || x >= (ri->x << 8) + (ri->xSectors << 10) ||
                    z >= (ri->z << 8) + (ri->zSectors << 10) || y < ri->yTop || y > ri->yBottom)
                    continue;
                const Sector* sc = rooms[r].getSector(x, z);
                Room* next = sc->getNextRoom();
                printf("    room %d alt %d (x %d z %d, %dx%d sectors, y %d..%d): sector floor %d ceiling %d above %d below %d portal %d\n", r, rooms[r].alternateRoom == NO_ROOM ? -1 : rooms[r].alternateRoom, ri->x << 8,
                       ri->z << 8, ri->xSectors, ri->zSectors, ri->yTop, ri->yBottom, sc->floor << 8, sc->ceiling << 8,
                       sc->roomAbove == NO_ROOM ? -1 : sc->roomAbove, sc->roomBelow == NO_ROOM ? -1 : sc->roomBelow,
                       next ? int32(next - rooms) : -1);
            }
        } else if (!strcmp(cmd, "spot") && n >= 5) {
            // spot ROOM X Y Z: debugging, the floor and ceiling there as the planner reads them
            Spot sp = spotAt(rooms + atoi(a), atoi(b), atoi(c), atoi(d));
            printf("    spot %d %d %d: room %d floor %d ceiling %d\n", atoi(b), atoi(c), atoi(d), int32(sp.room - rooms), sp.floor, sp.ceiling);
        } else if (!strcmp(cmd, "triggers") && n >= 2) {
            // triggers ACTION: debugging, each sector whose trigger has that action (7: the level's end)
            for (int32 r = 0; r < level.roomsCount; r++)
            {
                const RoomInfo* ri = rooms[r].info;
                for (int32 sx = 1; sx < ri->xSectors - 1; sx++)
                {
                    for (int32 sz = 1; sz < ri->zSectors - 1; sz++)
                    {
                        int32 x = (ri->x << 8) + (sx << 10) + 512, z = (ri->z << 8) + (sz << 10) + 512;
                        const Sector* sector = rooms[r].getSector(x, z);
                        if (sector->floor == NO_FLOOR)
                            continue;
                        int32 y = (sector->floor << 8) - 64;
                        int32 arg = triggerArg(rooms + r, x, y, z, atoi(a));
                        if (arg >= 0)
                            printf("    trigger %d: room %d at %d %d %d (sector %d,%d) arg %d (camera at %d %d %d, room %d)\n", atoi(a), r, x,
                                   y + 64, z, sx, sz, arg, level.cameras[arg].pos.x, level.cameras[arg].pos.y, level.cameras[arg].pos.z,
                                   level.cameras[arg].roomIndex);
                    }
                }
            }
        } else if (!strcmp(cmd, "floors") && n >= 5) {
            // floors X0 Z0 X1 Z1: debugging, each sector's floors from the top
            // down (every room stacked there), ceilings after the slash
            for (int32 sz = atoi(d) >> 10; sz >= (atoi(b) >> 10); sz--)
            {
                printf("    z %6d:", sz << 10);
                for (int32 sx = atoi(a) >> 10; sx <= (atoi(c) >> 10); sx++)
                {
                    int32 x = (sx << 10) + 512, z = (sz << 10) + 512, last = WALL;
                    char cellText[64] = "";
                    int32 len = 0;
                    for (int32 y = -12288; y <= 12288 && len < 48; y += 128)
                    {
                        for (int32 r = 0; r < level.roomsCount; r++)
                        {
                            const RoomInfo* ri = rooms[r].info;
                            if (x < (ri->x << 8) + 1024 || z < (ri->z << 8) + 1024 || x >= (ri->x << 8) + (ri->xSectors << 10) - 1024 ||
                                z >= (ri->z << 8) + (ri->zSectors << 10) - 1024 || y < ri->yTop || y > ri->yBottom)
                                continue;
                            Spot sp = spotAt(rooms + r, x, y, z);
                            if (sp.floor != WALL && sp.floor != last && sp.floor >= y && sp.floor - y < 128) {
                                len += snprintf(cellText + len, sizeof(cellText) - len, "%s%d", last == WALL ? "" : ",", sp.floor);
                                last = sp.floor;
                            }
                            break;
                        }
                    }
                    printf(" %13s", cellText[0] ? cellText : "-");
                }
                printf("\n");
            }
            printf("    x       :");
            for (int32 sx = atoi(a) >> 10; sx <= (atoi(c) >> 10); sx++) {
                printf(" %13d", sx << 10);
            }
            printf("\n");
        } else if (!strcmp(cmd, "obstacles") && n >= 3) {
            // obstacles X Z: debugging, every obstacle the planner sees within three sectors
            obstaclesFind();
            for (int32 i = 0; i < gObstaclesCount; i++)
            {
                const Obstacle &o = gObstacles[i];
                if (o.maxX < atoi(a) - 3072 || o.minX > atoi(a) + 3072 || o.maxZ < atoi(b) - 3072 || o.minZ > atoi(b) + 3072)
                    continue;
                printf("    obstacle x %d..%d y %d..%d z %d..%d turned %d,%d about %d,%d: x %d..%d z %d..%d\n", o.minX, o.maxX, o.minY, o.maxY,
                       o.minZ, o.maxZ, o.s, o.c, o.cx, o.cz, o.lminX, o.lmaxX, o.lminZ, o.lmaxZ);
            }
            for (int32 i = 0; i < level.itemsCount; i++)
            {
                const ItemObj* item = items + i;
                if ((!isCreature(item) && item->type != ITEM_TRAP_BOULDER && item->type != ITEM_TRAP_SWORD && item->type != ITEM_MOVING_OBJECT && item->type != ITEM_DOOR_3) || !item->room || abs(item->pos.x - atoi(a)) > 3072 || abs(item->pos.z - atoi(b)) > 3072)
                    continue;
                const AABBs &box = item->getBoundingBox(false);
                printf("    creature %d health %d at %d %d %d yaw %d: box x %d..%d y %d..%d z %d..%d\n", i, item->health, item->pos.x,
                       item->pos.y, item->pos.z, uint16(item->angle.y), box.minX, box.maxX, box.minY, box.maxY, box.minZ, box.maxZ);
            }
        } else if (!strcmp(cmd, "statics") && n >= 3) {
            // statics X Z: debugging, every static mesh within two sectors, its box as Lara meets it
            for (int32 r = 0; r < level.roomsCount; r++)
            {
                const Room &room = rooms[r];
                for (int32 i = 0; i < room.info->meshesCount; i++)
                {
                    const RoomMesh* mesh = room.data.meshes + i;
                    const StaticMesh* sm = level.staticMeshes + STATIC_MESH_ID(mesh->zf);
                    int32 x = (room.info->x << 8) + (int32(mesh->xy) >> 16);
                    int32 y = int32(mesh->xy) << 16 >> 16;
                    int32 z = (room.info->z << 8) + (int32(mesh->zf) >> 16);
                    if (abs(x - atoi(a)) > 2048 || abs(z - atoi(b)) > 2048)
                        continue;
                    AABBi box(sm->cbox);
                    boxRotateYQ(box, STATIC_MESH_QUADRANT(mesh->zf));
                    printf("    static room %d at %d %d %d: x %d..%d y %d..%d z %d..%d%s\n", r, x, y, z, x + box.minX, x + box.maxX,
                           y + box.minY, y + box.maxY, z + box.minZ, z + box.maxZ,
                           (sm->flags & STATIC_MESH_FLAG_NO_COLLISION) ? " (no collision)" : "");
                }
            }
        } else if (!strcmp(cmd, "teleport") && n >= 5) {
            // teleport ROOM X Y Z [DEG]: debugging only (the replay no longer plays the same)
            Lara* l = lara();
            l->pos = _vec3i(atoi(b), atoi(c), atoi(d));
            l->room = rooms + atoi(a);
            l->roomFloor = l->pos.y;
            if (n >= 6) {
                l->angle.y = int16(atoi(e) * 0x10000 / 360);
            }
            settle();
        } else if (!strcmp(cmd, "jumptest") && n >= 4) {
            // jumptest DX:DZ:GAP:FLOOR BACK RUN GRAB: one jump try, here, for real
            int32 jdx, jdz, gap, floor;
            sscanf(a, "%d:%d:%d:%d", &jdx, &jdz, &gap, &floor);
            Cell cl;
            cl.sx = int16(lara()->pos.x >> 10);
            cl.sz = int16(lara()->pos.z >> 10);
            cl.floor = lara()->pos.y;
            cl.room = lara()->room;
            ok = jumpTry(cl, jdx, jdz, gap, floor, atoi(b), atoi(c), n >= 5 && atoi(d));
        } else if ((!strcmp(cmd, "dash") || !strcmp(cmd, "creep") || !strcmp(cmd, "rush") || !strcmp(cmd, "race")) && n >= 4) {
            // dash ROOM X Z [X Z ...]: a run that doesn't stop through those spots (over break-away tiles);
            // creep: walked through them; rush: by running jumps where the way is long and straight
            // up to 8 spots read from the whole line (past the room); a creep
            // keeps to its first 3, as it always has
            int32 xz[16], count = 0;
            const int32 most = !strcmp(cmd, "creep") ? 3 : 8;
            const char* q = line;
            for (int32 skip = 0; skip < 2; skip++)
            {
                while (*q == ' ' || *q == '	')
                    q++;
                while (*q && *q != ' ' && *q != '	')
                    q++;
            }
            for (int32 v[2]; count < most && sscanf(q, "%d %d", v, v + 1) == 2; count++)
            {
                xz[count * 2] = v[0];
                xz[count * 2 + 1] = v[1];
                for (int32 skip = 0; skip < 2; skip++)
                {
                    while (*q == ' ' || *q == '	')
                        q++;
                    while (*q && *q != ' ' && *q != '	')
                        q++;
                }
            }
            if (!strcmp(cmd, "race"))
            {
                ok = race(xz, count);
                if (!ok) {
                    fail("the race didn't get there");
                }
            }
            else
            {
                gDashJump = !strcmp(cmd, "rush");
                ok = dash(rooms + atoi(a), xz, count, !strcmp(cmd, "creep"));
                gDashJump = false;
            }
        } else if (!strcmp(cmd, "swim") && n >= 4) {
            // swim X Y Z: straight there in the water (no planning: past a creature, a hole)
            ok = swimTo(atoi(a), atoi(b), atoi(c), 200);
            if (!ok) {
                fail("couldn't swim straight there");
            }
        } else if (!strcmp(cmd, "probe")) {
            probe();
        } else if (!strcmp(cmd, "reach") && n >= 4) {
            // reach ROOM X Z [glitch]: a way there by hops, searched (prints the hop lines it
            // plays); glitch: hops thrown up a wall (retail's wall glitch) count too
            gHopGlitch = n >= 5 && !strcmp(d, "glitch");
            ok = reach(rooms + atoi(a), atoi(b), atoi(c));
            gHopGlitch = false;
        } else if (!strcmp(cmd, "hop") && n >= 7) {
            // hop DEGREES OFF MOVE ROOM X Z [glitch]: a jump by hand (probe lists them) onto that sector
            gHopGlitch = n >= 8 && !strcmp(a7, "glitch");
            ok = hop(int16(int32(atof(a) * 0x10000 / 360 + 0.5)), atoi(b), atoi(c), rooms + atoi(d), atoi(e), atoi(a6));
            gHopGlitch = false;
        } else if (!strcmp(cmd, "leap") && n >= 4) {
            // leap ROOM X Z [FLOOR]: a jump from her sector to that spot, at any heading
            ok = leap(rooms + atoi(a), atoi(b), atoi(c), n >= 5 ? atoi(d) : NO_GOAL_Y);
        } else if (!strcmp(cmd, "attempt") && n >= 4) {
            // the block's lines, to its end
            gBlockCount = 0;
            char bl[256];
            while (fgets(bl, sizeof(bl), f))
            {
                gLine++;
                if (char* hash = strchr(bl, '#')) {
                    *hash = 0;
                }
                char w[32];
                if (sscanf(bl, "%31s", w) == 1 && !strcmp(w, "end"))
                    break;
                if (gBlockCount < BOT_BLOCK_LINES) {
                    snprintf(gBlock[gBlockCount++], sizeof(gBlock[0]), "%s", bl);
                }
            }
            ok = attempt(atoi(a), atoi(b), atoi(c), n >= 5 ? atoi(d) : 24);
        } else if (!strcmp(cmd, "endlevel") && n >= 4) {
            // endlevel ROOM X Z: to the end trigger there (the level's end
            // takes over from the step that reaches it)
            goTo(atoi(a), atoi(b), atoi(c), false);
            for (int32 i = 0; i < 30 * 10; i++) {
                step(0);
            }
            fail("the level didn't end");
            ok = false;
        } else if (!strcmp(cmd, "swimto") && n >= 5) {
            // swimto ROOM X Y Z: to a spot in the water
            gGoalY = atoi(c);
            ok = goTo(atoi(a), atoi(b), atoi(d), false, 200);
            gGoalY = NO_GOAL_Y;
        } else if ((!strcmp(cmd, "push") || !strcmp(cmd, "pull")) && n >= 4) {
            // push|pull ITEM DEGREES TIMES: a block moved that way, a sector a time
            ok = moveBlock(atoi(a), int16(atoi(b) * 0x10000 / 360), atoi(c), !strcmp(cmd, "pull"));
        } else if (!strcmp(cmd, "safe") && n >= 2) {
            // safe ITEM [ROOM X Z]: the creature fought from a spot it can't
            // reach (that one, or the bot's pick), till it's dead
            ItemObj* foe = items + atoi(a);
            if (foe->health <= 0) {
                ok = true;
            } else if (n >= 5) {
                // the way there tried after a few waits (a creature waking on
                // the way can catch her at a climb): the first that gets her
                // there alive played
                static const int32 kWaits[] = { 0, 45, 90, 180, 300 };
                static uint32 keys[BOT_TRIAL_TICKS];
                int32 room = atoi(b), x = atoi(c), z = atoi(d), ticks = 0;
                ok = false;
                for (int32 w = 0; w < int32(X_COUNT(kWaits)) && !ok; w++)
                {
                    int32 wait = kWaits[w];
                    int32 score = trial([&]() -> int32 {
                        for (int32 i = 0; i < wait; i++) {
                            step(0);
                        }
                        gFleeing = true;
                        bool there = goTo(room, x, z, false, 128);
                        gFleeing = false;
                        return (there && lara()->health > 0) ? lara()->health : -1;
                    }, keys, &ticks);
                    if (score >= 0) {
                        play(keys, ticks);
                        ok = true;
                    }
                }
                if (!ok) {
                    fail("couldn't get to the safe spot alive");
                }
                ok = ok && shootFromHere(foe);
            } else {
                ok = fightFromSafety(foe, 8192);
            }
        } else if (!strcmp(cmd, "shoot") && n >= 2) {
            // shoot ITEM [TICKS]: from where she stands, turned to it and shot
            // whenever it's near, till it's dead (a bat that comes to her)
            ItemObj* foe = items + atoi(a);
            int32 most = n >= 3 ? atoi(b) : 30 * 60;
            for (int32 i = 0; i < most && foe->health > 0 && lara()->health > 0; i++) {
                step(shootKeys(foe, i));
            }
            holster();
            ok = foe->health <= 0;
            if (!ok) {
                fail(lara()->health > 0 ? "it's still alive" : "Lara died");
            }
        } else if (!strcmp(cmd, "dodge") && n >= 2) {
            // dodge ITEM [TICKS]: shot at, her jumping side to side facing it
            ItemObj* foe = items + atoi(a);
            ok = dodge(foe, n >= 3 ? atoi(b) : 30 * 120);
            holster();
            if (!ok) {
                fail(lara()->health > 0 ? "it's still alive" : "Lara died");
            }
        } else if (!strcmp(cmd, "shootfrom") && n >= 5) {
            // shootfrom ITEM ROOM X Z [X Z [X Z]]: shot at from each spot in a trial,
            // the one that kills it soonest with the most health left played
            ItemObj* foe = items + atoi(a);
            int32 spots[6] = { atoi(c), atoi(d), atoi(e), atoi(a6), atoi(a7), atoi(a8) };
            int32 count = (n - 3) / 2;
            static uint32 keys[BOT_TRIAL_TICKS];
            static uint32 best[BOT_TRIAL_TICKS];
            int32 bestScore = -1, bestTicks = 0;
            for (int32 k = 0; k < count && foe->health > 0; k++)
            {
                int32 ticks = 0;
                int32 score = trial([&]() -> int32 {
                    if (!goTo(atoi(b), spots[k * 2], spots[k * 2 + 1], false, 256))
                        return -1;
                    for (int32 i = 0; i < 30 * 60 && foe->health > 0 && lara()->health > 0; i++) {
                        step(shootKeys(foe, i));
                    }
                    holster();
                    return (foe->health <= 0 && lara()->health > 0) ? lara()->health * 4 - (gTick - gTrialStart[gDepth - 1]) / 30 : -1;
                }, keys, &ticks);
                if (score > bestScore) {
                    bestScore = score;
                    bestTicks = ticks;
                    memcpy(best, keys, ticks * sizeof(uint32));
                }
            }
            if (foe->health <= 0) {
                ok = true;
            } else if (bestScore < 0) {
                fail("no spot shot it dead");
                ok = false;
            } else {
                play(best, bestTicks);
                ok = true;
            }
        } else if (!strcmp(cmd, "hunt") && n >= 2) {
            // hunt ITEM: a creature that keeps off out of shot, shot from
            // the nearest place that sees it
            ItemObj* foe = items + atoi(a);
            ok = foe->health <= 0 || hunt(foe);
        } else if (!strcmp(cmd, "ignore") && n >= 2) {
            // ignore on|off: creatures left alone (not fought) from here till off
            gFleeing = !strcmp(a, "on");
        } else if (!strcmp(cmd, "kite") && n >= 6) {
            // kite ITEM X0 Z0 X1 Z1 [NEAR] [empty]: shot at, run from to the box's far corner when nearer than NEAR
            // (3584); empty: till the gun drawn has no rounds left
            ok = kite(items + atoi(a), atoi(b), atoi(c), atoi(d), atoi(e), n >= 7 ? atoi(a6) : 3584, 30 * 300,
                      n >= 8 && !strcmp(a7, "empty"));
            if (!ok) {
                fail(lara()->health > 0 ? "it's still alive" : "Lara died");
            }
        } else if (!strcmp(cmd, "aimedfire") && n >= 2) {
            gAimedFire = !strcmp(a, "on");
        } else if (!strcmp(cmd, "lures") && n >= 2) {
            // lures eager|far: when `safe` lures a creature (shootFromHere)
            gLuresEager = !strcmp(a, "eager");
        } else if (!strcmp(cmd, "swords") && n >= 4) {
            // swords ROOM X Z: to that spot through Damocles swords
            ok = swordsTo(atoi(a), atoi(b), atoi(c));
        } else if (!strcmp(cmd, "timed") && n >= 4) {
            // timed ROOM X Z [MAXWAIT] [straight]: straight, a run straight there, by running jumps where it's long
            // (over break-away tiles the planner won't take)
            ok = timed(atoi(a), atoi(b), atoi(c), n >= 5 ? atoi(d) : 90, n >= 6 && !strcmp(e, "straight"));
        } else if (!strcmp(cmd, "traverse") && n >= 8) {
            // traverse ROOM X Z DEG left|right TX TZ [up|grab|grab,up]: hung from the edge there and along it
            // (the last word: up, grab or grab,up)
            ok = traverse(atoi(a), atoi(b), atoi(c), int16(atoi(d) * 0x10000 / 360), !strcmp(e, "left"), atoi(a6), atoi(a7),
                          n >= 9 && strstr(a8, "up") != NULL, n >= 9 && strstr(a8, "grab") != NULL);
        } else if (!strcmp(cmd, "collapse") && n >= 2) {
            ok = collapse(atoi(a), n >= 3 ? atoi(b) : -1);
        } else if (!strcmp(cmd, "usehole") && n >= 2) {
            ok = useHole(atoi(a));
        } else if (!strcmp(cmd, "lever") && n >= 2) {
            ok = pullLever(atoi(a));
        } else if (!strcmp(cmd, "use") && n >= 2) {
            // use small|big [BELOW]: a medipack from the ring (if her health is under BELOW); a small
            // one for big when she has none left
            InvSlot slot = (!strcmp(a, "big") && inventory.counts[SLOT_MEDIKIT_BIG]) ? SLOT_MEDIKIT_BIG : SLOT_MEDIKIT_SMALL;
            ok = (n >= 3 && lara()->health >= atoi(b)) || ringUse(slot);
        } else if (!strcmp(cmd, "weapon") && n >= 2) {
            // weapon pistols|shotgun|magnums|uzis: taken from the ring (and drawn)
            InvSlot slot = !strcmp(a, "shotgun") ? SLOT_SHOTGUN : !strcmp(a, "magnums") ? SLOT_MAGNUMS :
                           !strcmp(a, "uzis") ? SLOT_UZIS : SLOT_PISTOLS;
            ok = ringUse(slot);
            if (!ok) {
                fail("couldn't take the weapon");
            }
        } else if (!strcmp(cmd, "draw")) {
            ok = draw();
        } else if (!strcmp(cmd, "fight")) {
            ok = fightBest(n >= 2 ? atoi(a) : 4096);
            if (!ok && lara()->health > 0) {
                fail("creatures left awake");
            }
        } else if (!strcmp(cmd, "expect") && n >= 2) {
            // BOT_LOOSE=1: a count short is printed and the route goes on (a
            // chain for a retail check, which needs her playing, not 100%)
            static bool loose = getenv("BOT_LOOSE") != NULL;
            ok = expect(a, n >= 3 ? atoi(b) : 0) || loose;
        } else if (!strcmp(cmd, "until") && n >= 3) {
            // until ITEM STATE [MAXTICKS]: no key held till that item is in
            // that state (Thor's hammer falling: then off its pad)
            const ItemObj* item = items + atoi(a);
            int32 most = n >= 4 ? atoi(c) : 30 * 30;
            for (int32 i = 0; i < most && item->state != atoi(b); i++) {
                step(0);
            }
            ok = item->state == atoi(b);
            if (!ok) {
                fail("the item never came to that state");
            }
        } else if (!strcmp(cmd, "untilfar") && n >= 5) {
            // untilfar ITEM DIST X Z [MAXTICKS]: no key held till that
            // creature is DIST or more from (X, Z) (wandered off up a stair:
            // then her dash past where it would see her)
            const ItemObj* item = items + atoi(a);
            int32 most = n >= 6 ? atoi(e) : 30 * 120;
            int32 i = 0;
            for (; i < most && item->health > 0 && hypot(double(item->pos.x - atoi(c)), double(item->pos.z - atoi(d))) < atoi(b); i++) {
                step(0);
            }
            ok = i < most;
            if (!ok) {
                fail("it never went that far off");
            }
        } else if (!strcmp(cmd, "replay") && n >= 2) {
            // replay FILE [TICKS]: a tick replay's pad played as it is (to
            // tick TICKS of the run), level ends and all: for working on a
            // later level from where an earlier run reached it
            ok = playReplay(a, n >= 3 ? atoi(b) : 0x7FFFFFFF);
        } else {
            fail("no such step");
            ok = false;
        }
        gLevelEndArmed = false;
        const Lara* l = lara();
        if (!l)     // the game's end: the title is up, and no Lara
        {
            printf("line %3d %-7s ticks %5d..%5d ok   the game finished, back at the title\n", gLine, cmd, t0, gTick);
            levelEnded = true;
            break;
        }
        printf("line %3d %-7s ticks %5d..%5d %s room %3d pos %6d %6d %6d yaw %5d health %4d\n", gLine, cmd, t0, gTick,
               ok ? "ok  " : "FAIL", int32(l->room - rooms), l->pos.x, l->pos.y, l->pos.z, uint16(l->angle.y), l->health);
        if (ok && l->health <= 0) {
            fail("Lara died");
            ok = false;
        }
        if (!ok) {
            spareWake();
        }
        if (ended) {
            levelEnded = true;
            break;      // the rest of this route is behind her
        }
    }
    fclose(f);
    // the last level finished's statistics, as its screen shows them
    int32 secrets = 0;
    for (int32 b = 0; b < 8; b++) {
        secrets += (gLevelStats.secrets >> b) & 1;
    }
    printf("last level finished: kills %d, pickups %d, secrets %d, %d s\n", gLevelStats.kills, gLevelStats.pickups, secrets,
           gLevelStats.time / 30);
    if (!levelEnded)
    {
        // the level the route left her in, as far as she got
        secrets = 0;
        for (int32 b = 0; b < 8; b++) {
            secrets += (gSaveGame.secrets >> b) & 1;
        }
        printf("level so far: kills %d, pickups %d, secrets %d, %d s\n", gSaveGame.kills, gSaveGame.pickups, secrets,
               gSaveGame.time / 30);
        printLeft();
    }
    }
    writeReplay(outPath, levelName, newGame);
    printf("%s: %d ticks (%d s of play), replay %s\n", ok ? "ROUTE DONE" : "ROUTE FAILED", gTick, gTick / 30, outPath);
    return ok ? 0 : 1;
}

} // namespace bot
