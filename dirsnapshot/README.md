# 📸 DirSnapshot

> **High-Performance, Zero-Dependency Directory Snapshot & Diffing Engine**  
> *100% Python Standard Library • Multi-Threaded Hashing • Cross-Platform POSIX Normalization • Single-File `.pyz` Distribution*

---

## 🌟 Overview & Philosophy

**DirSnapshot** is a lightweight, blazing-fast CLI tool engineered to capture point-in-time filesystem state, persist it into portable cross-platform snapshots, and compute set-theoretic diffs with rich ANSI terminal visualization.

### Why DirSnapshot?
Every developer has extracted a `.zip` archive, modified config files or source trees, and then asked: *"Wait, what files did I actually change?"* Traditional tools like `git diff` only work if you initialized a repository before making edits. DirSnapshot provides instant, repo-independent state tracking with:

- 🚀 **Zero External Dependencies**: Powered entirely by the Python Standard Library (`hashlib`, `concurrent.futures`, `pathlib`, `json`, `zipapp`, `argparse`, `os`, `sys`).
- ⚡ **Multi-Core Hardware Saturation**: Utilizes `concurrent.futures.ThreadPoolExecutor` to parallelize file hashing across all CPU threads, scanning tens of thousands of files in seconds.
- 🛡️ **Cross-Platform Immunity**: Enforces relative POSIX path normalization (`path/to/file`) so snapshots taken on Windows 11 load and diff seamlessly on macOS and Linux without backslash bugs.
- 📦 **Single-File Executable**: Compiles via `zipapp` into a single standalone `dist/dirsnap.pyz` binary.
- 🧠 **Pure Set-Theory Diffs**: Employs mathematical set operations (`set2 - set1`, `set1 - set2`, `set1 & set2`) to identify added, deleted, modified, and unmodified files with net byte calculations.

---

## 📂 Project Structure

```
dirsnapshot/
├── build.py                  # Single-step compiler (produces dist/dirsnap.pyz)
├── README.md                 # Complete documentation & execution guide
├── dirsnap/                  # Modular Python package source
│   ├── __init__.py           # Package version & metadata
│   ├── __main__.py           # Executable entrypoint (zipapp & module support)
│   ├── cli.py                # Argparse dispatcher & command handlers
│   ├── core.py               # Path normalization, chunked hasher, thread pool scanner
│   ├── storage.py            # ~/.dirsnapshot persistence & atomic JSON operations
│   └── diff.py               # Set-theory diff algorithm & ANSI terminal reporter
└── tests/                    # Comprehensive unit & integration test suite
    ├── __init__.py
    ├── test_core.py          # POSIX paths, chunked streams, thread pool verification
    ├── test_storage.py       # Persistence, atomic writes, JSON integrity
    ├── test_diff.py          # Set theory deltas, formatting, color output
    └── test_cli.py           # Full workflow & edge case verification
```

---

## 🚀 Quick Start & Installation

### Prerequisites
- Python 3.8+ (No `pip install` required!)

### 1. Build the Single-File Executable
Compile the multi-file architecture into a single portable `.pyz` binary:
```bash
python build.py
```
*Output: `dist/dirsnap.pyz`*

### 2. Run DirSnapshot
You can execute the binary directly with Python:
```bash
# Windows / macOS / Linux
python dist/dirsnap.pyz --help

# On macOS / Linux, you can also run it directly:
chmod +x dist/dirsnap.pyz
./dist/dirsnap.pyz --help
```

---

## 🛠️ Command Reference & Examples

### 1. Create a Snapshot (`create`)
Capture the state of a directory.

```bash
# Snapshot the current directory (saved to ~/.dirsnapshot with auto-generated timestamp)
python dist/dirsnap.pyz create .

# Snapshot a specific project directory with a custom name
python dist/dirsnap.pyz create ./my-project --name v1.0

# Export snapshot directly to a custom JSON file
python dist/dirsnap.pyz create ./src --output my-snapshot.json

# Tune worker threads, hashing algorithm, and ignore patterns
python dist/dirsnap.pyz create . --workers 16 --algo sha256 --exclude "*.log" --exclude "tmp/*"
```

### 2. Compare Snapshots or Active Directories (`compare`)
Perform set-theory comparison between two saved snapshots, snapshot JSON files, or live directories.

```bash
# Compare a saved snapshot against the active directory state
python dist/dirsnap.pyz compare v1.0 .

# Compare two saved snapshots
python dist/dirsnap.pyz compare v1.0 v2.0

# View detailed hash & byte transitions for modified files
python dist/dirsnap.pyz compare v1.0 . --detailed

# Output machine-readable JSON diff
python dist/dirsnap.pyz compare v1.0 . --json

# Disable ANSI color formatting (e.g. for log piping)
python dist/dirsnap.pyz compare v1.0 . --no-color
```

#### Sample Diff Output:
```text
======================================================
                DIRSNAPSHOT DIFF REPORT               
======================================================
 Base  (Old): project/src (2026-08-25 14:00:00 UTC)
 Target(New): project/src (2026-08-25 14:30:00 UTC)
------------------------------------------------------

[+] ADDED FILES (1)
  + src/controllers/auth.py (4.2 KB)

[-] DELETED FILES (1)
  - src/legacy_auth.py (2.1 KB)

[~] MODIFIED FILES (2)
  ~ config/settings.json [a3f120cb..b8109d44, +128 B]
  ~ src/main.py [8596bf7f..91311982, +389 B]

------------------- SUMMARY STATS --------------------
  Added:          1  (4.2 KB)
  Deleted:        1  (2.1 KB)
  Modified:       2
  Unchanged:     42
  Net Size:   +2.2 KB
======================================================
```

### 3. List Saved Snapshots (`list`)
Catalog all snapshots stored in `~/.dirsnapshot`:
```bash
python dist/dirsnap.pyz list
```

### 4. Show Snapshot Details (`show`)
Inspect metadata and file entries in a saved snapshot:
```bash
python dist/dirsnap.pyz show v1.0
python dist/dirsnap.pyz show v1.0 --limit 100
```

### 5. Delete a Snapshot (`delete`)
Prune unwanted snapshots from `~/.dirsnapshot`:
```bash
python dist/dirsnap.pyz delete v1.0
```

---

## 🏗️ Architectural Deep Dive (The 5 Phases)

DirSnapshot is built strictly adhering to modular systems engineering:

```mermaid
graph TD
    CLI[dirsnap/cli.py] --> Core[dirsnap/core.py]
    CLI --> Storage[dirsnap/storage.py]
    CLI --> Diff[dirsnap/diff.py]
    
    subgraph "Phase 2: Core Engine"
        Core --> ThreadPool[ThreadPoolExecutor]
        Core --> Hasher[Chunked Streaming Hasher]
        Core --> Normalizer[POSIX Path Normalizer]
    end
    
    subgraph "Phase 3: State & Persistence"
        Storage --> AtomicWrite[Atomic File Rename / fsync]
        Storage --> SnapRepo[~/.dirsnapshot Storage]
    end
    
    subgraph "Phase 4: Diff Engine"
        Diff --> SetTheory[Pure Set Theory Operations]
        Diff --> ANSIRender[Raw ANSI Terminal Renderer]
    end
    
    subgraph "Phase 1: Delivery Pipeline"
        Build[build.py] --> ZipApp[Python zipapp Compiler]
        ZipApp --> PYZ[dist/dirsnap.pyz]
    end
```

### Phase 1: The Delivery Pipeline (`build.py`, `dirsnap/__main__.py`)
- Packages the clean multi-module source tree into a single portable `.pyz` archive using standard library `zipapp`.
- Injects standard Unix shebang (`#!/usr/bin/env python3`) and enables deflate compression for minimal disk footprint (~40 KB).

### Phase 2: The Core Engine (`dirsnap/core.py`)
- **Cross-Platform POSIX Normalization (`normalize_path`)**: Converts all arbitrary Windows backslashes (`\`) into forward slashes (`/`) relative to the root directory.
- **Memory-Safe Chunking (`hash_file`)**: Streams files in 64 KB binary chunks with `hashlib.sha256()`. Memory consumption remains constant even when hashing 100 GB files.
- **Multi-Threaded Crawler (`generate_snapshot`)**: Distributes file hashing across worker threads with `ThreadPoolExecutor`, dynamically utilizing all available CPU cores.

### Phase 3: State & Persistence (`dirsnap/storage.py`)
- Central repository stored at `~/.dirsnapshot` (`Path.home() / ".dirsnapshot"`).
- **Atomic Writes**: Writes first to a temporary file (`.snap_tmp_*.json`) with `fsync`, then atomically replaces the destination. Prevents corrupted snapshots if process is aborted mid-write.
- Formatted with `indent=2` for human inspection and Git diffability.

### Phase 4: The Diff Logic (`dirsnap/diff.py`)
- Pure set-theoretic evaluation:
  $$\text{Added} = S_2 \setminus S_1$$
  $$\text{Deleted} = S_1 \setminus S_2$$
  $$\text{Modified} = \{ p \in S_1 \cap S_2 \mid \text{hash}_1(p) \neq \text{hash}_2(p) \}$$
- Rich ANSI escape sequence rendering with standard console mode enablement on Windows.

### Phase 5: The Wiring & Robustness (`dirsnap/cli.py`)
- Comprehensive `argparse` integration with subcommand routing.
- Handles on-the-fly live directory comparison (`dirsnap compare v1.0 .`).
- Graceful exception interception, friendly error suggestions, and proper UNIX exit codes (`0` for clean match, `2` for diff changes detected, `1` for errors).

---

## 🧪 Running the Test Suite

DirSnapshot includes a comprehensive test suite built with Python's built-in `unittest` framework:

```bash
# Run all tests with verbose output
python -m unittest discover -s tests -v
```

### Test Coverage Highlights:
- ✅ **`test_core.py`**: Validates POSIX normalization on mixed Windows/Unix strings, streaming hash verification, non-existent file handling, ignore glob filtering, and multi-threaded scanning.
- ✅ **`test_storage.py`**: Validates `~/.dirsnapshot` directory creation, atomic JSON persistence, snapshot retrieval by name and path, and corrupted JSON defense.
- ✅ **`test_diff.py`**: Validates set difference math, modified file detection, size delta sums, byte formatting, and ANSI output rendering.
- ✅ **`test_cli.py`**: Tests full end-to-end user workflows: `create` -> `list` -> `show` -> `compare` (identical & modified) -> `delete`.

---

## 📄 License
MIT License. Free to use, inspect, modify, and distribute.
