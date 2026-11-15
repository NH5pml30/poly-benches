from __future__ import annotations

from pathlib import Path

from ._util import sh


def exists(root: Path, bench: str) -> bool:
    return (root / "go" / "cmd" / bench / "main.go").is_file()


def setup(root: Path) -> None:
    sh(["go", "mod", "download"], cwd=root / "go")


def build(root: Path, out: Path, bench: str) -> None:
    binary_dir = out / "go"
    binary_dir.mkdir(parents=True, exist_ok=True)
    sh(
        ["go", "build", "-o", binary_dir / bench, f"./cmd/{bench}"],
        cwd=root / "go",
    )


def command(root: Path, out: Path, bench: str) -> list[str]:
    return [str(out / "go" / bench)]
