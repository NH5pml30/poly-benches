# poly-benches

Minimal cross-language harness for polymorphism benchmarks.

## Layout

```text
bench.py                    runner
languages/                  per-language build/run adapters
common/bench.h              C + PPC benchmark macro
common/bench.hpp            C++ benchmark macro
scripts/cpu-setup.sh        root-only governor/turbo setup

data/<bench>/input.txt      stdin
data/<bench>/expected.txt   exact expected stdout

c/<bench>/*.c
cpp/<bench>/*.cpp
ppc/<bench>/*.ppc
go/cmd/<bench>/main.go
rust/src/bin/<bench>.rs
julia/<bench>.jl
```

C, C++, and PPC use one CMake project per language; benchmark targets are
discovered from subdirectories. Go, Rust, and Julia use their native build
systems. The Python runner only orchestrates them.

## Benchmark protocol

```text
argv[1]  = iteration count
stdin    = data/<bench>/input.txt
stdout   = deterministic output, exactly equal to expected.txt
stderr   = BENCH_NS <elapsed_ns> <iterations> <checksum>
```

stdout must be independent of the iteration count. The checksum keeps the
timed loop live and is ignored by the runner.

## Runner lifecycle

For each benchmark/language:

1. build;
2. calibrate with pilot runs until internal time reaches at least 10 ms;
3. compute the iteration count for `--target-ms` (default 1000 ms);
4. one discarded warmup run with that count;
5. one measurement run;
6. verify stdout and `BENCH_NS`, report ns/iter.

Calibration caps at `MAX_ITERS = 100_000_000`; if the cap is reached, the
runner reports that the target duration was not reached.

A separate process cannot warm Julia's JIT. Julia does its warmup in-process.

## Per-language execution

| Language | Measured loop | In-process warmup |
|---|---|---|
| C | `BENCH(iters, body)` macro | 1 |
| PPC | same as C | 1 |
| C++ | `BENCH(iters, body)` macro | 1 |
| Rust | `polybench::bench!(iters, body)` macro | 1 |
| Julia | `Bench.@measure iters body` macro | 2 |
| Go | `bench.Run(iters, body)` callback | 1 |

The macros splice the body into the warmup and measured loops, so the body
appears once in source and there is no harness call in the measured loop.
Warmup evaluates the body before timing, so benchmark bodies should be
side-effect-free.

Go has no macros. `bench.Run` adds one callback call per iteration; it is the
supported convenience path. For strict measurements, write the loop manually
and call `bench.Report`:

```go
bench.Keep(totalArea(shapes))

start := time.Now()
var sum int64
for range iters {
    sum += totalArea(shapes)
}
bench.Report(time.Since(start).Nanoseconds(), int64(iters), sum)
```

The runner only requires the `BENCH_NS` line; it does not care which Go path
produced it. Use `go build -gcflags=-m` to inspect inlining.

## PPC

`.ppc` files are compiled as C. The adapter uses the forked clang:

```sh
PPC_CLANG=/path/to/forked/clang ./bench.py run shapes --lang ppc
```

Default: `/mnt/cfi/ppc-build/bin/clang-21`.

The `shapes` benchmark is a real PPC polymorphic program, not a C switch. It
declares a generalization and generalized functions, then supplies one
specialization handler per shape:

```c
struct Shape { int color; } case {
    struct Rect;
    struct Circle;
    struct Tri;
};

int ShapeArea<struct Shape *s>() { return 0; }
int ShapeArea<struct Shape.Rect *s>() { return s->@w * s->@h; }
```

Objects are created with `create_spec(Shape.Rect)` etc.; the timed loop calls
`ShapeArea<shapes[i]>()`, so every iteration pays the PPC runtime dispatch.
`ShapeName` uses the same mechanism outside the timed loop.

The PPC fork currently asserts in C23 mode during its extension parser, so
`ppc/CMakeLists.txt` builds with GNU C17. Do not raise it to C23 for `.ppc`
sources without fixing the compiler. Syntax follows the compiler's own
`clang/test/CodeGen/pp-base.c`: `case { ... }`, `Shape.Specialization`,
`.@field` payload access, and `create_spec`/`init_spec`. Newer `union { ... }`
generalization examples in `evo-situations` do not compile with this clang
build.

## CPU frequency setup

Set the performance governor and optionally disable turbo/boost:

```sh
sudo scripts/cpu-setup.sh
sudo scripts/cpu-setup.sh --no-turbo
sudo scripts/cpu-setup.sh --dry-run
```

The script sets every available `scaling_governor` to `performance`, sets
`energy_performance_preference=performance` when the driver exposes it, and
optionally disables Intel turbo or AMD boost. It writes sysfs directly and
requires root. Containers or VMs may not expose `cpufreq` or turbo controls.

Benchmarks are not CPU-pinned.

## Dependencies

`./bench.py setup` delegates to native package managers:

- Go: `go mod download`
- Rust: `cargo fetch`
- Julia: `Pkg.instantiate()`
- C/C++/PPC: no-op

Toolchains are prerequisites and are not installed by the runner. Add packages
with the normal ecosystem commands and commit the lockfiles.

## Commands

```sh
./bench.py list
./bench.py setup --lang go rust julia
./bench.py build shapes --lang c cpp
./bench.py run shapes --lang c cpp --target-ms 50
./bench.py run --lang c cpp ppc
```

`run` continues past per-language failures and exits non-zero if any selected
implementation failed. Missing source files for a selected language are
skipped.

## Adding a language

Add `languages/<name>.py` with:

```python
def exists(root, bench): ...
def setup(root): ...
def build(root, out, bench): ...
def command(root, out, bench): ...
```

The runner discovers it automatically and adds it to `--lang`.

## Adding a benchmark

Create `data/<name>/input.txt`, `data/<name>/expected.txt`, and the language
sources. C/C++/PPC also need a directory under their language folder; the CMake
target name is the directory name. Go/Rust/Julia use the conventional paths
shown above.
