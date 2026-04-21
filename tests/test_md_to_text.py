from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures"

PYTHON_BIN = shutil.which("python3") or sys.executable
NODE_BIN = shutil.which("node")

PYTHON_SCRIPT = SCRIPTS / "md_to_text.py"
NODE_SCRIPT = SCRIPTS / "md_to_text.js"
LAUNCHER_SCRIPT = SCRIPTS / "run.js"

SAMPLE_INPUT = FIXTURES / "sample.md"
EXPECTED_BY_MODE = {
    "readable": (FIXTURES / "expected-readable.txt").read_text(encoding="utf-8"),
    "minimal": (FIXTURES / "expected-minimal.txt").read_text(encoding="utf-8"),
    "structured": (FIXTURES / "expected-structured.txt").read_text(encoding="utf-8"),
}


def run_process(args: list[str], env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def make_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class ConversionTests(unittest.TestCase):
    def test_python_expected_output(self) -> None:
        for mode, expected in EXPECTED_BY_MODE.items():
            with tempfile.TemporaryDirectory() as tmpdir:
                output_path = Path(tmpdir) / f"python-{mode}.txt"
                result = run_process(
                    [
                        PYTHON_BIN,
                        str(PYTHON_SCRIPT),
                        str(SAMPLE_INPUT),
                        "--mode",
                        mode,
                        "-o",
                        str(output_path),
                    ]
                )
                self.assertEqual(0, result.returncode, msg=result.stderr)
                self.assertEqual(expected, output_path.read_text(encoding="utf-8"))

    @unittest.skipIf(NODE_BIN is None, "node is required")
    def test_node_expected_output(self) -> None:
        for mode, expected in EXPECTED_BY_MODE.items():
            with tempfile.TemporaryDirectory() as tmpdir:
                output_path = Path(tmpdir) / f"node-{mode}.txt"
                result = run_process(
                    [
                        NODE_BIN,
                        str(NODE_SCRIPT),
                        str(SAMPLE_INPUT),
                        "--mode",
                        mode,
                        "-o",
                        str(output_path),
                    ]
                )
                self.assertEqual(0, result.returncode, msg=result.stderr)
                self.assertEqual(expected, output_path.read_text(encoding="utf-8"))

    @unittest.skipIf(NODE_BIN is None, "node is required")
    def test_python_and_node_outputs_match(self) -> None:
        for mode in EXPECTED_BY_MODE:
            py_result = run_process(
                [
                    PYTHON_BIN,
                    str(PYTHON_SCRIPT),
                    str(SAMPLE_INPUT),
                    "--mode",
                    mode,
                    "--stdout",
                ]
            )
            node_result = run_process(
                [
                    NODE_BIN,
                    str(NODE_SCRIPT),
                    str(SAMPLE_INPUT),
                    "--mode",
                    mode,
                    "--stdout",
                ]
            )
            self.assertEqual(0, py_result.returncode, msg=py_result.stderr)
            self.assertEqual(0, node_result.returncode, msg=node_result.stderr)
            self.assertEqual(py_result.stdout, node_result.stdout)

    def test_python_default_output_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / "notes.md"
            input_path.write_text("# Hello\n\n**World**\n", encoding="utf-8")
            result = run_process([PYTHON_BIN, str(PYTHON_SCRIPT), str(input_path)])
            self.assertEqual(0, result.returncode, msg=result.stderr)
            output_path = Path(tmpdir) / "notes.txt"
            self.assertTrue(output_path.exists())
            self.assertEqual("Hello\n\nWorld\n", output_path.read_text(encoding="utf-8"))


class LauncherTests(unittest.TestCase):
    @unittest.skipIf(NODE_BIN is None, "node is required")
    def test_launcher_prefers_python(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            fake_bin = root / "fake-bin"
            fake_bin.mkdir()
            log_file = root / "runtime.log"
            input_file = root / "sample.md"
            input_file.write_text("# Title\n", encoding="utf-8")

            make_executable(
                fake_bin / "python3",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "Python 3.12.0"
  exit 0
fi
echo "python3:$*" >> "$LOG_FILE"
exit 0
""",
            )
            make_executable(
                fake_bin / "python",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "Python 3.11.0"
  exit 0
fi
echo "python:$*" >> "$LOG_FILE"
exit 0
""",
            )
            make_executable(
                fake_bin / "node",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "v20.0.0"
  exit 0
fi
echo "node:$*" >> "$LOG_FILE"
exit 0
""",
            )

            env = os.environ.copy()
            env["PATH"] = f"{fake_bin}{os.pathsep}{Path(NODE_BIN).parent}"
            env["LOG_FILE"] = str(log_file)

            result = run_process(
                [NODE_BIN, str(LAUNCHER_SCRIPT), str(input_file), "--stdout"],
                env=env,
            )
            self.assertEqual(0, result.returncode, msg=result.stderr)
            log = log_file.read_text(encoding="utf-8")
            self.assertIn("python3:", log)
            self.assertIn("md_to_text.py", log)
            self.assertNotIn("node:", log)

    @unittest.skipIf(NODE_BIN is None, "node is required")
    def test_launcher_falls_back_to_node(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            fake_bin = root / "fake-bin"
            fake_bin.mkdir()
            log_file = root / "runtime.log"
            input_file = root / "sample.md"
            input_file.write_text("# Title\n", encoding="utf-8")

            make_executable(
                fake_bin / "python3",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  exit 1
fi
exit 1
""",
            )
            make_executable(
                fake_bin / "python",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  exit 1
fi
exit 1
""",
            )
            make_executable(
                fake_bin / "node",
                """#!/bin/sh
if [ "$1" = "--version" ]; then
  echo "v20.0.0"
  exit 0
fi
echo "node:$*" >> "$LOG_FILE"
exit 0
""",
            )

            env = os.environ.copy()
            env["PATH"] = str(fake_bin)
            env["LOG_FILE"] = str(log_file)

            result = run_process(
                [NODE_BIN, str(LAUNCHER_SCRIPT), str(input_file), "--stdout"],
                env=env,
            )
            self.assertEqual(0, result.returncode, msg=result.stderr)
            log = log_file.read_text(encoding="utf-8")
            self.assertIn("node:", log)
            self.assertIn("md_to_text.js", log)

    @unittest.skipIf(NODE_BIN is None, "node is required")
    def test_launcher_shows_install_guidance_when_no_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            empty_bin = Path(tmpdir) / "empty-bin"
            empty_bin.mkdir()
            input_file = Path(tmpdir) / "sample.md"
            input_file.write_text("# Title\n", encoding="utf-8")

            env = os.environ.copy()
            env["PATH"] = str(empty_bin)

            result = run_process(
                [NODE_BIN, str(LAUNCHER_SCRIPT), str(input_file), "--stdout"],
                env=env,
            )
            self.assertEqual(2, result.returncode)
            self.assertIn("python.org", result.stderr.lower())
            self.assertIn("nodejs.org", result.stderr.lower())
            self.assertIn("winget", result.stderr.lower())


if __name__ == "__main__":
    unittest.main()
