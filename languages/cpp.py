from __future__ import annotations

from pathlib import Path

from ._cmake import build as build_cmake


def exists(root: Path, bench: str) -> bool:
    return any((root / "cpp" / bench).glob("*.cpp"))


def setup(root: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str) -> None:
    build_cmake(root / "cpp", out / "cpp", bench)


def command(root: Path, out: Path, bench: str) -> list[str]:
    return [str(out / "cpp" / "bin" / bench)]
