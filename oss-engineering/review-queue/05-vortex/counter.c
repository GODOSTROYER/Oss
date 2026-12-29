#include <valgrind/callgrind.h>

void take_count_begin(void) {
    CALLGRIND_TOGGLE_COLLECT;
}

void take_count_end(const char *label) {
    CALLGRIND_TOGGLE_COLLECT;
    CALLGRIND_DUMP_STATS_AT(label);
}
