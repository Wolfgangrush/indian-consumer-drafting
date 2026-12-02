"""Tests for packaging metadata and cross-platform pair_md_to_docx.py."""
from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
PAIR_SCRIPT = (
    REPO_ROOT / "skills" / "_consumer_drafting_base" / "pair_md_to_docx.py"
)


def _load_pair_module():
    spec = importlib.util.spec_from_file_location("pair_md_to_docx", PAIR_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPackagingAndPairScript(unittest.TestCase):
    """Verify dependency declarations and cross-platform pairing behaviour."""

    def test_python_docx_declared_in_manifests(self) -> None:
        pyproject = REPO_ROOT / "pyproject.toml"
        requirements = REPO_ROOT / "requirements.txt"
        self.assertTrue(pyproject.is_file(), "pyproject.toml must exist")
        self.assertTrue(requirements.is_file(), "requirements.txt must exist")
        self.assertIn("python-docx", pyproject.read_text(encoding="utf-8"))
        self.assertIn("python-docx", requirements.read_text(encoding="utf-8"))

    def test_resolve_paths_defaults_and_overrides(self) -> None:
        mod = _load_pair_module()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            in_path, ref_path, out_path = mod.resolve_paths(
                base / "draft-v1.md", base_dir=base
            )
            self.assertEqual(in_path, base / "draft-v1.md")
            self.assertEqual(ref_path, base / "reference.docx")
            self.assertEqual(out_path, base / "draft-v1.docx")

            _, custom_ref, custom_out = mod.resolve_paths(
                base / "notes.txt",
                ref_docx=base / "custom.docx",
                output_docx=base / "out.docx",
                base_dir=base,
            )
            self.assertEqual(custom_ref, base / "custom.docx")
            self.assertEqual(custom_out, base / "out.docx")

            _, _, non_md_out = mod.resolve_paths(base / "notes.txt", base_dir=base)
            self.assertEqual(non_md_out, Path(f"{base / 'notes.txt'}.docx"))

    def test_missing_input_or_reference_returns_error(self) -> None:
        mod = _load_pair_module()
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = mod.main(["/nonexistent/path/draft-v1.md"])
        self.assertEqual(code, 2)
        self.assertIn("ERROR:", stderr.getvalue())

    def test_missing_pandoc_returns_error(self) -> None:
        mod = _load_pair_module()
        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "sample.md"
            ref_path = Path(tmp) / "reference.docx"
            md_path.write_text("# Heading\n", encoding="utf-8")
            ref_path.write_bytes(b"placeholder")
            stderr = io.StringIO()
            with mock.patch.object(mod.shutil, "which", return_value=None):
                with redirect_stderr(stderr):
                    code = mod.main([str(md_path), str(ref_path)])
            self.assertEqual(code, 2)
            self.assertIn("pandoc", stderr.getvalue().lower())

    def test_invokes_pandoc_and_fix_docx_tables(self) -> None:
        mod = _load_pair_module()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            md_path = base / "draft-v1.md"
            ref_path = base / "reference.docx"
            fix_path = base / "fix_docx_tables.py"
            md_path.write_text("# Heading\n", encoding="utf-8")
            ref_path.write_bytes(b"placeholder")
            fix_path.write_text("print('ok')\n", encoding="utf-8")

            calls = []

            def fake_run(cmd, check=False):
                calls.append((cmd, check))
                return subprocess.CompletedProcess(cmd, 0)

            with mock.patch.object(mod.shutil, "which", return_value="/usr/bin/pandoc"):
                with mock.patch.object(mod.subprocess, "run", side_effect=fake_run):
                    out = mod.pair_md_to_docx(md_path, base_dir=base)

            expected_out = base / "draft-v1.docx"
            self.assertEqual(out, expected_out)
            self.assertEqual(len(calls), 2)
            self.assertEqual(
                calls[0],
                (
                    [
                        "pandoc",
                        str(md_path),
                        "-o",
                        str(expected_out),
                        f"--reference-doc={ref_path}",
                        "--from=markdown+pipe_tables+raw_tex",
                    ],
                    True,
                ),
            )
            self.assertEqual(
                calls[1],
                ([sys.executable, str(fix_path), str(expected_out)], True),
            )


if __name__ == "__main__":
    unittest.main()
