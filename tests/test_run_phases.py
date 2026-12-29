import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
BENCHMARK = r"""
#include <stdio.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    FILE *marker = fopen("executed", "a+");
    if (!marker) return 1;

    char line[80];
    long elapsed = 10000000;
    FILE *timings = fopen("timings", "r");
    if (timings) {
        rewind(marker);
        while (fgets(line, sizeof line, marker)) {
            if (fscanf(timings, "%ld", &elapsed) != 1) return 3;
        }
        if (fscanf(timings, "%ld", &elapsed) != 1 || fclose(timings) != 0) return 3;
    }
    if (fprintf(marker, "%s\n", argv[1]) < 0 || fclose(marker) != 0) return 1;

    if (!fgets(line, sizeof line, stdin)) return 2;
    fputs(line, stdout);
    fprintf(stderr, "BENCH_NS %ld %s 0\n", elapsed, argv[1]);
    return 0;
}
"""


class RunPhasesTest(unittest.TestCase):
    def setUp(self):
        compiler = shutil.which("cc")
        if not (compiler and shutil.which("cmake") and shutil.which("ninja")):
            self.skipTest("requires CMake, Ninja, and a C compiler")
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.marker = self.project / "executed"
        self.empty_path = self.root / "empty-bin"
        self.empty_path.mkdir()
        self.env = {**os.environ, "CC": os.path.abspath(compiler)}

        for name in ("bench.py", "runner.py"):
            shutil.copyfile(PROJECT / name, self.project / name)
        for name in ("benchgen", "languages"):
            shutil.copytree(
                PROJECT / name, self.project / name,
                ignore=shutil.ignore_patterns("__pycache__"),
            )

    def suite(self, name, source=BENCHMARK):
        suite = self.project / "suites" / name
        suite.mkdir(parents=True)
        (suite / "main.c.j2").write_text(source)
        for fixture in ("input.txt.j2", "expected.txt.j2"):
            (suite / fixture).write_text(f"fixture for {name}\n")
        return suite

    def cli(self, command, *args, toolchain=True):
        env = self.env if toolchain else {
            **self.env, "PATH": str(self.empty_path), "CC": str(self.empty_path / "cc"),
        }
        options = ["--target-ms", "1"] if command == "run" else []
        return subprocess.run(
            [sys.executable, self.project / "bench.py", command, *args, "--lang", "c", *options],
            cwd=self.project, env=env, capture_output=True, text=True, timeout=30,
        )

    def test_build_failure_prevents_all_measurement(self):
        self.suite("first")
        self.suite("later", '#error "intentional benchmark build failure"\n')

        result = self.cli("run", "first", "later")

        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn("intentional benchmark build failure", output)
        self.assertTrue((self.project / "build/compiled/c/bin/first-default").is_file(), output)
        self.assertFalse(self.marker.exists(), output)

    def test_no_build_reuses_custom_root_and_requires_every_job_to_be_prepared(self):
        suites = [self.suite(name) for name in ("first", "later")]
        build_root = self.root / "prepared"
        args = ("first", "later", "--build-root", build_root)
        prepared = self.cli("build", *args)
        self.assertEqual(prepared.returncode, 0, prepared.stdout + prepared.stderr)
        self.assertFalse(self.marker.exists())

        # Keep the authored files discoverable, but make any attempt to render them fail.
        for suite in suites:
            for template in suite.glob("*.j2"):
                template.write_text("{{ undefined_after_preparation }}\n")

        report = self.root / "results.json"
        reused = self.cli("run", *args, "--no-build", "--json", report, toolchain=False)
        self.assertEqual(reused.returncode, 0, reused.stdout + reused.stderr)
        self.assertTrue(self.marker.is_file())
        self.marker.unlink()
        self.assertFalse((self.project / "build").exists())
        self.assertEqual(
            [(row["bench"], row["status"]) for row in json.loads(report.read_text())["rows"]],
            [("first", "ok"), ("later", "ok")],
        )

        for missing in (
            build_root / "compiled/c/bin/later-default",
            build_root / "workspace/data/later/expected.txt",
        ):
            with self.subTest(missing=missing.name):
                backup = missing.rename(self.root / missing.name)
                try:
                    result = self.cli("run", *args, "--no-build", toolchain=False)
                finally:
                    backup.rename(missing)
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, output)
                self.assertIn("later", output)
                self.assertIn(missing.name, output)
                self.assertRegex(output, r"\b(?:rebuild|build first|bench\.py (?:build|run)|without --no-build)\b")
                self.assertFalse(self.marker.exists(), output)

    def test_repeats_report_ordered_samples_at_calibrated_iterations(self):
        self.suite("repeated")
        prepared = self.cli("build", "repeated")
        self.assertEqual(prepared.returncode, 0, prepared.stdout + prepared.stderr)
        self.assertFalse(self.marker.exists())

        # Two calibration runs select 5 iterations; the next timing is for warmup.
        (self.project / "timings").write_text("1000000 20000000 8000 350 100 225 50\n")
        report = self.root / "results.json"
        args = ("repeated", "--no-build", "--json", report)
        repeated = self.cli("run", *args, "--repeats", "4", toolchain=False)
        self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
        row, = json.loads(report.read_text())["rows"]
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["iters"], 5)
        self.assertEqual(row["ns_per_iter"], 32.5)
        self.assertEqual(row["samples_ns_per_iter"], [70.0, 20.0, 45.0, 10.0])
        self.assertEqual(self.marker.read_text().splitlines(), ["1", "100"] + ["5"] * 5)

        self.marker.unlink()
        default = self.cli("run", *args, toolchain=False)
        self.assertEqual(default.returncode, 0, default.stdout + default.stderr)
        row, = json.loads(report.read_text())["rows"]
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["iters"], 5)
        self.assertEqual(row["ns_per_iter"], 70.0)
        self.assertNotIn("samples_ns_per_iter", row)
        self.assertEqual(self.marker.read_text().splitlines(), ["1", "100", "5", "5"])

    def test_repeats_must_be_positive(self):
        self.suite("repeated")
        for value in ("0", "-1"):
            with self.subTest(value=value):
                result = self.cli("run", "repeated", "--repeats", value, toolchain=False)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 2, output)
                self.assertIn("--repeats", result.stderr)
                self.assertFalse(self.marker.exists(), output)
