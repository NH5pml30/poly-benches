from __future__ import annotations

import hashlib
import os
import shlex
import shutil
from pathlib import Path
from typing import NamedTuple

from .._cmake import build as build_cmake
from .._disasm import native_disasm, object_files

DEFAULT_TOOLCHAIN = "ppchibicc-native"

_ROOT = Path(__file__).resolve().parents[2]


class _Configuration(NamedTuple):
    compiler: Path
    configure_options: tuple[str, ...]
    tools: tuple[Path, ...] = ()
    env: dict[str, str] | None = None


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


def _fork_tool(env_name: str, default: Path, label: str) -> Path:
    value = os.environ.get(env_name)
    path = Path(value) if value else default
    if value and not os.path.dirname(value) and not path.is_file():
        found = shutil.which(value)
        if found is not None:
            path = Path(found)
    if not path.is_file() or not os.access(path, os.X_OK):
        raise RuntimeError(
            f"fork {label} not found or not executable: {path}; "
            f"set {env_name} to the fork {label} executable (path or command name)"
        )
    # Keep the invocation name: the usual ld.lld symlink points to the lld
    # dispatcher, which selects its ELF mode from argv[0].
    return path.absolute()


def _clang_tools() -> tuple[Path, Path]:
    compiler = _fork_tool(
        "PPC_CLANG", _ROOT.parent / "llvm-project" / "build" / "bin" / "clang", "Clang"
    )
    linker = _fork_tool("PPC_CLANG_LLD", compiler.with_name("ld.lld"), "ld.lld")
    return compiler, linker


def _resolve_native() -> _Configuration:
    return _Configuration(_compiler(), ("-DPOLYBENCH_PPC_LLVM=OFF",))


def _resolve_llvm() -> _Configuration:
    compiler = _compiler()
    opt, llc = _llvm_tools()
    return _Configuration(
        compiler,
        ("-DPOLYBENCH_PPC_LLVM=ON",),
        tools=(opt, llc),
        env={"PPCHIBICC_LLVM_OPT": str(opt), "PPCHIBICC_LLVM_LLC": str(llc)},
    )


def _resolve_clang() -> _Configuration:
    compiler, linker = _clang_tools()
    # Apply the linker choice to CMake's compiler probes as well as targets.
    ld_flag = shlex.quote(f"--ld-path={linker}")
    return _Configuration(
        compiler,
        ("-DPOLYBENCH_PPC_LLVM=OFF", f"-DCMAKE_EXE_LINKER_FLAGS={ld_flag}"),
        tools=(linker,),
    )


TOOLCHAINS = {
    DEFAULT_TOOLCHAIN: _resolve_native,
    "ppchibicc-llvm": _resolve_llvm,
    "ppclang": _resolve_clang,
}


def _file_identity(path: Path) -> str:
    stat = path.stat()
    return f"{path}:{stat.st_size}:{stat.st_mtime_ns}"


def _build_dir(out: Path, toolchain: str, config: _Configuration) -> Path:
    identity = "\0".join(
        _file_identity(tool) for tool in (config.compiler, *config.tools)
    )
    digest = hashlib.sha1(identity.encode()).hexdigest()[:8]
    return out / "ppc" / toolchain / digest


def setup(support: Path, *, toolchain: str) -> None:
    if toolchain == "ppclang":
        _clang_tools()


def build(
    root: Path, out: Path, bench: str, variant: str, *, toolchain: str
) -> None:
    config = TOOLCHAINS[toolchain]()
    build_cmake(
        root / "benchmarks" / "ppc",
        _build_dir(out, toolchain, config),
        f"{bench}-{variant}",
        c_compiler=str(config.compiler),
        configure_options=config.configure_options,
        env=dict(os.environ, **config.env) if config.env is not None else None,
    )


def command(
    root: Path, out: Path, bench: str, variant: str, *, toolchain: str
) -> list[str]:
    build_dir = _build_dir(out, toolchain, TOOLCHAINS[toolchain]())
    return [str(build_dir / "bin" / f"{bench}-{variant}")]


def disasm(
    root: Path,
    out: Path,
    bench: str,
    variant: str,
    full: bool = False,
    *,
    toolchain: str,
) -> str:
    target = f"{bench}-{variant}"
    build_dir = _build_dir(out, toolchain, TOOLCHAINS[toolchain]())
    return native_disasm(
        build_dir / "bin" / target, object_files(build_dir, target), full
    )


