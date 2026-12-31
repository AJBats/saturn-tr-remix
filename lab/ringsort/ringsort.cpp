// See ringsort.h. Placed after the code other frames run, which it doesn't move (saturn.ld .blockdraw).

#include "ringsort.h"

#ifndef RING_HOST
#include "platform.h"
#endif

namespace render {

#ifdef RING_HOST
#define RING_CODE
#else
#define RING_CODE       __attribute__((section(".blockdraw"), noinline))
#endif

#define RING_DEPTH      (1 << 22)
#define RING_NEAR       65          // no corner is taken for nearer: RING_DEPTH / z in 16 bits
#define RING_SLOPE      5
#define RING_ON         (1 << RING_SLOPE)     // a corner this near a plane lies on it
#define RING_PARTS      3           // an overlap's corners are in pixels << this
#define RING_CLOSE      2           // depths this near are one
#define RING_CYCLES_SORT    500000  // into the ring's draws (17.5 ms) no more faces are compared
#define RING_STRIDE     23          // how far on in the faces each frame's comparing starts
#define RING_CUT        10          // how finely a side is cut
#define RING_CORNERS    12          // more than two quads' overlap has, and than a cut on the way makes

enum RingState { RING_LEFT, RING_UNDER, RING_PLACED };

struct RingCorner
{
    int32_t x, y;
};

RING_CODE static void ringPlane(const RingFace &f, RingPlane &s, RingBox &box)
{
    const int32_t count = f.count, nearer = f.nearer;
    int32_t x0 = 0x7FFF, x1 = -0x7FFF, y0 = 0x7FFF, y1 = -0x7FFF, sum = 0, near = 0, far = RING_DEPTH;
    for (int32_t i = 0; i < count; i++)
    {
        const int32_t x = f.v[i].x, y = f.v[i].y;
        x0 = x < x0 ? x : x0;
        x1 = x > x1 ? x : x1;
        y0 = y < y0 ? y : y0;
        y1 = y > y1 ? y : y1;
        s.p[i].x = x;
        s.p[i].y = y;
        int32_t z = f.v[i].z - nearer;
        z = z < RING_NEAR ? RING_NEAR : z;
        sum += z;
        const int32_t w = RING_DEPTH / z;
        near = w > near ? w : near;
        far = w < far ? w : far;
        s.w[i] = w;
    }
    box.x0 = x0;
    box.x1 = x1;
    box.y0 = y0;
    box.y1 = y1;
    s.near = near;
    s.far = far;
    s.depth = count == 4 ? sum : sum * 5461 >> 12;
    s.count = count;
    s.sloped = false;
}

// Its slope (1 / z is linear on the screen): through A and the two corners that make the larger triangle with it.
RING_CODE static void ringSlope(RingPlane &s)
{
    const RingPoint* const p = s.p;
    int32_t best = 0, k = 1;
    for (int32_t i = 1; i < s.count - 1; i++)
    {
        const int32_t area = (p[i].x - p[0].x) * (p[i + 1].y - p[0].y) - (p[i + 1].x - p[0].x) * (p[i].y - p[0].y);
        if (area > best)
        {
            best = area;
            k = i;
        }
    }
    s.sloped = true;
    s.wx = s.wy = 0;
    if (!best)
        return;
    const int32_t ux = p[k].x - p[0].x, uy = p[k].y - p[0].y, vx = p[k + 1].x - p[0].x, vy = p[k + 1].y - p[0].y;
    const int32_t du = s.w[k] - s.w[0], dv = s.w[k + 1] - s.w[0];
    s.wx = (du * vy - dv * uy) * (1 << RING_SLOPE) / best;
    s.wy = (dv * ux - du * vx) * (1 << RING_SLOPE) / best;
}

// A side of b has all of a past it: they don't overlap.
RING_CODE static bool ringApart(const RingPlane &a, const RingPlane &b)
{
    const RingPoint* const p = a.p;
    const RingPoint* const end = b.p + b.count;
    const RingPoint* from = end - 1;
    for (const RingPoint* to = b.p; to < end; from = to++)
    {
        const int32_t x = from->x, y = from->y;
        const int16_t dx = to->x - x, dy = to->y - y;
        if (!(dx | dy))
            continue;       // two corners in one place
        if (dx * int16_t(p[0].y - y) <= dy * int16_t(p[0].x - x) && dx * int16_t(p[1].y - y) <= dy * int16_t(p[1].x - x) &&
            dx * int16_t(p[2].y - y) <= dy * int16_t(p[2].x - x) &&
            (a.count == 3 || dx * int16_t(p[3].y - y) <= dy * int16_t(p[3].x - x)))
            return true;
    }
    return false;
}

// Where a's corners lie by b's plane: 1 all nearer or on it, -1 all farther or on it, 0 some either way (or all on it).
RING_CODE static int32_t ringSide(const RingPlane &a, const RingPlane &b)
{
    const int32_t x = b.p[0].x, y = b.p[0].y, w = b.w[0], wx = b.wx, wy = b.wy;
    int32_t sides = 0;
    for (int32_t i = 0; i < a.count; i++)
    {
        const int32_t d = ((a.w[i] - w) << RING_SLOPE) - wx * (a.p[i].x - x) - wy * (a.p[i].y - y);
        sides |= d > RING_ON ? 1 : d < -RING_ON ? 2 : 0;
    }
    return sides == 1 ? 1 : sides == 2 ? -1 : 0;
}

RING_CODE static int32_t ringDepth(const RingPlane &s, const RingCorner &c)
{
    const int32_t x = c.x - (s.p[0].x << RING_PARTS), y = c.y - (s.p[0].y << RING_PARTS);
    const int32_t w = s.w[0] + ((s.wx * x + s.wy * y) >> (RING_SLOPE + RING_PARTS));
    return w > s.near ? s.near : w < s.far ? s.far : w;
}

// What of polygon p lies to the right of the line a b, into out.
RING_CODE static int32_t ringClip(const RingCorner* p, int32_t n, const RingPoint &a, const RingPoint &b, RingCorner* out)
{
    const int32_t ax = a.x << RING_PARTS, ay = a.y << RING_PARTS, dx = b.x - a.x, dy = b.y - a.y;
    const RingCorner* q = p + n - 1;
    int32_t before = dx * (q->y - ay) - dy * (q->x - ax);
    int32_t count = 0;
    for (; n > 0 && count < RING_CORNERS - 1; n--, q = p++)     // (a quad crossed over itself may have more)
    {
        const int32_t d = dx * (p->y - ay) - dy * (p->x - ax);
        if ((before > 0) != (d > 0))
        {
            const int32_t t = (before << RING_CUT) / (before - d);
            out[count].x = q->x + ((p->x - q->x) * t >> RING_CUT);
            out[count++].y = q->y + ((p->y - q->y) * t >> RING_CUT);
        }
        if (d > 0) {
            out[count++] = *p;
        }
        before = d;
    }
    return count;
}

// Where a and b overlap: its area in pixels, its n corners in one of the buffers.
RING_CODE static int32_t ringOverlap(const RingPlane &a, const RingPlane &b, RingCorner (*corners)[RING_CORNERS], RingCorner* &p,
                                     int32_t &n)
{
    p = corners[0];
    RingCorner* out = corners[1];
    n = a.count;
    for (int32_t i = 0; i < n; i++)
    {
        p[i].x = a.p[i].x << RING_PARTS;
        p[i].y = a.p[i].y << RING_PARTS;
    }
    for (int32_t i = 0, j = b.count - 1; i < b.count; j = i++)
    {
        if (b.p[j].x == b.p[i].x && b.p[j].y == b.p[i].y)
            continue;
        n = ringClip(p, n, b.p[j], b.p[i], out);
        if (n < 3)
            return 0;
        RingCorner* t = p;
        p = out;
        out = t;
    }
    int32_t area = 0;
    for (int32_t i = 2; i < n; i++) {
        area += (p[i - 1].x - p[0].x) * (p[i].y - p[0].y) - (p[i].x - p[0].x) * (p[i - 1].y - p[0].y);
    }
    return area >> (2 * RING_PARTS + 1);
}

// How much nearer a is than b, over the corners of where they overlap.
RING_CODE static int32_t ringGap(const RingPlane &a, const RingPlane &b, const RingCorner* p, int32_t n)
{
    int32_t gap = 0;
    for (int32_t i = 0; i < n; i++) {
        gap += ringDepth(a, p[i]) - ringDepth(b, p[i]);
    }
    return gap;
}

// > 0: a is nearer than b where they overlap; 0: they don't, by a pixel.
RING_CODE static int32_t ringNearer(const RingPlane &a, const RingPlane &b)
{
    RingCorner corners[2][RING_CORNERS];
    RingCorner* p;
    int32_t n;
    if (ringOverlap(a, b, corners, p, n) < 1)
        return 0;
    const int32_t gap = ringGap(a, b, p, n);
    return gap ? gap : b.depth > a.depth ? 1 : -1;
}

// What the wrong one of a and b on top would cost: the pixels drawn where they overlap, a sliver's too, but 1 where the
// two lie together.
RING_CODE static int32_t ringCost(const RingPlane &a, const RingPlane &b)
{
    RingCorner corners[2][RING_CORNERS];
    RingCorner* p;
    int32_t n;
    const int32_t area = ringOverlap(a, b, corners, p, n);
    if (n < 3)
        return 0;
    const int32_t gap = ringGap(a, b, p, n);
    const int32_t close = n * (int32_t(uint32_t(a.near) * a.near / (RING_DEPTH / RING_CLOSE)) + 1);
    if (gap < close && gap > -close)
        return 1;
    int32_t x0 = p[0].x, x1 = x0, y0 = p[0].y, y1 = y0;
    for (int32_t i = 1; i < n; i++)
    {
        x0 = p[i].x < x0 ? p[i].x : x0;
        x1 = p[i].x > x1 ? p[i].x : x1;
        y0 = p[i].y < y0 ? p[i].y : y0;
        y1 = p[i].y > y1 ? p[i].y : y1;
    }
    return area + ((x1 - x0 > y1 - y0 ? x1 - x0 : y1 - y0) >> RING_PARTS) + 1;
}

// Which of a and b is on top, > 0: a; 0: they don't overlap.
RING_CODE static int32_t ringCompare(RingPlane &a, RingPlane &b)
{
    if (ringApart(a, b) || ringApart(b, a))
        return 0;
    if (a.far >= b.near)
        return 1;
    if (b.far >= a.near)
        return -1;
    if (!a.sloped) {
        ringSlope(a);
    }
    if (!b.sloped) {
        ringSlope(b);
    }
    int32_t side = ringSide(a, b);
    side = side ? side : -ringSide(b, a);
    return side ? side : ringNearer(a, b);
}

// Whether the time for comparing faces is up.
static inline bool ringLate(const RingSort &sort)
{
#ifdef RING_HOST
    return false;
#else
    return ticksCycles(sort.start, ticks()) > RING_CYCLES_SORT;
#endif
}

// The overlaps' own costs in place of their boxes' areas, among the faces not placed, while there's time.
RING_CODE static void ringCosts(RingSort &sort, int32_t count)
{
    for (int32_t i = 0; i < count; i++) {
        sort.covered[i] = 0;
    }
    bool late = false;
    for (int32_t i = 0; i < count; i++)
    {
        if (sort.state[i] == RING_PLACED)
            continue;
        late = late || ringLate(sort);
        for (uint32_t k = sort.first[i]; k; k = sort.overlaps[k - 1].next)
        {
            RingOverlap &o = sort.overlaps[k - 1];
            if (sort.state[o.under] == RING_PLACED)
                continue;
            if (!late)
            {
                const int32_t cost = ringCost(sort.planes[i], sort.planes[o.under]);
                o.cost = cost > 0x7FFF ? 0x7FFF : cost;
            }
            sort.covered[o.under] += o.cost;
        }
    }
}

// Where faces go round, each over the next: the one of them the least lies over. Those that only lie under such a round,
// over nothing left, aren't of it.
RING_CODE static int32_t ringRound(RingSort &sort, int32_t from, int32_t count)
{
    for (bool more = true; more;)
    {
        more = false;
        for (int32_t i = from; i < count; i++)
        {
            const int32_t face = sort.left[i];
            if (sort.state[face] != RING_LEFT)
                continue;
            uint32_t k = sort.first[face];
            while (k && (sort.state[sort.overlaps[k - 1].under] != RING_LEFT || !sort.overlaps[k - 1].cost)) {
                k = sort.overlaps[k - 1].next;
            }
            if (!k)
            {
                sort.state[face] = RING_UNDER;
                more = true;
            }
        }
    }
    int32_t at = from, least = 0x7FFFFFFF;
    for (int32_t i = from; i < count; i++)
    {
        const int32_t face = sort.left[i];
        if (sort.state[face] == RING_LEFT && sort.covered[face] < least)
        {
            least = sort.covered[face];
            at = i;
        }
        sort.state[face] = RING_LEFT;
    }
    return at;
}

RING_CODE int32_t ringSort(RingSort &sort, int32_t count, uint8_t* order)
{
    int32_t near = 0x7FFFFFFF, far = 0;
    for (int32_t i = 0; i < count; i++)
    {
        ringPlane(sort.faces[i], sort.planes[i], sort.boxes[i]);
        sort.covered[i] = 0;
        sort.first[i] = 0;
        sort.state[i] = RING_LEFT;
        const int32_t depth = sort.planes[i].depth;
        near = depth < near ? depth : near;
        far = depth > far ? depth : far;
        int32_t k = i;
        for (; k > 0 && sort.planes[sort.left[k - 1]].depth > depth; k--) {
            sort.left[k] = sort.left[k - 1];
        }
        sort.left[k] = i;
    }
    int32_t free = 0;
    bool late = false;
    // from another face each frame, so that those left to the last order when the time is up aren't always the same
    int32_t i = count > 1 ? 1 + sort.frame * RING_STRIDE % (count - 1) : 1;
    for (int32_t n = 1; n < count; n++, i = i + 1 < count ? i + 1 : 1)
    {
        late = late || ringLate(sort);
        const RingBox a = sort.boxes[i];
        const RingBox* b = sort.boxes;
        for (int32_t j = 0; j < i; j++, b++)
        {
            if (a.x0 >= b->x1 || b->x0 >= a.x1 || a.y0 >= b->y1 || b->y0 >= a.y1)
                continue;
            int32_t nearer;
            if (late && sort.ranks[i] != RING_UNSEEN && sort.ranks[j] != RING_UNSEEN) {
                nearer = sort.ranks[j] - sort.ranks[i];
            } else {
                nearer = ringCompare(sort.planes[i], sort.planes[j]);
            }
            if (!nearer || free == RING_OVERLAPS)
                continue;
            const int32_t width = (a.x1 < b->x1 ? a.x1 : b->x1) - (a.x0 > b->x0 ? a.x0 : b->x0);
            const int32_t height = (a.y1 < b->y1 ? a.y1 : b->y1) - (a.y0 > b->y0 ? a.y0 : b->y0);
            const int32_t area = width * height;
            const int32_t top = nearer > 0 ? i : j;
            RingOverlap &o = sort.overlaps[free++];
            o.under = nearer > 0 ? j : i;
            o.cost = area > 0x7FFF ? 0x7FFF : area;
            o.next = sort.first[top];
            sort.first[top] = free;
            sort.covered[o.under] += o.cost;
        }
    }
    // the nearest face nothing lies over, again and again
    bool exact = late;
    for (int32_t k = 0; k < count;)
    {
        int32_t at = k;
        while (at < count && sort.covered[sort.left[at]]) {
            at++;
        }
        if (at == count)
        {
            if (!exact)
            {
                exact = true;
                ringCosts(sort, count);
                continue;
            }
            at = ringRound(sort, k, count);
        }
        const int32_t face = sort.left[at];
        for (int32_t i = at; i > k; i--) {
            sort.left[i] = sort.left[i - 1];    // the few before it
        }
        sort.left[k] = face;
        sort.state[face] = RING_PLACED;
        order[k++] = face;
        for (uint32_t o = sort.first[face]; o; o = sort.overlaps[o - 1].next) {
            sort.covered[sort.overlaps[o - 1].under] -= sort.overlaps[o - 1].cost;
        }
    }
    return (near + far) >> 1;
}

}
