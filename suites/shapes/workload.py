"""Named shape kinds and a reference calculation independent of the templates."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Kind:
    tag: str
    typ: str
    member: str
    fields: tuple[str, ...]
    area: str
    values: tuple[int, ...]
    calc: Callable[[dict[str, int]], int]


SHAPES = (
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


def kinds(count: int) -> tuple[Kind, ...]:
    if not 1 <= count <= len(SHAPES):
        raise ValueError(f"unsupported shape count: {count}")
    return SHAPES[:count]


def inputs_and_answers(count: int) -> tuple[str, str, int]:
    selected = kinds(count)
    rect, circle, tri = SHAPES[:3]
    rows = [(rect, rect.values), (circle, circle.values), (rect, (5, 6)), (tri, tri.values)]
    rows = [(kind, values) for kind, values in rows if kind in selected]
    rows.extend((kind, kind.values) for kind in selected[3:])
    stdin, expected, total = [], [], 0
    for kind, values in rows:
        stdin.append(" ".join((kind.tag, *map(str, values))))
        area = kind.calc(dict(zip(kind.fields, values)))
        total += area
        expected.append(f"{kind.tag} {area}")
    expected.append(f"total {total}")
    return "\n".join(stdin) + "\n", "\n".join(expected) + "\n", total


def case_data(point):
    """Return stdin, expected output, template context, and reference checksum."""
    count = point["alternatives"]
    stdin, expected, checksum = inputs_and_answers(count)
    return stdin, expected, {"kinds": kinds(count)}, checksum
