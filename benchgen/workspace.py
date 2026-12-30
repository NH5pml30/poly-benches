"""Materialize selected cases into a runner-owned build workspace."""

from __future__ import annotations

from functools import lru_cache
from itertools import product
from pathlib import Path

from jinja2 import ChoiceLoader, Environment, FileSystemLoader, PrefixLoader, StrictUndefined, TemplateError

from .model import Case, Implementation


def _area(kind, prefix="", capitalize=False, division="/") -> str:
    fields = {f: prefix + (f.capitalize() if capitalize else f) for f in kind.fields}
    return kind.area.format(**fields).replace("/", division)


@lru_cache(maxsize=None)
def _environment(root: Path) -> Environment:
    languages = Path(__file__).resolve().parents[1] / "languages"
    loader = ChoiceLoader([
        PrefixLoader({"languages": FileSystemLoader(languages)}),
        FileSystemLoader(root),
    ])
    env = Environment(
        loader=loader, autoescape=False, undefined=StrictUndefined,
        trim_blocks=True, lstrip_blocks=True, keep_trailing_newline=True,
    )
    env.globals.update(product=product, area=_area)
    return env


def _read(case: Case, source: Path, context: dict) -> bytes:
    if source.suffix == ".j2":
        try:
            return _environment(case.root).get_template(source.as_posix()).render(context).encode()
        except TemplateError as exc:
            raise RuntimeError(f"{case.id}: rendering {source}: {exc}") from exc
    return (case.root / source).read_bytes()


def _write(path: Path, contents: bytes) -> None:
    if path.is_file() and path.read_bytes() == contents:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(contents)


def _outputs(case: Case, implementation: Implementation):
    lang = implementation.lang
    project = Path("benchmarks") / lang
    directory = project / "src"
    target = case.target_name(implementation)
    rust_crate = lang == "rust" and "Cargo.toml" in implementation.files
    for output, source in implementation.files.items():
        if rust_crate:
            path = project / "targets" / target / output
        elif lang == "rust":
            path = directory / "bin" / f"{target}.rs"
        elif lang == "julia" and output == "main.jl":
            path = directory / f"{target}.jl"
        else:
            path = directory / target / output
        yield path, Path(source)


def _fixture_paths(case: Case):
    directory = Path("data") / case.id
    return directory / "input.txt", directory / "expected.txt"


class Workspace:
    def __init__(self, root: Path, output: Path):
        self.root = root
        self.output = output
        self._rendered: set[tuple[str, str, str]] = set()

    def prepare(self, cases) -> None:
        """Sync project support files and prune vanished catalog outputs."""
        self._rendered.clear()
        active = set()
        for support in (self.root / "languages").glob("*/support"):
            project = Path("benchmarks") / support.parent.name
            for source in support.rglob("*"):
                if source.is_file():
                    relative = project / source.relative_to(support)
                    active.add(relative)
                    _write(self.output / relative, source.read_bytes())
        for case in cases:
            active.update(_fixture_paths(case))
            for impl in case.implementations:
                active.update(path for path, _ in _outputs(case, impl))
        for subtree in ("benchmarks", "data"):
            for path in (self.output / subtree).rglob("*"):
                if path.is_file() and path.relative_to(self.output) not in active:
                    path.unlink()

    def fixtures(self, case: Case) -> tuple[str, str]:
        context = case.template_context()
        contents = []
        for output, fixture in zip(_fixture_paths(case), (case.stdin, case.expected)):
            data = _read(case, fixture, context) if isinstance(fixture, Path) else fixture.encode()
            _write(self.output / output, data)
            contents.append(data.decode())
        return contents[0], contents[1]

    def prepared_fixtures(self, case: Case) -> tuple[str, str]:
        stdin, expected = _fixture_paths(case)
        return (
            (self.output / stdin).read_text(encoding="utf-8"),
            (self.output / expected).read_text(encoding="utf-8"),
        )

    def require_sources(self, case: Case, impl: Implementation) -> None:
        for output, _ in _outputs(case, impl):
            path = self.output / output
            if not path.is_file():
                raise RuntimeError(f"generated source not found: {path}")

    def materialize(self, case: Case, impl: Implementation) -> None:
        key = case.id, impl.lang, impl.variant
        if key in self._rendered:
            return
        context = case.template_context(impl)
        for output, source in _outputs(case, impl):
            _write(self.output / output, _read(case, source, context))
        self._rendered.add(key)
