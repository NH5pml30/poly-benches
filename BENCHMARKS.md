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

| Language | Scheme | TU variants | Layout |
|---|---|---|---|
| C | `switch`: `enum` + `union` + `switch` | `same`, `split` | inline `struct Shape shapes[N]` |
| C | `vtable`: function-pointer table | `same`, `split` | `struct Shape *shapes[N]` |
| C++ | `switch`: manual `enum` + `union` + `switch` | `same`, `split` | inline `struct Shape shapes[N]` |
| C++ | `variant`: `std::variant` + `std::visit` | `same`, `split` | inline `std::vector<Shape>` |
| C++ | `virtual`: virtual method | `same`, `split` | pointer array |
| Rust | `enum`: `enum` + `match` | `same`, `split` | inline `Vec<Shape>` |
| Rust | `dyn`: `dyn Trait` | `same`, `split` | `Vec<Box<dyn Shape>>` |
| Go | `switch`: kind-tagged struct + `switch` | — | inline `[]Shape` |
| Go | `iface`: interface method | — | `[]Shape` interface |
| Julia | `union`: `Vector{Union{...}}` + methods | — | inline union vector |
| Julia | `abstract`: abstract type + dispatch | — | `Vector{Shape}` |
| PPC | `union`: `struct union` generalization + handlers | `same`, `split` | inline `Shape shapes[N]` |
| PPC | `case`: `struct case` generalization + handlers | `same`, `split` | `Shape *shapes[N]` |
| PPC | `c-switch`: plain C `enum` + `union` + `switch` | `same`, `split` | inline array |
| PPC | `c-vtable`: plain C function-pointer table | `same`, `split` | pointer array |

The C++ `switch` variant is a manual tag+union, not a set of concrete classes;
otherwise it would duplicate the `virtual` variant. The `variant` variant is
kept because it exercises the standard-library visitation path.

The PPC `c-switch` and `c-vtable` variants contain no PPC syntax. They are
compiled by `ppchibicc` as ordinary C to detect code-generation regressions in
the compiler itself.

All variants in this matrix are implemented at the source paths listed below.

## Translation-unit variants

Native schemes are built in two arrangements. The suffix is part of the
variant name:

- `-same`: the dispatch layer is textually in the benchmark translation unit
  (`main.c`/`main.cpp`/`main.ppc`, or the same Rust crate as the timed loop);
- `-split`: the dispatch layer is compiled as a second translation unit, and
  `main` keeps only parsing, `total_area`, and `BENCH`.

`total_area` stays in the benchmark TU in both arrangements, so the timed loop
itself is not moved across the boundary. Only the per-shape dispatch
(`shape_area`, `ShapeArea<>` handlers, `area()` bodies) moves.

The sources are duplicated on purpose: each arrangement is a standalone
directory (`.c`/`.cpp`/`.ppc`) or file (Rust), so a variant can be read and
changed without a build-system switch. C and C++ use `-O3 -DNDEBUG` without
LTO; LTO would erase the boundary and is not used.

Rust has no file-level translation units. `enum-split` is the same single
crate/bin as `enum-same`, but `area()`/`name()` carry `#[inline(never)]`; that
is the only reliable way to stop rustc from inlining the dispatch body at
`-O3`. Without the attribute even a separate library crate is inlined back into
the caller, so a crate split adds ceremony (and GOT-indirect calls) without a
cleaner measurement. `dyn-split` is source-identical to `dyn-same`: dyn
dispatch is already indirect, so there is nothing to keep out of line.

PPC `case`/`union` currently use open (non-`const`) generalizations. For open
types ppchibicc disables its local closed-family catalog, so `-same` and
`-split` emit the same runtime-table dispatch; the difference appears only if a
closed generalization variant is added. `c-switch`/`c-vtable` are plain C:
native ppchibicc has no optimizer, while the LLVM backend can inline across the
boundary at `-O2`.

Go has no such axis (a package is compiled as a unit and inline bodies travel
in export data). Julia JIT-compiles each specialization, so there is no
translation-unit boundary either.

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
benchmark's own translation units. Julia dumps the JIT-emitted native code for
the specializations that ran. Use the `-same`/`-split` dumps to check whether a
dispatch body was inlined or arrived as a cross-unit call.

## Naming and runner model

Variants are named after the scheme (`switch`, `vtable`, `variant`, `virtual`,
`enum`, `dyn`, `iface`, `union`, `abstract`, `case`, `c-switch`, `c-vtable`)
plus the translation-unit suffix where the axis exists:

```text
c/shapes-switch-same/main.c
c/shapes-switch-split/{main.c,shape-area.c,shape-area.h}
c/shapes-vtable-same/main.c
c/shapes-vtable-split/{main.c,shape-area.c,shape-area.h}
cpp/shapes-switch-same/main.cpp
cpp/shapes-switch-split/{main.cpp,shape-area.cpp,shape-area.h}
cpp/shapes-variant-same/main.cpp
cpp/shapes-variant-split/{main.cpp,shape-area.cpp,shape-area.h,shapes.cpp,shapes.h}
cpp/shapes-virtual-same/main.cpp
cpp/shapes-virtual-split/{main.cpp,shape-area.cpp,shape-area.h}
rust/src/bin/shapes-enum-same.rs
rust/src/bin/shapes-enum-split.rs
rust/src/bin/shapes-dyn-same.rs
rust/src/bin/shapes-dyn-split.rs
go/cmd/shapes-switch/main.go
go/cmd/shapes-iface/main.go
julia/shapes-union.jl
julia/shapes-abstract.jl
ppc/shapes-union-split/{main.ppc,shape-area.ppc,shape.h}
ppc/shapes-union-same/{main.ppc,shape-area.inc,shape.h}
ppc/shapes-case-split/{main.ppc,shape-area.ppc,shape.h}
ppc/shapes-case-same/{main.ppc,shape-area.inc,shape.h}
ppc/shapes-c-switch-same/main.ppc
ppc/shapes-c-switch-split/{main.ppc,shape-area.ppc,shape-area.h}
ppc/shapes-c-vtable-same/main.ppc
ppc/shapes-c-vtable-split/{main.ppc,shape-area.ppc,shape-area.h}
```

`shapes4` mirrors these paths with a `shapes4-` prefix.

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
versioned tools (for example `opt-21`/`llc-21`). LLVM 15 or newer is required
(opaque pointers); the current tree is verified with LLVM 23.1.6.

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
