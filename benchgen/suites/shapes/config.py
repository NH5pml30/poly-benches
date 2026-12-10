from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Kind:
    tag: str
    typ: str
    member: str
    fields: tuple[str, ...]
    area: str
    values: tuple[int, ...]
    calc: Callable[[dict[str, int]], int]


SHAPES: tuple[Kind, ...] = (
    Kind("rect", "Rect", "rect", ("w", "h"), "{w}*{h}", (3, 4),
         lambda v: v["w"] * v["h"]),
    Kind("circle", "Circle", "circle", ("r",), "3*{r}*{r}", (2,),
         lambda v: 3 * v["r"] * v["r"]),
    Kind("tri", "Tri", "trian", ("a", "b"), "{a}*{b}/2", (3, 4),
         lambda v: v["a"] * v["b"] // 2),
    Kind("square", "Square", "square", ("s",), "{s}*{s}", (5,),
         lambda v: v["s"] * v["s"]),
    Kind("pentagon", "Pentagon", "pentagon", ("a", "b"), "{a}*{b}", (2, 3),
         lambda v: v["a"] * v["b"]),
    Kind("hexagon", "Hexagon", "hexagon", ("a", "b"), "{a}*{b}+{a}", (2, 3),
         lambda v: v["a"] * v["b"] + v["a"]),
    Kind("ellipse", "Ellipse", "ellipse", ("a", "b"), "3*{a}*{b}", (2, 3),
         lambda v: 3 * v["a"] * v["b"]),
    Kind("trapezoid", "Trapezoid", "trapezoid", ("a", "b"), "({a}+{b})*2",
         (2, 3), lambda v: (v["a"] + v["b"]) * 2),
    Kind("rhombus", "Rhombus", "rhombus", ("a", "b"), "{a}*{b}/2", (3, 4),
         lambda v: v["a"] * v["b"] // 2),
    Kind("kite", "Kite", "kite", ("a", "b"), "{a}*{b}+{b}", (2, 3),
         lambda v: v["a"] * v["b"] + v["b"]),
)

COUNTS = tuple(range(2, 11))

SCHEMES = {
    "c": [
        ("switch", ("same", "split")),
        ("vtable", ("same", "split")),
    ],
    "cpp": [
        ("switch", ("same", "split")),
        ("variant", ("same", "split")),
        ("virtual", ("same", "split")),
    ],
    "ppc": [
        ("case", ("same", "split")),
        ("case-const", ("same", "split")),
        ("union", ("same", "split")),
        ("union-const", ("same", "split")),
        ("c-switch", ("same", "split")),
        ("c-vtable", ("same", "split")),
    ],
    "go": [
        ("switch", ("", "noinline")),
        ("iface", ("", "noinline")),
    ],
    "rust": [
        ("enum", ("", "noinline")),
        ("dyn", ("", "noinline")),
    ],
    "julia": [
        ("union", ("", "noinline")),
        ("abstract", ("", "noinline")),
    ],
}

SRC = {
    "c": "benchmarks/c/src",
    "cpp": "benchmarks/cpp/src",
    "ppc": "benchmarks/ppc/src",
    "go": "benchmarks/go/src",
    "rust": "benchmarks/rust/src/bin",
    "julia": "benchmarks/julia/src",
}


def bench_name(count: int) -> str:
    return f"shapes{count}"


def kinds(count: int) -> tuple[Kind, ...]:
    return SHAPES[:count]


def instances(count: int) -> list[tuple[str, tuple[int, ...]]]:
    allowed = {kind.tag for kind in kinds(count)}
    rows = [
        ("rect", (3, 4)),
        ("circle", (2,)),
        ("rect", (5, 6)),
        ("tri", (3, 4)),
    ]
    rows = [row for row in rows if row[0] in allowed]
    for kind in SHAPES[3:count]:
        rows.append((kind.tag, kind.values))
    return rows


def input_text(count: int) -> str:
    lines = [
        " ".join((tag, *map(str, values)))
        for tag, values in instances(count)
    ]
    return "\n".join(lines) + "\n"


def expected_text(count: int) -> str:
    by_tag = {kind.tag: kind for kind in SHAPES}
    total = 0
    lines = []
    for tag, values in instances(count):
        kind = by_tag[tag]
        area = kind.calc(dict(zip(kind.fields, values)))
        total += area
        lines.append(f"{tag} {area}")
    lines.append(f"total {total}")
    return "\n".join(lines) + "\n"
