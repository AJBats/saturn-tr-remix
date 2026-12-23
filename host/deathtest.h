// DEATHTEST=N: every N ticks of a replay, where a crystal would take a save, a copy of the run saves there, plays on at
// random for DEATH_TICKS ticks (900), dies, and picks each kind of row the passport then offers:
//
//   current    "Current Position", the saved game, and from there "Exit to Title" (title)
//   restart    "Restart Level"
//   level      the saved game's list: this level, and one other it has reached (another each time)
//
// Whatever she did since the save must leave no trace. The same row picked at once, with nothing done since the save, is
// what each is held against; a level from its start also against that level as the run itself came into it, if she
// brought the same into it. What differs is told a line a field, as host/savetest.h's:
//
//   dt:ROW TICK LEVEL item INDEX TYPE FIELD WANTED GOT       (dt:ROW-run: against the run's own start of the level)
//   dtdone:ROW TICK LEVEL
//
// and a menu that stands in front of the load, or is left due after it (menu, statsDue, savePromptDue).
//
// DEATH_SHARD=K: K ticks past them; DEATH_SEED=S: other random numbers. tools/savesweep.py death runs it and sorts them.

enum { DEATH_ROWS = 4, DEATH_ARENA = 48 << 20, DEATH_START_ARENA = 4 << 20 };

// a play level as the run came into it: what she brought, the seeds then, and the game after its first tick
struct DeathStart
{
    bool seen;
    StartInfo info;
    uint8 bonus;
    int32 seedLogic, seedDraw;
    SaveView view;
};
static DeathStart* gDeathStarts[LVL_MAX];

static void deathStartSeen()
{
    if (!gReplayCarryTaken.on || !isPlayLevel(gLevelID) || gReplayCarryTaken.level != uint32(gLevelID))
        return;
    DeathStart* &s = gDeathStarts[gLevelID];
    if (!s) {
        s = (DeathStart*)mmap(NULL, DEATH_START_ARENA, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    }
    s->info = gReplayCarryTaken.progress.starts[gLevelID];
    s->bonus = gReplayCarryTaken.progress.bonus;
    s->seedLogic = gReplayCarryTaken.seedLogic;
    s->seedDraw = gReplayCarryTaken.seedDraw;
    uint8* arena = gSaveArena;
    gSaveArena = (uint8*)(s + 1);
    saveView(s->view);
    gSaveArena = arena;
    s->seen = true;
}

struct DeathRow
{
    const char* name;
    LevelID level;          // LVL_LOAD, or the level from its start
    bool file;              // from the saved game's list: its progress with it
};

// the row picked: the list drawn up (which reads the file), then as the passport's button does
static void deathPick(const DeathRow &row, int32 tick)
{
    Progress progress;
    uint8 saved;
    readSaveProgress(progress, saved);
    inventory.state = INV_STATE_NONE;
    gHanded = false;            // no items' update before the load, as with the passport open
    if (row.level == LVL_LOAD) {
        nextLevel(LVL_LOAD);
    } else {
        if (row.file) {
            gProgress = progress;
        }
        gameStartLevel(row.level);
    }
    const DeathStart* s = row.level == LVL_LOAD ? NULL : gDeathStarts[row.level];
    gRandSeedLogic = s ? s->seedLogic : 0x1234567;
    gRandSeedDraw = s ? s->seedDraw : 0x7654321;
    hostTick(tick, 0);
}

static void deathTell(const DeathRow &row, const char* against, int32 tick, const SaveView &wanted, const SaveView &got)
{
    static char tag[32];
    snprintf(tag, sizeof(tag), "dt:%s%s", row.name, against);
    gSaveTag = tag;
    gSaveBefore = wanted;
    gSaveAfter = got;
    saveDiff(tick);
}

static void deathWait(pid_t child, const DeathRow &row, int32 tick)
{
    int status = 0;
    waitpid(child, &status, 0);
    if (!WIFEXITED(status) || WEXITSTATUS(status)) {
        printf("dtdied:%s %d status %x\n", row.name, tick, status);
        fflush(stdout);
    }
}

static void deathHere(int32 tick, int32 seed, int32 length, int32 turn)
{
    gHostSaveReal = true;
    if (!gameSave())
        return;

    DeathRow rows[DEATH_ROWS] = { { "current", LVL_LOAD, true }, { "restart", gLevelID, false }, { "level", gLevelID, true }, { "level", LVL_MAX, true } };
    int32 reached = 0;
    for (int32 pass = 0; pass < 2; pass++)
    {
        int32 n = 0;
        for (int32 id = LVL_TR1_1; id <= LVL_TR1_10C; id++)
        {
            if (id == gLevelID || !isPlayLevel(LevelID(id)) || !gProgress.starts[id].available)
                continue;
            if (pass && n == turn % reached) {
                rows[3].level = LevelID(id);
            }
            n++;
        }
        reached = n;
        if (!reached)
            break;
    }

    uint8* arena = (uint8*)mmap(NULL, DEATH_ARENA, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    SaveView* wanted = (SaveView*)arena;
    uint8* sectors = arena + 2 * DEATH_ROWS * sizeof(SaveView);
    sectors += -uintptr_t(sectors) & 15;
    const uint32 share = (arena + DEATH_ARENA - sectors) / (2 * DEATH_ROWS) & ~15;

    for (int32 i = 0; i < DEATH_ROWS; i++)
    {
        if (rows[i].level == LVL_MAX)
            continue;
        fflush(stdout);
        pid_t child = fork();
        if (child == 0)
        {
            alarm(60);
            deathPick(rows[i], tick + 1);
            gSaveArena = sectors + share * i;
            saveView(wanted[i]);
            _exit(0);
        }
        deathWait(child, rows[i], tick);
    }

    gHostSaveReal = false;      // a crystal met on the way doesn't save over it
    monkeyRun(tick, seed, length);
    gHostSaveReal = true;
    if (gNextLevel != LVL_MAX || !isPlayLevel(gLevelID))
        return;     // out of the level: no death there
    for (int32 i = 0; i < 300 && gameInPlay(); i++)     // until the passport opens on its own
    {
        if (players[0]->health > 0) {
            players[0]->health = 0;
        }
        hostTick(tick + 1 + length + i, 0);
    }

    for (int32 i = 0; i < DEATH_ROWS; i++)
    {
        const DeathRow &row = rows[i];
        if (row.level == LVL_MAX)
            continue;
        fflush(stdout);
        pid_t child = fork();
        if (child == 0)
        {
            alarm(60);
            deathPick(row, tick + 1);
            gSaveArena = sectors + share * (DEATH_ROWS + i);
            SaveView &got = wanted[DEATH_ROWS + i];
            saveView(got);
            // straight into the level: no menu over it, and none left due (the finished level's statistics, "Save Game?")
            const char* name = (const char*)gLevelInfo[gLevelID].data;
            if (inventory.state != INV_STATE_NONE) {
                printf("dt:%s %d %s game 0 - menu 0 %d\n", row.name, tick, name, inventory.page);
            }
            if (gStatsDue) {
                printf("dt:%s %d %s game 0 - statsDue 0 1\n", row.name, tick, name);
            }
            if (gSavePromptDue) {
                printf("dt:%s %d %s game 0 - savePromptDue 0 1\n", row.name, tick, name);
            }
            deathTell(row, "", tick, wanted[i], got);
            const DeathStart* s = row.level == LVL_LOAD ? NULL : gDeathStarts[row.level];
            if (s && s->seen && !memcmp(&s->info, &gProgress.starts[row.level], sizeof(StartInfo)) && s->bonus == gProgress.bonus)
            {
                deathTell(row, "-run", tick, s->view, got);
                printf("dtdone:%s-run %d %s\n", row.name, tick, (const char*)gLevelInfo[gLevelID].data);
            }
            if (row.level == LVL_LOAD && inventory.state == INV_STATE_NONE)
            {
                // "Exit to Title" from there: the title at once
                nextLevel(LVL_TR1_TITLE);
                hostTick(tick + 4, 0);
                if (inventory.page == INV_PAGE_STATS) {
                    printf("dt:title %d %s game 0 - menu 0 %d\n", tick, name, inventory.page);
                }
                printf("dtdone:title %d %s\n", tick, name);
            }
            printf("dtdone:%s %d %s\n", row.name, tick, name);
            fflush(stdout);
            _exit(0);
        }
        deathWait(child, row, tick);
    }
}

static void deathTest(int32 tick)
{
    static const int32 every = getenv("DEATHTEST") ? atoi(getenv("DEATHTEST")) : 0;
    static int32 due = getenv("DEATH_SHARD") ? atoi(getenv("DEATH_SHARD")) : 0;
    static const int32 seed = getenv("DEATH_SEED") ? atoi(getenv("DEATH_SEED")) : 1;
    static const int32 length = X_MIN(getenv("DEATH_TICKS") ? atoi(getenv("DEATH_TICKS")) : 900, int32(X_COUNT(gMonkeyLog)));
    static int32 turn;
    if (!every)
        return;
    deathStartSeen();
    if (tick < due || !saveSpot())
        return;
    while (due <= tick) {
        due += every;
    }
    turn++;
    fflush(stdout);
    pid_t child = fork();
    if (child == 0)
    {
        setvbuf(stdout, NULL, _IOFBF, 1 << 16);
        deathHere(tick, seed, length, turn);
        fflush(stdout);
        _exit(0);
    }
    int status = 0;
    waitpid(child, &status, 0);
}
