"""Shared helpers for language adapters."""

from __future__ import annotations

import subprocess
from pathlib import Path


def sh(cmd, cwd: Path, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=cwd, check=True, env=env)


def sh_output(cmd, cwd: Path) -> str:
    print("+", " ".join(map(str, cmd)), flush=True)
    result = subprocess.run(
        [str(x) for x in cmd], cwd=cwd, capture_output=True, text=True
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed: {detail}")
    return result.stdout
