// Even motion on a PAL Saturn: see tween.h.
#ifdef PAL_BLEND
#include "types.h"
#include "common.h"
#include "system.h"
#include "tween.h"

extern Lara* players[MAX_PLAYERS];

#define TWEEN_CODE  __attribute__((noinline, section(".itemsight")))
#define CUT_PLACE   640     // what goes further in a tick is put there, not moved: drawn where it is
#define CUT_ANGLE   0x1800
#define CUT_ANIM    180     // a new animation with a move of its own (a climb's end): place and pose go together

struct TweenNote
{
    vec3i pos;
    vec3s angle;
    uint16 anim, frame;
    uint16 tick;            // the note's: an older one is of an item that hasn't moved since
};

bool gTweenOn;
static TweenNote* gNotes;
static uint16 gNoteTick;
static int32 gFifths = 5;
static struct { vec3s head, torso, armR, armL; } gLaraNote;
static struct { vec3i pos; int16 angleX, angleY; Room* room; } gViewNote;
static struct { Location view; vec3s angle; int32 shift; bool held; } gViewOwn;

static inline int32 between(int32 a, int32 b)
{
    return a + (b - a) * gFifths / 5;
}

static inline int16 turned(int16 a, int16 b)
{
    const int32 d = int16(b - a);
    return abs(d) > CUT_ANGLE ? b : int16(a + d * gFifths / 5);
}

static void turn(vec3s &out, const vec3s &a, const vec3s &b)
{
    out.x = turned(a.x, b.x);
    out.y = turned(a.y, b.y);
    out.z = turned(a.z, b.z);
}

static int32 farthest(const vec3i &a, const vec3i &b)
{
    return X_MAX(X_MAX(abs(a.x - b.x), abs(a.y - b.y)), abs(a.z - b.z));
}

TWEEN_CODE void tweenLevel()
{
    gNotes = gPal ? (TweenNote*)osLowAlloc(MAX_ITEMS * sizeof(TweenNote)) : nullptr;
    if (gNotes) {
        memset(gNotes, 0, MAX_ITEMS * sizeof(TweenNote));
    }
    gNoteTick = 0;
    gTweenOn = false;
    gFifths = 5;
    gViewOwn.held = false;
}

TWEEN_CODE void tweenSet(int32 fifths)
{
    gFifths = X_CLAMP(fifths, 0, 5);
}

TWEEN_CODE void tweenBegin()
{
    gTweenOn = false;
    if (!gViewOwn.held)
        return;
    gViewOwn.held = false;
    Camera &camera = playersExtra[0].camera;
    camera.view = gViewOwn.view;
    camera.angle = gViewOwn.angle;
    camera.shift = gViewOwn.shift;
}

static void noteItem(const ItemObj* item)
{
    TweenNote &n = gNotes[item - items];
    n.pos = item->pos;
    n.angle = item->angle;
    n.anim = item->animIndex;
    n.frame = item->frameIndex;
    n.tick = gNoteTick;
}

TWEEN_CODE void tweenNote()
{
    if (!gNotes || !players[0])
        return;
    if (!++gNoteTick) {
        gNoteTick = 1;
    }
    for (const ItemObj* item = ItemObj::sFirstActive; item; item = item->nextActive) {
        noteItem(item);
    }
    const ItemObj* lara = (const ItemObj*)(const void*)players[0];
    noteItem(lara);
    const ExtraInfoLara &extra = *lara->extraL;
    gLaraNote.head = extra.head.angle;
    gLaraNote.torso = extra.torso.angle;
    gLaraNote.armR = extra.armR.angle;
    gLaraNote.armL = extra.armL.angle;
    const Camera &camera = extra.camera;
    gViewNote.pos = camera.view.pos;
    gViewNote.pos.y += camera.shift;
    gViewNote.angleX = camera.angle.x;
    gViewNote.angleY = camera.angle.y;
    gViewNote.room = camera.view.room;
}

TWEEN_CODE void tweenView()
{
    if (!gNotes || gFifths == 5 || !players[0])
        return;
    gTweenOn = true;
    Camera &camera = playersExtra[0].camera;
    if (camera.mode == CAMERA_MODE_CUTSCENE)
        return;
    vec3i to = camera.view.pos;
    to.y += camera.shift;
    if (farthest(gViewNote.pos, to) > CUT_PLACE || abs(int16(camera.angle.y - gViewNote.angleY)) > CUT_ANGLE)
        return;     // a cut
    gViewOwn.view = camera.view;
    gViewOwn.angle = camera.angle;
    gViewOwn.shift = camera.shift;
    gViewOwn.held = true;
    vec3i at;
    at.x = between(gViewNote.pos.x, to.x);
    at.y = between(gViewNote.pos.y, to.y);
    at.z = between(gViewNote.pos.z, to.z);
    camera.view.pos = at;
    camera.shift = 0;
    camera.angle.x = turned(gViewNote.angleX, camera.angle.x);
    camera.angle.y = turned(gViewNote.angleY, camera.angle.y);
    if (gViewNote.room != camera.view.room) {
        camera.view.room = gViewNote.room->getRoom(at.x, at.y, at.z);   // on the way from one room to the next
    }
    cameraView(at, camera.angle.x, camera.angle.y);
}

// An item's note, if it is drawn between two ticks. nearest: its animation is another now, with a move of its own, so it
// is drawn wholly as it was or as it is, whichever is nearer.
static const TweenNote* noteOf(uint32 index, bool &nearest)
{
    if (index >= MAX_ITEMS || !gNotes)
        return nullptr;
    const TweenNote &n = gNotes[index];
    if (!n.tick || n.tick != gNoteTick)
        return nullptr;
    const ItemObj &item = items[index];
    const int32 far = farthest(n.pos, item.pos);
    if (far > CUT_PLACE && n.anim == item.animIndex)
        return nullptr;
    nearest = n.anim != item.animIndex && far > CUT_ANIM;
    return &n;
}

TWEEN_CODE void tweenItem(render::ItemRecord &record)
{
    bool nearest;
    const TweenNote* n = noteOf(record.index, nearest);
    if (!n)
        return;
    const ItemObj &item = items[record.index];
    vec3i pos;
    vec3s angle;
    if (nearest)
    {
        if (gFifths > 2)
            return;
        pos = n->pos;
        angle = n->angle;
    }
    else
    {
        pos.x = between(n->pos.x, item.pos.x);
        pos.y = between(n->pos.y, item.pos.y);
        pos.z = between(n->pos.z, item.pos.z);
        turn(angle, n->angle, item.angle);
    }
    record.item.pos[0] = pos.x;
    record.item.pos[1] = pos.y;
    record.item.pos[2] = pos.z;
    record.item.angle[0] = angle.x;
    record.item.angle[1] = angle.y;
    record.item.angle[2] = angle.z;
}

TWEEN_CODE void tweenPose(render::PoseItem &pose)
{
    bool nearest;
    const TweenNote* n = noteOf(pose.item, nearest);
    if (!n)
        return;
    const ItemObj &item = items[pose.item];
    if (pose.lara)
    {
        const ExtraInfoLara &extra = *item.extraL;
        vec3s v;
        #define TURN(OUT, A, B) turn(v, A, B); OUT[0] = v.x; OUT[1] = v.y; OUT[2] = v.z
        TURN(pose.head, gLaraNote.head, extra.head.angle);
        TURN(pose.torso, gLaraNote.torso, extra.torso.angle);
        TURN(pose.arms[0].angle, gLaraNote.armR, extra.armR.angle);
        TURN(pose.arms[1].angle, gLaraNote.armL, extra.armL.angle);
        #undef TURN
    }
    // the animation's frame in fifths: between the two ticks' in one animation, the nearer's else
    const int32 step = int32(item.frameIndex) - int32(n->frame);
    uint32 animIndex = item.animIndex;
    int32 fifths = item.frameIndex * 5;
    if (n->anim == animIndex && step > 0 && step <= 4) {
        fifths = n->frame * 5 + step * gFifths;
    }
    else if (n->anim != animIndex || step)
    {
        if (gFifths > 2)
            return;     // as it is
        animIndex = n->anim;
        fifths = n->frame * 5;
    }
    else
        return;
    const Anim &anim = level.anims[animIndex];
    const uint32 size = sizeof(AnimFrame) + (level.models[item.type].count << 2);
    const uint32 first = uint32(level.animFrames) + (anim.frameOffset & ~1);     // as the list has them (draws.s .Lframes)
    if (anim.frameBegin == anim.frameEnd)
    {
        pose.frameA = pose.frameB = first;
        pose.frameDelta = 0;
        pose.frameRate = 1;
        return;
    }
    int32 rate = anim.frameRate * 5;
    const int32 at = fifths - anim.frameBegin * 5;
    const int32 key = at / rate;
    int32 delta = at - key * rate;
    pose.frameA = first + key * size;
    pose.frameB = pose.frameA + size;
    if (delta)
    {
        const int32 past = (key + 1) * rate - anim.frameEnd * 5;    // cut short past the end, as getFrames
        if (past > 0) {
            rate = X_MAX(rate - past, 1);
        }
        if (delta >= rate)
        {
            pose.frameA = pose.frameB;
            delta = 0;
        }
    }
    pose.frameDelta = delta;
    pose.frameRate = rate;
}
#endif
