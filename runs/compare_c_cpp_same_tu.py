#!/usr/bin/env python3
"""Compare GCC and Clang on C/C++ same-TU variants.

The script exports CC/CXX for each compiler and builds both selections in
separate, reusable build directories before measuring either compiler.
Pass ``--results PATH`` to plot saved results without building or running
benchmarks.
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
from fnmatch import fnmatchcase
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

if __package__:
    from ._catalog import BENCH, ROOT, Implementation, load_results, load_shapes
else:
    from _catalog import BENCH, ROOT, Implementation, load_results, load_shapes

DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem
LANG_TITLES = {"c": "C", "cpp": "C++"}


def find_gxx() -> str | None:
    found = shutil.which("g++")
    if found is not None:
        return found
    for version in range(30, 5, -1):
        found = shutil.which(f"g++-{version}")
        if found is not None:
            return found
    return None


def compiler_env(name: str) -> dict[str, str]:
    if name == "gcc":
        cc = shutil.which("gcc")
        cxx = find_gxx()
        if cc is None or cxx is None:
            raise SystemExit(
                "gcc/g++ not found; install the C++ GCC frontend (g++)"
            )
    elif name == "clang":
        cc = shutil.which("clang")
        cxx = shutil.which("clang++")
        if cc is None or cxx is None:
            raise SystemExit("clang/clang++ not found")
    else:
        raise ValueError(name)
    return {"CC": cc, "CXX": cxx}


def run_comparison(
    benches: Iterable[str], variants: list[str], target_ms: int, repeats: int
) -> list[dict]:
    selection = [*benches, "--lang", *LANG_TITLES, "--variant", *variants]
    compilers = [
        (
            name,
            ["--build-root", str(ROOT / "build" / "comparisons" / name), *selection],
            {**os.environ, **compiler_env(name)},
        )
        for name in ("gcc", "clang")
    ]
    for _, options, env in compilers:
        subprocess.run([str(BENCH), "build", *options], cwd=ROOT, env=env, check=True)

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for name, options, env in compilers:
            results_path = Path(tmp) / f"{name}.json"
            subprocess.run(
                [
                    str(BENCH),
                    "run",
                    "--no-build",
                    *options,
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
            rows.extend({"compiler": name, **row} for row in load_results(results_path))
    return rows


def plot_language(
    family: str,
    title: str,
    implementations: list[Implementation],
    values: dict[tuple[str, str, str, str], float],
    alternatives: dict[str, int],
    out: Path,
) -> Path | None:
    usable = [
        impl
        for impl in implementations
        if any(
            (compiler, family, bench, impl.variant) in values
            for compiler in ("gcc", "clang")
            for bench in alternatives
        )
    ]
    if not usable:
        return None

    xs = list(alternatives.values())
    fig, axes = plt.subplots(
        1,
        len(usable),
        figsize=(5.2 * len(usable), 4.6),
        squeeze=False,
    )
    for ax, impl in zip(axes[0], usable):
        variant = impl.variant
        for compiler, color, marker in (
            ("gcc", "#1f77b4", "o"),
            ("clang", "#ff7f0e", "s"),
        ):
            points = sorted(
                (count, values[(compiler, family, bench, variant)])
                for bench, count in alternatives.items()
                if (compiler, family, bench, variant) in values
            )
            if points:
                ax.plot(
                    [x for x, _ in points],
                    [y for _, y in points],
                    color=color,
                    marker=marker,
                    linewidth=2,
                    label=compiler.upper(),
                )
        ax.set_title(f"{impl.scheme} ({impl.arrangement})")
        ax.set_xlabel("Number of alternatives")
        ax.set_ylabel("ns/iter")
        ax.set_xticks(xs)
        ax.set_xlim(min(xs) - 0.5, max(xs) + 0.5)
        ax.set_ylim(bottom=0)
        ax.grid(True, alpha=0.3)
        ax.legend(title="Compiler")

    fig.suptitle(f"{title}: ns/iter vs number of alternatives")
    fig.tight_layout()
    path = out / f"{family}-compiler-alternatives.png"
    fig.savefig(path)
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
    parser.add_argument("--variant", help="variant ID glob (default: same-TU variants)")
    parser.add_argument(
        "--results",
        type=Path,
        metavar="PATH",
        help="render a saved GCC/Clang results JSON instead of running benchmarks",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        metavar="DIR",
    )
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")

    alternatives, implementations = load_shapes(args.benches)
    selected = [
        impl
        for impl in implementations
        if impl.lang in LANG_TITLES
        and (
            fnmatchcase(impl.variant, args.variant)
            if args.variant is not None
            else impl.arrangement == "same"
        )
    ]
    if not selected:
        selection = "same-TU" if args.variant is None else repr(args.variant)
        raise SystemExit(f"no C/C++ variants matching {selection} for the selected benchmarks")

    args.out.mkdir(parents=True, exist_ok=True)
    if args.results is None:
        variants = sorted({impl.variant for impl in selected})
        rows = run_comparison(alternatives, variants, args.target_ms, args.repeats)
        (args.out / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    else:
        rows = load_results(args.results)

    selected_ids = {(impl.lang, impl.variant) for impl in selected}
    values = {
        (row["compiler"], row["lang"], row["bench"], row["variant"]): row["ns_per_iter"]
        for row in rows
        if row["bench"] in alternatives
        and (row["lang"], row["variant"]) in selected_ids
        and row["status"] == "ok"
        and row["ns_per_iter"] is not None
    }

    for family, title in LANG_TITLES.items():
        keys = sorted(
            {
                (bench, variant)
                for compiler, lang, bench, variant in values
                if lang == family
            },
            key=lambda item: (alternatives[item[0]], item[1]),
        )
        if not keys:
            continue

        scope = "same-TU variants" if args.variant is None else "selected variants"
        print(f"\n## {title} — {scope}\n")
        print("| bench | variant | gcc ns/iter | clang ns/iter | clang/gcc |")
        print("|---|---|---:|---:|---:|")
        for bench, variant in keys:
            gcc = values.get(("gcc", family, bench, variant))
            clang = values.get(("clang", family, bench, variant))
            ratio = "-" if not gcc or clang is None else f"{clang / gcc:.3f}"
            gcc_text = "-" if gcc is None else f"{gcc:.1f}"
            clang_text = "-" if clang is None else f"{clang:.1f}"
            print(
                f"| {bench} | {variant} | {gcc_text} | "
                f"{clang_text} | {ratio} |"
            )

    for family, title in LANG_TITLES.items():
        path = plot_language(
            family,
            title,
            [impl for impl in selected if impl.lang == family],
            values,
            alternatives,
            args.out,
        )
        if path is not None:
            print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
