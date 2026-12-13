// Bodies at rest (docs/body-poses.md): a creature whose death animation has
// ended (its ANIM_CMD_KILL made it inactive) never moves again. Each death
// animation of a model the level places has a record in low work RAM, made
// the first time a body of it is drawn: each drawn piece's place relative to
// the root's. Such a body is posed at its root alone and drawn as one DSP job
// (vertices.h verticesDrawsSet): meshrot.dsp turns each piece by the root's
// matrix times the piece's record.
#ifndef RENDER_BODIES_H
#define RENDER_BODIES_H

#include <stdint.h>

#include "types.h"

namespace render {

// A death animation a body rests in (the animation after the one whose end
// made it inactive), and its model's nodes.
struct BodyAnim
{
    uint16_t anim;
    uint16_t nodes;
};

// A piece's place relative to the body's root: its rotation (14-bit, row by
// row) and its offset (model units, in the root's space).
struct BodyPiece
{
    int16_t r[9];
    int16_t d[3];
};

// A death animation's record: its pieces drawn (0 not made yet), whether it
// can be drawn so, the body's bounding sphere in its root's space.
struct BodyPose
{
    uint16_t anim;
    uint8_t pieces;
    uint8_t usable;
    int16_t center[3];
    int16_t radius;
    BodyPiece piece[];
};

// A body of the frame's: its draws, its record, its item and the nodes it
// had (posed whole again if its vertices don't fit as one job).
struct BodyRun
{
    uint16_t first, count;
    const BodyPose* pose;
    PoseItem* item;
    uint8_t nodes;
};

#define BODY_PIECES_MIN     10      // fewer pieces: their records don't fit in the matrices' slots they free
#define BODY_FAR            30000   // the feed's far: past it the vertices are worked out on the CPU
#define BODY_STATUS         (3 << 3)    // GameItem.flags: openlara ITEM_FLAG_STATUS
#define BODY_INACTIVE       (2 << 3)    // ITEM_FLAG_STATUS_INACTIVE

// The level's death animations (anims, count of them): their records from
// alloc (low work RAM); none if alloc has no room.
void bodiesLevel(const BodyAnim* anims, int32_t count, void* (*alloc)(uint32_t));

// The frame's bodies among the draw list's items (calls' records: an item's
// status and animation), each record made the first time; each body's item
// posed at its root alone from here on (its count 1). The runs, by draw.
int32_t bodiesFrame(const CallRecord* calls, uint32_t count, const ItemRecord* items, const DrawList &list,
                    BodyRun* runs);

}

#endif
