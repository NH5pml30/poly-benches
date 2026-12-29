"""PPC sources built through ppchibicc's experimental LLVM backend."""

from functools import partial

from . import build as _build
from . import command as _command
from . import disasm as _disasm
from . import setup as setup

build = partial(_build, llvm=True)
command = partial(_command, llvm=True)
disasm = partial(_disasm, llvm=True)
