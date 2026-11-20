"""Shared disassembly helpers for native ELF benchmarks."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

_HEADER_RE = re.compile(r"^([0-9a-fA-F]+) <(.*)>:$")
_LINKER_SUFFIX_RE = re.compile(r"\.(?:constprop|isra|part|cold|clone)(?:\.\d+)*$")


def _require(tool: str) -> str:
    path = shutil.which(tool)
    if path is None:
        raise RuntimeError(f"{tool} not found; install binutils")
    return path


def _run(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(cmd)} failed: {detail}")
    return result.stdout


def object_files(build_dir: Path, target: str) -> list[Path]:
    """Object files belonging to one CMake target."""
    root = build_dir / "CMakeFiles" / f"{target}.dir"
    if not root.is_dir():
        raise RuntimeError(f"CMake object directory not found: {root}")
    objects = sorted(root.rglob("*.o"))
    if not objects:
        raise RuntimeError(f"no object files under {root}")
    return objects


def _defined_functions(object_file: Path) -> set[str]:
    names: set[str] = set()
    output = _run(["nm", "--defined-only", "--format=posix", str(object_file)])
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[1].lower() in "twi":
            names.add(fields[0])
    return names


def _matches_object_symbol(name: str, known: set[str]) -> bool:
    if name in known:
        return True
    return _LINKER_SUFFIX_RE.sub("", name) in known


def _parse_blocks(text: str) -> list[dict[str, object]]:
    blocks: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for line in text.splitlines(keepends=True):
        match = _HEADER_RE.match(line.rstrip("\n"))
        if match:
            if current is not None:
                blocks.append(current)
            current = {
                "addr": match.group(1).lower(),
                "name": match.group(2),
                "lines": [line],
            }
        elif current is not None:
            lines = current["lines"]
            assert isinstance(lines, list)
            lines.append(line)
    if current is not None:
        blocks.append(current)
    return blocks


def _disassemble(binary: Path, demangle: bool) -> str:
    cmd = ["objdump", "-d", "-Mintel", "--no-show-raw-insn"]
    if demangle:
        cmd.insert(2, "-C")
    cmd.append(str(binary))
    return _run(cmd)


def native_disasm(
    binary: Path, objects: list[Path], full: bool = False
) -> str:
    """Disassemble code originating from the given target object files.

    Symbols are selected on the mangled binary and rendered from the demangled
    binary so C++/Rust names and operand comments are readable. Selecting by
    translation unit keeps the benchmark's inlined loops (usually in ``main``)
    and excludes CRT/libc code.
    """
    _require("objdump")
    _require("nm")
    if not binary.is_file():
        raise RuntimeError(f"benchmark binary not found: {binary}")

    if full:
        return _disassemble(binary, demangle=True)

    known: set[str] = set()
    for object_file in objects:
        known.update(_defined_functions(object_file))
    if not known:
        raise RuntimeError(f"no defined functions in {len(objects)} object files")

    # Pass 1: select addresses using mangled symbol names.
    selected: set[str] = set()
    for block in _parse_blocks(_disassemble(binary, demangle=False)):
        name = block["name"]
        assert isinstance(name, str)
        if _matches_object_symbol(name, known):
            selected.add(block["addr"])  # type: ignore[arg-type]
    if not selected:
        raise RuntimeError(
            f"no benchmark symbols found in {binary}; binary may be stripped "
            "or the target objects do not match it"
        )

    # Pass 2: emit the same addresses with demangled names and operands.
    output: list[str] = []
    for block in _parse_blocks(_disassemble(binary, demangle=True)):
        if block["addr"] in selected:
            lines = block["lines"]
            assert isinstance(lines, list)
            output.extend(lines)
    return "".join(output)


def rust_disasm(
    binary: Path, crate: str, full: bool = False, extra_crates: tuple[str, ...] = ()
) -> str:
    """Disassemble functions belonging to one Rust binary crate.

    ``extra_crates`` names dependency crates that own dispatch code for this
    benchmark (for example ``polybench`` in the split-crate variants).
    """
    _require("objdump")
    _require("nm")
    if not binary.is_file():
        raise RuntimeError(f"benchmark binary not found: {binary}")

    if full:
        return _disassemble(binary, demangle=True, full=True)

    crates = (crate, *extra_crates)
    output = _run(["nm", "-C", "--defined-only", str(binary)])
    selected: set[str] = set()
    for line in output.splitlines():
        match = re.match(r"^([0-9a-fA-F]+)\s+[TtWw]\s+(.*)$", line)
        if not match:
            continue
        addr, name = match.group(1).lower(), match.group(2)
        if name == "main" or any(
            name == c
            or name.startswith(f"{c}::")
            or name.startswith(f"<{c}::")
            or (name.startswith("_") and c in name)  # fallback: mangled
            for c in crates
        ):
            selected.add(addr)
    if not selected:
        raise RuntimeError(
            f"no {crate} symbols found in {binary}; binary may be stripped"
        )

    blocks: list[str] = []
    for block in _parse_blocks(_disassemble(binary, demangle=True)):
        if block["addr"] in selected:
            lines = block["lines"]
            assert isinstance(lines, list)
            blocks.extend(lines)
    return "".join(blocks)
