"""Read case axes and implementations from the benchmark catalog."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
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


def load_suite(
    suite: str, benches: list[str], target_options: Sequence[str] = ()
) -> dict[str, dict]:
    result = subprocess.run(
        [str(BENCH), "list", "--json", *target_options],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    catalog = {
        case["id"]: case
        for case in json.loads(result.stdout)["cases"]
        if case["suite"] == suite
    }
    unknown = [bench for bench in benches if bench not in catalog]
    if unknown:
        raise SystemExit(f"unknown {suite} benchmark: {', '.join(unknown)}")
    if not catalog:
        raise SystemExit(f"no {suite} benchmarks in the catalog")
    return {bench: catalog[bench] for bench in benches} if benches else catalog


def implementation(metadata: dict) -> Implementation:
    axes = metadata["axes"]
    return Implementation(
        metadata["lang"], metadata["toolchain"], metadata["variant"],
        axes["scheme"], axes["arrangement"], axes.get("constness"),
    )


def load_shapes(benches: list[str]) -> tuple[dict[str, int], list[Implementation]]:
    catalog = load_suite("shapes", benches)
    order = benches or sorted(catalog, key=lambda bench: catalog[bench]["axes"]["alternatives"])
    alternatives = {bench: catalog[bench]["axes"]["alternatives"] for bench in order}
    implementations = dict.fromkeys(
        implementation(metadata)
        for bench in alternatives
        for metadata in catalog[bench]["implementations"]
    )
    return alternatives, list(implementations)


def load_results(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return data["rows"] if isinstance(data, dict) else data
