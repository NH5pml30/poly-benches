"""CMake helper shared by C, C++, and PPC adapters."""

from __future__ import annotations

from pathlib import Path

from ._util import sh

_configured: set[tuple[Path, str | None]] = set()


def build(source: Path, out: Path, bench: str, c_compiler: str | None = None) -> None:
    key = (source.resolve(), c_compiler)
    if key not in _configured:
        cmd = [
            "cmake",
            "-S",
            source,
            "-B",
            out,
            "-G",
            "Ninja",
            "-DCMAKE_BUILD_TYPE=Release",
        ]
        if c_compiler is not None:
            cmd.append(f"-DCMAKE_C_COMPILER={c_compiler}")
        sh(cmd, cwd=source)
        _configured.add(key)
    sh(["cmake", "--build", out, "--target", bench], cwd=source)
