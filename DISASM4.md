# Disassembly report: `shapes4` dispatch

This is the four-shape companion to [DISASM.md](DISASM.md). `shapes4` is the
same benchmark protocol with a fourth `Square` alternative:

```text
rect 3 4
circle 2
rect 5 6
tri 3 4
square 5
```

`Square` area is `s * s`; expected total is 85. Every language is built twice
where the harness supports it: a `-same` arrangement keeps the shape helpers in
the same translation unit as the driver, and a `-split` arrangement moves them
into a separate TU so the driver can only call them through their external
entry points.

```sh
./bench.py run shapes4
./bench.py disasm shapes4
./bench.py disasm shapes4 --lang ppc_llvm
```

Dumps are written to `build/disasm/shapes4/`, one file per variant. Toolchains
used to generate this report snapshot:

| Language | Compiler / runtime |
|---|---|
| C | GCC 11.4.0, `-O3 -DNDEBUG` |
| C++ | GCC 11.4.0, `-O3 -DNDEBUG` |
| Go | Go 1.27.4 |
| Rust | rustc 1.100.0, release |
| Julia | Julia 1.13.4, JIT |
| PPC | ppchibicc `976d561` |
| PPC LLVM | ppchibicc `976d561`, LLVM 21.1.8, `--backend=llvm -O2` |

Addresses and compiler versions describe this snapshot, not necessarily the
host reading this file. Regenerate with `./bench.py disasm shapes4` and
`./bench.py disasm shapes4 --lang ppc_llvm` to refresh them.

## Summary

| Language | Variant | Timed loop | Dispatch | Indirect transfer |
|---|---|---|---|---|
| C | `switch-same` | `main` 0x13a0, inlined `total_area` and inlined `shape_area` copy | tag compare chain | no |
| C | `switch-split` | `main` 0x1360 calls `shape_area` | tag compare chain | no |
| C | `vtable-same` | `main` 0x13c8 | vtable slot `+0x8` | yes |
| C | `vtable-split` | `main` 0x13c8 | vtable slot `+0x8` | yes |
| C++ | `switch-same` | `main` 0x1988, inlined `total_area` | tag compare chain | no |
| C++ | `switch-split` | `main` 0x1900 calls `shape_area` | tag compare chain | no |
| C++ | `variant-same` | `main` 0x2928, `_S_vtable` dispatch | variant-index function table | yes |
| C++ | `variant-split` | `main` 0x28e8, `_S_vtable` dispatch | variant-index function table; callees out of line | yes |
| C++ | `virtual-same` | `main` 0x2940 | vtable slot `+0x18` | yes |
| C++ | `virtual-split` | `main` 0x2910 | vtable slot `+0x18` | yes |
| Go | `switch` | `main.main` 0x49ede0 | tag compare chain | no |
| Go | `iface` | `main.main` 0x49efeb | itab slot `+0x18` | yes |
| Rust | `enum` | `shapes4_enum::main` 0x173d0 | discriminant jump table | yes |
| Rust | `dyn` | `shapes4_dyn::main` 0x178e0 | vtable slot `+0x20` | yes |
| Julia | `union` | `_mapreduce` loop `L486` 0xd796 | union-tag jump table | yes |
| Julia | `abstract` | `mapreduce_impl` loop `L416` 0xe0a0 | two `ijl_apply_generic` calls per element | yes |
| PPC | `case-same`, `case-const-same`, `union-same`, `union-const-same` | `total_area` 0x402245 (open) / 0x401ff7 (closed) | `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `case-split`, `case-const-split`, `union-split`, `union-const-split` | `total_area` 0x402245 (open) / 0x401ff7 (closed) | `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `c-switch-same` | `total_area` 0x401a5a | tag compare chain in `shape_area` 0x401b5d | no |
| PPC | `c-switch-split` | `total_area` 0x401a5a | tag compare chain in `shape_area` 0x401f06 | no |
| PPC | `c-vtable-same` | `total_area` 0x401bc4 | vtable slot `+0x8` | yes |
| PPC | `c-vtable-split` | `total_area` 0x401bc4 | vtable slot `+0x8` | yes |
| PPC LLVM | `case-same`, `case-split`, `union-same`, `union-split` | `main` 0x401520 (same) / 0x401520 (split) | `__ppc_ShapeArea_table[tag]` | yes |
| PPC LLVM | `case-const-same`, `union-const-same` | `main` 0x4015a5 | known-handler guard + direct switch | yes (fallback) |
| PPC LLVM | `case-const-split`, `union-const-split` | `main` 0x401546 calls `total_area` 0x4015d0 | known-handler guard + direct calls in `total_area` | yes (fallback) |
| PPC LLVM | `c-switch-same` | `main` 0x401495, inlined | tag-indexed jump table | yes |
| PPC LLVM | `c-switch-split` | `main` 0x401450 calls `shape_area` 0x4014c0 | tag-indexed jump table in `shape_area` | yes |
| PPC LLVM | `c-vtable-same` | `main` 0x401470 | vtable slot `+0x8` | yes |
| PPC LLVM | `c-vtable-split` | `main` 0x401470 | vtable slot `+0x8` | yes |

## C

GCC 11.4.0 inlines `total_area` in both arrangements. In `switch-same` it also
inlines a copy of the `static shape_area` into the timed loop, while an
out-of-line copy remains for the print and validation loops; `switch-split`
calls the external `shape_area` inside the timed loop. No arrangement uses an
indirect jump.

### `switch-same`

The timed loop (0x13a0-0x13fa, between the two `clock_gettime` calls) carries an
inlined copy of `shape_area`: the tag tests and arithmetic appear directly in
`main`. The out-of-line `shape_area` at 0x15c0 still exists, but it is called
only by the print loop (0x12ff) and the pre-timer accumulation loop (0x1357),
both outside the timed region.

```asm
13a0:	mov    rax,r9
13a3:	xor    ecx,ecx
13a5:	test   ebx,ebx
13a7:	jne    13c8 <main+0x2c8>
13a9:	jmp    13f0 <main+0x2f0>
...
13c8:	mov    edx,DWORD PTR [rax]
13ca:	cmp    edx,0x2
13cd:	je     1470 <main+0x370>
13d3:	ja     1450 <main+0x350>
13d5:	test   edx,edx
13d7:	jne    13b0 <main+0x2b0>
13d9:	mov    edx,DWORD PTR [rax+0x4]
13dc:	imul   edx,DWORD PTR [rax+0x8]
13e0:	add    rax,0xc
13e4:	movsxd rdx,edx
13e7:	add    rcx,rdx
13ea:	cmp    rsi,rax
13ed:	jne    13c8 <main+0x2c8>
13f0:	add    rdi,0x1
13f4:	add    rbp,rcx
13f7:	cmp    r8,rdi
13fa:	jne    13a0 <main+0x2a0>
```

The tail of the chain:

```asm
1450:	cmp    edx,0x3
1453:	jne    13bf <main+0x2bf>
1459:	mov    edx,DWORD PTR [rax+0x4]
145c:	imul   edx,edx
145f:	movsxd rdx,edx
1462:	add    rcx,rdx
1465:	jmp    13bf <main+0x2bf>
```

### `switch-split`

`main` keeps the loop but calls the out-of-line `shape_area` at 0x1560; the tag
chain moved into that function.

```asm
1360:	mov    rdi,r14
1363:	add    r14,0xc
1367:	call   1560 <shape_area>
136c:	cdqe
136e:	add    rbx,rax
1371:	cmp    r12,r14
1374:	jne    1360 <main+0x260>
```

```asm
1560:	endbr64
1564:	mov    eax,DWORD PTR [rdi]
1566:	cmp    eax,0x2
1569:	je     15a0 <shape_area+0x40>
156b:	ja     1580 <shape_area+0x20>
156d:	test   eax,eax
156f:	je     1598 <shape_area+0x38>
1571:	mov    eax,DWORD PTR [rdi+0x4]
1574:	imul   eax,eax
1577:	lea    eax,[rax+rax*2]
157a:	ret
```

So `switch-same` inlines the chain and the arithmetic, while `switch-split`
pays a real call per element and keeps the compare chain in `shape_area`.

### `vtable-same`

`area` is vtable slot 1; the fourth concrete type does not change the loop.

```asm
13c8:	mov    r15,QWORD PTR [rsp+0x18]
13cd:	xor    ebx,ebx
13cf:	test   r12d,r12d
13d2:	je     13ef <main+0x2af>
13d8:	mov    rdi,QWORD PTR [r15]
13db:	add    r15,0x8
13df:	mov    rax,QWORD PTR [rdi]
13e2:	call   QWORD PTR [rax+0x8]
13e5:	cdqe
13e7:	add    rbx,rax
13ea:	cmp    r15,rbp
13ed:	jne    13d8 <main+0x298>
```

### `vtable-split`

The dump is byte-identical in this loop; only string addresses and symbol
ordering differ from `vtable-same`. The same indirect slot call is used.

```asm
13c8:	mov    r15,QWORD PTR [rsp+0x18]
13cd:	xor    ebx,ebx
13cf:	test   r12d,r12d
13d2:	je     13ef <main+0x2af>
13d8:	mov    rdi,QWORD PTR [r15]
13db:	add    r15,0x8
13df:	mov    rax,QWORD PTR [rdi]
13e2:	call   QWORD PTR [rax+0x8]
13e5:	cdqe
13e7:	add    rbx,rax
13ea:	cmp    r15,rbp
13ed:	jne    13d8 <main+0x298>
```

## C++

GCC 11.4.0 keeps a compare chain for the C++ `switch-same` and `switch-split`
arrangements at four alternatives; it does not build the jump table that Clang
produced for `shapes3`. The `std::variant` path still uses a visitor function
table.

### `switch-same`

`total_area` is inlined into `main`; the four tags are tested directly.

```asm
1988:	mov    rax,r13
198b:	xor    ecx,ecx
198d:	cmp    rbx,r13
1990:	jne    19b0 <main+0x640>
1992:	jmp    19e0 <main+0x670>
...
19b0:	mov    edx,DWORD PTR [rax]
19b2:	cmp    edx,0x2
19b5:	je     1aa8 <main+0x738>
19bb:	ja     1a88 <main+0x718>
19c1:	test   edx,edx
19c3:	jne    1998 <main+0x628>
19c5:	mov    edx,DWORD PTR [rax+0x4]
19c8:	imul   edx,DWORD PTR [rax+0x8]
19cc:	add    rax,0xc
19d0:	movsxd rdx,edx
19d3:	add    rcx,rdx
19d6:	cmp    rbx,rax
19d9:	jne    19b0 <main+0x640>
19e0:	add    rsi,0x1
19e4:	add    rbp,rcx
19e7:	cmp    rsi,rdi
19ea:	jne    1988 <main+0x618>
```

### `switch-split`

The timed loop calls `shape_area(Shape const&)` at 0x1da0. That function keeps
the same compare chain, so the split costs an extra call and nothing else.

```asm
1900:	mov    rbp,r14
1903:	xor    r12d,r12d
1906:	cmp    rbx,r14
1909:	je     1926 <main+0x596>
1910:	mov    rdi,rbp
1913:	call   1da0 <shape_area(Shape const&)>
1918:	cdqe
191a:	add    rbp,0xc
191e:	add    r12,rax
1921:	cmp    rbx,rbp
1924:	jne    1910 <main+0x580>
```

```asm
1da0:	endbr64
1da4:	mov    eax,DWORD PTR [rdi]
1da6:	cmp    eax,0x2
1da9:	je     1de0 <shape_area(Shape const&)+0x40>
1dab:	ja     1dc0 <shape_area(Shape const&)+0x20>
1dad:	test   eax,eax
1daf:	je     1dd8 <shape_area(Shape const&)+0x38>
1db1:	mov    eax,DWORD PTR [rdi+0x4]
1db4:	imul   eax,eax
1db7:	lea    eax,[rax+rax*2]
1dba:	ret
```

### `variant-same`

`std::visit` dispatches through the visitor `_S_vtable` at 0x5c80, indexed by
the variant index byte at `+0x8`. The table entries are the inlined visitor
bodies, so the indirect call lands directly on the arithmetic.

```asm
2928:	movzx  eax,BYTE PTR [rbx+0x8]
292c:	mov    rsi,rbx
292f:	mov    rdi,r12
2932:	call   QWORD PTR [r13+rax*8+0x0]
2937:	cdqe
2939:	add    rbx,0xc
293d:	add    rbp,rax
2940:	cmp    rbx,r15
2943:	jne    2928 <main+0x5b8>
```

```asm
30b0:	endbr64
30b4:	mov    eax,DWORD PTR [rsi+0x4]
30b7:	imul   eax,DWORD PTR [rsi]
30ba:	ret
```

### `variant-split`

The timed loop still does an indexed indirect call through the same `_S_vtable`,
but each entry now tail-jumps to an out-of-line `Rect::area`, `Circle::area`,
`Tri::area`, or `Square::area` in the split TU.

```asm
28e8:	movzx  eax,BYTE PTR [rbx+0x8]
28ec:	mov    rsi,rbx
28ef:	mov    rdi,r12
28f2:	call   QWORD PTR [r13+rax*8+0x0]
28f7:	cdqe
28f9:	add    rbx,0xc
28fd:	add    rbp,rax
2900:	cmp    rbx,r15
2903:	jne    28e8 <main+0x578>
```

```asm
3070:	endbr64
3074:	mov    rdi,rsi
3077:	jmp    31a0 <Rect::area() const>
```

```asm
31a0:	endbr64
31a4:	mov    eax,DWORD PTR [rdi]
31a6:	imul   eax,DWORD PTR [rdi+0x4]
31aa:	ret
```

### `virtual-same`

Virtual dispatch is a vtable load and slot call; adding `Square` only adds a
fourth viable class.

```asm
2950:	mov    rdi,QWORD PTR [rbp+0x0]
2954:	mov    rax,QWORD PTR [rdi]
2957:	call   QWORD PTR [rax+0x18]
295a:	cdqe
295c:	add    rbp,0x8
2960:	add    r12,rax
2963:	cmp    rbx,rbp
2966:	jne    2950 <main+0x5e0>
```

### `virtual-split`

Identical indirect transfer; the only difference is that the four `area`
methods live in the split TU.

```asm
2920:	mov    rdi,QWORD PTR [rbp+0x0]
2924:	mov    rax,QWORD PTR [rdi]
2927:	call   QWORD PTR [rax+0x18]
292a:	cdqe
292c:	add    rbp,0x8
2930:	add    r12,rax
2933:	cmp    rbx,rbp
2936:	jne    2920 <main+0x590>
```

## Go

Go has a single variant per dispatch style; there is no `-same`/`-split` pair.
`totalArea` is inlined into `main.main` in both.

### `switch`

Four kinds still compile to a compare chain. `Shape` is 56 bytes and the value
receiver copies it into the frame.

```asm
  main.go:112		0x49ede0		4885d2				TESTQ DX, DX
  main.go:112		0x49ede3		0f8ecf000000			JLE 0x49eeb8
  main.go:61		0x49edf4		4883c738			ADDQ $0x38, DI
  main.go:62		0x49edf8		4d01eb				ADDQ R13, R11
  main.go:61		0x49ee00		4d85c0				TESTQ R8, R8
  main.go:61		0x49ee03		7ecc				JLE 0x49edd1
  main.go:61		0x49ee05		4c8d6c2478			LEAQ 0x78(SP), R13
...
  main.go:46		0x49ee31		440fb66c2478			MOVZX 0x78(SP), R13
  main.go:46		0x49ee37		4180fd01			CMPL R13, $0x1
  main.go:49		0x49ee3b		7730				JA 0x49ee6d
  main.go:48		0x49ee55		4d0fafef			IMULQ R15, R13
...
  main.go:51		0x49ee6d		4180fd02			CMPL R13, $0x2
  main.go:52		0x49ee83		4d0fafef			IMULQ R15, R13
  main.go:53		0x49ee99		4180fd03			CMPL R13, $0x3
  main.go:54		0x49eea7		4d0fafed			IMULQ R13, R13
```

No indirect jump appears in the loop.

### `iface`

The interface value is still an `(itab, data)` pair with `Area` at `itab+0x18`.

```asm
  main.go:41		0x49f021		488b4708			MOVQ 0x8(DI), AX
  main.go:41		0x49f025		488b0f				MOVQ 0(DI), CX
  main.go:42		0x49f028		488b4918			MOVQ 0x18(CX), CX
  main.go:42		0x49f02c		ffd1				CALL CX
  main.go:41		0x49f036		4883c710			ADDQ $0x10, DI
  main.go:42		0x49f03f		4c8d2401			LEAQ 0(CX)(AX*1), R12
```

## Rust

Rust has `enum` and `dyn` only; there is no `-same`/`-split` pair.

### `enum`

rustc/LLVM emits a relative jump table indexed by the discriminant.

```asm
173d0:	inc    rcx
173d3:	add    rsi,rdi
173d6:	mov    QWORD PTR [rsp+0x10],rsi
173db:	cmp    rcx,rbx
173de:	je     17453 <shapes4_enum::main+0xf83>
173e0:	mov    r8,rax
173e3:	mov    r9,r15
173e6:	xor    edi,edi
173e8:	jmp    17410 <shapes4_enum::main+0xf40>
...
17410:	mov    r11,QWORD PTR [r8-0x10]
17414:	mov    r10,QWORD PTR [r8-0x8]
17418:	movsxd r11,DWORD PTR [rdx+r11*4]
1741c:	add    r11,rdx
1741f:	jmp    r11
17422:	imul   r10,QWORD PTR [r8]
17430:	imul   r10,r10
17440:	imul   r10,r10
17444:	lea    r10,[r10+r10*2]
17404:	add    rdi,r10
17407:	add    r8,0x18
```

`Shape` is 24 bytes (8-byte discriminant + 16-byte payload).

### `dyn`

Dynamic dispatch is a fat pointer plus vtable slot `+0x20`.

```asm
178e0:	mov    r13,QWORD PTR [rsp+0x30]
178e5:	xor    r12d,r12d
178f0:	mov    rdi,QWORD PTR [r13-0x8]
178f4:	mov    rax,QWORD PTR [r13+0x0]
178f8:	call   QWORD PTR [rax+0x20]
178fb:	add    r12,rax
178fe:	add    r13,0x10
17902:	dec    rbp
17905:	jne    178f0 <shapes4_dyn::main+0x1010>
```

## Julia

Julia has `union` and `abstract` only; there is no `-same`/`-split` pair.

### `union`

The four-type `Union` still dispatches through a JIT-emitted, tag-indexed jump
table.

```asm
L486:
; d796: 44 0f b6 1c 39
	movzx	r11d, byte ptr [rcx + rdi]
; d79b: 4c 8b 56 f8
	mov	r10, qword ptr [rsi - 8]
; d79f: 4c 8b 0e
	mov	r9, qword ptr [rsi]
; d7a2: 43 ff 24 d8
	jmp	qword ptr [r8 + 8*r11]
; d7a6: 4d 0f af d2
	imul	r10, r10
; d7aa: 4f 8d 0c 52
	lea	r9, [r10 + 2*r10]
```

The table base `r8` is JIT memory and is not a static `.rodata` address, so it
moves between processes. The mechanism is still an indirect tag jump.

### `abstract`

With four concrete subtypes Julia exceeds its union-splitting limit and calls
`ijl_apply_generic` twice per element: once for `area`, once for `+`.

```asm
L416:
; e0a0: 48 8b 85 78 ff ff ff
	mov	rax, qword ptr [rbp - 136]
; e0a7: 48 8b 00
	mov	rax, qword ptr [rax]
; e0aa: 4a 8b 04 f8
	mov	rax, qword ptr [rax + 8*r15]
; e0ae: 48 85 c0
	test	rax, rax
; e0b1: 0f 84 de 00 00 00
	je	L661
...
; e0d5: 41 ff d4
	call	r12
...
; e0f0: 41 ff d4
	call	r12
; e0f3: 49 89 c6
	mov	r14, rax
; e0f6: 49 ff c7
	inc	r15
; e0f9: 4d 39 fd
	cmp	r13, r15
; e0fc: 75 a2
	jne	L416
```

There is no inlined type-id chain here; the two generic dispatches are why
`abstract` is much slower than `union`.

## PPC

Native ppchibicc keeps the timed loop in `total_area`; `main` calls it through
a register loaded with its address. The `-same` and `-split` dumps differ only
in symbol placement and the resulting relocation forms, not in dispatch. Note
also that ppchibicc emits every ordinary call as `mov r10,<callee>; call r10`;
a `call r10` by itself is not indirect dispatch.

```asm
  401eb5:	lea    rax,[rip+0x389]        # 402245 <total_area>
  401ebc:	pop    rdi
  401ebd:	pop    rsi
  401ebe:	mov    r10,rax
  401ec1:	mov    rax,0x0
  401ec8:	call   r10
```

### `case-same`, `case-const-same`, `union-same`, `union-const-same`

These four share the timed loop: `total_area` indexes
`__ppc_ShapeArea_table` by the hidden tag and calls the selected handler. The
driver stores `struct Shape *` in every variant, so the element stride is 8
bytes; the `union` generalization's inline storage is not used by the timed
loop.

Only symbol addresses differ:

| Variants | `total_area` | Table |
|---|---|---|
| open (`case-same`, `union-same`) | 0x402245 | 0x406870 |
| closed (`case-const-same`, `union-const-same`) | 0x401ff7 | 0x406810 |

```asm
  4022e4:	lea    rax,[rbp-0x10]
  4022e8:	mov    rax,QWORD PTR [rax]
  4022eb:	push   rax
  4022ec:	mov    rax,0x8
  4022f3:	push   rax
  4022f4:	lea    rax,[rbp-0x10]
  4022f8:	mov    rax,QWORD PTR [rax]
  4022fb:	add    rax,0x0
  4022ff:	movsxd rax,DWORD PTR [rax]
  402302:	movsxd rax,eax
  402305:	pop    rdi
  402306:	imul   rax,rdi
  40230a:	push   rax
  40230b:	lea    rax,[rip+0x455e]        # 406870 <__ppc_ShapeArea_table>
  402312:	mov    rax,QWORD PTR [rax]
  402315:	pop    rdi
  402316:	add    rax,rdi
  402319:	mov    rax,QWORD PTR [rax]
  40231c:	pop    rdi
  40231d:	mov    r10,rax
  402320:	mov    rax,0x0
  402327:	call   r10
```

### `case-split`, `case-const-split`, `union-split`, `union-const-split`

These four use the identical loop instruction sequence; the split changes only
the table base:

| Variants | `total_area` | Table |
|---|---|---|
| open (`case-split`, `union-split`) | 0x402245 | 0x406970 |
| closed (`case-const-split`, `union-const-split`) | 0x401ff7 | 0x4068b0 |

No separate instruction dump is repeated here.

### `c-switch-same`

The timed loop in `total_area` calls `shape_area`, which contains the compare
chain.

```asm
  401ae9:	pop    rdi
  401aea:	add    rax,rdi
  401aed:	push   rax
  401aee:	lea    rax,[rip+0x68]        # 401b5d <shape_area>
  401af5:	pop    rdi
  401af6:	mov    r10,rax
  401af9:	mov    rax,0x0
  401b00:	call   r10
```

```asm
  401b78:	movsxd rax,DWORD PTR [rax]
  401b7b:	cmp    eax,0x3
  401b7e:	je     401c50 <shape_area+0xf3>
  401b84:	cmp    eax,0x2
  401b87:	je     401c11 <shape_area+0xb4>
  401b8d:	cmp    eax,0x1
  401b90:	je     401bd2 <shape_area+0x75>
  401b92:	cmp    eax,0x0
  401b95:	je     401b9c <shape_area+0x3f>
```

### `c-switch-split`

The timed loop and compare chain are unchanged; only `shape_area`'s address
changed (0x401f06 instead of 0x401b5d).

```asm
  401aee:	mov    rax,0x401f06
  401af5:	pop    rdi
  401af6:	mov    r10,rax
  401af9:	mov    rax,0x0
  401b00:	call   r10
```

```asm
  401f21:	movsxd rax,DWORD PTR [rax]
  401f24:	cmp    eax,0x3
  401f27:	je     401ff9 <shape_area+0xf3>
  401f2d:	cmp    eax,0x2
  401f30:	je     401fba <shape_area+0xb4>
  401f36:	cmp    eax,0x1
  401f39:	je     401f7b <shape_area+0x75>
  401f3b:	cmp    eax,0x0
  401f3e:	je     401f45 <shape_area+0x3f>
```

### `c-vtable-same`

`total_area` (0x401bc4) does the vtable load at `+0x8` and calls through the
loaded pointer; the split does not change that sequence.

```asm
  401c7e:	mov    rax,QWORD PTR [rax]
  401c81:	add    rax,0x0
  401c85:	mov    rax,QWORD PTR [rax]
  401c88:	add    rax,0x8
  401c8c:	mov    rax,QWORD PTR [rax]
  401c8f:	pop    rdi
  401c90:	mov    r10,rax
  401c93:	mov    rax,0x0
  401c9a:	call   r10
```

### `c-vtable-split`

The identical slot sequence appears in `total_area`; only the helper symbol
order differs.

```asm
  401c7e:	mov    rax,QWORD PTR [rax]
  401c81:	add    rax,0x0
  401c85:	mov    rax,QWORD PTR [rax]
  401c88:	add    rax,0x8
  401c8c:	mov    rax,QWORD PTR [rax]
  401c8f:	pop    rdi
  401c90:	mov    r10,rax
  401c93:	mov    rax,0x0
  401c9a:	call   r10
```

## PPC LLVM

These dumps use ppchibicc's LLVM backend at `-O2`, so the timed loops are
inlined into `main`. Open generalizations keep the runtime-table call; closed
`-const` families use a known-handler guard and direct switch. Split helpers
are compiled as separate objects and remain cross-TU calls because the build
does not use LTO.

### `case-same`, `case-split`, `union-same`, `union-split`

The generated table is indexed by the hidden tag and the handler is called
indirectly:

```asm
  401520:	mov    rdi,QWORD PTR [r13+0x0]
  401524:	mov    rax,QWORD PTR [rbp+0x0]
  401528:	movsxd rcx,DWORD PTR [rdi]
  40152b:	call   QWORD PTR [rax+rcx*8]
  40152e:	cdqe
  401530:	add    r15,rax
  401533:	add    r13,0x8
  401537:	dec    r14
  40153a:	jne    401520 <main+0x360>
```

All four variants use this loop; only the table base differs (`0x4041d8` for
`-same`, `0x4042b0` for `-split`). The driver stores pointers (`add r13,0x8`),
including the `union` variants.

### `case-const-same`, `union-const-same`

The closed family enables the known-handler path. The loop compares the active
handler with the compiler catalog, then uses a relative jump table whose
targets are inlined area bodies; `call rsi` is the fallback.

```asm
  4015a5:	mov    rdi,QWORD PTR [r14]
  4015a8:	movsxd rdx,DWORD PTR [rdi]
  4015ab:	mov    rsi,QWORD PTR [rcx+rdx*8]
  4015af:	cmp    rsi,QWORD PTR [r12+rdx*8]
  4015b3:	jne    401590 <main+0x3d0>
  4015b5:	cmp    edx,0x4
  4015b8:	ja     401596 <main+0x3d6>
  4015ba:	mov    eax,edx
  4015bc:	lea    rdx,[rip+0xa55]        # 402018 <_IO_stdin_used+0x18>
  4015c3:	movsxd rax,DWORD PTR [rdx+rax*4]
  4015c7:	add    rax,rdx
  4015ca:	jmp    rax
  4015cc:	xor    eax,eax
  4015ce:	jmp    401596 <main+0x3d6>
  4015d0:	mov    eax,DWORD PTR [rdi+0x4]
  4015d3:	imul   eax,eax
  4015d6:	jmp    401596 <main+0x3d6>
```

### `case-const-split`, `union-const-split`

`main` calls `total_area` once per iteration:

```asm
  401540:	mov    rdi,rbx
  401543:	mov    esi,r14d
  401546:	call   4015d0 <total_area>
  40154b:	add    r12,rax
  40154e:	dec    r15
  401551:	jne    401540 <main+0x380>
```

`total_area` keeps the catalog guard and jump table, but the targets are the
out-of-line specialization handlers:

```asm
  401611:	mov    rdi,QWORD PTR [rbx]
  401614:	movsxd rcx,DWORD PTR [rdi]
  401617:	mov    rdx,QWORD PTR [r12]
  40161b:	mov    rdx,QWORD PTR [rdx+rcx*8]
  40161f:	cmp    rdx,QWORD PTR [r13+rcx*8+0x0]
  401624:	jne    401600 <total_area+0x30>
  401626:	cmp    ecx,0x4
  401629:	ja     401602 <total_area+0x32>
  40162b:	mov    eax,ecx
  40162d:	movsxd rax,DWORD PTR [rbp+rax*4+0x0]
  401632:	add    rax,rbp
  401635:	jmp    rax
  401637:	call   401ad0 <__ppc_ShapeArea_g>
  40163c:	jmp    401602 <total_area+0x32>
  40163e:	call   401a40 <__ppc_ShapeArea_Shape_square>
  401643:	jmp    401602 <total_area+0x32>
```

### `c-switch-same`

LLVM inlines `shape_area` into `main` and emits a relative jump table, unlike
native ppchibicc.

```asm
  401495:	mov    r10d,DWORD PTR [r8]
  401498:	cmp    r10,0x3
  40149c:	ja     4014d8 <main+0x358>
  40149e:	movsxd r10,DWORD PTR [rdx+r10*4]
  4014a2:	add    r10,rdx
  4014a5:	jmp    r10
  4014a8:	mov    r10d,DWORD PTR [r8+0x8]
  4014ac:	imul   r10d,DWORD PTR [r8+0x4]
  4014b1:	jmp    401486 <main+0x306>
  4014c0:	mov    r10d,DWORD PTR [r8+0x4]
  4014c4:	imul   r10d,r10d
  4014c8:	jmp    401486 <main+0x306>
  4014ca:	mov    r10d,DWORD PTR [r8+0x4]
  4014ce:	imul   r10d,r10d
  4014d2:	lea    r10d,[r10+r10*2]
  4014d6:	jmp    401486 <main+0x306>
```

### `c-switch-split`

The timed loop calls the out-of-line `shape_area` at 0x4014c0; that function
still uses the relative jump table.

```asm
  401450:	mov    rdi,r14
  401453:	call   4014c0 <shape_area>
  401458:	cdqe
  40145a:	add    r13,rax
  40145d:	add    r14,0xc
  401461:	dec    r15
  401464:	jne    401450 <main+0x2d0>
```

```asm
  4014c0:	mov    eax,DWORD PTR [rdi]
  4014c2:	cmp    rax,0x3
  4014c6:	ja     401502 <shape_area+0x42>
  4014c8:	lea    rcx,[rip+0xb35]        # 402004 <_IO_stdin_used+0x4>
  4014cf:	movsxd rax,DWORD PTR [rcx+rax*4]
  4014d3:	add    rax,rcx
  4014d6:	jmp    rax
```

### `c-vtable-same`

The vtable slot call remains, inlined into `main`.

```asm
  401470:	mov    rdi,QWORD PTR [r14]
  401473:	mov    rax,QWORD PTR [rdi]
  401476:	call   QWORD PTR [rax+0x8]
  401479:	cdqe
  40147b:	add    r13,rax
  40147e:	add    r14,0x8
  401482:	dec    r15
  401485:	jne    401470 <main+0x2d0>
```

### `c-vtable-split`

The same slot call, with the concrete `area` methods in the split TU.

```asm
  401470:	mov    rdi,QWORD PTR [r14]
  401473:	mov    rax,QWORD PTR [rdi]
  401476:	call   QWORD PTR [rax+0x8]
  401479:	cdqe
  40147b:	add    r13,rax
  40147e:	add    r14,0x8
  401482:	dec    r15
  401485:	jne    401470 <main+0x2d0>
```

## Interpretation

- Four alternatives sit on the threshold. GCC 11.4.0's C
  `switch-same`/`switch-split`, C++ `switch-same`/`switch-split`, and Go's
  `switch` still use compare chains at four tags; rustc/LLVM, Julia's `union`,
  and LLVM's PPC backend switch to tag-indexed tables.
- The `-same`/`-split` boundary changes the *callee*, not the dispatch
  mechanism, wherever the helper is an ordinary external function. C and C++
  `switch-same` inline both the chain and the arithmetic; `switch-split` keeps
  the chain in a real `shape_area`/`shape_area(Shape const&)` function and pays
  a call per element. C `vtable-same`/`vtable-split` are byte-identical in the
  hot loop; C++ `virtual-same`/`virtual-split` are likewise identical because a
  virtual call cannot be devirtualized across the boundary.
- C++ `variant-split` is the interesting middle case: dispatch is still the
  `_S_vtable` indirect call, but each visitor thunk now tail-jumps to an
  out-of-line `Rect::area`, `Circle::area`, `Tri::area`, or `Square::area`
  instead of containing the inlined arithmetic. So the TU split doubles the
  control transfers per element without changing the dispatch table.
- Go and Julia do not have a pair: `switch`/`iface` and `union`/`abstract` are
  fixed representations. Julia's `abstract` at four subtypes exceeds its
  union-splitting limit and falls back to two `jl_apply_generic` calls per
  element, which is why it is much slower than `union`.
- PPC `case`/`union` (open and `-const`) both use the
  `__ppc_ShapeArea_table[tag]` function-pointer-table path natively, so the
  split changes only the table base. Under PPC LLVM, open variants keep the
  runtime table; the `-const` variants add a known-handler guard and direct
  switch, and the split turns the switch targets into cross-TU calls. The
  driver stores pointers in both schemes, so there is no inline-object stride
  in the timed loop.
- Native ppchibicc does not inline the `c-switch-same`/`c-switch-split` or
  `c-vtable-same`/`c-vtable-split` helpers across the boundary; both
  arrangements call `shape_area` or load the vtable slot. PPC LLVM is the
  exception: its `c-switch-same` inlines `shape_area` and emits a relative jump
  table, while `c-switch-split` calls the out-of-line `shape_area`, which
  retains that table.
