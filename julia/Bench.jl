module Bench

using InteractiveUtils: code_native

const _sink = Ref{Any}(nothing)

@inline keep(x) = (_sink[] = x; nothing)

function dump_native(entries)
    path = get(ENV, "POLYBENCH_DISASM_OUT", "")
    isempty(path) && return
    open(path, "w") do io
        for (f, types) in entries
            println(io, "### ", f, " :: ", types)
            code_native(
                io, f, types;
                syntax=:intel, debuginfo=:none, binary=true,
                dump_module=false,
            )
            println(io)
        end
    end
end

function report(ns, iters, checksum)
    println(stderr, "BENCH_NS $ns $iters $checksum")
end

end
