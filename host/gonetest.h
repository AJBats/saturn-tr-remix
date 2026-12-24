// GONE=1: after each tick, the things that would show but for their room: an item is drawn with its own room alone, so one
// reaching into the next room (a door swung open) goes from the picture while its room's doorway is off the frame or seen
// edge-on. The rooms are walked from the camera as the renderer does, by their portals' windows. A line an item, a tick:
//
//   gone TICK LEVEL ITEM TYPE ROOM camera ROOM X Y Z points N distance D box X Y ...
//
// N: of the 27 points spread through its box, those on the frame with nothing of the rooms before them (trace); other
// items aren't looked at. Only rooms with a portal from a listed one: rooms may lie over each other. The box's eight corners on the frame follow (x, y, z the bits of the corner's number; 9999 9999 for
// one behind the eye), then the rooms listed. "dark" in place of "gone": a door whose room is listed, but through a
// window under GONE_TINY pixels, which fades it to black (renderer/rooms.h TINY_WINDOW), with N points outside it.

#define GONE_TINY 256

static double gGoneWin[256][4];     // each room's window, x0 y0 x1 y1
static bool gGoneIn[256];

static void goneWalk(const Room* from, const vec3i &eye, const double m[3][3])
{
    static int32 queue[1 << 16];
    memset(gGoneIn, 0, sizeof(gGoneIn));
    int32 head = 0, tail = 0;
    queue[tail++] = int32(from - rooms);
    gGoneIn[from - rooms] = true;
    double* w0 = gGoneWin[from - rooms];
    w0[0] = 0; w0[1] = 0; w0[2] = FRAME_WIDTH; w0[3] = FRAME_HEIGHT;
    while (head < tail)
    {
        const int32 r = queue[head++];
        const RoomInfo* info = rooms[r].info;
        for (int32 i = 0; i < info->portalsCount; i++)
        {
            const Portal &p = rooms[r].data.portals[i];
            double v[4][3];
            for (int32 k = 0; k < 4; k++)
            {
                const double d[3] = { double(p.v[k].x + (info->x << 8) - eye.x), double(p.v[k].y - eye.y), double(p.v[k].z + (info->z << 8) - eye.z) };
                for (int32 a = 0; a < 3; a++) {
                    v[k][a] = m[a][0] * d[0] + m[a][1] * d[1] + m[a][2] * d[2];
                }
                if (k == 0 && p.n.x * d[0] + p.n.y * d[1] + p.n.z * d[2] >= 0)
                    goto next;
            }
            {
                double b[4] = { 1e9, 1e9, -1e9, -1e9 };
                for (int32 k = 0; k < 4; k++)
                {
                    const double* a = v[k];
                    const double* c = v[(k + 1) & 3];
                    for (int32 cut = 0; cut < 2; cut++)
                    {
                        double q[3] = { a[0], a[1], a[2] };
                        if (cut)
                        {
                            if ((a[2] >= 1) == (c[2] >= 1))
                                continue;
                            const double t = (1 - a[2]) / (c[2] - a[2]);
                            for (int32 j = 0; j < 3; j++) {
                                q[j] = a[j] + (c[j] - a[j]) * t;
                            }
                        }
                        else if (a[2] < 1)
                            continue;
                        const double x = FRAME_WIDTH / 2 + q[0] * 256 / q[2], y = FRAME_HEIGHT / 2 + q[1] * 256 / q[2];
                        b[0] = x < b[0] ? x : b[0]; b[1] = y < b[1] ? y : b[1];
                        b[2] = x > b[2] ? x : b[2]; b[3] = y > b[3] ? y : b[3];
                    }
                }
                const double* w = gGoneWin[r];
                b[0] = b[0] > w[0] ? b[0] : w[0]; b[1] = b[1] > w[1] ? b[1] : w[1];
                b[2] = b[2] < w[2] ? b[2] : w[2]; b[3] = b[3] < w[3] ? b[3] : w[3];
                if (b[0] >= b[2] || b[1] >= b[3])
                    continue;
                double* o = gGoneWin[p.roomIndex];
                bool grew = !gGoneIn[p.roomIndex];
                if (grew) {
                    memcpy(o, b, sizeof(b));
                } else {
                    for (int32 j = 0; j < 4; j++) {
                        if (j < 2 ? b[j] < o[j] - 0.01 : b[j] > o[j] + 0.01) {
                            o[j] = b[j];
                            grew = true;
                        }
                    }
                }
                gGoneIn[p.roomIndex] = true;
                if (grew && tail < int32(X_COUNT(queue))) {
                    queue[tail++] = p.roomIndex;
                }
            }
            next:;
        }
    }
}

// The doors between the camera and Lara: "hide TICK LEVEL ITEM listed 0|1 rays N", its room listed or only beside one
// that is, and of six lines from the eye to her (feet, hips and head, 100 to each side) those its box crosses.
static void goneHides(int32 tick, const vec3i &eye, const vec3i &right, const bool* beside, const bool* out)
{
    for (int32 i = 0; i < level.itemsCount; i++)
    {
        const ItemObj &item = items[i];
        const bool door = (item.type >= ITEM_DOOR_1 && item.type <= ITEM_DOOR_8) || item.type == ITEM_TRAP_DOOR_1 || item.type == ITEM_TRAP_DOOR_2;
        if (!door || !item.room || out[item.room - rooms] || (item.flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE)
            continue;
        const bool listed = gGoneIn[item.room - rooms];
        if (!listed && !beside[item.room - rooms])
            continue;
        const AABBs &box = item.getBoundingBox(false);
        const double lo[3] = { double(box.minX), double(box.minY), double(box.minZ) }, hi[3] = { double(box.maxX), double(box.maxY), double(box.maxZ) };
        const int32 turn = uint16(item.angle.y) >> 14, sn = turn == 1 ? 1 : turn == 3 ? -1 : 0, cs = turn == 0 ? 1 : turn == 2 ? -1 : 0;
        int32 rays = 0;
        for (int32 k = 0; k < 6; k++)
        {
            const int32 up[3] = { 50, 380, 700 }, side = k & 1 ? 1 : -1;
            const vec3i to = _vec3i(players[0]->pos.x + side * right.x, players[0]->pos.y - up[k / 2], players[0]->pos.z + side * right.z);
            double e[2][3];
            for (int32 j = 0; j < 2; j++)
            {
                const vec3i d = (j ? to : eye) - item.pos;
                e[j][0] = d.x * cs - d.z * sn; e[j][1] = d.y; e[j][2] = d.x * sn + d.z * cs;
            }
            double t0 = 0, t1 = 1;
            for (int32 j = 0; j < 3; j++)
            {
                const double step = e[1][j] - e[0][j];
                if (fabs(step) < 1e-6) {
                    if (e[0][j] < lo[j] || e[0][j] > hi[j]) {
                        t1 = -1;
                    }
                    continue;
                }
                double u = (lo[j] - e[0][j]) / step, v = (hi[j] - e[0][j]) / step;
                if (u > v) {
                    const double w = u; u = v; v = w;
                }
                t0 = u > t0 ? u : t0;
                t1 = v < t1 ? v : t1;
            }
            rays += t0 <= t1;
        }
        if (rays) {
            printf("hide %d %d %d listed %d rays %d\n", tick, int32(gLevelID), i, int32(listed), rays);
        }
    }
}

static void goneTell(int32 tick)
{
    const Camera &c = players[0]->extraL->camera;
    vec3i eye = c.view.pos;
    eye.y += c.shift;
    double f[3] = { double(c.target.pos.x - eye.x), double(c.target.pos.y - eye.y), double(c.target.pos.z - eye.z) };
    const double len = sqrt(f[0] * f[0] + f[1] * f[1] + f[2] * f[2]), flat = sqrt(f[0] * f[0] + f[2] * f[2]);
    if (flat < 1)
        return;
    for (int32 i = 0; i < 3; i++) {
        f[i] /= len;
    }
    // the view's right, down and forward (y down)
    const double r[3] = { f[2] * len / flat, 0, -f[0] * len / flat };
    const double m[3][3] = { { r[0], r[1], r[2] },
        { f[1] * r[2] - f[2] * r[1], f[2] * r[0] - f[0] * r[2], f[0] * r[1] - f[1] * r[0] }, { f[0], f[1], f[2] } };
    goneWalk(c.view.room, eye, m);
    static bool out[256];       // the rooms a flip map holds swapped out
    memset(out, 0, sizeof(out));
    for (int32 i = 0; i < level.roomsCount; i++) {
        if (rooms[i].alternateRoom != NO_ROOM) {
            out[rooms[i].alternateRoom] = true;
        }
    }
    static bool beside[256];    // the rooms not listed, with a portal from one that is
    memset(beside, 0, sizeof(beside));
    for (int32 i = 0; i < level.roomsCount; i++) {
        for (int32 k = 0; gGoneIn[i] && k < rooms[i].info->portalsCount; k++) {
            beside[rooms[i].data.portals[k].roomIndex] = true;
        }
    }
    goneHides(tick, eye, _vec3i(int32(r[0] * 100), 0, int32(r[2] * 100)), beside, out);
    for (int32 i = 0; i < level.itemsCount; i++)
    {
        const ItemObj &item = items[i];
        const double* w = item.room ? gGoneWin[item.room - rooms] : NULL;
        const bool door = (item.type >= ITEM_DOOR_1 && item.type <= ITEM_DOOR_8) || item.type == ITEM_TRAP_DOOR_1 || item.type == ITEM_TRAP_DOOR_2;
        const bool dark = w && door && gGoneIn[item.room - rooms] && item.room != c.view.room && (w[2] - w[0]) * (w[3] - w[1]) < GONE_TINY;
        if (!item.room || out[item.room - rooms] || (!dark && (!beside[item.room - rooms] || gGoneIn[item.room - rooms])) || item.type == ITEM_LARA || (item.flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE ||
            models[item.type].count <= 0)
            continue;
        const vec3i to = item.pos - eye;
        if (abs(to.x) > 12288 || abs(to.y) > 12288 || abs(to.z) > 12288)
            continue;
        const AABBs &box = item.getBoundingBox(false);
        int32 seen = 0, nearest = 1 << 30;
        for (int32 k = 0; k < 27; k++)
        {
            const int32 u = k % 3 * 2 + 1, v = k / 3 % 3 * 2 + 1, w = k / 9 * 2 + 1;
            const vec3i at = item.getRelative(_vec3i(box.minX + (box.maxX - box.minX) * u / 6, box.minY + (box.maxY - box.minY) * v / 6,
                                                      box.minZ + (box.maxZ - box.minZ) * w / 6));
            const double d[3] = { double(at.x - eye.x), double(at.y - eye.y), double(at.z - eye.z) };
            const double z = m[2][0] * d[0] + m[2][1] * d[1] + m[2][2] * d[2];
            if (z < 64)
                continue;
            if (fabs(m[0][0] * d[0] + m[0][1] * d[1] + m[0][2] * d[2]) * 256 / z >= FRAME_WIDTH / 2 ||
                fabs(m[1][0] * d[0] + m[1][1] * d[1] + m[1][2] * d[2]) * 256 / z >= FRAME_HEIGHT / 2)
                continue;
            Location a, b;
            a.pos = eye;
            a.room = b.room = c.view.room;
            b.pos = at;
            if (!trace(a, b) || (dark && b.room == item.room))
                continue;
            seen++;
            nearest = z < nearest ? int32(z) : nearest;
        }
        if (seen) {
            printf("%s %d %d %d %d %d camera %d %d %d %d points %d distance %d box", dark ? "dark" : "gone", tick, int32(gLevelID), i, int32(item.type),
                   int32(item.room - rooms), int32(c.view.room - rooms), eye.x, eye.y, eye.z, seen, nearest);
            for (int32 k = 0; k < 8; k++)
            {
                const vec3i at = item.getRelative(_vec3i(k & 1 ? box.maxX : box.minX, k & 2 ? box.maxY : box.minY, k & 4 ? box.maxZ : box.minZ));
                const double d[3] = { double(at.x - eye.x), double(at.y - eye.y), double(at.z - eye.z) };
                const double z = m[2][0] * d[0] + m[2][1] * d[1] + m[2][2] * d[2];
                if (z < 64) {
                    printf(" 9999 9999");
                } else {
                    printf(" %d %d", int32(FRAME_WIDTH / 2 + (m[0][0] * d[0] + m[0][1] * d[1] + m[0][2] * d[2]) * 256 / z),
                           int32(FRAME_HEIGHT / 2 + (m[1][0] * d[0] + m[1][1] * d[1] + m[1][2] * d[2]) * 256 / z));
                }
            }
            printf(" listed");
            for (int32 j = 0; j < level.roomsCount; j++) {
                if (gGoneIn[j]) {
                    printf(" %d", j);
                }
            }
            printf("\n");
        }
    }
}
