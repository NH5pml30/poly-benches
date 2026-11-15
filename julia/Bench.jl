module Bench

const _sink = Ref{Any}(nothing)

@inline keep(x) = (_sink[] = x; nothing)

macro measure(n, body)
    quote
        let n = Int($(esc(n)))
            local warm = $(esc(body))
            warm += $(esc(body))
            keep(warm)
            local acc = zero(warm)

            local t0 = time_ns()
            for _ in 1:n
                acc += $(esc(body))
            end
            (time_ns() - t0, acc)
        end
    end
end

function report(ns, iters, checksum)
    println(stderr, "BENCH_NS $ns $iters $checksum")
end

end
