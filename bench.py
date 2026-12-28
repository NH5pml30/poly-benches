#!/usr/bin/env python3
"""Build, calibrate, and run cross-language polymorphism benchmarks."""

from __future__ import annotations

import argparse
import fnmatch
import importlib
import json
import pkgutil
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import languages
import runner
from benchgen import catalog
from benchgen.model import Case, Implementation
from benchgen.workspace import Workspace
from runner import BenchError

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
COMPILED = BUILD / "compiled"
WORK = Workspace(ROOT, BUILD / "workspace")

TARGET_NS_DEFAULT = 1_000_000_000


def load_adapters():
    adapters = {}
    for info in pkgutil.iter_modules(languages.__path__):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"languages.{info.name}")
        for attr in ("setup", "build", "command", "disasm"):
            if not hasattr(module, attr):
                raise RuntimeError(
                    f"language adapter languages/{info.name}.py is missing {attr}()"
                )
        adapters[info.name] = module
    return dict(sorted(adapters.items()))


ADAPTERS = load_adapters()
LANGS = tuple(ADAPTERS)


@lru_cache(maxsize=1)
def cases() -> dict[str, Case]:
    return catalog.load(ROOT)


def pick_benches(names: list[str]) -> list[Case]:
    available = cases()
    unknown = [name for name in names if name not in available]
    if unknown:
        raise BenchError(f"unknown benchmark: {', '.join(unknown)}")
    return [available[name] for name in names] if names else list(available.values())


def selected_variants(
    lang: str, case: Case, patterns: list[str] | None = None
):
    source_lang = "ppc" if lang == "ppc_llvm" else lang
    for impl in case.implementations:
        if impl.lang == source_lang and (
            not patterns or any(fnmatch.fnmatchcase(impl.variant, pattern) for pattern in patterns)
        ):
            yield impl


def build(case: Case, lang: str, impl: Implementation) -> None:
    WORK.materialize(case, impl)
    ADAPTERS[lang].build(WORK.output, COMPILED, case.id, impl.variant)


def implementation_metadata(case: Case, lang: str, impl: Implementation) -> dict:
    return {
        "lang": lang, "variant": impl.variant,
        "axes": dict(case.axes) | dict(impl.axes),
    }


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def cmd_clean(args) -> int:
    if args.lang:
        targets = [COMPILED / lang.replace("_", "-") for lang in args.lang]
    else:
        targets = [BUILD]
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
            print(f"removed {display_path(target)}")
    return 0


def cmd_list(args) -> int:
    if args.json:
        print(json.dumps({"cases": [
            {
                "id": case.id,
                **case.metadata(),
                "implementations": [
                    implementation_metadata(case, lang, impl)
                    for lang in LANGS for impl in selected_variants(lang, case)
                ],
            }
            for case in cases().values()
        ]}, indent=2))
    else:
        print(f"{'bench':<16} {'lang':<6} variants")
        for case in cases().values():
            for lang in LANGS:
                names = " ".join(impl.variant for impl in selected_variants(lang, case))
                if names:
                    print(f"{case.id:<16} {lang:<6} {names}")
    return 0


def cmd_gen(args) -> int:
    available = cases().values()
    unknown = set(args.suites) - {case.suite for case in available}
    if unknown:
        raise BenchError(f"unknown suite: {', '.join(sorted(unknown))}")
    WORK.prepare(available)
    for case in available:
        if not args.suites or case.suite in args.suites:
            WORK.fixtures(case)
            for impl in case.implementations:
                WORK.materialize(case, impl)
    print(f"generated sources and fixtures under {display_path(WORK.output)}")
    return 0


def cmd_setup(args) -> int:
    for lang in args.lang:
        try:
            ADAPTERS[lang].setup(ROOT / "support")
        except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
            print(f"setup {lang} failed: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_build(args) -> int:
    failures = 0
    selected = pick_benches(args.benches)
    WORK.prepare(cases().values())
    for case in selected:
        for lang in args.lang:
            for impl in selected_variants(lang, case, args.variant):
                try:
                    build(case, lang, impl)
                except (
                    OSError,
                    subprocess.CalledProcessError,
                    RuntimeError,
                ) as exc:
                    print(
                        f"{case.id}/{lang}[{impl.variant}]: {exc}",
                        file=sys.stderr,
                    )
                    failures += 1
    return failures


def cmd_disasm(args) -> int:
    rows = []
    details = []
    failures = 0

    selected = pick_benches(args.benches)
    WORK.prepare(cases().values())
    for case in selected:
        for lang in args.lang:
            for impl in selected_variants(lang, case, args.variant):
                label = f"{case.id}/{lang}[{impl.variant}]"
                dest = args.out / case.id / f"{lang}-{impl.variant}.asm"
                try:
                    build(case, lang, impl)
                    if lang == "julia":
                        WORK.fixtures(case)
                    text = ADAPTERS[lang].disasm(
                        WORK.output, COMPILED, case.id, impl.variant, args.full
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
                ) as exc:
                    rows.append((case.id, lang, impl.variant, "error", ""))
                    details.append(f"{label}: {exc}")
                    failures += 1
                    continue

                rows.append(
                    (case.id, lang, impl.variant, "ok", display_path(dest))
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
            f"{bench:<16} {lang:<6} {variant:<18} "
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

    selected = pick_benches(args.benches)
    WORK.prepare(cases().values())
    for case in selected:
        try:
            stdin, expected = WORK.fixtures(case)
        except (OSError, RuntimeError) as exc:
            print(f"{case.id}: {exc}", file=sys.stderr)
            failures += 1
            continue

        for lang in args.lang:
            for impl in selected_variants(lang, case, args.variant):
                label = f"{case.id}/{lang}[{impl.variant}]"
                metadata = {"bench": case.id, "suite": case.suite, **implementation_metadata(case, lang, impl)}
                try:
                    build(case, lang, impl)
                    cmd = ADAPTERS[lang].command(WORK.output, COMPILED, case.id, impl.variant)
                    job = runner.Job(cmd, ROOT, stdin, expected, case.checksum_per_iter)
                    measurement = runner.measure(job, target_ns)
                except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
                    rows.append({**metadata, "status": "error", "iters": None, "ns_per_iter": None})
                    details.append(f"{label}: {exc}")
                    failures += 1
                    continue

                rows.append({
                    **metadata, "status": "ok", "iters": measurement.iterations,
                    "ns_per_iter": measurement.ns_per_iter,
                })
                if measurement.capped:
                    details.append(
                        f"{label}: iteration cap {runner.MAX_ITERS} reached; "
                        "target duration not reached"
                    )

    print()
    print(
        f"{'bench':<16} {'lang':<10} {'variant':<18} {'status':<8} "
        f"{'iters':>12} {'ns/iter':>12}"
    )
    for row in rows:
        iters_text = "-" if row["iters"] is None else str(row["iters"])
        ns_text = "-" if row["ns_per_iter"] is None else f"{row['ns_per_iter']:.1f}"
        print(
            f"{row['bench']:<16} {row['lang']:<10} {row['variant']:<18} "
            f"{row['status']:<8} {iters_text:>12} {ns_text:>12}"
        )
    for detail in details:
        print(f"\n{detail}")

    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(
                {
                    "rows": rows,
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

    p = sub.add_parser("list", help="list benchmarks and implemented languages")
    p.add_argument("--json", action="store_true", help="print the case catalog as JSON")
    p.set_defaults(func=cmd_list)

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

    p = sub.add_parser("gen", help="materialize sources and fixtures in the build workspace")
    p.add_argument("suites", nargs="*", metavar="SUITE")
    p.set_defaults(func=cmd_gen)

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
    try:
        return args.func(args)
    except (OSError, RuntimeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
