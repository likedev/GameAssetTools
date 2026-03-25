"""
ggls - Git Global List & Stage
Recursively list and optionally git-add files filtered by name patterns and size.

Usage:
    ggls <root_dir> [options]

    root_dir:          Root directory to scan (relative or absolute)

Options:
    --include PATTERNS  Comma-separated glob patterns to INCLUDE (e.g. DA_*,BP_*)
                         Default: * (all files)
    --exclude PATTERNS  Comma-separated glob patterns to EXCLUDE (e.g. T_*,M_*)
                         Default: (none)
    --size CONDITION    Size filter: <N[KB|MB|GB], >N[KB|MB|GB], =N[KB|MB|GB]
                         Example: --size <100KB  (strictly smaller than 100KB)
                         Example: --size >2MB
                         Default: no size filter
    --action ACTION     Action to perform on matched files:
                         list (default) - print relative paths
                         gitadd         - git add matched files
                         count          - print total count only
    --dry-run          With --action gitadd: show what would be added, no changes
    --no-recursive     Only scan the immediate root_dir, no recursion
    --verbose          Print extra info (included/excluded counts, etc.)

Examples:
    ggls ./voice/data --include DA_*,BP_*,ST_*,STT_*,AIC_*,E_* --exclude T_*,M_*,MI_*
    ggls ./voice/data --include DA_*,BP_*,ST_*,STT_*,AIC_*,E_* --exclude T_*,M_*,MI_* --action gitadd
    ggls ./voice/data --include *.wav --size <100KB --action count
    ggls ./voice/data --exclude *.uasset --size >5MB --action gitadd --dry-run
"""

import argparse
import fnmatch
import os
import sys
import re
from pathlib import Path

try:
    import humanize
    HAS_HUMANIZE = True
except ImportError:
    HAS_HUMANIZE = False

# ANSI color codes for Windows (ANSICON / modern terminal)
C_RESET  = "\033[0m"
C_GREEN  = "\033[92m"
C_YELLOW = "\033[93m"
C_CYAN   = "\033[96m"
C_DIM    = "\033[2m"

# Fallback for dumb / old terminals
if not sys.stdout.isatty():
    C_RESET = C_GREEN = C_YELLOW = C_CYAN = C_DIM = ""


def _human(size_bytes):
    if HAS_HUMANIZE:
        return humanize.naturalsize(size_bytes, binary=True)
    if size_bytes < 1024:
        return f"{size_bytes}B"
    elif size_bytes < 1024 ** 2:
        return f"{size_bytes / 1024:.1f}KB"
    elif size_bytes < 1024 ** 3:
        return f"{size_bytes / 1024**2:.1f}MB"
    else:
        return f"{size_bytes / 1024**3:.1f}GB"


def _rel(path: Path, root: Path) -> str:
    """Return forward-slash relative path (works on Windows)."""
    try:
        return str(path.relative_to(root)).replace(os.sep, "/")
    except ValueError:
        return str(path).replace(os.sep, "/")


def parse_size_condition(expr: str):
    """
    Parse size condition string like '<100KB', '>2MB', '=1GB'.
    Returns (op, bytes_val).
    op: 'lt', 'gt', 'eq'
    """
    m = re.match(r"^([<>]=?|=)\s*(\d+(?:\.\d+)?)\s*([KMG]?B?)$", expr.strip(), re.IGNORECASE)
    if not m:
        raise ValueError(f"Invalid size condition: {expr!r}. Expected format: <100KB  >2MB  =1GB")

    op_raw = m.group(1)
    number = float(m.group(2))
    unit   = (m.group(3) or "B").upper().rstrip("B") + "B"

    multipliers = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
    if unit not in multipliers:
        raise ValueError(f"Unknown size unit: {unit!r}. Use B, KB, MB, or GB.")
    bytes_val = int(number * multipliers[unit])

    op_map = {"<": "lt", ">": "gt", "<=": "lte", ">=": "gte", "=": "eq", "==": "eq"}
    op = op_map.get(op_raw)
    return op, bytes_val


def match_size(size_bytes: int, op: str, limit: int) -> bool:
    if op == "lt":
        return size_bytes < limit
    elif op == "gt":
        return size_bytes > limit
    elif op == "lte":
        return size_bytes <= limit
    elif op == "gte":
        return size_bytes >= limit
    elif op == "eq":
        return size_bytes == limit
    return False


def _matches_any(name: str, patterns: list[str]) -> bool:
    """Return True if name matches any of the glob patterns."""
    for p in patterns:
        if fnmatch.fnmatch(name, p):
            return True
    return False


def scan(root_dir: Path, include_pats: list[str], exclude_pats: list[str],
         size_op: str | None, size_limit: int | None,
         recursive: bool, verbose: bool):
    """
    Generator: yields (rel_path, size_bytes) for every file that passes all filters.
    """
    root_dir = Path(root_dir).resolve()
    if not root_dir.is_dir():
        raise NotADirectoryError(f"Not a directory: {root_dir}")

    if recursive:
        walker = root_dir.rglob("*")
    else:
        walker = root_dir.glob("*")

    total_seen = 0
    total_matched = 0
    total_excluded_by_include = 0
    total_excluded_by_exclude = 0
    total_excluded_by_size = 0

    for p in walker:
        if not p.is_file():
            continue

        total_seen += 1
        name = p.name
        rel  = _rel(p, root_dir)

        # Include filter: if patterns provided, must match at least one
        if include_pats and not _matches_any(name, include_pats):
            total_excluded_by_include += 1
            if verbose:
                print(f"{C_DIM}[skip-include] {rel}{C_RESET}")
            continue

        # Exclude filter: must NOT match any excluded pattern
        if exclude_pats and _matches_any(name, exclude_pats):
            total_excluded_by_exclude += 1
            if verbose:
                print(f"{C_DIM}[skip-exclude] {rel}{C_RESET}")
            continue

        # Size filter
        if size_op is not None and size_limit is not None:
            try:
                size_bytes = p.stat().st_size
            except OSError:
                continue
            if not match_size(size_bytes, size_op, size_limit):
                total_excluded_by_size += 1
                if verbose:
                    print(f"{C_DIM}[skip-size  ] {rel} ({_human(size_bytes)}){C_RESET}")
                continue

        total_matched += 1
        yield rel, p

    if verbose:
        print(
            f"\n{C_CYAN}[ggls] Scan summary:{C_RESET}\n"
            f"  total seen           : {total_seen}\n"
            f"  excluded (include)   : {total_excluded_by_include}\n"
            f"  excluded (exclude)   : {total_excluded_by_exclude}\n"
            f"  excluded (size)      : {total_excluded_by_size}\n"
            f"  {C_GREEN}matched             : {total_matched}{C_RESET}"
        )


def do_gitadd(matched: list[tuple], root_dir: Path, dry_run: bool, verbose: bool):
    """
    Run 'git add <file>' for each matched file.
    matched: list of (rel_path_str, absolute_path_Path)
    """
    if not matched:
        print(f"{C_YELLOW}No files to add.{C_RESET}")
        return

    cwd = root_dir.resolve()
    added = []
    skipped = []

    for rel, abs_path in matched:
        try:
            # Check if file is actually tracked (modified / untracked)
            import subprocess
            result = subprocess.run(
                ["git", "ls-files", "--error-unmatch", str(abs_path)],
                cwd=cwd,
                capture_output=True,
                text=True,
            )
            is_tracked = result.returncode == 0
        except Exception:
            is_tracked = False

        if is_tracked:
            # Already tracked, we can still stage changes
            status_result = subprocess.run(
                ["git", "status", "--porcelain", str(abs_path)],
                cwd=cwd,
                capture_output=True,
                text=True,
            )
            if not status_result.stdout.strip():
                skipped.append((rel, "already clean"))
                continue

        if dry_run:
            print(f"{C_CYAN}[dry-run] git add {rel}{C_RESET}")
            added.append(rel)
        else:
            import subprocess
            result = subprocess.run(
                ["git", "add", str(abs_path)],
                cwd=cwd,
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                print(f"{C_GREEN}[add] {rel}{C_RESET}")
                added.append(rel)
            else:
                print(f"{C_YELLOW}[err]  {rel}: {result.stderr.strip()}{C_RESET}")

    print(f"\n{C_GREEN}ggls: {len(added)} file(s) staged{C_RESET}", end="")
    if skipped:
        print(f", {len(skipped)} skipped (already clean)")
    else:
        print()
    if dry_run:
        print(f"{C_CYAN}(dry-run, no changes made){C_RESET}")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ggls",
        description="Git Global List & Stage — list / git-add files filtered by name and size.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "root_dir",
        nargs="?",
        default=".",
        help="Root directory to scan (default: .)",
    )
    parser.add_argument(
        "--include",
        dest="include",
        default=None,
        help="Comma-separated glob patterns to INCLUDE (e.g. DA_*,BP_*,*.wav)",
    )
    parser.add_argument(
        "--exclude",
        dest="exclude",
        default=None,
        help="Comma-separated glob patterns to EXCLUDE (e.g. T_*,M_*)",
    )
    parser.add_argument(
        "--size",
        dest="size",
        default=None,
        help="Size filter, e.g. <100KB  >2MB  =1GB  (supports KB, MB, GB)",
    )
    parser.add_argument(
        "--action",
        dest="action",
        default="list",
        choices=["list", "gitadd", "count"],
        help="Action: list (default) | gitadd | count",
    )
    parser.add_argument(
        "--dry-run",
        dest="dry_run",
        action="store_true",
        help="Show what would be git-added without making changes",
    )
    parser.add_argument(
        "--no-recursive",
        dest="recursive",
        action="store_false",
        default=True,
        help="Disable recursive scan (only immediate children)",
    )
    parser.add_argument(
        "--verbose", "-v",
        dest="verbose",
        action="store_true",
        help="Print excluded files and summary",
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    root_dir = Path(args.root_dir).resolve()
    if not root_dir.is_dir():
        print(f"{C_YELLOW}Error: not a directory: {root_dir}{C_RESET}", file=sys.stderr)
        sys.exit(1)

    # Parse patterns
    include_pats = [p.strip() for p in args.include.split(",")] if args.include else []
    exclude_pats = [p.strip() for p in args.exclude.split(",")] if args.exclude else []

    # Parse size condition
    size_op    = None
    size_limit = None
    if args.size:
        size_op, size_limit = parse_size_condition(args.size)

    # Scan
    matched = []  # list of (rel_str, abs_Path)
    for rel, abs_path in scan(
        root_dir,
        include_pats,
        exclude_pats,
        size_op,
        size_limit,
        args.recursive,
        args.verbose,
    ):
        if args.action == "list":
            print(rel)
        elif args.action == "count":
            matched.append((rel, abs_path))
        elif args.action == "gitadd":
            matched.append((rel, abs_path))

    # Finalise count / gitadd
    if args.action == "count":
        print(f"total: {len(matched)}")
    elif args.action == "gitadd":
        do_gitadd(matched, root_dir, args.dry_run, args.verbose)


if __name__ == "__main__":
    main()
