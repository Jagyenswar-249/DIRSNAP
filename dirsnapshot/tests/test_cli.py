"""
Integration and CLI tests for dirsnap.cli.
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dirsnap.cli import main


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="dirsnap_cli_test_")
        self.temp_home = tempfile.mkdtemp(prefix="dirsnap_cli_home_")
        self.mock_patcher = patch("pathlib.Path.home", return_value=Path(self.temp_home))
        self.mock_patcher.start()

        # Create sample directory structure
        self.sample_dir = Path(self.temp_dir) / "sample"
        self.sample_dir.mkdir()
        (self.sample_dir / "file1.txt").write_text("Hello One", encoding="utf-8")
        (self.sample_dir / "file2.txt").write_text("Hello Two", encoding="utf-8")

    def tearDown(self):
        self.mock_patcher.stop()
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        if os.path.exists(self.temp_home):
            shutil.rmtree(self.temp_home, ignore_errors=True)

    def test_cli_help(self):
        old_stdout = sys.stdout
        captured = io.StringIO()
        try:
            sys.stdout = captured
            code = main(["--help"])
        finally:
            sys.stdout = old_stdout

        self.assertEqual(code, 0)
        self.assertIn("DirSnapshot", captured.getvalue())

    def test_cli_full_workflow(self):
        # 1. Create snapshot 'snap-v1'
        code = main(["create", str(self.sample_dir), "--name", "snap-v1", "--quiet"])
        self.assertEqual(code, 0)

        # 2. List snapshots
        captured = io.StringIO()
        old_stdout = sys.stdout
        try:
            sys.stdout = captured
            code = main(["list"])
        finally:
            sys.stdout = old_stdout

        self.assertEqual(code, 0)
        self.assertIn("snap-v1", captured.getvalue())

        # 3. Show snapshot
        captured = io.StringIO()
        try:
            sys.stdout = captured
            code = main(["show", "snap-v1"])
        finally:
            sys.stdout = old_stdout

        self.assertEqual(code, 0)
        self.assertIn("file1.txt", captured.getvalue())
        self.assertIn("file2.txt", captured.getvalue())

        # 4. Compare snap-v1 with self (identical)
        captured = io.StringIO()
        try:
            sys.stdout = captured
            code = main(["compare", "snap-v1", "snap-v1", "--no-color"])
        finally:
            sys.stdout = old_stdout

        self.assertEqual(code, 0)
        self.assertIn("Directories are identical", captured.getvalue())

        # 5. Modify sample dir and compare snap-v1 with active dir
        (self.sample_dir / "file1.txt").write_text("Modified content", encoding="utf-8")
        (self.sample_dir / "file3_new.txt").write_text("Brand new file", encoding="utf-8")
        (self.sample_dir / "file2.txt").unlink()  # delete file2

        captured = io.StringIO()
        try:
            sys.stdout = captured
            code = main(["compare", "snap-v1", str(self.sample_dir), "--no-color", "--quiet"])
        finally:
            sys.stdout = old_stdout

        self.assertEqual(code, 2)  # Changes detected
        output = captured.getvalue()
        self.assertIn("ADDED FILES", output)
        self.assertIn("file3_new.txt", output)
        self.assertIn("DELETED FILES", output)
        self.assertIn("file2.txt", output)
        self.assertIn("MODIFIED FILES", output)
        self.assertIn("file1.txt", output)

        # 6. Delete snapshot
        code = main(["delete", "snap-v1"])
        self.assertEqual(code, 0)

    def test_cli_error_edge_cases(self):
        # Non-existent command
        code = main(["nonexistent_command"])
        self.assertIn(code, (1, 2))

        # Non-existent target directory
        code = main(["create", "/path/to/nonexistent/directory", "--quiet"])
        self.assertEqual(code, 1)

        # Compare missing snapshot
        code = main(["compare", "ghost-snap-1", "ghost-snap-2"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
