#!/usr/bin/env python3
"""Plot ns/iter against the number of alternatives across implementations.

One image is written per language and toolchain. C, C++, and PPC show the
``same`` and ``split`` arrangements; Go, Rust, and Julia show ``inline`` and
``noinline``.

Two combined images are written. One overlays the split/noinline variants:
C ``switch``, C++ ``variant``/``virtual``, the ``open`` PPC/LLVM ``case`` and
``union`` variants, the optional PPC/Clang ``case/open`` variant, and the
noinline variants of Go, Rust, and Julia. The other overlays the same/inline
variants of the same schemes.

Pass ``--results PATH`` to render an existing results JSON without running or
rebuilding the benchmarks.

Per-language graphs color each scheme (separately for PPC/LLVM ``open`` and
``const``), draw inlinable lines (``same`` or ``inline``) dashed and opaque
lines (``split`` or ``noinline``) solid, and give each case a distinct marker
shape. Markers are shown on single-point series and on graphs with more
than three series. Any graph whose maximum
ns/iter exceeds 100 uses a logarithmic y-axis, labeled as such with plain tick
values including intermediate values.

C and C++ are built with Clang (``CC=clang``, ``CXX=clang++``); their labels
show the compiler. ``--toolchain`` selects one or both PPC toolchains without
changing the other baselines. Live runs default to ``ppchibicc-llvm`` and
exclude the plain-C ``c-switch`` and ``c-vtable`` ports. ``ppclang`` runs
only ``case/open``. By default replay plots the toolchains in the saved data.
All configurations build in the reusable Clang comparison directory before
any measurement starts.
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

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

if __package__:
    from ._catalog import BENCH, ROOT, Implementation, load_results, load_shapes
else:
    from _catalog import BENCH, ROOT, Implementation, load_results, load_shapes

DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem

PPC_LLVM = ("ppc", "ppchibicc-llvm")
PPC_CLANG = ("ppc", "ppclang")
PPC_TOOLCHAINS = (PPC_LLVM[1], PPC_CLANG[1])

# Title, filename stem, and combined-chart color per language/toolchain.
# Markers distinguish the individual cases.
PLOT_TARGETS = {
    ("c", None): ("C", "c", "#1f77b4"),
    ("cpp", None): ("C++", "cpp", "#ff7f0e"),
    PPC_LLVM: ("PPC/LLVM", "ppc-llvm", "#2ca02c"),
    ("rust", None): ("Rust", "rust", "#d62728"),
    ("go", None): ("Go", "go", "#9467bd"),
    ("julia", None): ("Julia", "julia", "#8c564b"),
    PPC_CLANG: ("PPC/Clang", "ppc-clang", "#17becf"),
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

# Combined images restrict these targets to a curated set of schemes.
COMBINED_SCHEMES = {
    ("c", None): {"switch"},
    ("cpp", None): {"variant", "virtual"},
    PPC_LLVM: {"case", "union"},
    PPC_CLANG: {"case"},
}


class Case(Implementation):
    __slots__ = ()

    @property
    def target(self) -> tuple[str, str | None]:
        return self.lang, self.toolchain

    @property
    def scheme_label(self) -> str:
        return f"{self.scheme}-{self.constness}" if self.constness else self.scheme

    @property
    def label(self) -> str:
        title, _, _ = PLOT_TARGETS[self.target]
        label = f"{title} {self.scheme_label}-{self.arrangement}"
        return f"{label} (Clang)" if self.lang in CLANG_TOOLS else label


def build_cases(implementations: list[Implementation], ppc_toolchains: set[str]) -> list[Case]:
    cases = []
    for target in PLOT_TARGETS:
        if target[0] == "ppc" and target[1] not in ppc_toolchains:
            continue
        for impl in implementations:
            if (impl.lang, impl.toolchain) != target:
                continue
            if target == PPC_LLVM and impl.scheme in {"c-switch", "c-vtable"}:
                continue
            if target == PPC_CLANG and (
                (impl.scheme, impl.constness) != ("case", "open")
                or impl.arrangement not in {"same", "split"}
            ):
                continue
            cases.append(Case(*impl))
    return cases


def combined_cases(cases: list[Case], arrangements: set[str]) -> list[Case]:
    selected = []
    for case in cases:
        schemes = COMBINED_SCHEMES.get(case.target)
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
    env = dict(os.environ)
    for lang, (variable, tool) in CLANG_TOOLS.items():
        if any(case.lang == lang for case in cases):
            env[variable] = find_compiler(tool)

    base = ["--build-root", str(ROOT / "build" / "comparisons" / "clang"), *benches]
    selections = []
    # The CLI applies every variant pattern to every selected toolchain.
    for fork in (False, True):
        group = [case for case in cases if (case.target == PPC_CLANG) == fork]
        if not group:
            continue
        targets = {case.target for case in group}
        langs = sorted({lang for lang, _ in targets})
        toolchains = sorted({name for _, name in targets if name is not None})
        variants = sorted({case.variant for case in group})
        selections.append([
            *base,
            "--lang",
            *langs,
            *(("--toolchain", *toolchains) if toolchains else ()),
            "--variant",
            *variants,
        ])

    for selection in selections:
        subprocess.run([str(BENCH), "build", *selection], cwd=ROOT, env=env, check=True)

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for index, selection in enumerate(selections):
            results_path = Path(tmp) / f"{index}.json"
            subprocess.run(
                [
                    str(BENCH),
                    "run",
                    "--no-build",
                    *selection,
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
            rows.extend(load_results(results_path))
    return rows


def plot_cases(
    title: str,
    cases: list[Case],
    values: dict[tuple[tuple[str, str | None], str, str], float],
    alternatives: dict[str, int],
    path: Path,
    color_by_scheme: bool = False,
    solid_lines: bool = False,
) -> Path:
    xs = list(alternatives.values())
    series = []
    skipped = []
    for case in cases:
        points = []
        target = case.target
        for bench, count in alternatives.items():
            value = values.get((target, bench, case.variant))
            if value is not None:
                points.append((count, value))
        points.sort()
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
            else PLOT_TARGETS[case.target][2]
        )
        ax.plot(
            [x for x, _ in points],
            [y for _, y in points],
            label=case.label,
            color=color,
            marker=MARKERS[index % len(MARKERS)] if show_markers or len(points) == 1 else None,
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
        formatter = mticker.ScalarFormatter(useOffset=False)
        formatter.set_scientific(False)
        ax.yaxis.set_major_formatter(formatter)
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
    parser.add_argument(
        "--toolchain",
        nargs="+",
        choices=PPC_TOOLCHAINS,
        help="PPC toolchains to compare (live default: ppchibicc-llvm; replay default: saved toolchains)",
    )
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    alternatives, implementations = load_shapes(args.benches)
    ppc_toolchains = set(args.toolchain or (PPC_LLVM[1],))
    rows = None
    if args.results is not None:
        rows = load_results(args.results)
        if any("toolchain" not in row for row in rows):
            raise SystemExit("saved results lack toolchain metadata; rerun the comparison")
        if args.toolchain is None:
            ppc_toolchains = {
                row["toolchain"] for row in rows
                if row["lang"] == "ppc" and row["toolchain"] in PPC_TOOLCHAINS
                and row["bench"] in alternatives
            }

    cases = build_cases(implementations, ppc_toolchains)
    if not cases:
        raise SystemExit("no plotted implementations for the selected benchmarks")
    if rows is None:
        rows = run_benchmarks(alternatives, cases, args.target_ms, args.repeats)
    values = {
        ((row["lang"], row["toolchain"]), row["bench"], row["variant"]): float(row["ns_per_iter"])
        for row in rows
        if (row["lang"], row["toolchain"]) in PLOT_TARGETS
        and row["status"] == "ok" and row["ns_per_iter"] is not None
    }

    args.out.mkdir(parents=True, exist_ok=True)
    if args.results is None:
        (args.out / "results.json").write_text(
            json.dumps(rows, indent=2) + "\n"
        )

    for target, (display, stem, _) in PLOT_TARGETS.items():
        target_cases = [case for case in cases if case.target == target]
        if not target_cases:
            continue
        path = plot_cases(
            f"{display}: ns/iter vs number of alternatives",
            target_cases,
            values,
            alternatives,
            args.out / f"{stem}-alternatives.png",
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
