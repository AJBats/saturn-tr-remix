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

static bool lookTest(int32 tick)
{
    if (getenv("LOOKSWEEP"))
    {
        lookSweep();
        return true;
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
