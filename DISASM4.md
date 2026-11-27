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
| PPC | ppchibicc `296005e` |
| PPC LLVM | ppchibicc `296005e`, LLVM 23.1.6, `--backend=llvm -O2` |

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
| PPC | `case-same` | `main` 0x40203b calls `total_area` 0x4022fd | `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `case-split` | `main` 0x401e0b calls `total_area` 0x4020cd | `__ppc_ShapeArea_table[tag]` | yes |
| PPC | `union-same` | `main` 0x403917 calls `total_area` 0x403b28 | `__ppc_ShapeArea_table[tag]`, 0x20 object stride | yes |
| PPC | `union-split` | `main` 0x4036e7 calls `total_area` 0x4038f8 | `__ppc_ShapeArea_table[tag]`, 0x20 object stride | yes |
| PPC | `c-switch-same` | `main` 0x4018fb calls `total_area`; loop 0x401b5f | tag compare chain in `shape_area` | no |
| PPC | `c-switch-split` | `main` 0x4018fb calls `total_area`; loop 0x401b5f | tag compare chain in `shape_area` | no |
| PPC | `c-vtable-same` | `main` 0x401906 calls `total_area` 0x401ca4 | vtable slot `+0x8` | yes |
| PPC | `c-vtable-split` | `main` 0x401906 calls `total_area` 0x401ca4 | vtable slot `+0x8` | yes |
| PPC LLVM | `case-same` | `main` 0x4014f0 | `__ppc_ShapeArea_table[tag]` | yes |
| PPC LLVM | `case-split` | `main` 0x4014f0 | `__ppc_ShapeArea_table[tag]` | yes |
| PPC LLVM | `union-same` | `main` 0x401a90 | `__ppc_ShapeArea_table[tag]`, 0x20 object stride | yes |
| PPC LLVM | `union-split` | `main` 0x401a90 | `__ppc_ShapeArea_table[tag]`, 0x20 object stride | yes |
| PPC LLVM | `c-switch-same` | `main` 0x401460, inlined | tag-indexed jump table | yes |
| PPC LLVM | `c-switch-split` | `main` 0x401420 calls `shape_area` | tag-indexed jump table in `shape_area` | yes |
| PPC LLVM | `c-vtable-same` | `main` 0x401430 | vtable slot `+0x8` | yes |
| PPC LLVM | `c-vtable-split` | `main` 0x401430 | vtable slot `+0x8` | yes |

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

Native ppchibicc keeps the timed loop in `main` but does not inline
`shape_area` across the driver/helper boundary in either arrangement. The
`-same` and `-split` dumps differ only in symbol placement and the resulting
relocation forms, not in dispatch. Note also that ppchibicc emits every
ordinary call as `mov r10,<callee>; call r10`; a `call r10` by itself is not
indirect dispatch. For `c-switch-same`/`c-switch-split` the dispatch is the
compare chain inside `shape_area`.

### `case-same`

`main` calls `total_area` (0x4022fd) from the timed loop; `total_area` indexes
the generated function-pointer table by the hidden tag.

```asm
  4023d5:	movsxd rax,DWORD PTR [rax]
  4023d8:	movsxd rax,eax
  4023db:	pop    rdi
  4023dc:	imul   rax,rdi
  4023e0:	push   rax
  4023e1:	lea    rax,[rip+0x44a8]        # 406890 <__ppc_ShapeArea_table>
  4023e8:	mov    rax,QWORD PTR [rax]
  4023eb:	pop    rdi
  4023ec:	add    rax,rdi
  4023ef:	mov    rax,QWORD PTR [rax]
  4023f2:	pop    rdi
  4023f3:	mov    r10,rax
  4023f6:	mov    rax,0x0
  4023fd:	call   r10
```

### `case-split`

The same open generalization survives the split: `total_area` (0x4020cd) does
the same `tag * 8 + table` lookup and call.

```asm
  4021a5:	movsxd rax,DWORD PTR [rax]
  4021a8:	movsxd rax,eax
  4021ab:	pop    rdi
  4021ac:	imul   rax,rdi
  4021b0:	push   rax
  4021b1:	lea    rax,[rip+0x47d8]        # 406990 <__ppc_ShapeArea_table>
  4021b8:	mov    rax,QWORD PTR [rax]
  4021bb:	pop    rdi
  4021bc:	add    rax,rdi
  4021bf:	mov    rax,QWORD PTR [rax]
  4021c2:	pop    rdi
  4021c3:	mov    r10,rax
  4021c6:	mov    rax,0x0
  4021cd:	call   r10
```

### `union-same`

`union` stores 32-byte inline objects and uses a `0x20` stride, but the dispatch
is the same table indexed by the hidden tag.

```asm
  403bfd:	movsxd rax,DWORD PTR [rax]
  403c00:	movsxd rax,eax
  403c03:	pop    rdi
  403c04:	imul   rax,rdi
  403c08:	push   rax
  403c09:	lea    rax,[rip+0x3a40]        # 407650 <__ppc_ShapeArea_table>
  403c10:	mov    rax,QWORD PTR [rax]
  403c13:	pop    rdi
  403c14:	add    rax,rdi
  403c17:	mov    rax,QWORD PTR [rax]
  403c1a:	pop    rdi
  403c1b:	mov    r10,rax
  403c1e:	mov    rax,0x0
  403c25:	call   r10
```

### `union-split`

Identical table path, again with a `0x20` object stride.

```asm
  4039cd:	movsxd rax,DWORD PTR [rax]
  4039d0:	movsxd rax,eax
  4039d3:	pop    rdi
  4039d4:	imul   rax,rdi
  4039d8:	push   rax
  4039d9:	lea    rax,[rip+0x4d70]        # 408750 <__ppc_ShapeArea_table>
  4039e0:	mov    rax,QWORD PTR [rax]
  4039e3:	pop    rdi
  4039e4:	add    rax,rdi
  4039e7:	mov    rax,QWORD PTR [rax]
  4039ea:	pop    rdi
  4039eb:	mov    r10,rax
  4039ee:	mov    rax,0x0
  4039f5:	call   r10
```

### `c-switch-same`

The timed loop in `total_area` calls `shape_area`, which contains the compare
chain.

```asm
  401b5f:	lea    rax,[rbp-0x34]
  401b63:	movsxd rax,DWORD PTR [rax]
  401b66:	push   rax
  401b67:	lea    rax,[rbp-0x14]
  401b6b:	movsxd rax,DWORD PTR [rax]
  401b6e:	pop    rdi
  401b6f:	cmp    eax,edi
  401b71:	setl   al
  401b74:	movzx  rax,al
  401b78:	cmp    eax,0x0
  401b7b:	je     401c1f <total_area+0x113>
...
  401bbe:	lea    rax,[rip+0x68]        # 401c2d <shape_area>
  401bc5:	pop    rdi
  401bc6:	mov    r10,rax
  401bc9:	mov    rax,0x0
  401bd0:	call   r10
```

```asm
  401c48:	movsxd rax,DWORD PTR [rax]
  401c4b:	cmp    eax,0x3
  401c4e:	je     401d20 <shape_area+0xf3>
  401c54:	cmp    eax,0x2
  401c57:	je     401ce1 <shape_area+0xb4>
  401c5d:	cmp    eax,0x1
  401c60:	je     401ca2 <shape_area+0x75>
  401c62:	cmp    eax,0x0
  401c65:	je     401c6c <shape_area+0x3f>
```

### `c-switch-split`

The timed loop and compare chain are unchanged; only `shape_area`'s address
changed (0x402009 instead of 0x401c2d).

```asm
  401bbe:	mov    rax,0x402009
  401bc5:	pop    rdi
  401bc6:	mov    r10,rax
  401bc9:	mov    rax,0x0
  401bd0:	call   r10
```

```asm
  402024:	movsxd rax,DWORD PTR [rax]
  402027:	cmp    eax,0x3
  40202a:	je     4020fc <shape_area+0xf3>
  402030:	cmp    eax,0x2
  402033:	je     4020bd <shape_area+0xb4>
  402039:	cmp    eax,0x1
  40203c:	je     40207e <shape_area+0x75>
  40203e:	cmp    eax,0x0
  402041:	je     402048 <shape_area+0x3f>
```

### `c-vtable-same`

`total_area` (0x401ca4) does the vtable load at `+0x8` and calls through the
loaded pointer; the split does not change that sequence.

```asm
  401d79:	add    rax,rdi
  401d7c:	mov    rax,QWORD PTR [rax]
  401d7f:	add    rax,0x0
  401d83:	mov    rax,QWORD PTR [rax]
  401d86:	add    rax,0x8
  401d8a:	mov    rax,QWORD PTR [rax]
  401d8d:	pop    rdi
  401d8e:	mov    r10,rax
  401d91:	mov    rax,0x0
  401d98:	call   r10
```

### `c-vtable-split`

The identical slot sequence appears in `total_area`; only the helper symbol
order differs.

```asm
  401d79:	add    rax,rdi
  401d7c:	mov    rax,QWORD PTR [rax]
  401d7f:	add    rax,0x0
  401d83:	mov    rax,QWORD PTR [rax]
  401d86:	add    rax,0x8
  401d8a:	mov    rax,QWORD PTR [rax]
  401d8d:	pop    rdi
  401d8e:	mov    r10,rax
  401d91:	mov    rax,0x0
  401d98:	call   r10
```

## PPC LLVM

These dumps use ppchibicc's LLVM 23.1.6 backend at `-O2`, so the timed loops are
inlined into `main`. Split helpers are compiled as separate objects and remain
cross-TU calls because the build does not use LTO.

### `case-same`

The generated table is indexed by the hidden tag and the handler is called
indirectly.

```asm
  4014f0:	mov    rdi,QWORD PTR [r15]
  4014f3:	mov    rax,QWORD PTR [r13+0x0]
  4014f7:	movsxd rcx,DWORD PTR [rdi]
  4014fa:	call   QWORD PTR [rax+rcx*8]
  4014fd:	cdqe
  4014ff:	add    rbp,rax
  401502:	add    r15,0x8
  401506:	dec    r12
  401509:	jne    4014f0 <main+0x330>
```

### `case-split`

The same table lookup and call appear in the timed loop.

```asm
  4014f0:	mov    rdi,QWORD PTR [r15]
  4014f3:	mov    rax,QWORD PTR [r13+0x0]
  4014f7:	movsxd rcx,DWORD PTR [rdi]
  4014fa:	call   QWORD PTR [rax+rcx*8]
  4014fd:	cdqe
  4014ff:	add    rbp,rax
  401502:	add    r15,0x8
  401506:	dec    r12
  401509:	jne    4014f0 <main+0x330>
```

### `union-same`

`union` uses the same table with a `0x20` object stride.

```asm
  401a90:	mov    rax,QWORD PTR [rbp+0x0]
  401a94:	movsxd rcx,DWORD PTR [r15]
  401a97:	mov    rdi,r15
  401a9a:	call   QWORD PTR [rax+rcx*8]
  401a9d:	cdqe
  401a9f:	add    rbx,rax
  401aa2:	add    r15,0x20
  401aa6:	dec    r12
  401aa9:	jne    401a90 <main+0x8d0>
```

### `union-split`

Identical dispatch; only the table base address moves.

```asm
  401a90:	mov    rax,QWORD PTR [rbp+0x0]
  401a94:	movsxd rcx,DWORD PTR [r15]
  401a97:	mov    rdi,r15
  401a9a:	call   QWORD PTR [rax+rcx*8]
  401a9d:	cdqe
  401a9f:	add    rbx,rax
  401aa2:	add    r15,0x20
  401aa6:	dec    r12
  401aa9:	jne    401a90 <main+0x8d0>
```

### `c-switch-same`

LLVM inlines `shape_area` into `main` and emits a relative jump table, unlike
native ppchibicc.

```asm
  401460:	mov    r10d,DWORD PTR [rdi+0x8]
  401464:	imul   r10d,DWORD PTR [rdi+0x4]
  401469:	mov    r9d,r10d
  40146c:	shr    r9d,0x1f
  401470:	add    r9d,r10d
  401473:	sar    r9d,1
  401476:	movsxd r9,r9d
  401479:	add    rsi,r9
  40147c:	add    rdi,0xc
  401480:	dec    r8
  401483:	je     401442 <main+0x2c2>
  401485:	mov    r9d,DWORD PTR [rdi]
  401488:	cmp    r9,0x3
  40148c:	ja     4014c8 <main+0x348>
  40148e:	movsxd r9,DWORD PTR [rcx+r9*4]
  401492:	add    r9,rcx
  401495:	jmp    r9
```

### `c-switch-split`

The timed loop calls the out-of-line `shape_area` at 0x401490; that function
still uses the relative jump table.

```asm
  401420:	mov    rdi,r15
  401423:	call   401490 <shape_area>
  401428:	cdqe
  40142a:	add    r13,rax
  40142d:	add    r15,0xc
  401431:	dec    r12
  401434:	jne    401420 <main+0x2a0>
```

```asm
  401490:	mov    eax,DWORD PTR [rdi]
  401492:	cmp    rax,0x3
  401496:	ja     4014d2 <shape_area+0x42>
  401498:	lea    rcx,[rip+0xb65]        # 402004 <_IO_stdin_used+0x4>
  40149f:	movsxd rax,DWORD PTR [rcx+rax*4]
  4014a3:	add    rax,rcx
  4014a6:	jmp    rax
```

### `c-vtable-same`

The vtable slot call remains, inlined into `main`.

```asm
  401430:	mov    rdi,QWORD PTR [r13+0x0]
  401434:	mov    rax,QWORD PTR [rdi]
  401437:	call   QWORD PTR [rax+0x8]
  40143a:	cdqe
  40143c:	add    rbx,rax
  40143f:	add    r13,0x8
  401443:	dec    r12
  401446:	jne    401430 <main+0x290>
```

### `c-vtable-split`

The same slot call, with the concrete `area` methods in the split TU.

```asm
  401430:	mov    rdi,QWORD PTR [r13+0x0]
  401434:	mov    rax,QWORD PTR [rdi]
  401437:	call   QWORD PTR [rax+0x8]
  40143a:	cdqe
  40143c:	add    rbx,rax
  40143f:	add    r13,0x8
  401443:	dec    r12
  401446:	jne    401430 <main+0x290>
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
- PPC `case-same`/`case-split` and `union-same`/`union-split` are explicit open
  generalizations: both arrangements use the same
  `__ppc_ShapeArea_table[tag]` function-pointer-table path, so the split has no
  dispatch consequence. The `union-same`/`union-split` form adds a 0x20-byte
  object stride.
- Native ppchibicc does not inline the `c-switch-same`/`c-switch-split` or
  `c-vtable-same`/`c-vtable-split` helpers across the boundary; both
  arrangements call `shape_area` or load the vtable slot. PPC LLVM is the
  exception: its `c-switch-same` inlines `shape_area` and emits a relative jump
  table, while `c-switch-split` calls the out-of-line `shape_area`, which
  retains that table.
