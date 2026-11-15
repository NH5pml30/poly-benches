"""Shared helpers for language adapters."""

from __future__ import annotations

import subprocess
from pathlib import Path


def sh(cmd, cwd: Path) -> None:
    print("+", " ".join(map(str, cmd)), flush=True)
    subprocess.run([str(x) for x in cmd], cwd=cwd, check=True)
