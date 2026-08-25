"""
Command-line interface (CLI) for DirSnapshot.
Connects terminal commands to core scanning, persistence storage, and diff engine.
100% Standard Library: argparse, sys, os, time, json, pathlib.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

# Support intra-package imports both in normal package execution and inside zipapp
try:
    from dirsnap.__init__ import __version__
    from dirsnap.core import DEFAULT_IGNORE_PATTERNS, generate_snapshot, normalize_path
    from dirsnap.diff import (
        BOLD,
        BRIGHT_CYAN,
        BRIGHT_GREEN,
        BRIGHT_RED,
        BRIGHT_YELLOW,
        DIM,
        RESET,
        compare_snapshots,
        enable_windows_ansi,
        format_bytes,
        print_diff,
    )
    from dirsnap.storage import (
        delete_snapshot,
        get_storage_dir,
        list_snapshots,
        load_snapshot,
        save_snapshot,
    )
except (ImportError, ValueError):
    from __init__ import __version__
    from core import DEFAULT_IGNORE_PATTERNS, generate_snapshot, normalize_path
    from diff import (
        BOLD,
        BRIGHT_CYAN,
        BRIGHT_GREEN,
        BRIGHT_RED,
        BRIGHT_YELLOW,
        DIM,
        RESET,
        compare_snapshots,
        enable_windows_ansi,
        format_bytes,
        print_diff,
    )
    from storage import (
        delete_snapshot,
        get_storage_dir,
        list_snapshots,
        load_snapshot,
        save_snapshot,
    )


def handle_create(args: argparse.Namespace) -> int:
    """
    Executes snapshot creation for the specified directory.
    """
    target_path = Path(args.path).resolve()
    if not target_path.exists():
        print(f"\033[91m[!] Error: Target path '{args.path}' does not exist.\033[0m", file=sys.stderr)
        return 1

    if not target_path.is_dir():
        print(f"\033[91m[!] Error: Target path '{args.path}' is not a directory.\033[0m", file=sys.stderr)
        return 1

    # Prepare snapshot name
    if args.name:
        snap_name = args.name
    elif args.output:
        snap_name = Path(args.output).stem
    else:
        # Default name: <dirname>-<YYYYMMDD-HHMMSS>
        dir_name = target_path.name or "root"
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        snap_name = f"{dir_name}-{ts}"

    ignore_patterns = list(DEFAULT_IGNORE_PATTERNS)
    if args.exclude:
        ignore_patterns.extend(args.exclude)

    if not args.quiet:
        print(f"\033[1m\033[96m[*] DirSnapshot:\033[0m Scanning directory '{target_path}'...")
        print(f"[*] Max workers: {args.workers or 'auto'} | Algorithm: {args.algo}")

    def progress(completed: int, total: int, current_file: str):
        if not args.quiet:
            pct = (completed / total * 100) if total > 0 else 100
            file_display = (current_file[:45] + "...") if len(current_file) > 48 else current_file
            sys.stdout.write(f"\r\033[K[*] Hashing files: [{completed}/{total}] ({pct:.1f}%) {file_display}")
            sys.stdout.flush()

    snapshot_data = generate_snapshot(
        target_dir=str(target_path),
        max_workers=args.workers,
        algorithm=args.algo,
        ignore_patterns=ignore_patterns,
        progress_callback=progress if not args.quiet else None,
    )

    if not args.quiet and snapshot_data["total_files"] > 0:
        print()  # Newline after progress bar

    # Save snapshot
    target_destination = args.output if args.output else snap_name
    saved_path = save_snapshot(target_destination, snapshot_data)

    if not args.quiet:
        print(f"\033[92m\033[1m[+] Snapshot created successfully!\033[0m")
        print(f"  * Name / Location: \033[1m{saved_path}\033[0m")
        print(f"  * Files indexed:   {snapshot_data['total_files']:,}")
        print(f"  * Total size:      {format_bytes(snapshot_data['total_size_bytes'])}")
        print(f"  * Duration:        {snapshot_data['scan_duration_seconds']:.2f}s ({snapshot_data['workers_used']} threads)")

        if snapshot_data["errors"]:
            print(f"\n\033[93m[!] Warnings ({len(snapshot_data['errors'])} files skipped/errored):\033[0m")
            for p, err in list(snapshot_data["errors"].items())[:5]:
                print(f"    - {p}: {err}")
            if len(snapshot_data["errors"]) > 5:
                print(f"    ... and {len(snapshot_data['errors']) - 5} more")

    return 0


def _resolve_or_create_snapshot(target: str, args: argparse.Namespace) -> dict:
    """
    Helper to resolve a snapshot identifier:
    If it's an existing directory, generates an on-the-fly ephemeral snapshot.
    Otherwise, loads it from ~/.dirsnapshot or file path.
    """
    p = Path(target)
    if p.is_dir():
        if not args.quiet:
            print(f"[*] Generating on-the-fly snapshot for active directory '{target}'...")
        ignore_patterns = list(DEFAULT_IGNORE_PATTERNS)
        if hasattr(args, "exclude") and args.exclude:
            ignore_patterns.extend(args.exclude)
        return generate_snapshot(str(p.resolve()), ignore_patterns=ignore_patterns)

    # Load existing snapshot
    data, _ = load_snapshot(target)
    return data


def handle_compare(args: argparse.Namespace) -> int:
    """
    Compares two snapshots (or a snapshot and an active directory).
    """
    try:
        snap1_data = _resolve_or_create_snapshot(args.snap1, args)
    except FileNotFoundError:
        print(f"\033[91m[!] Error: Base snapshot or directory '{args.snap1}' could not be found.\033[0m", file=sys.stderr)
        print(f"    Use 'dirsnap list' to view available saved snapshots.", file=sys.stderr)
        return 1
    except ValueError as ve:
        print(f"\033[91m[!] Error loading '{args.snap1}': {ve}\033[0m", file=sys.stderr)
        return 1

    try:
        snap2_data = _resolve_or_create_snapshot(args.snap2, args)
    except FileNotFoundError:
        print(f"\033[91m[!] Error: Target snapshot or directory '{args.snap2}' could not be found.\033[0m", file=sys.stderr)
        print(f"    Use 'dirsnap list' to view available saved snapshots.", file=sys.stderr)
        return 1
    except ValueError as ve:
        print(f"\033[91m[!] Error loading '{args.snap2}': {ve}\033[0m", file=sys.stderr)
        return 1

    diff_result = compare_snapshots(snap1_data, snap2_data)

    if args.json:
        print(json.dumps(diff_result, indent=2))
        return 0

    use_color = not args.no_color and sys.stdout.isatty()
    # If forced by environment or terminal
    if not args.no_color and os.environ.get("FORCE_COLOR"):
        use_color = True

    print_diff(
        diff_result,
        snap1_files=snap1_data.get("files", {}),
        snap2_files=snap2_data.get("files", {}),
        detailed=args.detailed,
        use_color=not args.no_color,
    )

    # Exit code: 0 if identical, 2 if changes detected (standard diff exit code convention)
    counts = diff_result["counts"]
    return 2 if (counts["added"] or counts["deleted"] or counts["modified"]) else 0


def handle_list(args: argparse.Namespace) -> int:
    """
    Lists all snapshots in ~/.dirsnapshot.
    """
    snapshots = list_snapshots()
    storage_dir = get_storage_dir()

    print(f"\n\033[1m\033[96mDirSnapshot Repository:\033[0m {storage_dir}")
    if not snapshots:
        print("\n  \033[2m(No snapshots found. Run 'dirsnap create <path>' to make one)\033[0m\n")
        return 0

    print(f"\033[1m{'NAME':<28} {'FILES':<10} {'TOTAL SIZE':<14} {'CREATED AT (UTC)':<24}\033[0m")
    print("-" * 78)

    for snap in snapshots:
        created_str = str(snap["created_at"])
        if "T" in created_str:
            created_str = created_str.split(".")[0].replace("T", " ")

        print(
            f"\033[1m{snap['name']:<28}\033[0m "
            f"{snap['total_files']:<10} "
            f"{format_bytes(snap['total_size_bytes']):<14} "
            f"\033[2m{created_str:<24}\033[0m"
        )
    print()
    return 0


def handle_show(args: argparse.Namespace) -> int:
    """
    Shows detailed contents and metadata of a saved snapshot.
    """
    try:
        data, path = load_snapshot(args.name)
    except FileNotFoundError:
        print(f"\033[91m[!] Error: Snapshot '{args.name}' not found.\033[0m", file=sys.stderr)
        return 1
    except ValueError as ve:
        print(f"\033[91m[!] Error reading '{args.name}': {ve}\033[0m", file=sys.stderr)
        return 1

    print(f"\n\033[1m\033[96mSnapshot Details:\033[0m {path}")
    print(f"  * Root Path:     {data.get('root_path', 'N/A')}")
    print(f"  * Created At:    {data.get('created_at', 'N/A')}")
    print(f"  * Total Files:   {data.get('total_files', len(data.get('files', {}))):,}")
    print(f"  * Total Size:    {format_bytes(data.get('total_size_bytes', 0))}")
    print(f"  * Scan Duration: {data.get('scan_duration_seconds', 'N/A')}s")
    print(f"  * Algorithm:     {data.get('algorithm', 'sha256')}")

    files = data.get("files", {})
    if args.files and files:
        print(f"\n\033[1mIndexed Files ({len(files)}):\033[0m")
        for rel_p, meta in list(files.items())[: args.limit]:
            h = (meta.get("hash") or "")[:12]
            sz = format_bytes(meta.get("size"))
            print(f"  \033[2m[{h}]\033[0m  {sz:>10}  {rel_p}")
        if len(files) > args.limit:
            print(f"  \033[2m... and {len(files) - args.limit} more files (use --limit to show more)\033[0m")
    print()
    return 0


def handle_delete(args: argparse.Namespace) -> int:
    """
    Deletes a snapshot from ~/.dirsnapshot.
    """
    if delete_snapshot(args.name):
        print(f"\033[92m[+] Successfully deleted snapshot '{args.name}'.\033[0m")
        return 0
    else:
        print(f"\033[91m[!] Error: Snapshot '{args.name}' could not be found.\033[0m", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    """
    Builds the top-level argument parser with subcommands.
    """
    parser = argparse.ArgumentParser(
        prog="dirsnap",
        description="DirSnapshot: High-performance, zero-dependency directory snapshot and diffing engine.",
        epilog="Examples:\n"
               "  dirsnap create .\n"
               "  dirsnap create ./src --name v1.0\n"
               "  dirsnap compare v1.0 .\n"
               "  dirsnap compare snap_old.json snap_new.json --detailed\n"
               "  dirsnap list\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # Command: create
    parser_create = subparsers.add_parser("create", help="Create a new directory snapshot")
    parser_create.add_argument("path", nargs="?", default=".", help="Directory to scan (default: current directory '.')")
    parser_create.add_argument("-n", "--name", help="Name for the snapshot in ~/.dirsnapshot")
    parser_create.add_argument("-o", "--output", help="Explicit file path to write snapshot JSON")
    parser_create.add_argument("-w", "--workers", type=int, default=None, help="Number of concurrent hashing worker threads")
    parser_create.add_argument("-a", "--algo", default="sha256", choices=["sha256", "sha1", "md5", "sha512"], help="Hashing algorithm (default: sha256)")
    parser_create.add_argument("-e", "--exclude", action="append", help="Glob pattern to exclude (can be repeated)")
    parser_create.add_argument("-q", "--quiet", action="store_true", help="Suppress progress output")

    # Command: compare
    parser_compare = subparsers.add_parser("compare", help="Compare two snapshots or a snapshot with active directory")
    parser_compare.add_argument("snap1", help="Base snapshot name, JSON path, or directory")
    parser_compare.add_argument("snap2", help="Target snapshot name, JSON path, or directory")
    parser_compare.add_argument("-d", "--detailed", action="store_true", help="Show hash and size transitions for modified files")
    parser_compare.add_argument("--no-color", action="store_true", help="Disable ANSI color output")
    parser_compare.add_argument("--json", action="store_true", help="Output raw diff in JSON format")
    parser_compare.add_argument("-e", "--exclude", action="append", help="Glob pattern to exclude when scanning active directories")
    parser_compare.add_argument("-q", "--quiet", action="store_true", help="Quiet mode")

    # Command: list
    subparsers.add_parser("list", help="List all saved snapshots in ~/.dirsnapshot")

    # Command: show
    parser_show = subparsers.add_parser("show", help="Show details of a saved snapshot")
    parser_show.add_argument("name", help="Name or file path of the snapshot")
    parser_show.add_argument("-f", "--files", action="store_true", default=True, help="List indexed files (default: true)")
    parser_show.add_argument("-l", "--limit", type=int, default=50, help="Max files to display (default: 50)")

    # Command: delete
    parser_delete = subparsers.add_parser("delete", help="Delete a saved snapshot")
    parser_delete.add_argument("name", help="Name of snapshot in ~/.dirsnapshot to delete")

    return parser


def main(args: Optional[List[str]] = None) -> int:
    """
    Main CLI dispatcher.
    """
    if args is None:
        args = sys.argv[1:]

    # Reconfigure stdout/stderr if possible for UTF-8 compatibility
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    enable_windows_ansi()
    parser = build_parser()

    if not args:
        parser.print_help()
        return 0

    try:
        parsed_args = parser.parse_args(args)
    except SystemExit as se:
        return int(se.code) if isinstance(se.code, int) else (0 if se.code is None else 1)

    if parsed_args.command == "create":
        return handle_create(parsed_args)
    elif parsed_args.command == "compare":
        return handle_compare(parsed_args)
    elif parsed_args.command == "list":
        return handle_list(parsed_args)
    elif parsed_args.command == "show":
        return handle_show(parsed_args)
    elif parsed_args.command == "delete":
        return handle_delete(parsed_args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
