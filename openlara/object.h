#ifndef H_OBJECT
#define H_OBJECT

#include "item.h"
#include "lara.h"
#include "inventory.h"

vec3i getBlockOffset(int16 angleY, int32 offset)
{
    if (angleY == ANGLE_0)
        return _vec3i(0, 0, -offset);
    if (angleY == ANGLE_180)
        return _vec3i(0, 0, offset);
    if (angleY == ANGLE_90)
        return _vec3i(-offset, 0, 0);
    return _vec3i(offset, 0, 0);
}

struct Limit
{
    AABBs box;
    vec3s angle;
};

// armcpp won't initialize structs

const int16 LIMIT_SWITCH[] = {
    -200, 200, 0, 0, 312, 512,
    ANGLE(10), ANGLE(30), ANGLE(10)
};

const int16 LIMIT_SWITCH_UW[] = {
    -1024, 1024, -1024, 1024, -1024, 512,
    14560, 14560, 14560
};

const int16 LIMIT_BLOCK[] = {
    -300, 300, 0, 0, -692, -512,
    ANGLE(10), ANGLE(30), ANGLE(10)
};

const int16 LIMIT_PICKUP[] = {
    -256, 256, -100, 100, -256, 100,
    ANGLE(10), 0, 0
};

const int16 LIMIT_PICKUP_UW[] = {
    -512, 512, -512, 512, -512, 512,
    ANGLE(45), ANGLE(45), ANGLE(45)
};

const int16 LIMIT_HOLE[] = {
    -200, 200, 0, 0, 312, 512,
    ANGLE(10), ANGLE(30), ANGLE(10)
};

const int16 LIMIT_SCION[] = {
    -256, 256, 540, 740, -350, -200,
    ANGLE(10), 0, 0
};

const int16 LIMIT_SCION_HOLDER[] = {
    -256, 256, 206, 306, -862, -200,
    ANGLE(10), 0, 0
};

const int16 LIMIT_MIDAS[] = {
    -700, 700, 284, 996, -700, 700,
    ANGLE(10), ANGLE(30), ANGLE(10)
};


struct Object : ItemObj
{
    Object(Room* room) : ItemObj(room) {}

    virtual void update()
    {
        animProcess();
    }

    bool isActive()
    {
        if (((flags & ITEM_FLAG_MASK) != ITEM_FLAG_MASK) || (timer == -1))
            return (flags & ITEM_FLAG_REVERSE) != 0;

        if (timer == 0)
            return (flags & ITEM_FLAG_REVERSE) == 0;

        timer--;

        if (timer == 0)
            timer = -1;

        return (flags & ITEM_FLAG_REVERSE) == 0;
    }

    bool checkLimit(Lara* lara, const int16* limitData)
    {
        Limit* limit = (Limit*)limitData;

        // the turn between them, wrapped (retail's TestLaraPosition, 0600f1bc)
        int32 ax = abs(int16(lara->angle.x - angle.x));
        int32 ay = abs(int16(lara->angle.y - angle.y));
        int32 az = abs(int16(lara->angle.z - angle.z));

        if (ax > limit->angle.x || ay > limit->angle.y || az > limit->angle.z)
            return false;

        vec3i d = lara->pos - pos;

        matrixSetIdentity();
        matrixRotateZ(-angle.z);
        matrixRotateX(-angle.x);
        matrixRotateY(-angle.y);

        const Matrix &m = matrixGet();

        vec3i p;
        p.x = DP33(m.e00, m.e01, m.e02, d.x, d.y, d.z) >> FIXED_SHIFT;
        p.y = DP33(m.e10, m.e11, m.e12, d.x, d.y, d.z) >> FIXED_SHIFT;
        p.z = DP33(m.e20, m.e21, m.e22, d.x, d.y, d.z) >> FIXED_SHIFT;

        return boxContains(limit->box, p);
    }

    void collideDefault(Lara* lara, CollisionInfo* cinfo)
    {
        if (!updateHitMask(lara, cinfo))
            return;

        if (!cinfo->enemyPush)
            return;

        collidePush(lara, cinfo, false);
    }
};


struct SpriteEffect : ItemObj
{
    SpriteEffect(Room* room) : ItemObj(room)
    {
        tick = 0;
        timer = 0;
        hSpeed = 0;
        frameIndex = 0;
        activate();
    }

    virtual void update()
    {
        tick++;
        if (tick >= timer)
        {
            tick = 0;

            if (flags & ITEM_FLAG_ANIMATED)
            {
                frameIndex++;
                if (frameIndex >= -level.models[type].count)
                {
                    remove();
                    return;
                }
            } else {
                remove();
                return;
            }
        }

        if (hSpeed)
        {
            int32 s, c;
            sincos(angle.y, s, c);
            pos.x += s * hSpeed >> FIXED_SHIFT;
            pos.z += c * hSpeed >> FIXED_SHIFT;
        }
    }
};


// Retail's ItemNearLara (06014f30): within dist of her across, and within
// her height, to her feet (the PC's reaches 100 below them; the Saturn's not).
bool itemNearLara(const Lara* lara, const vec3i &p, int32 dist)
{
    int32 x = p.x - lara->pos.x;
    int32 y = p.y - lara->pos.y;
    int32 z = p.z - lara->pos.z;
    if (x < -dist || x > dist || z < -dist || z > dist || y < -3 * 1024 || y > 3 * 1024 ||
        x * x + z * z > dist * dist)
        return false;
    const AABBs &box = lara->getBoundingBox(true);
    return y >= box.minY && y <= box.maxY;
}


// A creature's shot that flies (retail's ControlMissile, 060316a0; TR1X
// effects/missile.c). MUTANT_BULLET is the shard (O_MISSILE2): 30 to Lara, or
// a ricochet off what it strikes. CENTAUR_BULLET is the rocket (O_MISSILE3):
// 100 to Lara and a stagger, or where it strikes a burst that does up to 100
// within a sector of her. hSpeed is its speed along its heading and pitch.
struct Missile : ItemObj
{
    enum {
        SHARD_DAMAGE = 30,
        ROCKET_DAMAGE = 100,
        ROCKET_RANGE = 1024 * 1024
    };

    Missile(Room* room) : ItemObj(room)
    {
        flags &= ~ITEM_FLAG_COLLISION;
        activate();
    }

    

    // what the shot turns into, where it is, heading and speed given
    void become(ItemType fxType, int32 fxAngle, int32 fxSpeed, int32 fxTimer, int32 fxFrame)
    {
        vec3i p = pos;
        Room* r = room;
        remove();
        ItemObj* fx = ItemObj::add(fxType, r, p, fxAngle);
        if (!fx)
            return;
        fx->hSpeed = int16(fxSpeed);
        fx->timer = int16(fxTimer);
        fx->frameIndex = int16(fxFrame);
        if (fxType != ITEM_RICOCHET) {
            fx->flags |= ITEM_FLAG_ANIMATED;
        }
    }

    virtual void update()
    {
        int32 s, c;
        sincos(angle.x, s, c);
        int32 speed = (hSpeed * c) >> FIXED_SHIFT;
        pos.y += (hSpeed * sin(-angle.x)) >> FIXED_SHIFT;
        sincos(angle.y, s, c);
        pos.z += (speed * c) >> FIXED_SHIFT;
        pos.x += (speed * s) >> FIXED_SHIFT;

        Room* nextRoom = room->getRoom(pos.x, pos.y, pos.z);
        const Sector* sector = gRoomSector;
        Lara* lara = getLara(pos);

        if (pos.y >= sector->getFloor(pos.x, pos.y, pos.z) || pos.y <= sector->getCeilingToo(pos.x, pos.y, pos.z))
        {
            if (type == ITEM_MUTANT_BULLET)
            {
                soundPlay(SND_RICOCHET, &pos);
                become(ITEM_RICOCHET, 0, 0, 6, rand_logic() / 11000);
                return;
            }

            soundPlay(SND_EXPLOSION, &pos);
            vec3i d = pos - lara->pos;
            int32 range = d.x * d.x + d.y * d.y + d.z * d.z;
            if (range < ROCKET_RANGE) {
                lara->hit((ROCKET_RANGE - range) * ROCKET_DAMAGE / ROCKET_RANGE, pos, 0);
            }
            become(ITEM_EXPLOSION, 0, 0, 2, 0);
            return;
        }

        if (nextRoom != room)
        {
            room->remove(this);
            nextRoom->add(this);
        }

        if (!itemNearLara(lara, pos, 200))
            return;

        if (type == ITEM_MUTANT_BULLET)
        {
            lara->hit(SHARD_DAMAGE, pos, 0);
            soundPlay(SND_BULLET_HIT, &pos);
            become(ITEM_BLOOD, lara->angle.y, lara->hSpeed, 4, 0);
            return;
        }

        lara->hit(ROCKET_DAMAGE, pos, 0);
        if (lara->health > 0)
        {
            soundPlay(SND_DAMAGE, &lara->pos);
            lara->animHit(pos.x - lara->pos.x, pos.z - lara->pos.z, 5);
        }
        soundPlay(SND_EXPLOSION, &pos);
        become(ITEM_EXPLOSION, 0, 0, 2, 0);     // retail turns it with her, but a burst doesn't move
    }
};


// A piece of a creature that burst (retail's O_BODY_PART: ControlBodyPart
// 0603202c, made by ExplodingDeath 06031c64): one of its meshes flying off
// along its heading, tumbling, falling, bouncing off a ceiling. One that
// carries damage bursts at the floor or on Lara, hurting her by it; one that
// doesn't is gone at the floor. headOffset is its mesh (level.meshes), timer
// its damage, hSpeed and vSpeed its speeds.
struct BodyPart : ItemObj
{
    BodyPart(Room* room) : ItemObj(room)
    {
        flags &= ~ITEM_FLAG_COLLISION;
        activate();
    }

    void burst(Room* at)
    {
        vec3i p = pos;
        remove();
        ItemObj* fx = ItemObj::add(ITEM_EXPLOSION, at, p, 0);
        if (fx)
        {
            fx->timer = 2;
            fx->flags |= ITEM_FLAG_ANIMATED;
            soundPlay(SND_EXPLOSION, &fx->pos);     // a sound keeps the address of its place while it plays
        }
    }

    virtual void update()
    {
        angle.x += 0x38E;   // 5 degrees a tick
        angle.z += 0x71C;   // 10
        int32 s, c;
        sincos(angle.y, s, c);
        pos.z += hSpeed * c >> FIXED_SHIFT;
        pos.x += hSpeed * s >> FIXED_SHIFT;
        vSpeed += GRAVITY;
        pos.y += vSpeed;

        Room* nextRoom = room->getRoom(pos.x, pos.y, pos.z);
        const Sector* sector = gRoomSector;
        int32 ceiling = sector->getCeiling(pos.x, pos.y, pos.z);
        if (pos.y < ceiling)
        {
            vSpeed = -vSpeed;
            pos.y = ceiling;
        }

        if (pos.y >= sector->getFloor(pos.x, pos.y, pos.z))
        {
            if (timer) {
                burst(room);
            } else {
                remove();
            }
            return;
        }

        // within twice its damage of her (none: never)
        Lara* lara = getLara(pos);
        if (timer && itemNearLara(lara, pos, timer * 2))
        {
            lara->hit(timer, pos, 0);
            if (lara->health > 0) {
                lara->animHit(pos.x - lara->pos.x, pos.z - lara->pos.z, 5);
            }
            burst(nextRoom);
            return;
        }

        if (nextRoom != room)
        {
            room->remove(this);
            nextRoom->add(this);
        }
    }

    // its mesh turned by its angles where it is, lit flat by its room's
    // lights and the fog (retail's DrawEffect lights it by whatever drew
    // last): halfway between its room's brightest light at it and the
    // ambient, as an item's light averages (pose.s poseLightAsm)
    virtual void draw()
    {
        const RoomInfo* info = room->info;
        int32 ambient = info->ambient << 5;
        if (info->lightsCount)
        {
            const int32 base = 8191 - ambient;
            int32 brightest = 0;
            for (int32 i = 0; i < info->lightsCount; i++)
            {
                const Light &l = room->data.lights[i];
                int32 dx = pos.x - ((info->x << 8) + l.pos.x);
                int32 dy = pos.y - l.pos.y;
                int32 dz = pos.z - ((info->z << 8) + l.pos.z);
                int32 dist = (dx * dx + dy * dy + dz * dz) >> 12;
                int32 att = X_SQR(l.radius << 8) >> 12;
                brightest = X_MAX(brightest, (l.intensity << 5) * att / (dist + att) + base);
            }
            ambient = 8191 - ((brightest + base) >> 1);
        }

        // under the scene's view as the renderer takes it (render.cpp view)
        matrixPush();
        Matrix &m = matrixGet();
        m.e00 = gViewRotation[0]; m.e01 = gViewRotation[1]; m.e02 = gViewRotation[2]; m.e03 = 0;
        m.e10 = gViewRotation[3]; m.e11 = gViewRotation[4]; m.e12 = gViewRotation[5]; m.e13 = 0;
        m.e20 = gViewRotation[6]; m.e21 = gViewRotation[7]; m.e22 = gViewRotation[8]; m.e23 = 0;
        matrixTranslateAbs(pos.x, pos.y, pos.z);
        matrixRotateYXZ(angle.x, angle.y, angle.z);
        int32 depth = m.e23 >> FIXED_SHIFT;
        if (depth > FOG_MIN) {
            ambient = X_MIN(ambient + depth - FOG_MIN, 8191);
        }
        renderMesh(headOffset, ambient, 0);
        matrixPop();
    }
};

// Retail's ExplodingDeath (06031c64): each of the item's meshes in meshBits it
// still shows flies off as a BodyPart from where its pose puts it, on a
// random heading, faster for the torso (Adam), carrying damage. True once it
// shows none of its meshes. (Retail turns the head and neck by the
// creature's extra angles first; the parts here start from the pose without
// them.)
bool explodingDeath(ItemObj* item, uint32 meshBits, int32 damage)
{
    const Model &model = level.models[item->type];
    const AnimFrame* frame = item->getFrame();
    const uint32* angles = (const uint32*)(frame->angles + 1);
    const ModelNode* node = level.nodes + model.nodeIndex;
    const int32 shift = (item->type == ITEM_ADAM) ? 7 : 8;

    Matrix* oldMatrixPtr = gMatrixPtr;
    matrixPush();
    matrixSetIdentity();
    matrixRotateYXZ(item->angle.x, item->angle.y, item->angle.z);
    matrixFrame(&frame->pos, angles);

    // the creature's head and neck turns at their bones, as retail's (its
    // AI data, as getJoint)
    const int16* extraAngles = (item->type != ITEM_LARA && item->extra) ? (const int16*)item->extra : NULL;

    for (int32 i = 0; i < model.count; i++)
    {
        if (i)
        {
            if (node->flags & 1) matrixPop();
            if (node->flags & 2) matrixPush();
            matrixFrame(&node->pos, ++angles);
            if (extraAngles)
            {
                if (node->flags & NODE_FLAG_ROTY) matrixRotateY(*extraAngles++);
                if (node->flags & NODE_FLAG_ROTX) matrixRotateX(*extraAngles++);
                if (node->flags & NODE_FLAG_ROTZ) matrixRotateZ(*extraAngles++);
            }
            node++;
        }

        const uint32 bit = 1u << i;
        if (!(meshBits & item->visibleMask & bit))
            continue;
        item->visibleMask &= ~bit;

        const Matrix &m = matrixGet();
        vec3i p = item->pos;
        p.x += m.e03 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT);
        p.y += m.e13 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT);
        p.z += m.e23 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT);

        // its random numbers drawn once it has an effect (retail's
        // ExplodingDeath, 06031c64: none when CreateEffect gives none)
        ItemObj* part = ItemObj::add(ITEM_BODY_PART, item->room, p, 0);
        if (!part)
            continue;
        part->angle.y = int16((rand_logic() - 0x4000) * 2);
        part->hSpeed = int16(rand_logic() >> shift);
        part->vSpeed = int16(-rand_logic() >> shift);
        part->timer = int16(damage);
        part->headOffset = uint16(model.start + i);
    }

    gMatrixPtr = oldMatrixPtr;
    return !(item->visibleMask & (0x7FFFFFFFu >> (31 - model.count)));
}


// A creature's gun flash (retail's O_GUN_FLASH: made by GunShot 060286e4,
// ControlGunShot): the muzzle flash's mesh at the gun for 3 ticks, rolled
// afresh each tick, lit at its full light (intensity 128: retail's shade
// 4096).
struct GunFlash : ItemObj
{
    GunFlash(Room* room) : ItemObj(room)
    {
        flags &= ~ITEM_FLAG_COLLISION;
        timer = 3;
        activate();
    }

    virtual void update()
    {
        if (!--timer)
        {
            remove();
            return;
        }
        angle.z = int16(rand_logic());
    }
};


struct Bubble : ItemObj
{
    Bubble(Room* room) : ItemObj(room)
    {
        soundPlay(SND_BUBBLE, &pos, SND_WET);
        frameIndex = rand_draw() % (-level.models[type].count);
        vSpeed = -(10 + (rand_draw() % 6));
        angle = _vec3s(0, 0, ANGLE_90);
        activate();

        roomFloor = getWaterLevel();
    }

    virtual void update()
    {
        pos.y += vSpeed;
        if (roomFloor > pos.y)
        {
            remove();
            return;
        }

        angle.x += ANGLE(9);
        angle.z += ANGLE(13);

        int32 dx = sin(angle.x);
        int32 dz = sin(angle.z);

        pos.x += dx * 11 >> FIXED_SHIFT;
        pos.z += dz * 8 >> FIXED_SHIFT;

        Room* nextRoom = room->getRoom(pos.x, pos.y, pos.z);
        if (nextRoom != room)
        {
            room->remove(this);
            nextRoom->add(this);
        }
    }
};


struct ViewTarget : Object
{
    ViewTarget(Room* room) : Object(room) {}

    virtual void draw() {}
};


// The Great Pyramid's Scion (SCION_TARGET, retail's O_SCION_ITEM3 and its
// Scion3Control, 06026640): a trigger wakes it, and then Lara's guns lock on
// to its 5 hit points. Shot to pieces it vanishes, sets off the trigger
// under it (the way out), and bursts every 10 ticks for 3 s, shaking the
// camera; then it stops, its slot kept, as a level item's is.
struct Scion3 : Object
{
    Scion3(Room* room) : Object(room)
    {
        health = 5;
    }

    virtual void hit(int32 damage, const vec3i &point, int32 soundId)
    {
        if (health > 0 && health <= damage) {
            gSaveGame.kills++;
        }
        health -= damage;
        fxBlood(point, angle.y, 0);     // retail's HitTarget, 0601fff4
    }

    virtual void update()
    {
        // the ticks since it was shot: retail's own static, not the item's
        // timer, which a trigger sets once the item is NOT_ENEMY
        static int32 since;

        if (health > 0)
        {
            since = 0;
            animProcess();
            return;
        }

        if (since == 0)
        {
            flags = (flags & ~ITEM_FLAG_STATUS) | ITEM_FLAG_STATUS_INVISIBLE;
            health = NOT_ENEMY;
            room->getRoom(pos.x, pos.y, pos.z);
            gRoomSector->getFloor(pos.x, pos.y, pos.z);
            checkTrigger(gLastFloorData, NULL);
            room->remove(this);
        }

        // its random numbers drawn once it has an effect
        ItemObj* fx;
        if (since % 10 == 0 && (fx = ItemObj::add(ITEM_EXPLOSION, room, pos, 0)) != NULL)
        {
            fx->pos.x += (rand_logic() - 0x4000) / 32;
            fx->pos.y += (rand_logic() - 0x4000) / 256 - 500;
            fx->pos.z += (rand_logic() - 0x4000) / 32;
            fx->timer = 2;
            fx->flags |= ITEM_FLAG_ANIMATED;
            soundPlay(SND_EXPLOSION, &fx->pos);
            cameraBounce(-200);
        }

        if (++since == 90) {
            deactivate();
        }
    }
};


// A waterfall's spray (retail's ControlWaterFall, 0601586c): switched on
// (its trigger's code bits all set) and Lara within 10 sectors each way, a
// splash a tick at its height, within a sector of it from the draw random
// numbers; unseen itself.
struct Waterfall : Object
{
    Waterfall(Room* room) : Object(room) {}

    virtual void update()
    {
        if ((flags & ITEM_FLAG_MASK) != ITEM_FLAG_MASK)
            return;

        const Lara* lara = getLara(pos);
        const vec3i d = pos - lara->pos;
        if (abs(d.x) > 10240 || abs(d.y) > 10240 || abs(d.z) > 10240)
            return;

        vec3i p = pos;
        p.x += ((rand_draw() - 0x4000) << 10) / 0x7FFF;
        p.z += ((rand_draw() - 0x4000) << 10) / 0x7FFF;
        if (ItemObj* splash = ItemObj::add(ITEM_SPLASH, room, p, 0))
        {
            splash->timer = 1;
            splash->flags |= ITEM_FLAG_ANIMATED;
        }
    }

    virtual void draw() {}
};


// A lava fountain (retail's LavaEmitterControl, 060309b8): unseen and solid;
// triggered, a blob of lava a tick, any way, with its sound.
struct LavaEmitter : Object
{
    LavaEmitter(Room* room) : Object(room) {}

    virtual void update()
    {
        // its random numbers drawn once it has an effect (retail's
        // LavaEmitterControl: none when CreateEffect gives none)
        ItemObj* fx = ItemObj::add(ITEM_LAVA_PARTICLE, room, pos, 0);
        if (fx)
        {
            fx->angle.y = int16((rand_logic() - 0x4000) * 2);
            fx->hSpeed = int16(rand_logic() >> 10);
            fx->vSpeed = int16(-rand_logic() / 200);
            fx->frameIndex = int16((4 * rand_logic()) / 0x7FFF);
            soundPlay(SND_LAVA, &pos);
        }
    }

    virtual void draw() {}
};

// A blob of lava (retail's LavaControl, 06030aa0): it flies and falls, gone
// at a floor or ceiling, or on Lara for 10.
struct LavaParticle : ItemObj
{
    LavaParticle(Room* room) : ItemObj(room)
    {
        flags &= ~ITEM_FLAG_COLLISION;
        activate();
    }

    virtual void update()
    {
        int32 s, c;
        sincos(angle.y, s, c);
        pos.z += (hSpeed * c) >> FIXED_SHIFT;
        pos.x += (hSpeed * s) >> FIXED_SHIFT;
        vSpeed += GRAVITY;
        pos.y += vSpeed;

        Room* nextRoom = room->getRoom(pos.x, pos.y, pos.z);
        const Sector* sector = gRoomSector;
        if (pos.y >= sector->getFloor(pos.x, pos.y, pos.z) || pos.y < sector->getCeilingToo(pos.x, pos.y, pos.z))
        {
            remove();
            return;
        }

        Lara* lara = getLara(pos);
        if (itemNearLara(lara, pos, 200))
        {
            lara->hit(10, pos, 0);
            remove();
            return;
        }

        if (nextRoom != room)
        {
            room->remove(this);
            nextRoom->add(this);
        }
    }
};


struct Door : Object
{
    enum {
        STATE_CLOSE,
        STATE_OPEN
    };

    Door(Room* room) : Object(room)
    {
        flags |= ITEM_FLAG_COLLISION;
        action(true, true);
    }

    virtual void update()
    {
        if (isActive()) {
            if (state == STATE_CLOSE) {
                goalState = STATE_OPEN;
            } else {
                action(false, false);
            }
        } else {
            if (state == STATE_OPEN) {
                goalState = STATE_CLOSE;
            } else {
                action(true, false);
            }
        }

        animProcess();
    }

    // retail's DoorCollision (0600ecc0): Lara pushed out of the panel,
    // staggered while it moves
    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!updateHitMask(lara, cinfo))
            return;

        if (cinfo->enemyPush) {
            collidePush(lara, cinfo, state != goalState);
        }
    }

    // The door's sector and the one behind it shut or opened, in the room's
    // flipped version too (retail's DoorControl 06025e94 writes all four,
    // whoever is near). Not while Lara stands on one of them, as TRX: retail
    // shuts her inside the wall.
    void action(bool close, bool init)
    {
        vec3i nextPos = getBlockOffset(angle.y, 1);
        nextPos.x = pos.x + (nextPos.x << 10);
        nextPos.z = pos.z + (nextPos.z << 10);

        if (close && !init)
        {
            const Lara* lara = getLara(pos);
            int32 lx = lara->pos.x >> 10, lz = lara->pos.z >> 10;
            bool level = abs(lara->pos.y - pos.y) < 1024;   // on its floor, not a storey above or below
            if (level && ((lx == (nextPos.x >> 10) && lz == (nextPos.z >> 10)) || (lx == (pos.x >> 10) && lz == (pos.z >> 10))))
                return;
        }

        setDoorState(close, false, room, nextPos.x, nextPos.z); // use the sector behind the door
        if (room->alternateRoom != NO_ROOM) {
            setDoorState(close, false, rooms + room->alternateRoom, nextPos.x, nextPos.z);
        }
    }

    void setDoorState(bool close, bool behind, Room* room, int32 x, int32 z)
    {
        if (!room->modify())    // make room->sectors dynamic (non ROM)
            return;

        Sector* sector = (Sector*)room->getSector(x, z); // now we can modify room sectors

        Room* nextRoom;

        // the box blocked is the sector's own, or for a portal sector the one
        // behind it (retail's InitialiseDoor, 06025960)
        const Sector* old = room->data.sectors + (sector - room->sectors);
        uint16 box = old->boxIndex;
        Room* through = old->getNextRoom();
        if (through) {
            const Sector* behind = through->getSector(x, z);
            box = through->data.sectors[behind - through->sectors].boxIndex;
        }
        blockBox(box, close);

        bool wall = close;
    #ifdef FLY_TEST
        wall = wall && !gFly;   // flying, she passes shut doors: their sectors open, their boxes still shut
    #endif
        if (wall) {
            nextRoom = sector->getNextRoom();

            sector->floorIndex = 0;
            sector->boxIndex   = NO_BOX;
            sector->roomBelow  = NO_ROOM;
            sector->floor      = NO_FLOOR;
            sector->roomAbove  = NO_ROOM;
            sector->ceiling    = NO_FLOOR;
        } else {
            *sector = room->data.sectors[sector - room->sectors];

            nextRoom = sector->getNextRoom();
        }

        if (!behind && nextRoom) {
            setDoorState(close, true, nextRoom, pos.x, pos.z); // use sector from item pos
            if (nextRoom->alternateRoom != NO_ROOM) {   // and the room beyond's flipped version (retail's d2flip)
                setDoorState(close, true, rooms + nextRoom->alternateRoom, pos.x, pos.z);
            }
        }
    }
};


#ifdef FLY_TEST
// gFly turned: every door's sectors as the flag says, not only the active
// doors' that run action() each tick. Landing on a shut door's sector leaves
// it open (action's check); an active door shuts it once she's off it, an
// inactive one when it next moves.
void flyDoors()
{
    for (int32 i = 0; i < level.itemsCount; i++)
    {
        ItemObj* item = items + i;
        if (item->type >= ITEM_DOOR_1 && item->type <= ITEM_DOOR_8) {
            Door* door = (Door*)item;
            door->action(door->state == Door::STATE_CLOSE, false);
        }
    }
}
#endif


// Whether a square's floor is as high as y all over and stays (or is a wall): a slope's is its highest corner's, and one
// that is a way down (a trap door's) isn't there
static bool levelFloor(const Sector* sector, int32 y)
{
    return sector->floor == NO_FLOOR || ((sector->floor << 8) <= y && sector->roomBelow == NO_ROOM &&
           !(sector->floorIndex && FD_FLOOR_TYPE(level.floors[sector->floorIndex]) == FLOOR_TYPE_FLOOR));
}

struct TrapDoor : Object
{
    enum {
        STATE_CLOSE,
        STATE_OPEN
    };

    // headOffset: the sides of it that a floor as high hides while it's shut, a bit each: -x +x -z +z of its mesh
    TrapDoor(Room* room) : Object(room)
    {
        const AABBs &box = getBoundingBox(false);
        const int32 length = (box.maxZ - box.minZ + 512) >> 10;     // squares, from its own on
        const int32 turn = uint16(angle.y + 0x2000) >> 14;
        const int32 s = turn & 1 ? 2 - turn : 0, c = turn & 1 ? 0 : 1 - turn;
        headOffset = 0;
        for (int32 side = 0; side < 4; side++)
        {
            bool hidden = true;
            for (int32 i = 0; i < (side < 2 ? length : 1); i++)
            {
                const int32 dx = side < 2 ? side * 2048 - 1024 : 0;
                const int32 dz = side < 2 ? i << 10 : side == 2 ? -1024 : length << 10;
                const int32 x = pos.x + dx * c + dz * s, z = pos.z + dz * c - dx * s;
                hidden &= levelFloor(room->getRoom(x, pos.y - 16, z)->getSector(x, z), pos.y);
            }
            headOffset |= hidden << side;
        }
    }

    virtual void update()
    {
        if (isActive()) {
            if (state == STATE_CLOSE) {
                goalState = STATE_OPEN;
            }
        } else {
            if (state == STATE_OPEN) {
                goalState = STATE_CLOSE;
            }
        }

        animProcess();
    }
};


struct Gears : Object
{
    enum {
        STATE_STATIC,
        STATE_ROTATE
    };

    Gears(Room* room) : Object(room) {}

    virtual void update()
    {
        goalState = isActive() ? STATE_ROTATE : STATE_STATIC;
        animProcess();
    }
};


struct CinematicObject : Object
{
    CinematicObject(Room* room) : Object(room)
    {
        angle.y = 0;

        if (type == ITEM_CUT_1)
        {
            gCinematicCamera.view.pos = pos;
            gCinematicCamera.view.room = room;
        }

        activate();
    }

    virtual void update()
    {
        if (type == ITEM_CUT_1 || type == ITEM_CUT_2 || type == ITEM_CUT_3)
        {
            pos = playersExtra[0].camera.view.pos;
            angle.y = playersExtra[0].camera.targetAngle.y;
        }
        animProcess();
    }
};


// The save crystal (retail's 0602ba1c init, 0602ba34 control, 0602b940
// collision): it spins and bobs on its own animation from the level's start.
// Lara beside it, standing, guns away, Action: it goes, and "Save Game?" saves
// her position with it gone; a NO brings it back.
struct Crystal : Object
{
    Crystal(Room* room) : Object(room)
    {
        activate();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE)
            return;

        collideDefault(lara, cinfo);

        if (!(lara->input & IN_ACTION) || (lara->extraL->weaponState != WEAPON_STATE_FREE) ||
            (lara->flags & ITEM_FLAG_GRAVITY) || (lara->state != Lara::STATE_STOP) || !osBackupOn())
            return;

        angle.x = angle.z = 0;
        angle.y = lara->angle.y;
        if (!checkLimit(lara, LIMIT_PICKUP))
            return;

        flags = (flags & ~ITEM_FLAG_STATUS) | ITEM_FLAG_STATUS_INVISIBLE;
        inventory.openSave(lara, this, false);
    }
};


struct Switch : Object
{
    enum {
        STATE_UP,
        STATE_DOWN
    };

    Switch(Room* room) : Object(room) {}

    virtual void update()
    {
        flags |= ITEM_FLAG_MASK;
        if (!isActive())
        {
            goalState = STATE_DOWN;
            timer = 0;
        }
        Object::update();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (lara->extraL->weaponState != WEAPON_STATE_FREE)
            return;

        if (!(lara->input & IN_ACTION))
            return;

        if (lara->state != Lara::STATE_STOP)
            return;

        if (flags & ITEM_FLAG_STATUS)
            return;

        if (!checkLimit(lara, LIMIT_SWITCH))
            return;

        lara->angle.y = angle.y;

        ASSERT(state == STATE_DOWN || state == STATE_UP);

        bool isDown = (state == STATE_DOWN);

        // as retail's SwitchCollision (0602b0d0): Lara animated till she's in the
        // pull (its first frame, no step on), the switch a step at once
        goalState = isDown ? STATE_UP : STATE_DOWN;
        lara->animSkip(isDown ? Lara::STATE_SWITCH_DOWN : Lara::STATE_SWITCH_UP, Lara::STATE_STOP);
        activate();
        flags &= ~ITEM_FLAG_STATUS;
        flags |= ITEM_FLAG_STATUS_ACTIVE;
        lara->extraL->weaponState = WEAPON_STATE_BUSY;
        animProcess();
    }

    bool use(int32 t)
    {
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            flags &= ~ITEM_FLAG_STATUS;

            if (t > 0 && state == Switch::STATE_UP)
            {
                if (t != 1) {
                    t *= 30;
                }
                timer = t;
                flags |= ITEM_FLAG_STATUS_ACTIVE;
            } else {
                deactivate();
            }
            return true;
        }

        return false;
    }
};


struct SwitchWater : Switch
{
    SwitchWater(Room* room) : Switch(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!(lara->input & IN_ACTION))
            return;

        if (lara->state != Lara::STATE_UW_TREAD)
            return;

        // not while it moves (retail's SwitchCollision2, 0602b1fc)
        if (flags & ITEM_FLAG_STATUS)
            return;

        if (!checkLimit(lara, LIMIT_SWITCH_UW))
            return;

        if (!lara->moveTo(_vec3i(0, 0, 108), this, true))
            return;

        lara->vSpeed = 0; // underwater speed
        goalState = (state == STATE_UP) ? STATE_DOWN : STATE_UP;

        // as retail's SwitchCollision2 (0602b1fc): no step past the pull's first
        // frame; the lever a step at once
        lara->animSkip(Lara::STATE_SWITCH_DOWN, Lara::STATE_UW_TREAD);
        activate();
        flags &= ~ITEM_FLAG_STATUS;
        flags |= ITEM_FLAG_STATUS_ACTIVE;
        lara->extraL->weaponState = WEAPON_STATE_BUSY;
        animProcess();
    }
};


struct Key : Object
{
    Key(Room* room) : Object(room) {}

    bool use(ItemObj* lara)
    {
        if (((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_ACTIVE) && (lara->extraL->weaponState == WEAPON_STATE_FREE)) // TODO check weapons
        {
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_INACTIVE;
            return true;
        }
        return false;
    }
};


struct Pickup : Object
{
    Pickup(Room* room) : Object(room)
    {
        frameIndex = 0;
    }

    // Retail gives pickups no control routine (but the scion in Atlantis'
    // holder), so AddActiveItem (0601ab6c) leaves them off the active list,
    // not active: shown, and there to pick up.
    virtual void activate()
    {
        if (type == ITEM_SCION_PICKUP_HOLDER) {
            Object::activate();
        } else {
            flags &= ~ITEM_FLAG_STATUS;
        }
    }

    bool use()
    {
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INVISIBLE)
        {
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_INACTIVE;
            return true;
        }
        return false;
    }

    // One taken whose trigger has run is no longer invisible (use()): off its
    // room's list again, or it is back there to take (retail's load, 0602c5ac,
    // for every pickup but the scions).
    virtual uint8* load(uint8* data)
    {
        data = ItemObj::load(data);
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE) {
            room->remove(this);
        }
        return data;
    }

    // The scions take Lara's special animation, under the level's cinematic
    // camera at her place: Qualopec's and the Sanctuary's at her yaw, taken at
    // its frame 44 (retail's PickUpScionCollision, 0602ac10); the one in
    // Atlantis' holder at her yaw less 90 degrees, and it stays where it is
    // (PickUpScion4Collision, 0602ad7c). Each turns to Lara first.
    void collideScion(Lara* lara)
    {
        bool holder = (type == ITEM_SCION_PICKUP_HOLDER);

        angle.x = 0;
        angle.z = 0;
        angle.y = lara->angle.y;

        if (!checkLimit(lara, holder ? LIMIT_SCION_HOLDER : LIMIT_SCION))
            return;

        if (lara->state == Lara::STATE_PICKUP)
        {
            if (holder || lara->frameIndex != level.anims[lara->animIndex].frameBegin + 44)
                return;

            pickupShow(type);
            inventory.add((ItemType)type);
            gSaveGame.pickups++;
            room->remove(this);
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_INVISIBLE;
        }
        else if (lara->state == Lara::STATE_STOP)
        {
            if (lara->extraL->weaponState != WEAPON_STATE_FREE)
                return;

            if (!(lara->input & IN_ACTION) || (lara->flags & ITEM_FLAG_GRAVITY))
                return;

            if (holder) {
                lara->moveTo(_vec3i(0, 280, -407), this, false);
            } else {
                lara->moveTo(_vec3i(0, 640, -310), this, false);
            }

            lara->animSet(level.models[ITEM_LARA_SPEC].animIndex, false);
            lara->state = lara->goalState = Lara::STATE_PICKUP;
            lara->extraL->weaponState = WEAPON_STATE_BUSY;
            lara->extraL->camera.doCutscene(lara->pos, lara->angle.y - (holder ? ANGLE_90 : 0));
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (type == ITEM_SCION_PICKUP_QUALOPEC || type == ITEM_SCION_PICKUP_HOLDER)
        {
            collideScion(lara);
            return;
        }

        angle.y = lara->angle.y;
        angle.z = 0;

        if (lara->waterState == WATER_STATE_ABOVE)
        {
            angle.x = 0;

            if (!checkLimit(lara, LIMIT_PICKUP))
                return;

            if (lara->state == Lara::STATE_PICKUP)
            {
                if (!lara->animIsEnd(23))
                    return;

                pickupShow(type);
                inventory.add((ItemType)type);
                gSaveGame.pickups++;
                room->remove(this);
                flags &= ~ITEM_FLAG_STATUS;
                flags |= ITEM_FLAG_STATUS_INVISIBLE;
            }
            else if (lara->state == Lara::STATE_STOP)
            {
                if (lara->extraL->weaponState != WEAPON_STATE_FREE)
                    return;

                if (!(lara->input & IN_ACTION))
                    return;

                if (!lara->moveTo(_vec3i(0, 0, -100), this, false))
                    return;

                lara->animSkip(Lara::STATE_PICKUP, Lara::STATE_STOP);
                lara->extraL->weaponState = WEAPON_STATE_BUSY;
            }
        }

        if (lara->waterState == WATER_STATE_UNDER)
        {
            angle.x = ANGLE(-25);

            if (!checkLimit(lara, LIMIT_PICKUP_UW))
                return;

            if (lara->state == Lara::STATE_PICKUP)
            {
                if (!lara->animIsEnd(14))
                    return;

                pickupShow(type);
                inventory.add((ItemType)type);
                gSaveGame.pickups++;
                room->remove(this);
                flags &= ~ITEM_FLAG_STATUS;
                flags |= ITEM_FLAG_STATUS_INVISIBLE;
            }
            else if (lara->state == Lara::STATE_UW_TREAD)
            {
                // TODO TR2+
                //if (lara->weaponState != WEAPON_STATE_FREE)
                //    return;

                if (!(lara->input & IN_ACTION))
                    return;

                if (!lara->moveTo(_vec3i(0, -200, -350), this, true))
                    return;

                lara->animSkip(Lara::STATE_PICKUP, Lara::STATE_UW_TREAD);

                // TODO TR2+
                //lara->weaponState = WEAPON_STATE_BUSY; // TODO check CMD_EMPTY event
            }
        }
    }
};


bool useSwitch(ItemObj* item, int32 timer)
{
    return ((Switch*)item)->use(timer);
}

bool useKey(ItemObj* item, ItemObj* lara)
{
    return ((Key*)item)->use(lara);
}

bool usePickup(ItemObj* item)
{
    return ((Pickup*)item)->use();
}

struct Hole : Object // parent class for KeyHole and PuzzleHole
{
    Hole(Room* room) : Object(room) {}

    // No control routine in retail either: off the active list, not active.
    virtual void activate()
    {
        flags &= ~ITEM_FLAG_STATUS;
    }

    // "No" once for each place Lara stands in (retail keeps one place for all
    // the holes); a wrong item chosen always says it.
    static void sayNo(Lara* lara, bool always)
    {
        static vec3i saidAt;
        if (!always && lara->pos == saidAt)
            return;
        saidAt = lara->pos;
        soundPlay(SND_NO, &lara->pos);
    }

    // retail's KeyHoleCollision and PuzzleHoleCollision (0602b30c, 0602b53c):
    // standing (any animation), hands free, on the ground, in place; a used
    // hole or nothing to use says no
    void apply(int32 offset, Lara* lara, Lara::State stateUse)
    {
        if (lara->state != Lara::STATE_STOP)
            return;

        if (!(lara->input & IN_ACTION) && (inventory.useSlot == SLOT_MAX))
            return;

        if (lara->extraL->weaponState != WEAPON_STATE_FREE || (lara->flags & ITEM_FLAG_GRAVITY))
            return;

        if (!checkLimit(lara, LIMIT_HOLE))
            return;

        if (flags & ITEM_FLAG_STATUS)
        {
            sayNo(lara, false);
            return;
        }

        if (inventory.useSlot == SLOT_MAX)
        {
            if (inventory.numKeys > 0) {
                inventory.open(lara, INV_PAGE_USE, type);
            } else {
                sayNo(lara, false);
            }
            return;
        }

        if (inventory.applyItem(this))
        {
            lara->moveTo(_vec3i(0, 0, offset), this, false);
            lara->animSkip(stateUse, Lara::STATE_STOP);
            lara->extraL->weaponState = WEAPON_STATE_BUSY;
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_ACTIVE;
            return;
        }
        inventory.useSlot = SLOT_MAX;
        sayNo(lara, true);
    }
};


struct KeyHole : Hole
{
    KeyHole(Room* room) : Hole(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        apply(362, lara, Lara::STATE_USE_KEY);
    }
};


struct PuzzleHole : Hole
{
    PuzzleHole(Room* room) : Hole(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (lara->state == Lara::STATE_USE_PUZZLE)
        {
            if (!checkLimit(lara, LIMIT_HOLE))
                return;

            if (!lara->animIsEnd(28))
                return;

            switch (type) {
                case ITEM_PUZZLEHOLE_1 : type = ITEM_PUZZLEHOLE_DONE_1; break;
                case ITEM_PUZZLEHOLE_2 : type = ITEM_PUZZLEHOLE_DONE_2; break;
                case ITEM_PUZZLEHOLE_3 : type = ITEM_PUZZLEHOLE_DONE_3; break;
                case ITEM_PUZZLEHOLE_4 : type = ITEM_PUZZLEHOLE_DONE_4; break;
            }

            return;
        }

        apply(327, lara, Lara::STATE_USE_PUZZLE);
    }

    // a used one filled again
    virtual uint8* load(uint8* data)
    {
        data = ItemObj::load(data);
        if (flags & ITEM_FLAG_STATUS) {
            type = ItemType(type + (ITEM_PUZZLEHOLE_DONE_1 - ITEM_PUZZLEHOLE_1));
        }
        return data;
    }
};


// The scion's holder in Atlantis and the Great Pyramid (object 147): animated
// once triggered (AnimatingControl, 06026618) and solid (ObjectCollision,
// 0600ec4c).
struct ScionHolder : Object
{
    ScionHolder(Room* room) : Object(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }
};


// King Midas' hand turns lead bars to gold, and Lara too if she steps onto
// it (retail's MidasCollision, 0602ae90): the gold death under the level's
// cinematic camera at her place and yaw, the lead bar without one; another
// item chosen does nothing. Unseen itself (DrawDummyItem, 060130f0).
struct MidasHand : Object
{
    MidasHand(Room* room) : Object(room) {}

    virtual void draw() {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if ((lara->flags & ITEM_FLAG_GRAVITY) || lara->state != Lara::STATE_STOP)
            return;

        if (abs(lara->pos.x - pos.x) < 512 && abs(lara->pos.z - pos.z) < 512 && !LARA_SAFE)
        {
            lara->animSet(level.models[ITEM_LARA_SPEC].animIndex + 1, false);
            lara->state = lara->goalState = Lara::STATE_DEATH_MIDAS;
            lara->health = -1;
            lara->oxygen = -1;
            lara->extraL->weaponState = WEAPON_STATE_BUSY;
            lara->extraL->camera.doCutscene(lara->pos, lara->angle.y);
            return;
        }

        if (lara->extraL->weaponState != WEAPON_STATE_FREE)
            return;

        if (!(lara->input & IN_ACTION) && (inventory.useSlot == SLOT_MAX))
            return;

        angle.y = (uint16(lara->angle.y + ANGLE_45) >> ANGLE_SHIFT_90) << ANGLE_SHIFT_90;

        if (!checkLimit(lara, LIMIT_MIDAS))
            return;

        if (inventory.useSlot == SLOT_MAX)
        {
            if (inventory.numKeys > 0) {
                inventory.open(lara, INV_PAGE_USE, type);
                return;
            }
        }
        else
        {
            bool leadbar = (inventory.useSlot == SLOT_LEADBAR);
            inventory.useSlot = SLOT_MAX;

            if (leadbar)
            {
                inventory.remove(SLOT_LEADBAR, 1);
                inventory.add(ITEM_PUZZLE_1);

                lara->animSet(level.models[ITEM_LARA_SPEC].animIndex, false);
                lara->state = lara->goalState = Lara::STATE_USE_MIDAS;
                lara->extraL->weaponState = WEAPON_STATE_BUSY;
            }
        }
    }
};


struct TrapFloor : Object
{
    enum {
        STATE_STATIC,
        STATE_SHAKE,
        STATE_FALL,
        STATE_DOWN
    };

    // headOffset: a floor as high hides its sides all round until it falls
    TrapFloor(Room* room) : Object(room)
    {
        headOffset = 1;
        for (int32 side = 0; side < 4; side++)
        {
            const int32 x = pos.x + (side < 2 ? side * 2048 - 1024 : 0), z = pos.z + (side < 2 ? 0 : side * 2048 - 5120);
            headOffset &= levelFloor(room->getRoom(x, pos.y - 512 - 16, z)->getSector(x, z), pos.y - 512);
        }
    }

    virtual void update()
    {
        switch (state)
        {
            case STATE_STATIC:
                if (getLara(pos)->pos.y != pos.y - 512)
                {
                    flags &= ~ITEM_FLAG_STATUS;
                    deactivate();
                    return;
                }
                goalState = STATE_SHAKE;
                break;
            case STATE_SHAKE:
                goalState = STATE_FALL;
                break;
            case STATE_FALL:
                if (goalState != STATE_DOWN)
                {
                    flags |= ITEM_FLAG_GRAVITY;
                }
                break;
        }

        animProcess();

        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            deactivate();
            return;
        }

        if (state == STATE_FALL) {
            updateRoom();
        }

        if (state == STATE_FALL && pos.y >= roomFloor)
        {
            pos.y = roomFloor;
            vSpeed = 0;
            flags &= ~ITEM_FLAG_GRAVITY;
            goalState = STATE_DOWN;
        }
    }

#ifdef LOD_TRAP_FLOOR
    virtual void draw()
    {
        int32 oldAnimIndex = animIndex;
        if ((state == STATE_STATIC) && level.models[ITEM_TRAP_FLOOR_LOD].type) {
            type = ITEM_TRAP_FLOOR_LOD;
            animIndex = level.models[type].animIndex;
        }
        Object::draw();
        type = ITEM_TRAP_FLOOR;
        animIndex = oldAnimIndex;
    }
#endif
};


struct TrapSwingBlade : Object
{
    enum {
        STATE_STATIC,
        STATE_BEGIN,
        STATE_SWING,
        STATE_END
    };

    TrapSwingBlade(Room* room) : Object(room) {}

    // retail's TrapCollision (0600ed5c): working, a touch only marks it for
    // its next update; else solid
    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_ACTIVE) {
            updateHitMask(lara, cinfo);
        } else if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            collideDefault(lara, cinfo);
        }
    }

    // retail's BladeControl (0602fb88): swinging, a touch at Lara's last
    // collision takes 100 and splashes her blood about her (its numbers in
    // retail's order, divided toward zero); animating clears the touch
    virtual void update()
    {
        if (isActive()) {
            if (state == STATE_STATIC) {
                goalState = STATE_SWING;
            }
        } else {
            if (state == STATE_SWING) {
                goalState = STATE_STATIC;
            }
        }

        if (state == STATE_SWING && hitMask)
        {
            Lara* lara = getLara(pos);
            lara->hit(100, pos, 0);
            vec3i p = lara->pos;
            p.x += (rand_logic() - 0x4000) / 256;
            p.z += (rand_logic() - 0x4000) / 256;
            p.y -= rand_logic() / 44;
            int16 turn = int16((rand_logic() - 0x4000) / 8);
            lara->fxBlood(p, lara->angle.y + turn, lara->hSpeed);
        }
        hitMask = 0;

        animProcess();
    }
};


struct Dart : Object
{
    Dart(Room* room) : Object(room) {}

    // retail's ObjectCollision (0600ec4c): touched, Lara is pushed out of it,
    // and the touch costs her at the dart's next update
    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (updateHitMask(lara, cinfo) && cinfo->enemyPush) {
            collidePush(lara, cinfo, false);
        }
    }

    // retail's DartsControl (060304b4): a touch at Lara's last collision takes
    // 50; animating clears the touch (AnimateItem, 0600f894)
    virtual void update()
    {
        if (hitMask)
        {
            Lara* lara = getLara(pos);
            lara->hit(50, pos, 0);
            lara->fxBlood(pos, lara->angle.y, lara->hSpeed);
        }
        hitMask = 0;

        animProcess();
        updateRoom();

        if (pos.y < roomFloor)
            return;

        remove();

        // a ricochet of 6 ticks, its frame from the logic's numbers (retail's
        // DartsControl, 060304b4)
        if (ItemObj* ricochet = ItemObj::add(ITEM_RICOCHET, room, pos, 0))
        {
            ricochet->timer = 6;
            ricochet->frameIndex = (rand_logic() * 3) >> 15;
        }
    }
};


struct TrapDartEmitter : Object
{
    enum {
        STATE_IDLE,
        STATE_FIRE
    };

    TrapDartEmitter(Room* room) : Object(room) {}

    virtual void update()
    {
        goalState = isActive() ? STATE_FIRE : STATE_IDLE;

        if (state == STATE_IDLE && state == goalState)
        {
            deactivate();
            return;
        }

        if (state == STATE_FIRE && frameIndex == level.anims[animIndex].frameBegin)
        {
            vec3i p = getBlockOffset(angle.y, 412);
            p.y = -512;
            p += pos;

            ItemObj* dart = ItemObj::add(ITEM_DART, room, p, angle.y);

            if (dart)
            {
                soundPlay(SND_DART, &pos);

                dart->intensity = 0;
                dart->flags &= ~ITEM_FLAG_STATUS;
                dart->flags |= ITEM_FLAG_STATUS_ACTIVE;
                dart->activate();

                fxSmoke(p);
            }
        }

        animProcess();
    }
};


// Raises (negative offset) or lowers the floor under the item, as retail's
// AlterFloorHeight (060249a0). The ceiling it can meet is read a block above the
// new floor, so one open to the room above doesn't close: Lara can stand there.
void alterFloor(ItemObj* item, int32 offset)
{
    Room* room = item->room->getRoom(item->pos.x, item->pos.y, item->pos.z);
    if (!room->modify())
        return;

    Sector* sector = (Sector*)room->getSector(item->pos.x, item->pos.z);
    room->getRoom(item->pos.x, item->pos.y + offset - 1024, item->pos.z);
    const Sector* top = gRoomSector;

    if (sector->floor == NO_FLOOR) {
        sector->floor = top->ceiling + (offset >> 8);
    } else {
        sector->floor += (offset >> 8);
        if (sector->floor == top->ceiling) {
            sector->floor = NO_FLOOR;
        }
    }

    blockBox(sector->boxIndex, offset < 0);
}


struct Block : Object
{
    enum {
        STATE_NONE,
        STATE_READY,
        STATE_PUSH,
        STATE_PULL
    };

    Block(Room* room) : Object(room)
    {
        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            alterFloor(this, -1024);
        }
    }

    bool checkBlocking()
    {
        const Sector* sector = room->getSector(pos.x, pos.z);

        return (sector->floor == NO_FLOOR) || ((sector->floor << 8) + 1024 == pos.y);
    }

    bool checkObstacles(int32 x, int32 z, int32 height)
    {
        Room* nextRoom = room->getRoom(x, pos.y, z);
        const Sector* sector = gRoomSector;

        int32 floor = pos.y;
        int32 ceiling = pos.y - height;

        if ((sector->floor << 8) != floor)
            return false;

        nextRoom = nextRoom->getRoom(x, ceiling, z);
        sector = gRoomSector;

        if ((sector->ceiling << 8) > ceiling)
            return false;

        return true;
    }

    // a static mesh within radius and height of x, z at the block's height
    // (retail's CollideStaticObjects, 0600e318, as TestBlockPush and
    // TestBlockPull 06024498 06024600 ask it)
    bool hitsStatic(int32 x, int32 z, int32 radius, int32 height, int32 quadrant)
    {
        CollisionInfo ci;
        ci.radius = radius;
        ci.quadrant = quadrant;
        ci.type = CT_NONE;
        ci.pos = _vec3i(x, pos.y, z);
        return room->getRoom(x, pos.y, z)->collideStatic(ci, ci.pos, height);
    }

    bool checkPush(int32 quadrant)
    {
        if (!checkBlocking())
            return false;

        vec3i offset = getBlockOffset(angle.y, -1024);

        return checkObstacles(pos.x + offset.x, pos.z + offset.z, 1024) &&
               !hitsStatic(pos.x + offset.x, pos.z + offset.z, 500, 1000, quadrant);
    }

    bool checkPull(ItemObj* lara, int32 quadrant)
    {
        if (!checkBlocking())
            return false;

        vec3i offset = getBlockOffset(angle.y, 1024);

        if (!checkObstacles(pos.x + offset.x, pos.z + offset.z, 1024) ||
            hitsStatic(pos.x + offset.x, pos.z + offset.z, 500, 1000, quadrant))
            return false;

        return checkObstacles(lara->pos.x + offset.x, lara->pos.z + offset.z, LARA_HEIGHT) &&
               !hitsStatic(lara->pos.x + offset.x, lara->pos.z + offset.z, 100, LARA_HEIGHT, (quadrant + 2) & 3);
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!(lara->input & IN_ACTION))
            return;

        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_ACTIVE)
            return;

        if (lara->pos.y != pos.y)
            return;

        uint16 quadrant = uint16(lara->angle.y + ANGLE_45) >> ANGLE_SHIFT_90;

        if ((lara->animIndex == Lara::ANIM_BLOCK_READY) && (lara->input & (IN_UP | IN_DOWN)))
        {
            if (!lara->animIsEnd(0))
                return;

            if (!checkLimit(lara, LIMIT_BLOCK))
                return;

            if (lara->input & IN_UP)
            {
                if (!checkPush(quadrant))
                    return;

                lara->goalState = Lara::STATE_BLOCK_PUSH;
                goalState = STATE_PUSH;
            }
            else
            {
                if (!checkPull(lara, quadrant))
                    return;

                lara->goalState = Lara::STATE_BLOCK_PULL;
                goalState = STATE_PULL;
            }

            alterFloor(this, 1024);

            activate();
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_ACTIVE;

            animProcess();
            lara->animProcess();
        }

        if (lara->state == Lara::STATE_STOP)
        {
            if (lara->extraL->weaponState != WEAPON_STATE_FREE)
                return;

            if (lara->input & (IN_UP | IN_DOWN))
                return;

            angle.y = quadrant * ANGLE_90;

            if (!checkLimit(lara, LIMIT_BLOCK))
                return;

            lara->goalState = Lara::STATE_BLOCK_READY;
            lara->angle.y = angle.y;
            lara->alignWall(LARA_RADIUS);
            lara->animProcess();
            if (lara->state == Lara::STATE_BLOCK_READY) {
                lara->setWeaponState(WEAPON_STATE_BUSY);
            }
        }
    }

    virtual void update()
    {
        if (flags & ITEM_FLAG_ONCE)
        {
            alterFloor(this, 1024);
            remove();
            return;
        }

        animProcess();

        updateRoom(); // it'll get roomFloor and gLastFloorData

        // retail's MovableBlockControl (0602409c): above the floor it falls,
        // and lands with a stomp and a thud
        if (pos.y < roomFloor)
        {
            flags |= ITEM_FLAG_GRAVITY;
        }
        else if (flags & ITEM_FLAG_GRAVITY)
        {
            flags &= ~(ITEM_FLAG_GRAVITY | ITEM_FLAG_STATUS);
            flags |= ITEM_FLAG_STATUS_INACTIVE;
            pos.y = roomFloor;
            floorShake(this);
            soundPlay(SND_BOULDER, &pos);
        }

        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            deactivate();
            flags &= ~ITEM_FLAG_STATUS;

            alterFloor(this, -1024);

            checkTrigger(gLastFloorData, NULL);
        }
    }

    virtual uint8* load(uint8* data)
    {
        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            alterFloor(this, 1024);
        }

        data = ItemObj::load(data);

        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            alterFloor(this, -1024);
        }

        return data;
    }
};

// TR1's traps and set pieces the core lacked, after the original game's logic
// (as TR1X/TRX and OpenLara reproduce it). They keep their state in the item's
// spare fields: subclasses can't add members.

enum TrapState {
    TRAP_SET,
    TRAP_ACTIVATE,
    TRAP_WORKING
};

// Moving traps sense Lara through their spheres while working, and are solid
// otherwise (TR1's TrapCollision).
void collideTrap(Object* item, Lara* lara, CollisionInfo* cinfo)
{
    uint32 status = item->flags & ITEM_FLAG_STATUS;
    if (status == ITEM_FLAG_STATUS_ACTIVE) {
        item->updateHitMask(lara, cinfo);
    } else if (status != ITEM_FLAG_STATUS_INVISIBLE) {
        item->collideDefault(lara, cinfo);
    }
}

void bleed(Lara* lara, int32 count, int32 speed)
{
    for (int32 i = 0; i < count; i++)
    {
        vec3i offset = _vec3i((rand_logic() - 0x4000) >> 8, -(rand_logic() >> 6), (rand_logic() - 0x4000) >> 8);
        lara->fxBlood(lara->pos + offset, lara->angle.y + ((rand_logic() - 0x4000) >> 3), speed);
    }
}

// Dead in the trap's own animation: her health as the trap leaves it (the
// spikes' last hit; the boulder and the hammer set -1)
void killLara(Lara* lara, int32 anim, int32 state)
{
    lara->animSet(anim, true);
    lara->state = lara->goalState = state;
    lara->flags &= ~ITEM_FLAG_GRAVITY;
}


struct TrapSpikes : Object
{
    TrapSpikes(Room* room) : Object(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (lara->health <= 0)
            return;

        if (!updateHitMask(lara, cinfo))
            return;

        int32 count = rand_logic() / 24576;

        if (lara->flags & ITEM_FLAG_GRAVITY)
        {
            if (lara->vSpeed > 0) { // landing on them is fatal
                lara->health = 1;
                count = 20;
            }
        }
        else if (lara->hSpeed < 30)
        {
            return;
        }

        lara->hit(15, pos, 0);
        bleed(lara, count, 20);

        if (lara->health <= 0)
        {
            killLara(lara, Lara::ANIM_DEATH_SPIKES, Lara::STATE_DEATH);
            lara->pos.y = pos.y;
        }
    }
};


// Jaws that snap while triggered (TR1's teeth trap).
struct TrapSlam : Object
{
    enum {
        STATE_NICE,
        STATE_NASTY
    };

    TrapSlam(Room* room) : Object(room) {}

    virtual void update()
    {
        if (isActive())
        {
            goalState = STATE_NASTY;

            if (hitMask && state == STATE_NASTY)
            {
                Lara* lara = getLara(pos);
                lara->hit(400, pos, 0);

                // six bites, each jaw's at three heights (retail's 0602fe90,
                // its table at 0x06062e40)
                for (int32 i = 0; i < 6; i++) {
                    fxBlood(pos + getJoint(i & 1, _vec3i((i & 1) ? 71 : -23, (i >> 1) == 1 ? 10 : (i >> 1) == 2 ? -10 : 0, -1718)), angle.y, hSpeed);
                }
            }
        }
        else
        {
            goalState = STATE_NICE;
        }

        animProcess();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideTrap(this, lara, cinfo);
    }
};


// Damocles' swords spin overhead and drop on Lara as she passes under.
// turnSpeed is the spin, headOffset and aggression the drift as it falls.
struct TrapSword : Object
{
    TrapSword(Room* room) : Object(room)
    {
        // (retail's DamoclesSwordInitialise, 0603001c: the spin rounded toward zero)
        angle.y = rand_logic();
        turnSpeed = (rand_logic() - 0x4000) / 16;
        vSpeed = 50;
        updateRoom();
    }

    virtual void update()
    {
        // falling onto the floor it had at the level's start, its room kept
        // (retail's DamoclesSwordControl, 0603007c)
        if (flags & ITEM_FLAG_GRAVITY)
        {
            angle.y += turnSpeed;
            vSpeed += (vSpeed < 128) ? GRAVITY : 1;
            pos.y += vSpeed;
            pos.x += int16(headOffset);
            pos.z += int16(aggression);

            if (pos.y > roomFloor)
            {
                soundPlay(SND_SWORD, &pos);
                pos.y = roomFloor + 10;
                flags &= ~(ITEM_FLAG_GRAVITY | ITEM_FLAG_STATUS);
                flags |= ITEM_FLAG_STATUS_INACTIVE;
                deactivate();
            }
        }
        else if (pos.y != roomFloor)
        {
            angle.y += turnSpeed;

            Lara* lara = getLara(pos);
            vec3i d = lara->pos - pos;

            if (abs(d.x) <= 1536 && abs(d.z) <= 1536 && d.y > 0 && d.y < 3072)
            {
                headOffset = d.x / 32;
                aggression = d.z / 32;
                flags |= ITEM_FLAG_GRAVITY;
            }
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!collideBounds(lara, cinfo))
            return;

        if (cinfo->enemyPush) {
            collidePush(lara, cinfo, false);
        }

        if (flags & ITEM_FLAG_GRAVITY)
        {
            lara->hit(100, pos, 0);
            bleed(lara, 1, lara->hSpeed);
        }
    }
};


struct TrapCeiling : Object
{
    TrapCeiling(Room* room) : Object(room) {}

    virtual void update()
    {
        if (state == TRAP_SET)
        {
            goalState = TRAP_ACTIVATE;
            flags |= ITEM_FLAG_GRAVITY;
        }
        else if (state == TRAP_ACTIVATE && hitMask)
        {
            getLara(pos)->hit(300, pos, 0);
        }

        animProcess();

        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            deactivate();
            return;
        }

        updateRoom();

        if (state == TRAP_ACTIVATE && pos.y >= roomFloor)
        {
            pos.y = roomFloor;
            vSpeed = 0;
            flags &= ~ITEM_FLAG_GRAVITY;
            goalState = TRAP_WORKING;
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideTrap(this, lara, cinfo);
    }
};


// A boulder: drops to the floor, rolls until something stops it, and crushes
// Lara on the way (TR1's RollingBallControl).
struct TrapBoulder : Object
{
    TrapBoulder(Room* room) : Object(room)
    {
        updateRoom();
    }

    // Stopped, the boulder stays on the active list; when its trigger lets
    // go (an antipad) it's back where it started, set to roll again
    // (retail's RollingBallControl, 0602f33c).
    void reset()
    {
        const ItemObjInfo* info = level.itemsInfo + ((ItemObj*)this - items);
        Room* home = rooms + info->roomIndex;
        pos.x = info->pos.x + (home->info->x << 8);
        pos.y = info->pos.y;
        pos.z = info->pos.z + (home->info->z << 8);
        if (room != home)
        {
            room->remove(this);
            home->add(this);
        }
        animSet(level.models[type].animIndex, true);
        goalState = nextState = state;
        flags &= ~ITEM_FLAG_STATUS;
        deactivate();
        updateRoom();
    }

    virtual void update()
    {
        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            if (!isActive()) {
                reset();
            }
            return;
        }

        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_ACTIVE)
            return;

        if (pos.y < roomFloor)
        {
            if (!(flags & ITEM_FLAG_GRAVITY))
            {
                flags |= ITEM_FLAG_GRAVITY;
                vSpeed = -10;
            }
        }
        else if (state == TRAP_SET)
        {
            goalState = TRAP_ACTIVATE;
        }

        vec3i oldPos = pos;

        animProcess();
        updateRoom();
        checkTrigger(gLastFloorData, NULL);

        if (pos.y >= roomFloor - 256)
        {
            flags &= ~ITEM_FLAG_GRAVITY;
            vSpeed = 0;
            pos.y = roomFloor;
        }

        // stopped by a wall or a step up half a sector ahead
        int32 s, c;
        sincos(angle.y, s, c);
        int32 x = pos.x + (512 * s >> FIXED_SHIFT);
        int32 z = pos.z + (512 * c >> FIXED_SHIFT);

        Room* nextRoom = room->getRoom(x, pos.y, z);
        if (nextRoom->getSector(x, z)->getFloor(x, pos.y, z) < pos.y)
        {
            pos.x = oldPos.x;
            pos.y = roomFloor;
            pos.z = oldPos.z;
            hSpeed = 0;
            vSpeed = 0;
            hitMask = 0;
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_INACTIVE;
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_ACTIVE)
        {
            if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
                collideDefault(lara, cinfo);
            }
            return;
        }

        if (!updateHitMask(lara, cinfo))
            return;

        if (lara->flags & ITEM_FLAG_GRAVITY)
        {
            if (cinfo->enemyPush) {
                collidePush(lara, cinfo, true);
            }
            lara->hit(100, pos, 0);
            bleed(lara, 1, hSpeed);
        }
        else if (lara->health > 0 && !LARA_SAFE)
        {
            if (lara->room != room)
            {
                lara->room->remove(lara);
                room->add(lara);
            }

            lara->angle = _vec3s(0, angle.y, 0);
            lara->health = -1;      // retail's RollingBallCollision (0602f590)
            killLara(lara, Lara::ANIM_DEATH_BOULDER, Lara::STATE_SPECIAL);
            bleed(lara, 15, hSpeed * 2);
        }
    }
};


struct MovingObject : Object // TR1's moving bar
{
    MovingObject(Room* room) : Object(room) {}

    virtual void update()
    {
        goalState = isActive() ? 1 : 0;
        animProcess();
        updateRoom();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }
};


// A rolling block: two sectors tall where it rests, it rolls a sector along
// when triggered (retail's RollingBlockControl, 060248c0: no trigger test
// where it stops, and nothing to collide with but the floor it raises).
struct MovingBlock : Object
{
    enum {
        STATE_BEGIN,
        STATE_END,
        STATE_MOVE
    };

    MovingBlock(Room* room) : Object(room)
    {
        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            alterFloor(this, -2048);
        }
    }

    virtual void update()
    {
        if (isActive())
        {
            if (state == STATE_BEGIN)
            {
                alterFloor(this, 2048);
                goalState = STATE_END;
            }
        }
        else if (state == STATE_END)
        {
            alterFloor(this, 2048);
            goalState = STATE_BEGIN;
        }

        animProcess();
        updateRoom();

        if ((flags & ITEM_FLAG_STATUS) == ITEM_FLAG_STATUS_INACTIVE)
        {
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_ACTIVE;
            alterFloor(this, -2048);
            pos.x = (pos.x & ~1023) + 512;
            pos.z = (pos.z & ~1023) + 512;
        }
    }

    // its floor moved from where the level has it to where it was saved, but
    // for one saved on the move: it raises none until it stops
    virtual uint8* load(uint8* data)
    {
        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE) {
            alterFloor(this, 2048);
        }

        data = ItemObj::load(data);

        if ((flags & ITEM_FLAG_STATUS) != ITEM_FLAG_STATUS_INVISIBLE && state != STATE_MOVE) {
            alterFloor(this, -2048);
        }

        return data;
    }
};


struct Drawbridge : Object
{
    enum {
        STATE_UP,
        STATE_DOWN
    };

    Drawbridge(Room* room) : Object(room) {}

    virtual void update()
    {
        goalState = isActive() ? STATE_DOWN : STATE_UP;
        animProcess();
        updateRoom();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (state == STATE_UP) {
            collideDefault(lara, cinfo);
        }
    }
};


// Lava pushing along a corridor (Atlantis, the Pyramid): fatal to touch.
// headOffset marks it stopped.
struct TrapLava : Object
{
    TrapLava(Room* room) : Object(room) {}

    virtual void update()
    {
        if (!isActive())
            return;

        updateRoom();

        if (!headOffset)
        {
            vec3i ahead = pos;
            int32 s, c;
            sincos(angle.y, s, c);
            pos.x += 25 * s >> FIXED_SHIFT;
            pos.z += 25 * c >> FIXED_SHIFT;
            ahead.x += 2048 * s >> FIXED_SHIFT;
            ahead.z += 2048 * c >> FIXED_SHIFT;

            Room* nextRoom = room->getRoom(ahead.x, ahead.y, ahead.z);
            if (nextRoom->getSector(ahead.x, ahead.z)->getFloor(ahead.x, ahead.y, ahead.z) != pos.y) {
                headOffset = 1;
            }
        }

        // touching her, it burns her and the camera swings round behind
        // it, three sectors back (retail's LavaWedgeControl, 06030bc8)
        if (hitMask)
        {
            Lara* lara = getLara(pos);
            if (lara->health > 0) {
                lavaBurn(lara);
            }
            Camera &camera = lara->extraL->camera;
            camera.lookAtItem = this;
            camera.flags = CAM_CHASE_OBJECT;
            camera.mode = CAMERA_MODE_FIXED;
            camera.targetAngle.y = ANGLE_180;
            camera.targetDist = 3072;
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }
};


// An item an initialiser adds as the level loads counts as one of the level's,
// as retail's InitialiseThorsHandle, InitialisePod and InitialiseStatue count
// it: saved and loaded with them. It takes the slot after them.
void levelItemAdded(ItemObj* item)
{
    ASSERT(item == items + gLevelItemsCount);
    gLevelItemsCount++;
}


// Thor's hammer: teases, then swings down in front of it, crushing Lara
// there, and stays as a block two sectors high. The head is a second item,
// animated with the handle; headOffset holds its index.
struct HammerBlock : Object
{
    HammerBlock(Room* room) : Object(room) {}

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!collideBounds(lara, cinfo))
            return;

        if (cinfo->enemyPush && state != 2) {
            collidePush(lara, cinfo, false);
        }
    }
};

struct HammerHandle : Object
{
    enum {
        STATE_SET,
        STATE_TEASE,
        STATE_ACTIVE,
        STATE_DONE
    };

    HammerHandle(Room* room) : Object(room)
    {
        ItemObj* head = ItemObj::add(ITEM_HAMMER_BLOCK, room, pos, angle.y);
        headOffset = head ? uint16(head - items) + 1 : 0;
        if (head) {
            head->intensity = intensity;    // the handle's shade, as retail's InitialiseThorsHandle (06022bb0)
            levelItemAdded(head);
        }
    }

    ItemObj* getHead() const
    {
        return headOffset ? items + headOffset - 1 : NULL;
    }

    vec3i headPos() const
    {
        int32 s, c;
        sincos(angle.y, s, c);
        return _vec3i(pos.x + (3072 * s >> FIXED_SHIFT), pos.y, pos.z + (3072 * c >> FIXED_SHIFT));
    }

    virtual void update()
    {
        switch (state)
        {
            case STATE_SET:
                if (isActive()) {
                    goalState = STATE_TEASE;
                } else {
                    deactivate();
                    flags &= ~ITEM_FLAG_STATUS;
                }
                break;

            case STATE_TEASE:
                goalState = isActive() ? STATE_ACTIVE : STATE_SET;
                break;

            case STATE_ACTIVE:
            {
                Lara* lara = getLara(pos);
                vec3i h = headPos();
                // under the head, at any height (retail's ThorsHandleControl, 06022c3c)
                if (frameIndex - level.anims[animIndex].frameBegin > 30 && lara->health >= 0 && !LARA_SAFE &&
                    abs(lara->pos.x - h.x) < 520 && abs(lara->pos.z - h.z) < 520)
                {
                    lara->pos.y = pos.y;
                    lara->health = -1;
                    killLara(lara, Lara::ANIM_DEATH_BOULDER, Lara::STATE_SPECIAL);
                }
                break;
            }

            case STATE_DONE:
            {
                // retail's ThorsHammerControl (06022c3c): the heavy trigger
                // under the handle, then the head's square raised two blocks
                // while Lara lives (retail's kill leaves her -1 hit points,
                // our killLara 0)
                room->getRoom(pos.x, pos.y, pos.z);
                gRoomSector->getFloor(pos.x, pos.y, pos.z);
                checkTrigger(gLastFloorData, NULL);

                if (getLara(pos)->health > 0)
                {
                    vec3i handle = pos;
                    pos = headPos();
                    alterFloor(this, -2048);
                    pos = handle;
                }

                flags &= ~ITEM_FLAG_STATUS;
                flags |= ITEM_FLAG_STATUS_INACTIVE;
                deactivate();
                break;
            }
        }

        animProcess();
        updateRoom();

        ItemObj* head = getHead();
        if (head)
        {
            const Model &handleModel = level.models[ITEM_HAMMER_HANDLE];
            const Model &headModel = level.models[ITEM_HAMMER_BLOCK];
            int32 frame = frameIndex - level.anims[animIndex].frameBegin;
            head->animSet(headModel.animIndex + (animIndex - handleModel.animIndex), false, frame);
            head->state = state;
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        if (!collideBounds(lara, cinfo))
            return;

        if (cinfo->enemyPush) {
            collidePush(lara, cinfo, false);
        }
    }
};


// Thor's lightning: while triggered, strikes on and off, through Lara if she
// is near, and lights the room (its flip map) while it does (TR1's
// LightningControl, without the bolt itself). headOffset counts down the
// strike, aggression is 1 while striking.
// The lightning (retail's 0602281c control, 06022888 collision, 06022358
// draw): headOffset counts down, aggression is the bolt on, turnSpeed that it
// struck Lara. A many-mesh emitter shows only its first mesh and strikes
// within 2560, a one-mesh one within 1024. The bolt itself isn't drawn yet.
// The bolt of a lightning emitter (retail's LIGHTNING, its control
// 06022888 and DrawLightning 06022358): where it strikes, its two branches'
// steps it starts from and their ends, and the jags its steps wander by,
// in the view's units. A level has one emitter at most.
struct LightningBolt
{
    enum { STEPS = 8, SHOOTS = 2 };

    vec3i target;
    vec3i end[SHOOTS];
    int16 wibble[STEPS][3];
    int16 shoot[SHOOTS][3];     // retail's: one jag for all of a branch's steps
    uint8 start[SHOOTS];
};

EWRAM_DATA LightningBolt gBolt;

// a place in the world in the view's units, from the camera
static vec3i viewOf(const vec3i &p)
{
    const int32 dx = p.x - gCameraViewPos.x, dy = p.y - gCameraViewPos.y, dz = p.z - gCameraViewPos.z;
    const int16* m = gViewRotation;
    return _vec3i((m[0] * dx + m[1] * dy + m[2] * dz) >> FIXED_SHIFT,
                  (m[3] * dx + m[4] * dy + m[5] * dz) >> FIXED_SHIFT,
                  (m[6] * dx + m[7] * dy + m[8] * dz) >> FIXED_SHIFT);
}

// the jag a step wanders by in a frame: up to 32 each way (LIGHTNING_RND)
static void wander(int16* w)
{
    for (int32 k = 0; k < 3; k++) {
        w[k] += int16((rand_view() - 0x4000) >> 9);
    }
}

struct Lightning : Object
{
    Lightning(Room* room) : Object(room)
    {
        headOffset = 1;
        turnSpeed = 0;
        if (level.models[type].count > 1) {
            visibleMask = 1;
        }
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        // struck, she flinches every tick of the bolt
        if (!turnSpeed)
            return;
        int32 quadrant = 1 + (rand_logic() * 4) / (ANGLE_180 - 1);    // one random number
        lara->extraL->hitQuadrant = X_MIN(quadrant, 3);
        lara->extraL->hitFrame = X_MIN(lara->extraL->hitFrame + 1, 34);
    }

    virtual void update()
    {
                if (!isActive())
        {
            headOffset = 1;
            aggression = 0;
            turnSpeed = 0;
            if (gSaveGame.flipped) {
                flipMap();
            }
            deactivate();
            flags &= ~ITEM_FLAG_STATUS;
            return;
        }

        if (--headOffset)
            return;

                if (aggression)
        {
            aggression = 0;
            turnSpeed = 0;
            headOffset = 35 + ((rand_logic() * 45) >> 15);
            if (gSaveGame.flipped) {
                flipMap();
            }
        }
        else
        {
            aggression = 1;
            headOffset = 20;

            // it strikes Lara near it, else the floor under a one-mesh
            // emitter, else one of its other meshes; its branches from
            // random steps to a sector about where it strikes
            Lara* lara = getLara(pos);
            const bool single = level.models[type].count == 1;
            if (itemNearLara(lara, pos, single ? 1024 : 2560))
            {
                gBolt.target = lara->pos;
                lara->hit(400, pos, 0);
                turnSpeed = 1;
            }
            else if (single)
            {
                Room* r = room->getRoom(pos.x, pos.y, pos.z);
                gBolt.target = _vec3i(pos.x, r->getSector(pos.x, pos.z)->getFloor(pos.x, pos.y, pos.z), pos.z);
            }
            else
            {
                int32 joint = 1 + (rand_logic() * 5) / 0x7FFF;    // one random number
                gBolt.target = pos + getJoint(X_MIN(joint, level.models[type].count - 1), _vec3i(0, 0, 0));
            }
            memset(gBolt.wibble, 0, sizeof(gBolt.wibble));
            memset(gBolt.shoot, 0, sizeof(gBolt.shoot));
            for (int32 i = 0; i < LightningBolt::SHOOTS; i++)
            {
                gBolt.start[i] = uint8(rand_logic() * (LightningBolt::STEPS - 1) / 0x7FFF);
                gBolt.end[i].x = gBolt.target.x + rand_logic() * 1024 / 0x7FFF;
                gBolt.end[i].y = gBolt.target.y;
                gBolt.end[i].z = gBolt.target.z + rand_logic() * 1024 / 0x7FFF;
            }

            if (!gSaveGame.flipped) {
                flipMap();
            }
        }

        soundPlay(SND_LIGHTNING, &pos);     // thunder as it starts and as it ends
    }

    // its mesh, and while it strikes, the bolt: 8 jagged steps from the
    // mesh to where it strikes, 50 wide, and two branches 20 wide
    virtual void draw()
    {
        ItemObj::draw();
        if (!aggression)
            return;

        enum { STEPS = LightningBolt::STEPS };
        const AnimFrame* frame = getFrame();
        matrixPush();
        matrixSetIdentity();
        matrixRotateYXZ(angle.x, angle.y, angle.z);
        matrixTranslateRel(frame->pos.x, frame->pos.y, frame->pos.z);
        const Matrix &m = matrixGet();
        vec3i from = pos + _vec3i(m.e03 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT),
                                  m.e13 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT),
                                  m.e23 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
        matrixPop();

        vec3i a = viewOf(from);
        vec3i b = viewOf(gBolt.target);
        vec3i d = _vec3i((b.x - a.x) / STEPS, (b.y - a.y) / STEPS, (b.z - a.z) / STEPS);
        vec3i steps[STEPS];
        for (int32 i = 0; i < STEPS; i++)
        {
            int16* w = gBolt.wibble[i];
            wander(w);
            if (i == STEPS - 1) {
                w[1] = 0;
            }
            vec3i e = _vec3i(a.x + d.x + w[0], a.y + d.y + w[1], a.z + d.z + w[2]);
            renderBolt(a.x, a.y + (i ? gBolt.wibble[i - 1][1] : 0), a.z, e.x, e.y, e.z, 50);
            a.x = e.x;
            a.y += d.y;
            a.z = e.z;
            steps[i] = e;
        }

        for (int32 i = 0; i < LightningBolt::SHOOTS; i++)
        {
            const int32 j = gBolt.start[i];
            a = steps[j];
            b = viewOf(gBolt.end[i]);
            const int32 n = STEPS - j;
            d = _vec3i((b.x - a.x) / n, (b.y - a.y) / n, (b.z - a.z) / n);
            int16* w = gBolt.shoot[i];
            for (int32 k = 0; k < n; k++)
            {
                wander(w);
                if (k == n - 1) {
                    w[1] = 0;
                }
                // retail lifts a step by the step before's jag, which for a
                // branch is its one jag after the first step and none after
                vec3i e = _vec3i(a.x + d.x + w[0], a.y + d.y + w[1], a.z + d.z + w[2]);
                renderBolt(a.x, a.y + (k == 1 ? w[1] : 0), a.z, e.x, e.y, e.z, 20);
                a.x = e.x;
                a.y += d.y;
                a.z = e.z;
            }
        }
    }
};


// A fire (retail's FlameControl, 0603071c). An emitter's burns where it is:
// within 600 of Lara it singes her 3 a tick, and within 300 sets her alight
// and rests 100 ticks. One on Lara (turnSpeed below 0, her joint -1 -
// turnSpeed) goes with her and burns her 5 a tick until it's under water.
struct Flame : Object
{
    Flame(Room* room) : Object(room)
    {
        frameIndex = 0;
        turnSpeed = 0;
        activate();
    }

    virtual void update()
    {
        if (++frameIndex >= -level.models[type].count) {
            frameIndex = 0;
        }

        Lara* lara = getLara(pos);

        if (turnSpeed < 0)
        {
            pos = lara->pos + lara->getJoint(-1 - turnSpeed, _vec3i(0, 0, (turnSpeed == -1) ? -100 : 0));
            if (room != lara->room)
            {
                room->remove(this);
                lara->room->add(this);
            }

            int32 water = lara->getWaterLevel();
            if (water != WALL && pos.y > water)
            {
                remove();
                return;
            }

            soundPlay(SND_FLAME, &pos);
            lara->hit(5, pos, 0);
            return;
        }

        soundPlay(SND_FLAME, &pos);

        if (turnSpeed)
        {
            turnSpeed--;
            return;
        }

        if (!itemNearLara(lara, pos, 600))
            return;

        lara->hit(3, pos, 0);

        vec3i d = lara->pos - pos;
        if (d.x * d.x + d.z * d.z < 300 * 300)
        {
            turnSpeed = 100;
            ItemObj* fx = ItemObj::add(ITEM_FLAME, lara->room, lara->pos, 0);
            if (fx) {
                fx->turnSpeed = -1;
            }
        }
    }
};

// Lara in lava (retail's LavaBurn, 060308b0): dead, ten flames on her
// (retail takes joints up to 23 of her 15; these keep to hers).
void lavaBurn(ItemObj* lara)
{
#ifdef FLY_TEST
    if (gFly || gInvincible)
        return;
#endif
    if (lara->health < 0)   // at 0 too, as retail's
        return;

    // only on the floor at the bottom, not a bridge or block over the lava
    Room* bottom = lara->room->getRoom(lara->pos.x, 32000, lara->pos.z);
    if (lara->roomFloor != bottom->getSector(lara->pos.x, lara->pos.z)->getFloor(lara->pos.x, 32000, lara->pos.z))
        return;

    lara->hit(LARA_MAX_HEALTH, lara->pos, 0);
    lara->health = -1;      // retail's outright, not 1000 off
    for (int32 i = 0; i < 10; i++)
    {
        ItemObj* fx = ItemObj::add(ITEM_FLAME, lara->room, lara->pos, 0);
        if (!fx)
            break;
        fx->frameIndex = int16((-level.models[ITEM_FLAME].count * rand_logic()) >> 15);
        fx->turnSpeed = int16(-1 - ((rand_logic() * JOINT_MAX) >> 15));
    }
}

struct FlameEmitter : Object // headOffset: the flame's item index + 1
{
    FlameEmitter(Room* room) : Object(room) {}

    virtual void update()
    {
        if (isActive())
        {
            if (!headOffset)
            {
                ItemObj* flame = ItemObj::add(ITEM_FLAME, room, pos, 0);
                headOffset = flame ? uint16(flame - items) + 1 : 0;
            }
        }
        else if (headOffset)
        {
            items[headOffset - 1].remove();
            headOffset = 0;
        }
    }

    virtual void draw() {}
};


// Statues and eggs hold a creature that bursts out when Lara comes near;
// headOffset holds its item index + 1. Lit by the room's lights, as retail's
// shade -1 (InitialisePod 060321e8, InitialiseStatue 06032454) has it.
ItemObj* spawnHidden(ItemObj* holder, ItemType type)
{
    if (!level.models[type].count)
        return NULL;

    ItemObj* item = ItemObj::add(type, holder->room, holder->pos, holder->angle.y);
    if (!item)
        return NULL;

    item->intensity = 0;
    item->flags &= ~ITEM_FLAG_STATUS;
    item->flags |= ITEM_FLAG_STATUS_INVISIBLE;
    levelItemAdded(item);
    return item;
}

void wake(ItemObj* item)
{
    item->flags |= ITEM_FLAG_MASK;
    item->flags &= ~ITEM_FLAG_STATUS;
    item->flags |= ITEM_FLAG_STATUS_ACTIVE;
    item->activate();
}

// A centaur statue in Tomb of Tihocan, as retail's InitialiseStatue and
// StatueControl (06032454, 0603255c): solid, holding a hidden centaur turned
// as it is; once its trigger has woken it, Lara within 3.5 sectors (and a
// sector up or down) bursts and frees the centaur, at once and forced into
// the AI, with SFX 104.
struct CentaurStatue : Object
{
    CentaurStatue(Room* room) : Object(room)
    {
        ItemObj* centaur = spawnHidden(this, ITEM_CENTAUR);
        if (centaur)
        {
            centaur->animSet(level.models[ITEM_CENTAUR].animIndex + 7, true, 36); // rearing
            centaur->angle.y = angle.y;     // not the creature's random turn
        }
        headOffset = centaur ? uint16(centaur - items) + 1 : 0;
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }

    virtual void update()
    {
        Lara* lara = getLara(pos);
        vec3i d = lara->pos - pos;

        if (d.y > -1024 && d.y < 1024 && abs(d.x) < 3584 && abs(d.z) < 3584 &&
            X_SQR(d.x) + X_SQR(d.z) < X_SQR(3584))
        {
            explodingDeath(this, 0xFFFFFFFF, 0);
            flags &= ~(ITEM_FLAG_STATUS | ITEM_FLAG_COLLISION);
            flags |= ITEM_FLAG_STATUS_INVISIBLE;
            deactivate();

            if (headOffset)
            {
                Enemy* centaur = (Enemy*)(items + headOffset - 1);
                centaur->hitMask = 0;
                centaur->flags &= ~ITEM_FLAG_STATUS;
                centaur->flags |= ITEM_FLAG_STATUS_ACTIVE | ITEM_FLAG_MASK;
                centaur->ItemObj::activate();
                centaur->enable(true);
                soundPlay(SND_EXPLOSION, &centaur->pos);
            }
        }
    }
};

struct MutantEgg : Object
{
    enum {
        STATE_SET,
        STATE_EXPLODE
    };

    MutantEgg(Room* room) : Object(room)
    {
        ItemType type;
        switch ((flags & ITEM_FLAG_MASK) >> ITEM_FLAGS_MASK_SHIFT)
        {
            case 1  : type = ITEM_MUTANT_2; break; // the shooter
            case 2  : type = ITEM_CENTAUR;  break;
            case 4  : type = ITEM_ADAM;     break;
            case 8  : type = ITEM_MUTANT_3; break; // walking
            default : type = ITEM_MUTANT_1;        // winged
        }

        ItemObj* creature = spawnHidden(this, type);
        headOffset = creature ? uint16(creature - items) + 1 : 0;

        flags &= ~ITEM_FLAG_MASK;
        visibleMask = MUTANT_EGG_WHOLE;
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }

    virtual void update()
    {
        if (goalState != STATE_EXPLODE)
        {
            bool explode = (flags & ITEM_FLAG_ONCE) || (type == ITEM_MUTANT_EGG_BIG);

            if (!explode)
            {
                vec3i d = getLara(pos)->pos - pos;
                explode = abs(d.x) < 4096 && abs(d.y) < 4096 && abs(d.z) < 4096;
            }

            if (explode)
            {
                goalState = STATE_EXPLODE;
                visibleMask = 0xFFFFFF;
                flags &= ~ITEM_FLAG_COLLISION;
                explodingDeath(this, 0xFFFE00, 0);     // the shell, the base kept
                if (headOffset) {
                    wake(items + headOffset - 1);
                }
            }
        }

        animProcess();
    }
};


// Natla's mines: the cabin crane drops in three stages, then the cabin is
// gone and its flip map shows where it fell (retail's CabinControl,
// 060264f8: flip map 3 switched on, not once; solid, ObjectCollision).
struct Cabin : Object
{
    enum {
        STATE_START,
        STATE_DROP_1,
        STATE_DROP_2,
        STATE_DROP_3,
        STATE_FINISH
    };

    Cabin(Room* room) : Object(room) {}

    virtual void update()
    {
        if ((flags & ITEM_FLAG_MASK) == ITEM_FLAG_MASK)
        {
            switch (state)
            {
                case STATE_START  : goalState = STATE_DROP_1; break;
                case STATE_DROP_1 : goalState = STATE_DROP_2; break;
                case STATE_DROP_2 : goalState = STATE_DROP_3; break;
            }
            flags &= ~(ITEM_FLAG_MASK | ITEM_FLAG_ONCE | ITEM_FLAG_REVERSE);
        }

        if (state == STATE_FINISH)
        {
            gSaveGame.flipmaps[3] = FLIP_FLAG_MASK;
            flipMap();
            flags &= ~ITEM_FLAG_STATUS;
            flags |= ITEM_FLAG_STATUS_INVISIBLE;
            deactivate();
            return;
        }

        animProcess();
    }

    virtual void collide(Lara* lara, CollisionInfo* cinfo)
    {
        collideDefault(lara, cinfo);
    }
};


struct Boat : Object
{
    enum {
        STATE_EMPTY,
        STATE_SET,
        STATE_MOVE,
        STATE_STOP
    };

    Boat(Room* room) : Object(room) {}

    virtual void update()
    {
        switch (state)
        {
            case STATE_SET  : goalState = STATE_MOVE; break;
            case STATE_MOVE : goalState = STATE_STOP; break;
            case STATE_STOP :
                flags &= ~ITEM_FLAG_STATUS;
                flags |= ITEM_FLAG_STATUS_INVISIBLE;
                deactivate();
                return;
        }

        animProcess();
    }
};


// The Great Pyramid shaking while triggered (retail's EarthQuakeControl,
// 06026800): now and then a rumble with a shake, or a stomp with a drop.
struct Earthquake : Object
{
    Earthquake(Room* room) : Object(room) {}

    virtual void update()
    {
        if (!isActive())
            return;

    #ifdef TRS_HOST
        int32 stomp = hostQuakeLogic() ? rand_logic() : rand_draw();
    #else
        int32 stomp = rand_draw();
    #endif
        if (stomp < 0x100)
        {
            cameraBounce(-150);
            soundPlay(SND_STOMP, NULL);
        }
        else if (rand_logic() < 0x400)
        {
            cameraBounce(50);
            soundPlay(SND_BOULDER, NULL);
        }
    }

    virtual void draw() {}
};

#endif
