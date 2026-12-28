# Dynamic polymorphism benchmark schemes

This file records the one-parameter dispatch schemes we want to compare across
languages. It is intentionally narrower than the existing `shapes3` benchmark:
one `Shape` argument, one method (`area`), one container, no multimethods.

## Workload

Use the generated `build/workspace/data/shapes3` workload:

- `input.txt` builds a mixed container of rectangles, circles, and triangles.
- `expected.txt` is the deterministic stdout.
- The timed loop repeatedly sums `area(shape)` over the container.
- Shapes are parsed and allocated before the timed loop; the loop is allocation-free.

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
| Rust | `enum`: `enum` + `match` | — | inline `Vec<Shape>` |
| Rust | `dyn`: `dyn Trait` | — | `Vec<Box<dyn Shape>>` |
| Go | `switch`: kind-tagged struct + `switch` | — | inline `[]Shape` |
| Go | `iface`: interface method | — | `[]Shape` interface |
| Julia | `union`: `Vector{Union{...}}` + methods | — | inline union vector |
| Julia | `abstract`: abstract type + dispatch | — | `Vector{Shape}` |
| PPC | `union`: open `struct union` generalization + handlers | `same`, `split` | `Shape *shapes[N]` |
| PPC | `union-const`: closed `struct union ... const` + handlers | `same`, `split` | `Shape *shapes[N]` |
| PPC | `case`: open `struct case` generalization + handlers | `same`, `split` | `Shape *shapes[N]` |
| PPC | `case-const`: closed `struct case ... const` + handlers | `same`, `split` | `Shape *shapes[N]` |
| PPC | `c-switch`: plain C `enum` + `union` + `switch` | `same`, `split` | inline array |
| PPC | `c-vtable`: plain C function-pointer table | `same`, `split` | pointer array |

The C++ `switch` variant is a manual tag+union, not a set of concrete classes;
otherwise it would duplicate the `virtual` variant. The `variant` variant is
kept because it exercises the standard-library visitation path.

The PPC `c-switch` and `c-vtable` variants contain no PPC syntax. They are
compiled by `ppchibicc` as ordinary C to detect code-generation regressions in
the compiler itself.

All variants in this matrix are rendered to the workspace paths listed below.

## Translation-unit variants

C, C++, and PPC schemes are built in two arrangements. The suffix is part of
the variant name:

- `-same`: the dispatch layer is textually in the benchmark translation unit
  (`main.c`/`main.cpp`/`main.ppc`);
- `-split`: the dispatch layer is compiled as a second translation unit, and
  `main` keeps only parsing, `total_area`, and the generated measurement block.

`total_area` stays in the benchmark TU in both arrangements, so the timed loop
itself is not moved across the boundary. Only the per-shape dispatch
(`shape_area`, `ShapeArea<>` handlers, `area()` bodies) moves.

Each arrangement renders into a standalone directory. Edit the templates,
not the generated sources. C and C++ use `-O3 -DNDEBUG` without LTO; LTO
would erase the boundary and is not used.

Rust has no translation-unit variants in this matrix. rustc inlines crate-wide
at `-O3`; a separate library crate did not stop it. The `-noinline` variants
add `#[inline(never)]` to the `area` methods in the same crate. That measures
an inlining switch, not a translation-unit boundary; the plain `enum`/`dyn`
variants are the inlinable arm. A crate split would add a build boundary
without stopping inlining.

PPC `case`/`union` come in open and closed forms. The open forms omit `const`;
ppchibicc disables its local closed-family catalog for them, so `-same` and
`-split` emit the same runtime-table dispatch. The `case-const`/`union-const`
forms close the generalization with a trailing `const`, making ppchibicc's
closed-family catalog available. Native `auto` dispatch is still `runtime`, so
the native `-same`/`-split` pair keeps the same table path; under `ppc_llvm`
(LLVM `auto` is `switch`) the split changes inlining and dispatch lowering.
`c-switch`/`c-vtable` are plain C:
native ppchibicc has no optimizer; the LLVM backend inlines within a benchmark
translation unit at `-O2`. Split helpers remain separate objects and are called
across the TU boundary because the build does not use LTO.

Go has no TU axis (a package is compiled as a unit and inline bodies travel in
export data). The `-noinline` variants add `//go:noinline` to the `Area`
handlers in the same package; they measure handler inlining, not a package
split.

Julia JIT-compiles each specialization, so there is no translation-unit
boundary. Its `-noinline` variants add `Base.@noinline` to the `area` methods.
They measure handler inlining; `abstract` dispatch is already indirect, while
`union` normally benefits from inlining/union-splitting.

## Layout and interpretation

The matrix deliberately compares layout plus dispatch:

- tagged and sum-type baselines generally store values inline;
- the PPC generalizations use a pointer array, including the closed forms;
- Rust `dyn` stores fat pointers; `Box<dyn Trait>` is the owning form;
- Go interfaces store an itab/data pair, not a plain pointer;
- Julia `Union` may union-split rather than perform dynamic dispatch.

Report variants separately. Do not present the difference as pure dispatch
overhead unless layout-controlled variants are added later.

## Disassembly

`./bench.py disasm shapes3 --lang <lang>` dumps the machine code produced for
each variant under `build/disasm/shapes3/`. Native variants are filtered to the
benchmark's own translation units. Julia dumps the JIT-emitted native code for
the specializations that ran. Use the `-same`/`-split` dumps to check whether a
dispatch body was inlined or arrived as a cross-unit call.

## Selecting implementations

The suite-wide `alternatives` sweep applies to every implementation.
Each implementation group in `suites/shapes/suite.toml` sweeps only its
own `scheme` and `arrangement` values, with an explicit output file list.
For example, the C++ virtual split point selects `cpp/main.virtual.cpp.j2`
and builds `main.cpp` and `shape-area.cpp` as separate translation units.
Each C and C++ scheme has a complete `main` template showing its own setup,
storage, and timed loop. The plain-C PPC points reuse the C templates.

Use `./bench.py list` for the generated IDs (for example
`arrangement_split_scheme_virtual`), `--lang` to select adapters, and
`--variant` to match their IDs by glob. Use `./bench.py list --json` to
inspect the coordinates directly. The historical disassembly reports use
the previous short variant labels.

## Compiler variants

The native PPC adapter (`--lang ppc`) uses `ppchibicc`:

1. `PPCHIBICC` environment variable
2. `ppchibicc` on `PATH`
3. `../pp-chibicc/bin/ppchibicc`

`--lang ppc_llvm` compiles the same PPC sources through ppchibicc's LLVM
backend (`--backend=llvm -O2`). It requires `opt` and `llc`; discovery uses
`PPCHIBICC_LLVM_OPT`/`PPCHIBICC_LLVM_LLC`, then unversioned tools, then
versioned tools (for example `opt-21`/`llc-21`). LLVM 15 or newer is required
(opaque pointers); the disassembly report snapshot was generated with LLVM
23.1.6, while the current host may use a different version.

The C variants above still provide the compiler-only baseline.

## Measurement rules

- Release builds.
- Parse/construct outside the timed loop.
- No allocation, formatting, or I/O inside the timed loop.
- One dispatch parameter; no multimethod variants here.
- Keep the checksum live.
- Use mixed shape order and at least one shuffled order when comparing branch
  behavior; the `4P-examples` fixed order is too predictable for that purpose.

## Shape-count sweep

`shapes2` is the two-alternative case (rect, circle), `shapes3` .. `shapes10`
add alternatives in order. They exist to observe switch-lowering and dispatch
thresholds as the number of alternatives grows; see [DISASM4.md](DISASM4.md)
for the four-shape dispatch snapshot.

The `alternatives` sweep and the implementation file lists are declared in
`suites/shapes/suite.toml`. The Jinja templates generate the source code;
`workload.py` supplies the fixtures and the reference result. Use
`./bench.py gen shapes` to inspect the generated files, or
`./bench.py list --json` to read the axes and variants without generating files.
