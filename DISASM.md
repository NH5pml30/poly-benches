# Disassembly report: `shapes` dispatch

This report quotes the machine code that actually runs inside the timed loop
for every `shapes` variant. It is generated from:

```sh
./bench.py disasm shapes
./bench.py disasm shapes --lang ppc_llvm
```

The dumps live under `build/disasm/shapes/` and are not committed. Raw dumps
contain all functions from the benchmark's translation units; this report keeps
only the loop and dispatch sequences. Inlined code is taken from `main` (or the
language-specific equivalent); non-inlined helpers are quoted from their own
symbol.

> These dumps predate the `-same`/`-split` translation-unit split. Bare scheme
> names below mean the `-same` arrangement for C, C++, Rust, Go, and Julia and
> for PPC `c-switch`/`c-vtable`; they mean `-split` for PPC `case`/`union`.
> The new counterparts are not dumped here; re-run `./bench.py disasm shapes`
> to produce them. See [BENCHMARKS.md](BENCHMARKS.md#translation-unit-variants).

Toolchains used for these dumps:

| Language | Compiler / runtime |
|---|---|
| C | GCC 15.2, `-O3 -DNDEBUG` |
| C++ | Clang 21.1.8, `-O3 -DNDEBUG` |
| Go | Go 1.27.4 |
| Rust | rustc 1.100.0, release |
| Julia | Julia 1.13.4, JIT |
| PPC | ppchibicc `296005e` |
| PPC LLVM | ppchibicc `296005e`, LLVM 21.1.8, `--backend=llvm -O2` |

All loops below were located by the timing calls in the dump
(`clock_gettime`, `steady_clock::now`, `Instant::now`, or the Julia
`mapreduce_impl` entry), then followed to the repeated range-sum.

## Summary

| Language | Variant | Timed loop | Dispatch | Indirect transfer |
|---|---|---|---|---|
| C | `switch` | `main` | tag compare chain | no |
| C | `vtable` | `main` | vtable load, slot `+8` | yes |
| C++ | `switch` | `main` | tag compare chain | no |
| C++ | `variant` | `main` | `std::variant` index compare chain | no |
| C++ | `virtual` | `main` | vtable load, slot `+0x18` | yes |
| Go | `switch` | `main.main` | tag compare chain | no |
| Go | `iface` | `main.main` | itab load, slot `+0x18` | yes |
| Rust | `enum` | `shapes_enum::main` | discriminant compare chain | no |
| Rust | `dyn` | `shapes_dyn::main` | fat-pointer vtable load, slot `+0x20` | yes |
| Julia | `union` | `mapreduce_impl` (6-arg) | inline tag byte compare chain | no |
| Julia | `abstract` | `mapreduce_impl` (6-arg) | boxed pointer, type-id compare chain | no |
| PPC | `c-switch` | `total_area` → `shape_area` | tag compare chain | no |
| PPC | `c-vtable` | `total_area` | vtable load, slot `+8` | yes |
| PPC | `case` | `total_area` | dispatch table, tag-indexed | yes |
| PPC | `union` | `total_area` | dispatch table, tag-indexed | yes |
| PPC LLVM | `c-switch` | `main` | inline tag compare chain | no |
| PPC LLVM | `c-vtable` | `main` | vtable load, slot `+8` | yes |
| PPC LLVM | `case` | `main` | dispatch table, tag-indexed | yes |
| PPC LLVM | `union` | `main` | dispatch table, tag-indexed | yes |

No compiler emitted a jump table for the three-kind tag switch. The closed
variants use compare/branch chains. The open variants use a load of a
function-pointer table followed by an indirect call. The PPC `case` and `union`
generalizations also use a function-pointer table, but they index it with the
language's hidden runtime tag.

## C

### `switch` — `c/shapes-switch/main.c`

`total_area` is inlined into `main`; the timed loop is the range loop ending at
`1387`. `Shape` is 12 bytes (4-byte tag + 8-byte union).

```asm
134a: mov    edx,DWORD PTR [rax]      ; s->kind
134c: cmp    edx,0x1
134f: je     13e0                     ; CIRCLE
1355: cmp    edx,0x2
1358: jne    1330                     ; RECT (tag 0)
135a: mov    r8d,DWORD PTR [rax+4]    ; TRI: a
135e: imul   r8d,DWORD PTR [rax+8]    ;      * b
1363: add    rax,0xc
1367: mov    edx,r8d
136a: shr    edx,0x1f
136d: add    edx,r8d                   ; signed divide by 2
1370: sar    edx,1
1372: movsxd rdx,edx
1375: add    rcx,rdx
1378: cmp    rax,rsi
137b: jne    134a
...
1330: test   edx,edx
1332: jne    1341
1334: mov    edx,DWORD PTR [rax+4]    ; RECT: w
1337: imul   edx,DWORD PTR [rax+8]    ;       * h
133b: movsxd rdx,edx
133e: add    rcx,rdx
1341: add    rax,0xc
...
13e0: mov    edx,DWORD PTR [rax+4]    ; CIRCLE: r
13e3: imul   edx,edx
13e6: lea    edx,[rdx+rdx*2]          ; * 3
13ec: add    rcx,rdx
13ef: jmp    1341
```

The dispatch is two `cmp`/`je` tests plus a fallthrough for tag 0. The circle
branch is outlined at `13e0`; the rectangle branch is the fallthrough at
`1330`. There is no call and no table.

### `vtable` — `c/shapes-vtable/main.c`

`total_area` is inlined into `main`. Each element is a `Shape *`; the object
begins with a `ShapeVTable *`, and `area` is vtable slot 1 (`+8`).

```asm
1390: mov    r15,r13
1393: xor    ebx,ebx
13a0: mov    rdi,QWORD PTR [r15]      ; shapes[i]
13a3: add    r15,0x8
13a7: mov    rax,QWORD PTR [rdi]      ; shapes[i]->vt
13aa: call   QWORD PTR [rax+0x8]      ; ->area(shapes[i])
13ad: cdqe
13af: add    rbx,rax
13b2: cmp    r15,r12
13b5: jne    13a0
```

Two dependent loads (`shape`, then `vtable`) precede the indirect call. The
callee (`rect_area`/`circle_area`/`tri_area`) is selected only by the table
entry; there is no tag test in the caller.

## C++

### `switch` — `cpp/shapes-switch/main.cpp`

The manual tag+union loop is inlined into `main`. Like C, the tag is at offset
0 and the object size is 12 bytes.

```asm
184b: mov    r9d,DWORD PTR [rdi]      ; s.kind
184e: cmp    r9d,0x2
1852: je     1870                     ; TRI
1854: cmp    r9d,0x1
1858: je     1830                     ; CIRCLE
185a: xor    r8d,r8d
185d: test   r9d,r9d
1860: jne    183c                     ; invalid
1862: mov    r8d,DWORD PTR [rdi+8]    ; RECT: h
1866: imul   r8d,DWORD PTR [rdi+4]    ;       * w
186b: jmp    183c
...
1830: mov    r8d,DWORD PTR [rdi+4]    ; CIRCLE: r
1834: imul   r8d,r8d
1838: lea    r8d,[r8+r8*2]            ; * 3
183c: movsxd r8,r8d
183f: add    rsi,r8
1842: add    rdi,0xc                  ; next Shape
1846: cmp    rdi,r12
1849: je     1810
...
1870: mov    r9d,DWORD PTR [rdi+8]    ; TRI: b
1874: imul   r9d,DWORD PTR [rdi+4]    ;      * a
1879: mov    r8d,r9d
187c: shr    r8d,0x1f
1880: add    r8d,r9d
1883: sar    r8d,1
1886: jmp    183c
```

Same mechanism as C: compare-chain, no jump table.

### `variant` — `cpp/shapes-variant/main.cpp`

`std::variant<Rect,Circle,Tri>` stores an 8-byte payload followed by the
alternative index at `+8`. `std::visit` is fully inlined into `main`.

```asm
19d4: movzx  r9d,BYTE PTR [rdi+8]     ; variant index
19d9: mov    r8d,DWORD PTR [rdi]      ; first payload word
19dc: cmp    r9d,0x2
19e0: je     19b0                     ; Tri
19e2: cmp    r9d,0x1
19e6: jne    1a00                     ; Rect (index 0)
19e8: imul   r8d,r8d                  ; Circle: r*r
19ec: lea    r8d,[r8+r8*2]            ;         *3
19f0: jmp    19c5
...
1a00: imul   r8d,DWORD PTR [rdi+4]    ; Rect: w*h
1a05: jmp    19c5
...
19b0: imul   r8d,DWORD PTR [rdi+4]    ; Tri: a*b
19b5: mov    r9d,r8d
19b8: shr    r9d,0x1f
19bc: add    r9d,r8d
19bf: sar    r9d,1                    ; /2
19c2: mov    r8d,r9d
19c5: movsxd r8,r8d
19c8: add    rsi,r8
19cb: add    rdi,0xc
19cf: cmp    rdi,r14
19d2: je     1990
```

The library visitation path lowers to the same compare-chain, not a jump
table.

### `virtual` — `cpp/shapes-virtual/main.cpp`

The timed loop is inlined into `main`. Elements are
`std::unique_ptr<Shape>`; `area()` is vtable slot `+0x18` in this build.

```asm
2b00: mov    rdi,QWORD PTR [rbx]      ; unique_ptr -> Shape*
2b03: mov    rax,QWORD PTR [rdi]      ; vptr
2b06: call   QWORD PTR [rax+0x18]     ; virtual area()
2b09: cdqe
2b0b: add    rbp,rax
2b0e: add    rbx,0x8
2b12: cmp    rbx,r15
2b15: jne    2b00
```

The load of the object pointer, the load of its vptr, and the indexed load of
the method are all in the loop. The `+0x18` slot is the `area` entry; the
adjacent `+0x10` slot is `name` (used by the formatting loop, not the timed
loop).

## Go

### `switch` — `go/cmd/shapes-switch/main.go`

The timed loop is in `main.main`; `totalArea` and `Shape.Area` are inlined.
`Shape` is a 48-byte struct with the tag at offset 0. The value receiver
`Area()` forces a 48-byte copy of the element into the main frame. There is no
callback in the timed loop.

```asm
main.go:101 0x49ec65  CALL   time.Now
main.go:103 0x49ec8f  TESTQ  DX, DX        ; remaining iterations
main.go:103 0x49ec92  JLE    0x49ed45
main.go:55  0x49ecad  TESTQ  R8, R8        ; remaining shapes
main.go:55  0x49ecb0  JLE    0x49ec83
main.go:55  0x49ecb2  LEAQ   0x78(SP), R13
main.go:55  0x49ecb7  MOVUPS 0(DI), X14      ; copy Shape (48 bytes)
...
main.go:42  0x49ecd4  MOVZX  0x78(SP), R13  ; s.kind
main.go:43  0x49ecda  TESTL  R13, R13
main.go:44  0x49ecef  IMULQ  R15, R13       ; RECT: w*h
...
main.go:45  0x49ecf5  CMPL   R13, $0x1
main.go:46  0x49ed03  IMULQ  R15, R15       ; CIRCLE: r*r
main.go:46  0x49ed07  LEAQ   0(R15)(R15*2), R13 ; *3
...
main.go:47  0x49ed0d  CMPL   R13, $0x2
main.go:48  0x49ed23  IMULQ  R13, R15       ; TRI: a*b
...
main.go:104 0x49ec83  ADDQ   R11, SI        ; accumulate
main.go:106 0x49ed4a  CALL   time.Since
```

The switch is a tag compare chain. The 48-byte copy is visible in the loop; a
pointer-based Go variant would avoid it.

### `iface` — `go/cmd/shapes-iface/main.go`

The timed loop is in `main.main`; `totalArea` is inlined into it. An interface
value is an `(itab, data)` pair; `Area` is the first method in the itab's
function table, at `itab+0x18`.

```asm
main.go:82  0x49eea9  CALL   time.Now
main.go:84  0x49eeeb  TESTQ  DX, DX        ; remaining iterations
main.go:84  0x49eef3  JLE    0x49ef8f
main.go:36  0x49ef0c  MOVQ   R8, 0xb0(SP)
main.go:36  0x49ef21  MOVQ   0x8(DI), AX     ; data pointer
main.go:36  0x49ef25  MOVQ   0(DI), CX       ; itab
main.go:37  0x49ef28  MOVQ   0x18(CX), CX    ; itab->Fun[0] == Area
main.go:37  0x49ef2c  CALL   CX              ; Area(data)
main.go:36  0x49ef36  ADDQ   $0x10, DI       ; next interface value
...
main.go:85  0x49eedf  ADDQ   R12, SI        ; accumulate
main.go:87  0x49ef8f  CALL   time.Since
```

No tag test is emitted in the loop: the itab lookup and indirect call replace
the switch.

## Rust

### `enum` — `rust/src/bin/shapes-enum.rs`

`total_area` and the iteration are inlined into `shapes_enum::main`. The enum
is 24 bytes: an 8-byte discriminant at `-0x10` from the payload pointer, then
16 bytes of payload. The timed loop is below the warmup loop and after the
`Instant::now` call at `17161`.

```asm
17190: inc    rcx                       ; outer iteration
17193: add    rdx,rsi                   ; accumulate iteration total
1719b: cmp    rcx,rbx
1719e: je     171ff
171a0: mov    rdi,rax                   ; first Shape
171a3: mov    r8,r15                    ; count
171a6: xor    esi,esi                   ; range total
171c7: add    rdi,0x18                  ; next Shape
171cb: dec    r8
171ce: je     17190
171d0: mov    r10,QWORD PTR [rdi-0x10]  ; discriminant
171d4: mov    r9,QWORD PTR [rdi-0x8]   ; payload word
171d8: cmp    r10,0x2
171dc: je     171b0                    ; Tri
171de: cmp    r10d,0x1
171e2: jne    171f0                    ; Rect (tag 0)
171e4: imul   r9,r9                    ; Circle: r*r
171e8: lea    r9,[r9+r9*2]              ;         *3
171ec: jmp    171c4
...
171f0: imul   r9,QWORD PTR [rdi]        ; Rect: w*h
171f4: jmp    171c4
...
171b0: imul   r9,QWORD PTR [rdi]        ; Tri: a*b
171b4: mov    r10,r9
171b7: shr    r10,0x3f
171bb: add    r10,r9
171be: sar    r10,1                     ; /2
171c1: mov    r9,r10
171c4: add    rsi,r9                    ; range total
```

The closed enum is a discriminant compare chain. There is an independent
warmup copy of the same loop before `Instant::now`; the addresses above are the
timed copy.

### `dyn` — `rust/src/bin/shapes-dyn.rs`

`Box<dyn Shape>` is a fat pointer: `(data, vtable)` in 16 bytes. `total_area`
and the iteration are inlined into `shapes_dyn::main`. `area` is vtable slot
`+0x20`; `name` is `+0x18`.

```asm
17670: mov    r13,QWORD PTR [rsp+0x30]   ; current shapes slice
17675: xor    r12d,r12d                   ; range total
17680: mov    rdi,QWORD PTR [r13-0x8]    ; Box data pointer
17684: mov    rax,QWORD PTR [r13]        ; Box vtable
17688: call   QWORD PTR [rax+0x20]       ; Shape::area
1768b: add    r12,rax
1768e: add    r13,0x10                   ; next fat pointer
17692: dec    rbp
17695: jne    17680
17697: inc    r15                        ; outer iteration
1769a: add    rbx,r12                    ; accumulate
1769d: mov    QWORD PTR [rsp],rbx
176a1: cmp    r15,QWORD PTR [rsp+0x10]
176ab: jne    17670
```

The two loads (vtable, then slot) and the indirect call are inside the inner
loop. The earlier `+0x20`/`+0x18` calls in the dump are the formatting loop;
the timed loop is this one.

## Julia

Julia's `sum(area, shapes)` compiles to `total_area` →
`Base._mapreduce` → `Base.mapreduce_impl`. The 5-arg `mapreduce_impl` only
chooses a block size and calls the 6-arg method; the loop is in the 6-arg
specialization that the dump now includes.

The `Union` vector stores a tag byte and inline payload; the abstract vector
stores boxed pointers. Both hot loops are fully inlined `area` dispatch.

### `union` — `julia/shapes-union.jl`

From `mapreduce_impl(area, +, shapes, lo, hi, block)`:

```asm
d593  movzx r10d, byte ptr [rcx + rsi]  ; union tag byte
d598  mov   r9, qword ptr [rdi - 8]     ; payload word 0
d59c  mov   r8, qword ptr [rdi]         ; payload word 1
d59f  cmp   r10d, 1
d5a3  je    L448                         ; rect path
d5a5  test  r10d, r10d
d5a8  jne   L512                         ; other path
d5aa  imul  r9, r9                       ; circle: r*r
d5ae  lea   r8, [r9 + 2*r9]              ;         *3
d5b2  jmp   L452
...
L448:
d580  imul  r8, r9                       ; rect: w*h
...
L512:
d5c0  imul  r8, r9                       ; triangle: a*b
d5c4  mov   r9, r8
d5c7  shr   r9, 63
d5cb  add   r9, r8
d5ce  sar   r9                           ; /2
d5d1  mov   r8, r9
d5d4  jmp   L452
L452:
d584  add   rax, r8                      ; accumulate
d587  inc   rsi
d58a  add   rdi, 16                      ; next payload pair
d58e  cmp   rdx, rsi
d591  je    L534
```

The payload is read inline; only a tag-byte load and compare-chain are needed.
The tag values are Julia's union tags, not the source declaration order.

### `abstract` — `julia/shapes-abstract.jl`

From the 6-arg `mapreduce_impl` specialization. Each element is a boxed
pointer; Julia emits a type-id compare chain for the three possible `Shape`
subtypes, with a method-error fallback.

```asm
L630:
db76  mov   r11, qword ptr [rcx + 8*rsi] ; boxed Shape pointer
db7a  test  r11, r11
db7d  je    L698                          ; undefined reference
db7f  mov   rbx, qword ptr [r11 - 8]      ; concrete type id
db83  and   rbx, -16
db87  cmp   rbx, r8
db8a  je    L688                          ; one concrete type
db8c  cmp   rbx, r9
db8f  je    L608                          ; another concrete type
db91  cmp   rbx, r10
db94  jne   L710                          ; method error
db96  mov   r14, qword ptr [r11 + 8]
db9a  imul  r14, qword ptr [r11]
...
L688:
dbb0  mov   rbx, qword ptr [r11 + 8]
dbb4  imul  rbx, qword ptr [r11]         ; rect
...
L608:
db60  mov   r11, qword ptr [r11]
db63  imul  r11, r11
db67  lea   rbx, [r11 + 2*r11]           ; circle *3
```

The dispatch remains inlined, but it now depends on the runtime type id of
each boxed element. The alternative path reaches
`jl_f_throw_methoderror`; no dynamic `jl_apply_generic` call is needed for
these three known subtypes in this build.

## PPC

PPC code is emitted by ppchibicc without optimization, so loop bodies are
stack-heavy. The dispatch sequence is still visible. `total_area` is a real
function (not inlined); `main` calls it through a register loaded with its
address.

### `c-switch` — `ppc/shapes-c-switch/main.ppc`

`total_area` calls `shape_area`; `shape_area` reads the tag at `Shape+0`.

```asm
401826: lea    rax,[rip+0x21d]        ; &total_area
40182f: mov    r10,rax
401839: call   r10
...
401b86: movsxd rax,DWORD PTR [rax]   ; s->kind
401b89: cmp    eax,0x2
401b8c: je     401c16                 ; TRI
401b92: cmp    eax,0x1
401b95: je     401bd7                 ; CIRCLE
401b97: cmp    eax,0x0
401b9a: je     401ba1                 ; RECT
401b9c: jmp    401c55                 ; invalid
```

The call target is a constant address; the only dynamic choice is the tag
chain inside `shape_area`.

### `c-vtable` — `ppc/shapes-c-vtable/main.ppc`

`total_area` loads the object pointer, then the vtable, then slot `+8`:

```asm
401cb3: add    rax,rdi                ; shapes[i]
401cb6: mov    rax,QWORD PTR [rax]    ; Shape*
401cb9: add    rax,0x0
401cbd: mov    rax,QWORD PTR [rax]    ; ->vt
401cc0: add    rax,0x8
401cc4: mov    rax,QWORD PTR [rax]    ; vt->area
...
401cd2: call   r10                    ; indirect
```

This is the same table-slot mechanism as C's vtable, with ppchibicc's extra
stack traffic around the expression.

### `case` — `ppc/shapes-case/main.ppc`

`ShapeArea<shapes[i]>()` lowers to an index into the generated dispatch table
`__ppc_ShapeArea_table`. The hidden tag is the first `int` of the pointed-to
object.

```asm
40214c: movsxd rax,DWORD PTR [rax]    ; hidden tag
402152: imul   rax,0x8                ; tag * sizeof(handler)
402158: lea    rax,[rip+0x46e9]       ; &__ppc_ShapeArea_table
40215f: mov    rax,QWORD PTR [rax]    ; table base
402163: add    rax,rdi                ; + tag*8
402166: mov    rax,QWORD PTR [rax]    ; handler
...
402174: call   r10                    ; indirect
```

### `union` — `ppc/shapes-union/main.ppc`

The inline generalization uses a 32-byte object (`0x20` stride) and the same
tag-indexed table.

```asm
40392e: mov    rax,0x20               ; sizeof(Shape)
403941: imul   rax,rdi                ; i * stride
403946: mov    rax,QWORD PTR [rax]    ; array base
40394e: add    rax,rdi                ; &shapes[i]
...
403974: movsxd rax,DWORD PTR [rax]    ; hidden tag
40397b: imul   rax,0x8
403980: lea    rax,[rip+0x3d01]       ; &__ppc_ShapeArea_table
403987: mov    rax,QWORD PTR [rax]
40398b: add    rax,rdi
40398e: mov    rax,QWORD PTR [rax]    ; handler
...
40399c: call   r10
```

The `case` variant stores an array of pointers; the `union` variant stores the
32-byte objects inline. Both dispatch through the same generated table shape,
so the difference is layout (pointer indirection and cache footprint), not
dispatch mechanism.

## PPC LLVM

These dumps come from ppchibicc's LLVM backend at `-O2`. The adapter defines
`POLYBENCH_NO_VOLATILE` because the backend does not support `volatile`; the
warmup sink is therefore non-volatile. LLVM inlines the timed loop into
`main`, so unlike native ppchibicc there is no separate `total_area` frame to
inspect. The standalone `total_area` symbol contains no dispatch or area
arithmetic in the `c-switch` dumps.

### `c-switch` — `ppc/shapes-c-switch/main.ppc`

`main` performs the tag chain and area arithmetic directly:

```asm
40142b: mov    r10d,DWORD PTR [rdi]   ; kind
40142e: cmp    r10d,0x2
401432: je     ...                     ; TRI
401434: cmp    r10d,0x1
401438: je     ...                     ; CIRCLE
40143a: xor    r9d,r9d
40143d: test   r10d,r10d
401440: jne    ...                     ; default
401442: mov    r9d,DWORD PTR [rdi+0x8]
401446: imul   r9d,DWORD PTR [rdi+0x4] ; RECT
```

### `c-vtable` — `ppc/shapes-c-vtable/main.ppc`

The loop still does the two dependent loads and calls slot `+8`:

```asm
401430: mov    rdi,QWORD PTR [r14]   ; Shape*
401433: mov    rax,QWORD PTR [rdi]   ; ->vt
401436: call   QWORD PTR [rax+0x8]   ; vt->area
```

LLVM removes native ppchibicc's extra stack traffic around the expression.

### `case` — `ppc/shapes-case/main.ppc`

`main` keeps the generated handler table and indexes it by the hidden tag:

```asm
4014c0: mov    rdi,QWORD PTR [r13]    ; shapes[i]
4014c4: mov    rax,QWORD PTR [rbp]    ; table base
4014c8: movsxd rcx,DWORD PTR [rdi]    ; hidden tag
4014cb: call   QWORD PTR [rax+rcx*8]  ; handler
```

### `union` — `ppc/shapes-union/main.ppc`

The same table lookup, with the 32-byte inline object stride:

```asm
401a60: mov    rax,QWORD PTR [rbp]    ; table base
401a64: movsxd rcx,DWORD PTR [r14]    ; hidden tag
401a67: mov    rdi,r14
401a6a: call   QWORD PTR [rax+rcx*8]  ; handler
401a72: add    r14,0x20               ; sizeof(Shape)
```

The `case` variant stores pointers; `union` stores the 32-byte objects
inline. Both use one 8-byte table slot per tag.

## Cross-variant call sites

| Call | Table/slot | Receiver load |
|---|---|---|
| C `vtable` | `[vt+8]` | `Shape *` |
| C++ `virtual` | `[vptr+0x18]` | `unique_ptr<Shape>` |
| Go `iface` | `[itab+0x18]` | `(itab, data)` |
| Rust `dyn` | `[vtable+0x20]` | `(data, vtable)` |
| PPC `c-vtable` | `[vt+8]` | `Shape *` |
| PPC `case`/`union` | `table[tag]` | tag in object |
| PPC LLVM `c-vtable` | `[vt+8]` | `Shape *` |
| PPC LLVM `case`/`union` | `table[tag]` | tag in object |

## Notes

- All snippets are from `build/disasm/shapes/` generated on this machine.
  Addresses and register allocation are build-specific; the mechanism is what
  matters.
- The C, C++, and Rust closed variants are fully inlined. The dump therefore
  shows the loop inside `main` rather than a `total_area` symbol.
- PPC is the exception: native ppchibicc emits `total_area` and `shape_area`
  as separate functions and calls them from `main`.
- PPC LLVM dumps use `ppchibicc --backend=llvm -O2`; the LLVM backend rejects
  `volatile`, so the build defines `POLYBENCH_NO_VOLATILE`. LLVM inlines the
  timed loop into `main`; the `c-switch` dump's standalone `total_area` has
  no dispatch or area arithmetic.
- Julia's `mapreduce_impl` is an internal Base API. The dump pins the 6-arg
  specialization by signature; a Julia version change can alter the loop
  structure.
- Go's `switch` copy of the 48-byte value is a property of the benchmark's
  value receiver, not of the tag dispatch itself.
