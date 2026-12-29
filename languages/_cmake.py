"""CMake helper shared by C, C++, and PPC adapters."""

from __future__ import annotations

from pathlib import Path

from ._util import sh

_configured: set[tuple[Path, Path, str | None, tuple[str, ...]]] = set()


def build(
    source: Path,
    out: Path,
    bench: str,
    c_compiler: str | None = None,
    *,
    configure_options: tuple[str, ...] = (),
    env: dict[str, str] | None = None,
) -> None:
    key = (source.resolve(), out.resolve(), c_compiler, configure_options)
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
        cmd.extend(configure_options)
        sh(cmd, cwd=source, env=env)
        _configured.add(key)
    sh(["cmake", "--build", out, "--target", bench], cwd=source, env=env)
