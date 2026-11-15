#[macro_export]
macro_rules! bench {
    ($iters:expr, $body:expr) => {{
        let n = $iters as u64;

        let warm = std::hint::black_box($body);
        let mut acc = warm - warm;

        let t0 = std::time::Instant::now();
        for _ in 0..n {
            acc += $body;
        }
        let ns = t0.elapsed().as_nanos() as u64;

        eprintln!("BENCH_NS {} {} {}", ns, n, acc);
    }};
}
