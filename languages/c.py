from __future__ import annotations

from pathlib import Path

from ._cmake import build as build_cmake

VARIANTS = ("switch", "vtable")


def variants(root: Path, bench: str) -> list[str]:
    return list(VARIANTS)


def exists(root: Path, bench: str, variant: str) -> bool:
    source = root / "c" / f"{bench}-{variant}"
    return source.is_dir() and any(source.glob("*.c"))


def setup(root: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    build_cmake(root / "c", out / "c", f"{bench}-{variant}")


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "c" / "bin" / f"{bench}-{variant}")]
