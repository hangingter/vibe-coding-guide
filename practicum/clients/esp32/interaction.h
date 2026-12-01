#ifndef RAINLANE_INTERACTION_H
#define RAINLANE_INTERACTION_H
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    RAINLANE_IDLE,
    RAINLANE_REQUESTING,
    RAINLANE_READY,
    RAINLANE_ERROR
} rainlane_phase;

typedef struct {
    rainlane_phase phase;
    unsigned generation;
    uint32_t started_ms;
    uint32_t observed_change_ms;
    bool raw_pressed;
    bool stable_pressed;
} rainlane_device;

/* Call from one event-loop task. Return true to start one new request. */
bool rainlane_sample(rainlane_device *state, bool pressed, uint32_t now_ms);
bool rainlane_finish(rainlane_device *state, unsigned generation, bool ok);
#endif
