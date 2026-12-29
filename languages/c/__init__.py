from __future__ import annotations

from pathlib import Path

from .._cmake import build as build_cmake
from .._disasm import native_disasm, object_files


def setup(support: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    build_cmake(root / "benchmarks" / "c", out / "c", f"{bench}-{variant}")


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "c" / "bin" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    target = f"{bench}-{variant}"
    build_dir = out / "c"
    return native_disasm(
        build_dir / "bin" / target, object_files(build_dir, target), full
    )
