#!/usr/bin/env python3
"""Plot overlap dispatch cost (ns/tuple) against arity and alternatives.

Each language gets a 3D figure comparing its schemes and selected toolchains.
Two combined figures compare languages in subplots: one at fixed arity and
one at fixed alternative count. Pass --results to plot saved results without
building or timing.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import LogLocator, NullFormatter, ScalarFormatter

if __package__:
    from ._catalog import BENCH, ROOT, load_results, load_suite
else:
    from _catalog import BENCH, ROOT, load_results, load_suite

DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem
BUILD_ROOT = ROOT / "build" / "comparisons" / "overlap"
LANGUAGES = {"c": "C", "cpp": "C++", "go": "Go", "julia": "Julia", "ppc": "PPC", "rust": "Rust"}
Point = tuple[int, int]
Series = dict[tuple[str, str | None], dict[Point, float]]  # scheme, toolchain


def collect_series(catalog: dict[str, dict], rows: list[dict]) -> dict[str, Series]:
    points = {}
    for bench, case in catalog.items():
        axes = case["axes"]
        point = (axes["arity"], axes["alternatives"])
        for impl in case["implementations"]:
            points[bench, impl["lang"], impl["toolchain"], impl["axes"]["scheme"]] = point

    series: dict[str, Series] = defaultdict(dict)
    for row in rows:
        if row["status"] != "ok" or row["ns_per_iter"] is None:
            continue
        lang, toolchain, axes = row["lang"], row["toolchain"], row["axes"]
        scheme = axes.get("scheme")
        point = points.get((row["bench"], lang, toolchain, scheme))
        if point is not None:
            values = series[lang].setdefault((scheme, toolchain), {})
            # Earlier overlap results used 1,024 tuples and did not record the batch size.
            values[point] = row["ns_per_iter"] / axes.get("batch_size", 1024)
    return series


def plot_series(ax, values: dict[Point, float], color) -> None:
    arities, alternatives = (sorted(set(axis)) for axis in zip(*values))
    if min(len(arities), len(alternatives)) > 1 and len(values) == len(arities) * len(alternatives):
        x, y = np.meshgrid(arities, alternatives)
        z = np.array([[values[a, n] for a in arities] for n in alternatives])
        ax.plot_surface(x, y, z, color=color, alpha=0.3)
    else:
        # Connect only measurements that share an axis, not inferred grid cells.
        for index, ticks in enumerate((arities, alternatives)):
            for tick in ticks:
                line = sorted(point for point in values if point[index] == tick)
                if len(line) > 1:
                    ax.plot(*zip(*(point + (values[point],) for point in line)), color=color)

    ax.scatter(*zip(*(point + (value,) for point, value in values.items())), color=color)


def ordered_schemes(series: Series) -> list[tuple[str, str | None]]:
    return sorted(series, key=lambda key: (key[0], key[1] or ""))


def scheme_label(scheme: str, toolchain: str | None) -> str:
    return f"{scheme} ({toolchain})" if toolchain else scheme


def plot_language(lang: str, series: Series, out: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5), subplot_kw={"projection": "3d"})
    palette = plt.get_cmap("tab10")
    legend = []
    for index, (scheme, toolchain) in enumerate(ordered_schemes(series)):
        color = palette(index % palette.N)
        plot_series(ax, series[scheme, toolchain], color)
        legend.append(Line2D(
            [], [], color=color, marker="o", label=scheme_label(scheme, toolchain),
        ))

    points = {point for values in series.values() for point in values}
    arities, alternatives = (sorted(set(axis)) for axis in zip(*points))
    ax.set(
        title=f"{LANGUAGES[lang]} overlap dispatch",
        xlabel="Arity",
        ylabel="Alternatives",
        zlabel="ns/tuple",
        xticks=arities,
        yticks=alternatives,
        xlim=(arities[0] - 0.25, arities[-1] + 0.25),
        ylim=(alternatives[0] - 0.25, alternatives[-1] + 0.25),
    )
    ax.legend(handles=legend, loc="upper left", bbox_to_anchor=(0.95, 1), frameon=False)
    path = out / f"{lang}-overlap.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return path


def plot_combined(series: dict[str, Series], out: Path) -> Iterator[Path]:
    palette = plt.get_cmap("tab10")
    styles = (("o", "-"), ("s", "--"), ("^", ":"), ("D", "-."))
    curves = []
    legend = []
    for index, (lang, title) in enumerate(LANGUAGES.items()):
        groups = series.get(lang, {})
        for scheme_index, (scheme, toolchain) in enumerate(ordered_schemes(groups)):
            marker, linestyle = styles[scheme_index % len(styles)]
            style = dict(color=palette(index), marker=marker, linestyle=linestyle)
            curves.append((groups[scheme, toolchain], style))
            label = f"{title}: {scheme_label(scheme, toolchain)}"
            legend.append(Line2D([], [], label=label, **style))

    points = {point for values, _ in curves for point in values}
    axis_names = ("Arity", "Alternatives")
    coordinates = [sorted({point[axis] for point in points}) for axis in range(2)]
    legend_columns = min(3, len(legend))
    legend_rows = (len(legend) + legend_columns - 1) // legend_columns
    height = 3.2 + 0.26 * legend_rows
    low = min(min(values.values()) for values, _ in curves)
    high = max(max(values.values()) for values, _ in curves)
    for fixed_axis, fixed_values in enumerate(coordinates):
        varying_axis = 1 - fixed_axis
        width = max(8, 3.4 * len(fixed_values))
        fig, panels = plt.subplots(1, len(fixed_values), figsize=(width, height), sharey=True, squeeze=False)
        axes = panels[0]
        first = axes[0]
        first.set(yscale="log", ylim=(low / 1.1, high * 1.1), ylabel="ns/tuple (log scale)")
        first.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
        formatter = ScalarFormatter(useOffset=False)
        formatter.set_scientific(False)
        first.yaxis.set_major_formatter(formatter)
        first.yaxis.set_minor_formatter(NullFormatter())

        for ax, fixed in zip(axes, fixed_values, strict=True):

            ticks = sorted({point[varying_axis] for point in points if point[fixed_axis] == fixed})
            for values, style in curves:
                slice_values = {
                    point[varying_axis]: value for point, value in values.items()
                    if point[fixed_axis] == fixed
                }
                if slice_values:
                    ax.plot(ticks, [slice_values.get(tick, np.nan) for tick in ticks], **style)
            ax.set(
                title=f"{axis_names[fixed_axis]} = {fixed}",
                xlabel=axis_names[varying_axis],
                xticks=ticks,
                xlim=(ticks[0] - 0.25, ticks[-1] + 0.25),
            )
            ax.grid(True, alpha=0.25)

        fixed_name = axis_names[fixed_axis].lower()
        fig.suptitle(f"Overlap dispatch across languages: fixed {fixed_name}")
        fig.legend(handles=legend, loc="lower center", ncol=legend_columns, frameon=False, fontsize=9)
        fig.tight_layout(rect=(0, (0.25 + 0.26 * legend_rows) / height, 1, 0.95))
        path = out / f"combined-by-{fixed_name}.png"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        yield path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("benches", nargs="*", metavar="BENCH", help="overlap case IDs (default: all)")
    parser.add_argument("--lang", nargs="+", choices=LANGUAGES, default=tuple(LANGUAGES))
    parser.add_argument(
        "--toolchain", nargs="+", metavar="NAME",
        help="toolchains for the chosen languages (live defaults to native PPC; replay uses saved toolchains)",
    )
    parser.add_argument("--target-ms", type=int, default=200, metavar="MS")
    parser.add_argument("--repeats", type=int, default=1, metavar="N")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, metavar="DIR")
    parser.add_argument("--results", type=Path, metavar="PATH", help="replay an existing results JSON")
    args = parser.parse_args()
    if args.target_ms < 1:
        parser.error("--target-ms must be at least 1")
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    langs = tuple(dict.fromkeys(args.lang))
    target_options = ["--lang", *langs]
    if args.toolchain:
        target_options.extend(["--toolchain", *args.toolchain])
    try:
        catalog = load_suite("overlap", args.benches, target_options)
    except subprocess.CalledProcessError as exc:
        return exc.returncode
    out = args.out.resolve()
    results = args.results
    if results is None:
        results = out / "results.json"
        run = subprocess.run(
            [
                str(BENCH), "run", *catalog, *target_options,
                "--build-root", str(BUILD_ROOT), "--target-ms", str(args.target_ms),
                "--repeats", str(args.repeats), "--json", str(results),
            ],
            cwd=ROOT,
        )
        if run.returncode:
            return run.returncode

    series = collect_series(catalog, load_results(results))
    if not series:
        raise SystemExit("no successful overlap results for the selected benchmarks and implementations")
    out.mkdir(parents=True, exist_ok=True)
    for lang in langs:
        if lang in series:
            print(f"wrote {plot_language(lang, series[lang], out)}")
    for path in plot_combined(series, out):
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
