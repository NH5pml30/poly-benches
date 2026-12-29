"""Measure prepared benchmark commands without consulting the catalog."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from statistics import median

CALIBRATION_NS = 10_000_000
MAX_ITERS = 100_000_000
_TIMING = re.compile(r"^BENCH_NS (\d+) (\d+) (-?\d+)$", re.MULTILINE)


class BenchError(RuntimeError):
    pass


@dataclass(frozen=True)
class Job:
    command: list[str]
    cwd: Path
    stdin: str
    expected: str
    checksum_per_iter: int | None


@dataclass(frozen=True)
class Measurement:
    iterations: int
    ns_per_iter: float
    capped: bool
    samples_ns_per_iter: tuple[float, ...] = ()


def _checked_run(job: Job, iters: int) -> int:
    cmd = [*job.command, str(iters)]
    result = subprocess.run(cmd, cwd=job.cwd, input=job.stdin, capture_output=True, text=True)

    if result.returncode != 0:
        raise BenchError(f"exit {result.returncode}: {' '.join(cmd)}\n{result.stderr.strip()}")
    if result.stdout != job.expected:
        raise BenchError(
            f"stdout mismatch\n--- expected ---\n{job.expected}\n--- actual ---\n{result.stdout}"
        )

    matches = _TIMING.findall(result.stderr)
    if len(matches) != 1:
        raise BenchError(
            f"expected exactly one BENCH_NS line, got {len(matches)}\nstderr:\n{result.stderr.strip()}"
        )

    ns_text, iters_text, checksum_text = matches[0]
    reported_iters = int(iters_text)
    if reported_iters != iters:
        raise BenchError(f"reported iterations {reported_iters} != requested {iters}")
    if job.checksum_per_iter is not None:
        expected_checksum = job.checksum_per_iter * iters
        if int(checksum_text) != expected_checksum:
            raise BenchError(f"timed checksum {checksum_text} != expected {expected_checksum}")
    return int(ns_text)


def measure(job: Job, target_ns: int, *, repeats: int) -> Measurement:
    n = 1
    while True:
        ns = _checked_run(job, n)
        if ns >= CALIBRATION_NS or n == MAX_ITERS:
            break
        n = min(n * 100, MAX_ITERS)
    if not ns:
        raise BenchError("timer reported zero at MAX_ITERS")

    estimate = target_ns * n // ns
    iters = max(1, min(MAX_ITERS, estimate))
    capped = estimate > MAX_ITERS
    _checked_run(job, iters)
    if repeats == 1:
        return Measurement(iters, _checked_run(job, iters) / iters, capped)
    samples = tuple(_checked_run(job, iters) / iters for _ in range(repeats))
    return Measurement(iters, median(samples), capped, samples)
