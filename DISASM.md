# Disassembly report: `shapes3` dispatch

This report quotes the machine code that actually runs inside the timed loop
for every `shapes3` variant, including the `-same`/`-split` translation-unit
pairs and the closed `case-const`/`union-const` variants. It is generated from:

```sh
./bench.py disasm shapes3
./bench.py disasm shapes3 --lang ppc --toolchain ppchibicc-llvm
```

The dumps live under `build/disasm/shapes3/` and are not committed. Raw dumps
contain all functions from the benchmark's translation units; this report keeps
only the loop and dispatch sequences. Inlined code is taken from `main` (or the
language-specific equivalent); non-inlined helpers are quoted from their own
symbol.

Toolchains used to generate this report snapshot:

| Language | Compiler / runtime |
|---|---|
| C | GCC 11.4.0, `-O3 -DNDEBUG` |
| C++ | GCC 11.4.0, `-O3 -DNDEBUG` |
| Go | Go 1.26.8 |
| Rust | rustc 1.100.0, release |
| Julia | Julia 1.13.4, JIT |
| PPC | ppchibicc `976d561` |
| PPC LLVM | ppchibicc `976d561`, LLVM 21.1.8, `--backend=llvm -O2` |

All loops below were located by the timing calls in the dump
(`clock_gettime`, `steady_clock::now`, the Rust time call, or the Julia
`mapreduce_impl` entry), then followed to the repeated range-sum.

Addresses and compiler versions describe that snapshot, not necessarily the
host reading this file. Regenerate with `./bench.py disasm shapes3` and
`./bench.py disasm shapes3 --lang ppc --toolchain ppchibicc-llvm` to refresh them.

## Summary

| Language | Variant | Timed loop | Dispatch | Indirect transfer |
|---|---|---|---|---|
| C | `switch-same` | `main` (timed loop has inline chain; `shape_area` emitted) | tag compare chain | no |
| C | `switch-split` | `main` → `shape_area` | direct call, then tag compare chain | no |
| C | `vtable-same` | `main` (inlined `total_area`) | vtable load, slot `+8` | yes |
| C | `vtable-split` | `main` (inlined `total_area`) | vtable load, slot `+8` | yes |
| C++ | `switch-same` | `main` (inlined `total_area`) | tag compare chain | no |
| C++ | `switch-split` | `main` → `shape_area(Shape const&)` | direct call, then tag compare chain | no |
| C++ | `variant-same` | `main` (inlined `total_area`) | `_S_vtable` indexed by variant byte | yes |
| C++ | `variant-split` | `main` (inlined `total_area`) | `_S_vtable` → thunk → out-of-line `area` | yes |
| C++ | `virtual-same` | `main` (inlined `total_area`) | vtable load, slot `+0x18` | yes |
| C++ | `virtual-split` | `main` (inlined `total_area`) | vtable load, slot `+0x18` | yes |
| Go | `switch` | `main.main` | tag compare chain | no |
| Go | `switch-noinline` | `main.main` 0x4a3092 | direct call to `(*Shape).Area` | no |
| Go | `iface` | `main.main` | itab load, slot `+0x18` | yes |
| Go | `iface-noinline` | `main.main` | itab load, slot `+0x18`; `Area` bodies out of line | yes |
| Rust | `enum` | `shapes3_enum::main` | discriminant compare chain | no |
| Rust | `enum-noinline` | `main`/`total_area` | call to `Shape::area` | no |
| Rust | `dyn` | `shapes3_dyn::main` | fat-pointer vtable load, slot `+0x20` | yes |
| Rust | `dyn-noinline` | `main`/`total_area` | vtable slot `+0x20` | yes |
| Julia | `union` | 6-arg `mapreduce_impl` | inline tag-byte compare chain | no |
| Julia | `union-noinline` | `_mapreduce` | out-of-line `area` calls | no |
| Julia | `abstract` | 6-arg `mapreduce_impl` | boxed pointer, type-id compare chain | no |
| Julia | `abstract-noinline` | `mapreduce_impl` | `ijl_apply_generic` | yes |
| PPC | `case-same`, `case-const-same`, `union-same`, `union-const-same` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `case-split`, `case-const-split`, `union-split`, `union-const-split` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `c-switch-same` | `total_area` → `shape_area` | direct call, then tag compare chain | no |
| PPC | `c-switch-split` | `total_area` → `shape_area` | direct call, then tag compare chain | no |
| PPC | `c-vtable-same` | `total_area` | vtable load, slot `+8` | yes |
| PPC | `c-vtable-split` | `total_area` | vtable load, slot `+8` | yes |
| PPC LLVM | `case-same`, `case-split`, `union-same`, `union-split` | `main` | generated table `table[tag]` | yes |
| PPC LLVM | `case-const-same`, `union-const-same` | `main` | known-handler guard + direct switch | yes (fallback) |
| PPC LLVM | `case-const-split`, `union-const-split` | `main` → `total_area` | known-handler guard + direct calls in `total_area` | yes (fallback) |
| PPC LLVM | `c-switch-same` | `main` | inline tag compare chain | no |
| PPC LLVM | `c-switch-split` | `main` → `shape_area` | direct call, then tag compare chain | no |
| PPC LLVM | `c-vtable-same` | `main` | vtable load, slot `+8` | yes |
| PPC LLVM | `c-vtable-split` | `main` | vtable load, slot `+8` | yes |

No C, C++, or Go compiler emitted a jump table for the three-kind closed tag
switch; those variants use compare/branch chains, or the C++ `std::visit`
function table. Native PPC open and closed generalizations both load a
function-pointer table and call through it. The LLVM-based PPC backend lowers
closed `-const` families through a known-handler guard plus a relative jump
table of direct calls, with the runtime-table call as fallback.

## C

### `switch-same` — `benchmarks/c/src/shapes3-switch-same/main.c`

`Shape` is 12 bytes (4-byte tag followed by an 8-byte union). The timed loop is
the range loop entered at `1340`, between the `clock_gettime` calls at `1319`
and `13ad`. `shape_area` is still emitted as a local function in this
translation unit (`t`), and the print and warmup loops call it at `1283` and
`12f7`; those call sites are outside the timed region. The timed loop itself
contains an inlined copy of the area arithmetic and switch.

```asm
1361:	mov    edx,DWORD PTR [rax]
1363:	cmp    edx,0x1
1366:	je     13f8 <main+0x2f8>
136c:	cmp    edx,0x2
136f:	jne    1350 <main+0x250>
1371:	mov    r10d,DWORD PTR [rax+0x4]
1375:	imul   r10d,DWORD PTR [rax+0x8]
137a:	add    rax,0xc
137e:	mov    edx,r10d
1381:	shr    edx,0x1f
1384:	add    edx,r10d
1387:	sar    edx,1
1389:	movsxd rdx,edx
138c:	add    rcx,rdx
138f:	cmp    rsi,rax
1392:	jne    1361 <main+0x261>
...
13f8:	mov    edx,DWORD PTR [rax+0x4]
13fb:	imul   edx,edx
13fe:	lea    edx,[rdx+rdx*2]
1401:	movsxd rdx,edx
1404:	add    rcx,rdx
1407:	jmp    1358 <main+0x258>
```

The dispatch is two `cmp`/`je` tests plus a fallthrough for tag 0. The circle
branch is outlined at `13f8`; the rectangle branch is the fallthrough at
`1350`/`1410`. There is no call and no table.

### `switch-split` — `benchmarks/c/src/shapes3-switch-split/main.c`

The timed loop stays in `main`, but now calls the out-of-line `shape_area`.
The tag chain lives in the callee.

```asm
1320:	mov    rdi,r14
1323:	add    r14,0xc
1327:	call   1510 <shape_area>
132c:	cdqe
132e:	add    rbx,rax
1331:	cmp    r12,r14
1334:	jne    1320 <main+0x220>
...
1514:	mov    edx,DWORD PTR [rdi]
1516:	cmp    edx,0x1
1519:	je     1558 <shape_area+0x48>
151b:	cmp    edx,0x2
151e:	je     1540 <shape_area+0x30>
1520:	xor    eax,eax
1522:	test   edx,edx
1524:	je     1530 <shape_area+0x20>
1526:	ret
```

Observed difference: both translation units emit `shape_area` and call it on
the print/warmup paths, so the split does not create a second helper. Only the
timed loop differs: `switch-same` has an inlined copy of the chain, while
`switch-split` keeps a real `call 1510 <shape_area>` at `1327` and pays the
call/return plus the chain inside the callee. The dump therefore shows a
call-site-count difference (two call sites in `switch-same`, three in
`switch-split`) rather than the presence or absence of the helper.

### `vtable-same` — `benchmarks/c/src/shapes3-vtable-same/main.c`

`total_area` is inlined into `main`. Each element is a `Shape *`; the object
begins with a `ShapeVTable *`, and `area` is vtable slot 1 (`+8`).

```asm
13b0:	mov    rdi,QWORD PTR [r15]
13b3:	add    r15,0x8
13b7:	mov    rax,QWORD PTR [rdi]
13ba:	call   QWORD PTR [rax+0x8]
13bd:	cdqe
13bf:	add    rbx,rax
13c2:	cmp    r15,rbp
13c5:	jne    13b0 <main+0x270>
```

Two dependent loads (object, then vtable) precede the indirect call. The
callee (`rect_area`/`circle_area`/`tri_area`) is selected only by the table
entry; there is no tag test in the caller.

### `vtable-split` — `benchmarks/c/src/shapes3-vtable-split/main.c`

The split dump emits the same timed loop byte-for-byte at the same addresses:

```asm
13b0:	mov    rdi,QWORD PTR [r15]
13b3:	add    r15,0x8
13b7:	mov    rax,QWORD PTR [rdi]
13ba:	call   QWORD PTR [rax+0x8]
13bd:	cdqe
13bf:	add    rbx,rax
13c2:	cmp    r15,rbp
13c5:	jne    13b0 <main+0x270>
```

Observed difference: none in the timed loop. Moving the implementation to a
separate translation unit does not change vtable dispatch; the indirect
transfer remains.

## C++

### `switch-same` — `benchmarks/cpp/src/shapes3-switch-same/main.cpp`

The manual tag+union loop is inlined into `main`. Like C, the tag is at offset
0 and the object size is 12 bytes.

```asm
18c8:	mov    rax,r14
18cb:	xor    ecx,ecx
18cd:	cmp    rbx,r14
18d0:	jne    18e9 <main+0x579>
...
18e9:	mov    edx,DWORD PTR [rax]
18eb:	cmp    edx,0x1
18ee:	je     19c0 <main+0x650>
18f4:	cmp    edx,0x2
18f7:	jne    18d8 <main+0x568>
18f9:	mov    r8d,DWORD PTR [rax+0x4]
18fd:	imul   r8d,DWORD PTR [rax+0x8]
1902:	add    rax,0xc
...
1917:	cmp    rbx,rax
191a:	jne    18e9 <main+0x579>
```

Same mechanism as C: compare chain, no jump table, no call. Unlike the C
`switch-same` dump, this translation unit contains no `shape_area(Shape const&)`
symbol at all: the helper is fully inlined.

### `switch-split` — `benchmarks/cpp/src/shapes3-switch-split/main.cpp`

`main` calls the out-of-line `shape_area(Shape const&)` for every element; the
chain is emitted once in that function.

```asm
1878:	mov    rbx,r13
187b:	xor    ebp,ebp
187d:	cmp    r12,r13
1880:	je     189e <main+0x50e>
1888:	mov    rdi,rbx
188b:	call   1cc0 <shape_area(Shape const&)>
1890:	cdqe
1892:	add    rbx,0xc
1896:	add    rbp,rax
1899:	cmp    r12,rbx
189c:	jne    1888 <main+0x4f8>
...
1cc4:	mov    edx,DWORD PTR [rdi]
1cc6:	cmp    edx,0x1
1cc9:	je     1d08 <shape_area(Shape const&)+0x48>
1ccb:	cmp    edx,0x2
1cce:	je     1cf0 <shape_area(Shape const&)+0x30>
1cd0:	xor    eax,eax
1cd2:	test   edx,edx
1cd4:	je     1ce0 <shape_area(Shape const&)+0x20>
1cd6:	ret
```

Observed difference: `switch-same` inlines the chain and emits no
`shape_area(Shape const&)` symbol, while `switch-split` keeps a real
`call 1cc0 <shape_area(Shape const&)>` in the timed loop. Earlier calls in
`main` belong to the print/warmup paths, not the timed region.

### `variant-same` — `benchmarks/cpp/src/shapes3-variant-same/main.cpp`

The timed loop is inlined into `main`. `std::variant<Rect,Circle,Tri>` stores an 8-byte payload followed by the
alternative index at `+8`. `std::visit` lowers to `_S_vtable` indexed by that
byte. The table slots are inlined `__visit_invoke` bodies in this translation
unit.

```asm
1a28:	movzx  eax,BYTE PTR [rbx+0x8]
1a2c:	mov    rsi,rbx
1a2f:	mov    rdi,r12
1a32:	call   QWORD PTR [r13+rax*8+0x0]
1a37:	cdqe
1a39:	add    rbx,0xc
1a3d:	add    rbp,rax
1a40:	cmp    r15,rbx
1a43:	jne    1a28 <main+0x6b8>
...
1df0:	endbr64
1df4:	mov    eax,DWORD PTR [rsi]
1df6:	imul   eax,DWORD PTR [rsi+0x4]
1dfa:	ret
```

The other two slots at `1e00` and `1e10` likewise compute Circle and Tri area
inline. Dispatch is indirect through the visit table even though the bodies are
inlined; it is not a compare chain.

### `variant-split` — `benchmarks/cpp/src/shapes3-variant-split/main.cpp`

The timed loop is inlined into `main`. It uses the same `_S_vtable` shape, but the table slots are now
out-of-line `__visit_invoke` thunks that tail-jump to the separately emitted
`Rect::area`/`Circle::area`/`Tri::area`.

```asm
19d8:	movzx  eax,BYTE PTR [rbx+0x8]
19dc:	mov    rsi,rbx
19df:	mov    rdi,r13
19e2:	call   QWORD PTR [r14+rax*8]
19e6:	cdqe
19e8:	add    rbx,0xc
19ec:	add    rbp,rax
19ef:	cmp    r12,rbx
19f2:	jne    19d8 <main+0x668>
...
1d50:	endbr64
1d54:	mov    rdi,rsi
1d57:	jmp    21a0 <Rect::area() const>
...
21a0:	endbr64
21a4:	mov    eax,DWORD PTR [rdi]
21a6:	imul   eax,DWORD PTR [rdi+0x4]
21aa:	ret
```

`1d40` and `1d30` are the corresponding thunks for `Circle::area` (`21c0`) and
`Tri::area` (`21e0`). Observed difference: both variants dispatch indirectly
through the visit table, but `variant-same` stores inlined arithmetic in the
slots, whereas `variant-split` stores thunks that transfer to out-of-line
`Rect::area`/`Circle::area`/`Tri::area`.

### `virtual-same` — `benchmarks/cpp/src/shapes3-virtual-same/main.cpp`

The timed loop is inlined into `main`. Elements are
`std::unique_ptr<Shape>`; `area()` is vtable slot `+0x18`.

```asm
28c0:	mov    rdi,QWORD PTR [rbx]
28c3:	mov    rax,QWORD PTR [rdi]
28c6:	call   QWORD PTR [rax+0x18]
28c9:	cdqe
28cb:	add    rbx,0x8
28cf:	add    rbp,rax
28d2:	cmp    r12,rbx
28d5:	jne    28c0 <main+0x550>
```

The object-pointer load, the vptr load, and the indexed method load are all in
the loop. The `+0x18` slot is `area`; `+0x10` is `name` (used by the
formatting loop, not the timed loop).

### `virtual-split` — `benchmarks/cpp/src/shapes3-virtual-split/main.cpp`

The split dump shows the same mechanism at shifted addresses:

```asm
28d0:	mov    rdi,QWORD PTR [rbx]
28d3:	mov    rax,QWORD PTR [rdi]
28d6:	call   QWORD PTR [rax+0x18]
28d9:	cdqe
28db:	add    rbx,0x8
28df:	add    rbp,rax
28e2:	cmp    r12,rbx
28e5:	jne    28d0 <main+0x550>
```

Observed difference: none. `virtual` is indirect in both variants.

## Go

Go has a single variant per dispatch style; there is no `-same`/`-split` pair.
At three shapes `Shape` is 48 bytes: the tag plus five `int` fields. The
`switch` variant uses an indexed loop and pointer receiver, so `Area` reads
fields directly from the slice element; no stack copy is emitted.

### `switch` — `benchmarks/go/src/shapes3-switch/main.go`

The timed loop is in `main.main`; `totalArea` and `Shape.Area` are inlined.
Every branch target is listed below the snippet.

```asm
; outer iteration loop
4a302a  ADDQ R11,R9          ; sum += inner total
4a302d  INCQ R8              ; next iteration
4a3030  CMPQ DI,R8
4a3033  JLE  4a30ac          ; exit outer loop
4a3035  XORL R10,R10         ; inner index = 0
4a3038  XORL R11,R11         ; inner total = 0
4a303b  JMP  4a3043          ; first entry to inner condition

; inner-loop tail: every area case jumps here
4a303d  ADDQ R12,R11         ; inner total += area
4a3040  INCQ R10
4a3043  CMPQ R10,DX
4a3046  JGE  4a302a          ; inner loop done -> outer accumulation

; indexed load: pointer receiver, no copy
4a3048  LEAQ 0(R10)(R10*2),R12
4a304c  SHLQ $0x4,R12        ; 48-byte element offset
4a3050  MOVZX 0(SI)(R12*1),R13 ; tag
4a3055  TESTL R13,R13
4a3058  JNE   4a306a        ; tag != 0: skip rect
; tag = 0: rect
4a305a  MOVQ 0x8(SI)(R12*1),R13
4a305f  MOVQ 0x10(SI)(R12*1),R12
4a3064  IMULQ R13,R12
4a3068  JMP   4a303d        ; case end -> loop tail
4a306a  CMPL R13,$0x1
4a306e  JNE   4a3082        ; tag != 1: skip circle
; tag = 1: circle
4a3070  MOVQ 0x18(SI)(R12*1),R13
4a3075  IMULQ R13,R13
4a3079  LEAQ 0(R13)(R13*2),R12
4a3080  JMP   4a303d        ; case end -> loop tail
4a3082  CMPL R13,$0x2
4a3086  JNE   4a30a7        ; tag != 2: default
; tag = 2: tri
4a3088  MOVQ 0x20(SI)(R12*1),R13
4a308d  MOVQ 0x28(SI)(R12*1),R15
4a3092  IMULQ R13,R15
4a3096  MOVQ R15,R13
4a3099  SHRQ $0x3f,R15
4a309d  ADDQ R13,R15
4a30a2  SARQ $0x1,R12
4a30a5  JMP   4a303d        ; case end -> loop tail
4a30a7  XORL R12,R12         ; unknown tag: area 0
4a30aa  JMP   4a303d
```

| Jump | Target | Direction | Role |
|---|---|---|---|
| `4a3033 JLE` | `4a30ac` | forward | exit the outer `iters` loop |
| `4a303b JMP` | `4a3043` | forward | first entry to the inner condition |
| `4a3046 JGE` | `4a302a` | backward | inner loop finished; go to outer accumulation |
| `4a3058 JNE` | `4a306a` | forward | tag != 0 (not rect); test circle |
| `4a306e JNE` | `4a3082` | forward | tag != 1 (not circle); test tri |
| `4a3086 JNE` | `4a30a7` | forward | tag != 2 (not tri); default zero |
| case-end `JMP`s | `4a303d` | backward | rect/circle/tri/default end -> inner-loop tail |

The inner loop closes by **fall-through** from `4a3040` into `4a3043`; the
`JGE` at `4a3046` is the loop-exit edge, and the case-end jumps return to the
loop tail without re-testing the condition themselves.

### `iface` — `benchmarks/go/src/shapes3-iface/main.go`

The timed loop is in `main.main`; `totalArea` is inlined into it. An interface
value is an `(itab, data)` pair; `Area` is the first method in the itab's
function table, at `itab+0x18`. The indexed loop removes the range-copy of the
interface value.

```asm
; outer loop tail
4a32ca  ADDQ R11,R9          ; sum += inner total
4a32cd  INCQ R8              ; next iteration
4a32d0  MOVQ R9,0x60(SP)     ; spill outer total
4a32d5  CMPQ DI,R8
4a32d8  JLE  4a3365          ; exit outer loop
4a32de  MOVQ R8,0xd0(SP)
4a32e6  XORL R10,R10         ; inner index = 0
4a32e9  XORL R11,R11         ; inner total = 0
4a32ec  JMP  4a3359          ; first entry to inner condition

; inner body
4a32ee  MOVQ R10,0x80(SP)    ; save index
4a32fb  SHLQ $0x4,R10        ; 16-byte interface offset
4a32ff  MOVQ 0(SI)(R10*1),CX ; itab
4a3303  MOVQ 0x8(SI)(R10*1),AX ; data
4a3308  MOVQ 0x18(CX),CX     ; Area slot
4a330c  CALL CX
4a330e  MOVQ 0x48(SP),CX     ; old inner total
4a3313  LEAQ 0(CX)(AX*1),R11 ; inner total += result
4a3317  MOVQ 0x80(SP),R10    ; restore index
4a331f  INCQ R10
4a3322  ; restore loop state (straight-line, omitted)

; inner condition / loop closure
4a3359  CMPQ R10,DX
4a335c  JL    4a32ee        ; backedge to inner body
4a3360  JMP   4a32ca        ; inner done -> outer accumulation
```

| Jump | Target | Direction | Role |
|---|---|---|---|
| `4a32d8 JLE` | `4a3365` | forward | exit the outer `iters` loop |
| `4a32ec JMP` | `4a3359` | forward | first entry to the inner condition |
| `4a335c JL` | `4a32ee` | backward | inner-loop backedge to the body |
| `4a3360 JMP` | `4a32ca` | backward | inner loop finished; go to outer accumulation |

No tag test is emitted in the loop: the itab lookup and indirect call replace
the switch.

## Rust

### `enum` — `benchmarks/rust/src/bin/shapes3-enum.rs`

`total_area` and the iteration are inlined into `shapes3_enum::main`. The enum
is 24 bytes: an 8-byte discriminant at `-0x10` from the payload pointer, then
16 bytes of payload. The timed loop follows the time call at `17161`.

```asm
17190:	inc    rcx
17193:	add    rdx,rsi
17196:	mov    QWORD PTR [rsp+0x10],rdx
1719b:	cmp    rcx,rbx
1719e:	je     171ff <shapes3_enum::main+0xd9f>
171a0:	mov    rdi,rax
171a3:	mov    r8,r15
171a6:	xor    esi,esi
171a8:	jmp    171d0 <shapes3_enum::main+0xd70>
...
171d0:	mov    r10,QWORD PTR [rdi-0x10]
171d4:	mov    r9,QWORD PTR [rdi-0x8]
171d8:	cmp    r10,0x2
171dc:	je     171b0 <shapes3_enum::main+0xd50>
171de:	cmp    r10d,0x1
171e2:	jne    171f0 <shapes3_enum::main+0xd90>
171e4:	imul   r9,r9
171e8:	lea    r9,[r9+r9*2]
171ec:	jmp    171c4 <shapes3_enum::main+0xd64>
...
171f0:	imul   r9,QWORD PTR [rdi]
171f4:	jmp    171c4 <shapes3_enum::main+0xd64>
```

The closed enum is a discriminant compare chain; the payload is read inline.

### `dyn` — `benchmarks/rust/src/bin/shapes3-dyn.rs`

`Box<dyn Shape>` is a fat pointer: `(data, vtable)` in 16 bytes. `total_area`
and the iteration are inlined into `shapes3_dyn::main`. `area` is vtable slot
`+0x20`; `name` is `+0x18`.

```asm
17670:	mov    r13,QWORD PTR [rsp+0x30]
17675:	xor    r12d,r12d
17678:	nop    DWORD PTR [rax+rax*1+0x0]
17680:	mov    rdi,QWORD PTR [r13-0x8]
17684:	mov    rax,QWORD PTR [r13+0x0]
17688:	call   QWORD PTR [rax+0x20]
1768b:	add    r12,rax
1768e:	add    r13,0x10
17692:	dec    rbp
17695:	jne    17680 <shapes3_dyn::main+0xe30>
17697:	inc    r15
1769a:	add    rbx,r12
1769d:	mov    QWORD PTR [rsp],rbx
176a1:	cmp    r15,QWORD PTR [rsp+0x10]
176ab:	jne    17670 <shapes3_dyn::main+0xe20>
```

The two loads (vtable, then slot) and the indirect call are inside the inner
loop.

## Julia

Julia's `sum(area, shapes)` compiles to `total_area` →
`Base._mapreduce` → `Base.mapreduce_impl`. The 5-arg `mapreduce_impl` only
chooses a block size and calls the 6-arg method; both hot loops below are in
the 6-arg specialization.

The `Union` vector stores a tag byte and inline payload; the abstract vector
stores boxed pointers. Both hot loops are fully inlined `area` dispatch.

### `union` — `benchmarks/julia/src/shapes3-union.jl`

From the 6-arg `mapreduce_impl(area, +, shapes, lo, hi, block)`. The loop is
two-wide unrolled; `L607` handles the odd element and `L576`/`L584` the paired
element and accumulation.

```asm
L607:
; d82f: 45 0f b6 64 12 ff
	movzx	r12d, byte ptr [r10 + rdx - 1]
; d835: 4c 8b 7b e8
	mov	r15, qword ptr [rbx - 24]
; d839: 4c 8b 73 f0
	mov	r14, qword ptr [rbx - 16]
; d83d: 41 83 fc 01
	cmp	r12d, 1
; d841: 74 1d
	je	L656
; d843: 45 85 e4
	test	r12d, r12d
; d846: 75 28
	jne	L672
; d848: 4d 0f af ff
	imul	r15, r15
; d84c: 4f 8d 34 7f
	lea	r14, [r15 + 2*r15]
; d850: eb 32
	jmp	L692
...
L692:
; d884: 45 0f b6 2c 12
	movzx	r13d, byte ptr [r10 + rdx]
; d889: 4c 8b 63 f8
	mov	r12, qword ptr [rbx - 8]
; d88d: 45 85 ed
	test	r13d, r13d
; d890: 0f 84 7a ff ff ff
	je	L576
; d896: 4c 8b 3b
	mov	r15, qword ptr [rbx]
; d899: 4d 0f af fc
	imul	r15, r12
; d89d: 41 83 fd 01
	cmp	r13d, 1
; d8a1: 0f 84 71 ff ff ff
	je	L584
```

`L656`/`L672` are the rect/triangle paths; `L576` is the circle path. The
accumulation is:

```asm
L584:
; d818: 4c 01 f0
	add	rax, r14
; d81b: 4c 01 f8
	add	rax, r15
; d81e: 48 83 c2 02
	add	rdx, 2
; d822: 48 83 c3 20
	add	rbx, 32
; d826: 49 39 d3
	cmp	r11, rdx
; d829: 0f 84 6c ff ff ff
	je	L459
```

The payload is read inline; only a tag-byte load and compare chain are needed.
The tag values are Julia's union tags, not the source declaration order.

### `abstract` — `benchmarks/julia/src/shapes3-abstract.jl`

From the 6-arg `mapreduce_impl` specialization. Each element is a boxed
pointer; Julia emits a type-id compare chain for the three possible `Shape`
subtypes, with a method-error fallback.

```asm
L534:
; da96: 4e 8b 1c c9
	mov	r11, qword ptr [rcx + 8*r9]
; da9a: 4d 85 db
	test	r11, r11
; da9d: 74 4c
	je	L619
; da9f: 49 8b 5b f8
	mov	rbx, qword ptr [r11 - 8]
; daa3: 48 83 e3 f0
	and	rbx, -16
; daa7: 48 39 f3
	cmp	rbx, rsi
; daaa: 74 24
	je	L592
; daac: 4c 39 c3
	cmp	rbx, r8
; daaf: 74 cf
	je	L512
; dab1: 4c 39 d3
	cmp	rbx, r10
; dab4: 75 41
	jne	L631
; dab6: 4d 8b 73 08
	mov	r14, qword ptr [r11 + 8]
; daba: 4d 0f af 33
	imul	r14, qword ptr [r11]
...
L523:
; da8b: 48 01 d8
	add	rax, rbx
; da8e: 49 ff c1
	inc	r9
; da91: 4c 39 ca
	cmp	rdx, r9
; da94: 74 44
	je	L602
```

`L592` is the rect path, `L512` the circle path, and the fallthrough is the
triangle path. The dispatch remains inlined, but it depends on the runtime
type id of each boxed element. The alternative path reaches
`jl_f_throw_methoderror`; no dynamic `jl_apply_generic` call is needed for
these three known subtypes in this build.

## PPC

PPC code is emitted by ppchibicc without optimization, so loop bodies are
stack-heavy. `total_area` is a real function (not inlined); `main` calls it
through a register loaded with its address. That `call r10` is ppchibicc's
ordinary call sequence with a statically known callee, not an indirect
dispatch.

```asm
401dd0:	lea    rax,[rip+0x389]        # 402160 <total_area>
401dd7:	pop    rdi
401dd8:	pop    rsi
401dd9:	mov    r10,rax
401ddc:	mov    rax,0x0
401de3:	call   r10
```

### `case-same`, `case-const-same`, `union-same`, `union-const-same`

These four variants share the timed loop: `ShapeArea<shapes[i]>()` lowers to an
index into the generated dispatch table `__ppc_ShapeArea_table`, followed by an
indirect `call r10`. The hidden tag is the first `int` of the pointed-to object;
the driver stores `struct Shape *` in all four variants, so the element stride
is 8 bytes. The `union` generalization's inline storage is not used by the
timed loop.

Only symbol addresses differ:

| Variants | `total_area` | Table |
|---|---|---|
| open (`case-same`, `union-same`) | 0x402160 | 0x406748 |
| closed (`case-const-same`, `union-const-same`) | 0x401f29 | 0x4056e8 |

```asm
402207:	mov    rax,0x8
40220e:	push   rax
40220f:	lea    rax,[rbp-0x10]
402213:	mov    rax,QWORD PTR [rax]
402216:	add    rax,0x0
40221a:	movsxd rax,DWORD PTR [rax]
40221d:	movsxd rax,eax
402220:	pop    rdi
402221:	imul   rax,rdi
402225:	push   rax
402226:	lea    rax,[rip+0x451b]        # 406748 <__ppc_ShapeArea_table>
40222d:	mov    rax,QWORD PTR [rax]
402230:	pop    rdi
402231:	add    rax,rdi
402234:	mov    rax,QWORD PTR [rax]
402237:	pop    rdi
402238:	mov    r10,rax
40223b:	mov    rax,0x0
402242:	call   r10
```

### `case-split`, `case-const-split`, `union-split`, `union-const-split`

These four use the identical loop instruction sequence; the split changes only
the table base and `total_area` addresses:

| Variants | `total_area` | Table |
|---|---|---|
| open (`case-split`, `union-split`) | 0x402160 | 0x406848 |
| closed (`case-const-split`, `union-const-split`) | 0x401f29 | 0x406788 |

No separate instruction dump is repeated here.

### `c-switch-same` — `benchmarks/ppc/src/shapes3-c-switch-same/main.ppc`

The timed loop is `total_area`, which calls `shape_area`; `shape_area` reads the tag at `Shape+0`. The
call target is a link-time constant address.

```asm
401a2f:	lea    rax,[rip+0x68]        # 401a9e <shape_area>
401a36:	pop    rdi
401a37:	mov    r10,rax
401a3a:	mov    rax,0x0
401a41:	call   r10
...
401ab9:	movsxd rax,DWORD PTR [rax]
401abc:	cmp    eax,0x2
401abf:	je     401b49 <shape_area+0xab>
401ac5:	cmp    eax,0x1
401ac8:	je     401b0a <shape_area+0x6c>
401aca:	cmp    eax,0x0
401acd:	je     401ad4 <shape_area+0x36>
401acf:	jmp    401b88 <shape_area+0xea>
```

The only dynamic choice is the tag chain inside `shape_area`. `call r10` is
ppchibicc's static call sequence here: `r10` is loaded with the link-time
constant address of `shape_area`, so this is a direct call, not an indirect
transfer.

### `c-switch-split` — `benchmarks/ppc/src/shapes3-c-switch-split/main.ppc`

The timed loop is `total_area`, which still calls `shape_area`; the translation-unit boundary
merely replaces the relocation with a constant address. `shape_area` is now
emitted at `401e47`.

```asm
401a2f:	mov    rax,0x401e47
401a36:	pop    rdi
401a37:	mov    r10,rax
401a3a:	mov    rax,0x0
401a41:	call   r10
...
401e62:	movsxd rax,DWORD PTR [rax]
401e65:	cmp    eax,0x2
401e68:	je     401ef2 <shape_area+0xab>
401e6e:	cmp    eax,0x1
401e71:	je     401eb3 <shape_area+0x6c>
401e73:	cmp    eax,0x0
401e76:	je     401e7d <shape_area+0x36>
401e78:	jmp    401f31 <shape_area+0xea>
```

Observed difference: none in mechanism. Both variants keep the direct call
(`call r10` with a statically known target); only the call-site encoding (`lea`
with a symbol versus an absolute immediate) and the callee address differ.

### `c-vtable-same` — `benchmarks/ppc/src/shapes3-c-vtable-same/main.ppc`

The timed loop is `total_area`. It loads the object pointer, then the vtable, then slot `+8`:

```asm
401bbe:	mov    rax,QWORD PTR [rax]
401bc1:	add    rax,0x0
401bc5:	mov    rax,QWORD PTR [rax]
401bc8:	add    rax,0x8
401bcc:	mov    rax,QWORD PTR [rax]
401bcf:	pop    rdi
401bd0:	mov    r10,rax
401bd3:	mov    rax,0x0
401bda:	call   r10
```

This is the same table-slot mechanism as C's vtable, with ppchibicc's extra
stack traffic around the expression.

### `c-vtable-split` — `benchmarks/ppc/src/shapes3-c-vtable-split/main.ppc`

The timed loop is identical to `c-vtable-same`: `total_area` is at `0x401b04`
in both binaries and the dispatch sequence is unchanged:

```asm
401bbe:	mov    rax,QWORD PTR [rax]
401bc1:	add    rax,0x0
401bc5:	mov    rax,QWORD PTR [rax]
401bc8:	add    rax,0x8
401bcc:	mov    rax,QWORD PTR [rax]
401bcf:	pop    rdi
401bd0:	mov    r10,rax
401bd3:	mov    rax,0x0
401bda:	call   r10
```

Observed difference: none. Both remain indirect through `[vt+8]`.

## PPC LLVM

These dumps come from ppchibicc's LLVM backend at `-O2`. The warmup sink is
volatile; LLVM inlines the timed loop into `main`. Open generalizations keep
the runtime-table call. Closed `-const` families use the compiler's
known-handler catalog: the active handler is compared with the catalog, then a
relative jump table selects direct calls; the runtime call remains as a
fallback. Split helpers compile as separate objects and are called across the
TU boundary; there is no LTO.

### `case-same`, `case-split`, `union-same`, `union-split`

The timed loop is in `main` and indexes the generated handler table by the
hidden tag:

```asm
4014d0:	mov    rdi,QWORD PTR [r13+0x0]
4014d4:	mov    rax,QWORD PTR [rbp+0x0]
4014d8:	movsxd rcx,DWORD PTR [rdi]
4014db:	call   QWORD PTR [rax+rcx*8]
4014de:	cdqe
4014e0:	add    r15,rax
4014e3:	add    r13,0x8
4014e7:	dec    r14
4014ea:	jne    4014d0 <main+0x310>
```

The loop body is identical in all four variants; only the table base differs:
`0x4041c0` for `-same`, `0x404298` for `-split`. The driver stores pointers
(`add r13,0x8`), including the `union` variants.

### `case-const-same`, `union-const-same`

The closed family enables the known-handler path. The loop loads the active
handler, compares it with the compiler's catalog, then enters a relative jump
table whose targets are the inlined area bodies. `call rsi` is the fallback
when the runtime handler is not the catalog address.

```asm
401555:	mov    rdi,QWORD PTR [r14]
401558:	movsxd rdx,DWORD PTR [rdi]
40155b:	mov    rsi,QWORD PTR [rcx+rdx*8]
40155f:	cmp    rsi,QWORD PTR [r13+rdx*8+0x0]
401564:	jne    401540 <main+0x380>
401566:	cmp    edx,0x3
401569:	ja     401546 <main+0x386>
40156b:	mov    eax,edx
40156d:	lea    rdx,[rip+0xaa0]        # 402014 <_IO_stdin_used+0x14>
401574:	movsxd rax,DWORD PTR [rdx+rax*4]
401578:	add    rax,rdx
40157b:	jmp    rax
40157d:	xor    eax,eax
40157f:	jmp    401546 <main+0x386>
401581:	mov    eax,DWORD PTR [rdi+0x4]
401584:	imul   eax,eax
401587:	lea    eax,[rax+rax*2]
40158a:	jmp    401546 <main+0x386>
```

### `case-const-split`, `union-const-split`

`main` calls `total_area` once per iteration:

```asm
4014f0:	mov    rdi,rbx
4014f3:	mov    esi,r14d
4014f6:	call   401580 <total_area>
4014fb:	add    r12,rax
4014fe:	dec    r15
401501:	jne    4014f0 <main+0x330>
```

`total_area` keeps the catalog guard and jump table, but the targets are the
out-of-line specialization handlers in the split TU:

```asm
4015c1:	mov    rdi,QWORD PTR [rbx]
4015c4:	movsxd rcx,DWORD PTR [rdi]
4015c7:	mov    rdx,QWORD PTR [r12]
4015cb:	mov    rdx,QWORD PTR [rdx+rcx*8]
4015cf:	cmp    rdx,QWORD PTR [r13+rcx*8+0x0]
4015d4:	jne    4015b0 <total_area+0x30>
4015d6:	cmp    ecx,0x3
4015d9:	ja     4015b2 <total_area+0x32>
4015db:	mov    eax,ecx
4015dd:	movsxd rax,DWORD PTR [rbp+rax*4+0x0]
4015e2:	add    rax,rbp
4015e5:	jmp    rax
4015e7:	call   4019b0 <__ppc_ShapeArea_g>
4015ec:	jmp    4015b2 <total_area+0x32>
4015ee:	call   401970 <__ppc_ShapeArea_Shape_circle>
4015f3:	jmp    4015b2 <total_area+0x32>
```

### `c-switch-same` — `benchmarks/ppc/src/shapes3-c-switch-same/main.ppc`

`main` performs the tag chain and area arithmetic directly:

```asm
40143b:	mov    r10d,DWORD PTR [rdi]
40143e:	cmp    r10d,0x2
401442:	je     401460 <main+0x2e0>
401444:	cmp    r10d,0x1
401448:	je     401420 <main+0x2a0>
40144a:	xor    r9d,r9d
40144d:	test   r10d,r10d
401450:	jne    40142c <main+0x2ac>
401452:	mov    r9d,DWORD PTR [rdi+0x8]
401456:	imul   r9d,DWORD PTR [rdi+0x4]
...
401460:	mov    r10d,DWORD PTR [rdi+0x8]
401464:	imul   r10d,DWORD PTR [rdi+0x4]
401469:	mov    r9d,r10d
40146c:	shr    r9d,0x1f
401470:	add    r9d,r10d
401473:	sar    r9d,1
401476:	jmp    40142c <main+0x2ac>
```

This is a fully inlined compare-chain loop in `main`.

### `c-switch-split` — `benchmarks/ppc/src/shapes3-c-switch-split/main.ppc`

The timed loop in `main` calls `shape_area`; the chain is in the callee.

```asm
401430:	mov    rdi,r14
401433:	call   4014a0 <shape_area>
401438:	cdqe
40143a:	add    r13,rax
40143d:	add    r14,0xc
401441:	dec    r15
401444:	jne    401430 <main+0x2b0>
...
4014a0:	mov    ecx,DWORD PTR [rdi]
4014a2:	test   ecx,ecx
4014a4:	je     4014cd <shape_area+0x2d>
4014a6:	cmp    ecx,0x1
4014a9:	je     4014c3 <shape_area+0x23>
4014ab:	xor    eax,eax
4014ad:	cmp    ecx,0x2
4014b0:	jne    4014d4 <shape_area+0x34>
```

Observed difference: `c-switch-same` inlines the chain into `main`;
`c-switch-split` keeps a real `call 4014a0 <shape_area>` in the timed loop.

### `c-vtable-same` — `benchmarks/ppc/src/shapes3-c-vtable-same/main.ppc`

The timed loop is in `main` and still does the two dependent loads and calls slot `+8`:

```asm
401440:	mov    rdi,QWORD PTR [r14]
401443:	mov    rax,QWORD PTR [rdi]
401446:	call   QWORD PTR [rax+0x8]
401449:	cdqe
40144b:	add    r13,rax
40144e:	add    r14,0x8
401452:	dec    r15
401455:	jne    401440 <main+0x2a0>
```

LLVM removes native ppchibicc's extra stack traffic around the expression.

### `c-vtable-split` — `benchmarks/ppc/src/shapes3-c-vtable-split/main.ppc`

Identical timed loop at the same addresses:

```asm
401440:	mov    rdi,QWORD PTR [r14]
401443:	mov    rax,QWORD PTR [rdi]
401446:	call   QWORD PTR [rax+0x8]
401449:	cdqe
40144b:	add    r13,rax
40144e:	add    r14,0x8
401452:	dec    r15
401455:	jne    401440 <main+0x2a0>
```

Observed difference: none.

## Interpretation

### Dispatch summary

| Mechanism | Variants |
|---|---|
| Inlined tag/discriminant compare chain | C `switch-same`, C++ `switch-same`, Go `switch`, Rust `enum`, Julia `union`, Julia `abstract`, PPC LLVM `c-switch-same` |
| Direct call, chain in callee | C `switch-split`, C++ `switch-split`, PPC `c-switch-same`/`c-switch-split`, PPC LLVM `c-switch-split` |
| Vtable slot `+8` | C `vtable-same`/`vtable-split`, PPC `c-vtable-same`/`c-vtable-split`, PPC LLVM `c-vtable-same`/`c-vtable-split` |
| Vtable slot `+0x18` | C++ `virtual-same`/`virtual-split` |
| Itab slot `+0x18` | Go `iface` |
| Fat-pointer vtable slot `+0x20` | Rust `dyn` |
| `std::visit` `_S_vtable` | C++ `variant-same`/`variant-split` |
| Generated handler table `table[tag]` | PPC `case-*`/`union-*` (open and `-const`), PPC LLVM open `case-*`/`union-*` |
| Closed-family guard + direct switch | PPC LLVM `case-const-*`/`union-const-*` |

### Layout interpretation

| Variant | Element layout | Tag/index |
|---|---|---|
| C `switch-*` | 12-byte tag+union | tag @ 0 |
| C `vtable-*` | 8-byte `Shape *`; vtable pointer @ 0 | vtable slot `+8` |
| C++ `switch-*` | 12-byte tag+union | tag @ 0 |
| C++ `variant-*` | 12 bytes: payload + index | index byte @ `+8` |
| C++ `virtual-*` | 8-byte `unique_ptr<Shape>` | vptr slot `+0x18` |
| Go `switch` | 48-byte value struct | tag @ 0 |
| Go `iface` | 16-byte `(itab, data)` | itab slot `+0x18` |
| Rust `enum` | 24-byte enum, 0x18 stride | discriminant @ `-0x10` |
| Rust `dyn` | 16-byte `(data, vtable)` fat pointer | vtable slot `+0x20` |
| Julia `union` | 16-byte inline payload + tag byte | Julia union tag |
| Julia `abstract` | 8-byte boxed pointer | runtime type id |
| PPC `case-*`, `union-*` (open and `-const`) | 8-byte pointer array | hidden tag @ 0 |
| PPC LLVM `case-*`, `union-*` (open and `-const`) | 8-byte pointer array | hidden tag @ 0 |

### Translation-unit boundary

| Variant pair | `-same` | `-split` |
|---|---|---|
| C `switch` | timed loop has an inlined copy of the chain; standalone local `shape_area` (`t`) remains for print/warmup | timed loop does `call shape_area` (`T` from the other TU); same helper, different linkage and one more call site |
| C `vtable` | `[vt+8]` indirect | identical |
| C++ `switch` | helper inlined into `main` | real `call shape_area(Shape const&)`; chain in callee |
| C++ `variant` | `_S_vtable` slots contain inlined area arithmetic | `_S_vtable` slots are thunks that tail-jump to out-of-line `Rect::area`/`Circle::area`/`Tri::area` |
| C++ `virtual` | `[vptr+0x18]` indirect | identical |
| PPC `case`/`union` (open and `-const`) | `__ppc_ShapeArea_table[tag]` | same table path, different table base |
| PPC `c-switch` | `call shape_area` via `lea` relocation | `call shape_area` via absolute immediate |
| PPC `c-vtable` | `[vt+8]` indirect | identical |
| PPC LLVM `c-switch` | chain inlined into `main` | real `call shape_area`; chain in callee |
| PPC LLVM `case`/`union` (open) | `table[tag]` | same table path, different table base |
| PPC LLVM `case-const`/`union-const` | guard + inlined switch in `main` | guard + switch in `total_area`, direct calls to out-of-line handlers |
| PPC LLVM `c-vtable` | `[vptr+8]` indirect | identical |
| Go, Rust, Julia | no pair | — |

The translation-unit split changes code placement and inlining decisions, not
the dispatch taxonomy: every pair either inlines the same helper or calls the
same out-of-line symbol. The structural changes are C++ `variant`, where the
visit-table slots move from inlined lambdas to out-of-line method thunks, and
PPC LLVM `-const`, where the known-handler switch targets become cross-TU
calls.

## Cross-variant call sites

| Call | Table/slot | Receiver load |
|---|---|---|
| C `vtable-*` | `[vt+8]` | `Shape *` |
| C++ `variant-*` | `_S_vtable[index]` | variant index byte @ `+8` |
| C++ `virtual-*` | `[vptr+0x18]` | `unique_ptr<Shape>` |
| Go `iface` | `[itab+0x18]` | `(itab, data)` |
| Rust `dyn` | `[vtable+0x20]` | `(data, vtable)` |
| PPC `c-vtable-*` | `[vt+8]` | `Shape *` |
| PPC `case-*`/`union-*` | `__ppc_ShapeArea_table[tag]` | tag in object |
| PPC LLVM `c-vtable-*` | `[vt+8]` | `Shape *` |
| PPC LLVM `case-*`/`union-*` | `table[tag]` | tag in object |

## Noinline variants

Go, Rust, and Julia also have `-noinline` variants. They keep the same
representation and layout as the normal variant but forbid handler inlining;
they are not translation-unit splits.

- Go: `//go:noinline` on `(*Shape).Area`; interface variants mark each
  concrete `Area` method.
- Rust: `#[inline(never)]` on `Shape::area` or each trait-impl `area`.
- Julia: `Base.@noinline` on each `area` method.

The Go `switch-noinline` timed loop now contains a direct call:

```asm
  main.go:60  0x4a3092  CALL main.(*Shape).Area(SB)
```

Rust `enum-noinline` calls the out-of-line method:

```asm
  ad40  mov  rdi,r14
  ad43  call b170 <shapes3_enum_noinline::Shape::area>
```

Julia `union-noinline` keeps the union tag dispatch but calls `area` out of
line:

```asm
  movabs rax, offset area
  call   rax
```

`iface`, `dyn`, and `abstract` already use indirect dispatch; `noinline` mainly
makes their handler bodies opaque. With `noinline`, `union` loses its
union-splitting/inlining advantage while `abstract` changes little.

## Notes

- All snippets are from `build/disasm/shapes3/` generated for the toolchain
  snapshot above. Addresses and register allocation are build-specific; the
  mechanism is what matters. Re-run the dump commands for the current host.
- GCC 11.4.0 keeps `shape_area` as a local function in C `switch-same` and
  also emits a chain copy in the timed loop; the print and warmup loops still
  call the helper. C++ `switch-same` is different: the dump contains no
  `shape_area(Shape const&)` symbol, so that helper is fully inlined. Both
  `-split` variants keep the timed call out of line, with the chain in the
  callee.
- PPC is the exception: native ppchibicc emits `total_area` and `shape_area`
  as separate functions and calls them from `main` in both `-same` and
  `-split`; only the call-site encoding differs.
- PPC LLVM dumps use `ppchibicc --backend=llvm -O2`; the warmup sink is
  volatile. LLVM inlines the timed loop into `main`; the `c-switch-same`
  dump's standalone `total_area` has no dispatch or area arithmetic.
- Julia's `mapreduce_impl` is an internal Base API. The dump pins the 6-arg
  specialization by signature; a Julia version change can alter the loop
  structure.
- Go's `switch` and `switch-noinline` use an indexed loop and pointer
  receiver. The normal variant reads fields directly from the slice element;
  `noinline` adds a call to `(*Shape).Area`.
