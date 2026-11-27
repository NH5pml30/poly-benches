"""Generate committed benchmark sources from suite definitions."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
SUITE_DIR = Path(__file__).parent / "suites"


@dataclass(frozen=True)
class File:
    path: str
    text: str


@dataclass(frozen=True)
class Suite:
    name: str
    plan: Callable[[Path], Iterable[File]]


def discover() -> dict[str, Suite]:
    found: dict[str, Suite] = {}
    for entry in sorted(SUITE_DIR.iterdir()):
        if entry.name.startswith("_") or not entry.is_dir():
            continue
        if not (entry / "__init__.py").is_file():
            continue
        module = importlib.import_module(f"benchgen.suites.{entry.name}")
        found[module.SUITE.name] = module.SUITE
    return found


def planned(names: list[str] | None) -> list[File]:
    suites = discover()
    if names:
        missing = [name for name in names if name not in suites]
        if missing:
            raise SystemExit(f"unknown suite: {', '.join(missing)}")
        selected = [suites[name] for name in names]
    else:
        selected = list(suites.values())

    out: list[File] = []
    seen: set[str] = set()
    for suite in selected:
        for file in suite.plan(ROOT):
            if file.path in seen:
                raise SystemExit(f"duplicate generated path: {file.path}")
            seen.add(file.path)
            out.append(file)
    return sorted(out, key=lambda file: file.path)


def check(files: list[File]) -> int:
    bad = 0
    for file in files:
        path = ROOT / file.path
        actual = path.read_text() if path.is_file() else None
        if actual == file.text:
            continue
        print(("changed" if actual is not None else "missing") + f": {file.path}")
        bad += 1
    if bad:
        print(f"{bad} generated file(s) out of date; run ./bench.py gen")
        return 1
    return 0


def write(files: list[File]) -> int:
    for file in files:
        path = ROOT / file.path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(file.text)
    print(f"generated {len(files)} file(s)")
    return 0


def main(args) -> int:
    files = planned(args.suites or None)
    return check(files) if args.check else write(files)

