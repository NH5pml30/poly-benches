from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path

from .._cmake import build as build_cmake
from .._disasm import native_disasm, object_files

PROFILES = {"ppc_llvm": "llvm"}

_ROOT = Path(__file__).resolve().parents[2]


def _compiler() -> Path:
    env = os.environ.get("PPCHIBICC")
    if env:
        path = Path(env)
    else:
        found = shutil.which("ppchibicc")
        path = Path(found) if found else _ROOT.parent / "pp-chibicc" / "bin" / "ppchibicc"
    if not path.is_file():
        raise RuntimeError(
            f"ppchibicc not found: {path}; "
            "set PPCHIBICC to the compiler binary"
        )
    return path.resolve()


def _resolve_tool(env_name: str) -> Path | None:
    value = os.environ.get(env_name)
    if not value:
        return None
    path = Path(value)
    if path.is_file():
        return path.resolve()
    found = shutil.which(value)
    if found is not None:
        return Path(found).resolve()
    raise RuntimeError(f"{env_name} points to a missing tool: {value}")


def _llvm_tools() -> tuple[Path, Path]:
    opt = _resolve_tool("PPCHIBICC_LLVM_OPT")
    llc = _resolve_tool("PPCHIBICC_LLVM_LLC")
    if opt is not None and llc is not None:
        return opt, llc

    suffixes = ("",) + tuple(f"-{version}" for version in range(30, 18, -1))
    for suffix in suffixes:
        found_opt = shutil.which(f"opt{suffix}")
        found_llc = shutil.which(f"llc{suffix}")
        if found_opt is not None and found_llc is not None:
            return opt or Path(found_opt).resolve(), llc or Path(found_llc).resolve()

    missing = []
    if opt is None:
        missing.append("opt")
    if llc is None:
        missing.append("llc")
    raise RuntimeError(
        f"LLVM {' and '.join(missing)} not found; "
        "set PPCHIBICC_LLVM_OPT and PPCHIBICC_LLVM_LLC"
    )


def _file_identity(path: Path) -> str:
    stat = path.stat()
    return f"{path}:{stat.st_size}:{stat.st_mtime_ns}"


def _build_profile(out: Path, llvm: bool) -> tuple[str, Path, tuple[Path, Path] | None]:
    compiler = _compiler()
    identity = _file_identity(compiler)
    tools = _llvm_tools() if llvm else None
    if tools is not None:
        opt, llc = tools
        identity = "\0".join((identity, _file_identity(opt), _file_identity(llc)))
    digest = hashlib.sha1(identity.encode()).hexdigest()[:8]
    return str(compiler), out / ("ppc-llvm" if llvm else "ppc") / digest, tools


def setup(support: Path) -> None:
    pass


def build(root: Path, out: Path, bench: str, variant: str, *, llvm: bool = False) -> None:
    compiler, build_dir, tools = _build_profile(out, llvm)
    env = None
    if tools is not None:
        opt, llc = tools
        env = dict(os.environ, PPCHIBICC_LLVM_OPT=str(opt), PPCHIBICC_LLVM_LLC=str(llc))
    build_cmake(
        root / "benchmarks" / "ppc",
        build_dir,
        f"{bench}-{variant}",
        c_compiler=compiler,
        configure_options=(f"-DPOLYBENCH_PPC_LLVM={'ON' if llvm else 'OFF'}",),
        env=env,
    )


def command(
    root: Path, out: Path, bench: str, variant: str, *, llvm: bool = False
) -> list[str]:
    _, build_dir, _ = _build_profile(out, llvm)
    return [str(build_dir / "bin" / f"{bench}-{variant}")]


def disasm(
    root: Path,
    out: Path,
    bench: str,
    variant: str,
    full: bool = False,
    *,
    llvm: bool = False,
) -> str:
    target = f"{bench}-{variant}"
    _, build_dir, _ = _build_profile(out, llvm)
    return native_disasm(
        build_dir / "bin" / target, object_files(build_dir, target), full
    )


