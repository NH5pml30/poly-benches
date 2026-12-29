"""Discover authored suites; generated files are never used for discovery."""

from __future__ import annotations

import importlib
import re
from dataclasses import replace
from functools import lru_cache
from itertools import product
from pathlib import Path

from jinja2 import Environment, StrictUndefined, TemplateError

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

from .model import Case, Implementation

_LANGUAGES = {"c": "c", "cpp": "cpp", "ppc": "ppc", "go": "go", "rs": "rust", "jl": "julia"}
_HEADER = re.compile(r"\A\s*\{#\s*bench\s*\n(.*?)#\}", re.DOTALL)
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
_PATH_ENV = Environment(autoescape=False, undefined=StrictUndefined)
_SELECTOR_ESCAPE = re.compile(r"-x|[^A-Za-z0-9-]")


def axis_points(axes):
    """Expand scalar or array axes in declaration order; no axes yields one point."""
    sweeps = []
    for key, values in axes.items():
        if not isinstance(values, list):
            values = (values,)
        if not values or any(isinstance(value, (dict, list)) for value in values):
            raise ValueError(f"axis {key!r} must be a scalar or nonempty array of scalars")
        seen = set()
        for value in values:
            # TOML booleans and numbers can compare equal in Python; keep their types distinct.
            coordinate = (type(value), repr(value))
            if coordinate in seen:
                raise ValueError(f"axis {key!r}: duplicate coordinate {value!r}")
            seen.add(coordinate)
        sweeps.append(values)
    for point in product(*sweeps):
        yield dict(zip(axes, point))


def read_config(suite: Path) -> dict:
    manifest = suite / "suite.toml"
    return tomllib.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}


def _default_implementations(suite: Path, root: Path):
    entries = []
    inline = []
    for path in sorted(root.glob("main.*")):
        template = path.suffix == ".j2"
        name = path.stem if template else path.name
        lang = _LANGUAGES.get(Path(name).suffix.lstrip("."))
        if not lang:
            continue
        entries.append(Implementation(lang, "default", {name: path.name}))
        if template and (match := _HEADER.match(path.read_text(encoding="utf-8"))):
            inline.append(match[1])
    if len({entry.lang for entry in entries}) != len(entries):
        raise ValueError(f"{suite.name}: multiple default sources for one language")
    if len(inline) > 1 or (inline and (suite / "suite.toml").is_file()):
        raise ValueError(f"{suite.name}: use one inline bench block or suite.toml, not both")
    return tuple(entries), inline[0] if inline else None


def _variant(axes):
    """Join sorted axis names and values with underscores for portable build targets."""
    def atom(value):
        return _SELECTOR_ESCAPE.sub(
            lambda match: "".join(f"-x{byte:02x}" for byte in match[0].encode("utf-8")),
            str(value),
        )

    return "_".join(atom(part) for pair in sorted(axes.items()) for part in pair) or "default"


def _declared_implementations(suite: Path, declarations):
    entries = {}
    for declaration in declarations:
        lang = declaration["language"]
        if "variant" in declaration:
            raise ValueError(f"{suite.name}/{lang}: variant is derived from implementation axes")
        axes = declaration.get("axes", {})
        for point in axis_points(axes):
            variant = _variant(point)
            key = (lang, variant)
            if key in entries:
                previous = entries[key].axes
                raise ValueError(
                    f"{suite.name}/{lang}: duplicate implementation selector {variant!r} "
                    f"for coordinates {previous!r} and {point!r}"
                )
            entries[key] = Implementation(lang, variant, declaration["files"], point)
    return tuple(entries[key] for key in sorted(entries))


@lru_cache(maxsize=128)
def _path_template(source: str):
    return _PATH_ENV.from_string(source)


def _resolve_sources(case: Case) -> Case:
    root = case.root.resolve()
    implementations = None
    for index, impl in enumerate(case.implementations):
        if overlap := case.axes.keys() & impl.axes.keys():
            names = ", ".join(sorted(overlap))
            raise ValueError(f"{case.id}/{impl.lang}: shared and implementation axes overlap: {names}")

        context = None
        files = None
        for output, expression in impl.files.items():
            source = expression
            try:
                if any(marker in expression for marker in ("{{", "{%", "{#")):
                    if context is None:
                        context = case.template_context(impl)
                    source = _path_template(expression).render(context)
                path = Path(source)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError(f"source path escapes the template root: {source!r}")
                resolved = (root / path).resolve()
                if not resolved.is_relative_to(root):
                    raise ValueError(f"source path escapes the template root: {source!r}")
                if not resolved.is_file():
                    raise ValueError(f"missing source path {source!r}")
            except (TemplateError, ValueError) as exc:
                axes = {**case.axes, **impl.axes}
                raise ValueError(
                    f"{case.id}/{impl.lang}[{impl.variant}]: {output}: {exc} (axes={axes!r})"
                ) from exc
            if source != expression:
                if files is None:
                    files = dict(impl.files)
                files[output] = source
        if files is not None:
            if implementations is None:
                implementations = list(case.implementations)
            implementations[index] = replace(impl, files=files)
    return case if implementations is None else replace(case, implementations=tuple(implementations))


def _case_data(suite: Path, root: Path, config):
    if (suite / "workload.py").is_file():
        module = importlib.import_module(f"suites.{suite.name}.workload")
        if (case_data := getattr(module, "case_data", None)) is not None:
            return case_data

    def fixture(name: str) -> str | Path:
        for path in (Path(f"{name}.j2"), Path(name)):
            if (root / path).is_file():
                return path
        return ""

    data = fixture("input.txt"), fixture("expected.txt"), {"workload": config.get("workload", {})}, None
    return lambda _: data


def _declarative_cases(suite: Path):
    config = read_config(suite)
    root = suite / config.get("template_root", ".")
    if "implementations" in config:
        entries = _declared_implementations(suite, config["implementations"])
    else:
        entries, inline = _default_implementations(suite, root)
        if inline is not None:
            config = tomllib.loads(inline)
    if not entries:
        return

    case_data = _case_data(suite, root, config)
    id_format = config.get("id_format")
    for point in axis_points(config.get("axes", {})):
        if id_format is None:
            case_id = suite.name + "".join(f"-{name}-{value}" for name, value in point.items())
        else:
            case_id = id_format.format_map({**point, "suite": suite.name})
        stdin, expected, context, checksum = case_data(point)
        yield Case(case_id, suite.name, root, entries, point, context, stdin, expected, checksum)


def load(root: Path) -> dict[str, Case]:
    cases = {}
    for suite in sorted((root / "suites").iterdir()):
        if not suite.is_dir() or suite.name.startswith("_"):
            continue
        if (suite / "suite.py").is_file():
            module = importlib.import_module(f"suites.{suite.name}.suite")
            planned = module.cases(suite)
        else:
            planned = _declarative_cases(suite)
        for case in planned:
            if not _ID.fullmatch(case.id):
                raise ValueError(f"invalid benchmark id: {case.id!r}")
            if case.id in cases:
                raise ValueError(f"duplicate benchmark id: {case.id}")
            cases[case.id] = _resolve_sources(case)
    return dict(sorted(cases.items()))
