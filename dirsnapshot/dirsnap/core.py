"""
Core engine module for DirSnapshot.
Provides high-performance multi-threaded directory hashing and path normalization.
100% Standard Library: hashlib, pathlib, concurrent.futures, os, sys, time, fnmatch.
"""
import fnmatch
import hashlib
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

# Default chunk size for streaming file hashing (64 KB)
CHUNK_SIZE = 64 * 1024

# Default ignore patterns (common bloat / cache dirs that shouldn't pollute diffs by default)
DEFAULT_IGNORE_PATTERNS = [
    ".git",
    ".git/*",
    "__pycache__",
    "*/__pycache__/*",
    "*.pyc",
    ".dirsnapshot",
    "dist",
    "dist/*",
    ".pytest_cache",
    ".DS_Store",
    "Thumbs.db",
]


def normalize_path(path_str: str, base_dir: Optional[str] = None) -> str:
    """
    Normalizes any file path (Windows '\\' or POSIX '/') to a relative POSIX path.
    Guarantees cross-platform consistency for snapshot comparisons.

    Examples:
        normalize_path("C:\\Users\\dev\\project\\src\\main.py", "C:\\Users\\dev\\project")
        -> "src/main.py"
        normalize_path("src\\utils\\helper.py")
        -> "src/utils/helper.py"
    """
    # Replace backslashes with forward slashes for universal parsing
    clean_path = str(path_str).replace("\\", "/")

    if base_dir:
        clean_base = str(base_dir).replace("\\", "/").rstrip("/")
        if clean_path.startswith(clean_base + "/"):
            clean_path = clean_path[len(clean_base) + 1 :]
        elif clean_path == clean_base:
            clean_path = "."

    # Strip any leading slashes or relative prefixes
    parts = [p for p in clean_path.split("/") if p and p != "."]
    normalized = "/".join(parts)
    return normalized if normalized else "."


def hash_file(
    file_path: str,
    chunk_size: int = CHUNK_SIZE,
    algorithm: str = "sha256",
) -> Tuple[Optional[str], Optional[int], Optional[float], Optional[str]]:
    """
    Calculates cryptographic hash of a file using chunked binary streaming.
    Memory-safe: Handles multi-gigabyte files without memory spikes.

    Returns:
        Tuple of (hash_hex, size_bytes, mtime_timestamp, error_message)
    """
    try:
        stat_info = os.stat(file_path)
        size = stat_info.st_size
        mtime = stat_info.st_mtime

        hasher = hashlib.new(algorithm)
        with open(file_path, "rb") as f:
            while chunk := f.read(chunk_size):
                hasher.update(chunk)

        return hasher.hexdigest(), size, mtime, None

    except PermissionError as pe:
        return None, None, None, f"Permission Denied: {pe}"
    except FileNotFoundError:
        return None, None, None, "File Not Found (broken link or deleted during scan)"
    except OSError as oe:
        return None, None, None, f"OS Error: {oe}"
    except Exception as e:
        return None, None, None, f"Unexpected Error: {e}"


def is_ignored(rel_path: str, ignore_patterns: List[str]) -> bool:
    """
    Checks if a relative POSIX path matches any ignore pattern.
    """
    for pattern in ignore_patterns:
        # Check direct pattern match or directory prefix match
        if fnmatch.fnmatch(rel_path, pattern):
            return True
        if fnmatch.fnmatch(os.path.basename(rel_path), pattern):
            return True
        # Check path components
        parts = rel_path.split("/")
        if any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True
    return False


def collect_file_paths(
    target_dir: str,
    ignore_patterns: Optional[List[str]] = None,
) -> Tuple[List[Tuple[str, str]], List[str]]:
    """
    Recursively discovers all regular files in target_dir.

    Returns:
        (list_of_(abs_path, rel_posix_path), list_of_scan_errors)
    """
    patterns = ignore_patterns if ignore_patterns is not None else DEFAULT_IGNORE_PATTERNS
    base_path = Path(target_dir).resolve()
    base_dir_str = str(base_path)

    file_entries: List[Tuple[str, str]] = []
    errors: List[str] = []

    if not base_path.exists():
        errors.append(f"Directory does not exist: {base_dir_str}")
        return file_entries, errors

    if not base_path.is_dir():
        errors.append(f"Target path is not a directory: {base_dir_str}")
        return file_entries, errors

    try:
        for root, dirs, files in os.walk(base_dir_str, topdown=True, onerror=None):
            # Calculate relative dir path for directory filtering
            rel_dir = normalize_path(root, base_dir_str)

            # Filter out ignored directories in-place to prevent scanning subtree
            dirs[:] = [
                d for d in dirs
                if not is_ignored(f"{rel_dir}/{d}" if rel_dir != "." else d, patterns)
            ]

            for file_name in files:
                abs_file = os.path.join(root, file_name)
                rel_file = normalize_path(abs_file, base_dir_str)

                if is_ignored(rel_file, patterns):
                    continue

                file_entries.append((abs_file, rel_file))

    except PermissionError as pe:
        errors.append(f"Permission denied during directory walk: {pe}")
    except OSError as oe:
        errors.append(f"OS error during directory walk: {oe}")

    return file_entries, errors


def generate_snapshot(
    target_dir: str,
    max_workers: Optional[int] = None,
    algorithm: str = "sha256",
    ignore_patterns: Optional[List[str]] = None,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """
    Generates a full snapshot of the target directory using ThreadPoolExecutor.
    Maximizes multi-core I/O and CPU throughput.

    Returns:
        Structured snapshot dictionary with metadata and file hashes.
    """
    start_time = time.perf_counter()
    resolved_root = str(Path(target_dir).resolve())

    # Collect files
    file_entries, scan_errors = collect_file_paths(target_dir, ignore_patterns)
    total_files = len(file_entries)

    # Determine thread count: default to max(4, min(32, (os.cpu_count() or 1) * 2))
    if max_workers is None:
        cpu_count = os.cpu_count() or 4
        workers = min(32, max(4, cpu_count * 2))
    else:
        workers = max(1, max_workers)

    files_data: Dict[str, Dict[str, Any]] = {}
    hashing_errors: Dict[str, str] = {}
    for err in scan_errors:
        hashing_errors["_scan_error"] = err

    completed_count = 0
    total_bytes = 0

    if total_files > 0:
        with ThreadPoolExecutor(max_workers=workers) as executor:
            # Submit hashing tasks
            future_to_file = {
                executor.submit(hash_file, abs_p, CHUNK_SIZE, algorithm): (abs_p, rel_p)
                for abs_p, rel_p in file_entries
            }

            for future in as_completed(future_to_file):
                abs_p, rel_p = future_to_file[future]
                completed_count += 1

                try:
                    file_hash, size, mtime, error = future.result()
                    if error:
                        hashing_errors[rel_p] = error
                    else:
                        files_data[rel_p] = {
                            "hash": file_hash,
                            "size": size,
                            "mtime": mtime,
                        }
                        total_bytes += size or 0
                except Exception as ex:
                    hashing_errors[rel_p] = f"Worker exception: {ex}"

                if progress_callback:
                    progress_callback(completed_count, total_files, rel_p)

    duration = time.perf_counter() - start_time

    snapshot = {
        "format_version": "1.0",
        "algorithm": algorithm,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "root_path": normalize_path(resolved_root),
        "total_files": len(files_data),
        "total_size_bytes": total_bytes,
        "scan_duration_seconds": round(duration, 4),
        "workers_used": workers,
        "files": dict(sorted(files_data.items())),  # Alphabetical deterministic ordering
        "errors": hashing_errors,
    }

    return snapshot
