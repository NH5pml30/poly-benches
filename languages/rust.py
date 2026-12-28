from __future__ import annotations

from pathlib import Path

from ._disasm import rust_disasm
from ._util import sh


def setup(support: Path) -> None:
    sh(["cargo", "fetch"], cwd=support / "rust")


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    name = f"{bench}-{variant}"
    sh(
        [
            "cargo",
            "build",
            "--release",
            "--bin",
            name,
            "--target-dir",
            out / "rust",
        ],
        cwd=root / "benchmarks" / "rust",
    )


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "rust" / "release" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    name = f"{bench}-{variant}"
    crate = name.replace("-", "_")
    return rust_disasm(out / "rust" / "release" / name, crate, full)
