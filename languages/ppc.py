from __future__ import annotations

import hashlib
import os
from pathlib import Path

from ._cmake import build as build_cmake


def _clang() -> str:
    path = Path(os.environ.get("PPC_CLANG", "/mnt/cfi/ppc-build/bin/clang-21"))
    if not path.is_file():
        raise RuntimeError(
            f"PPC_CLANG not found: {path}; "
            "set PPC_CLANG to the PPC clang binary"
        )
    return str(path)


def _compiler_and_dir(out: Path) -> tuple[str, Path]:
    compiler = _clang()
    digest = hashlib.sha1(compiler.encode()).hexdigest()[:8]
    return compiler, out / "ppc" / digest


def exists(root: Path, bench: str) -> bool:
    return any((root / "ppc" / bench).glob("*.ppc"))


def setup(root: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str) -> None:
    compiler, build_dir = _compiler_and_dir(out)
    build_cmake(root / "ppc", build_dir, bench, c_compiler=compiler)


def command(root: Path, out: Path, bench: str) -> list[str]:
    _, build_dir = _compiler_and_dir(out)
    return [str(build_dir / "bin" / bench)]
