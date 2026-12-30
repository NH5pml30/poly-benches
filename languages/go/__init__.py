from __future__ import annotations

import re
from pathlib import Path

from .._util import sh, sh_output


def setup(support: Path) -> None:
    sh(["go", "mod", "download"], cwd=support)


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    binary_dir = out / "go"
    binary_dir.mkdir(parents=True, exist_ok=True)
    name = f"{bench}-{variant}"
    sh(
        ["go", "build", "-o", binary_dir / name, f"./src/{name}"],
        cwd=root / "benchmarks" / "go",
    )


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [str(out / "go" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    binary = out / "go" / f"{bench}-{variant}"
    cmd = ["go", "tool", "objdump"]
    if not full:
        package = re.escape(f"polybench/src/{bench}-{variant}/")
        cmd.extend(["-s", rf"^(main\.|{package})"])
    cmd.append(str(binary))
    return sh_output(cmd, cwd=root / "benchmarks" / "go")
