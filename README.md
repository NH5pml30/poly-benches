# poly-benches

Minimal cross-language harness for polymorphism benchmarks.

## Layout

```text
bench.py                    catalog and benchmark CLI
runner.py                   measures prepared commands and checks the protocol
benchgen/                   case catalog and workspace renderer
suites/shapes/              TOML matrix, named shapes workload, and source templates
languages/<name>/           build adapter, timing template, and project support files
languages/common/support/   shared C/C++/PPC benchmark header
scripts/cpu-setup.sh        root-only CPU max-frequency setup

build/workspace/benchmarks/ generated source projects
build/workspace/data/       generated stdin and expected stdout
build/compiled/             per-language build products
build/disasm/                disassembly dumps
```

C, C++, and PPC use one CMake project per language; benchmark targets are
discovered from subdirectories. Go, Rust, and Julia use their native build
systems. The Python runner only orchestrates them.

A benchmark can have several implementation variants in one language. See
[BENCHMARKS.md](BENCHMARKS.md) for the current polymorphism schemes; `list`
prints them under each language.

Edit the authored suite under `suites/shapes/`. `build`, `run`, and `disasm`
render selected implementations as needed; `./bench.py gen shapes` renders the
whole suite for inspection. Generated sources and fixtures are not committed.
`./bench.py list --json` exposes the case IDs, axes, and implementation matrix
without generating or building anything.

C, C++, and PPC variants also come in two translation-unit arrangements:
`same` keeps the dispatch layer in the benchmark TU, `split` compiles it as a
second TU. The templates produce separate, inspectable sources for each
arrangement. Go, Rust, and Julia have no TU axis, but also provide a `noinline`
point: the handlers are marked `//go:noinline`, `#[inline(never)]`, or
`Base.@noinline` to model the non-inlinable arm. That is an inlining axis, not
a translation-unit boundary. See [BENCHMARKS.md](BENCHMARKS.md) for the
rationale.

## Benchmark protocol

```text
argv[1]  = iteration count
stdin    = data/<bench>/input.txt
stdout   = deterministic output, exactly equal to expected.txt
stderr   = BENCH_NS <elapsed_ns> <iterations> <checksum>
```

stdout must be independent of the iteration count. The checksum keeps the
timed loop live. For additive checksums, a case can supply the expected
per-iteration value; the runner checks it for every invocation.

## Runner lifecycle

`run` builds all selected variants and stages their fixtures before starting
any calibration or measurement. A build or preparation failure stops the run
before any benchmarks execute.

For each prepared variant, the runner:

1. calibrates with pilot runs until internal time reaches at least 10 ms;
2. computes the iteration count for `--target-ms` (default 1000 ms);
3. runs one discarded warmup with that count;
4. takes `--repeats N` measurements (default 1), each in a fresh process
   with the same iteration count, and reports the median ns/iter.

Every invocation checks stdout and `BENCH_NS`. With more than one sample,
`--json` also includes each sample in `samples_ns_per_iter`, in run order.
The target duration applies to each sample, not the sum.

Calibration caps at `MAX_ITERS = 100_000_000`; if the cap is reached, the
runner reports that the target duration was not reached.

The build phase stages Julia sources but does not compile them ahead of time.
Julia warms up its JIT in each benchmark process before the timed loop.

## Per-language execution

| Language | Measured loop | In-process warmup |
|---|---|---|
| C | generated measurement block | 1 |
| PPC | generated C measurement block | 1 |
| C++ | generated measurement block | 1 |
| PPC (LLVM) | ppchibicc `--backend=llvm -O3` | 1 |
| Rust | generated measurement block | 1 |
| Julia | generated measurement block | 2 |
| Go | generated manual loop | 1 |

The generator emits the warmup and timed loop directly into each benchmark.
The body appears once in the generator template and twice in the generated
source; there is no harness call in the measured loop. `benchmarks/common/bench.h` only
provides the sink, nanosecond helper, and `BENCH_NS` report function. Warmup
evaluates the body before timing, so benchmark bodies should be
side-effect-free.

Go has no macros. The Go measurement block is generated as the manual loop
below; this lets the compiler inline `totalArea` and `Area` into the timed
loop. `bench.Run` was removed because its callback adds one call per iteration.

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

`.ppc` files are compiled as C. The `ppc` language has three toolchains:
`ppchibicc-native` (the default), `ppchibicc-llvm`, and `ppclang`.

```sh
./bench.py run shapes3 --lang ppc
```

Compiler resolution order:

1. `PPCHIBICC=/path/to/ppchibicc`
2. `ppchibicc` on `PATH`
3. `../pp-chibicc/bin/ppchibicc` relative to this repository

The same sources can be built through ppchibicc's LLVM backend:

```sh
./bench.py run shapes3 --lang ppc --toolchain ppchibicc-llvm
./bench.py disasm shapes4 --lang ppc --toolchain ppchibicc-llvm
```

`ppchibicc-llvm` uses `--backend=llvm -O3`; it finds `opt`/`llc` from
`PPCHIBICC_LLVM_OPT`/`PPCHIBICC_LLVM_LLC`, then unversioned tools, then
versioned tools such as `opt-21`/`llc-21`. The catalogue IR uses opaque
pointers, so LLVM 14 and older are rejected; the current sources are verified
with LLVM 23.1.6.

The open `case` variant of `shapes3` declares a generalization and adds its
specializations with syntax shared by ppchibicc and forked Clang. It
then supplies a handler for each shape:

```c
typedef struct Shape {} case {} Shape;
struct Shape + {
    struct Rect rect;
    struct Circle circle;
    struct Tri trian;
};

int ShapeArea<struct Shape *s>() { return 0; }
int ShapeArea<Shape.rect *s>() { return s->rect.w * s->rect.h; }
```

Objects are created with `create_spec(Shape.rect)` etc.; the timed loop calls
`ShapeArea<shapes[i]>()` for each of the 120 input objects. `ShapeName` uses
the same mechanism outside the timed loop. The `constness` axis applies to
both `case` and `union`; its `const` point appends `const` to the generalization
(`} const Shape;`). This closes the family and makes ppchibicc's closed-family
catalog available to the LLVM backend's default `switch` dispatch. Native
`auto` still uses the runtime table.

All PPC toolchains use `languages/ppc/support/CMakeLists.txt`, which builds
`.ppc` sources as GNU C17 with `-xc`. Each has a separate build directory.
For `ppchibicc-llvm`, CMake invokes ppchibicc, which invokes the LLVM tools.

### Forked Clang

From the checkout directory that contains both `llvm-project` and
`poly-benches`, build the fork's Clang and LLD (X86 example):

```sh
cmake -S llvm-project/llvm -B llvm-project/build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DLLVM_TARGETS_TO_BUILD=X86 \
    -DLLVM_ENABLE_PROJECTS='clang;lld'
cmake --build llvm-project/build --target clang lld

cd poly-benches
./bench.py run shapes3 --lang ppc --toolchain ppclang \
    --variant '*constness_open_scheme_case' '*scheme_c-*'
```

`ppclang` defaults to the sibling `llvm-project/build/bin/clang` and the
`ld.lld` next to it. Set `PPC_CLANG` and, if needed, `PPC_CLANG_LLD` to use
another build of the fork. Every PPC toolchain is offered the same variants.
The plain-C ports and `case/open` build with `ppclang`. The current fork
rejects the const and fixed-storage `union` shapes sources; without a
matching `--variant` filter, those are normal build errors.

## CPU frequency setup

The script sets the performance governor, disables turbo/boost, and pins every
CPU to its reported maximum:

```sh
sudo scripts/cpu-setup.sh
sudo scripts/cpu-setup.sh --dry-run
```

It sets every available `scaling_governor` to `performance`, sets
`energy_performance_preference=performance` when the driver exposes it, and
disables Intel turbo or AMD boost. It then writes each policy's
`scaling_max_freq` and `scaling_min_freq` to `cpuinfo_max_freq`, reads the
values back, and exits nonzero if the kernel does not accept the pin.

There is no turbo-enabled mode. There is also no separate no-boost maximum
file on `amd-pstate`; with turbo disabled the hardware may sustain a lower
frequency even when the policy requests the reported maximum. The pin persists
until changed; the script has no automatic restore.

The script writes sysfs directly and requires root. Containers or VMs may not
expose `cpufreq` or turbo controls.

Benchmarks are not CPU-pinned.

## Dependencies

Install the Python dependencies before running the harness:

```sh
python3 -m pip install -r requirements.txt
```

`./bench.py setup` delegates to native package managers:

- Go: `go mod download`
- Rust: `cargo fetch`
- Julia: `Pkg.instantiate()`
- C/C++/ppchibicc: no-op
- `ppclang`: checks that the fork's Clang and LLD executables are present

Graph generation additionally needs `matplotlib`:

```sh
python3 -m pip install matplotlib
```

Toolchains are prerequisites and are not installed by the runner. Add packages
with the normal ecosystem commands and commit the lockfiles.

## Commands

```sh
./bench.py list
./bench.py list --lang ppc --toolchain ppclang
./bench.py list --json
./bench.py gen shapes
./bench.py setup --lang go rust julia
./bench.py build shapes3 --lang c cpp --build-root build/my-toolchain
./bench.py run shapes3 --lang c cpp --build-root build/my-toolchain --no-build \
    --target-ms 50 --repeats 5
./bench.py run --lang c cpp go julia ppc rust

./bench.py run shapes3 --lang c cpp --variant 'arrangement_same_*' \
    --json /tmp/results.json
./bench.py clean
./bench.py clean --lang c cpp

./runs/compare_c_cpp_same_tu.py shapes3 --target-ms 200 --repeats 5
./runs/compare_n_of_alternatives.py shapes2 shapes3 --toolchain ppchibicc-llvm ppclang
./runs/compare_overlap.py --toolchain ppchibicc-llvm ppclang
```

`compare_c_cpp_same_tu.py` also writes
`artifacts/graphs/compare_c_cpp_same_tu/c-compiler-alternatives.png`,
`artifacts/graphs/compare_c_cpp_same_tu/cpp-compiler-alternatives.png`, and
`artifacts/graphs/compare_c_cpp_same_tu/results.json`. Each PNG has one
subplot per same-TU variant comparing GCC and Clang across the number of
alternatives. The comparison scripts need `matplotlib`; the runner does not.

`run --no-build` uses the commands and fixtures prepared by `build` in the
same `--build-root` (default: `build/`). It does not regenerate sources or
invoke the build tools. Build again after changes you want to measure, and
use separate roots when changing compilers. Language runtimes such as Julia
are still needed at measurement time.

Once measurement starts, `run` continues past individual measurement
failures and exits non-zero if any failed. Languages with no implementation
for a case are skipped. `--variant` matches catalog IDs by glob; use `list`
to see the IDs. The catalog and run JSON report `lang`, `toolchain`, and
`variant` separately; languages without selectable toolchains use `null`.
Results also include the merged axes.

`--toolchain` accepts one or more names. For a mixed-language selection it
only overrides the defaults of selected languages that register those names.
`clean` removes the build tree; `clean --lang ppc` removes all PPC toolchain
builds, and `clean --lang ppc --toolchain ppclang` removes only that toolchain.

Both comparison scripts build every selection before measuring, reuse their
build caches, and accept `--repeats N` to plot the median.
`compare_n_of_alternatives.py --toolchain` selects either or both PPC
toolchains without changing the other language baselines. Live runs default
to `ppchibicc-llvm`. Selecting `ppclang` plots PPC `case/open` in both same
and split layouts, in `ppc-clang-alternatives.png` and the combined graphs.
`--results` replay defaults to the PPC toolchains in the saved data and
does not require any compiler.

## Multidispatch overlap

The `overlap` suite scores each tuple by counting how many of the remaining
shapes intersect its first shape. Alternatives are introduced in this order:
disk, rectangle, point, horizontal segment, vertical segment. Intersections
are exact integer tests, not areas; touching counts as overlap.

The suite sweeps two to five dispatch arguments and two to five alternatives
per argument. Each timed pass contains 256 tuples. It uses every ordered type
signature when there are at most 64; larger cases use a deterministic sample
of 64, balanced across alternatives at each argument position. Only those
signatures are used in inputs and get concrete score handlers. The selected
handler calls the concrete geometry functions directly. Higher arity adds
geometry tests, so compare dispatch schemes at the same coordinates.

The driver and dispatcher are separate C, C++, and PPC translation units,
Go packages, or Rust crates. Julia uses a separate module/source and a
non-inlined method boundary, not a native translation unit. PPC uses open
`case` multimethods. Go uses type switches and staged interface calls. C uses
a tag switch and a flat function table indexed by the encoded tags. The
table assumes generated input and does not check for unpopulated slots.
C++ uses staged `std::visit` and staged virtual calls to avoid instantiating the
full Cartesian product in the sparse cases.

Run one case with `./bench.py run overlap-5x5`, or use `runs/compare_overlap.py`
for per-language 3D plots of arity, alternatives, and ns per tuple.
`combined-by-arity.png` has one subplot per measured arity, varying
alternatives. `combined-by-alternatives.png` has one subplot per measured
alternative count, varying arity. Both compare all selected languages and
share a logarithmic ns/tuple scale. The report accepts the usual language
and toolchain selections and `--results PATH` for compiler-free replay.

## Disassembly dumps

```sh
./bench.py disasm shapes3 --lang c cpp
./bench.py disasm --lang rust --full
./bench.py disasm --out /tmp/asm
```

`disasm` builds each selected implementation, then writes machine code to
`build/disasm/<bench>/<lang>-<variant>.asm`, or `<lang>-<toolchain>-<variant>.asm`
for languages with selectable toolchains (`--out` changes the root). It
exits non-zero if any dump failed.

Native benchmarks (C, C++, PPC, Rust) are dumped from the linked executable,
restricted to symbols defined by the benchmark target. Only benchmark-owned
code is included; CRT/libc code is not. `--full` dumps the whole executable
text section instead. Go uses `go tool objdump`; the default restricts output
to the `main` package.

Julia has no executable to disassemble. `Bench.dump_native` calls
`InteractiveUtils.code_native` after the timed loop for the specializations
that ran, writing Julia's JIT-emitted native code with instruction bytes. It
dumps `total_area`, the `Base._mapreduce` entry, the 6-arg
`Base.mapreduce_impl` specialization holding the hot loop, and the concrete
`area` methods. `--full` is rejected for Julia.

The hot function is often inlined. In that case its code is inside `main` (or
`main.main`/`shapes3_enum::main`) and the dump starts there. `objdump` output is
demangled and uses Intel syntax; Go keeps its native output syntax.

The native dumps require `objdump` and `nm` from binutils. See
[DISASM.md](DISASM.md) for the three-shape `shapes3` report and
[DISASM4.md](DISASM4.md) for the four-shape `shapes4` report. Each contains the
timed loops and dispatch sequences for every variant.

## Adding a language

Add a `languages/<name>/` package with these functions in `__init__.py`:

```python
def setup(support): ...
def build(root, out, bench, variant): ...
def command(root, out, bench, variant): ...
def disasm(root, out, bench, variant, full=False): ...  # returns text
```

The runner discovers packages automatically and adds them to `--lang`.
`setup` receives `languages/<name>/support/`, which also contains the files
staged into the generated project. `build`, `command`, and `disasm` receive
the generated workspace as `root`. A package with selectable toolchains
exports `TOOLCHAINS` and `DEFAULT_TOOLCHAIN`. The runner reads the registered
names and passes the selected name as a `toolchain` keyword to these hooks;
the language adapter resolves and invokes the compiler.

## Adding a benchmark

For a simple suite, put `main.c`, `main.cpp`, `main.ppc`, `main.go`, `main.rs`,
or `main.jl` under `suites/<name>/`. A `.j2` suffix makes a source a Jinja
template. Without axes, the directory defines one case with one default
implementation per language. Add `input.txt` and `expected.txt` if needed;
`input.txt.j2` and `expected.txt.j2` can vary with the axes.

Declare sweeps in `suite.toml`, or put the same TOML in a leading `{# bench`
comment in one template (close it with `#}`). For example:

```toml
[axes]
args = [1, 2, 3]
alternatives = [2, 3, 4]
```

This produces nine workload cases. Axis values are available through `axes`
in Jinja, for example `axes.alternatives`.
Put data shared by templates under `[workload]`, accessed as `workload`.
Jinja also has a `product` helper for Cartesian products. Import timing
macros from the relevant language package. For example, C and PPC use
`{% import 'languages/c/timing.j2' as timing %}` and emit the timed loop
with `{{ timing.measure('iters', 'total_area(shapes, n)') }}`.

Use `[[implementations]]` to declare implementation groups. A scalar in the
local `axes` table fixes that coordinate; an array sweeps it for that group
only. A local axis must not also be declared as a suite-wide axis.

```toml
[[implementations]]
language = "cpp"
axes = { scheme = ["virtual", "variant"], arrangement = "same" }
files = { "main.cpp" = "cpp/main.{{ axes.scheme }}.cpp.j2" }
```

The catalog merges the workload and implementation coordinates before
rendering source paths. Paths are relative to the suite directory or
`template_root`; a missing source is an error at that point. Generated file
names are explicit. The catalog derives each variant ID from its local axes,
so no `variant` label is needed. See `suites/shapes/suite.toml` for groups with
different file lists.

For generated fixtures, a `workload.py` can define `case_data(point)` to
return stdin, expected stdout, additional Jinja context, and an optional
per-iteration checksum. For cases that need custom planning, a `suite.py`
can instead define `cases(suite_dir)` yielding `Case` objects from
`benchgen.model`. Commit only the suite, templates, and authored fixtures.

## Historical execution report

This snapshot predates the coordinate-based variant IDs, the fixed
120-object workload, and the separate toolchain field. Do not compare its
timings directly to current runs.

```
bench            lang       variant            status          iters      ns/iter
shapes3          c          switch-same        ok          100000000          3.3
shapes3          c          switch-split       ok          100000000          6.6
shapes3          c          vtable-same        ok           95680824         12.0
shapes3          c          vtable-split       ok           83062100         12.0
shapes3          cpp        switch-same        ok          100000000          4.9
shapes3          cpp        switch-split       ok          100000000          7.4
shapes3          cpp        variant-same       ok          100000000          3.6
shapes3          cpp        variant-split      ok          100000000          7.4
shapes3          cpp        virtual-same       ok          100000000          7.8
shapes3          cpp        virtual-split      ok          100000000          8.0
shapes3          go         iface              ok           95891738         10.3
shapes3          go         switch             ok          100000000          5.8
shapes3          julia      abstract           ok          100000000          6.6
shapes3          julia      union              ok          100000000          4.8
shapes3          ppc        c-switch-same      ok           18085160         54.9
shapes3          ppc        c-switch-split     ok           18818694         52.7
shapes3          ppc        c-vtable-same      ok           17351079         56.7
shapes3          ppc        c-vtable-split     ok           17931457         56.6
shapes3          ppc        case-same          ok           16783839         59.0
shapes3          ppc        case-split         ok           16888970         57.9
shapes3          ppc        union-same         ok           17048694         57.9
shapes3          ppc        union-split        ok           17008199         58.6
shapes3          ppc_llvm   c-switch-same      ok          100000000          3.6
shapes3          ppc_llvm   c-switch-split     ok          100000000          6.6
shapes3          ppc_llvm   c-vtable-same      ok          100000000          7.9
shapes3          ppc_llvm   c-vtable-split     ok          100000000          7.9
shapes3          ppc_llvm   case-same          ok          100000000          8.0
shapes3          ppc_llvm   case-split         ok          100000000          8.2
shapes3          ppc_llvm   union-same         ok          100000000          7.3
shapes3          ppc_llvm   union-split        ok          100000000          7.6
shapes3          rust       dyn                ok          100000000          7.8
shapes3          rust       enum               ok          100000000          4.0
shapes4          c          switch-same        ok          100000000          5.4
shapes4          c          switch-split       ok          100000000          9.8
shapes4          c          vtable-same        ok          100000000          9.8
shapes4          c          vtable-split       ok          100000000          9.7
shapes4          cpp        switch-same        ok          100000000          6.2
shapes4          cpp        switch-split       ok           65631112         15.3
shapes4          cpp        variant-same       ok          100000000          8.6
shapes4          cpp        variant-split      ok           70223954         14.3
shapes4          cpp        virtual-same       ok          100000000          9.9
shapes4          cpp        virtual-split      ok           92682700         10.8
shapes4          go         iface              ok           73185124         13.6
shapes4          go         switch             ok          100000000          8.1
shapes4          julia      abstract           ok            6220900        160.5
shapes4          julia      union              ok          100000000          6.7
shapes4          ppc        c-switch-same      ok           15876374         61.2
shapes4          ppc        c-switch-split     ok           16257116         61.8
shapes4          ppc        c-vtable-same      ok           13790733         65.6
shapes4          ppc        c-vtable-split     ok           14731532         66.0
shapes4          ppc        case-same          ok           13904633         71.8
shapes4          ppc        case-split         ok           13649075         72.1
shapes4          ppc        union-same         ok           13792243         68.3
shapes4          ppc        union-split        ok           13669591         74.5
shapes4          ppc_llvm   c-switch-same      ok          100000000          8.1
shapes4          ppc_llvm   c-switch-split     ok           70384378         14.1
shapes4          ppc_llvm   c-vtable-same      ok          100000000          9.4
shapes4          ppc_llvm   c-vtable-split     ok          100000000          9.5
shapes4          ppc_llvm   case-same          ok           97683971          9.9
shapes4          ppc_llvm   case-split         ok           99794782          9.9
shapes4          ppc_llvm   union-same         ok           90975180         11.1
shapes4          ppc_llvm   union-split        ok           89833724         11.1
shapes4          rust       dyn                ok           89026052         11.0
shapes4          rust       enum               ok          100000000          6.0
```