"""Read shapes case axes and implementations from the benchmark catalog."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench.py"


class Implementation(NamedTuple):
    lang: str
    toolchain: str | None
    variant: str
    scheme: str
    arrangement: str
    constness: str | None


def load_shapes(benches: list[str]) -> tuple[dict[str, int], list[Implementation]]:
    result = subprocess.run(
        [str(BENCH), "list", "--json"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    catalog = {
        case["id"]: case
        for case in json.loads(result.stdout)["cases"]
        if case["suite"] == "shapes"
    }
    if benches:
        unknown = [bench for bench in benches if bench not in catalog]
        if unknown:
            raise SystemExit(f"unknown shapes benchmark: {', '.join(unknown)}")
    else:
        benches = sorted(
            catalog, key=lambda bench: catalog[bench]["axes"]["alternatives"]
        )
    if not benches:
        raise SystemExit("no shapes benchmarks in the catalog")

    alternatives = {bench: catalog[bench]["axes"]["alternatives"] for bench in benches}
    implementations = dict.fromkeys(
        Implementation(
            implementation["lang"],
            implementation["toolchain"],
            implementation["variant"],
            implementation["axes"]["scheme"],
            implementation["axes"]["arrangement"],
            implementation["axes"].get("constness"),
        )
        for bench in alternatives
        for implementation in catalog[bench]["implementations"]
    )
    return alternatives, list(implementations)


def load_results(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return data["rows"] if isinstance(data, dict) else data
