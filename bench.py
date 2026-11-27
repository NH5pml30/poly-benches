#!/usr/bin/env python3
"""Build, calibrate, and run cross-language polymorphism benchmarks."""

from __future__ import annotations

import argparse
import fnmatch
import importlib
import json
import pkgutil
import re
import shutil
import subprocess
import sys
from pathlib import Path

import benchgen
import languages

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BUILD = ROOT / "build"

TARGET_NS_DEFAULT = 1_000_000_000
CALIBRATION_NS = 10_000_000
MAX_ITERS = 100_000_000

TIMING_RE = re.compile(r"^BENCH_NS (\d+) (\d+) (\d+)$", re.MULTILINE)


class BenchError(Exception):
    pass


def load_adapters():
    adapters = {}
    for info in pkgutil.iter_modules(languages.__path__):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"languages.{info.name}")
        for attr in ("exists", "setup", "build", "command", "disasm"):
            if not hasattr(module, attr):
                raise RuntimeError(
                    f"language adapter languages/{info.name}.py is missing {attr}()"
                )
        adapters[info.name] = module
    return dict(sorted(adapters.items()))


ADAPTERS = load_adapters()
LANGS = tuple(ADAPTERS)


def all_benches() -> list[str]:
    return sorted(path.name for path in DATA.iterdir() if path.is_dir())


def pick_benches(names: list[str]) -> list[str]:
    if not names:
        return all_benches()
    unknown = [name for name in names if not (DATA / name).is_dir()]
    if unknown:
        sys.exit(f"unknown benchmark: {', '.join(unknown)}")
    return names


def variants(lang: str, bench: str) -> list[str]:
    fn = getattr(ADAPTERS[lang], "variants", None)
    return fn(ROOT, bench) if fn is not None else [""]


def variant_label(variant: str) -> str:
    return variant or "-"


def source_exists(lang: str, bench: str, variant: str) -> bool:
    return ADAPTERS[lang].exists(ROOT, bench, variant)


def selected_variants(
    lang: str, bench: str, patterns: list[str] | None
) -> list[str]:
    selected = []
    for variant in variants(lang, bench):
        if not source_exists(lang, bench, variant):
            continue
        if patterns and not any(
            fnmatch.fnmatchcase(variant, pattern) for pattern in patterns
        ):
            continue
        selected.append(variant)
    return selected


def build(bench: str, lang: str, variant: str) -> None:
    ADAPTERS[lang].build(ROOT, BUILD, bench, variant)


def command(bench: str, lang: str, variant: str) -> list[str]:
    return ADAPTERS[lang].command(ROOT, BUILD, bench, variant)


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def checked_run(
    bench: str, lang: str, variant: str, stdin: str, expected: str, iters: int
):
    cmd = command(bench, lang, variant) + [str(iters)]
    result = subprocess.run(
        cmd, cwd=ROOT, input=stdin, capture_output=True, text=True
    )

    if result.returncode != 0:
        raise BenchError(
            f"exit {result.returncode}: {' '.join(cmd)}\n{result.stderr.strip()}"
        )
    if result.stdout != expected:
        raise BenchError(
            f"stdout mismatch\n"
            f"--- expected ---\n{expected}"
            f"--- actual ---\n{result.stdout}"
        )

    matches = TIMING_RE.findall(result.stderr)
    if len(matches) != 1:
        raise BenchError(
            f"expected exactly one BENCH_NS line, got {len(matches)}\n"
            f"stderr:\n{result.stderr.strip()}"
        )

    ns_text, iters_text, checksum_text = matches[0]
    reported_iters = int(iters_text)
    if reported_iters != iters:
        raise BenchError(
            f"reported iterations {reported_iters} != requested {iters}"
        )
    return int(ns_text), int(checksum_text)


def calibrate(
    bench: str, lang: str, variant: str, stdin: str, expected: str, target_ns: int
) -> tuple[int, bool]:
    n = 1
    ns = 0

    while True:
        ns, _ = checked_run(bench, lang, variant, stdin, expected, n)
        if ns == 0:
            if n >= MAX_ITERS:
                raise BenchError("timer reported zero even at MAX_ITERS")
        elif ns >= CALIBRATION_NS:
            break
        if n >= MAX_ITERS:
            break
        n = min(n * 100, MAX_ITERS)

    if ns == 0:
        raise BenchError("timer reported zero")

    raw_iters = (target_ns * n) // ns
    n_final = max(1, min(MAX_ITERS, raw_iters))
    return n_final, raw_iters > MAX_ITERS


def cmd_clean(args) -> int:
    if args.lang:
        targets = [BUILD / lang.replace("_", "-") for lang in args.lang]
    else:
        targets = [BUILD]
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
            print(f"removed {display_path(target)}")
    return 0


def cmd_list(_args) -> int:
    print(f"{'bench':<16} {'lang':<6} variants")
    for bench in all_benches():
        for lang in LANGS:
            implemented = [
                variant
                for variant in variants(lang, bench)
                if source_exists(lang, bench, variant)
            ]
            if implemented:
                print(
                    f"{bench:<16} {lang:<6} "
                    f"{' '.join(variant_label(v) for v in implemented)}"
                )
    return 0


def cmd_setup(args) -> int:
    for lang in args.lang:
        try:
            ADAPTERS[lang].setup(ROOT)
        except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
            print(f"setup {lang} failed: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_build(args) -> int:
    failures = 0
    for bench in pick_benches(args.benches):
        for lang in args.lang:
            for variant in selected_variants(lang, bench, args.variant):
                try:
                    build(bench, lang, variant)
                except (
                    OSError,
                    subprocess.CalledProcessError,
                    RuntimeError,
                ) as exc:
                    print(
                        f"{bench}/{lang}[{variant_label(variant)}]: {exc}",
                        file=sys.stderr,
                    )
                    failures += 1
    return failures


def cmd_disasm(args) -> int:
    rows = []
    details = []
    failures = 0

    for bench in pick_benches(args.benches):
        for lang in args.lang:
            for variant in selected_variants(lang, bench, args.variant):
                label = f"{bench}/{lang}[{variant_label(variant)}]"
                suffix = f"{lang}-{variant}.asm" if variant else f"{lang}.asm"
                dest = args.out / bench / suffix
                try:
                    build(bench, lang, variant)
                    text = ADAPTERS[lang].disasm(
                        ROOT, BUILD, bench, variant, args.full
                    )
                    if not text.strip():
                        raise BenchError("empty disassembly")
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if not text.endswith("\n"):
                        text += "\n"
                    dest.write_text(text)
                except (
                    OSError,
                    subprocess.CalledProcessError,
                    RuntimeError,
                    BenchError,
                ) as exc:
                    rows.append((bench, lang, variant, "error", ""))
                    details.append(f"{label}: {exc}")
                    failures += 1
                    continue

                rows.append(
                    (bench, lang, variant, "ok", display_path(dest))
                )

    if not rows:
        print(
            "no implementations for selected benchmarks/languages",
            file=sys.stderr,
        )
        return 1

    print()
    print(f"{'bench':<16} {'lang':<6} {'variant':<18} {'status':<8} path")
    for bench, lang, variant, status, path in rows:
        print(
            f"{bench:<16} {lang:<6} {variant_label(variant):<18} "
            f"{status:<8} {path}"
        )
    for detail in details:
        print(f"\n{detail}")
    return failures


def cmd_run(args) -> int:
    target_ns = args.target_ms * 1_000_000
    rows = []
    details = []
    failures = 0

    for bench in pick_benches(args.benches):
        try:
            stdin = (DATA / bench / "input.txt").read_text()
            expected = (DATA / bench / "expected.txt").read_text()
        except OSError as exc:
            print(f"{bench}: {exc}", file=sys.stderr)
            failures += 1
            continue

        for lang in args.lang:
            for variant in selected_variants(lang, bench, args.variant):
                label = f"{bench}/{lang}[{variant_label(variant)}]"
                try:
                    build(bench, lang, variant)
                    n_final, capped = calibrate(
                        bench, lang, variant, stdin, expected, target_ns
                    )
                    checked_run(
                        bench, lang, variant, stdin, expected, n_final
                    )
                    ns, _ = checked_run(
                        bench, lang, variant, stdin, expected, n_final
                    )
                except (
                    OSError,
                    subprocess.CalledProcessError,
                    RuntimeError,
                    BenchError,
                ) as exc:
                    rows.append(
                        (bench, lang, variant, "error", None, None)
                    )
                    details.append(f"{label}: {exc}")
                    failures += 1
                    continue

                rows.append(
                    (
                        bench,
                        lang,
                        variant,
                        "ok",
                        n_final,
                        ns / n_final,
                    )
                )
                if capped:
                    details.append(
                        f"{label}: iteration cap {MAX_ITERS} reached; "
                        "target duration not reached"
                    )

    print()
    print(
        f"{'bench':<16} {'lang':<10} {'variant':<18} {'status':<8} "
        f"{'iters':>12} {'ns/iter':>12}"
    )
    for bench, lang, variant, status, iters, ns_per_iter in rows:
        iters_text = "-" if iters is None else str(iters)
        ns_text = "-" if ns_per_iter is None else f"{ns_per_iter:.1f}"
        print(
            f"{bench:<16} {lang:<10} {variant_label(variant):<18} "
            f"{status:<8} {iters_text:>12} {ns_text:>12}"
        )
    for detail in details:
        print(f"\n{detail}")

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(
                {
                    "rows": [
                        {
                            "bench": bench,
                            "lang": lang,
                            "variant": variant_label(variant),
                            "status": status,
                            "iters": iters,
                            "ns_per_iter": ns_per_iter,
                        }
                        for bench, lang, variant, status, iters, ns_per_iter
                        in rows
                    ],
                    "details": details,
                },
                indent=2,
            )
            + "\n"
        )

    if not rows:
        print("no implementations for selected benchmarks/languages", file=sys.stderr)
        return 1
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "list", help="list benchmarks and implemented languages"
    ).set_defaults(func=cmd_list)

    for name, func, help_text in (
        ("setup", cmd_setup, "fetch dependencies with native package managers"),
        ("build", cmd_build, "build selected benchmarks"),
        ("run", cmd_run, "build, calibrate, run, and check selected benchmarks"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("benches", nargs="*", metavar="BENCH")
        p.add_argument(
            "--lang",
            nargs="+",
            choices=LANGS,
            default=list(LANGS),
            metavar="LANG",
        )
        if name in ("build", "run"):
            p.add_argument(
                "--variant",
                nargs="+",
                metavar="GLOB",
                help="only run variants matching these glob patterns",
            )
        if name == "run":
            p.add_argument(
                "--target-ms",
                type=int,
                default=TARGET_NS_DEFAULT // 1_000_000,
                metavar="MS",
            )
            p.add_argument(
                "--json",
                type=Path,
                metavar="PATH",
                help="write machine-readable results",
            )
        p.set_defaults(func=func)

    p = sub.add_parser("clean", help="remove build outputs")
    p.add_argument(
        "--lang",
        nargs="+",
        choices=LANGS,
        default=None,
        metavar="LANG",
        help="remove only these language build directories",
    )
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("gen", help="generate committed benchmark sources")
    p.add_argument("suites", nargs="*", metavar="SUITE")
    p.add_argument(
        "--check",
        action="store_true",
        help="check that generated sources are up to date",
    )
    p.set_defaults(func=benchgen.main)

    p = sub.add_parser("disasm", help="build and dump benchmark machine code")
    p.add_argument("benches", nargs="*", metavar="BENCH")
    p.add_argument(
        "--lang",
        nargs="+",
        choices=LANGS,
        default=list(LANGS),
        metavar="LANG",
    )
    p.add_argument(
        "--variant",
        nargs="+",
        metavar="GLOB",
        help="only dump variants matching these glob patterns",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=BUILD / "disasm",
        metavar="DIR",
        help="output directory (default: build/disasm)",
    )
    p.add_argument(
        "--full",
        action="store_true",
        help="dump the whole executable instead of benchmark-owned code",
    )
    p.set_defaults(func=cmd_disasm)

    args = parser.parse_args()
    if getattr(args, "target_ms", 1) <= 0:
        parser.error("--target-ms must be positive")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
