def measure(iters: str, body: str) -> str:
    return f"""\
long long bench_acc = ({body});
polybench_sink = bench_acc;
bench_acc = 0;

struct timespec bench_t0, bench_t1;
clock_gettime(CLOCK_MONOTONIC, &bench_t0);
for (long long bench_i = 0; bench_i < {iters}; ++bench_i) {{
    bench_acc += ({body});
    POLYBENCH_CLOBBER(bench_acc);
}}
clock_gettime(CLOCK_MONOTONIC, &bench_t1);

polybench_report(polybench_ns(bench_t0, bench_t1), {iters}, bench_acc);
"""
