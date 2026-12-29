// SPDX-License-Identifier: Apache-2.0
#include <valgrind/callgrind.h>

int ir_running(void) { return RUNNING_ON_VALGRIND; }

void ir_begin(void) {
    CALLGRIND_ZERO_STATS;
    CALLGRIND_TOGGLE_COLLECT;
}

void ir_end(const char *label) {
    CALLGRIND_TOGGLE_COLLECT;
    CALLGRIND_DUMP_STATS_AT(label);
}
