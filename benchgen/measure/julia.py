def measure(iters: str, body: str) -> str:
    return f"""\
warm = {body}
warm += {body}
Bench.keep(warm)
acc = zero(warm)
t0 = time_ns()
for _ in 1:{iters}
    acc += {body}
end
ns = time_ns() - t0
"""
