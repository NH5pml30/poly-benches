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
    long long ns, long long iters, long long sum
) {
    fprintf(stderr, "BENCH_NS %lld %lld %lld\n", ns, iters, sum);
}

#endif
