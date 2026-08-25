"""
Diff logic module for DirSnapshot.
Pure set-theory snapshot comparison and rich ANSI color-coded reporting.
100% Standard Library: os, sys, typing.
"""
import os
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

# Raw ANSI escape codes for stunning, zero-dependency terminal styling
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
ITALIC = "\033[3m"
UNDERLINE = "\033[4m"

# Standard Foreground Colors
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"

# Bright Foreground Colors
BRIGHT_RED = "\033[91m"
BRIGHT_GREEN = "\033[92m"
BRIGHT_YELLOW = "\033[93m"
BRIGHT_CYAN = "\033[96m"
BRIGHT_WHITE = "\033[97m"

# Background Accents
BG_DARK = "\033[48;5;235m"


def enable_windows_ansi():
    """
    Enables Virtual Terminal Processing in Windows 10/11 console
    using ctypes standard library without third-party colorama.
    """
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            # STD_OUTPUT_HANDLE = -11
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
                mode.value |= 0x0004
                kernel32.SetConsoleMode(handle, mode)
        except Exception:
            # Fallback: os.system("") triggers Windows VT100 mode in modern cmd/powershell
            os.system("")


def format_bytes(size_bytes: Optional[int]) -> str:
    """
    Converts bytes into human-readable format (B, KB, MB, GB).
    """
    if size_bytes is None:
        return "0 B"
    size = float(size_bytes)
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if abs(size) < 1024.0 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size_bytes} B"


def compare(
    snap1_files: Dict[str, Dict[str, Any]],
    snap2_files: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Compares two snapshot file dictionaries using pure set theory.

    Returns:
        Dictionary containing added, deleted, modified, unmodified sets and details.
    """
    set1: Set[str] = set(snap1_files.keys())
    set2: Set[str] = set(snap2_files.keys())

    # Set operations
    added_paths: Set[str] = set2 - set1
    deleted_paths: Set[str] = set1 - set2
    common_paths: Set[str] = set1 & set2

    modified_paths: Set[str] = set()
    unmodified_paths: Set[str] = set()

    for path in common_paths:
        h1 = snap1_files[path].get("hash")
        h2 = snap2_files[path].get("hash")
        if h1 != h2:
            modified_paths.add(path)
        else:
            unmodified_paths.add(path)

    # Calculate size deltas
    bytes_added = sum(snap2_files[p].get("size", 0) or 0 for p in added_paths)
    bytes_deleted = sum(snap1_files[p].get("size", 0) or 0 for p in deleted_paths)

    bytes_modified_old = sum(snap1_files[p].get("size", 0) or 0 for p in modified_paths)
    bytes_modified_new = sum(snap2_files[p].get("size", 0) or 0 for p in modified_paths)
    net_modified_delta = bytes_modified_new - bytes_modified_old

    total_old_bytes = sum(snap1_files[p].get("size", 0) or 0 for p in set1)
    total_new_bytes = sum(snap2_files[p].get("size", 0) or 0 for p in set2)
    net_size_delta = total_new_bytes - total_old_bytes

    return {
        "added": sorted(list(added_paths)),
        "deleted": sorted(list(deleted_paths)),
        "modified": sorted(list(modified_paths)),
        "unmodified": sorted(list(unmodified_paths)),
        "counts": {
            "added": len(added_paths),
            "deleted": len(deleted_paths),
            "modified": len(modified_paths),
            "unmodified": len(unmodified_paths),
            "total_before": len(set1),
            "total_after": len(set2),
        },
        "sizes": {
            "bytes_added": bytes_added,
            "bytes_deleted": bytes_deleted,
            "bytes_modified_old": bytes_modified_old,
            "bytes_modified_new": bytes_modified_new,
            "net_size_delta": net_size_delta,
            "total_before": total_old_bytes,
            "total_after": total_new_bytes,
        },
    }


def compare_snapshots(
    snap1: Dict[str, Any],
    snap2: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compares two full snapshot documents.
    """
    files1 = snap1.get("files", {})
    files2 = snap2.get("files", {})
    diff_result = compare(files1, files2)
    diff_result["meta1"] = {
        "created_at": snap1.get("created_at", "Unknown"),
        "root_path": snap1.get("root_path", "Unknown"),
        "total_files": snap1.get("total_files", len(files1)),
    }
    diff_result["meta2"] = {
        "created_at": snap2.get("created_at", "Unknown"),
        "root_path": snap2.get("root_path", "Unknown"),
        "total_files": snap2.get("total_files", len(files2)),
    }
    return diff_result


def print_diff(
    diff_result: Dict[str, Any],
    snap1_files: Optional[Dict[str, Dict[str, Any]]] = None,
    snap2_files: Optional[Dict[str, Dict[str, Any]]] = None,
    detailed: bool = False,
    use_color: bool = True,
) -> None:
    """
    Renders formatted, color-coded ANSI terminal diff output.
    """
    if use_color:
        enable_windows_ansi()

    c_reset = RESET if use_color else ""
    c_bold = BOLD if use_color else ""
    c_dim = DIM if use_color else ""
    c_red = BRIGHT_RED if use_color else ""
    c_green = BRIGHT_GREEN if use_color else ""
    c_yellow = BRIGHT_YELLOW if use_color else ""
    c_cyan = BRIGHT_CYAN if use_color else ""
    c_white = BRIGHT_WHITE if use_color else ""

    counts = diff_result["counts"]
    sizes = diff_result["sizes"]
    added = diff_result["added"]
    deleted = diff_result["deleted"]
    modified = diff_result["modified"]

    total_changes = counts["added"] + counts["deleted"] + counts["modified"]

    print(f"\n{c_bold}{c_cyan}======================================================{c_reset}")
    print(f"{c_bold}{c_white}                DIRSNAPSHOT DIFF REPORT               {c_reset}")
    print(f"{c_bold}{c_cyan}======================================================{c_reset}")

    if "meta1" in diff_result and "meta2" in diff_result:
        m1, m2 = diff_result["meta1"], diff_result["meta2"]
        print(f" {c_dim}Base  (Old):{c_reset} {m1['root_path']} {c_dim}({m1['created_at']}){c_reset}")
        print(f" {c_dim}Target(New):{c_reset} {m2['root_path']} {c_dim}({m2['created_at']}){c_reset}")
        print(f"{c_cyan}------------------------------------------------------{c_reset}")

    if total_changes == 0:
        print(f"\n {c_green}{c_bold}[OK] Directories are identical! No file changes detected.{c_reset}\n")
        print(f" Total files: {counts['total_after']} ({format_bytes(sizes['total_after'])})")
        print(f"{c_cyan}======================================================{c_reset}\n")
        return

    # Section 1: Added Files
    if added:
        print(f"\n{c_green}{c_bold}[+] ADDED FILES ({len(added)}){c_reset}")
        for path in added:
            size_str = ""
            if snap2_files and path in snap2_files:
                size_str = f" {c_dim}({format_bytes(snap2_files[path].get('size'))}){c_reset}"
            print(f"  {c_green}+{c_reset} {path}{size_str}")

    # Section 2: Deleted Files
    if deleted:
        print(f"\n{c_red}{c_bold}[-] DELETED FILES ({len(deleted)}){c_reset}")
        for path in deleted:
            size_str = ""
            if snap1_files and path in snap1_files:
                size_str = f" {c_dim}({format_bytes(snap1_files[path].get('size'))}){c_reset}"
            print(f"  {c_red}-{c_reset} {path}{size_str}")

    # Section 3: Modified Files
    if modified:
        print(f"\n{c_yellow}{c_bold}[~] MODIFIED FILES ({len(modified)}){c_reset}")
        for path in modified:
            detail_str = ""
            if snap1_files and snap2_files and path in snap1_files and path in snap2_files:
                old_sz = snap1_files[path].get("size", 0)
                new_sz = snap2_files[path].get("size", 0)
                sz_diff = (new_sz or 0) - (old_sz or 0)
                sign = "+" if sz_diff > 0 else ""
                diff_label = f"{sign}{format_bytes(sz_diff)}" if sz_diff != 0 else "size unchanged"
                old_h = (snap1_files[path].get("hash") or "")[:8]
                new_h = (snap2_files[path].get("hash") or "")[:8]

                if detailed:
                    detail_str = f"\n      {c_dim}Hash:{c_reset} {old_h} -> {new_h} | {c_dim}Size:{c_reset} {format_bytes(old_sz)} -> {format_bytes(new_sz)} ({diff_label})"
                else:
                    detail_str = f" {c_dim}[{old_h}..{new_h}, {diff_label}]{c_reset}"

            print(f"  {c_yellow}~{c_reset} {path}{detail_str}")

    # Section 4: Summary Box
    print(f"\n{c_cyan}------------------- SUMMARY STATS --------------------{c_reset}")
    print(f"  Added:      {c_green}{counts['added']:>5}{c_reset}  ({format_bytes(sizes['bytes_added'])})")
    print(f"  Deleted:    {c_red}{counts['deleted']:>5}{c_reset}  ({format_bytes(sizes['bytes_deleted'])})")
    print(f"  Modified:   {c_yellow}{counts['modified']:>5}{c_reset}")
    print(f"  Unchanged:  {c_dim}{counts['unmodified']:>5}{c_reset}")

    net_delta = sizes["net_size_delta"]
    net_sign = "+" if net_delta > 0 else ""
    net_color = c_green if net_delta < 0 else (c_yellow if net_delta > 0 else c_dim)
    print(f"  Net Size:   {net_color}{net_sign}{format_bytes(net_delta)}{c_reset}")
    print(f"{c_bold}{c_cyan}======================================================{c_reset}\n")
