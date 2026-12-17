// MEASURE=1: the numbers measure.cpp needs from the game's headers, which it can't include (the game is one unit
// whose headers define its objects). Compiled to assembly alone, never linked: tools/relmeasure.py probe turns
// it into build/gen/measure_probe.h.
#include "game.h"

extern "C" {
__attribute__((used)) const int32 kMeasureLevel = MEASURE_LEVEL;                       // the level to boot into
__attribute__((used)) const int32 kMeasureYawAt = __builtin_offsetof(Lara, angle.y);  // Lara's heading in her item
__attribute__((used)) const int32 kMeasureLevelSize = sizeof(gLevelID);
}
