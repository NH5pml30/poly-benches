from __future__ import annotations

from pathlib import Path

from ._util import sh


def exists(root: Path, bench: str) -> bool:
    return (root / "rust" / "src" / "bin" / f"{bench}.rs").is_file()


def setup(root: Path) -> None:
    sh(["cargo", "fetch"], cwd=root / "rust")


def build(root: Path, out: Path, bench: str) -> None:
    sh(
        [
            "cargo",
            "build",
            "--release",
            "--bin",
            bench,
            "--target-dir",
            out / "rust",
        ],
        cwd=root / "rust",
    )


def command(root: Path, out: Path, bench: str) -> list[str]:
    return [str(out / "rust" / "release" / bench)]
