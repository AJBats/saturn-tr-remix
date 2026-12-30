#ifndef H_ROOM
#define H_ROOM

#include "common.h"

EWRAM_DATA Room* roomsList[MAX_ROOM_LIST];

//#ifdef ROM_READ
EWRAM_DATA Sector* dynSectors;
EWRAM_DATA int32 dynSectorsCount;
EWRAM_DATA int32 dynSectorsMax;
//#endif

#ifdef FLY_TEST
#define LARA_SAFE (gFly || gInvincible)     // nothing kills her outright either (common.h FLY_TEST)
// Set while a flying Lara moves: the CPU she moves on, so the other's reads of the rooms are as ever. Her floors
// are then the level's own, no push block, bridge or trap door in them; the triggers on them still go off.
EWRAM_DATA static const CpuState* gFlyPass;
#define FLY_PASS (gFlyPass == cpuState())

// The level's own sector for one a door or a block has changed (Room::modify)
__attribute__((noinline, section(".fly"))) static const Sector* flySector(const Sector* sector)
{
    if (sector < dynSectors || sector >= dynSectors + dynSectorsCount)
        return sector;
    for (int32 i = 0; i < level.roomsCount; i++)
    {
        const Room* room = rooms + i;
        if (room->sectors != room->data.sectors && sector >= room->sectors &&
            sector < room->sectors + room->info->xSectors * room->info->zSectors) {
            return room->data.sectors + (sector - room->sectors);
        }
    }
    return sector;
}
#else
#define LARA_SAFE false
#endif

const Sector* Sector::getSectorBelow(int32 posX, int32 posZ) const
{
    if (roomBelow == NO_ROOM)
        return this;
    return rooms[roomBelow].getSector(posX, posZ)->getSectorBelow(posX, posZ);
}

const Sector* Sector::getSectorAbove(int32 posX, int32 posZ) const
{
    if (roomAbove == NO_ROOM)
        return this;
    return rooms[roomAbove].getSector(posX, posZ)->getSectorAbove(posX, posZ);
}

int32 Sector::getFloor(int32 x, int32 y, int32 z) const
{
    gLastFloorData = NULL;

    const Sector* lowerSector = getSectorBelow(x, z);
#ifdef FLY_TEST
    if (FLY_PASS) {
        lowerSector = flySector(lowerSector);
    }
#endif

    int32 floor = lowerSector->floor << 8;

    gLastFloorSlant = 0;

    if (lowerSector->floorIndex)
    {
        const FloorData* fd = level.floors + lowerSector->floorIndex;
        uint16 cmd = *fd++;

        if (FD_FLOOR_TYPE(cmd) == FLOOR_TYPE_FLOOR) // found floor
        {
            int32 sx = FD_SLANT_X(*fd);
            int32 sz = FD_SLANT_Z(*fd);
            // the camera looking for its place reads a steep slope as flat
            // at its sector's height (retail's GetHeight, 0600fff0, with ChunkyFlag)
            if (!gChunky || (abs(sx) <= 2 && abs(sz) <= 2))
            {
                gLastFloorSlant = *fd;
                int32 dx = x & 1023;
                int32 dz = z & 1023;
                // each product shifted as retail's GetHeight rounds it
                if (sx < 0) floor -= (sx * dx) >> 2; else floor += (sx * (1023 - dx)) >> 2;
                if (sz < 0) floor -= (sz * dz) >> 2; else floor += (sz * (1023 - dz)) >> 2;
            }
        }

        lowerSector->getTriggerFloorCeiling(x, y, z, &floor, NULL);
    }

    gFloorSector = lowerSector;
    return floor;
}

int32 Sector::getCeiling(int32 x, int32 y, int32 z) const
{
    return getCeilingOver(getSectorBelow(x, z), x, y, z);
}

// getCeiling right after this same sector's getFloor at the same x, z, with no other getFloor between: the lowest
// sector it found taken from it
int32 Sector::getCeilingToo(int32 x, int32 y, int32 z) const
{
    return getCeilingOver(gFloorSector, x, y, z);
}

int32 Sector::getCeilingOver(const Sector* lowerSector, int32 x, int32 y, int32 z) const
{
    const Sector* upperSector = getSectorAbove(x, z);

    int32 ceiling = upperSector->ceiling << 8;

    if (upperSector->floorIndex)
    {
        const FloorData* fd = level.floors + upperSector->floorIndex;
        uint16 cmd = *fd++;

        if (FD_FLOOR_TYPE(cmd) == FLOOR_TYPE_FLOOR) // skip floor
        {
            fd++;
            cmd = *fd++;
        }

        if (FD_FLOOR_TYPE(cmd) == FLOOR_TYPE_CEILING) // found ceiling
        {
            int32 sx = FD_SLANT_X(*fd);
            int32 sz = FD_SLANT_Z(*fd);
            int32 dx = x & 1023;
            int32 dz = z & 1023;
            // each product shifted as retail's GetCeiling (060109d4) rounds it;
            // a steep slope flat for the camera, as the floor's
            if (!gChunky || (abs(sx) <= 2 && abs(sz) <= 2))
            {
                if (sx < 0) ceiling += (sx * (1023 - dx)) >> 2; else ceiling -= (sx * dx) >> 2;
                if (sz < 0) ceiling += (sz * dz) >> 2; else ceiling -= (sz * (1023 - dz)) >> 2;
            }
        }
    }

    if (lowerSector->floorIndex)
    {
        lowerSector->getTriggerFloorCeiling(x, y, z, NULL, &ceiling);
    }

    return ceiling;
}

Room* Sector::getNextRoom() const
{
    if (!floorIndex)
        return NULL;

    // always in this order
    // - floor
    // - ceiling
    // - portal
    // - other

    const FloorData* fd = level.floors + floorIndex;
    uint16 cmd = *fd++;

    if (FD_FLOOR_TYPE(cmd) == FLOOR_TYPE_FLOOR)  // skip floor
    {
        if (FD_END(cmd)) return NULL;
        fd++;
        cmd = *fd++;
    }

    if (FD_FLOOR_TYPE(cmd) == FLOOR_TYPE_CEILING) // skip ceiling
    {
        if (FD_END(cmd)) return NULL;
        fd++;
        cmd = *fd++;
    }

    if (FD_FLOOR_TYPE(cmd) != FLOOR_TYPE_PORTAL) // no portal
        return NULL;

    ASSERT(*fd != NO_ROOM);

    return rooms + *fd;
}

void Sector::getTriggerFloorCeiling(int32 x, int32 y, int32 z, int32* floor, int32* ceiling) const
{
    if (!floorIndex)
        return;

    uint16 cmd;
    const FloorData* fd = level.floors + floorIndex;

    do {
        cmd = *fd++;
            
        switch (FD_FLOOR_TYPE(cmd))
        {
            case FLOOR_TYPE_PORTAL:
            case FLOOR_TYPE_FLOOR:
            case FLOOR_TYPE_CEILING:
            {
                fd++;
                break;
            }
            
            case FLOOR_TYPE_TRIGGER:
            {
                if (floor && !gLastFloorData) {
                    gLastFloorData = fd - 1;
                }

                fd++;
                uint16 trigger;

                do {
                    trigger = *fd++;

                    if (FD_ACTION(trigger) == TRIGGER_ACTION_ACTIVATE_OBJECT)
                    {
                    #ifdef FLY_TEST
                        if (!FLY_PASS)
                    #endif
                        items[FD_ARGS(trigger)].getItemFloorCeiling(x, y, z, floor, ceiling);
                    }

                    if (FD_ACTION(trigger) == TRIGGER_ACTION_ACTIVATE_CAMERA)
                    {
                        trigger = *fd++; // skip camera index
                    }

                } while (!FD_END(trigger));

                break;
            }

            case FLOOR_TYPE_LAVA:
                if (floor) {
                    gLastFloorData = fd - 1;
                }
                break;
        }

    } while (!FD_END(cmd));
}

#ifndef __32X__
#if !defined(USE_ASM) || defined(__3DO__) // TODO for 3DO
const Sector* Room::getSector(int32 x, int32 z) const
{
    int32 sx = X_ASR<10>(x - (info->x << 8));
    int32 sz = X_ASR<10>(z - (info->z << 8));

    // as retail's GetFloor (0600fcc8): on the first and last rows of z the
    // corner sectors are never read
    if (sz <= 0) {
        sz = 0;
        sx = X_CLAMP(sx, 1, info->xSectors - 2);
    } else if (sz >= info->zSectors - 1) {
        sz = info->zSectors - 1;
        sx = X_CLAMP(sx, 1, info->xSectors - 2);
    } else {
        sx = X_CLAMP(sx, 0, info->xSectors - 1);
    }

    return sectors + sx * info->zSectors + sz;
}
#endif
#endif

const Sector* Room::getWaterSector(int32 x, int32 z) const
{
    const Room* room = this;
    const Sector* sector = room->getSector(x, z);

    // go up to the air
    if (ROOM_FLAG_WATER(room->info->flags))
    {
        while (sector->roomAbove != NO_ROOM)
        {
            room = rooms + sector->roomAbove;

            if (!ROOM_FLAG_WATER(room->info->flags)) {
                return sector;
            }

            sector = room->getSector(x, z);
        }
        return sector;
    }
    
    // go down to the water
    while (sector->roomBelow != NO_ROOM)
    {
        room = rooms + sector->roomBelow;
        sector = room->getSector(x, z);

        if (ROOM_FLAG_WATER(room->info->flags)) {
            return sector;
        }
    }

    return NULL;
}

Room* Room::getRoom(int32 x, int32 y, int32 z)
{
    const Sector* sector = getSector(x, z);

    Room* room = this;

    while (1)
    {
        Room* nextRoom = sector->getNextRoom();
        if (!nextRoom)
            break;
        room = nextRoom;
        sector = room->getSector(x, z);
    };

    while (sector->roomAbove != NO_ROOM && y < (sector->ceiling << 8))
    {
        room = rooms + sector->roomAbove;
        sector = room->getSector(x, z);
    }

    while (sector->roomBelow != NO_ROOM && y >= (sector->floor << 8))
    {
        room = rooms + sector->roomBelow;
        sector = room->getSector(x, z);
    }

    gRoomSector = sector;
    return room;
}

bool Room::collideStatic(CollisionInfo &cinfo, const vec3i &p, int32 height)
{
    cinfo.staticHit = false;
    cinfo.offset = _vec3i(0, 0, 0);

    AABBi objBox;
    objBox.minX = -cinfo.radius;
    objBox.maxX =  cinfo.radius;
    objBox.minZ = -cinfo.radius;
    objBox.maxZ =  cinfo.radius;
    objBox.minY = -height;
    objBox.maxY = 0;

    Room** nearRoom = getNearRooms(p, cinfo.radius + 50, height + 50);  // as retail's CollideStaticObjects (0600e318)

    while (*nearRoom)
    {
        const Room* room = *nearRoom++;

        int32 rx = p.x - (room->info->x << 8);
        int32 ry = p.y;
        int32 rz = p.z - (room->info->z << 8);

        for (int i = 0; i < room->info->meshesCount; i++)
        {
            const RoomMesh* mesh = room->data.meshes + i;

        #ifdef NO_STATIC_MESH_PLANTS
            if (STATIC_MESH_ID(mesh->zf) < 10)
                continue;
        #endif

            const StaticMesh* staticMesh = level.staticMeshes + STATIC_MESH_ID(mesh->zf);

            if (staticMesh->flags & STATIC_MESH_FLAG_NO_COLLISION)
                continue;

            int32 x = (int32(mesh->xy) >> 16) - rx;
            int32 y = (int32(mesh->xy) << 16 >> 16) - ry;
            int32 z = (int32(mesh->zf) >> 16) - rz;

            if (abs(x) > MAX_STATIC_MESH_RADIUS || abs(z) > MAX_STATIC_MESH_RADIUS || abs(y) > MAX_STATIC_MESH_RADIUS)
                continue;

            AABBi meshBox(staticMesh->cbox);
            boxRotateYQ(meshBox, STATIC_MESH_QUADRANT(mesh->zf));
            boxTranslate(meshBox, x, y, z);

            if (!boxIntersect(meshBox, objBox))
                continue;

            cinfo.offset = boxPushOut(meshBox, objBox);

            // a push out past her radius is a hit in front, whichever way it
            // goes, and a mesh she overlaps a hit even with no push (retail's
            // CollideStaticObjects)
            bool flip = (cinfo.quadrant > 1);

            if (cinfo.quadrant & 1) {
                if (abs(cinfo.offset.z) > cinfo.radius) {
                    cinfo.offset.z = cinfo.pos.z - p.z;
                    cinfo.type = CT_FRONT;
                } else if (cinfo.offset.z != 0) {
                    cinfo.offset.x = 0;
                    cinfo.type = ((cinfo.offset.z > 0) ^ flip) ? CT_RIGHT : CT_LEFT;
                } else {
                    cinfo.offset = _vec3i(0, 0, 0);
                }
            } else {
                if (abs(cinfo.offset.x) > cinfo.radius) {
                    cinfo.offset.x = cinfo.pos.x - p.x;
                    cinfo.type = CT_FRONT;
                } else if (cinfo.offset.x != 0) {
                    cinfo.offset.z = 0;
                    cinfo.type = ((cinfo.offset.x > 0) ^ flip) ? CT_LEFT : CT_RIGHT;
                } else {
                    cinfo.offset = _vec3i(0, 0, 0);
                }
            }

            cinfo.staticHit = true;

            return true;
        }
    }

    return false;
}

void Room::reset()
{
    visible = false;
    clip = RectMinMax( FRAME_WIDTH, FRAME_HEIGHT, 0, 0 );
}

Room** Room::addNearRoom(Room** list, int32 x, int32 y, int32 z)
{
    Room* nearRoom = getRoom(x, y, z);

    int32 count = list - roomsList;
    for (int32 i = 0; i < count; i++)
    {
        if (roomsList[i] == nearRoom)
            return list;
    }

    *list++ = nearRoom;
    return list;
}

Room** Room::getNearRooms(const vec3i &pos, int32 radius, int32 height)
{
    Room** list = roomsList;

    *list++ = this;
    
    list = addNearRoom(list, pos.x - radius, pos.y, pos.z - radius);
    list = addNearRoom(list, pos.x + radius, pos.y, pos.z - radius);
    list = addNearRoom(list, pos.x + radius, pos.y, pos.z + radius);
    list = addNearRoom(list, pos.x - radius, pos.y, pos.z + radius);

    list = addNearRoom(list, pos.x - radius, pos.y - height, pos.z - radius);
    list = addNearRoom(list, pos.x + radius, pos.y - height, pos.z - radius);
    list = addNearRoom(list, pos.x + radius, pos.y - height, pos.z + radius);
    list = addNearRoom(list, pos.x - radius, pos.y - height, pos.z + radius);

    *list++ = NULL;

    return roomsList;
}

// this room and those through its portals, into the caller's list
// (MAX_ROOM_LIST): a push met on the way collides her with the room, whose
// statics take roomsList (retail's LaraBaddieCollision keeps its own)
int32 Room::getAdjRooms(Room** list)
{
    list[0] = this;
    for (int32 i = 0; i < info->portalsCount; i++)
    {
        list[i + 1] = rooms + data.portals[i].roomIndex;
    }
    return info->portalsCount + 1;
}

// The room's sectors made a copy that can change, from the pool, once;
// false if the pool hasn't room for them (the room's sectors stay as they are).
bool Room::modify()
{
    if (sectors == data.sectors)
    {
        int32 count = info->xSectors * info->zSectors;
        if (dynSectorsCount + count > dynSectorsMax)
            return false;

        sectors = dynSectors + dynSectorsCount;
        memcpy((Sector*)sectors, data.sectors, count * sizeof(Sector));
        dynSectorsCount += count;
    }
    return true;
}

void Room::add(ItemObj* item)
{
    item->room = this;
    item->nextItem = firstItem;
    firstItem = item;
}

// unlinked, its own link kept: a walk of the list standing on it goes on to
// the item after (retail's RemoveDrawnItem, 0601aadc; two pickups on one spot
// both taken by one pick-up)
void Room::remove(ItemObj* item)
{
    ASSERT(item && item->room == this);

    ItemObj* prev = NULL;
    ItemObj* curr = firstItem;

    while (curr)
    {
        ItemObj* next = curr->nextItem;

        if (curr == item)
        {
            if (prev) {
                prev->nextItem = next;
            } else {
                firstItem = next;
            }

            break;
        }

        prev = curr;
        curr = next;
    }
}

#define TRACE_SHIFT 10 // trace precision

// a step of the trace blocked by the floor or ceiling there: the target where
// it stopped, and ret (retail's xLOS and zLOS give -1 at the sector it is in,
// 0 at the next); the sector is the one getRoom just ended on
#define TRACE_CHECK(x, y, z, ret) \
{ \
    const Sector* sector = gRoomSector; \
    if (y > sector->getFloor(x, y, z) || y < sector->getCeilingToo(x, y, z)) \
    { \
        to.pos = p; \
        to.room = room; \
        return ret; \
    } \
}

int32 traceX(const Location &from, Location &to)
{
    vec3i d = to.pos - from.pos;

    if (!d.x)
        return 1;

    d.y = (d.y << TRACE_SHIFT) / d.x;
    d.z = (d.z << TRACE_SHIFT) / d.x;

    vec3i p = from.pos;

    Room* room = from.room;

    if (d.x < 0)
    {
        d.x = 1024;
        p.x &= ~1023;
        p.y += d.y * (p.x - from.pos.x) >> TRACE_SHIFT;
        p.z += d.z * (p.x - from.pos.x) >> TRACE_SHIFT;

        while (p.x > to.pos.x)
        {
            room = room->getRoom(p.x, p.y, p.z);
            TRACE_CHECK(p.x, p.y, p.z, -1);

            Room* nextRoom = room->getRoom(p.x - 1, p.y, p.z);
            TRACE_CHECK(p.x - 1, p.y, p.z, 0);

            room = nextRoom;
            p -= d;
        }
    }
    else
    {
        d.x = 1024;
        p.x |= 1023;
        p.y += d.y * (p.x - from.pos.x) >> TRACE_SHIFT;
        p.z += d.z * (p.x - from.pos.x) >> TRACE_SHIFT;

        while (p.x < to.pos.x)
        {
            room = room->getRoom(p.x, p.y, p.z);
            TRACE_CHECK(p.x, p.y, p.z, -1);

            Room* nextRoom = room->getRoom(p.x + 1, p.y, p.z);
            TRACE_CHECK(p.x + 1, p.y, p.z, 0);

            room = nextRoom;
            p += d;
        }
    }

    to.room = room;

    return 1;
}

int32 traceZ(const Location &from, Location &to)
{
    vec3i d = to.pos - from.pos;

    if (!d.z)
        return 1;

    d.x = (d.x << TRACE_SHIFT) / d.z;
    d.y = (d.y << TRACE_SHIFT) / d.z;

    vec3i p = from.pos;

    Room* room = from.room;

    if (d.z < 0)
    {
        d.z = 1024;
        p.z &= ~1023;
        p.x += d.x * (p.z - from.pos.z) >> TRACE_SHIFT;
        p.y += d.y * (p.z - from.pos.z) >> TRACE_SHIFT;

        while (p.z > to.pos.z)
        {
            room = room->getRoom(p.x, p.y, p.z);
            TRACE_CHECK(p.x, p.y, p.z, -1);

            Room* nextRoom = room->getRoom(p.x, p.y, p.z - 1);
            TRACE_CHECK(p.x, p.y, p.z - 1, 0);

            room = nextRoom;
            p -= d;
        }
    }
    else
    {
        d.z = 1024;
        p.z |= 1023;
        p.x += d.x * (p.z - from.pos.z) >> TRACE_SHIFT;
        p.y += d.y * (p.z - from.pos.z) >> TRACE_SHIFT;

        while (p.z < to.pos.z)
        {
            room = room->getRoom(p.x, p.y, p.z);
            TRACE_CHECK(p.x, p.y, p.z, -1);

            Room* nextRoom = room->getRoom(p.x, p.y, p.z + 1);
            TRACE_CHECK(p.x, p.y, p.z + 1, 0);

            room = nextRoom;
            p += d;
        }
    }

    to.room = room;

    return 1;
}

#undef TRACE_CHECK

// Retail's LOS (06010ca8): along the nearer axis first, then the other; past
// a wall there's no clearing, else the target clipped to the floor or ceiling
// between (ClipTarget) in its room, and clear only if both ways were.
bool trace(const Location &from, Location &to)
{
    int32 dx = abs(to.pos.x - from.pos.x);
    int32 dz = abs(to.pos.z - from.pos.z);

    int32 los1, los2;
    if (dz > dx) {
        los1 = traceX(from, to);
        los2 = traceZ(from, to);
    } else {
        los1 = traceZ(from, to);
        los2 = traceX(from, to);
    }

    if (!los2)
        return false;

    to.room = to.room->getRoom(to.pos.x, to.pos.y, to.pos.z);
    const Sector* sector = gRoomSector;

    int32 dy = to.pos.y - from.pos.y;

    if (dy)
    {
        int32 h = sector->getFloor(to.pos.x, to.pos.y, to.pos.z);
        if (to.pos.y <= h || from.pos.y >= h)
        {
            h = sector->getCeilingToo(to.pos.x, to.pos.y, to.pos.z);
            if (to.pos.y >= h || from.pos.y <= h)
            {
                h = WALL;
            }
        }

        if (h != WALL)
        {
            to.pos.y = h;
            h -= from.pos.y;
            to.pos.x = from.pos.x + (to.pos.x - from.pos.x) * h / dy; // @DIV
            to.pos.z = from.pos.z + (to.pos.z - from.pos.z) * h / dy; // @DIV
            return false;
        }
    }

    return los1 == 1 && los2 == 1;
}

// Retail's RefreshCamera (06010270): each of the trigger's camera commands in
// turn, the last one's verdict on the target kept: none (0) when a camera
// isn't the one shown or can't be, the fixed camera's (1), or no camera (2),
// when a target already looked at and not the last is dropped.
void checkCamera(const FloorData* fd, Camera* camera)
{
    int32 targetOk = 2;

    while (1)
    {
        uint16 triggerCmd = *fd++;

        switch (FD_ACTION(triggerCmd))
        {
            case TRIGGER_ACTION_ACTIVATE_CAMERA:
            {
                FD_SET_END(triggerCmd, FD_END(*fd++));

                if (FD_ARGS(triggerCmd) != camera->lastIndex)
                {
                    targetOk = 0;
                    break;
                }

                camera->index = FD_ARGS(triggerCmd);

                if (camera->timer < 0 || camera->mode == CAMERA_MODE_LOOK || camera->mode == CAMERA_MODE_COMBAT)
                {
                    camera->timer = -1;
                    targetOk = 0;
                    break;
                }

                camera->mode = CAMERA_MODE_FIXED;
                targetOk = 1;
                break;
            }

            case TRIGGER_ACTION_CAMERA_TARGET:
            {
                if (camera->mode == CAMERA_MODE_LOOK || camera->mode == CAMERA_MODE_COMBAT)
                    break;

                ASSERT(FD_ARGS(triggerCmd) < level.itemsCount);
                camera->lookAtItem = items + FD_ARGS(triggerCmd);
                break;
            }

            case TRIGGER_ACTION_FLYBY:
            {
                FD_SET_END(triggerCmd, FD_END(*fd++));
                break;
            }
        }

        if (FD_END(triggerCmd))
            break;
    };

    if (camera->lookAtItem && (!targetOk || (targetOk == 2 && (camera->lookAtItem->flags & ITEM_FLAG_LOOKED_AT) &&
                                             camera->lookAtItem != camera->lastItem))) {
        camera->lookAtItem = NULL;
    }
}

void checkTrigger(const FloorData* fd, ItemObj* lara)
{
    if (!fd)
        return;

    if (FD_FLOOR_TYPE(*fd) == FLOOR_TYPE_LAVA)
    {
                // standing on it is fatal (retail's TestTriggers: not heavy, at the floor)
        if (lara && lara->pos.y == lara->roomFloor) {
            lavaBurn(lara);
        }

        if (FD_END(*fd))
            return;

        fd++;
    }

    uint16 cmd = *fd++;
    uint16 data = *fd++;

    ItemObj* switchItem = NULL;
    ItemObj* cameraItem = NULL;

    Camera* camera = lara ? &lara->extraL->camera : &playersExtra[0].camera;

    if (camera->mode != CAMERA_MODE_OBJECT) {
        checkCamera(fd, camera);
    }

    if (!lara && FD_TRIGGER_TYPE(cmd) != TRIGGER_TYPE_OBJECT)
        return;

    if (lara)
    {
        switch (FD_TRIGGER_TYPE(cmd))
        {
            case TRIGGER_TYPE_ACTIVATE:
                break;

            case TRIGGER_TYPE_PAD:
            case TRIGGER_TYPE_ANTIPAD:
            {
                if (lara->pos.y != lara->roomFloor)
                    return;
                break;
            }

            case TRIGGER_TYPE_SWITCH:
            {
                switchItem = items + FD_ARGS(*fd);
                if (!useSwitch(switchItem, FD_TIMER(data)))
                    return;
                fd++;
                break;
            }

            case TRIGGER_TYPE_KEY:
            {
                ItemObj* keyItem = items + FD_ARGS(*fd);
                if (!useKey(keyItem, lara))
                    return;
                fd++;
                break;
            }

            case TRIGGER_TYPE_PICKUP:
            {
                ItemObj* pickupItem = items + FD_ARGS(*fd);
                if (!usePickup(pickupItem))
                    return;
                fd++;
                break;
            }
                
            case TRIGGER_TYPE_OBJECT:
                return;

            case TRIGGER_TYPE_COMBAT:
            {
                if (lara->extraL->weaponState != WEAPON_STATE_READY)
                    return;
                break;
            }

            case TRIGGER_TYPE_DUMMY:
                return;
        }
    }

    bool needFlip = false;
    int32 effect = FX_NONE;

    while (1)
    {
        uint16 triggerCmd = *fd++;

        switch (FD_ACTION(triggerCmd))
        {
            case TRIGGER_ACTION_ACTIVATE_OBJECT:
            {
                ASSERT(FD_ARGS(triggerCmd) < level.itemsCount);
                ItemObj* item = items + FD_ARGS(triggerCmd);
                
                if (item->flags & ITEM_FLAG_ONCE)
                    break;

                // a creature's timer holds its radius: they have no use for a
                // trigger's timer, nor have retail's
                if (item->health == NOT_ENEMY)
                {
                    item->timer = FD_TIMER(data);
                    if (item->timer != 1) {
                        item->timer *= 30;
                    }
                }

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH) {
                    item->flags ^= (FD_MASK(data) << ITEM_FLAGS_MASK_SHIFT);
                } else if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_ANTIPAD) {
                    item->flags &= ~(FD_MASK(data) << ITEM_FLAGS_MASK_SHIFT);
                } else {
                    item->flags |= (FD_MASK(data) << ITEM_FLAGS_MASK_SHIFT);
                }

                if ((item->flags & ITEM_FLAG_MASK) != ITEM_FLAG_MASK)
                    break;

                if (FD_ONCE(data)) {
                    item->flags |= ITEM_FLAG_ONCE;
                }

                if (item->flags & ITEM_FLAG_ACTIVE)
                    break;

                item->trigger();

                break;
            }

            case TRIGGER_ACTION_ACTIVATE_CAMERA:
            {
                uint16 cam = *fd++;
                FD_SET_END(triggerCmd, FD_END(cam));

                if (level.cameras[FD_ARGS(triggerCmd)].flags & FIXED_CAMERA_FLAG_ONCE)
                    break;

                camera->index = FD_ARGS(triggerCmd);

                if (camera->mode == CAMERA_MODE_LOOK || camera->mode == CAMERA_MODE_COMBAT)
                    break;

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_COMBAT)
                    break;

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH && (switchItem->state == 1) && (FD_TIMER(data) != 0))
                    break;

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH || camera->index != camera->lastIndex)
                {
                    camera->timer = FD_TIMER(cam);
                    if (camera->timer != 1) {
                        camera->timer *= 30;
                    }

                    if (FD_ONCE(cam)) {
                        level.cameras[camera->index].flags |= FIXED_CAMERA_FLAG_ONCE;
                    }
                
                    camera->speed = (FD_SPEED(cam) << 3) + 1;
                    camera->mode = lara ? CAMERA_MODE_FIXED : CAMERA_MODE_OBJECT;
                }
                break;
            }

            case TRIGGER_ACTION_FLOW:
            {
                if (lara) {
                    lara->extraL->flowSink = level.cameras + FD_ARGS(triggerCmd);
                }
                break;
            }

            case TRIGGER_ACTION_FLIP:
            {
                uint8 &flip = gSaveGame.flipmaps[FD_ARGS(triggerCmd)];

                if (flip & FLIP_FLAG_ONCE)
                    break;

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH) {
                    flip ^= FD_MASK(data);
                } else {
                    flip |= FD_MASK(data);
                }

                bool active = (flip & FLIP_FLAG_MASK) == FLIP_FLAG_MASK;
                if (active && FD_ONCE(data)) {
                    flip |= FLIP_FLAG_ONCE;
                }

                if (active != (gSaveGame.flipped != 0)) {
                    needFlip = true;
                }
                break;
            }

            case TRIGGER_ACTION_FLIP_ON:
            {
                if ((gSaveGame.flipmaps[FD_ARGS(triggerCmd)] & FLIP_FLAG_MASK) == FLIP_FLAG_MASK && !gSaveGame.flipped) {
                    needFlip = true;
                }
                break;
            }

            case TRIGGER_ACTION_FLIP_OFF:
            {
                if ((gSaveGame.flipmaps[FD_ARGS(triggerCmd)] & FLIP_FLAG_MASK) == FLIP_FLAG_MASK && gSaveGame.flipped) {
                    needFlip = true;
                }
                break;
            }

            case TRIGGER_ACTION_CAMERA_TARGET:
            {
                cameraItem = items + FD_ARGS(triggerCmd);
                break;
            }

            case TRIGGER_ACTION_END:
                nextLevel(LevelID(gLevelID + 1));
                break;

            case TRIGGER_ACTION_SOUNDTRACK:
            {
                int32 track = doTutorial(lara, FD_ARGS(triggerCmd));

                if (track == 0) break;

                uint8 &flags = gSaveGame.tracks[track];

                if (flags & TRACK_FLAG_ONCE)
                    break;

                if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_SWITCH)
                    flags ^= FD_MASK(data);
                else if (FD_TRIGGER_TYPE(cmd) == TRIGGER_TYPE_ANTIPAD)
                    flags &= ~FD_MASK(data);
                else
                    flags |= FD_MASK(data);

                // played unless it's the level's current track, which only
                // a level's start resets (retail's TriggerCDTrack, 06011488)
                if ((flags & TRACK_FLAG_MASK) == TRACK_FLAG_MASK)
                {
                    if (FD_ONCE(data)) {
                        flags |= TRACK_FLAG_ONCE;
                    }
                    if (track != gLevelTrack) {
                        musicPlay(track);
                    }
                } else {
                    sndStopTrack();
                }
                break;
            }

            case TRIGGER_ACTION_EFFECT:
                effect = FD_ARGS(triggerCmd);
                break;

            case TRIGGER_ACTION_SECRET:
            {
                if (gSaveGame.secrets & (1 << FD_ARGS(triggerCmd)))
                    break;
                gSaveGame.secrets |= (1 << FD_ARGS(triggerCmd));
                sndPlayTrack(13);
                break;
            }

            case TRIGGER_ACTION_CLEAR_BODIES:
                break;

            case TRIGGER_ACTION_FLYBY:
                FD_SET_END(triggerCmd, FD_END(*fd++));
                break;

            case TRIGGER_ACTION_CUTSCENE:
                break;
        }

        if (FD_END(triggerCmd))
            break;
    };

    // a trigger's effect comes with its flip; a flip without one leaves the
    // running effect be (retail's TestTriggers, 06010350)
    if (needFlip)
    {
        flipMap();
        if (effect != FX_NONE) {
            setEffect(effect, lara);
        }
    }

    if (cameraItem && (camera->mode == CAMERA_MODE_FIXED || camera->mode == CAMERA_MODE_OBJECT))
    {
        camera->lookAtItem = cameraItem;
    }
}

#endif
