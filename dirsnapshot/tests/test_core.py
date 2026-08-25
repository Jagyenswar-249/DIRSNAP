"""
Unit tests for dirsnap.core module.
"""
import hashlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from dirsnap.core import (
    CHUNK_SIZE,
    generate_snapshot,
    hash_file,
    is_ignored,
    normalize_path,
)


class TestCoreEngine(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="dirsnap_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_normalize_path_windows_and_posix(self):
        # Fake Windows paths
        win_path = r"C:\Users\jstar\project\src\utils\helper.py"
        win_base = r"C:\Users\jstar\project"
        self.assertEqual(normalize_path(win_path, win_base), "src/utils/helper.py")

        # Nested relative Windows path
        win_rel = r"foo\bar\baz.txt"
        self.assertEqual(normalize_path(win_rel), "foo/bar/baz.txt")

        # POSIX path
        posix_path = "/var/log/nginx/access.log"
        posix_base = "/var/log"
        self.assertEqual(normalize_path(posix_path, posix_base), "nginx/access.log")

        # Redundant separators and dot segments
        messy_path = r"a\\b\/c/./d\file.json"
        self.assertEqual(normalize_path(messy_path), "a/b/c/d/file.json")

    def test_hash_file_correctness_and_chunking(self):
        # Create a test file with known contents
        test_file = os.path.join(self.test_dir, "sample.txt")
        test_data = b"DirSnapshot zero-dependency hashing test" * 1000
        with open(test_file, "wb") as f:
            f.write(test_data)

        expected_hash = hashlib.sha256(test_data).hexdigest()
        file_hash, size, mtime, error = hash_file(test_file)

        self.assertIsNone(error)
        self.assertEqual(file_hash, expected_hash)
        self.assertEqual(size, len(test_data))
        self.assertGreater(mtime, 0)

    def test_hash_file_non_existent_and_error_handling(self):
        non_existent = os.path.join(self.test_dir, "does_not_exist.bin")
        file_hash, size, mtime, error = hash_file(non_existent)
        self.assertIsNone(file_hash)
        self.assertIsNotNone(error)

    def test_is_ignored(self):
        patterns = [".git/*", "*.pyc", "__pycache__"]
        self.assertTrue(is_ignored(".git/config", patterns))
        self.assertTrue(is_ignored("src/__pycache__/module.cpython-312.pyc", patterns))
        self.assertTrue(is_ignored("cache/temp.pyc", patterns))
        self.assertFalse(is_ignored("src/main.py", patterns))

    def test_generate_snapshot_multi_threaded(self):
        # Populate nested directory structure
        files_to_create = {
            "root_file.txt": b"Hello World",
            "nested/sub/data.json": b'{"status": "ok"}',
            "nested/another.py": b"print('test')",
            "nested/sub/deep/binary.bin": os.urandom(1024 * 50),  # 50 KB
        }

        for rel_path, data in files_to_create.items():
            full_p = Path(self.test_dir) / rel_path
            full_p.parent.mkdir(parents=True, exist_ok=True)
            with open(full_p, "wb") as f:
                f.write(data)

        # Generate snapshot using 4 worker threads
        snapshot = generate_snapshot(self.test_dir, max_workers=4)

        self.assertEqual(snapshot["format_version"], "1.0")
        self.assertEqual(snapshot["total_files"], len(files_to_create))
        self.assertIn("nested/sub/data.json", snapshot["files"])
        self.assertIn("root_file.txt", snapshot["files"])
        self.assertIn("nested/sub/deep/binary.bin", snapshot["files"])

        # Check hash matching
        expected_root_hash = hashlib.sha256(b"Hello World").hexdigest()
        self.assertEqual(snapshot["files"]["root_file.txt"]["hash"], expected_root_hash)
        self.assertEqual(snapshot["files"]["root_file.txt"]["size"], len(b"Hello World"))
        self.assertEqual(len(snapshot["errors"]), 0)


if __name__ == "__main__":
    unittest.main()
