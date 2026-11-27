from __future__ import annotations

from pathlib import Path

from ._util import discovered_variants, sh, sh_output


def variants(root: Path, bench: str) -> list[str]:
    return discovered_variants(root / "benchmarks" / "go" / "src", bench)


def exists(root: Path, bench: str, variant: str) -> bool:
    return (
        root / "benchmarks" / "go" / "src" / f"{bench}-{variant}" / "main.go"
    ).is_file()


def setup(root: Path) -> None:
    sh(["go", "mod", "download"], cwd=root / "benchmarks" / "go")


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
        cmd.extend(["-s", r"^main\."])
    cmd.append(str(binary))
    return sh_output(cmd, cwd=root / "go")
