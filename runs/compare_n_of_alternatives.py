#!/usr/bin/env python3
"""Plot ns/iter against the number of alternatives across implementations.

One image is written per language, containing all of that language's variants.
C, C++, and PPC/LLVM show ``-same`` and ``-split``; Go, Rust, and Julia show
their ``inline`` and ``-noinline`` variants.

Two combined images are written. One overlays the split/noinline variants:
C ``switch``, C++ ``variant``/``virtual``, the non-const PPC/LLVM cases
(``case``/``union``), and the noinline variants of Go, Rust, and Julia. The
other overlays the same/inline variants of the same schemes.

Pass ``--results PATH`` to render an existing results JSON without running or
rebuilding the benchmarks.

Per-language graphs color each scheme, draw inlinable lines (``-same`` or
``inline``) dashed and opaque lines (``-split`` or ``-noinline``) solid, and
give each case a distinct marker shape. Markers are
shown only when a graph has more than three series. Any graph whose maximum
ns/iter exceeds 100 uses a logarithmic y-axis, labeled as such with plain tick
values including intermediate values.

C and C++ are built with Clang (``CC=clang``, ``CXX=clang++``); their labels
show the compiler. The C/C++ build directories are cleaned first so CMake
reconfigures. Native ppc and the plain-C PPC ports
(``c-switch``/``c-vtable``) are excluded. One benchmark run collects every
configuration.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench.py"
DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem
DEFAULT_BENCHES = [f"shapes{n}" for n in range(2, 11)]

LANGS = ["c", "cpp", "go", "julia", "ppc_llvm", "rust"]
LANG_TITLES = {
    "c": "C",
    "cpp": "C++",
    "ppc_llvm": "PPC/LLVM",
    "rust": "Rust",
    "go": "Go",
    "julia": "Julia",
}

# Display name and source variant stem, grouped for a readable legend.
SCHEMES = {
    "c": (("C", "switch"), ("C", "vtable")),
    "cpp": (
        ("C++", "switch"),
        ("C++", "variant"),
        ("C++", "virtual"),
    ),
    "ppc_llvm": (
        ("PPC/LLVM", "case"),
        ("PPC/LLVM", "case-const"),
        ("PPC/LLVM", "union"),
        ("PPC/LLVM", "union-const"),
    ),
    "rust": (("Rust", "enum"), ("Rust", "dyn")),
    "go": (("Go", "switch"), ("Go", "iface")),
    "julia": (("Julia", "union"), ("Julia", "abstract")),
}
TU_LANGS = {"c", "cpp", "ppc_llvm"}
NOINLINE_LANGS = {"go", "rust", "julia"}
AXES = ("same", "split")
NOINLINE_AXES = ("inline", "noinline")

# One color per language; markers distinguish the individual cases.
LANG_COLORS = {
    "c": "#1f77b4",
    "cpp": "#ff7f0e",
    "ppc_llvm": "#2ca02c",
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


C_COMPILER = find_compiler("clang")
CPP_COMPILER = find_compiler("clang++")
_COMPILER_PATHS = {"c": C_COMPILER, "cpp": CPP_COMPILER}

# Combined image: which schemes to include; None means every scheme.
COMBINED_SCHEMES = {
    "c": {"switch"},
    "cpp": {"variant", "virtual"},
    "ppc_llvm": {"case", "union"},
    "rust": None,
    "go": None,
    "julia": None,
}


class Case(NamedTuple):
    lang: str
    variant: str
    label: str
    scheme: str
    axis: str


def compiler_name(compiler: str) -> str:
    try:
        result = subprocess.run(
            [compiler, "--version"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return Path(compiler).name
    version = result.stdout.lower()
    if "clang" in version:
        return "Clang"
    if "gcc" in version or "free software foundation" in version:
        return "GCC"
    return Path(compiler).name


COMPILERS = {
    lang: compiler_name(path) for lang, path in _COMPILER_PATHS.items()
}


def build_cases() -> list[Case]:
    result = []
    for lang, schemes in SCHEMES.items():
        for display, scheme in schemes:
            if lang in TU_LANGS:
                entries = [
                    (f"{scheme}-{axis}", f"{display} {scheme}-{axis}", axis)
                    for axis in AXES
                ]
            elif lang in NOINLINE_LANGS:
                entries = [
                    (scheme, f"{display} {scheme}-inline", "inline"),
                    (
                        f"{scheme}-noinline",
                        f"{display} {scheme}-noinline",
                        "noinline",
                    ),
                ]
            else:
                entries = [(scheme, f"{display} {scheme}", "")]
            for variant, label, axis in entries:
                if lang in COMPILERS:
                    label += f" ({COMPILERS[lang]})"
                result.append(Case(lang, variant, label, scheme, axis))
    return result


CASES = build_cases()


def alternatives(bench: str) -> int:
    return int(bench.removeprefix("shapes"))


def variant_patterns() -> list[str]:
    return sorted({case.variant for case in CASES})


def combined_cases() -> list[Case]:
    selected = []
    for case in CASES:
        schemes = COMBINED_SCHEMES[case.lang]
        if schemes is not None and case.scheme not in schemes:
            continue
        if case.lang in TU_LANGS and case.axis != "split":
            continue
        if case.lang in NOINLINE_LANGS and case.axis != "noinline":
            continue
        selected.append(case)
    return selected


def combined_inline_cases() -> list[Case]:
    selected = []
    for case in CASES:
        schemes = COMBINED_SCHEMES[case.lang]
        if schemes is not None and case.scheme not in schemes:
            continue
        if case.lang in TU_LANGS and case.axis != "same":
            continue
        if case.lang in NOINLINE_LANGS and case.axis != "inline":
            continue
        selected.append(case)
    return selected


def run_benchmarks(benches: list[str], target_ms: int) -> list[dict]:
    subprocess.run(
        [str(BENCH), "clean", "--lang", "c", "cpp"],
        cwd=ROOT,
        check=True,
    )
    env = dict(os.environ)
    env["CC"] = C_COMPILER
    env["CXX"] = CPP_COMPILER

    with tempfile.TemporaryDirectory() as tmp:
        results_path = Path(tmp) / "results.json"
        subprocess.run(
            [
                str(BENCH),
                "run",
                *benches,
                "--lang",
                *LANGS,
                "--variant",
                *variant_patterns(),
                "--target-ms",
                str(target_ms),
                "--json",
                str(results_path),
            ],
            cwd=ROOT,
            env=env,
            check=False,
        )
        if not results_path.is_file():
            raise SystemExit("bench.py did not write a results file")
        return json.loads(results_path.read_text())["rows"]


def load_results(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return data["rows"] if isinstance(data, dict) else data


def plain_tick(value: float, _position: int) -> str:
    return f"{value:.0f}" if value >= 1 else f"{value:g}"


def plot_cases(
    title: str,
    cases: list[Case],
    values: dict[tuple[str, str, str], float],
    benches: list[str],
    path: Path,
    color_by_scheme: bool = False,
    solid_lines: bool = False,
) -> Path:
    xs = [alternatives(bench) for bench in benches]
    series = []
    skipped = []
    for case in cases:
        points = sorted(
            (
                (alternatives(bench), values[(case.lang, bench, case.variant)])
                for bench in benches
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
            if case.scheme not in scheme_colors:
                scheme_colors[case.scheme] = CASE_COLORS[
                    len(scheme_colors) % len(CASE_COLORS)
                ]

    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    for index, (case, points) in enumerate(series):
        color = (
            scheme_colors[case.scheme]
            if color_by_scheme
            else LANG_COLORS[case.lang]
        )
        ax.plot(
            [x for x, _ in points],
            [y for _, y in points],
            label=case.label,
            color=color,
            marker=MARKERS[index] if show_markers else None,
            linestyle=(
                "-"
                if solid_lines
                else (
                    (0, (2, 1))
                    if case.axis in ("same", "inline")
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
    parser.add_argument("benches", nargs="*", default=DEFAULT_BENCHES)
    parser.add_argument("--target-ms", type=int, default=200)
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

    rows = (
        load_results(args.results)
        if args.results is not None
        else run_benchmarks(args.benches, args.target_ms)
    )
    values = {
        (row["lang"], row["bench"], row["variant"]): float(row["ns_per_iter"])
        for row in rows
        if row["status"] == "ok" and row["ns_per_iter"] is not None
    }

    args.out.mkdir(parents=True, exist_ok=True)
    if args.results is None:
        (args.out / "results.json").write_text(
            json.dumps(rows, indent=2) + "\n"
        )

    for lang in SCHEMES:
        title = (
            f"{LANG_TITLES[lang]}: ns/iter vs number of alternatives"
        )
        path = plot_cases(
            title,
            [case for case in CASES if case.lang == lang],
            values,
            args.benches,
            args.out / f"{lang.replace('_', '-')}-alternatives.png",
            color_by_scheme=True,
        )
        print(f"wrote {path}")

    path = plot_cases(
        "Combined (split/noinline): ns/iter vs number of alternatives",
        combined_cases(),
        values,
        args.benches,
        args.out / "combined-alternatives.png",
    )
    print(f"wrote {path}")

    path = plot_cases(
        "Combined (same/inline): ns/iter vs number of alternatives",
        combined_inline_cases(),
        values,
        args.benches,
        args.out / "combined-inline-alternatives.png",
        solid_lines=True,
    )
    print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
