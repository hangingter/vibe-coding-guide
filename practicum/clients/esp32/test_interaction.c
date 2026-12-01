#include <assert.h>
#include "interaction.h"

int main(void) {
    rainlane_device state = {0};
    assert(!rainlane_sample(&state, true, 0));
    assert(!rainlane_sample(&state, false, 5));
    assert(!rainlane_sample(&state, true, 10));
    assert(rainlane_sample(&state, true, 45));
    unsigned first = state.generation;
    assert(!rainlane_sample(&state, true, 100));
    assert(!rainlane_sample(&state, false, 120));
    assert(!rainlane_sample(&state, false, 160));
    assert(!rainlane_sample(&state, true, 170));
    assert(!rainlane_sample(&state, true, 210));
    assert(!rainlane_sample(&state, true, 3045));
    assert(state.phase == RAINLANE_ERROR);
    assert(!rainlane_finish(&state, first, true));
    assert(!rainlane_sample(&state, false, 3050));
    assert(!rainlane_sample(&state, false, 3090));
    assert(!rainlane_sample(&state, true, 3100));
    assert(rainlane_sample(&state, true, 3140));
    assert(!rainlane_finish(&state, first, true));
    assert(rainlane_finish(&state, state.generation, true));
    assert(state.phase == RAINLANE_READY);
    return 0;
}
