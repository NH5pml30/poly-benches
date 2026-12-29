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
from types import ModuleType
from typing import NamedTuple

import languages
import runner
from benchgen import catalog
from benchgen.model import Case, Implementation
from benchgen.workspace import Workspace
from runner import BenchError

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"

TARGET_NS_DEFAULT = 1_000_000_000


def load_adapters() -> dict[str, ModuleType]:
    adapters = {}
    for info in pkgutil.iter_modules(languages.__path__):
        if not info.ispkg or info.name.startswith("_"):
            continue
        module = importlib.import_module(f"languages.{info.name}")
        for attr in ("setup", "build", "command", "disasm"):
            if not hasattr(module, attr):
                raise RuntimeError(f"language adapter {module.__name__} is missing {attr}()")
        toolchains = getattr(module, "TOOLCHAINS", {})
        if toolchains and getattr(module, "DEFAULT_TOOLCHAIN", None) not in toolchains:
            raise RuntimeError(f"language adapter {module.__name__} needs a registered default toolchain")
        adapters[info.name] = module
    return dict(sorted(adapters.items()))


ADAPTERS = load_adapters()
LANGS = tuple(ADAPTERS)


class Target(NamedTuple):
    lang: str
    toolchain: str | None

    @property
    def directory(self) -> Path:
        return Path(self.lang, self.toolchain) if self.toolchain else Path(self.lang)

    def call(self, name: str, *args):
        method = getattr(ADAPTERS[self.lang], name)
        if self.toolchain is None:
            return method(*args)
        return method(*args, toolchain=self.toolchain)


def select_targets(langs, requested) -> list[Target]:
    requested = tuple(dict.fromkeys(requested or ()))
    unmatched = set(requested)
    targets = []
    for lang in langs:
        adapter = ADAPTERS[lang]
        available = getattr(adapter, "TOOLCHAINS", {})
        names = [name for name in requested if name in available]
        if names:
            unmatched.difference_update(names)
            targets.extend(Target(lang, name) for name in names)
        else:
            targets.append(Target(lang, getattr(adapter, "DEFAULT_TOOLCHAIN", None)))
    if unmatched:
        raise BenchError(f"unknown toolchain for selected languages: {', '.join(sorted(unmatched))}")
    return targets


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
    for impl in case.implementations:
        if impl.lang == lang and (
            not patterns or any(fnmatch.fnmatchcase(impl.variant, pattern) for pattern in patterns)
        ):
            yield impl


class BuildTree:
    def __init__(self, path: Path):
        path = path.resolve()
        self.compiled = path / "compiled"
        self.workspace = Workspace(ROOT, path / "workspace")

    def invocation_path(self, case: Case, target: Target, impl: Implementation) -> Path:
        return self.compiled / target.directory / "invocations" / case.id / f"{impl.variant}.json"


Selection = list[tuple[Case, list[tuple[Target, Implementation]]]]


def select(args) -> Selection:
    targets_by_lang: dict[str, list[Target]] = {}
    for target in select_targets(args.lang, args.toolchain):
        targets_by_lang.setdefault(target.lang, []).append(target)
    selected = []
    for case in pick_benches(args.benches):
        implementations = [
            (target, impl)
            for lang, targets in targets_by_lang.items()
            for impl in selected_variants(lang, case, args.variant)
            for target in targets
        ]
        if implementations:
            selected.append((case, implementations))
    if not selected:
        raise BenchError("no implementations for selected benchmarks/languages")
    return selected


def build(tree: BuildTree, case: Case, target: Target, impl: Implementation) -> None:
    tree.workspace.materialize(case, impl)
    target.call("build", tree.workspace.output, tree.compiled, case.id, impl.variant)


def build_all(tree: BuildTree, selected: Selection) -> None:
    tree.workspace.prepare(cases().values())
    for case, implementations in selected:
        tree.workspace.fixtures(case)
        for target, impl in implementations:
            path = tree.invocation_path(case, target, impl)
            try:
                path.unlink(missing_ok=True)
                build(tree, case, target, impl)
                command = target.call(
                    "command", tree.workspace.output, tree.compiled, case.id, impl.variant
                )
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({
                    "command": command, "checksum_per_iter": case.checksum_per_iter,
                }))
            except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
                raise BenchError(
                    f"{case.id}/{target.directory}[{impl.variant}]: build failed: {exc}"
                ) from exc


def prepared_jobs(tree: BuildTree, selected: Selection):
    jobs = []
    rebuild = "run ./bench.py build with the same selection and --build-root"
    for case, implementations in selected:
        try:
            stdin, expected = tree.workspace.prepared_fixtures(case)
        except OSError as exc:
            raise BenchError(f"{case.id}: prepared fixtures unavailable: {exc}; {rebuild}") from exc
        for target, impl in implementations:
            label = f"{case.id}/{target.directory}[{impl.variant}]"
            try:
                invocation = json.loads(tree.invocation_path(case, target, impl).read_text())
                command = invocation["command"]
                if shutil.which(command[0]) is None:
                    raise BenchError(f"benchmark executable not found: {command[0]}")
                tree.workspace.require_sources(case, impl)
            except (OSError, ValueError, RuntimeError) as exc:
                raise BenchError(f"{label}: not prepared: {exc}; {rebuild}") from exc
            job = runner.Job(command, ROOT, stdin, expected, invocation["checksum_per_iter"])
            metadata = {"bench": case.id, "suite": case.suite, **implementation_metadata(case, target, impl)}
            jobs.append((label, metadata, job))
    return jobs


def implementation_metadata(case: Case, target: Target, impl: Implementation) -> dict:
    return {
        "lang": target.lang, "toolchain": target.toolchain, "variant": impl.variant,
        "axes": dict(case.axes) | dict(impl.axes),
    }


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def cmd_clean(args) -> int:
    compiled = BUILD / "compiled"
    if args.toolchain:
        targets = [
            compiled / target.directory
            for target in select_targets(args.lang or LANGS, args.toolchain)
            if target.toolchain in args.toolchain
        ]
    elif args.lang:
        targets = [compiled / lang for lang in args.lang]
    else:
        targets = [BUILD]
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
            print(f"removed {display_path(target)}")
    return 0


def cmd_list(args) -> int:
    if args.toolchain:
        targets = select_targets(args.lang, args.toolchain)
    else:
        targets = [
            Target(lang, toolchain)
            for lang in args.lang
            for toolchain in getattr(ADAPTERS[lang], "TOOLCHAINS", ()) or (None,)
        ]
    if args.json:
        print(json.dumps({"cases": [
            {
                "id": case.id,
                **case.metadata(),
                "implementations": [
                    implementation_metadata(case, target, impl)
                    for target in targets for impl in selected_variants(target.lang, case)
                ],
            }
            for case in cases().values()
        ]}, indent=2))
    else:
        print(f"{'bench':<16} {'lang':<6} {'toolchain':<18} variants")
        for case in cases().values():
            for target in targets:
                names = " ".join(impl.variant for impl in selected_variants(target.lang, case))
                if names:
                    print(f"{case.id:<16} {target.lang:<6} {target.toolchain or '-':<18} {names}")
    return 0


def cmd_gen(args) -> int:
    available = cases().values()
    unknown = set(args.suites) - {case.suite for case in available}
    if unknown:
        raise BenchError(f"unknown suite: {', '.join(sorted(unknown))}")
    workspace = Workspace(ROOT, BUILD / "workspace")
    workspace.prepare(available)
    for case in available:
        if not args.suites or case.suite in args.suites:
            workspace.fixtures(case)
            for impl in case.implementations:
                workspace.materialize(case, impl)
    print(f"generated sources and fixtures under {display_path(workspace.output)}")
    return 0


def cmd_setup(args) -> int:
    for target in select_targets(args.lang, args.toolchain):
        try:
            target.call("setup", ROOT / "languages" / target.lang / "support")
        except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
            print(f"setup {target.directory} failed: {exc}", file=sys.stderr)
            return 1
    return 0


def cmd_build(args) -> int:
    build_all(BuildTree(args.build_root), select(args))
    return 0


def cmd_disasm(args) -> int:
    rows = []
    details = []
    failures = 0

    selected = select(args)
    tree = BuildTree(args.build_root)
    tree.workspace.prepare(cases().values())
    for case, implementations in selected:
        for target, impl in implementations:
            label = f"{case.id}/{target.directory}[{impl.variant}]"
            name = "-".join(target.directory.parts)
            dest = args.out / case.id / f"{name}-{impl.variant}.asm"
            try:
                build(tree, case, target, impl)
                if target.lang == "julia":
                    tree.workspace.fixtures(case)
                text = target.call(
                    "disasm", tree.workspace.output, tree.compiled, case.id, impl.variant, args.full
                )
                if not text.strip():
                    raise BenchError("empty disassembly")
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not text.endswith("\n"):
                    text += "\n"
                dest.write_text(text)
            except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
                rows.append((case.id, target, impl.variant, "error", ""))
                details.append(f"{label}: {exc}")
                failures += 1
                continue

            rows.append((case.id, target, impl.variant, "ok", display_path(dest)))

    print()
    print(f"{'bench':<16} {'lang':<6} {'toolchain':<18} {'variant':<18} {'status':<8} path")
    for bench, target, variant, status, path in rows:
        print(
            f"{bench:<16} {target.lang:<6} {target.toolchain or '-':<18} {variant:<18} "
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

    selected = select(args)
    tree = BuildTree(args.build_root)
    if not args.no_build:
        build_all(tree, selected)
    jobs = prepared_jobs(tree, selected)

    suffix = f" ({args.repeats} samples each)" if args.repeats > 1 else ""
    print(f"Measuring {len(jobs)} benchmark variants{suffix}", flush=True)
    for label, metadata, job in jobs:
        try:
            measurement = runner.measure(job, target_ns, repeats=args.repeats)
        except (OSError, RuntimeError) as exc:
            rows.append({**metadata, "status": "error", "iters": None, "ns_per_iter": None})
            details.append(f"{label}: {exc}")
            failures += 1
            continue

        row = {
            **metadata, "status": "ok", "iters": measurement.iterations,
            "ns_per_iter": measurement.ns_per_iter,
        }
        if measurement.samples_ns_per_iter:
            row["samples_ns_per_iter"] = measurement.samples_ns_per_iter
        rows.append(row)
        if measurement.capped:
            details.append(
                f"{label}: iteration cap {runner.MAX_ITERS} reached; "
                "target duration not reached"
            )

    print()
    print(
        f"{'bench':<16} {'lang':<6} {'toolchain':<18} {'variant':<18} {'status':<8} "
        f"{'iters':>12} {'ns/iter':>12}"
    )
    for row in rows:
        iters_text = "-" if row["iters"] is None else str(row["iters"])
        ns_text = "-" if row["ns_per_iter"] is None else f"{row['ns_per_iter']:.1f}"
        print(
            f"{row['bench']:<16} {row['lang']:<6} {row['toolchain'] or '-':<18} "
            f"{row['variant']:<18} "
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

    return failures


def add_build_root(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--build-root", type=Path, default=BUILD, metavar="DIR",
        help="use this workspace and artifact tree (default: build/)",
    )


def add_target_options(parser: argparse.ArgumentParser, default_langs=LANGS) -> None:
    parser.add_argument("--lang", nargs="+", choices=LANGS, default=default_langs, metavar="LANG")
    parser.add_argument(
        "--toolchain", nargs="+", metavar="NAME",
        help="select toolchains for the chosen languages (see list)",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="list benchmarks, languages, and toolchains")
    add_target_options(p)
    p.add_argument("--json", action="store_true", help="print the case catalog as JSON")
    p.set_defaults(func=cmd_list)

    for name, func, help_text in (
        ("setup", cmd_setup, "fetch dependencies with native package managers"),
        ("build", cmd_build, "build selected benchmarks"),
        ("run", cmd_run, "build, calibrate, run, and check selected benchmarks"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("benches", nargs="*", metavar="BENCH")
        add_target_options(p)
        if name in ("build", "run"):
            add_build_root(p)
            p.add_argument(
                "--variant",
                nargs="+",
                metavar="GLOB",
                help="only run variants matching these glob patterns",
            )
        if name == "run":
            p.add_argument(
                "--no-build",
                action="store_true",
                help="measure only previously built variants from the selected build root",
            )
            p.add_argument(
                "--target-ms",
                type=int,
                default=TARGET_NS_DEFAULT // 1_000_000,
                metavar="MS",
                help="target duration per measured sample",
            )
            p.add_argument(
                "--repeats",
                type=int,
                default=1,
                metavar="N",
                help="take N samples per variant and report the median (default: 1)",
            )
            p.add_argument(
                "--json",
                type=Path,
                metavar="PATH",
                help="write machine-readable results",
            )
        p.set_defaults(func=func)

    p = sub.add_parser("clean", help="remove build outputs")
    add_target_options(p, default_langs=None)
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("gen", help="materialize sources and fixtures in the build workspace")
    p.add_argument("suites", nargs="*", metavar="SUITE")
    p.set_defaults(func=cmd_gen)

    p = sub.add_parser("disasm", help="build and dump benchmark machine code")
    add_build_root(p)
    p.add_argument("benches", nargs="*", metavar="BENCH")
    add_target_options(p)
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
    if getattr(args, "repeats", 1) <= 0:
        parser.error("--repeats must be positive")
    try:
        return args.func(args)
    except (OSError, RuntimeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
