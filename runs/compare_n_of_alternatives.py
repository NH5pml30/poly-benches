#!/usr/bin/env python3
"""Plot ns/iter against the number of alternatives across implementations.

One image is written per language, containing all of that language's variants.
C, C++, and PPC/LLVM show the ``same`` and ``split`` arrangements; Go, Rust,
and Julia show ``inline`` and ``noinline``.

Two combined images are written. One overlays the split/noinline variants:
C ``switch``, C++ ``variant``/``virtual``, the ``open`` PPC/LLVM ``case`` and
``union`` variants, and the noinline variants of Go, Rust, and Julia. The
other overlays the same/inline variants of the same schemes.

Pass ``--results PATH`` to render an existing results JSON without running or
rebuilding the benchmarks.

Per-language graphs color each scheme (separately for PPC/LLVM ``open`` and
``const``), draw inlinable lines (``same`` or ``inline``) dashed and opaque
lines (``split`` or ``noinline``) solid, and give each case a distinct marker
shape. Markers are
shown only when a graph has more than three series. Any graph whose maximum
ns/iter exceeds 100 uses a logarithmic y-axis, labeled as such with plain tick
values including intermediate values.

C and C++ are built with Clang (``CC=clang``, ``CXX=clang++``); their labels
show the compiler. PPC uses ``ppchibicc-llvm`` and excludes the plain-C
``c-switch`` and ``c-vtable`` ports. One benchmark run builds all
configurations in the reusable Clang comparison directory before measuring.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

if __package__:
    from ._catalog import BENCH, ROOT, Implementation, load_results, load_shapes
else:
    from _catalog import BENCH, ROOT, Implementation, load_results, load_shapes

DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem

LANG_TITLES = {
    "c": "C",
    "cpp": "C++",
    "ppc": "PPC/LLVM",
    "rust": "Rust",
    "go": "Go",
    "julia": "Julia",
}

# One color per language; markers distinguish the individual cases.
LANG_COLORS = {
    "c": "#1f77b4",
    "cpp": "#ff7f0e",
    "ppc": "#2ca02c",
    "rust": "#d62728",
    "go": "#9467bd",
    "julia": "#8c564b",
}
CASE_COLORS = plt.get_cmap("tab10").colors
LOG_SUBS = (1.0, 2.0, 5.0)
MARKERS = (
    "o", "s", "^", "D", "v", "P", "X", "*", "<", ">", "p", "h", "H",
    "8", "d", "1", "2", "3", "4", "+", "x", "|", "_", ".",
)


def find_compiler(name: str) -> str:
    compiler = shutil.which(name)
    if compiler is None:
        raise SystemExit(f"{name} not found; install Clang")
    return compiler


CLANG_TOOLS = {"c": ("CC", "clang"), "cpp": ("CXX", "clang++")}
PLOT_TOOLCHAINS = {"ppc": "ppchibicc-llvm"}

# Combined images restrict these languages to a curated set of schemes.
COMBINED_SCHEMES = {
    "c": {"switch"},
    "cpp": {"variant", "virtual"},
    "ppc": {"case", "union"},
}


class Case(NamedTuple):
    lang: str
    variant: str
    scheme: str
    arrangement: str
    constness: str | None

    @property
    def scheme_label(self) -> str:
        return f"{self.scheme}-{self.constness}" if self.constness else self.scheme

    @property
    def label(self) -> str:
        label = f"{LANG_TITLES[self.lang]} {self.scheme_label}-{self.arrangement}"
        return f"{label} (Clang)" if self.lang in CLANG_TOOLS else label


def build_cases(implementations: list[Implementation]) -> list[Case]:
    return [
        Case(impl.lang, impl.variant, impl.scheme, impl.arrangement, impl.constness)
        for lang in LANG_TITLES
        for impl in implementations
        if impl.lang == lang and impl.toolchain == PLOT_TOOLCHAINS.get(lang)
        and not (lang == "ppc" and impl.scheme in {"c-switch", "c-vtable"})
    ]


def combined_cases(cases: list[Case], arrangements: set[str]) -> list[Case]:
    selected = []
    for case in cases:
        schemes = COMBINED_SCHEMES.get(case.lang)
        if (
            case.arrangement in arrangements
            and (schemes is None or case.scheme in schemes)
            and (case.lang != "ppc" or case.constness == "open")
        ):
            selected.append(case)
    return selected


def run_benchmarks(
    benches: Iterable[str], cases: list[Case], target_ms: int, repeats: int
) -> list[dict]:
    langs = sorted({case.lang for case in cases})
    variants = sorted({case.variant for case in cases})
    toolchains = [PLOT_TOOLCHAINS[lang] for lang in langs if lang in PLOT_TOOLCHAINS]
    env = dict(os.environ)
    for lang, (variable, tool) in CLANG_TOOLS.items():
        if lang in langs:
            env[variable] = find_compiler(tool)

    with tempfile.TemporaryDirectory() as tmp:
        results_path = Path(tmp) / "results.json"
        subprocess.run(
            [
                str(BENCH),
                "run",
                "--build-root",
                str(ROOT / "build" / "comparisons" / "clang"),
                *benches,
                "--lang",
                *langs,
                *(("--toolchain", *toolchains) if toolchains else ()),
                "--variant",
                *variants,
                "--target-ms",
                str(target_ms),
                "--repeats",
                str(repeats),
                "--json",
                str(results_path),
            ],
            cwd=ROOT,
            env=env,
            check=True,
        )
        return load_results(results_path)


def plain_tick(value: float, _position: int) -> str:
    return f"{value:.0f}" if value >= 1 else f"{value:g}"


def plot_cases(
    title: str,
    cases: list[Case],
    values: dict[tuple[str, str, str], float],
    alternatives: dict[str, int],
    path: Path,
    color_by_scheme: bool = False,
    solid_lines: bool = False,
) -> Path:
    xs = list(alternatives.values())
    series = []
    skipped = []
    for case in cases:
        points = sorted(
            (
                (count, values[(case.lang, bench, case.variant)])
                for bench, count in alternatives.items()
                if (case.lang, bench, case.variant) in values
            )
        )
        if points:
            series.append((case, points))
        else:
            skipped.append(case.label)

    if skipped:
        print(
            f"{path.name}: no data for {', '.join(skipped)}",
            file=sys.stderr,
        )

    max_y = max(
        (y for _, points in series for _, y in points),
        default=0.0,
    )
    log_y = max_y > 100
    show_markers = len(series) > 3

    scheme_colors = {}
    if color_by_scheme:
        for case, _ in series:
            scheme = case.scheme_label
            if scheme not in scheme_colors:
                scheme_colors[scheme] = CASE_COLORS[len(scheme_colors) % len(CASE_COLORS)]

    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    for index, (case, points) in enumerate(series):
        color = (
            scheme_colors[case.scheme_label]
            if color_by_scheme
            else LANG_COLORS[case.lang]
        )
        ax.plot(
            [x for x, _ in points],
            [y for _, y in points],
            label=case.label,
            color=color,
            marker=MARKERS[index % len(MARKERS)] if show_markers else None,
            linestyle=(
                "-"
                if solid_lines
                else (
                    (0, (2, 1))
                    if case.arrangement in ("same", "inline")
                    else "-"
                )
            ),
            linewidth=1.7,
            markersize=6,
        )

    ax.set_title(title, fontsize=11)
    ax.set_xlabel("Number of alternatives")
    ax.set_ylabel("ns/iter (log scale)" if log_y else "ns/iter")
    ax.set_xticks(xs)
    ax.set_xlim(min(xs) - 0.5, max(xs) + 0.5)
    if log_y:
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(
            mticker.LogLocator(base=10, subs=LOG_SUBS, numticks=100)
        )
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(plain_tick))
        ax.yaxis.set_minor_formatter(mticker.NullFormatter())
        ax.grid(True, which="both", alpha=0.3)
    else:
        ax.set_ylim(bottom=0)
        ax.grid(True, alpha=0.3)
    ax.legend(
        title="Implementation",
        loc="upper left",
        bbox_to_anchor=(1.01, 1.0),
        fontsize=8.5,
        handlelength=4.0,
        frameon=False,
    )

    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benches", nargs="*")
    parser.add_argument("--target-ms", type=int, default=200)
    parser.add_argument(
        "--repeats", type=int, default=1, metavar="N",
        help="timed samples per variant (default: 1)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        metavar="DIR",
    )
    parser.add_argument(
        "--results",
        type=Path,
        metavar="PATH",
        help="render an existing results JSON instead of running benchmarks",
    )
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    alternatives, implementations = load_shapes(args.benches)
    cases = build_cases(implementations)
    if not cases:
        raise SystemExit("no plotted implementations for the selected benchmarks")

    rows = (
        load_results(args.results)
        if args.results is not None
        else run_benchmarks(alternatives, cases, args.target_ms, args.repeats)
    )
    if args.results is not None and any("toolchain" not in row for row in rows):
        raise SystemExit("saved results lack toolchain metadata; rerun the comparison")
    values = {
        (row["lang"], row["bench"], row["variant"]): float(row["ns_per_iter"])
        for row in rows
        if row["toolchain"] == PLOT_TOOLCHAINS.get(row["lang"])
        and row["status"] == "ok" and row["ns_per_iter"] is not None
    }

    args.out.mkdir(parents=True, exist_ok=True)
    if args.results is None:
        (args.out / "results.json").write_text(
            json.dumps(rows, indent=2) + "\n"
        )

    for lang, display in LANG_TITLES.items():
        language_cases = [case for case in cases if case.lang == lang]
        if not language_cases:
            continue
        path = plot_cases(
            f"{display}: ns/iter vs number of alternatives",
            language_cases,
            values,
            alternatives,
            args.out / f"{'ppc-llvm' if lang == 'ppc' else lang}-alternatives.png",
            color_by_scheme=True,
        )
        print(f"wrote {path}")

    path = plot_cases(
        "Combined (split/noinline): ns/iter vs number of alternatives",
        combined_cases(cases, {"split", "noinline"}),
        values,
        alternatives,
        args.out / "combined-alternatives.png",
    )
    print(f"wrote {path}")

    path = plot_cases(
        "Combined (same/inline): ns/iter vs number of alternatives",
        combined_cases(cases, {"same", "inline"}),
        values,
        alternatives,
        args.out / "combined-inline-alternatives.png",
        solid_lines=True,
    )
    print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
