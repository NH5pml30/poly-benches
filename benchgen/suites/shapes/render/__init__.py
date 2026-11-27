from __future__ import annotations

from . import c, cpp, go, julia, ppc, rust

_RENDER = {
    "c": c,
    "cpp": cpp,
    "ppc": ppc,
    "go": go,
    "rust": rust,
    "julia": julia,
}


def variant(lang, scheme, arrangement, kinds):
    return _RENDER[lang].variant(scheme, arrangement, kinds)
