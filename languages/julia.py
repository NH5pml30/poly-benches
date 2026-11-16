from __future__ import annotations

from pathlib import Path

from ._util import sh

VARIANTS = ("union", "abstract")


def variants(root: Path, bench: str) -> list[str]:
    return list(VARIANTS)


def exists(root: Path, bench: str, variant: str) -> bool:
    return (root / "julia" / f"{bench}-{variant}.jl").is_file()


def setup(root: Path) -> None:
    sh(
        [
            "julia",
            "--startup-file=no",
            f"--project={root / 'julia'}",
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
        f"--project={root / 'julia'}",
        str(root / "julia" / f"{bench}-{variant}.jl"),
    ]
