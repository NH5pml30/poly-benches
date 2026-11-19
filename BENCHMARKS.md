# Dynamic polymorphism benchmark schemes

This file records the one-parameter dispatch schemes we want to compare across
languages. It is intentionally narrower than the existing `shapes` benchmark:
one `Shape` argument, one method (`area`), one container, no multimethods.

## Workload

Use the existing `data/shapes` workload:

- `input.txt` builds a mixed container of rectangles, circles, and triangles.
- `expected.txt` is the deterministic stdout.
- The timed loop repeatedly sums `area(shape)` over the container.
- Shapes are parsed and allocated before `BENCH`; the loop is allocation-free.

Every implementation must produce the same output and checksum. The runner
calibrates iterations per implementation, so fixed loop counts from
`4P-examples` are not copied.

## Scheme matrix

Each language gets the two idiomatic alternatives: a closed inline
representation and an open indirect representation. C++ additionally gets a
library sum type.

| Language | Variant | Scheme | Layout |
|---|---|---|---|
| C | `switch` | `enum` + `union` + `switch` | inline `struct Shape shapes[N]` |
| C | `vtable` | function-pointer table | `struct Shape *shapes[N]` |
| C++ | `switch` | manual `enum` + `union` + `switch` | inline `struct Shape shapes[N]` |
| C++ | `variant` | `std::variant` + `std::visit` | inline `std::vector<Shape>` |
| C++ | `virtual` | virtual method | pointer array |
| Rust | `enum` | `enum` + `match` | inline `Vec<Shape>` |
| Rust | `dyn` | `dyn Trait` | `Vec<Box<dyn Shape>>` |
| Go | `switch` | kind-tagged struct + `switch` | inline `[]Shape` |
| Go | `iface` | interface method | `[]Shape` interface |
| Julia | `union` | `Vector{Union{...}}` + methods | inline union vector |
| Julia | `abstract` | abstract type + dispatch | `Vector{Shape}` |
| PPC | `union` | `struct union` generalization + handlers | inline `Shape shapes[N]` |
| PPC | `case` | `struct case` generalization + handlers | `Shape *shapes[N]` |
| PPC | `c-switch` | plain C `enum` + `union` + `switch` | inline array |
| PPC | `c-vtable` | plain C function-pointer table | pointer array |

The C++ `switch` variant is a manual tag+union, not a set of concrete classes;
otherwise it would duplicate the `virtual` variant. The `variant` variant is
kept because it exercises the standard-library visitation path.

The PPC `c-switch` and `c-vtable` variants contain no PPC syntax. They are
compiled by `ppchibicc` as ordinary C to detect code-generation regressions in
the compiler itself.

All variants in this matrix are implemented at the source paths listed below.

## Layout and interpretation

The matrix deliberately compares layout plus dispatch:

- closed variants store shape values inline;
- open variants store pointers/references and pay an indirect call;
- Rust `dyn` stores fat pointers; `Box<dyn Trait>` is the owning form;
- Go interfaces store an itab/data pair, not a plain pointer;
- Julia `Union` may union-split rather than perform dynamic dispatch.

Report variants separately. Do not present the difference as pure dispatch
overhead unless layout-controlled variants are added later.

## Disassembly

`./bench.py disasm shapes --lang <lang>` dumps the machine code produced for
each variant under `build/disasm/shapes/`. Native variants are filtered to the
benchmark's own translation units; Julia dumps the JIT-emitted native code for
the specializations that ran. Use the dumps to check whether a closed variant
was inlined or an open variant kept an indirect call.

## Naming and runner model

Variants are named after the scheme (`switch`, `vtable`, `variant`, `virtual`,
`enum`, `dyn`, `iface`, `union`, `abstract`, `case`, `c-switch`, `c-vtable`).

Source paths use `shapes-<variant>`:

```text
c/shapes-switch/main.c
c/shapes-vtable/main.c
cpp/shapes-switch/main.cpp
cpp/shapes-variant/main.cpp
cpp/shapes-virtual/main.cpp
rust/src/bin/shapes-enum.rs
rust/src/bin/shapes-dyn.rs
go/cmd/shapes-switch/main.go
go/cmd/shapes-iface/main.go
julia/shapes-union.jl
julia/shapes-abstract.jl
ppc/shapes-union/*.ppc
ppc/shapes-case/*.ppc
ppc/shapes-c-switch/*.ppc
ppc/shapes-c-vtable/*.ppc
```

The runner reports `bench`, `lang`, and `variant` columns. `--lang` still
selects languages; all available variants for the selected language run.

## Compiler variants

The native PPC adapter (`--lang ppc`) uses `ppchibicc`:

1. `PPCHIBICC` environment variable
2. `ppchibicc` on `PATH`
3. `../pp-chibicc/bin/ppchibicc`

`--lang ppc_llvm` compiles the same PPC sources through ppchibicc's LLVM
backend (`--backend=llvm -O2`). It requires `opt` and `llc`; discovery uses
`PPCHIBICC_LLVM_OPT`/`PPCHIBICC_LLVM_LLC`, then unversioned tools, then
versioned tools (for example `opt-21`/`llc-21`).

The LLVM backend does not support `volatile` types yet, so the adapter builds
with `-DPOLYBENCH_NO_VOLATILE`; `common/bench.h` then uses a non-volatile sink.
The C variants above still provide the compiler-only baseline.

## Measurement rules

- Release builds.
- Parse/construct outside the timed loop.
- No allocation, formatting, or I/O inside the timed loop.
- One dispatch parameter; no multimethod variants here.
- Keep the checksum live.
- Use mixed shape order and at least one shuffled order when comparing branch
  behavior; the `4P-examples` fixed order is too predictable for that purpose.

## Four-shape threshold

`shapes4` mirrors the matrix with a fourth `Square` alternative (`square s`,
area `s * s`). It exists to observe switch-lowering thresholds; see
[DISASM4.md](DISASM4.md) for the generated dispatch code.
