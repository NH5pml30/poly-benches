import tempfile
import unittest
from pathlib import Path

from benchgen import catalog
from benchgen.workspace import Workspace


class CatalogTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.suite = self.root / "suites" / "example"
        self.suite.mkdir(parents=True)
        self.workspace = Workspace(self.root, self.root / "build" / "workspace")

    def test_single_file_expands_two_axes_and_renders_selected_case(self):
        (self.suite / "main.c.j2").write_text(
            '{# bench\n[axes]\nargs = [1, 2]\nalternatives = [2, 3]\n'
            '[workload]\nshapes = ["Circle", "Square", "Triangle"]\n#}\n'
            '/* {{ workload.shapes[axes.alternatives - 1] }} */\n'
            'int arity(void) { return {{ axes.args }}; }\n'
        )
        (self.suite / "expected.txt.j2").write_text("{{ axes.args * axes.alternatives }}\n")
        cases = catalog.load(self.root)
        self.assertEqual(
            {tuple(case.axes.values()) for case in cases.values()},
            {(1, 2), (1, 3), (2, 2), (2, 3)},
        )
        self.assertFalse(self.workspace.output.exists())
        case = cases["example-args-2-alternatives-3"]
        self.workspace.prepare(cases.values())
        self.workspace.materialize(case, case.implementations[0])
        self.assertEqual(self.workspace.fixtures(case), ("", "6\n"))
        generated = list(self.workspace.output.glob("benchmarks/c/src/*/main.c"))
        self.assertEqual(len(generated), 1)
        self.assertEqual(generated[0].read_text().strip(), "/* Triangle */\nint arity(void) { return 2; }")

    def test_axisless_source_and_removed_axis_product(self):
        source = self.suite / "main.go"
        source.write_text("package main\nfunc main() {}\n")
        manifest = self.suite / "suite.toml"
        manifest.write_text("[axes]\nargs = [2]\n")
        original = catalog.load(self.root)
        self.workspace.prepare(original.values())
        case = original["example-args-2"]
        self.workspace.materialize(case, case.implementations[0])
        self.workspace.fixtures(case)
        manifest.unlink()
        remaining = catalog.load(self.root)
        self.assertEqual(list(remaining), ["example"])
        self.workspace.prepare(remaining.values())
        self.assertEqual(list(self.workspace.output.glob("benchmarks/go/src/*/main.go")), [])
        self.assertEqual(list(self.workspace.output.glob("data/*/input.txt")), [])
        case = remaining["example"]
        self.workspace.materialize(case, case.implementations[0])
        main = self.workspace.output / "benchmarks/go/src/example-default/main.go"
        self.assertEqual(main.read_text(), source.read_text())

    def test_implementation_axes_expand_independently_and_select_sources(self):
        (self.suite / "suite.toml").write_text(
            'template_root = "templates"\n'
            '[axes]\nsize = [2, 3]\nscale = 4\n'
            '[[implementations]]\nlanguage = "c"\n'
            'axes = { mode = ["first", "second"], format = ["short", "long"] }\n'
            'files = { "main.c" = "program-{{ axes.mode }}-{{ axes.size }}.c.j2", '
            '"dispatch.c" = "body.c" }\n'
            '[[implementations]]\nlanguage = "c"\n'
            'axes = { mode = "fallback" }\n'
            'files = { "main.c" = "body.c" }\n'
            '[[implementations]]\nlanguage = "go"\n'
            'axes = { mode = "fallback" }\n'
            'files = { "main.go" = "body.go" }\n'
        )
        templates = self.suite / "templates"
        templates.mkdir()
        (templates / "expected.txt.j2").write_text(
            "{{ axes.size * axes.scale }} {{ axes.mode is undefined }}\n"
        )
        (templates / "body.c").write_text("int dispatch(void) { return 7; }\n")
        (templates / "body.go").write_text("package main\n")
        for mode in ("first", "second"):
            for size in (2, 3):
                (templates / f"program-{mode}-{size}.c.j2").write_text(
                    f"/* {mode} {size} {{{{ axes.format }}}} {{{{ axes.scale }}}} "
                    "{{ language }} */\n"
                )

        cases = catalog.load(self.root)
        self.assertEqual(set(cases), {"example-size-2-scale-4", "example-size-3-scale-4"})
        for size in (2, 3):
            case = cases[f"example-size-{size}-scale-4"]
            self.assertEqual(case.axes, {"size": size, "scale": 4})
            self.assertEqual(self.workspace.fixtures(case), ("", f"{size * 4} True\n"))
            expected_c = [
                ({"mode": mode, "format": fmt}, f"format_{fmt}_mode_{mode}")
                for fmt in ("long", "short") for mode in ("first", "second")
            ]
            self.assertEqual(
                [(impl.axes, impl.variant) for impl in case.implementations if impl.lang == "c"],
                expected_c + [({"mode": "fallback"}, "mode_fallback")],
            )
            self.assertEqual(
                [(impl.axes, impl.variant) for impl in case.implementations if impl.lang == "go"],
                [({"mode": "fallback"}, "mode_fallback")],
            )
            for impl in case.implementations:
                if "format" not in impl.axes:
                    continue
                self.workspace.materialize(case, impl)
                generated = self.workspace.output / "benchmarks/c/src" / f"{case.id}-{impl.variant}"
                self.assertEqual(
                    {path.name: path.read_text() for path in generated.iterdir()},
                    {
                        "main.c": f"/* {impl.axes['mode']} {size} {impl.axes['format']} 4 c */\n",
                        "dispatch.c": "int dispatch(void) { return 7; }\n",
                    },
                )

    def test_shared_and_implementation_axes_cannot_overlap(self):
        (self.suite / "suite.toml").write_text(
            '[axes]\nmode = ["a"]\n'
            '[[implementations]]\nlanguage = "c"\naxes = { mode = "b" }\n'
            'files = { "main.c" = "main.c" }\n'
        )
        with self.assertRaisesRegex(ValueError, r"overlap: mode"):
            catalog.load(self.root)

    def test_axis_coordinates_cannot_repeat(self):
        declaration = '[[implementations]]\nlanguage = "c"\nfiles = { "main.c" = "main.c" }\n'
        manifest = self.suite / "suite.toml"
        for config in (
            '[axes]\nsize = [2, 2]\n' + declaration,
            declaration + 'axes = { size = [2, 2] }\n',
        ):
            with self.subTest(config=config):
                manifest.write_text(config)
                with self.assertRaisesRegex(ValueError, r"axis 'size': duplicate coordinate 2"):
                    catalog.load(self.root)
        manifest.write_text(
            declaration + 'axes = { size = [2, 3] }\n' + declaration + 'axes = { size = 2 }\n'
        )
        with self.assertRaisesRegex(ValueError, r"duplicate implementation selector 'size_2'"):
            catalog.load(self.root)

    def test_source_path_errors_include_coordinates(self):
        manifest = self.suite / "suite.toml"
        (self.suite / "main-ok-2.c").write_text("int main(void) {}\n")
        for path, error in (
            ("main-{{ axes.mode }}-{{ axes.size }}.c", r"missing source path 'main-missing-2\.c'"),
            ("main-{{ axes.typo }}.c", r"has no attribute 'typo'"),
            ("../main.c", r"source path escapes the template root"),
            ((self.suite / "main-ok-2.c").as_posix(), r"source path escapes the template root"),
        ):
            with self.subTest(path=path):
                manifest.write_text(
                    '[axes]\nsize = 2\n'
                    '[[implementations]]\nlanguage = "c"\naxes = { mode = "missing" }\n'
                    f'files = {{ "main.c" = "{path}" }}\n'
                )
                with self.assertRaisesRegex(ValueError, error + r".*axes=\{'size': 2, 'mode': 'missing'\}"):
                    catalog.load(self.root)

    def test_shapes_manifest_preserves_dispatch_variants_and_reference_fixtures(self):
        root = Path(__file__).resolve().parents[1]
        cases = catalog.load(root)
        self.assertEqual(
            {case.id for case in cases.values() if case.suite == "shapes"},
            {f"shapes{count}" for count in range(2, 11)},
        )
        case = cases["shapes3"]
        self.assertEqual(case.metadata(), {"suite": "shapes", "axes": {"alternatives": 3}})
        self.assertEqual(case.checksum_per_iter, 60)
        self.assertEqual(
            self.workspace.fixtures(case),
            ("rect 3 4\ncircle 2\nrect 5 6\ntri 3 4\n", "rect 12\ncircle 12\nrect 30\ntri 6\ntotal 60\n"),
        )

        implementations = {
            (impl.lang, impl.axes["scheme"], impl.axes["arrangement"]): impl
            for impl in case.implementations
        }
        self.assertIn(("go", "iface", "inline"), implementations)
        self.assertIn(("go", "iface", "noinline"), implementations)
        for lang, scheme, arrangement, files in (
            ("cpp", "variant", "same", {"main.cpp", "shapes.h"}),
            ("cpp", "variant", "split", {"main.cpp", "shapes.h", "shapes.cpp", "shape-area.h", "shape-area.cpp"}),
            ("ppc", "case", "same", {"main.ppc", "shape.h", "shapes.h", "shape-area.inc"}),
            ("ppc", "case", "split", {"main.ppc", "shape.h", "shapes.h", "shape-area.ppc"}),
        ):
            with self.subTest(lang=lang, scheme=scheme, arrangement=arrangement):
                impl = implementations[lang, scheme, arrangement]
                self.workspace.materialize(case, impl)
                generated = self.workspace.output / "benchmarks" / lang / "src" / f"shapes3-{impl.variant}"
                self.assertEqual({path.name for path in generated.iterdir()}, files)


if __name__ == "__main__":
    unittest.main()
