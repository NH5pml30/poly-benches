from __future__ import annotations

from pathlib import Path

from .._disasm import rust_disasm
from .._util import sh


def setup(support: Path) -> None:
    sh(["cargo", "fetch"], cwd=support)


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    name = f"{bench}-{variant}"
    project = root / "benchmarks" / "rust"
    manifest = project / "targets" / name / "Cargo.toml"
    sh(
        [
            "cargo",
            "build",
            "--release",
            "--bin",
            name,
            "--target-dir",
            out / "rust",
            *(("--manifest-path", manifest) if manifest.is_file() else ()),
        ],
        cwd=project,
    )


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "rust" / "release" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    name = f"{bench}-{variant}"
    crate = name.replace("-", "_")
    return rust_disasm(out / "rust" / "release" / name, crate, full)
