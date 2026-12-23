// LOOKTEST=ROOM:X:Y:Z:YAW[,ROOM:X:Y:Z:YAW...] (YAW 0..65535): Lara put standing there in a fork each, then Look held
// with each way of the pad for LOOK_TICKS ticks (70). A line a tick, or with LOOK_LAST=1 only the last:
//
//   look SPOT WAY TICK eye ROOM X Y Z target ROOM X Y Z head X Y angle X Y lara ROOM X Y Z far DISTANCE
//
// the eye as it is drawn from (its shift in), its angles, and its distance from the target.

static const struct { const char* name; uint32 keys; } kLookWays[] = {
    { "none", 0 }, { "up", IK_UP }, { "down", IK_DOWN }, { "left", IK_LEFT }, { "right", IK_RIGHT },
    { "upleft", IK_UP | IK_LEFT }, { "upright", IK_UP | IK_RIGHT }, { "downleft", IK_DOWN | IK_LEFT }, { "downright", IK_DOWN | IK_RIGHT },
};

static void lookTell(int32 spot, const char* way, int32 tick)
{
    const Lara* l = players[0];
    const Camera &c = l->extraL->camera;
    vec3i eye = c.view.pos;
    eye.y += c.shift;
    const vec3i d = c.target.pos - eye;
    printf("look %d %s %d eye %d %d %d %d target %d %d %d %d head %d %d angle %d %d lara %d %d %d %d far %d\n", spot, way, tick,
           int32(c.view.room - rooms), eye.x, eye.y, eye.z, int32(c.target.room - rooms), c.target.pos.x, c.target.pos.y, c.target.pos.z,
           l->extraL->head.angle.x, l->extraL->head.angle.y, c.angle.x, c.angle.y, int32(l->room - rooms), l->pos.x, l->pos.y, l->pos.z,
           int32(phd_sqrt(X_SQR(d.x) + X_SQR(d.y) + X_SQR(d.z))));
}

// LOOKSWEEP=1: every place of the level Lara can stand (a sector's middle, its floor no steeper than she stands on, room
// for her under its ceiling, no water), facing each quarter: the camera's own update alone, her head held ahead, up, down,
// left and right for 40 ticks each. A line where a view comes out bad, then the counts:
//
//   sweep LEVEL ROOM X Y Z YAW WAY KIND target Y eye ROOM X Y Z far DISTANCE
//
// feet: the target within 400 of her feet (it should be some 840 up); near: the eye within 400 of the target;
// out: the eye in a wall, a floor or a ceiling, or outside its room
static void lookSweep()
{
    static const struct { const char* name; int16 x, y; } heads[] = {
        { "ahead", 0, 0 }, { "up", -7644, 0 }, { "down", 4004, 0 }, { "left", 0, -8008 }, { "right", 0, 8008 },
    };
    static bool other[256];
    Lara* l = players[0];
    ExtraInfoLara* e = l->extraL;
    Camera &c = e->camera;
    int32 spots = 0, views = 0, feet = 0, near = 0, out = 0, feetSpots = 0;
    for (int32 i = 0; i < level.roomsCount; i++) {
        if (rooms[i].info->alternateRoom != NO_ROOM) {
            other[rooms[i].info->alternateRoom] = true;
        }
    }
    l->animSet(Lara::ANIM_STAND, true);
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        Room* room = rooms + r;
        const RoomInfo* info = room->info;
        if (other[r] || ROOM_FLAG_WATER(info->flags))
            continue;
        for (int32 sx = 0; sx < info->xSectors; sx++)
        {
            for (int32 sz = 0; sz < info->zSectors; sz++)
            {
                const int32 x = (info->x << 8) + sx * 1024 + 512, z = (info->z << 8) + sz * 1024 + 512;
                const Sector* s = room->sectors + sx * info->zSectors + sz;
                if (s->floor == NO_FLOOR || s->roomBelow != NO_ROOM || room->getRoom(x, s->floor * 256, z) != room)
                    continue;
                const int32 y = s->getFloor(x, s->floor * 256, z);
                const int32 slant = gLastFloorSlant;
                if (y == WALL || abs(FD_SLANT_X(slant)) > 2 || abs(FD_SLANT_Z(slant)) > 2 || y - s->getCeiling(x, y, z) < LARA_HEIGHT)
                    continue;
                spots++;
                bool bad = false;
                for (int32 q = 0; q < 4; q++)
                {
                    for (uint32 w = 0; w < X_COUNT(heads); w++)
                    {
                        l->pos = _vec3i(x, y, z);
                        l->angle = _vec3s(0, q * 0x4000, 0);
                        l->room = room;
                        c.init(l);
                        e->head.angle = e->torso.angle = _vec3s(0, 0, 0);
                        for (int32 i = 0; i < 60; i++)      // the chase camera behind her first
                        {
                            if (i >= 20)
                            {
                                c.mode = CAMERA_MODE_LOOK;
                                e->head.angle = e->torso.angle = _vec3s(heads[w].x, heads[w].y, 0);
                            }
                            c.update();
                        }
                        vec3i eye = c.view.pos;
                        eye.y += c.shift;
                        const vec3i d = c.target.pos - eye;
                        const int32 far = phd_sqrt(X_SQR(d.x) + X_SQR(d.y) + X_SQR(d.z));
                        bool isOut = !monkeyInRoom(c.view.room, eye);
                        if (!isOut) {
                            const Sector* v = c.view.room->getSector(eye.x, eye.z);
                            const int32 f = v->getFloor(eye.x, eye.y, eye.z);
                            isOut = f == WALL || eye.y > f || eye.y < v->getCeiling(eye.x, eye.y, eye.z);
                        }
                        const bool isFeet = c.target.pos.y > y - 400, isNear = far < 400;
                        views++;
                        feet += isFeet;
                        near += isNear;
                        out += isOut;
                        bad |= isFeet;
                        if (isFeet || isNear || isOut) {
                            printf("sweep %s %d %d %d %d %d %s %s%s%s target %d eye %d %d %d %d far %d\n", (const char*)gLevelInfo[gLevelID].data, r, x, y, z,
                                   q * 90, heads[w].name, isFeet ? "feet" : "", isNear ? "near" : "", isOut ? "out" : "", c.target.pos.y,
                                   int32(c.view.room - rooms), eye.x, eye.y, eye.z, far);
                        }
                    }
                }
                feetSpots += bad;
            }
        }
    }
    printf("sweepdone %s spots %d views %d feet %d (at %d spots) near %d out %d\n", (const char*)gLevelInfo[gLevelID].data, spots, views, feet,
           feetSpots, near, out);
}

// LOOKCOMPARE=1: every look of the level with steep slopes read as retail does (LOOK_SLOPES 0), as they are (1), and as they
// are only where flat leaves her no room (2): the places of LOOKSWEEP, and treading water; within two sectors of a steep
// slope four more places a sector, 400 off its middle. Behind her 20 ticks, then Look held 50, her head turned as the pad
// turns it to its limit, then let go 30. Histograms of how far each differs from retail, then a line for each look
// that gets worse:
//
//   lc LEVEL WHERE WAY VARIANT views N same N to16 N to128 N to512 N more N path N     (the look as it settles; path: same there but not on the way)
//   lcworse LEVEL VARIANT KIND ROOM X Y Z YAW WAY eye X Y Z was X Y Z far F was F turn T was T when TICK feet F     (feet: retail's aims there)
//
// KIND: feet, out (of the room, or in a wall, floor or ceiling), blocked (a wall, floor or ceiling between eye and target),
// close (within 300 of the target and 150 nearer than retail's), turn (a tick turns the view 20 degrees or more, and 15
// more than retail's worst). A thing that retail's look does too isn't told.
#include <math.h>

struct LookPath
{
    vec3i eye[80], target[80];
    int32 far, turn, when;      // settled; the most one tick turns the view, degrees, and that tick (Look let go at 50)
    bool feet, out, blocked;    // settled
};

static float lookLength(const vec3i &a, const vec3i &b)
{
    const float x = a.x - b.x, y = a.y - b.y, z = a.z - b.z;
    return sqrtf(x * x + y * y + z * z);
}

static bool lookSteepAt(Room* room, int32 x, int32 y, int32 z)
{
    const Sector* s = room->getRoom(x, y, z)->getSector(x, z);
    const int32 f = s->getFloor(x, y, z), c = s->getCeiling(x, y, z);
    gChunky = true;
    const bool steep = f != s->getFloor(x, y, z) || c != s->getCeiling(x, y, z);
    gChunky = false;
    return steep;
}

static void lookPath(LookPath &p, Lara* l, const Camera &rest, int32 variant, int32 wayX, int32 wayY, bool surf)
{
    ExtraInfoLara* e = l->extraL;
    Camera &c = e->camera;
    c = rest;
    gLookSlopes = variant;
    const int32 step = surf ? 546 : 364, up = surf ? -7280 : -7644, down = surf ? 7280 : 4004, side = surf ? 9100 : 8008;
    vec3s h = _vec3s(0, 0, 0);
    p.turn = p.when = 0;
    vec3i lastDir = c.target.pos - c.view.pos;
    lastDir.y -= c.shift;
    for (int32 t = 0; t < 80; t++)
    {
        if (t < 50)
        {
            c.mode = CAMERA_MODE_LOOK;
            if (wayY < 0 && h.y > -side) h.y -= step;
            if (wayY > 0 && h.y < side) h.y += step;
            if (wayX < 0 && h.x > up) h.x -= step;
            if (wayX > 0 && h.x < down) h.x += step;
        }
        else
        {
            h.x = Lara::headBack(h.x, surf ? ANGLE(3) : ANGLE(2));
            h.y = Lara::headBack(h.y, surf ? ANGLE(3) : ANGLE(2));
        }
        e->head.angle = h;
        e->torso.angle = surf ? _vec3s(0, h.y / 2, 0) : h;
        c.update();
        p.eye[t] = c.view.pos;
        p.eye[t].y += c.shift;
        p.target[t] = c.target.pos;
        const vec3i dir = p.target[t] - p.eye[t];
        const vec3i none = _vec3i(0, 0, 0);
        const float n = lookLength(dir, none) * lookLength(lastDir, none);
        if (n > 0)
        {
            const float d = (float(dir.x) * lastDir.x + float(dir.y) * lastDir.y + float(dir.z) * lastDir.z) / n;
            const int32 turn = int32(acosf(d > 1 ? 1 : (d < -1 ? -1 : d)) * 57.29578f);
            if (turn > p.turn)
            {
                p.turn = turn;
                p.when = t;
            }
        }
        lastDir = dir;
        if (t == 49)
        {
            const vec3i eye = p.eye[t];
            p.far = int32(lookLength(eye, p.target[t]));
            p.feet = p.target[t].y > l->pos.y - 400 && !surf;
            p.out = !monkeyInRoom(c.view.room, eye);
            if (!p.out)
            {
                const Sector* v = c.view.room->getSector(eye.x, eye.z);
                const int32 f = v->getFloor(eye.x, eye.y, eye.z);
                p.out = f == WALL || eye.y > f || eye.y < v->getCeiling(eye.x, eye.y, eye.z);
            }
            Location from = c.target, to = c.view;
            from.room = from.room->getRoom(from.pos.x, from.pos.y, from.pos.z);
            to.pos = eye;
            p.blocked = !trace(from, to);
        }
    }
}

static void lookCompare()
{
    static const struct { const char* name; int32 x, y; } ways[9] = {
        { "ahead", 0, 0 }, { "up", -1, 0 }, { "down", 1, 0 }, { "left", 0, -1 }, { "right", 0, 1 },
        { "upleft", -1, -1 }, { "upright", -1, 1 }, { "downleft", 1, -1 }, { "downright", 1, 1 },
    };
    static const char* const where[3] = { "flat", "steep", "water" };
    static const int32 offs[5][2] = { { 0, 0 }, { -400, 0 }, { 400, 0 }, { 0, -400 }, { 0, 400 } };
    static int32 hist[3][9][3][7];
    static bool other[256];
    static LookPath paths[3];
    static const char* const kinds[5] = { "feet", "out", "blocked", "close", "turn" };
    static int32 bad[3][5], places[3], hard[3][3];     // hard: within 100 of the target, a tick turning 90 degrees in Look, and after it
    const char* name = (const char*)gLevelInfo[gLevelID].data;
    Lara* l = players[0];
    Camera &c = l->extraL->camera;
    for (int32 i = 0; i < level.roomsCount; i++) {
        if (rooms[i].info->alternateRoom != NO_ROOM) {
            other[rooms[i].info->alternateRoom] = true;
        }
    }
    for (int32 r = 0; r < level.roomsCount; r++)
    {
        Room* room = rooms + r;
        const RoomInfo* info = room->info;
        if (other[r])
            continue;
        const bool surf = ROOM_FLAG_WATER(info->flags);
        l->animSet(surf ? int32(Lara::ANIM_SURF) : int32(Lara::ANIM_STAND), true);
        for (int32 i = 0; i < info->xSectors * info->zSectors * 5; i++)
        {
            const int32 sx = i / 5 / info->zSectors, sz = i / 5 % info->zSectors;
            const int32 x = (info->x << 8) + sx * 1024 + 512 + offs[i % 5][0], z = (info->z << 8) + sz * 1024 + 512 + offs[i % 5][1];
            const Sector* s = room->sectors + sx * info->zSectors + sz;
            int32 y;
            if (s->floor == NO_FLOOR)
                continue;
            if (surf)
            {
                if (s->roomAbove == NO_ROOM || ROOM_FLAG_WATER(rooms[s->roomAbove].info->flags))
                    continue;
                y = s->ceiling * 256 + 1;
                if (room->getRoom(x, y, z) != room || s->getFloor(x, y, z) - y < 400 || y - s->getCeiling(x, y, z) < 400)
                    continue;
            }
            else
            {
                if (s->roomBelow != NO_ROOM || room->getRoom(x, s->floor * 256, z) != room)
                    continue;
                y = s->getFloor(x, s->floor * 256, z);
                const int32 slant = gLastFloorSlant;
                if (y == WALL || abs(FD_SLANT_X(slant)) > 2 || abs(FD_SLANT_Z(slant)) > 2 || y - s->getCeiling(x, y, z) < LARA_HEIGHT)
                    continue;
            }
            bool steep = false;
            for (int32 k = 0; k < 25 && !steep; k++) {
                steep = lookSteepAt(room, x + (k % 5 - 2) * 1024, y - 400, z + (k / 5 - 2) * 1024);
            }
            if (i % 5 && !steep)
                continue;
            const int32 w = surf ? 2 : steep;
            places[w]++;
            for (int32 q = 0; q < 4; q++)
            {
                l->pos = _vec3i(x, y, z);
                l->angle = _vec3s(0, q * 0x4000, 0);
                l->room = room;
                l->extraL->head.angle = l->extraL->torso.angle = _vec3s(0, 0, 0);
                c.init(l);
                for (int32 t = 0; t < 20; t++) {
                    c.update();
                }
                const Camera rest = c;
                for (int32 way = 0; way < 9; way++)
                {
                    const LookPath &was = paths[0];
                    for (int32 v = 0; v < 3; v++)
                    {
                        LookPath &p = paths[v];
                        lookPath(p, l, rest, v, ways[way].x, ways[way].y, surf);
                        int32 far = int32(ceilf(X_MAX(lookLength(p.eye[49], was.eye[49]), lookLength(p.target[49], was.target[49]))));
                        int32 path = 0;
                        for (int32 t = 0; t < 80; t++) {
                            path |= memcmp(&p.eye[t], &was.eye[t], sizeof(vec3i)) || memcmp(&p.target[t], &was.target[t], sizeof(vec3i));
                        }
                        int32* h = hist[w][way][v];
                        h[0]++;
                        h[far == 0 ? 1 : (far <= 16 ? 2 : (far <= 128 ? 3 : (far <= 512 ? 4 : 5)))]++;
                        h[6] += far == 0 && path;
                        hard[v][0] += p.far < 100;
                        hard[v][1] += p.turn >= 90 && p.when < 50;
                        hard[v][2] += p.turn >= 90 && p.when >= 50;
                        const bool worse[5] = { p.feet && (!v || !was.feet), p.out && (!v || !was.out), p.blocked && (!v || !was.blocked),
                                                p.far < 300 && (!v || p.far < was.far - 150), p.turn >= 20 && (!v || p.turn >= was.turn + 15) };
                        for (int32 k = 0; k < 5; k++)
                        {
                            bad[v][k] += worse[k];
                            if (worse[k] && v) {
                                printf("lcworse %s %d %s %d %d %d %d %d %s eye %d %d %d was %d %d %d far %d was %d turn %d was %d when %d feet %d\n", name, v, kinds[k],
                                       r, x, y, z, q * 90, ways[way].name, p.eye[49].x, p.eye[49].y, p.eye[49].z, was.eye[49].x, was.eye[49].y,
                                       was.eye[49].z, p.far, was.far, p.turn, was.turn, p.when, was.feet);
                            }
                        }
                        if (v == 1 && was.feet) {
                            printf("lcfeet %s %d %d %d %d %d %s\n", name, r, x, y, z, q * 90, ways[way].name);
                        }
                    }
                }
            }
        }
    }
    for (int32 w = 0; w < 3; w++) {
        for (int32 way = 0; way < 9; way++) {
            for (int32 v = 1; v < 3; v++) {
                const int32* h = hist[w][way][v];
                printf("lc %s %s %s %d views %d same %d to16 %d to128 %d to512 %d more %d path %d\n", name, where[w], ways[way].name, v,
                       h[0], h[1], h[2], h[3], h[4], h[5], h[6]);
            }
        }
    }
    printf("lcdone %s places %d %d %d", name, places[0], places[1], places[2]);
    for (int32 v = 0; v < 3; v++) {
        for (int32 k = 0; k < 5; k++) {
            printf(" %d%s %d", v, kinds[k], bad[v][k]);
        }
    }
    for (int32 v = 0; v < 3; v++) {
        printf(" %dwithin100 %d %dturn90 %d %dturn90after %d", v, hard[v][0], v, hard[v][1], v, hard[v][2]);
    }
    printf("\n");
    gLookSlopes = 2;
}

static bool lookTest(int32 tick)
{
    if (getenv("LOOKSWEEP"))
    {
        lookSweep();
        return true;
    }
    if (getenv("LOOKCOMPARE"))
    {
        lookCompare();
        return true;
    }
    if (getenv("LOOK_SLOPES")) {
        gLookSlopes = atoi(getenv("LOOK_SLOPES"));
    }
    const char* p = getenv("LOOKTEST");
    if (!p)
        return false;
    const int32 ticks = getenv("LOOK_TICKS") ? atoi(getenv("LOOK_TICKS")) : 70;
    const bool last = getenv("LOOK_LAST") != NULL;
    int32 room, x, y, z, yaw;
    for (int32 spot = 0; p && sscanf(p, "%d:%d:%d:%d:%d", &room, &x, &y, &z, &yaw) == 5; spot++)
    {
        fflush(stdout);
        if (fork() == 0)
        {
            Lara* l = players[0];
            l->room->remove(l);
            l->pos = _vec3i(x, y, z);
            l->angle = _vec3s(0, yaw, 0);
            l->room = rooms + room;
            l->room->add(l);
            l->updateRoom(-LARA_HEIGHT / 2);
            l->animSet(Lara::ANIM_STAND, true);
            l->hSpeed = l->vSpeed = 0;
            l->extraL->camera.init(l);
            for (int32 i = 0; i < 60; i++) {
                hostTick(++tick, 0);
            }
            lookTell(spot, "rest", 0);
            for (uint32 w = 0; w < X_COUNT(kLookWays); w++)
            {
                fflush(stdout);
                if (fork() == 0)
                {
                    for (int32 i = 1; i <= ticks; i++)
                    {
                        hostTick(++tick, IK_Y | kLookWays[w].keys);
                        if (!last || i == ticks) {
                            lookTell(spot, kLookWays[w].name, i);
                        }
                    }
                    fflush(stdout);
                    _exit(0);
                }
                int status;
                wait(&status);
            }
            fflush(stdout);
            _exit(0);
        }
        int status;
        wait(&status);
        p = strchr(p, ',');
        p = p ? p + 1 : NULL;
    }
    return true;
}
