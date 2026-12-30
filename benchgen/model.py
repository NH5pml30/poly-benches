"""The catalog contract: suites return cases, independent of how they are produced."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Implementation:
    lang: str
    variant: str
    files: Mapping[str, str]  # output filename -> suite-relative source or template
    axes: Mapping[str, object] = field(default_factory=dict)  # implementation-local coordinates
    context: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Case:
    id: str
    suite: str
    root: Path  # template loader root and base for authored files
    implementations: tuple[Implementation, ...]
    axes: Mapping[str, object] = field(default_factory=dict)
    context: Mapping[str, object] = field(default_factory=dict)
    stdin: str | Path = ""
    expected: str | Path = ""
    checksum_per_iter: int | None = None

    def metadata(self) -> dict:
        return {"suite": self.suite, "axes": dict(self.axes)}

    def target_name(self, implementation: Implementation) -> str:
        return f"{self.id}-{implementation.variant}"

    def template_context(self, implementation: Implementation | None = None) -> dict:
        if implementation is None:
            return {**self.context, "axes": self.axes}
        return {
            **self.context, **implementation.context,
            "axes": {**self.axes, **implementation.axes},
            "language": implementation.lang,
            "target": self.target_name(implementation),
        }
