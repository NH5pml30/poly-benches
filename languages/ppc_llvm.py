"""PPC sources built through ppchibicc's experimental LLVM backend."""

from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from ._disasm import native_disasm
from ._util import sh
from .ppc import VARIANTS as PPC_VARIANTS
from .ppc import _compiler

VARIANTS = PPC_VARIANTS
_OPT = "-O2"


def _resolve_tool(env_name: str) -> str | None:
    value = os.environ.get(env_name)
    if not value:
        return None
    path = Path(value)
    if path.is_file():
        return str(path.resolve())
    found = shutil.which(value)
    if found is not None:
        return found
    raise RuntimeError(f"{env_name} points to a missing tool: {value}")


def _llvm_tools() -> tuple[str, str]:
    opt = _resolve_tool("PPCHIBICC_LLVM_OPT")
    llc = _resolve_tool("PPCHIBICC_LLVM_LLC")
    if opt is not None and llc is not None:
        return opt, llc

    suffixes = ("",) + tuple(f"-{version}" for version in range(30, 18, -1))
    for suffix in suffixes:
        found_opt = shutil.which(f"opt{suffix}")
        found_llc = shutil.which(f"llc{suffix}")
        if found_opt is not None and found_llc is not None:
            return opt or found_opt, llc or found_llc

    missing = []
    if opt is None:
        missing.append("opt")
    if llc is None:
        missing.append("llc")
    raise RuntimeError(
        f"LLVM {' and '.join(missing)} not found; "
        "set PPCHIBICC_LLVM_OPT and PPCHIBICC_LLVM_LLC"
    )


def _build_dir(out: Path) -> tuple[Path, Path, str, str]:
    compiler = _compiler()
    opt, llc = _llvm_tools()
    stat = compiler.stat()
    identity = (
        f"{compiler}:{stat.st_size}:{stat.st_mtime_ns}:"
        f"{opt}:{llc}:{_OPT}"
    )
    digest = hashlib.sha1(identity.encode()).hexdigest()[:8]
    return out / "ppc-llvm" / digest, compiler, opt, llc


def variants(root: Path, bench: str) -> list[str]:
    return list(PPC_VARIANTS)


def exists(root: Path, bench: str, variant: str) -> bool:
    source = root / "ppc" / f"{bench}-{variant}"
    return source.is_dir() and any(source.glob("*.ppc"))


def setup(root: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str, variant: str) -> None:
    target = f"{bench}-{variant}"
    source_dir = root / "ppc" / target
    sources = sorted(source_dir.glob("*.ppc"))
    if not sources:
        raise RuntimeError(f"no .ppc sources in {source_dir}")

    build_dir, compiler, opt, llc = _build_dir(out)
    target_dir = build_dir / target
    obj_dir = target_dir / "obj"
    bin_dir = build_dir / "bin"
    obj_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)

    env = dict(
        os.environ,
        PPCHIBICC_LLVM_OPT=opt,
        PPCHIBICC_LLVM_LLC=llc,
    )
    flags = [
        "--backend=llvm",
        _OPT,
        "-DPOLYBENCH_NO_VOLATILE",
        f"-I{root / 'common'}",
        f"-I{source_dir}",
    ]

    objects = []
    for source in sources:
        obj = obj_dir / f"{source.stem}.o"
        sh(
            [compiler, *flags, "-c", "-o", obj, source],
            cwd=root,
            env=env,
        )
        objects.append(obj)

    sh(
        [compiler, "--backend=llvm", _OPT, "-o", bin_dir / target, *objects],
        cwd=root,
        env=env,
    )


def command(root: Path, out: Path, bench: str, variant: str) -> list[str]:
    build_dir, _, _, _ = _build_dir(out)
    return [str(build_dir / "bin" / f"{bench}-{variant}")]


def disasm(
    root: Path, out: Path, bench: str, variant: str, full: bool = False
) -> str:
    target = f"{bench}-{variant}"
    build_dir, _, _, _ = _build_dir(out)
    objects = sorted((build_dir / target / "obj").glob("*.o"))
    if not objects:
        raise RuntimeError(f"no LLVM-generated objects for {target}")
    return native_disasm(build_dir / "bin" / target, objects, full)
