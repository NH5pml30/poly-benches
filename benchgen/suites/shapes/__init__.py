from __future__ import annotations

from pathlib import Path

from benchgen import File, Suite

from . import config, render


def plan(_root: Path):
    for count in config.COUNTS:
        bench = config.bench_name(count)
        kinds = config.kinds(count)
        for lang, entries in config.SCHEMES.items():
            for scheme, arrangements in entries:
                for arrangement in arrangements or ("",):
                    variant = (
                        f"{scheme}-{arrangement}" if arrangement else scheme
                    )
                    for name, text in render.variant(
                        lang, scheme, arrangement, kinds
                    ):
                        if lang == "rust":
                            path = (
                                f"benchmarks/rust/src/bin/{bench}-{variant}.rs"
                            )
                        elif lang == "julia":
                            path = (
                                f"benchmarks/julia/src/{bench}-{variant}.jl"
                            )
                        else:
                            path = f"{config.SRC[lang]}/{bench}-{variant}/{name}"
                        yield File(path, text)
        yield File(f"data/{bench}/input.txt", config.input_text(count))
        yield File(f"data/{bench}/expected.txt", config.expected_text(count))


SUITE = Suite("shapes", plan)
