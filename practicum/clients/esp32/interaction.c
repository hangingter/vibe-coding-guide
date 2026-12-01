#include "interaction.h"

bool rainlane_sample(rainlane_device *state, bool pressed, uint32_t now_ms) {
    if (state->phase == RAINLANE_REQUESTING && now_ms - state->started_ms >= 3000) {
        state->phase = RAINLANE_ERROR;
    }
    if (pressed != state->raw_pressed) {
        state->raw_pressed = pressed;
        state->observed_change_ms = now_ms;
    }
    if (pressed == state->stable_pressed || now_ms - state->observed_change_ms < 35) {
        return false;
    }
    state->stable_pressed = pressed;
    if (!pressed || state->phase == RAINLANE_REQUESTING) {
        return false;
    }
    state->generation++;
    state->started_ms = now_ms;
    state->phase = RAINLANE_REQUESTING;
    return true;
}

bool rainlane_finish(rainlane_device *state, unsigned generation, bool ok) {
    if (state->phase != RAINLANE_REQUESTING || state->generation != generation) {
        return false;
    }
    state->phase = ok ? RAINLANE_READY : RAINLANE_ERROR;
    return true;
}
