#ifndef H_ITEM
#define H_ITEM

#include "common.h"
#include "camera.h"
#include "room.h"


#define GRAVITY      6

int32 alignOffset(int32 a, int32 b)
{
    int32 ca = a >> 10;
    int32 cb = b >> 10;

    if (ca == cb) {
        return 0;
    }

    a &= 1023;

    if (ca < cb) {
        return 1025 - a;
    }

    return -(a + 1);
}

#define MAX_LOOPS 8

struct Loop
{
    int16 id;
    int16 index;    // the sample, chosen when it started
    int16 pitch;
    int16 volume;   // the loudest this update, 0 if unplayed
    int16 pan;      // the loudest's
};

static Loop gLoops[MAX_LOOPS];
static int32 gLoopsCount;

void soundLoop(int16 id, int32 index, int32 volume, int32 pitch, int32 pan);

// Retail's sound slots (Sound_GetSlot 06023af4, the slot loop 06023c7c): a
// sound that isn't a loop holds one, known by its id and the place it
// plays from, the same place pointer as long as it plays. WAIT plays
// nothing while its slot's sound plays on; RESTART starts it over; each
// frame a placed one's level and pan follow its place (UpdateSlotParams
// 06023da0). Retail has 24, the first 8 its loops' (gLoops here).
#define MAX_SOUND_SLOTS 16

struct SoundSlot
{
    const vec3i* pos;   // NULL: plays from nowhere
    int32 handle;       // sndPlaySample's, -1 when free
    int16 id;
};

static SoundSlot gSlots[MAX_SOUND_SLOTS];

// A sound's level at its place, by retail's distance falloff from the
// camera's target; 0 out of hearing
static int32 soundVolume(const SoundInfo* b, const vec3i* pos)
{
    int32 volume = b->volume;
    if (pos)
    {
        vec3i d = *pos - playersExtra[0].camera.target.pos;
        if (abs(d.x) >= SND_MAX_DIST || abs(d.y) >= SND_MAX_DIST || abs(d.z) >= SND_MAX_DIST)
            return 0;
        volume -= (phd_sqrt(dot(d, d)) << 2);
    }
    return volume;
}

// The DIPAN steps' cuts (none, 2.5 dB, 6, 8.5, 12 and on), the ratio of the
// far side's level to the near side's (of 4096) halfway between each step
// and the next
static const uint16 kPanSteps[14] = {
    3547, 2508, 1774, 1254, 887, 627, 443, 314, 222, 157, 111, 78, 55, 39
};

// A sound's level as the PlayStation mixes it (issue 411,
// docs/sound-balance.md), at its start-up effects setting (200 of 255, 50 of
// 64): its two sides in 7 bits as its driver works them out (80058474), 0.625
// of the level each for a sound in front, to one side 1.0 near and 0.25 far
// by the pan's sine (of 0x4000). A sound with no place that isn't a loop
// starts squared and stays so: its sound library starts every sound so
// (80065520), and only a placed sound's or a loop's level is set again after.
// The music goes in at 0.5 of full under the master volume's 0.75
// (saturn/sound.cpp) where the PlayStation plays it at 0.39, so the levels are
// its own times 1.28: both come out 0.4 dB under the PlayStation's.
// Returns the driver's level for the near side, 1..64 (1 for a sound the
// PlayStation leaves silent, as quiet as it gets), 0 for a volume of none,
// and *pan the SCSP's DIPAN, the far side's cut (bit 4: the right's, for a
// place on the left; 15 silent).
static int32 soundMix(int32 volume, int32 sine, bool squared, int32* pan)
{
    *pan = 0;
    if (volume <= 0)
        return 0;
    int32 v = (X_MIN(volume, 0x7FFF) * 50) >> 6;
    int32 centre = (v >> 1) + (v >> 3);
    int32 side = (((v >> 2) + (v >> 3)) * abs(sine)) >> 14;
    int32 nearSide = (centre + side) >> 8;
    int32 farSide = (centre - side) >> 8;
    int32 level = squared ? (nearSide * nearSide * 5326 + (1 << 19)) >> 20 : (nearSide * 661 + 512) >> 10;
    if (farSide < nearSide)
    {
        int32 step = 15;
        if (farSide > 0)
        {
            int32 ratio = (farSide << 12) / nearSide;
            step = 0;
            while (step < 14 && ratio < kPanSteps[step]) {
                step++;
            }
        }
        *pan = step | ((sine < 0) ? 0x10 : 0);
    }
    return X_CLAMP(level, 1, 64);
}

// The pan's direction as TRX's (sound/common.c M_GetPan, issue 179): the
// place's turn from the camera's heading, heard from a point the focal length
// in front of the camera, as its sine (of 0x4000, negative on the left);
// none with no place or the sound's no-pan flag.
static int32 soundSine(const SoundInfo* b, const vec3i* pos)
{
    if (!pos || SI_CAMERA(b->flags))
        return 0;

    const Camera &camera = playersExtra[0].camera;
    const vec3i &eye = camera.view.pos;
    int16 heading = int16(phd_atan(camera.target.pos.z - eye.z, camera.target.pos.x - eye.x));
    int32 s, c;
    sincos(heading, s, c);
    int32 dx = pos->x - (eye.x + (s * 210 >> FIXED_SHIFT));
    int32 dz = pos->z - (eye.z + (c * 210 >> FIXED_SHIFT));
    if (!dx && !dz)
        return 0;

    int16 turn = int16(phd_atan(dz, dx) - heading);
    sincos(turn, s, c);
    return s;
}

void soundSlotsClear()
{
    for (int32 i = 0; i < MAX_SOUND_SLOTS; i++) {
        gSlots[i].handle = -1;
    }
}

void soundSlotsUpdate()
{
    for (int32 i = 0; i < MAX_SOUND_SLOTS; i++)
    {
        SoundSlot &slot = gSlots[i];
        if (slot.handle < 0)
            continue;

        if (!sndSamplePlaying(slot.handle))
        {
            slot.handle = -1;
            continue;
        }

        if (!slot.pos)
            continue;

        const SoundInfo* b = level.soundsInfo + level.soundMap[slot.id];
        int32 pan;
        int32 volume = soundMix(soundVolume(b, slot.pos), soundSine(b, slot.pos), false, &pan);
        if (!volume)
        {
            sndStopHandle(slot.handle);
            slot.handle = -1;
            continue;
        }
        sndSetSample(slot.handle, volume, pan);
    }
}

// Retail's Sound_Effect (060236e0): a sound for the camera's side of the
// water only, unless it plays anywhere; that's the whole of its underwater
// sound (there's no muffling).
void soundPlay(int16 id, const vec3i* pos, int32 where)
{
#ifdef TRS_HOST
    hostSoundCall(id, pos, where, __builtin_return_address(0));
#endif
    if (id < 0)
        return;

    // (a cutscene's camera is its own: there the side isn't asked)
    if (pos && where != SND_ANY && gLevelID != LVL_TR1_CUT_1 && gLevelID != LVL_TR1_CUT_2 &&
        gLevelID != LVL_TR1_CUT_3 && gLevelID != LVL_TR1_CUT_4)
    {
        const Room* cam = playersExtra[0].camera.view.room;
        if (cam && (where & 1) != ROOM_FLAG_WATER(cam->info->flags))
            return;
    }

    // TODO gym
    // 0 -> 200
    // 4 -> 204

    int16 a = level.soundMap[id];

    if (a == -1)
        return;

    const SoundInfo* b = level.soundsInfo + a;

    if (b->chance && b->chance < rand_draw())
        return;

    if (pos)
    {
        vec3i d = *pos - playersExtra[0].camera.target.pos;
        if (abs(d.x) >= SND_MAX_DIST || abs(d.y) >= SND_MAX_DIST || abs(d.z) >= SND_MAX_DIST)
            return;
    }
    int32 volume = soundVolume(b, pos);

    if (SI_GAIN(b->flags)) {
        volume -= rand_draw() >> 2;
    }

    int32 mode = SI_MODE(b->flags);
    int32 pan;
    volume = soundMix(volume, soundSine(b, pos), !pos && mode != LOOP, &pan);
    if (!volume)
        return;

    // retail's pitch wobble moves the frequency by a few raw FNS units, far
    // too little to hear (its driver adds (pitch - 100) >> 1): the draw is
    // taken as retail takes it, the pitch left alone
    int32 pitch = 128;

    if (SI_PITCH(b->flags)) {
        rand_draw();
    }

    int32 index = b->index;
    if (SI_COUNT(b->flags) > 1) {
        index += (rand_draw() * SI_COUNT(b->flags)) >> 15;
    }

    if (mode == LOOP)
    {
        soundLoop(id, index, volume, pitch, pan);
        return;
    }

    if (mode > LOOP)    // retail's mode 3 never plays
        return;

    SoundSlot* slot = NULL;
    SoundSlot* spare = NULL;
    for (int32 i = 0; i < MAX_SOUND_SLOTS; i++)
    {
        if (gSlots[i].handle < 0) {
            spare = gSlots + i;
        } else if (gSlots[i].id == id && gSlots[i].pos == pos) {
            slot = gSlots + i;
            break;
        }
    }

    if (slot)
    {
        if (mode == UNIQUE)
            return;
        sndStopHandle(slot->handle);
    } else {
        slot = spare;
        if (!slot)
            return;
    }

    slot->handle = sndPlaySample(index, volume, pitch, mode, pan);
    slot->id = id;
    slot->pos = pos;
}

void soundStop(int16 id)
{
    int16 a = level.soundMap[id];

    if (a == -1)
        return;

    const SoundInfo* b = level.soundsInfo + a;

    for (int32 i = 0; i < SI_COUNT(b->flags); i++)
    {
        sndStopSample(b->index + i);
    }

    for (int32 i = 0; i < gLoopsCount; i++)
    {
        if (gLoops[i].id == id) {
            gLoops[i] = gLoops[--gLoopsCount];
            break;
        }
    }
}

// The looped sounds played this update, started or set to their level at its
// end (soundLoopsEnd).
void soundLoop(int16 id, int32 index, int32 volume, int32 pitch, int32 pan)
{
    int32 i = 0;
    while (i < gLoopsCount && gLoops[i].id != id) {
        i++;
    }

    if (i == gLoopsCount)
    {
        if (gLoopsCount == MAX_LOOPS)
            return;
        gLoopsCount++;
        gLoops[i].id = id;
        gLoops[i].index = int16(index);
        gLoops[i].pitch = int16(pitch);
        gLoops[i].volume = 0;
    }

    // the nearest source sets the level and the pan
    if (gLoops[i].volume < volume) {
        gLoops[i].volume = int16(volume);
        gLoops[i].pan = int16(pan);
    }
}

// A looped sound plays for as long as something plays it every update, at
// the level of the nearest source; one nobody played this update, or played
// out of hearing, stops (retail's SoundEffects 06014fbc and 06023c7c). Retail
// also restarts the loops items play every frame, as it resets the levels
// after the items ran; ours keeps them (issue 183).
void soundLoopsEnd()
{
    int32 i = 0;
    while (i < gLoopsCount)
    {
        Loop &loop = gLoops[i];
        if (loop.volume)
        {
            sndPlaySample(loop.index, loop.volume, loop.pitch, LOOP, loop.pan);
            loop.volume = 0;
            i++;
        } else {
            sndStopSample(loop.index);
            gLoops[i] = gLoops[--gLoopsCount];
        }
    }
}

// Every loop stopped: a flip of the rooms (retail's FlipMap 060112a8 calls
// StopAmbientSounds), a new level.
void soundLoopsStop()
{
    for (int32 i = 0; i < gLoopsCount; i++) {
        sndStopSample(gLoops[i].index);
    }
    gLoopsCount = 0;
}

int32 ItemObj::getFrames(const AnimFrame* &frameA, const AnimFrame* &frameB, int32 &animFrameRate) const
{
    const Anim* anim = level.anims + animIndex;

    if (anim->frameBegin == anim->frameEnd)
    {
        frameA = frameB = (AnimFrame*)(level.animFrames + (anim->frameOffset >> 1));
        animFrameRate = 1;
        return 0;
    }

    animFrameRate = anim->frameRate;

    int32 frameSize = (sizeof(AnimFrame) >> 1) + (level.models[type].count << 1);

    int32 frame = frameIndex - anim->frameBegin;

    int32 indexA, indexB;
    int32 frameDelta;

    if (animFrameRate == 1)
    {
        indexA = frame;
        frameDelta = frame - indexA;
    }
    else if (animFrameRate == 2)
    {
        indexA = frame >> 1;
        frameDelta = frame - (indexA << 1);
    }
    else if (animFrameRate == 4)
    {
        indexA = frame >> 2;
        frameDelta = frame - (indexA << 2);
    }
    else
    {
        indexA = frame / animFrameRate;
        frameDelta = frame - (indexA * animFrameRate);
    }

    // always toward the next keyframe, the rate cut short past the end
    // (retail's GetFrames, 06014dc4)
    indexB = indexA + 1;

    frameA = (AnimFrame*)(level.animFrames + (anim->frameOffset >> 1) + indexA * frameSize);
    frameB = (AnimFrame*)(level.animFrames + (anim->frameOffset >> 1) + indexB * frameSize);

    if (!frameDelta)
        return 0;

    indexB *= animFrameRate;
    if (indexB > anim->frameEnd) {
        animFrameRate -= indexB - anim->frameEnd;
    }

    return frameDelta;
}

const AnimFrame* ItemObj::getFrame() const
{
    const AnimFrame *frameA, *frameB;

    int32 frameRate;
    int32 frameDelta = getFrames(frameA, frameB, frameRate);

    return (frameDelta <= (frameRate >> 1)) ? frameA : frameB;
}

const AABBs& ItemObj::getBoundingBox(bool lerp) const
{
    if (!lerp)
        return getFrame()->box;

    const AnimFrame *frameA, *frameB;

    int32 frameRate;
    int32 frameDelta = getFrames(frameA, frameB, frameRate);

    if (!frameDelta)
        return frameA->box;

    // divided exactly, as retail's GetBoundsAccurate (06014e84)
    #define COMP_LERP(COMP) tmpBox.COMP = frameA->box.COMP + (frameB->box.COMP - frameA->box.COMP) * frameDelta / frameRate;

    COMP_LERP(minX);
    COMP_LERP(maxX);
    COMP_LERP(minY);
    COMP_LERP(maxY);
    COMP_LERP(minZ);
    COMP_LERP(maxZ);

    #undef COMP_LERP

    return tmpBox;
}

// getBoundingBox(true).minY alone: a creature's top as it moves (Enemy::updateLocation)
int32 ItemObj::getBoundsTop() const
{
    const AnimFrame *frameA, *frameB;

    int32 frameRate;
    int32 frameDelta = getFrames(frameA, frameB, frameRate);

    if (!frameDelta)
        return frameA->box.minY;

    return int16(frameA->box.minY + (frameB->box.minY - frameA->box.minY) * frameDelta / frameRate);
}

void ItemObj::move()
{
    const Anim* anim = level.anims + animIndex;

    int32 sp = anim->speed;

    if (flags & ITEM_FLAG_GRAVITY)
    {
        // in the air Lara's speed follows her animation's acceleration
        // (retail's AnimateLara); anything else keeps the speed it had
        // (AnimateItem, 0600f894)
        if (type == ITEM_LARA)
        {
            sp += anim->accel * (frameIndex - anim->frameBegin - 1);
            hSpeed -= sp >> 16;
            sp += anim->accel;
            hSpeed += sp >> 16;
        }

        vSpeed += (vSpeed < 128) ? GRAVITY : 1;

        pos.y += vSpeed;
    } else {
        sp += anim->accel * (frameIndex - anim->frameBegin);
    
        hSpeed = sp >> 16;
    }

    int16 realAngle = (type == ITEM_LARA) ? extraL->moveAngle : angle.y;

    int32 s, c;
    sincos(realAngle, s, c);

    pos.x += s * hSpeed >> FIXED_SHIFT;
    pos.z += c * hSpeed >> FIXED_SHIFT;
}

const Anim* ItemObj::animSet(int32 newAnimIndex, bool resetState, int32 frameOffset)
{
    const Anim* anim = level.anims + newAnimIndex;

    animIndex   = newAnimIndex;
    frameIndex  = anim->frameBegin + frameOffset;

    if (resetState) {
        state = goalState = uint8(anim->state);
    }

    return anim;
}

const Anim* ItemObj::animChange(const Anim* anim)
{
    if (goalState == state || !anim->statesCount)
        return anim;

    const AnimState* animState = level.animStates + anim->statesStart;

    for (int32 i = 0; i < anim->statesCount; i++)
    {
        if (goalState == animState->state)
        {
            const AnimRange* animRange = level.animRanges + animState->rangesStart;

            for (int32 j = 0; j < animState->rangesCount; j++)
            {
                if ((frameIndex >= animRange->frameBegin) && (frameIndex <= animRange->frameEnd))
                {
                    frameIndex = animRange->nextFrameIndex;
                    animIndex = animRange->nextAnimIndex;
                    anim = level.anims + animRange->nextAnimIndex;
                    state = uint8(anim->state);
                    return anim;
                }
                animRange++;
            }
        }
        animState++;
    }

    return anim;
}

void ItemObj::animCmd(bool fx, const Anim* anim)
{
    if (!anim->commandsCount) return;

    const int16 *ptr = level.animCommands + anim->commandsStart;

    for (int32 i = 0; i < anim->commandsCount; i++)
    {
        int32 cmd = *ptr++;

        switch (cmd)
        {
            case ANIM_CMD_NONE:
                break;

            case ANIM_CMD_OFFSET:
            {
                if (!fx)
                {
                    int32 s, c;
                    sincos(angle.y, s, c);
                    int32 x = ptr[0];
                    int32 z = ptr[2];
                    pos.x += X_ROTX(x, z, -s, c);
                    pos.y += ptr[1];
                    pos.z += X_ROTY(x, z, -s, c);
                }
                ptr += 3;
                break;
            }

            case ANIM_CMD_JUMP:
            {
                if (!fx)
                {
                    if (type == ITEM_LARA && extraL->vSpeedHack) {
                        vSpeed = -extraL->vSpeedHack;
                        extraL->vSpeedHack = 0;
                    } else {
                        vSpeed = ptr[0];
                    }
                    hSpeed = ptr[1];
                    flags |= ITEM_FLAG_GRAVITY;
                }
                ptr += 2;
                break;
            }

            case ANIM_CMD_EMPTY:
            {
                if (!fx) {
                    ASSERT(type == ITEM_LARA);
                    extraL->weaponState = WEAPON_STATE_FREE;
                }
                break;
            }

            case ANIM_CMD_KILL:
            {
                if (!fx) {
                    flags &= ~ITEM_FLAG_STATUS;
                    flags |= ITEM_FLAG_STATUS_INACTIVE;
                }
                break;
            }

            case ANIM_CMD_SOUND:
            {
                if (fx && frameIndex == ptr[0]) {
                    soundPlay(ptr[1] & 0x03FFF, &pos, (type == ITEM_LARA) ? SND_ANY : ROOM_FLAG_WATER(room->info->flags));
                }
                ptr += 2;
                break;
            }

            case ANIM_CMD_EFFECT:
            {
                if (fx && frameIndex == ptr[0])
                {
                    switch (ptr[1]) {
                        case FX_ROTATE_180 :
                        {
                            angle.y += ANGLE_180;
                            break;
                        }

                        case FX_FLOOR_SHAKE :
                        {
                            setEffect(FX_FLOOR_SHAKE, this);
                            break;
                        }

                        case FX_FLIP_MAP :
                        {
                            flipMap();
                            break;
                        }

                        case FX_FINISH_LEVEL :
                        {
                            nextLevel(LevelID(gLevelID + 1));
                            break;
                        }

                        // retail's LaraNormal (06015a7c): standing, and the chase
                        // camera back, which ends an in-level cinematic
                        case FX_LARA_NORMAL :
                        {
                            ASSERT(type == ITEM_LARA);
                            animSet(11, true); // Lara::ANIM_STAND
                            extraL->camera.mode = CAMERA_MODE_FOLLOW;
                            break;
                        }

                        case FX_LARA_BUBBLES :
                        {
                            fxBubbles(room, JOINT_HEAD, _vec3i(0, 0, 50));
                            break;
                        }

                        case FX_LARA_HANDSFREE :
                        {
                            ASSERT(type == ITEM_LARA && extraL);
                            extraL->weaponState = WEAPON_STATE_FREE;
                            break;
                        }

                        // its right thigh and hand trade meshes with the
                        // pistols' model, back again the next time (retail's
                        // LaraDrawRightGun, 06015da4: CUT4's Lara draws hers)
                        case FX_DRAW_RIGHTGUN :
                        {
                            const int32 own = level.models[type].start;
                            const int32 guns = level.models[ITEM_LARA_PISTOLS].start;
                            renderMeshSwap(own + JOINT_LEG_R1, guns + JOINT_LEG_R1);
                            renderMeshSwap(own + JOINT_ARM_R3, guns + JOINT_ARM_R3);
                            break;
                        }

                        default : ;
                    }
                }
                ptr += 2;
                break;
            }
        }
    }
}

void ItemObj::animSkip(int32 stateBefore, int32 stateAfter)
{
    goalState = stateBefore;

    vec3i p = pos;

    while (state != goalState)
    {
        animProcess(false);
    }

    pos = p;
    vSpeed = 0;
    hSpeed = 0;

    goalState = stateAfter;
}

#define ANIM_MOVE_LERP_POS_SHIFT    4
#define ANIM_MOVE_LERP_POS          (1 << ANIM_MOVE_LERP_POS_SHIFT)
#define ANIM_MOVE_LERP_ROT          ANGLE(2)

void ItemObj::animProcess(bool movement)
{
    ASSERT(level.models[type].count > 0);

    const Anim* anim = level.anims + animIndex;

#ifndef STATIC_ITEMS
    frameIndex++;
#endif

    anim = animChange(anim);

    if ((type != ITEM_LARA) && (nextState == state)) {
        nextState = 0;
    }

    if (frameIndex > anim->frameEnd)
    {
        animCmd(false, anim);

        frameIndex = anim->nextFrameIndex;
        animIndex = anim->nextAnimIndex;
        anim = level.anims + anim->nextAnimIndex;
        state = uint8(anim->state);

        if (type != ITEM_LARA)
        {
            goalState = state;
            if (nextState == state) {
                nextState = 0;
            }
        }
    }

    animCmd(true, anim);

#ifndef STATIC_ITEMS
    if (movement) {
        move();
    }
#endif
}

bool ItemObj::animIsEnd(int32 offset) const
{
    return frameIndex == level.anims[animIndex].frameEnd - offset;
}

// a tick of Lara's hit pose, the slam sound as it starts
void staggerTick(ItemObj* lara)
{
    if (!lara->extraL->hitFrame) {
        soundPlay(SND_HIT, &lara->pos);
    }
    lara->extraL->hitFrame = X_MIN(lara->extraL->hitFrame + 1, 34);
}

// Lara staggered from (dirX, dirZ) off her: by what she's against, this tick
// (ticks 0: retail's ItemPushLara, 0600edf8); by an effect, the next ticks
// many (its spaz_effect_count), kept with the way in hitTimer's high bits.
void ItemObj::animHit(int32 dirX, int32 dirZ, int32 ticks)
{
    ASSERT(type == ITEM_LARA);
    ASSERT(extraL != NULL);

    int32 quadrant = uint16(angle.y - phd_atan(dirZ, dirX) + ANGLE_180 + ANGLE_45) >> ANGLE_SHIFT_90;
    if (ticks)
    {
        extraL->hitTimer = int8(ticks | (quadrant << 4));
        return;
    }
    extraL->hitQuadrant = quadrant;
    staggerTick(this);
}

bool ItemObj::moveTo(const vec3i &point, ItemObj* item, bool lerp)
{
    // lerp position
    vec3i p = item->getRelative(point);

    if (!lerp)
    {
        pos = p;
        angle = item->angle;
        return true;
    }

    // 16 units a tick toward it, divided exactly, there once within 16
    // (retail's Move3DPosTo3DPos, 0600f504)
    vec3i posDelta = p - pos;

    int32 dist = phd_sqrt(X_SQR(posDelta.x) + X_SQR(posDelta.y) + X_SQR(posDelta.z));

    if (dist > ANIM_MOVE_LERP_POS)
    {
        pos.x += posDelta.x * ANIM_MOVE_LERP_POS / dist;
        pos.y += posDelta.y * ANIM_MOVE_LERP_POS / dist;
        pos.z += posDelta.z * ANIM_MOVE_LERP_POS / dist;
    }
    else
    {
        pos = p;
    }

    // lerp rotation
    angle.x = angleLerp(angle.x, item->angle.x, ANIM_MOVE_LERP_ROT);
    angle.y = angleLerp(angle.y, item->angle.y, ANIM_MOVE_LERP_ROT);
    angle.z = angleLerp(angle.z, item->angle.z, ANIM_MOVE_LERP_ROT);

    return (pos == p && angle == item->angle);
}

EWRAM_DATA int32 gEffectsCount;     // the effects alive, MAX_EFFECTS at most

// What retail keeps as effects, not items (its FX list: gun flashes,
// splashes, blood, missiles, flames...)
bool isEffectType(int32 type)
{
    switch (type)
    {
        case ITEM_EXPLOSION:
        case ITEM_SPLASH:
        case ITEM_BUBBLE:
        case ITEM_BLOOD:
        case ITEM_SMOKE:
        case ITEM_RICOCHET:
        case ITEM_SPARKLES:
        case ITEM_MUZZLE_FLASH:
        case ITEM_MUTANT_BULLET:
        case ITEM_CENTAUR_BULLET:
        case ITEM_BODY_PART:
        case ITEM_LAVA_PARTICLE:
        case ITEM_FLAME:
            return true;
        default:
            return false;
    }
}

ItemObj* ItemObj::add(ItemType type, Room* room, const vec3i &pos, int32 angleY)
{
    // retail's effects are 100 at most (its FX array, 4000 bytes): its
    // CreateEffect gives none past them
    const bool effect = isEffectType(type);
    if (effect && gEffectsCount >= MAX_EFFECTS)
        return NULL;

    if (!ItemObj::sFirstFree) {
        ASSERT(false);
        return NULL;
    }

        ItemObj* item = ItemObj::sFirstFree;
    ItemObj::sFirstFree = item->nextItem;
    ItemObj::sFreeCount--;
    gEffectsCount += effect;

    // the slot can still hold the flags of an item of the last level: a full
    // trigger mask among them makes the constructor activate it, and an effect
    // activates itself again, which loops the active list and then frees the
    // item twice (two items in one slot, a room's item list looping forever)
    item->flags = 0;
    item->type = type;
    item->pos = pos;
    item->angle.y = angleY;
    item->intensity = 128;

    item->init(room);

    return item;
}

void ItemObj::remove()
{
    deactivate();
    room->remove(this);

    for (int32 i = 0; i < MAX_PLAYERS; i++)
    {
        if (playersExtra[i].armR.target == this) playersExtra[i].armR.target = NULL;
        if (playersExtra[i].armL.target == this) playersExtra[i].armL.target = NULL;
    }

    // one the level came with keeps its slot, out of play for good (retail's
    // KillItem, 0601a764): a save goes by the slots, and would bring it back
    if (this < items + gLevelItemsCount)
    {
        flags |= ITEM_FLAG_STATUS_INVISIBLE | ITEM_FLAG_ONCE;
        return;
    }

    nextItem = ItemObj::sFirstFree;
    ItemObj::sFirstFree = this;
    ItemObj::sFreeCount++;
    gEffectsCount -= isEffectType(type);
}

void ItemObj::activate()
{
    // once on the list only: a second insert would loop the list (retail's
    // AddActiveItem stops the game there)
    if (flags & ITEM_FLAG_ACTIVE)
        return;

    flags |= ITEM_FLAG_ACTIVE;

    nextActive = ItemObj::sFirstActive;
    ItemObj::sFirstActive = this;
}

// Retail TestTriggers (06010350): an item that isn't a creature turns active
// whatever its status, so one the level hides until triggered appears.
void ItemObj::trigger()
{
    hitMask = 0;
    flags &= ~ITEM_FLAG_STATUS;
    flags |= ITEM_FLAG_STATUS_ACTIVE;
    activate();
}

void ItemObj::deactivate()
{
    ItemObj* prev = NULL;
    ItemObj* curr = ItemObj::sFirstActive;

    while (curr)
    {
        ItemObj* next = curr->nextActive;

        if (curr == this)
        {
            flags &= ~ITEM_FLAG_ACTIVE;
            nextActive = NULL;

            if (prev) {
                prev->nextActive = next;
            } else {
                ItemObj::sFirstActive = next;
            }

            break;
        }

        prev = curr;
        curr = next;
    }
}

void ItemObj::hit(int32 damage, const vec3i &point, int32 soundId)
{
    //
}

void ItemObj::fxBubbles(Room *fxRoom, int32 fxJoint, const vec3i &fxOffset)
{
#ifdef TRS_HOST
    if (hostNoBubbles())
        return;
#endif
    int32 count = rand_draw() % 3;

    if (!count)
        return;

    vec3i fxPos = pos + getJoint(fxJoint, fxOffset);

    for (int32 i = 0; i < count; i++)
    {
        ItemObj::add(ITEM_BUBBLE, fxRoom, fxPos, 0);
    }
}

void ItemObj::fxRicochet(Room *fxRoom, const vec3i &fxPos, bool fxSound)
{
    ItemObj* ricochet = ItemObj::add(ITEM_RICOCHET, fxRoom, fxPos, 0);

    if (!ricochet)
        return;

    ricochet->timer = 4;
    ricochet->frameIndex = rand_draw() % (-level.models[ricochet->type].count);

    if (fxSound) {
        soundPlay(SND_RICOCHET, &ricochet->pos);
    }
}

void ItemObj::fxBlood(const vec3i &fxPos, int16 fxAngleY, int16 fxSpeed)
{
    ItemObj* blood = ItemObj::add(ITEM_BLOOD, room, fxPos, fxAngleY);
    
    if (!blood)
        return;

    blood->hSpeed = fxSpeed;
    blood->timer = 4;
    blood->flags |= ITEM_FLAG_ANIMATED;
}

void ItemObj::fxSmoke(const vec3i &fxPos)
{
    ItemObj* smoke = ItemObj::add(ITEM_SMOKE, room, fxPos, 0);
    
    if (!smoke)
        return;

    smoke->timer = 3;
    smoke->flags |= ITEM_FLAG_ANIMATED;
}

void ItemObj::fxSplash()
{
    vec3i fxPos = pos;
    fxPos.y = getWaterLevel();

    soundPlay(SND_SPLASH, &pos);    // retail's Splash (060156e8)


    // TODO TR3+
    for (int32 i = 0; i < 10; i++)
    {
        ItemObj* splash = ItemObj::add(ITEM_SPLASH, room, fxPos, int16(rand_draw() - ANGLE_90) << 1);
    
        if (!splash)
            return;

        splash->hSpeed = int16(rand_draw() >> 8);
        splash->flags |= ITEM_FLAG_ANIMATED;
    }
}

void ItemObj::updateRoom(int32 offset)
{
    Room* nextRoom = room->getRoom(pos.x, pos.y + offset, pos.z);
    const Sector* sector = gRoomSector;     // the new room's, where it's added below
        
    if (room != nextRoom)
    {
        room->remove(this);
        nextRoom->add(this);
    }

    roomFloor = sector->getFloor(pos.x, pos.y, pos.z);
}

bool ItemObj::isKeyHit(InputState state) const
{
    return (input & state) && !(extraL->lastInput & state);
}

vec3i ItemObj::getRelative(const vec3i &point) const
{
    matrixPush();

    Matrix &m = matrixGet();

    matrixSetIdentity();
    matrixRotateYXZ(angle.x, angle.y, angle.z);

    vec3i p;
    p.x = pos.x + (DP33(m.e00, m.e01, m.e02, point.x, point.y, point.z) >> FIXED_SHIFT);
    p.y = pos.y + (DP33(m.e10, m.e11, m.e12, point.x, point.y, point.z) >> FIXED_SHIFT);
    p.z = pos.z + (DP33(m.e20, m.e21, m.e22, point.x, point.y, point.z) >> FIXED_SHIFT);

    matrixPop();

    return p;
}

int32 ItemObj::getWaterLevel() const
{
    const Sector* sector = room->getWaterSector(pos.x, pos.z);

    return sector ? (sector->ceiling << 8) : WALL;
}

int32 ItemObj::getBridgeFloor(int32 x, int32 z) const
{
    if (type == ITEM_BRIDGE_FLAT)
        return pos.y;

    int32 h;
    if (angle.y == ANGLE_0) {
        h = 1024 - x;
    } else if (angle.y == ANGLE_180) {
        h = x;
    } else if (angle.y == ANGLE_90) {
        h = z;
    } else {
        h = 1024 - z;
    }

    h &= 1023;

    return pos.y + ((type == ITEM_BRIDGE_TILT_1) ? (h >> 2) : (h >> 1));
}

// A closed trapdoor covers its own sector and the one ahead of it (retail's
// OnTrapDoor, 0602fadc).
int32 ItemObj::getTrapDoorFloor(int32 x, int32 z) const
{
    int32 dx = (x >> 10) - (pos.x >> 10);
    int32 dz = (z >> 10) - (pos.z >> 10);

    if (((dx ==  0) && (dz ==  0)) ||
        ((dx ==  0) && (dz ==  1) && (angle.y ==  ANGLE_0))   ||
        ((dx ==  0) && (dz == -1) && (angle.y ==  ANGLE_180)) ||
        ((dx ==  1) && (dz ==  0) && (angle.y ==  ANGLE_90))  ||
        ((dx == -1) && (dz ==  0) && (angle.y == -ANGLE_90)))
    {
        return pos.y;
    }

    return WALL;
}

int32 ItemObj::getDrawBridgeFloor(int32 x, int32 z) const
{
    int32 dx = (pos.x >> 10) - (x >> 10);
    int32 dz = (pos.z >> 10) - (z >> 10);

    if (((dx == 0) && ((dz ==  1) || (dz ==  2)) && (angle.y ==  ANGLE_0))   ||
        ((dx == 0) && ((dz == -1) || (dz == -2)) && (angle.y ==  ANGLE_180)) ||
        ((dz == 0) && ((dx ==  1) || (dx ==  2)) && (angle.y ==  ANGLE_90))  ||
        ((dz == 0) && ((dx == -1) || (dx == -2)) && (angle.y == -ANGLE_90)))
    {
        return pos.y;
    }

    return WALL;
}

void ItemObj::getItemFloorCeiling(int32 x, int32 y, int32 z, int32* floor, int32* ceiling) const
{
    int32 h = WALL;

    switch (type)
    {
        case ITEM_TRAP_FLOOR:
        {
            if (state == 0 || state == 1) {
                h = pos.y - 512;
            }
            break;
        }
        case ITEM_DRAWBRIDGE:
        {
            if (state == 1) {
                h = getDrawBridgeFloor(x, z);
            }
            break;
        }
        case ITEM_BRIDGE_FLAT:
        case ITEM_BRIDGE_TILT_1:
        case ITEM_BRIDGE_TILT_2:
        {
            h = getBridgeFloor(x, z);
            break;
        }
        case ITEM_TRAP_DOOR_1:
        case ITEM_TRAP_DOOR_2:
        {
            if (state != 0)
                return;

            h = getTrapDoorFloor(x, z);

            if ((floor && (h >= *floor)) || (ceiling && (h <= *ceiling)))
                return;
        }
    }

    if (h == WALL)
        return;

    if (floor && (y <= h))
    {
        *floor = h;
    }

    if (ceiling && (y > h))
    {
        *ceiling = h + 256;
    }
}

vec3i ItemObj::getJoint(int32 jointIndex, const vec3i &offset) const
{
    const Model* model = level.models + type;

    const AnimFrame* frame = getFrame();

    const uint32* frameAngles = (uint32*)(frame->angles + 1);

    Matrix* oldMatrixPtr = gMatrixPtr;

    matrixPush();
    matrixSetIdentity();
    matrixRotateYXZ(angle.x, angle.y, angle.z);

    const ModelNode* node = level.nodes + model->nodeIndex;

    matrixFrame(&frame->pos, frameAngles);

    ASSERT(jointIndex < model->count);

    // an enemy's head and neck turns, as getSpheres (retail's GetJointAbsPosition)
    const int16* extraAngles = (type != ITEM_LARA && extra) ? (const int16*)extra : NULL;

    for (int32 i = 0; i < jointIndex; i++)
    {
        if (node->flags & 1) matrixPop();
        if (node->flags & 2) matrixPush();

        matrixFrame(&node->pos, ++frameAngles);

        if (extraAngles)
        {
            if (node->flags & NODE_FLAG_ROTY) matrixRotateY(*extraAngles++);
            if (node->flags & NODE_FLAG_ROTX) matrixRotateX(*extraAngles++);
            if (node->flags & NODE_FLAG_ROTZ) matrixRotateZ(*extraAngles++);
        }

        node++;
    }

    matrixTranslateRel(offset.x, offset.y, offset.z);

    Matrix &m = matrixGet();
    vec3i result = _vec3i(m.e03 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT),
                          m.e13 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT),
                          m.e23 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));

    gMatrixPtr = oldMatrixPtr;

    return result;
}

int32 ItemObj::getSpheres(Sphere* spheres, bool flag) const
{
    const Model* model = level.models + type;

    const AnimFrame* frame = getFrame();
    const uint32* frameAngles = (uint32*)(frame->angles + 1);

    const Mesh** meshPtr = level.meshes + model->start;

    int32 x, y, z;

    if (flag) {
        x = pos.x;
        y = pos.y;
        z = pos.z;
        matrixPush();
        matrixSetIdentity();
    } else {
        x = y = z = 0;
        matrixPush();
        matrixTranslateAbs(pos.x, pos.y, pos.z);
    }

    matrixRotateYXZ(angle.x, angle.y, angle.z);

    const ModelNode* node = level.nodes + model->nodeIndex;

    matrixFrame(&frame->pos, frameAngles);

    Sphere* sphere = spheres;

    matrixPush();
    {
        const Mesh* mesh = *meshPtr;
        matrixTranslateRel(mesh->center.x, mesh->center.y, mesh->center.z);
        Matrix &m = matrixGet();
        sphere->center.x = x + (m.e03 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
        sphere->center.y = y + (m.e13 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
        sphere->center.z = z + (m.e23 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
        sphere->radius = mesh->radius;
        sphere++;
        meshPtr++;
    }
    matrixPop();
    
    // an enemy's head and neck turns on the nodes flagged for them, in their
    // order, as its drawing takes them (retail's GetSpheres, from the
    // creature block). A creature with no AI slot (dead and done, or out of
    // slots) turns nothing, as TRX: retail reads its turns from address 0
    const int16* extraAngles = (type != ITEM_LARA && extra) ? (const int16*)extra : NULL;

    for (int32 i = 1; i < model->count; i++)
    {
        if (node->flags & 1) matrixPop();
        if (node->flags & 2) matrixPush();

        matrixFrame(&node->pos, ++frameAngles);

        if (extraAngles)
        {
            if (node->flags & NODE_FLAG_ROTY) matrixRotateY(*extraAngles++);
            if (node->flags & NODE_FLAG_ROTX) matrixRotateX(*extraAngles++);
            if (node->flags & NODE_FLAG_ROTZ) matrixRotateZ(*extraAngles++);
        }

        matrixPush();
        {
            const Mesh* mesh = *meshPtr;
            matrixTranslateRel(mesh->center.x, mesh->center.y, mesh->center.z);
            Matrix &m = matrixGet();
            sphere->center.x = x + (m.e03 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
            sphere->center.y = y + (m.e13 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
            sphere->center.z = z + (m.e23 >> (FIXED_SHIFT - MATRIX_FIXED_SHIFT));
            sphere->radius = mesh->radius;
            sphere++;
            meshPtr++;
        }
        matrixPop();

        node++;
    }

    matrixPop();

    return sphere - spheres;
}

#include "lara.h"
#include "enemy.h"
#include "object.h"

#ifdef __GNUC__
// ItemObj ctor is called on existing and pre-filled memory
#pragma GCC diagnostic ignored "-Wuninitialized"
#endif

ItemObj::ItemObj(Room* room) 
{
    angle.x     = 0;
    angle.z     = 0;
    vSpeed      = 0;
    hSpeed      = 0;
    nextItem    = NULL;
    nextActive  = NULL;
    animIndex   = level.models[type].animIndex;
    frameIndex  = level.anims[animIndex].frameBegin;
    state       = uint8(level.anims[animIndex].state);
    nextState   = 0;        // none, as retail's InitialiseItem (required_anim_state)
    goalState   = state;
    extra       = NULL;
    health      = NOT_ENEMY;
    timer       = 0;    // as retail's InitialiseItem: the slot's item of the last level may have left one
    headOffset  = 0;    // a flame emitter's flame, lava's stop (retail's data, cleared there too)
    aggression  = 0;    // a lightning's strike on, as retail's InitialiseLightning (onstate)
    hitMask     = 0;
    visibleMask = 0xFFFFFFFF;

    flags &= (ITEM_FLAG_ONCE | ITEM_FLAG_MASK);

    if ((type == ITEM_BRIDGE_FLAT)   || 
        (type == ITEM_BRIDGE_TILT_1) || 
        (type == ITEM_BRIDGE_TILT_2) ||
        (type == ITEM_TRAP_FLOOR))
    {
        // no collision
    } else {
        flags |= ITEM_FLAG_COLLISION;
    }

    if (flags & ITEM_FLAG_ONCE) // once -> invisible
    {
        flags &= ~ITEM_FLAG_ONCE;
        flags |= ITEM_FLAG_STATUS_INVISIBLE;
    }

    if ((flags & ITEM_FLAG_MASK) == ITEM_FLAG_MASK) // full set of mask -> reverse
    {
        flags &= ~ITEM_FLAG_MASK;
        flags |= ITEM_FLAG_REVERSE;
        activate();
    }

    ASSERT(type <= ITEM_MAX);

    ASSERT(room);

    room->add(this);

    // the floor under it, as retail's InitialiseItem takes item->floor: a
    // creature's first step follows it
    roomFloor = room->getSector(pos.x, pos.z)->getFloor(pos.x, pos.y, pos.z);
}

#ifdef __GNUC__
#pragma GCC diagnostic warning "-Wuninitialized"
#endif

void ItemObj::update()
{
    //
}

// Whether the solid floor an item stands over hides it whole: the camera under that floor, and every line from it
// to the item through floor that is rock. The renderer's order can't tell: a ledge's underside sorts by its farthest
// corner, so what stands on it was drawn over it, and a ceiling on VDP2 (saturn/planes.txt) lies behind all that's
// drawn. A slope counts from its lowest corner. Yes only where it's sure: not over a trapdoor or an opening's edge.
#define ITEM_SIGHT __attribute__((noinline, section(".itemsight")))     // after all the other code (saturn.ld)

#ifdef DEPTH_STUDY
int32 gFloorShows;  // a test: set, nothing is left out; the items left out counted after it
int32 gFloorHid;
#endif

// Where a sector's floor is rock right across: its height, a slope's at its lowest corner.
ITEM_SIGHT static int32 floorRock(const Sector* s)
{
    int32 floor = s->floor << 8;
    if (s->floorIndex)
    {
        const FloorData* fd = level.floors + s->floorIndex;
        if (FD_FLOOR_TYPE(fd[0]) == FLOOR_TYPE_FLOOR) {
            floor += (abs(FD_SLANT_X(fd[1])) + abs(FD_SLANT_Z(fd[1]))) << 8;
        }
    }
    return floor;
}

// Asked only of an item with its foot above the camera.
ITEM_SIGHT static bool floorHides(const ItemObj* item)
{
#ifdef DEPTH_STUDY
    if (*(volatile int32*)(uintptr_t(&gFloorShows) | 0x20000000))
        return false;
#endif
    const vec3i &cam = gCameraViewPos;
    if (item->angle.x || item->angle.z)
        return false;
    // its own sector first: most of what isn't hidden stops here
    const RoomInfo* info = item->room->info;
    const Sector* sectors = item->room->data.sectors;
    const int32 rx = info->x << 8, rz = info->z << 8;
    const Sector* own = sectors + ((item->pos.x - rx) >> 10) * info->zSectors + ((item->pos.z - rz) >> 10);
    const int32 floor = floorRock(own);
    if (own->roomBelow != NO_ROOM || cam.y <= floor || item->pos.y > floor)
        return false;

    int32 across, top;
    bool set = false;   // set in a wall, as doors and keyholes are: a room behind the wall can show it
    if (level.models[item->type].count > 0)
    {
        set = item->type > ITEM_ADAM;
        const AABBs &box = item->getBoundingBox(false);
        across = X_MAX(X_MAX(-box.minX, box.maxX), X_MAX(-box.minZ, box.maxZ));
        across += across >> 1;      // turned any way
        top = box.minY;
    }
    else
    {
        const Sprite* sprite = level.sprites + level.models[item->type].start + item->frameIndex;
        across = X_MAX(-sprite->l, sprite->r);
        top = sprite->t;
    }
    // less two lines of the frame: where no more than that would show, a thing half behind a ledge is better not drawn
    // than drawn over it
    top = floor - item->pos.y - top - (X_MAX(abs(cam.x - item->pos.x), abs(cam.z - item->pos.z)) >> 7);
    if (top < 0) {
        top = 0;
    }

    // where the lines to its top cross the floor: that much of the way to the camera; those to the rest of it
    // cross between there and right under it
    const int32 way = (top << 12) / (top + cam.y - floor);
    int32 x0 = item->pos.x - across, x1 = item->pos.x + across;
    int32 z0 = item->pos.z - across, z1 = item->pos.z + across;
    x0 = X_MIN(x0, x0 + ((cam.x - x0) * way >> 12));
    x1 = X_MAX(x1, x1 + ((cam.x - x1) * way >> 12));
    z0 = X_MIN(z0, z0 + ((cam.z - z0) * way >> 12));
    z1 = X_MAX(z1, z1 + ((cam.z - z1) * way >> 12));

    const int32 sx0 = (x0 - rx) >> 10, sx1 = (x1 - rx) >> 10, sz0 = (z0 - rz) >> 10, sz1 = (z1 - rz) >> 10;
    if (sx0 < 0 || sz0 < 0 || sx1 >= info->xSectors || sz1 >= info->zSectors || (sx1 - sx0 + 1) * (sz1 - sz0 + 1) > 12)
        return false;
    for (int32 sx = sx0; sx <= sx1; sx++)
    {
        for (int32 sz = sz0; sz <= sz1; sz++)
        {
            const Sector* s = sectors + sx * info->zSectors + sz;
            if (s->floorIndex)
            {
                if (Room* next = s->getNextRoom()) {
                    s = next->getSector(rx + (sx << 10) + 512, rz + (sz << 10) + 512);
                }
            }
            if (s->roomBelow != NO_ROOM || floorRock(s) > floor || (set && s->floor == NO_FLOOR))
                return false;
        }
    }
#ifdef DEPTH_STUDY
    gFloorHid++;
#endif
    return true;
}

ITEM_SIGHT static void drawModelSeen(const ItemObj* item)
{
    if (gCameraViewPos.y <= item->pos.y || !floorHides(item)) {
        drawModel(item);
    }
}

#ifdef __SATURN__
void renderPickupNear(const ItemObj* item);     // saturn/render.cpp
#endif

ITEM_SIGHT static void drawSpriteSeen(const ItemObj* item)
{
    if (gCameraViewPos.y <= item->pos.y || !floorHides(item)) {
        drawSprite(item);
#ifdef __SATURN__
        if (item->type >= ITEM_PISTOLS && item->type <= ITEM_SCION_HOLDER) {
            renderPickupNear(item);
        }
#endif
    }
}

void ItemObj::draw()
{
    if (level.models[type].count > 0) {
        drawModelSeen(this);
    } else {
        drawSpriteSeen(this);
    }
}

struct ItemSave {
    int16 x;
    int16 y;
    int16 z; 
    int16 ax;
    int16 ay;
    uint16 animIndex;
    uint16 frameIndex;
    uint16 flags;
    uint16 timer;
    uint8 state;
    uint8 nextState;
    uint8 goalState;
    uint8 roomIndex;
};

uint8* ItemObj::save(uint8* data)
{
    ItemSave* sg = (ItemSave*)data;

    sg->x          = pos.x - (room->info->x << 8);
    sg->y          = pos.y - (room->info->yTop);
    sg->z          = pos.z - (room->info->z << 8);
    sg->ax         = angle.x;
    sg->ay         = angle.y;
    sg->animIndex  = animIndex;
    sg->frameIndex = frameIndex;
    sg->flags      = flags;
    sg->timer      = timer;
    sg->state      = state;
    sg->nextState  = nextState;
    sg->goalState  = goalState;
    sg->roomIndex  = room - rooms;

    return data + sizeof(ItemSave);
}

uint8* ItemObj::load(uint8* data)
{
    ItemSave* sg = (ItemSave*)data;

    if (room) {
        room->remove(this);
    }

    room = rooms + sg->roomIndex;
    room->add(this);

    pos.x       = sg->x + (room->info->x << 8);
    pos.y       = sg->y + (room->info->yTop);
    pos.z       = sg->z + (room->info->z << 8);
    angle.x     = sg->ax;
    angle.y     = sg->ay;
    animIndex   = sg->animIndex;
    frameIndex  = sg->frameIndex;
    flags       = sg->flags;
    timer       = sg->timer;
    state       = sg->state;
    nextState   = sg->nextState;
    goalState   = sg->goalState;

    return data + sizeof(ItemSave);
}

void ItemObj::collide(Lara* lara, CollisionInfo* cinfo)
{
    // empty
}

uint32 ItemObj::collideSpheres(Lara* lara) const
{
#ifdef FAST_HITMASK
    if (type != ITEM_TRAP_SWING_BLADE)
        return 0xFFFFFFFF;
#endif

    Sphere *a = gSpheres[0];
    Sphere *b = gSpheres[1];

    int32 aCount = getSpheres(a, true);
    int32 bCount = lara->getSpheres(b, true);

    uint32 mask = 0;

    for (int32 i = 0; i < aCount; i++)
    {
        if (a[i].radius <= 0)
            continue;

        for (int32 j = 0; j < bCount; j++)
        {
            if (b[j].radius <= 0)
                continue;

            vec3i d = b[j].center - a[i].center;
            int32 r = b[j].radius + a[i].radius;

            if (X_SQR(d.x) + X_SQR(d.y) + X_SQR(d.z) < X_SQR(r))
            {
                mask |= (1 << i);
            }
        }
    }

    return mask;
}

bool ItemObj::collideBounds(Lara* lara, CollisionInfo* cinfo) const
{
    const AABBs &a = getBoundingBox(false);
    const AABBs &b = lara->getBoundingBox(false);

    int32 dy = lara->pos.y - pos.y;

    if ((a.maxY - b.minY <= dy) ||
        (a.minY - b.maxY >= dy))
        return false;

    int32 dx = lara->pos.x - pos.x;
    int32 dz = lara->pos.z - pos.z;

    int32 s, c;
    sincos(angle.y, s, c);

    int32 px = X_ROTX(dx, dz, s, c);
    int32 pz = X_ROTY(dx, dz, s, c);

    int32 r = cinfo->radius;

    return (px >= a.minX - r) &&
           (px <= a.maxX + r) &&
           (pz >= a.minZ - r) &&
           (pz <= a.maxZ + r);
}

// retail's ItemPushLara (0600edf8): Lara out of the item's box (grown by
// her radius for a big push), staggered if asked, then collided where she is
void ItemObj::collidePush(Lara* lara, CollisionInfo* cinfo, bool enemyHit, bool bigPush) const
{
    int32 dx = lara->pos.x - pos.x;
    int32 dz = lara->pos.z - pos.z;

    int32 s, c;
    sincos(angle.y, s, c);

    int32 px = X_ROTX(dx, dz, s, c);
    int32 pz = X_ROTY(dx, dz, s, c);

    const AABBs &box = getBoundingBox(false);
    int32 r = bigPush ? cinfo->radius : 0;
    int32 minX = box.minX - r;
    int32 maxX = box.maxX + r;
    int32 minZ = box.minZ - r;
    int32 maxZ = box.maxZ + r;

    if ((px < minX) || (px > maxX) || (pz < minZ) || (pz > maxZ))
        return;

    enemyHit = enemyHit && cinfo->enemyHit;

    int32 ax = px - minX;
    int32 bx = maxX - px;
    int32 az = pz - minZ;
    int32 bz = maxZ - pz;

    if (ax <= bx && ax <= az && ax <= bz) {
        px -= ax;
    } else if (bx <= ax && bx <= az && bx <= bz) {
        px += bx;
    } else if (bz <= ax && bz <= bx && bz <= az) {
        pz += bz;
    } else {
        pz -= az;
    }

    s = -s;

    lara->pos.x = pos.x + X_ROTX(px, pz, s, c);
    lara->pos.z = pos.z + X_ROTY(px, pz, s, c);

    if (enemyHit)
    {
        int32 cx = (minX + maxX) / 2; // @DIV (retail halves toward zero)
        int32 cz = (minZ + maxZ) / 2; // @DIV
        dx -= X_ROTX(cx, cz, s, c);
        dz -= X_ROTY(cx, cz, s, c);
        lara->animHit(dx, dz, 0);
    }

    int32 tmpAngle = cinfo->angle;

    cinfo->gapPos = -WALL;
    cinfo->gapNeg = -LARA_STEP_HEIGHT;
    cinfo->gapCeiling = 0;

    cinfo->setAngle(phd_atan(lara->pos.z - cinfo->pos.z, lara->pos.x - cinfo->pos.x));

    lara->collideRoom(LARA_HEIGHT, 0);

    cinfo->setAngle(tmpAngle);

    if (cinfo->type != CT_NONE) {
        lara->pos.x = cinfo->pos.x;
        lara->pos.z = cinfo->pos.z;
    } else {
        cinfo->pos = lara->pos;
        lara->updateRoom(-10);
    }
}

void ItemObj::collideRoom(int32 height, int32 yOffset) const
{
    cinfo.type = CT_NONE;
    cinfo.offset = _vec3i(0, 0, 0);

    vec3i p = pos;
    p.y += yOffset;

    int32 y = p.y - height;

    int32 cy = y - 160;

    int32 floor, ceiling;

    Room* nextRoom = room;

    #define CHECK_HEIGHT(v) {\
        nextRoom = nextRoom->getRoom(v.x, cy, v.z);\
        const Sector* sector = gRoomSector;\
        floor = sector->getFloor(v.x, cy, v.z);\
        if (floor != WALL) floor -= p.y;\
        ceiling = sector->getCeilingToo(v.x, cy, v.z);\
        if (ceiling != WALL) ceiling -= y;\
    }

// middle
    CHECK_HEIGHT(p);

    cinfo.trigger = gLastFloorData;
    // a floor more than 512 below her has no tilt (retail's GetTiltType, 0600e8f0): on a shut trapdoor the shaft's
    // floor isn't what she stands on
    if (pos.y + 512 < (gFloorSector->floor << 8)) {
        cinfo.slantX = 0;
        cinfo.slantZ = 0;
    } else {
        cinfo.slantX = FD_SLANT_X(gLastFloorSlant);
        cinfo.slantZ = FD_SLANT_Z(gLastFloorSlant);
    }

    cinfo.setSide(CollisionInfo::ST_MIDDLE, floor, ceiling);

    vec3i f, l, r;
    int32 R = cinfo.radius;

    int32 s, c;
    sincos(cinfo.angle, s, c);

    switch (cinfo.quadrant) {
        case 0 : {
            f = _vec3i((R * s) >> FIXED_SHIFT, 0, R);
            l = _vec3i(-R, 0,  R);
            r = _vec3i( R, 0,  R);
            break;
        }
        case 1 : {
            f = _vec3i( R, 0, (R * c) >> FIXED_SHIFT);
            l = _vec3i( R, 0,  R);
            r = _vec3i( R, 0, -R);
            break;
        }
        case 2 : {
            f = _vec3i((R * s) >> FIXED_SHIFT, 0, -R);
            l = _vec3i( R, 0, -R);
            r = _vec3i(-R, 0, -R);
            break;
        }
        case 3 : {
            f = _vec3i(-R, 0, (R * c) >> FIXED_SHIFT);
            l = _vec3i(-R, 0, -R);
            r = _vec3i(-R, 0,  R);
            break;
        }
        default : {
            f.x = f.y = f.z = 0;
            l.x = l.y = l.z = 0;
            r.x = r.y = r.z = 0;
            ASSERT(false);
        }
    }

    f += p;
    l += p;
    r += p;

    vec3i delta;
    delta.x = cinfo.pos.x - p.x;
    delta.y = cinfo.pos.y - p.y;
    delta.z = cinfo.pos.z - p.z;

// front
    CHECK_HEIGHT(f);
    cinfo.setSide(CollisionInfo::ST_FRONT, floor, ceiling);

// left
    CHECK_HEIGHT(l);
    cinfo.setSide(CollisionInfo::ST_LEFT, floor, ceiling);

// right
    CHECK_HEIGHT(r);
    cinfo.setSide(CollisionInfo::ST_RIGHT, floor, ceiling);

// static objects
#ifdef FLY_TEST
    if (!FLY_PASS)
#endif
    room->collideStatic(cinfo, p, height);

// check middle
    if (cinfo.m.floor == WALL)
    {
        cinfo.offset = delta;
        cinfo.type   = CT_FRONT;
        return;
    }

    if (cinfo.m.floor <= cinfo.m.ceiling)
    {
        cinfo.offset = delta;
        cinfo.type   = CT_FLOOR_CEILING;
        return;
    }

    if (cinfo.m.ceiling >= 0)
    {
        cinfo.offset.y = cinfo.m.ceiling;
        cinfo.type     = CT_CEILING;
    }

// front
    if (cinfo.f.floor > cinfo.gapPos || 
        cinfo.f.floor < cinfo.gapNeg ||
        cinfo.f.ceiling > cinfo.gapCeiling)
    {
        if (cinfo.quadrant & 1)
        {
            cinfo.offset.x = alignOffset(f.x, p.x);
            cinfo.offset.z = delta.z;
        } else {
            cinfo.offset.x = delta.x;
            cinfo.offset.z = alignOffset(f.z, p.z);
        }

        cinfo.type = CT_FRONT;
        return;
    }

// front ceiling
    if (cinfo.f.ceiling >= cinfo.gapCeiling)
    {
        cinfo.offset = delta;
        cinfo.type   = CT_FRONT_CEILING;
        return;
    }

// left
    if (cinfo.l.floor > cinfo.gapPos || cinfo.l.floor < cinfo.gapNeg)
    {
        if (cinfo.quadrant & 1) {
            cinfo.offset.z = alignOffset(l.z, f.z);
        } else {
            cinfo.offset.x = alignOffset(l.x, f.x);
        }
        cinfo.type = CT_LEFT;
        return;
    }

// right
    if (cinfo.r.floor > cinfo.gapPos || cinfo.r.floor < cinfo.gapNeg)
    {
        if (cinfo.quadrant & 1) {
            cinfo.offset.z = alignOffset(r.z, f.z);
        } else {
            cinfo.offset.x = alignOffset(r.x, f.x);
        }
        cinfo.type = CT_RIGHT;
        return;
    }
}

uint32 ItemObj::updateHitMask(Lara* lara, CollisionInfo* cinfo)
{
    hitMask = 0;

    if (!collideBounds(lara, cinfo)) // check bound box intersection
        return false;

    hitMask = collideSpheres(lara); // get hitMask = spheres collision mask

    return hitMask;
}

void ItemObj::meshSwap(ItemType type, uint32 mask)
{
    int32 start = level.models[type].start;

    for (int32 i = 0; i < JOINT_MAX && mask; i++, mask >>= 1)
    {
        if (mask & 1) {
            extraL->meshes[i] = start + i;
        }
    }
}

// The item's own object; in the bonus game a creature has twice its hit
// points (retail's InitialiseItem doubles every item's before its own
// initialise, which puts Lara's back to 1000). Not in an attract demo: its recorded
// input knows the wolves of the first game (retail doubles them there too, and
// its demos go wrong; TRX leaves them).
ItemObj* ItemObj::init(Room* room)
{
    ItemObj* item = create(room);
    if (gProgress.bonus && !gDemo && item->health > 0 && type != ITEM_LARA) {
        item->health *= 2;
    }
    return item;
}

ItemObj* ItemObj::create(Room* room)
{
    #define INIT_ITEM(type, className) case ITEM_##type : return new (this) className(room)

    switch (type)
    {
        INIT_ITEM( LARA                  , Lara );
        INIT_ITEM( DOPPELGANGER          , Doppelganger );
        INIT_ITEM( WOLF                  , Wolf );
        INIT_ITEM( BEAR                  , Bear );
        INIT_ITEM( BAT                   , Bat );
        INIT_ITEM( CROCODILE_LAND        , Crocodile );
        INIT_ITEM( CROCODILE_WATER       , Crocodile );
        INIT_ITEM( LION_MALE             , Lion );
        INIT_ITEM( LION_FEMALE           , Lion );
        INIT_ITEM( PUMA                  , Lion );
        INIT_ITEM( GORILLA               , Gorilla );
        INIT_ITEM( RAT_LAND              , Rat );
        INIT_ITEM( RAT_WATER             , Rat );
        INIT_ITEM( REX                   , Rex );
        INIT_ITEM( RAPTOR                , Raptor );
        INIT_ITEM( MUTANT_1              , Mutant );
        INIT_ITEM( MUTANT_2              , Mutant );
        INIT_ITEM( MUTANT_3              , Mutant );
        INIT_ITEM( CENTAUR               , Centaur );
        INIT_ITEM( MUMMY                 , Mummy );
        // INIT_ITEM( UNUSED_1              , ??? );
        // INIT_ITEM( UNUSED_2              , ??? );
        INIT_ITEM( LARSON                , Larson );
        INIT_ITEM( PIERRE                , Pierre );
        // INIT_ITEM( SKATEBOARD            , ??? );
        INIT_ITEM( SKATER                , Skater );
        INIT_ITEM( COWBOY                , Cowboy );
        INIT_ITEM( MR_T                  , MrT );
        INIT_ITEM( NATLA                 , Natla );
        INIT_ITEM( ADAM                  , Adam );
        INIT_ITEM( TRAP_FLOOR            , TrapFloor );
        INIT_ITEM( TRAP_SWING_BLADE      , TrapSwingBlade );
        INIT_ITEM( TRAP_SPIKES           , TrapSpikes );
        INIT_ITEM( TRAP_BOULDER          , TrapBoulder );
        INIT_ITEM( DART                  , Dart );
        INIT_ITEM( TRAP_DART_EMITTER     , TrapDartEmitter );
        INIT_ITEM( DRAWBRIDGE            , Drawbridge );
        INIT_ITEM( TRAP_SLAM             , TrapSlam );
        INIT_ITEM( TRAP_SWORD            , TrapSword );
        INIT_ITEM( HAMMER_HANDLE         , HammerHandle );
        INIT_ITEM( HAMMER_BLOCK          , HammerBlock );
        INIT_ITEM( LIGHTNING             , Lightning );
        INIT_ITEM( MOVING_OBJECT         , MovingObject );
        INIT_ITEM( BLOCK_1               , Block );
        INIT_ITEM( BLOCK_2               , Block );
        INIT_ITEM( BLOCK_3               , Block );
        INIT_ITEM( BLOCK_4               , Block );
        INIT_ITEM( MOVING_BLOCK          , MovingBlock );
        INIT_ITEM( TRAP_CEILING          , TrapCeiling );
        // INIT_ITEM( TRAP_FLOOR_LOD        , ??? );
        INIT_ITEM( SWITCH                , Switch );
        INIT_ITEM( SWITCH_WATER          , SwitchWater );
        INIT_ITEM( DOOR_1                , Door );
        INIT_ITEM( DOOR_2                , Door );
        INIT_ITEM( DOOR_3                , Door );
        INIT_ITEM( DOOR_4                , Door );
        INIT_ITEM( DOOR_5                , Door );
        INIT_ITEM( DOOR_6                , Door );
        INIT_ITEM( DOOR_7                , Door );
        INIT_ITEM( DOOR_8                , Door );
        INIT_ITEM( TRAP_DOOR_1           , TrapDoor );
        INIT_ITEM( TRAP_DOOR_2           , TrapDoor );
        // INIT_ITEM( TRAP_DOOR_LOD         , ??? );
        // INIT_ITEM( BRIDGE_FLAT           , ??? );
        // INIT_ITEM( BRIDGE_TILT_1         , ??? );
        // INIT_ITEM( BRIDGE_TILT_2         , ??? );
        // INIT_ITEM( INV_PASSPORT          , ??? );
        // INIT_ITEM( INV_COMPASS           , ??? );
        // INIT_ITEM( INV_HOME              , ??? );
        INIT_ITEM( GEARS_1               , Gears );
        INIT_ITEM( GEARS_2               , Gears );
        INIT_ITEM( GEARS_3               , Gears );
        INIT_ITEM( CUT_1                 , CinematicObject );
        INIT_ITEM( CUT_2                 , CinematicObject );
        INIT_ITEM( CUT_3                 , CinematicObject );
        INIT_ITEM( CUT_4                 , CinematicObject );
        // INIT_ITEM( INV_PASSPORT_CLOSED   , ??? );
        // INIT_ITEM( INV_MAP               , ??? );
        INIT_ITEM( CRYSTAL               , Crystal );
        INIT_ITEM( PISTOLS               , Pickup );
        INIT_ITEM( SHOTGUN               , Pickup );
        INIT_ITEM( MAGNUMS               , Pickup );
        INIT_ITEM( UZIS                  , Pickup );
        INIT_ITEM( AMMO_PISTOLS          , Pickup );
        INIT_ITEM( AMMO_SHOTGUN          , Pickup );
        INIT_ITEM( AMMO_MAGNUMS          , Pickup );
        INIT_ITEM( AMMO_UZIS             , Pickup );
        INIT_ITEM( EXPLOSIVE             , Pickup );
        INIT_ITEM( MEDIKIT_SMALL         , Pickup );
        INIT_ITEM( MEDIKIT_BIG           , Pickup );
        // INIT_ITEM( INV_DETAIL            , ??? );
        // INIT_ITEM( INV_SOUND             , ??? );
        // INIT_ITEM( INV_CONTROLS          , ??? );
        // INIT_ITEM( INV_GAMMA             , ??? );
        // INIT_ITEM( INV_PISTOLS           , ??? );
        // INIT_ITEM( INV_SHOTGUN           , ??? );
        // INIT_ITEM( INV_MAGNUMS           , ??? );
        // INIT_ITEM( INV_UZIS              , ??? );
        // INIT_ITEM( INV_AMMO_PISTOLS      , ??? );
        // INIT_ITEM( INV_AMMO_SHOTGUN      , ??? );
        // INIT_ITEM( INV_AMMO_MAGNUMS      , ??? );
        // INIT_ITEM( INV_AMMO_UZIS         , ??? );
        // INIT_ITEM( INV_EXPLOSIVE         , ??? );
        // INIT_ITEM( INV_MEDIKIT_SMALL     , ??? );
        // INIT_ITEM( INV_MEDIKIT_BIG       , ??? );
        INIT_ITEM( PUZZLE_1              , Pickup );
        INIT_ITEM( PUZZLE_2              , Pickup );
        INIT_ITEM( PUZZLE_3              , Pickup );
        INIT_ITEM( PUZZLE_4              , Pickup );
        // INIT_ITEM( INV_PUZZLE_1          , ??? );
        // INIT_ITEM( INV_PUZZLE_2          , ??? );
        // INIT_ITEM( INV_PUZZLE_3          , ??? );
        // INIT_ITEM( INV_PUZZLE_4          , ??? );
        INIT_ITEM( PUZZLEHOLE_1          , PuzzleHole );
        INIT_ITEM( PUZZLEHOLE_2          , PuzzleHole );
        INIT_ITEM( PUZZLEHOLE_3          , PuzzleHole );
        INIT_ITEM( PUZZLEHOLE_4          , PuzzleHole );
        // INIT_ITEM( PUZZLE_DONE_1         , ??? );
        // INIT_ITEM( PUZZLE_DONE_2         , ??? );
        // INIT_ITEM( PUZZLE_DONE_3         , ??? );
        // INIT_ITEM( PUZZLE_DONE_4         , ??? );
        INIT_ITEM( LEADBAR               , Pickup );
        // INIT_ITEM( INV_LEADBAR           , ??? );
        INIT_ITEM( MIDAS_HAND            , MidasHand );
        INIT_ITEM( KEY_ITEM_1            , Pickup );
        INIT_ITEM( KEY_ITEM_2            , Pickup );
        INIT_ITEM( KEY_ITEM_3            , Pickup );
        INIT_ITEM( KEY_ITEM_4            , Pickup );
        // INIT_ITEM( INV_KEY_ITEM_1        , ??? );
        // INIT_ITEM( INV_KEY_ITEM_2        , ??? );
        // INIT_ITEM( INV_KEY_ITEM_3        , ??? );
        // INIT_ITEM( INV_KEY_ITEM_4        , ??? );
        INIT_ITEM( KEYHOLE_1             , KeyHole );
        INIT_ITEM( KEYHOLE_2             , KeyHole );
        INIT_ITEM( KEYHOLE_3             , KeyHole );
        INIT_ITEM( KEYHOLE_4             , KeyHole );
        // INIT_ITEM( UNUSED_4              , ??? );
        // INIT_ITEM( UNUSED_5              , ??? );
        INIT_ITEM( SCION_PICKUP_QUALOPEC , Pickup );
        INIT_ITEM( SCION_PICKUP_DROP     , Pickup );
        INIT_ITEM( SCION_TARGET          , Scion3 );
        INIT_ITEM( SCION_PICKUP_HOLDER   , Pickup );
        INIT_ITEM( SCION_HOLDER          , ScionHolder );
        // INIT_ITEM( UNUSED_6              , ??? );
        // INIT_ITEM( UNUSED_7              , ??? );
        // INIT_ITEM( INV_SCION             , ??? );
        INIT_ITEM( EXPLOSION             , SpriteEffect );
        // INIT_ITEM( UNUSED_8              , ??? );
        INIT_ITEM( SPLASH                , SpriteEffect );
        // INIT_ITEM( UNUSED_9              , ??? );
        INIT_ITEM( BUBBLE                , Bubble );
        // INIT_ITEM( UNUSED_10             , ??? );
        // INIT_ITEM( UNUSED_11             , ??? );
        INIT_ITEM( BLOOD                 , SpriteEffect );
        // INIT_ITEM( UNUSED_12             , ??? );
        INIT_ITEM( SMOKE                 , SpriteEffect );
        INIT_ITEM( CENTAUR_STATUE        , CentaurStatue );
        INIT_ITEM( CABIN                 , Cabin );
        INIT_ITEM( MUTANT_EGG_SMALL      , MutantEgg );
        INIT_ITEM( RICOCHET              , SpriteEffect );
        INIT_ITEM( SPARKLES              , SpriteEffect );
        // INIT_ITEM( UNUSED_13             , ??? );
        // INIT_ITEM( UNUSED_14             , ??? );
        INIT_ITEM( MUZZLE_FLASH          , GunFlash );
        INIT_ITEM( VIEW_TARGET           , ViewTarget );
        INIT_ITEM( WATERFALL             , Waterfall );
        // INIT_ITEM( NATLA_BULLET          , ??? );
        INIT_ITEM( MUTANT_BULLET         , Missile );
        INIT_ITEM( CENTAUR_BULLET        , Missile );
        INIT_ITEM( BODY_PART             , BodyPart );
        // INIT_ITEM( UNUSED_16             , ??? );
                INIT_ITEM( LAVA_PARTICLE         , LavaParticle );
        INIT_ITEM( LAVA_EMITTER          , LavaEmitter );
        INIT_ITEM( FLAME                 , Flame );
        INIT_ITEM( FLAME_EMITTER         , FlameEmitter );
        INIT_ITEM( TRAP_LAVA             , TrapLava );
        INIT_ITEM( MUTANT_EGG_BIG        , MutantEgg );
        INIT_ITEM( BOAT                  , Boat );
        INIT_ITEM( EARTHQUAKE            , Earthquake );
        // INIT_ITEM( UNUSED_17             , ??? );
        // INIT_ITEM( UNUSED_18             , ??? );
        // INIT_ITEM( UNUSED_19             , ??? );
        // INIT_ITEM( UNUSED_20             , ??? );
        // INIT_ITEM( UNUSED_21             , ??? );
        // INIT_ITEM( LARA_BRAID            , ??? );
        // INIT_ITEM( GLYPHS                , ??? );
    }

    return new (this) ItemObj(room);
}

#endif
