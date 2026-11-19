#ifndef POLYBENCH_BENCH_H
#define POLYBENCH_BENCH_H

#include <stdio.h>
#include <time.h>

#ifdef POLYBENCH_NO_VOLATILE
static long long polybench_sink;
#else
static volatile long long polybench_sink;
#endif

static inline long long polybench_ns(struct timespec a, struct timespec b) {
    return (long long)(b.tv_sec - a.tv_sec) * 1000000000LL
         + (long long)(b.tv_nsec - a.tv_nsec);
}

static inline void polybench_report(
    long long ns, long long iters, long long checksum
) {
    fprintf(stderr, "BENCH_NS %lld %lld %lld\n", ns, iters, checksum);
}

#define BENCH(iters, body) do { \
    long long bench_n = (iters); \
    typeof(body) bench_acc = (body); \
    polybench_sink = (long long)bench_acc; \
    bench_acc = 0; \
    struct timespec bench_t0, bench_t1; \
    clock_gettime(CLOCK_MONOTONIC, &bench_t0); \
    for (long long bench_i = 0; bench_i < bench_n; ++bench_i) \
        bench_acc += (body); \
    clock_gettime(CLOCK_MONOTONIC, &bench_t1); \
    polybench_report( \
        polybench_ns(bench_t0, bench_t1), bench_n, (long long)bench_acc); \
} while (0)

#endif
