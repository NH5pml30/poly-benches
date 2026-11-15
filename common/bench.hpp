#pragma once

#include <chrono>
#include <iostream>

template <class T>
inline void polybench_keep(const T &value) {
    static volatile T sink;
    sink = value;
}

template <class T>
inline void polybench_report(long long ns, long long iters, const T &checksum) {
    std::cerr << "BENCH_NS " << ns << ' ' << iters << ' ' << checksum << '\n';
}

#define BENCH(iters, body) do { \
    const long long bench_n = (iters); \
    auto bench_acc = (body); \
    polybench_keep(bench_acc); \
    bench_acc = {}; \
    const auto bench_t0 = std::chrono::steady_clock::now(); \
    for (long long bench_i = 0; bench_i < bench_n; ++bench_i) \
        bench_acc += (body); \
    const auto bench_t1 = std::chrono::steady_clock::now(); \
    const auto bench_ns = std::chrono::duration_cast<std::chrono::nanoseconds>( \
        bench_t1 - bench_t0).count(); \
    polybench_report(bench_ns, bench_n, bench_acc); \
} while (0)
