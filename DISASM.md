# Disassembly report: `shapes3` dispatch

This report quotes the machine code that actually runs inside the timed loop
for every `shapes3` variant, including the `-same`/`-split` translation-unit
pairs. It is generated from:

```sh
./bench.py disasm shapes3
./bench.py disasm shapes3 --lang ppc_llvm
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
| Go | Go 1.27.4 |
| Rust | rustc 1.100.0, release |
| Julia | Julia 1.13.4, JIT |
| PPC | ppchibicc `296005e` |
| PPC LLVM | ppchibicc `296005e`, LLVM 23.1.6, `--backend=llvm -O2` |

All loops below were located by the timing calls in the dump
(`clock_gettime`, `steady_clock::now`, the Rust time call, or the Julia
`mapreduce_impl` entry), then followed to the repeated range-sum.

Addresses and compiler versions describe that snapshot, not necessarily the
host reading this file. Regenerate with `./bench.py disasm shapes3` and
`./bench.py disasm shapes3 --lang ppc_llvm` to refresh them.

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
| Go | `iface` | `main.main` | itab load, slot `+0x18` | yes |
| Rust | `enum` | `shapes3_enum::main` | discriminant compare chain | no |
| Rust | `dyn` | `shapes3_dyn::main` | fat-pointer vtable load, slot `+0x20` | yes |
| Julia | `union` | 6-arg `mapreduce_impl` | inline tag-byte compare chain | no |
| Julia | `abstract` | 6-arg `mapreduce_impl` | boxed pointer, type-id compare chain | no |
| PPC | `case-same` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `case-split` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `union-same` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `union-split` | `total_area` | generated table `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `c-switch-same` | `total_area` → `shape_area` | direct call, then tag compare chain | no |
| PPC | `c-switch-split` | `total_area` → `shape_area` | direct call, then tag compare chain | no |
| PPC | `c-vtable-same` | `total_area` | vtable load, slot `+8` | yes |
| PPC | `c-vtable-split` | `total_area` | vtable load, slot `+8` | yes |
| PPC LLVM | `case-same` | `main` | generated table `table[tag]` | yes |
| PPC LLVM | `case-split` | `main` | generated table `table[tag]` | yes |
| PPC LLVM | `union-same` | `main` | generated table `table[tag]` | yes |
| PPC LLVM | `union-split` | `main` | generated table `table[tag]` | yes |
| PPC LLVM | `c-switch-same` | `main` | inline tag compare chain | no |
| PPC LLVM | `c-switch-split` | `main` → `shape_area` | direct call, then tag compare chain | no |
| PPC LLVM | `c-vtable-same` | `main` | vtable load, slot `+8` | yes |
| PPC LLVM | `c-vtable-split` | `main` | vtable load, slot `+8` | yes |

No compiler emitted a jump table for the three-kind closed tag switch. The
closed variants use compare/branch chains, or the C++ `std::visit` function
table. The PPC open generalizations use a load of a function-pointer table
followed by an indirect call, indexed with the language's hidden runtime tag.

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

### `switch` — `benchmarks/go/src/shapes3-switch/main.go`

The timed loop is in `main.main`; `totalArea` and `Shape.Area` are inlined.
`Shape` is a 48-byte struct with the tag at offset 0. The value receiver
`Area()` forces a 48-byte copy of the element into the main frame.

```asm
main.go:42	0x49ecd4	MOVZX 0x78(SP), R13
main.go:43	0x49ecda	TESTL R13, R13
main.go:43	0x49ecdd	JNE 0x49ecf5
main.go:44	0x49ecdf	MOVQ 0x80(SP), R13
main.go:44	0x49ece7	MOVQ 0x88(SP), R15
main.go:44	0x49ecef	IMULQ R15, R13
main.go:45	0x49ecf5	CMPL R13, $0x1
main.go:45	0x49ecf9	JNE 0x49ed0d
main.go:46	0x49ed03	IMULQ R15, R15
main.go:46	0x49ed07	LEAQ 0(R15)(R15*2), R13
main.go:47	0x49ed0d	CMPL R13, $0x2
main.go:48	0x49ed23	IMULQ R13, R15
...
main.go:56	0x49eca3	ADDQ $0x30, DI
main.go:56	0x49eca7	ADDQ R13, R11
main.go:55	0x49ecaa	DECQ R8
main.go:55	0x49ecad	TESTQ R8, R8
main.go:55	0x49ecb0	JLE 0x49ec83
```

The switch is a tag compare chain. The 48-byte copy is visible in the loop; a
pointer-based Go variant would avoid it.

### `iface` — `benchmarks/go/src/shapes3-iface/main.go`

The timed loop is in `main.main`; `totalArea` is inlined into it. An interface
value is an `(itab, data)` pair; `Area` is the first method in the itab's
function table, at `itab+0x18`.

```asm
main.go:36	0x49ef21	MOVQ 0x8(DI), AX
main.go:36	0x49ef25	MOVQ 0(DI), CX
main.go:37	0x49ef28	MOVQ 0x18(CX), CX
main.go:37	0x49ef2c	CALL CX
main.go:36	0x49ef36	ADDQ $0x10, DI
main.go:37	0x49ef3f	LEAQ 0(CX)(AX*1), R12
...
main.go:36	0x49ef4b	DECQ R8
main.go:36	0x49ef85	TESTQ R8, R8
main.go:36	0x49ef88	JG 0x49ef0c
...
main.go:85	0x49eedf	ADDQ R12, SI
```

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
401826:	lea    rax,[rip+0x21d]        # 401a4a <total_area>
40182d:	pop    rdi
40182e:	pop    rsi
40182f:	mov    r10,rax
401832:	mov    rax,0x0
401839:	call   r10
```

### `case-same` — `benchmarks/ppc/src/shapes3-case-same/main.ppc`

The timed loop is `total_area`. `ShapeArea<shapes[i]>()` lowers to an index into the generated dispatch table
`__ppc_ShapeArea_table`. The hidden tag is the first `int` of the pointed-to
object; elements are pointers (8-byte stride). The table path is the same in
`-same` and `-split`.

```asm
4022ec:	add    rax,0x0
4022f0:	movsxd rax,DWORD PTR [rax]
4022f3:	movsxd rax,eax
4022f6:	pop    rdi
4022f7:	imul   rax,rdi
4022fb:	push   rax
4022fc:	lea    rax,[rip+0x4465]        # 406768 <__ppc_ShapeArea_table>
402303:	mov    rax,QWORD PTR [rax]
402306:	pop    rdi
402307:	add    rax,rdi
40230a:	mov    rax,QWORD PTR [rax]
40230d:	pop    rdi
40230e:	mov    r10,rax
402311:	mov    rax,0x0
402318:	call   r10
```

### `case-split` — `benchmarks/ppc/src/shapes3-case-split/main.ppc`

The timed loop is `total_area`. The same generated-table path, with only the table base and code addresses
changed by the translation-unit split:

```asm
402148:	add    rax,0x0
40214c:	movsxd rax,DWORD PTR [rax]
40214f:	movsxd rax,eax
402152:	pop    rdi
402153:	imul   rax,rdi
402157:	push   rax
402158:	lea    rax,[rip+0x4709]        # 406868 <__ppc_ShapeArea_table>
40215f:	mov    rax,QWORD PTR [rax]
402162:	pop    rdi
402163:	add    rax,rdi
402166:	mov    rax,QWORD PTR [rax]
402169:	pop    rdi
40216a:	mov    r10,rax
40216d:	mov    rax,0x0
402174:	call   r10
```

Observed difference: none in the dispatch mechanism. The open generalization
is not specialized per translation unit, so both use
`__ppc_ShapeArea_table[tag]`; only the table address differs.

### `union-same` — `benchmarks/ppc/src/shapes3-union-same/main.ppc`

The timed loop is `total_area`. The inline generalization uses a 32-byte object (`0x20` stride) and the same
tag-indexed table.

```asm
403b0d:	lea    rax,[rbp-0x10]
403b11:	mov    rax,QWORD PTR [rax]
403b14:	add    rax,0x0
403b18:	movsxd rax,DWORD PTR [rax]
403b1b:	movsxd rax,eax
403b1e:	pop    rdi
403b1f:	imul   rax,rdi
403b23:	push   rax
403b24:	lea    rax,[rip+0x3a7d]        # 4075a8 <__ppc_ShapeArea_table>
403b2b:	mov    rax,QWORD PTR [rax]
403b2e:	pop    rdi
403b2f:	add    rax,rdi
403b32:	mov    rax,QWORD PTR [rax]
403b35:	pop    rdi
403b36:	mov    r10,rax
403b39:	mov    rax,0x0
403b40:	call   r10
```

The stride is visible earlier in the same function:

```asm
403ad2:	mov    rax,0x20
```

### `union-split` — `benchmarks/ppc/src/shapes3-union-split/main.ppc`

The timed loop is `total_area`. The same 32-byte inline layout and the same table path:

```asm
403970:	add    rax,0x0
403974:	movsxd rax,DWORD PTR [rax]
403977:	movsxd rax,eax
40397a:	pop    rdi
40397b:	imul   rax,rdi
40397f:	push   rax
403980:	lea    rax,[rip+0x3d21]        # 4076a8 <__ppc_ShapeArea_table>
403987:	mov    rax,QWORD PTR [rax]
40398a:	pop    rdi
40398b:	add    rax,rdi
40398e:	mov    rax,QWORD PTR [rax]
403991:	pop    rdi
403992:	mov    r10,rax
403995:	mov    rax,0x0
40399c:	call   r10
```

Observed difference: none in dispatch. `case` stores an array of pointers;
`union` stores the 32-byte objects inline. `-same` and `-split` both dispatch
through the same generated table shape, so the difference is layout (pointer
indirection and cache footprint), not dispatch mechanism.

### `c-switch-same` — `benchmarks/ppc/src/shapes3-c-switch-same/main.ppc`

The timed loop is `total_area`, which calls `shape_area`; `shape_area` reads the tag at `Shape+0`. The
call target is a link-time constant address.

```asm
401afc:	lea    rax,[rip+0x68]        # 401b6b <shape_area>
401b03:	pop    rdi
401b04:	mov    r10,rax
401b07:	mov    rax,0x0
401b0e:	call   r10
...
401b86:	movsxd rax,DWORD PTR [rax]
401b89:	cmp    eax,0x2
401b8c:	je     401c16 <shape_area+0xab>
401b92:	cmp    eax,0x1
401b95:	je     401bd7 <shape_area+0x6c>
401b97:	cmp    eax,0x0
401b9a:	je     401ba1 <shape_area+0x36>
401b9c:	jmp    401c55 <shape_area+0xea>
```

The only dynamic choice is the tag chain inside `shape_area`. `call r10` is
ppchibicc's static call sequence here: `r10` is loaded with the link-time
constant address of `shape_area`, so this is a direct call, not an indirect
transfer.

### `c-switch-split` — `benchmarks/ppc/src/shapes3-c-switch-split/main.ppc`

The timed loop is `total_area`, which still calls `shape_area`; the translation-unit boundary
merely replaces the relocation with a constant address. `shape_area` is now
emitted at `401f47`.

```asm
401afc:	mov    rax,0x401f47
401b03:	pop    rdi
401b04:	mov    r10,rax
401b07:	mov    rax,0x0
401b0e:	call   r10
...
401f62:	movsxd rax,DWORD PTR [rax]
401f65:	cmp    eax,0x2
401f68:	je     401ff2 <shape_area+0xab>
401f6e:	cmp    eax,0x1
401f71:	je     401fb3 <shape_area+0x6c>
401f73:	cmp    eax,0x0
401f76:	je     401f7d <shape_area+0x36>
401f78:	jmp    402031 <shape_area+0xea>
```

Observed difference: none in mechanism. Both variants keep the direct call
(`call r10` with a statically known target); only the call-site encoding (`lea`
with a symbol versus an absolute immediate) and the callee address differ.

### `c-vtable-same` — `benchmarks/ppc/src/shapes3-c-vtable-same/main.ppc`

The timed loop is `total_area`. It loads the object pointer, then the vtable, then slot `+8`:

```asm
401cb3:	add    rax,rdi
401cb6:	mov    rax,QWORD PTR [rax]
401cb9:	add    rax,0x0
401cbd:	mov    rax,QWORD PTR [rax]
401cc0:	add    rax,0x8
401cc4:	mov    rax,QWORD PTR [rax]
401cc7:	pop    rdi
401cc8:	mov    r10,rax
401ccb:	mov    rax,0x0
401cd2:	call   r10
```

This is the same table-slot mechanism as C's vtable, with ppchibicc's extra
stack traffic around the expression.

### `c-vtable-split` — `benchmarks/ppc/src/shapes3-c-vtable-split/main.ppc`

The timed loop is identical to `c-vtable-same` at the same addresses:

```asm
401cb3:	add    rax,rdi
401cb6:	mov    rax,QWORD PTR [rax]
401cb9:	add    rax,0x0
401cbd:	mov    rax,QWORD PTR [rax]
401cc0:	add    rax,0x8
401cc4:	mov    rax,QWORD PTR [rax]
401cc7:	pop    rdi
401cc8:	mov    r10,rax
401ccb:	mov    rax,0x0
401cd2:	call   r10
```

Observed difference: none. Both remain indirect through `[vt+8]`.

## PPC LLVM

These dumps come from ppchibicc's LLVM backend at `-O2`. The warmup sink is
volatile; LLVM inlines the timed loop into
`main`, so unlike native ppchibicc there is no separate `total_area` frame to
inspect. In `c-switch-same`, the standalone `total_area` symbol contains only
a dead countdown loop and no dispatch or area arithmetic. The split variants
compile the helper as a separate object and call it across the TU boundary;
there is no LTO.

### `case-same` — `benchmarks/ppc/src/shapes3-case-same/main.ppc`

The timed loop is in `main`. It keeps the generated handler table and indexes it by the hidden tag:

```asm
4014a0:	mov    rdi,QWORD PTR [r15]
4014a3:	mov    rax,QWORD PTR [r13+0x0]
4014a7:	movsxd rcx,DWORD PTR [rdi]
4014aa:	call   QWORD PTR [rax+rcx*8]
4014ad:	cdqe
4014af:	add    rbp,rax
4014b2:	add    r15,0x8
4014b6:	dec    r12
4014b9:	jne    4014a0 <main+0x2e0>
```

Elements are pointers (`add r15,0x8`).

### `case-split` — `benchmarks/ppc/src/shapes3-case-split/main.ppc`

The timed loop in `main` is identical to `case-same` at the same addresses:

```asm
4014a0:	mov    rdi,QWORD PTR [r15]
4014a3:	mov    rax,QWORD PTR [r13+0x0]
4014a7:	movsxd rcx,DWORD PTR [rdi]
4014aa:	call   QWORD PTR [rax+rcx*8]
4014ad:	cdqe
4014af:	add    rbp,rax
4014b2:	add    r15,0x8
4014b6:	dec    r12
4014b9:	jne    4014a0 <main+0x2e0>
```

Observed difference: none in the timed loop.

### `union-same` — `benchmarks/ppc/src/shapes3-union-same/main.ppc`

The timed loop is in `main`. It does the same table lookup, with the 32-byte inline object stride:

```asm
401a50:	mov    rax,QWORD PTR [rbx]
401a53:	movsxd rcx,DWORD PTR [r15]
401a56:	mov    rdi,r15
401a59:	call   QWORD PTR [rax+rcx*8]
401a5c:	cdqe
401a5e:	add    r13,rax
401a61:	add    r15,0x20
401a65:	dec    r12
401a68:	jne    401a50 <main+0x890>
```

### `union-split` — `benchmarks/ppc/src/shapes3-union-split/main.ppc`

Identical timed loop and 32-byte stride:

```asm
401a50:	mov    rax,QWORD PTR [rbx]
401a53:	movsxd rcx,DWORD PTR [r15]
401a56:	mov    rdi,r15
401a59:	call   QWORD PTR [rax+rcx*8]
401a5c:	cdqe
401a5e:	add    r13,rax
401a61:	add    r15,0x20
401a65:	dec    r12
401a68:	jne    401a50 <main+0x890>
```

Observed difference: none. Both use one 8-byte table slot per tag.

### `c-switch-same` — `benchmarks/ppc/src/shapes3-c-switch-same/main.ppc`

`main` performs the tag chain and area arithmetic directly:

```asm
40142b:	mov    r9d,DWORD PTR [rsi]
40142e:	cmp    r9d,0x2
401432:	je     401450 <main+0x2d0>
401434:	cmp    r9d,0x1
401438:	je     401410 <main+0x290>
40143a:	xor    r8d,r8d
40143d:	test   r9d,r9d
401440:	jne    40141c <main+0x29c>
401442:	mov    r8d,DWORD PTR [rsi+0x8]
401446:	imul   r8d,DWORD PTR [rsi+0x4]
...
401450:	mov    r9d,DWORD PTR [rsi+0x8]
401454:	imul   r9d,DWORD PTR [rsi+0x4]
401459:	mov    r8d,r9d
40145c:	shr    r8d,0x1f
401460:	add    r8d,r9d
401463:	sar    r8d,1
401466:	jmp    40141c <main+0x29c>
```

This is a fully inlined compare-chain loop in `main`.

### `c-switch-split` — `benchmarks/ppc/src/shapes3-c-switch-split/main.ppc`

The timed loop in `main` calls `shape_area`; the chain is in the callee.

```asm
4013f0:	mov    rdi,r15
4013f3:	call   401460 <shape_area>
4013f8:	cdqe
4013fa:	add    r13,rax
4013fd:	add    r15,0xc
401401:	dec    r12
401404:	jne    4013f0 <main+0x270>
...
401460:	mov    ecx,DWORD PTR [rdi]
401462:	test   ecx,ecx
401464:	je     40148d <shape_area+0x2d>
401466:	cmp    ecx,0x1
401469:	je     401483 <shape_area+0x23>
40146b:	xor    eax,eax
40146d:	cmp    ecx,0x2
401470:	jne    401494 <shape_area+0x34>
```

Observed difference: `c-switch-same` inlines the chain into `main`;
`c-switch-split` keeps a real `call 401460 <shape_area>` in the timed loop.

### `c-vtable-same` — `benchmarks/ppc/src/shapes3-c-vtable-same/main.ppc`

The timed loop is in `main` and still does the two dependent loads and calls slot `+8`:

```asm
4013f0:	mov    rdi,QWORD PTR [r13+0x0]
4013f4:	mov    rax,QWORD PTR [rdi]
4013f7:	call   QWORD PTR [rax+0x8]
4013fa:	cdqe
4013fc:	add    rbx,rax
4013ff:	add    r13,0x8
401403:	dec    r12
401406:	jne    4013f0 <main+0x250>
```

LLVM removes native ppchibicc's extra stack traffic around the expression.

### `c-vtable-split` — `benchmarks/ppc/src/shapes3-c-vtable-split/main.ppc`

Identical timed loop at the same addresses:

```asm
4013f0:	mov    rdi,QWORD PTR [r13+0x0]
4013f4:	mov    rax,QWORD PTR [rdi]
4013f7:	call   QWORD PTR [rax+0x8]
4013fa:	cdqe
4013fc:	add    rbx,rax
4013ff:	add    r13,0x8
401403:	dec    r12
401406:	jne    4013f0 <main+0x250>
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
| Generated handler table `table[tag]` | PPC `case-*`/`union-*`, PPC LLVM `case-*`/`union-*` |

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
| PPC `case-*` | 8-byte pointer array | hidden tag @ 0 |
| PPC `union-*` | 32-byte inline object, 0x20 stride | hidden tag @ 0 |
| PPC LLVM `case-*` | 8-byte pointer array | hidden tag @ 0 |
| PPC LLVM `union-*` | 32-byte inline object, 0x20 stride | hidden tag @ 0 |

### Translation-unit boundary

| Variant pair | `-same` | `-split` |
|---|---|---|
| C `switch` | timed loop has an inlined copy of the chain; standalone local `shape_area` (`t`) remains for print/warmup | timed loop does `call shape_area` (`T` from the other TU); same helper, different linkage and one more call site |
| C `vtable` | `[vt+8]` indirect | identical |
| C++ `switch` | helper inlined into `main` | real `call shape_area(Shape const&)`; chain in callee |
| C++ `variant` | `_S_vtable` slots contain inlined area arithmetic | `_S_vtable` slots are thunks that tail-jump to out-of-line `Rect::area`/`Circle::area`/`Tri::area` |
| C++ `virtual` | `[vptr+0x18]` indirect | identical |
| PPC `case` | `__ppc_ShapeArea_table[tag]` | same table path, different table base address |
| PPC `union` | `__ppc_ShapeArea_table[tag]` | same table path, different table base address |
| PPC `c-switch` | `call shape_area` via `lea` relocation | `call shape_area` via absolute immediate |
| PPC `c-vtable` | `[vt+8]` indirect | identical |
| PPC LLVM `c-switch` | chain inlined into `main` | real `call shape_area`; chain in callee |
| PPC LLVM `case`/`union` | `table[tag]` | identical |
| PPC LLVM `c-vtable` | `[vptr+8]` indirect | identical |
| Go, Rust, Julia | no pair | — |

The translation-unit split changes code placement and inlining decisions, not
the dispatch taxonomy: every pair either inlines the same helper or calls the
same out-of-line symbol. The one structural change is C++ `variant`, where the
visit-table slots move from inlined lambdas to out-of-line method thunks.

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
- Go's `switch` copy of the 48-byte value is a property of the benchmark's
  value receiver, not of the tag dispatch itself.
