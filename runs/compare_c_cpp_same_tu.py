#!/usr/bin/env python3
"""Compare GCC and Clang on C/C++ same-TU variants.

The script exports CC/CXX for each compiler, cleans the C/C++ build
directories, and lets the existing c/cpp adapters configure CMake with that
compiler. No compiler-specific adapters are involved.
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

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench.py"
DEFAULT_OUT = ROOT / "artifacts" / "graphs" / Path(__file__).stem
DEFAULT_BENCHES = [f"shapes{n}" for n in range(2, 11)]
GRAPH_SERIES = {
    "c": ("C", ("switch-same", "vtable-same")),
    "cpp": (
        "C++",
        ("switch-same", "variant-same", "virtual-same"),
    ),
}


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


def run_compiler(
    name: str, benches: list[str], variant: str, target_ms: int
) -> list[dict]:
    subprocess.run(
        [str(BENCH), "clean", "--lang", "c", "cpp"],
        cwd=ROOT,
        check=True,
    )

    env = dict(os.environ)
    env.update(compiler_env(name))

    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        results_path = Path(tmp.name)
    try:
        subprocess.run(
            [
                str(BENCH),
                "run",
                *benches,
                "--lang",
                "c",
                "cpp",
                "--variant",
                variant,
                "--target-ms",
                str(target_ms),
                "--json",
                str(results_path),
            ],
            cwd=ROOT,
            env=env,
            check=False,
        )
        return json.loads(results_path.read_text())["rows"]
    finally:
        results_path.unlink(missing_ok=True)


def alternatives(bench: str) -> int:
    return int(bench.removeprefix("shapes"))


def plot_language(
    family: str,
    title: str,
    variants: tuple[str, ...],
    values: dict[tuple[str, str, str, str], float],
    benches: list[str],
    out: Path,
):
    usable = [
        variant
        for variant in variants
        if any(
            (compiler, family, bench, variant) in values
            for compiler in ("gcc", "clang")
            for bench in benches
        )
    ]
    if not usable:
        return None

    xs = [alternatives(bench) for bench in benches]
    fig, axes = plt.subplots(
        1,
        len(usable),
        figsize=(5.2 * len(usable), 4.6),
        squeeze=False,
    )
    for ax, variant in zip(axes[0], usable):
        for compiler, color, marker in (
            ("gcc", "#1f77b4", "o"),
            ("clang", "#ff7f0e", "s"),
        ):
            points = [
                (alternatives(bench), values[(compiler, family, bench, variant)])
                for bench in benches
                if (compiler, family, bench, variant) in values
            ]
            if points:
                ax.plot(
                    [x for x, _ in points],
                    [y for _, y in points],
                    color=color,
                    marker=marker,
                    linewidth=2,
                    label=compiler.upper(),
                )
        ax.set_title(variant)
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
    parser.add_argument("benches", nargs="*", default=DEFAULT_BENCHES)
    parser.add_argument("--target-ms", type=int, default=200)
    parser.add_argument("--variant", default="*-same", help="variant glob")
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        metavar="DIR",
    )
    args = parser.parse_args()

    rows = []
    for compiler in ("gcc", "clang"):
        for row in run_compiler(
            compiler, args.benches, args.variant, args.target_ms
        ):
            rows.append((compiler, row))

    values = {
        (compiler, row["lang"], row["bench"], row["variant"]): row[
            "ns_per_iter"
        ]
        for compiler, row in rows
        if row["status"] == "ok" and row["ns_per_iter"] is not None
    }

    for title, family in (("C", "c"), ("C++", "cpp")):
        keys = sorted(
            {
                (bench, variant)
                for compiler, lang, bench, variant in values
                if lang == family
            },
            key=lambda item: (
                int(item[0].removeprefix("shapes")),
                item[1],
            ),
        )
        if not keys:
            continue

        print(f"\n## {title} — same-TU variants\n")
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

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(
        json.dumps(
            [{"compiler": compiler, **row} for compiler, row in rows],
            indent=2,
        )
        + "\n"
    )
    for family, (title, variants) in GRAPH_SERIES.items():
        path = plot_language(
            family, title, variants, values, args.benches, args.out
        )
        if path is not None:
            print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
