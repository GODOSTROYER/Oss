// Fixed workloads for judging how quiet the machine is. Prints one line per repetition:
//   cpu_ms  mem_ms
// cpu: xorshift arithmetic that stays in registers. mem: random reads over 256 MiB.
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}

int main(int argc, char **argv) {
    int reps = argc > 1 ? atoi(argv[1]) : 10;
    size_t n = (size_t)1 << 25; // 32M u64 = 256 MiB
    uint64_t *a = malloc(n * sizeof *a);
    if (!a) return 1;
    for (size_t i = 0; i < n; i++) a[i] = i * 0x9E3779B97F4A7C15ull;
    volatile uint64_t sink = 0;
    for (int r = 0; r < reps; r++) {
        double t0 = now_ms();
        uint64_t x = 88172645463325252ull, s = 0;
        for (long i = 0; i < 150000000L; i++) {
            x ^= x << 13; x ^= x >> 7; x ^= x << 17;
            s += x;
        }
        double t1 = now_ms();
        uint64_t y = 1;
        for (long i = 0; i < 6000000L; i++) {
            y = y * 6364136223846793005ull + 1442695040888963407ull;
            s += a[(y >> 20) & (n - 1)];
        }
        double t2 = now_ms();
        sink += s;
        printf("%.1f\t%.1f\n", t1 - t0, t2 - t1);
        fflush(stdout);
    }
    return 0;
}
