"""Per-language benchmark measurement blocks."""

from . import c, cpp, go, julia, rust

_MEASURE = {
    "c": c.measure,
    "ppc": c.measure,
    "cpp": cpp.measure,
    "go": go.measure,
    "rust": rust.measure,
    "julia": julia.measure,
}


def measure(lang: str, iters: str, body: str) -> str:
    return _MEASURE[lang](iters, body)
