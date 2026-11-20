"""Shared helpers for language adapters."""

from __future__ import annotations

import subprocess
from pathlib import Path


def sh(cmd, cwd: Path, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=cwd, check=True, env=env)


def discovered_variants(directory: Path, bench: str, suffix: str = "") -> list[str]:
    """Variants are the ``{bench}-{variant}{suffix}`` entries in ``directory``.

    The source tree is the only list of variants; adapters must not keep a
    second hand-written copy that can drift from it.
    """
    prefix = f"{bench}-"
    variants = []
    if not directory.is_dir():
        return variants
    for entry in directory.iterdir():
        name = entry.name
        if not name.startswith(prefix) or len(name) == len(prefix):
            continue
        if suffix and not name.endswith(suffix):
            continue
        variants.append(name[len(prefix) : len(name) - len(suffix) if suffix else None])
    return sorted(variants)


def sh_output(cmd, cwd: Path) -> str:
    print("+", " ".join(map(str, cmd)), flush=True)
    result = subprocess.run(
        [str(x) for x in cmd], cwd=cwd, capture_output=True, text=True
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed: {detail}")
    return result.stdout
