"""
Unit tests for dirsnap.storage module.
"""
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from dirsnap.storage import (
    delete_snapshot,
    get_storage_dir,
    list_snapshots,
    load_snapshot,
    resolve_snapshot_path,
    save_snapshot,
)


class TestStorage(unittest.TestCase):
    def setUp(self):
        self.temp_home = tempfile.mkdtemp(prefix="dirsnap_home_")
        self.mock_patcher = patch("pathlib.Path.home", return_value=Path(self.temp_home))
        self.mock_patcher.start()

    def tearDown(self):
        self.mock_patcher.stop()
        if os.path.exists(self.temp_home):
            shutil.rmtree(self.temp_home, ignore_errors=True)

    def test_get_storage_dir_creates_dir(self):
        storage_dir = get_storage_dir()
        self.assertTrue(storage_dir.exists())
        self.assertTrue(storage_dir.is_dir())
        self.assertEqual(str(storage_dir), str(Path(self.temp_home) / ".dirsnapshot"))

    def test_save_and_load_snapshot(self):
        dummy_data = {
            "format_version": "1.0",
            "created_at": "2026-08-25T12:00:00Z",
            "root_path": "project/src",
            "total_files": 2,
            "total_size_bytes": 2048,
            "files": {
                "main.py": {"hash": "abc12345", "size": 1024, "mtime": 100.0},
                "utils.py": {"hash": "def67890", "size": 1024, "mtime": 101.0},
            },
        }

        # Save snapshot as 'release-v1'
        saved_path = save_snapshot("release-v1", dummy_data)
        self.assertTrue(saved_path.exists())
        self.assertTrue(str(saved_path).endswith("release-v1.json"))

        # Load snapshot by name
        loaded_data, path = load_snapshot("release-v1")
        self.assertEqual(path, saved_path)
        self.assertEqual(loaded_data["total_files"], 2)
        self.assertEqual(loaded_data["files"]["main.py"]["hash"], "abc12345")

        # Load snapshot by direct path
        loaded_data2, path2 = load_snapshot(str(saved_path))
        self.assertEqual(loaded_data2["files"]["utils.py"]["hash"], "def67890")

    def test_list_and_delete_snapshots(self):
        dummy_data = {"files": {}, "total_files": 0, "total_size_bytes": 0}
        save_snapshot("snap1", dummy_data)
        save_snapshot("snap2", dummy_data)

        snaps = list_snapshots()
        snap_names = [s["name"] for s in snaps]
        self.assertIn("snap1", snap_names)
        self.assertIn("snap2", snap_names)

        # Delete snap1
        deleted = delete_snapshot("snap1")
        self.assertTrue(deleted)

        remaining_snaps = list_snapshots()
        remaining_names = [s["name"] for s in remaining_snaps]
        self.assertNotIn("snap1", remaining_names)
        self.assertIn("snap2", remaining_names)

    def test_load_non_existent_and_invalid(self):
        with self.assertRaises(FileNotFoundError):
            load_snapshot("does_not_exist_snapshot")

        # Test corrupt JSON file
        corrupt_path = get_storage_dir() / "corrupt.json"
        with open(corrupt_path, "w") as f:
            f.write("{ invalid json")

        with self.assertRaises(ValueError):
            load_snapshot("corrupt")


if __name__ == "__main__":
    unittest.main()
