from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from ._cmake import build as build_cmake

_ROOT = Path(__file__).resolve().parents[1]


def _compiler() -> Path:
    env = os.environ.get("PPCHIBICC")
    if env:
        path = Path(env)
    else:
        found = shutil.which("ppchibicc")
        path = Path(found) if found else _ROOT.parent / "pp-chibicc" / "bin" / "ppchibicc"
    if not path.is_file():
        raise RuntimeError(
            f"ppchibicc not found: {path}; "
            "set PPCHIBICC to the compiler binary"
        )
    return path.resolve()


def _compiler_and_dir(out: Path) -> tuple[str, Path]:
    compiler = _compiler()
    stat = compiler.stat()
    identity = f"{compiler}:{stat.st_size}:{stat.st_mtime_ns}"
    digest = hashlib.sha1(identity.encode()).hexdigest()[:8]
    return str(compiler), out / "ppc" / digest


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
