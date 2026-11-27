def measure(iters: str, body: str) -> str:
    return f"""\
let warm = std::hint::black_box({body});
let mut acc: i64 = warm - warm;
let t0 = std::time::Instant::now();
for _ in 0..{iters} {{
    acc += {body};
}}
polybench::bench::report(t0.elapsed().as_nanos(), {iters}, acc);
"""
