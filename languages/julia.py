from __future__ import annotations

import os
import subprocess
from pathlib import Path

from ._util import discovered_variants, sh


def variants(root: Path, bench: str) -> list[str]:
    return discovered_variants(
        root / "benchmarks" / "julia" / "src", bench, ".jl"
    )


def exists(root: Path, bench: str, variant: str) -> bool:
    return (
        root / "benchmarks" / "julia" / "src" / f"{bench}-{variant}.jl"
    ).is_file()


def setup(root: Path) -> None:
    sh(
        [
            "julia",
            "--startup-file=no",
            f"--project={root / 'benchmarks' / 'julia'}",
            "-e",
            "using Pkg; Pkg.instantiate()",
        ],
        cwd=root,
    )


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    pass


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    return [
        "julia",
        "--startup-file=no",
        f"--project={root / 'benchmarks' / 'julia'}",
        str(
            root
            / "benchmarks"
            / "julia"
            / "src"
            / f"{bench}-{variant}.jl"
        ),
    ]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    if full:
        raise RuntimeError(
            "--full is not supported for Julia: the dump is function-scoped"
        )
    dest = out / "julia" / f"{bench}-{variant}.native.asm"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.unlink(missing_ok=True)

    cmd = command(root, out, bench, variant) + ["1"]
    stdin = (root / "data" / bench / "input.txt").read_text()
    env = dict(os.environ, POLYBENCH_DISASM_OUT=str(dest))
    print("+", " ".join(cmd), flush=True)
    result = subprocess.run(
        cmd, cwd=root, input=stdin, capture_output=True, text=True, env=env
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(cmd)} failed: {detail}")
    if not dest.is_file():
        raise RuntimeError(f"Julia wrote no native dump to {dest}")
    return dest.read_text()
