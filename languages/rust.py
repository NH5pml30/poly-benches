from __future__ import annotations

from pathlib import Path

from ._disasm import rust_disasm
from ._util import sh

SCHEMES = ("enum", "dyn")
VARIANTS = tuple(f"{scheme}-{tu}" for scheme in SCHEMES for tu in ("same", "split"))


def variants(root: Path, bench: str) -> list[str]:
    return list(VARIANTS)


def exists(root: Path, bench: str, variant: str) -> bool:
    return (root / "rust" / "src" / "bin" / f"{bench}-{variant}.rs").is_file()


def setup(root: Path) -> None:
    sh(["cargo", "fetch"], cwd=root / "rust")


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
        cwd=root / "rust",
    )


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "rust" / "release" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    name = f"{bench}-{variant}"
    crate = name.replace("-", "_")
    extra = ("polybench",) if variant.endswith("-split") else ()
    return rust_disasm(out / "rust" / "release" / name, crate, full, extra)
