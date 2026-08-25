"""
Storage and persistence module for DirSnapshot.
Handles atomic JSON writes, schema validation, and snapshot repository in ~/.dirsnapshot.
100% Standard Library: json, pathlib, os, tempfile.
"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

STORAGE_DIR_NAME = ".dirsnapshot"


def get_storage_dir() -> Path:
    """
    Resolves the base storage directory ~/.dirsnapshot and ensures it exists.
    """
    storage_path = Path.home() / STORAGE_DIR_NAME
    storage_path.mkdir(parents=True, exist_ok=True)
    return storage_path


def resolve_snapshot_path(name_or_path: str) -> Path:
    """
    Resolves a snapshot identifier to a Path object.
    Checks:
      1. Direct file path as provided
      2. Direct file path with '.json' extension
      3. ~/.dirsnapshot/<name>
      4. ~/.dirsnapshot/<name>.json
    """
    p = Path(name_or_path)

    # If user passed a direct path that exists
    if p.is_file():
        return p.resolve()

    # If user passed a direct path without .json that exists with .json
    p_json = Path(f"{name_or_path}.json")
    if p_json.is_file():
        return p_json.resolve()

    # Check ~/.dirsnapshot
    storage_dir = get_storage_dir()
    storage_file = storage_dir / name_or_path
    if storage_file.is_file():
        return storage_file.resolve()

    storage_file_json = storage_dir / f"{name_or_path}.json"
    if storage_file_json.is_file():
        return storage_file_json.resolve()

    # If it doesn't exist yet, return the default storage target path
    if str(p).endswith(".json") or ("/" in name_or_path or "\\" in name_or_path):
        return p.resolve()
    return (storage_dir / f"{name_or_path}.json").resolve()


def save_snapshot(
    name_or_path: str,
    snapshot_data: Dict[str, Any],
    indent: int = 2,
) -> Path:
    """
    Saves snapshot data to JSON using atomic write to avoid data corruption.
    Uses indent=2 for human readability and easy version control.
    """
    target_path = resolve_snapshot_path(name_or_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    # Atomic write pattern: write to a temporary file in same directory, then rename
    temp_fd, temp_path_str = tempfile.mkstemp(
        dir=target_path.parent,
        prefix=".snap_tmp_",
        suffix=".json"
    )

    try:
        with os.fdopen(temp_fd, "w", encoding="utf-8") as f:
            json.dump(snapshot_data, f, indent=indent, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())

        # Atomically replace target file
        os.replace(temp_path_str, str(target_path))
    except Exception:
        if os.path.exists(temp_path_str):
            try:
                os.remove(temp_path_str)
            except OSError:
                pass
        raise

    return target_path


def load_snapshot(name_or_path: str) -> Tuple[Dict[str, Any], Path]:
    """
    Loads snapshot data from a name or filepath.

    Returns:
        Tuple of (snapshot_dictionary, resolved_path)
    Raises:
        FileNotFoundError: If the snapshot cannot be found.
        ValueError: If the file is not valid JSON or lacks snapshot structure.
    """
    target_path = resolve_snapshot_path(name_or_path)

    if not target_path.exists() or not target_path.is_file():
        raise FileNotFoundError(
            f"Snapshot '{name_or_path}' could not be found at '{target_path}'"
        )

    try:
        with open(target_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as jde:
        raise ValueError(f"Corrupted snapshot JSON in '{target_path}': {jde}")
    except Exception as e:
        raise IOError(f"Failed to read snapshot file '{target_path}': {e}")

    if not isinstance(data, dict) or "files" not in data:
        raise ValueError(
            f"Invalid snapshot format in '{target_path}': missing 'files' key"
        )

    return data, target_path


def list_snapshots() -> List[Dict[str, Any]]:
    """
    Scans ~/.dirsnapshot and returns metadata list for all stored snapshots.
    """
    storage_dir = get_storage_dir()
    snapshots: List[Dict[str, Any]] = []

    for file_path in storage_dir.glob("*.json"):
        try:
            stat_info = file_path.stat()
            snap_name = file_path.stem

            # Try to read header metadata without parsing entire huge file
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            snapshots.append({
                "name": snap_name,
                "file_path": str(file_path),
                "created_at": data.get("created_at", "Unknown"),
                "total_files": data.get("total_files", len(data.get("files", {}))),
                "total_size_bytes": data.get("total_size_bytes", 0),
                "disk_size_bytes": stat_info.st_size,
                "algorithm": data.get("algorithm", "sha256"),
                "root_path": data.get("root_path", "Unknown"),
            })
        except Exception:
            # If a file is unreadable, still list with basic stat
            snapshots.append({
                "name": file_path.stem,
                "file_path": str(file_path),
                "created_at": "Unreadable",
                "total_files": 0,
                "total_size_bytes": 0,
                "disk_size_bytes": file_path.stat().st_size,
                "algorithm": "Unknown",
                "root_path": "Unknown",
            })

    # Sort descending by created_at or name
    snapshots.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return snapshots


def delete_snapshot(name_or_path: str) -> bool:
    """
    Deletes a snapshot file from ~/.dirsnapshot or explicit path.
    """
    target_path = resolve_snapshot_path(name_or_path)
    if target_path.exists() and target_path.is_file():
        target_path.unlink()
        return True
    return False
