def measure(iters: str, body: str) -> str:
    return f"""\
long long bench_acc = ({body});
polybench_sink = bench_acc;
bench_acc = 0;

const auto bench_t0 = std::chrono::steady_clock::now();
for (long long bench_i = 0; bench_i < {iters}; ++bench_i) {{
    bench_acc += ({body});
    POLYBENCH_CLOBBER(bench_acc);
}}
const auto bench_t1 = std::chrono::steady_clock::now();
const auto bench_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
    bench_t1 - bench_t0).count();
polybench_report(bench_ns, {iters}, bench_acc);
"""
