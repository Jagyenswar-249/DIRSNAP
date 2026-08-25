#!/usr/bin/env python3
"""
Build script to compile DirSnapshot into a single-file executable .pyz using Python's zipapp.
"""
import os
import sys
import zipapp
from pathlib import Path

def build():
    root_dir = Path(__file__).resolve().parent
    source_dir = root_dir / "dirsnap"
    dist_dir = root_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    target_pyz = dist_dir / "dirsnap.pyz"

    print("========================================")
    print("  DirSnapshot Build System (zipapp)")
    print("========================================")
    print(f"[*] Source directory: {source_dir}")
    print(f"[*] Target executable: {target_pyz}")

    if not source_dir.exists():
        print(f"[!] Error: Source directory {source_dir} not found!", file=sys.stderr)
        return 1

    # Compile zipapp with shebang and compression
    try:
        # zipapp supports compressed=True in Python 3.7+
        zipapp.create_archive(
            source=source_dir,
            target=target_pyz,
            interpreter="/usr/bin/env python3",
            compressed=True
        )
    except TypeError:
        # Fallback if compressed argument isn't available
        zipapp.create_archive(
            source=source_dir,
            target=target_pyz,
            interpreter="/usr/bin/env python3"
        )

    size_kb = target_pyz.stat().st_size / 1024
    print(f"[+] Build SUCCESS! Executable created: {target_pyz} ({size_kb:.2f} KB)")
    print("\nTo run:")
    print(f"  python {target_pyz} --help")
    print("========================================")
    return 0

if __name__ == "__main__":
    sys.exit(build())
