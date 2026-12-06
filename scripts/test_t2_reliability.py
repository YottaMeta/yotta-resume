#!/usr/bin/env python3
"""T-2 regression tests for stable internal error handling."""

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import error_codes  # noqa: E402
import yotta_resume as yr  # noqa: E402


class InternalErrorTest(unittest.TestCase):
    def test_catalog_entries_are_complete(self):
        self.assertIn("YRS-INTERNAL-001", error_codes.ERROR_CATALOG)
        for code, item in error_codes.ERROR_CATALOG.items():
            self.assertRegex(code, r"^YRS-[A-Z]+-\d{3}$")
            for key in ("title", "impact", "next_action"):
                self.assertTrue(str(item.get(key, "")).strip(), (code, key))

    def test_unexpected_exception_returns_stable_code_without_traceback(self):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".md", delete=False, encoding="utf-8"
        ) as handle:
            handle.write("# 张三\n安全工程师\n")
            path = handle.name
        stderr = io.StringIO()
        stdout = io.StringIO()
        try:
            with mock.patch.object(
                yr, "_load_resume_input", side_effect=RuntimeError("boom")
            ):
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    code = yr.main(["audit", "--resume", path])
        finally:
            Path(path).unlink(missing_ok=True)
        self.assertEqual(code, 7)
        text = stderr.getvalue()
        self.assertIn("[YRS-INTERNAL-001]", text)
        self.assertIn("未预期异常", text)
        self.assertNotIn("Traceback", text)
        self.assertEqual(stdout.getvalue(), "")

    def test_controlled_input_error_still_returns_its_own_code(self):
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            code = yr.main(["audit", "--resume", "missing-file-for-t2.md"])
        self.assertEqual(code, 3)
        text = stderr.getvalue()
        self.assertIn("[YRS-INPUT-001]", text)
        self.assertNotIn("YRS-INTERNAL-001", text)


if __name__ == "__main__":
    unittest.main()
