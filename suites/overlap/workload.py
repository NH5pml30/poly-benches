"""Ordered shape tuples and an integer reference for anchored overlap counts."""

from dataclasses import dataclass
from itertools import islice, product
from random import Random


Shape = tuple[str, tuple[int, ...]]
MAX_COMBINATIONS = 64


@dataclass(frozen=True)
class Kind:
    tag: str
    typ: str
    fields: tuple[str, ...]


KINDS = (
    Kind("disk", "Disk", ("x", "y", "r")),
    Kind("rect", "Rect", ("x0", "y0", "x1", "y1")),
    Kind("point", "Point", ("x", "y")),
    Kind("hsegment", "HSegment", ("x0", "x1", "y")),
    Kind("vsegment", "VSegment", ("x", "y0", "y1")),
)


def _bounds(shape: Shape) -> tuple[int, int, int, int]:
    tag, fields = shape
    if tag == "point":
        x, y = fields
        return x, y, x, y
    if tag == "hsegment":
        x0, x1, y = fields
        return x0, y, x1, y
    if tag == "vsegment":
        x, y0, y1 = fields
        return x, y0, x, y1
    x0, y0, x1, y1 = fields
    return x0, y0, x1, y1


def intersects(a: Shape, b: Shape) -> bool:
    if a[0] != "disk" and b[0] == "disk":
        a, b = b, a
    if a[0] == "disk":
        x, y, radius = a[1]
        if b[0] == "disk":
            bx, by, br = b[1]
            return (x - bx)**2 + (y - by)**2 <= (radius + br)**2
        x0, y0, x1, y1 = _bounds(b)
        dx, dy = max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)
        return dx**2 + dy**2 <= radius**2
    ax0, ay0, ax1, ay1 = _bounds(a)
    bx0, by0, bx1, by1 = _bounds(b)
    return max(ax0, bx0) <= min(ax1, bx1) and max(ay0, by0) <= min(ay1, by1)


def _shape(kind: Kind, x: int, y: int, rng: Random) -> Shape:
    if kind.tag == "disk":
        return kind.tag, (x, y, rng.randint(1, 10))
    if kind.tag == "rect":
        half_w, half_h = rng.randint(1, 10), rng.randint(1, 10)
        return kind.tag, (x - half_w, y - half_h, x + half_w, y + half_h)
    if kind.tag == "hsegment":
        half_w = rng.randint(1, 10)
        return kind.tag, (x - half_w, x + half_w, y)
    if kind.tag == "vsegment":
        half_h = rng.randint(1, 10)
        return kind.tag, (x, y - half_h, y + half_h)
    return kind.tag, (x, y)


def _signatures(kinds: tuple[Kind, ...], arity: int) -> tuple[tuple[Kind, ...], ...]:
    n = len(kinds)
    if n**arity <= MAX_COMBINATIONS:
        return tuple(product(kinds, repeat=arity))

    # Sample representatives with first tag zero, then rotate all tags together.
    # Each complete group uses every tag once at every argument position.
    strides = tuple(n**i for i in reversed(range(arity)))
    groups = Random(1).sample(range(n ** (arity - 1)), (MAX_COMBINATIONS + n - 1) // n)
    return tuple(islice((
        tuple(kinds[(group // stride + shift) % n] for stride in strides)
        for group in groups
        for shift in range(n)
    ), MAX_COMBINATIONS))


def case_data(point):
    kinds = KINDS[:point["alternatives"]]
    batch_size = point["batch_size"]
    arity = point["arity"]
    signatures = _signatures(kinds, arity)
    dispatch_tree = {}
    for signature in signatures:
        branch = dispatch_tree
        for kind in signature:
            next_branch = branch.get(kind)
            if next_branch is None:
                next_branch = branch[kind] = {}
            branch = next_branch
    jobs = [signatures[i % len(signatures)] for i in range(batch_size)]
    rng = Random(0)
    rng.shuffle(jobs)

    stdin, expected = [], []
    total = 0
    for signature in jobs:
        x, y = rng.randint(-32, 32), rng.randint(-32, 32)
        anchor = _shape(signature[0], x, y, rng)
        others = [
            _shape(kind, x + rng.randint(-16, 16), y + rng.randint(-16, 16), rng)
            for kind in signature[1:]
        ]
        stdin.extend(" ".join((tag, *map(str, fields))) for tag, fields in (anchor, *others))
        score = sum(intersects(anchor, other) for other in others)
        expected.append(str(score))
        total += score
    expected.append(f"total {total}")
    return "\n".join(stdin) + "\n", "\n".join(expected) + "\n", {
        "kinds": kinds,
        "batch_size": batch_size,
        "signatures": signatures,
        "dispatch_tree": dispatch_tree,
        "exhaustive": len(signatures) == len(kinds)**arity,
    }, total
