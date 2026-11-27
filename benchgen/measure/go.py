def measure(iters: str, body: str) -> str:
    return f"""\
bench.Keep({body})

start := time.Now()
var sum int64
for range {iters} {{
    sum += {body}
}}
bench.Report(time.Since(start).Nanoseconds(), int64({iters}), sum)
"""
