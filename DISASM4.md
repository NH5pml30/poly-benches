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

`Square` area is `s * s`; expected total is 85.

```sh
./bench.py run shapes4
./bench.py disasm shapes4
./bench.py disasm shapes4 --lang ppc_llvm
```

> These dumps predate the `-same`/`-split` translation-unit split. Bare scheme
> names below mean the `-same` arrangement for C, C++, Rust, Go, and Julia and
> for PPC `c-switch`/`c-vtable`; they mean `-split` for PPC `case`/`union`.
> See [BENCHMARKS.md](BENCHMARKS.md#translation-unit-variants).

Dumps are written to `build/disasm/shapes4/`. Toolchains are the same as for
`shapes`:

| Language | Compiler / runtime |
|---|---|
| C | GCC 15.2, `-O3 -DNDEBUG` |
| C++ | Clang 21.1.8, `-O3 -DNDEBUG` |
| Go | Go 1.27.4 |
| Rust | rustc 1.100.0, release |
| Julia | Julia 1.13.4, JIT |
| PPC | ppchibicc `296005e` |
| PPC LLVM | ppchibicc `296005e`, LLVM 21.1.8, `--backend=llvm -O2` |

## Summary

| Language | Variant | Dispatch | Jump table? |
|---|---|---|---|
| C | `switch` | tag compare chain | no |
| C | `vtable` | vtable slot `+8` | no |
| C++ | `switch` | tag-indexed jump table | **yes** |
| C++ | `variant` | `std::variant` index jump table | **yes** |
| C++ | `virtual` | vtable slot `+0x18` | no |
| Go | `switch` | tag compare chain | no |
| Go | `iface` | itab slot `+0x18` | no |
| Rust | `enum` | discriminant jump table | **yes** |
| Rust | `dyn` | vtable slot `+0x20` | no |
| Julia | `union` | union-tag jump table | **yes** |
| Julia | `abstract` | `jl_apply_generic` per element | no |
| PPC | `c-switch` | tag compare chain | no |
| PPC | `c-vtable` | vtable slot `+8` | no |
| PPC | `case` | `__ppc_ShapeArea_table[tag]` | function table |
| PPC | `union` | `__ppc_ShapeArea_table[tag]` | function table |
| PPC LLVM | `c-switch` | tag-indexed jump table | **yes** |
| PPC LLVM | `c-vtable` | vtable slot `+8` | no |
| PPC LLVM | `case` | `__ppc_ShapeArea_table[tag]` | function table |
| PPC LLVM | `union` | `__ppc_ShapeArea_table[tag]` | function table |

The jump-table threshold is visible across languages: C and Go still use
compare chains at four alternatives, while Clang, rustc, Julia, and LLVM's
PPC backend switched to tag-indexed tables. Julia's abstract representation
crosses its union-splitting limit at four subtypes and falls back to generic
dispatch.

## C

### `switch`

GCC keeps a compare chain. The four tags are tested directly; there is no
indirect jump.

```asm
1390: mov    edx,DWORD PTR [rax]      ; s->kind
1392: cmp    edx,0x2
1395: je     1410                     ; TRI
1397: jbe    1370                     ; RECT or CIRCLE
1399: cmp    edx,0x3
139c: jne    1387                     ; invalid
139e: mov    edx,DWORD PTR [rax+4]    ; SQUARE: s
13a1: add    rax,0xc
13a5: imul   edx,edx                  ; s*s
...
1370: test   edx,edx
1372: je     1430                     ; RECT
1378: mov    edx,DWORD PTR [rax+4]    ; CIRCLE: r
137b: imul   edx,edx
137e: lea    edx,[rdx+rdx*2]          ; *3
...
1410: mov    r8d,DWORD PTR [rax+4]    ; TRI: a
1414: imul   r8d,DWORD PTR [rax+8]    ;      *b
...
1430: mov    edx,DWORD PTR [rax+4]    ; RECT: w
1433: imul   edx,DWORD PTR [rax+8]    ;       *h
```

`total_area` is inlined into `main`; `Shape` remains 12 bytes and the loop
advances by `0xc`.

### `vtable`

Unchanged from the three-shape version: `area` is vtable slot 1.

```asm
13c0: mov    rdi,QWORD PTR [r15]      ; shapes[i]
13c3: add    r15,0x8
13c7: mov    rax,QWORD PTR [rdi]      ; shape->vt
13ca: call   QWORD PTR [rax+0x8]      ; vt->area
13cd: cdqe
13cf: add    rbx,rax
13d2: cmp    r15,r12
13d5: jne    13c0
```

## C++

### `switch`

With four cases, Clang emits a relative jump table. `total_area` is inlined in
`main`.

```asm
1851: lea    rsi,[rip+0x7cc]        ; table base = 0x2024
186f: xor    edi,edi                 ; per-pass sum
1871: mov    r8,QWORD PTR [rsp+0x18] ; first Shape
18a5: mov    r9d,DWORD PTR [r8]      ; kind
18a8: cmp    r9,0x3
18ac: ja     18e8                    ; default
18ae: movsxd r9,DWORD PTR [rsi+r9*4]
18b2: add    r9,rsi
18b5: jmp    r9
18b8: mov    r9d,DWORD PTR [r8+0x8]  ; RECT: h
18bc: imul   r9d,DWORD PTR [r8+0x4]  ;       *w
18c1: jmp    1896
18d0: mov    r9d,DWORD PTR [r8+0x4]  ; SQUARE: s
18d4: imul   r9d,r9d                  ; s*s
18d8: jmp    1896
18da: mov    r9d,DWORD PTR [r8+0x4]  ; CIRCLE: r
18de: imul   r9d,r9d
18e2: lea    r9d,[r9+r9*2]            ; *3
18e6: jmp    1896
1880: mov    r10d,DWORD PTR [r8+0x8] ; TRI: b
1884: imul   r10d,DWORD PTR [r8+0x4] ;      *a
1889: ...                             ; /2
```

The table at `0x2024`:

```text
2024: 94f8ffff  b6f8ffff  5cf8ffff  acf8ffff
```

| Index | Target | Alternative |
|---|---|---|
| 0 | `18b8` | `Rect` |
| 1 | `18da` | `Circle` |
| 2 | `1880` | `Tri` |
| 3 | `18d0` | `Square` |

### `variant`

`std::visit` lowers to the same kind of table, indexed by the variant index at
`+8`.

```asm
1a34: lea    rsi,[rip+0x5e9]        ; table base = 0x2024
1a84: movzx  r10d,BYTE PTR [r8+0x8] ; variant index
1a89: mov    r9d,DWORD PTR [r8]     ; payload
1a8c: movsxd r10,DWORD PTR [rsi+r10*4]
1a90: add    r10,rsi
1a93: jmp    r10
1a96: imul   r9d,DWORD PTR [r8+0x4] ; Rect: w*h
1aa0: imul   r9d,r9d                ; Square: s*s
1ab0: imul   r9d,r9d
1ab4: lea    r9d,[r9+r9*2]          ; Circle: 3*r*r
1a60: imul   r9d,DWORD PTR [r8+0x4] ; Tri: a*b
1a65: ...                           ; /2
```

Table at `0x2024`:

```text
2024: 72faffff  8cfaffff  3cfaffff  7cfaffff
```

| Index | Target | Alternative |
|---|---|---|
| 0 | `1a96` | `Rect` |
| 1 | `1ab0` | `Circle` |
| 2 | `1a60` | `Tri` |
| 3 | `1aa0` | `Square` |

### `virtual`

Virtual dispatch remains a vtable load and slot call; the fourth derived class
does not change the call sequence.

```asm
2c40: mov    rdi,QWORD PTR [rbx]    ; unique_ptr -> Shape*
2c43: mov    rax,QWORD PTR [rdi]    ; vptr
2c46: call   QWORD PTR [rax+0x18]   ; virtual area()
2c49: cdqe
2c4b: add    rbp,rax
2c4e: add    rbx,0x8
2c52: cmp    rbx,r15
2c55: jne    2c40
```

## Go

### `switch`

Go still uses a compare chain for four kinds. `Shape` grows to 56 bytes; the
value receiver copies the whole struct into the main frame. The timed loop is
in `main.main`; `totalArea` and `Shape.Area` are inlined, with no callback.

```asm
main.go:110 0x49edb3  CALL   time.Now
main.go:112 0x49ede0  TESTQ  DX, DX        ; remaining iterations
main.go:112 0x49ede3  JLE    0x49eeb8
main.go:61  0x49ee00  TESTQ  R8, R8        ; remaining shapes
main.go:61  0x49ee03  JLE    0x49edd1
main.go:61  0x49ee05  LEAQ   0x78(SP), R13
main.go:61  0x49ee0a  MOVUPS 0(DI), X14      ; copy Shape (56 bytes)
...
main.go:46  0x49ee31  MOVZX  0x78(SP), R13  ; kind
main.go:46  0x49ee37  CMPL   R13, $0x1
main.go:49  0x49ee3b  JA     0x49ee6d       ; SQUARE or invalid
main.go:47  0x49ee40  TESTL  R13, R13
main.go:48  0x49ee55  IMULQ  R15, R13       ; RECT: w*h
...
main.go:51  0x49ee6d  CMPL   R13, $0x2
main.go:52  0x49ee83  IMULQ  R15, R13       ; TRI: a*b
...
main.go:53  0x49ee99  CMPL   R13, $0x3
main.go:54  0x49eea7  IMULQ  R13, R13       ; SQUARE: s*s
...
main.go:62  0x49edf8  ADDQ   R13, R11       ; accumulate
main.go:115 0x49eec0  CALL   time.Since
```

No indirect jump appears in the function.

### `iface`

The timed loop is in `main.main`; `totalArea` is inlined. The interface
representation is unchanged: `(itab, data)` pair, `Area` at `itab+0x18`.

```asm
main.go:90  0x49efa9  CALL   time.Now
main.go:92  0x49efeb  TESTQ  DX, DX        ; remaining iterations
main.go:92  0x49eff3  JLE    0x49f08f
main.go:41  0x49f00c  MOVQ   R8, 0xb0(SP)
main.go:41  0x49f021  MOVQ   0x8(DI), AX     ; data
main.go:41  0x49f025  MOVQ   0(DI), CX       ; itab
main.go:42  0x49f028  MOVQ   0x18(CX), CX    ; Area
main.go:42  0x49f02c  CALL   CX
main.go:41  0x49f036  ADDQ   $0x10, DI
...
main.go:93  0x49efdf  ADDQ   R12, SI        ; accumulate
main.go:95  0x49f08f  CALL   time.Since
```

## Rust

### `enum`

With four variants, rustc/LLVM emits a jump table for the discriminant.

```asm
173bf: lea    rdx,[rip+...]        ; table base = 0x57c0
173e0: mov    r8,rax                ; current Shape
173e3: mov    r9,r15                ; count
173e6: xor    edi,edi               ; per-pass sum
173e8: jmp    17410
17410: mov    r11,QWORD PTR [r8-0x10]  ; discriminant
17414: mov    r10,QWORD PTR [r8-0x8]
17418: movsxd r11,DWORD PTR [rdx+r11*4]
1741c: add    r11,rdx
1741f: jmp    r11
17422: imul   r10,QWORD PTR [r8]    ; Rect: w*h
17430: imul   r10,r10                ; Square: s*s
17440: imul   r10,r10
17444: lea    r10,[r10+r10*2]        ; Circle: 3*r*r
173f0: imul   r10,QWORD PTR [r8]    ; Tri: a*b
173f4: ...                          ; /2
17404: add    rdi,r10                ; accumulate
17407: add    r8,0x18                ; next Shape
1740b: dec    r9
1740e: je     173d0
```

Table at `0x57c0`:

| Index | Target | Alternative |
|---|---|---|
| 0 | `17422` | `Rect` |
| 1 | `17440` | `Circle` |
| 2 | `173f0` | `Tri` |
| 3 | `17430` | `Square` |

`Shape` is 24 bytes (8-byte discriminant + 16-byte payload).

### `dyn`

Dynamic dispatch is unchanged: fat pointer, vtable slot `+0x20`.

```asm
178f0: mov    rdi,QWORD PTR [r13-0x8]  ; Box data
178f4: mov    rax,QWORD PTR [r13]      ; Box vtable
178f8: call   QWORD PTR [rax+0x20]     ; Shape::area
178fb: add    r12,rax
178fe: add    r13,0x10
17902: dec    rbp
17905: jne    178f0
```

## Julia

### `union`

The four-type `Union` now dispatches through a JIT-emitted jump table indexed by
the union tag byte.

```asm
db56: movzx  r11d,byte ptr [rcx + rsi]  ; union tag
db5b: mov    r10,qword ptr [rdi - 8]    ; payload word 0
db5f: mov    r9, qword ptr [rdi]        ; payload word 1
db62: jmp    qword ptr [r8 + 8*r11]     ; tag-indexed jump table
db66: imul   r10,r10
db6a: lea    r9,[r10 + 2*r10]           ; circle: 3*r*r
db70: imul   r9,r10
db74: ...                               ; triangle: a*b/2
db90: imul   r9,r10                     ; rectangle: w*h
```

The table address (`r8`) is JIT memory, not a static `.rodata` address, so it
changes per process. The mechanism is still a tag-indexed indirect jump.

### `abstract`

With four concrete subtypes, Julia's union-splitting limit is exceeded. The
`mapreduce_impl` loop now calls `jl_apply_generic` for each operation:

```asm
L416:
e0a0: mov    rax,[rbp - 136]
e0a7: mov    rax,[rax]
e0aa: mov    rax,[rax + 8*r15]   ; boxed Shape
e0ae: test   rax,rax
e0b1: je     L659                  ; undefined reference
e0b7: movabs rdi, <area function>
e0c1: mov    rsi,rbx
e0c4: mov    edx,1
e0d1: mov    [rbp - 64],rax
e0d5: call   r12                  ; ijl_apply_generic(area, shape)
...
e0ec: mov    [rbp - 56],rax
e0f0: call   r12                  ; ijl_apply_generic(+, acc, area)
e0f6: inc    r15
e0f9: cmp    r13,r15
e0fc: jne    L416
```

There is no inlined type-id compare chain here; two generic dispatches occur per
element, which is why the abstract variant is much slower than `union`.

## PPC

### `c-switch`

ppchibicc emits a compare chain in `shape_area` and a real call from
`total_area`.

```asm
401c48: movsxd rax,DWORD PTR [rax]    ; kind
401c4b: cmp    eax,0x3
401c4e: je     401d20                 ; SQUARE
401c54: cmp    eax,0x2
401c57: je     401ce1                 ; TRI
401c5d: cmp    eax,0x1
401c60: je     401ca2                 ; CIRCLE
401c62: cmp    eax,0x0
401c65: je     401c6c                 ; RECT
```

### `c-vtable`

Unchanged slot call:

```asm
401d7c: mov    rax,QWORD PTR [rax]    ; shape
401d7f: add    rax,0x0
401d83: mov    rax,QWORD PTR [rax]    ; vt
401d86: add    rax,0x8
401d8a: mov    rax,QWORD PTR [rax]    ; vt->area
...
401d98: call   r10
```

### `case` and `union`

Both generalizations still index the generated function-pointer table by the
hidden tag. `case` stores pointers; `union` stores 32-byte inline objects and
uses a `0x20` stride.

```asm
; case: tag * 8 + table base
4021a5: movsxd rax,DWORD PTR [rax]   ; hidden tag
4021ac: imul   rax,0x8
4021b1: lea    rax,[rip+0x47b8]      ; &__ppc_ShapeArea_table
4021b8: mov    rax,QWORD PTR [rax]
4021bc: add    rax,rdi
4021bf: mov    rax,QWORD PTR [rax]   ; handler
4021cd: call   r10

; union: same table, 0x20 object stride, tag at object+0
4039cd: movsxd rax,DWORD PTR [rax]   ; hidden tag
4039d4: imul   rax,0x8
4039d9: lea    rax,[rip+0x4d50]      ; &__ppc_ShapeArea_table
4039e0: mov    rax,QWORD PTR [rax]
4039e4: add    rax,rdi
4039e7: mov    rax,QWORD PTR [rax]   ; handler
4039f5: call   r10
```

The table now has four entries; the dispatch mechanism is unchanged from the
three-shape benchmark.

## PPC LLVM

These dumps use ppchibicc's LLVM backend at `-O2` with
`POLYBENCH_NO_VOLATILE`; the timed loops are inlined into `main`.

### `c-switch`

At four alternatives LLVM emits a relative jump table, unlike native PPC:

```asm
401485: mov    r10d,DWORD PTR [r8]        ; kind
401488: cmp    r10,0x3
40148c: ja     ...                        ; default
40148e: movsxd r10,DWORD PTR [rdx+r10*4]
401492: add    r10,rdx
401495: jmp    r10
```

### `c-vtable`

The vtable slot call remains, with the loop inlined into `main`:

```asm
401460: mov    rdi,QWORD PTR [r14]   ; Shape*
401463: mov    rax,QWORD PTR [rdi]   ; ->vt
401466: call   QWORD PTR [rax+0x8]   ; vt->area
```

### `case` and `union`

Both still index the generated function table by the hidden tag; `union`
uses a 0x20 object stride.

```asm
; case
401500: mov    rdi,QWORD PTR [r13]
401504: mov    rax,QWORD PTR [rbp]
401508: movsxd rcx,DWORD PTR [rdi]
40150b: call   QWORD PTR [rax+rcx*8]

; union
401ab0: mov    rax,QWORD PTR [rbp]
401ab4: movsxd rcx,DWORD PTR [r14]
401ab7: mov    rdi,r14
401aba: call   QWORD PTR [rax+rcx*8]
401ac2: add    r14,0x20
```

LLVM's four-case C `switch` crosses the jump-table threshold here; native
ppchibicc does not. The table-driven PPC variants are otherwise unchanged.

## Takeaways

- Four alternatives is enough for Clang, rustc, Julia, and LLVM's PPC backend
  to use tag-indexed jump tables, but not for GCC's C switch, Go's switch, or
  native ppchibicc.
- C++ `switch` and `std::variant` end up with structurally identical dispatch:
  index load, 4-byte relative table lookup, `jmp`.
- Julia `Union` uses a jump table, but only because the union remains small.
  `abstract` at four subtypes falls back to two `jl_apply_generic` calls per
  element.
- Virtual/interface/dynamic dispatch is unaffected by the fourth shape.
- PPC `case`/`union` are explicit function-pointer tables in both the
  three-shape and four-shape benchmarks.
- PPC LLVM is the exception within PPC: at four cases its C `switch` uses a
  relative jump table, while native ppchibicc emits a compare chain.
