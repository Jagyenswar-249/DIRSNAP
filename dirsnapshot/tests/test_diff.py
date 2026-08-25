"""
Unit tests for dirsnap.diff module.
"""
import io
import sys
import unittest

from dirsnap.diff import compare, compare_snapshots, format_bytes, print_diff


class TestDiff(unittest.TestCase):
    def test_compare_set_theory(self):
        # Base snapshot files
        snap1 = {
            "file_kept.txt": {"hash": "hash111", "size": 100},
            "file_modified.txt": {"hash": "hash222", "size": 200},
            "file_deleted.txt": {"hash": "hash333", "size": 300},
        }

        # Target snapshot files
        snap2 = {
            "file_kept.txt": {"hash": "hash111", "size": 100},  # Unmodified
            "file_modified.txt": {"hash": "hash999", "size": 250},  # Modified
            "file_added.txt": {"hash": "hash444", "size": 400},  # Added
        }

        result = compare(snap1, snap2)

        self.assertEqual(result["added"], ["file_added.txt"])
        self.assertEqual(result["deleted"], ["file_deleted.txt"])
        self.assertEqual(result["modified"], ["file_modified.txt"])
        self.assertEqual(result["unmodified"], ["file_kept.txt"])

        self.assertEqual(result["counts"]["added"], 1)
        self.assertEqual(result["counts"]["deleted"], 1)
        self.assertEqual(result["counts"]["modified"], 1)
        self.assertEqual(result["counts"]["unmodified"], 1)

        # Net size delta: (+400 added) + (+50 modified) - (300 deleted) = +150
        self.assertEqual(result["sizes"]["net_size_delta"], 150)
        self.assertEqual(result["sizes"]["bytes_added"], 400)
        self.assertEqual(result["sizes"]["bytes_deleted"], 300)

    def test_format_bytes(self):
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(1024), "1.0 KB")
        self.assertEqual(format_bytes(1024 * 1024 * 5), "5.0 MB")
        self.assertEqual(format_bytes(1024 * 1024 * 1024 * 2), "2.0 GB")

    def test_print_diff_output(self):
        snap1 = {"a.txt": {"hash": "h1", "size": 10}}
        snap2 = {"a.txt": {"hash": "h2", "size": 20}, "b.txt": {"hash": "h3", "size": 30}}
        result = compare(snap1, snap2)

        # Capture stdout
        old_stdout = sys.stdout
        captured = io.StringIO()
        try:
            sys.stdout = captured
            print_diff(result, snap1, snap2, detailed=True, use_color=False)
        finally:
            sys.stdout = old_stdout

        output = captured.getvalue()
        self.assertIn("DIRSNAPSHOT DIFF REPORT", output)
        self.assertIn("ADDED FILES", output)
        self.assertIn("b.txt", output)
        self.assertIn("MODIFIED FILES", output)
        self.assertIn("a.txt", output)
        self.assertIn("SUMMARY STATS", output)


if __name__ == "__main__":
    unittest.main()
