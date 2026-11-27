pub fn report(ns: u128, iters: u64, sum: i64) {
    eprintln!("BENCH_NS {} {} {}", ns, iters, sum);
}
