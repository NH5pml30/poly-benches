from __future__ import annotations

from pathlib import Path

from ._cmake import build as build_cmake
from ._disasm import native_disasm, object_files
from ._util import discovered_variants


def variants(root: Path, bench: str) -> list[str]:
    return discovered_variants(root / "benchmarks" / "cpp" / "src", bench)


def exists(root: Path, bench: str, variant: str) -> bool:
    source = root / "benchmarks" / "cpp" / "src" / f"{bench}-{variant}"
    return source.is_dir() and any(source.glob("*.cpp"))


def setup(root: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    build_cmake(root / "benchmarks" / "cpp", out / "cpp", f"{bench}-{variant}")


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "cpp" / "bin" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    target = f"{bench}-{variant}"
    build_dir = out / "cpp"
    return native_disasm(
        build_dir / "bin" / target, object_files(build_dir, target), full
    )
