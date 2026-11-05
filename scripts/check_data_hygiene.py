#!/usr/bin/env python3
"""Check repository tracked files against data hygiene and data policy rules.

Fails (exit code 1) if any denylisted file, EA game data dump, save file, portrait,
or unlicensed scraped dataset is tracked in git. Used in CI and local checks.
See DATA_POLICY.md and data/README.md.
"""

import os
import re
import subprocess
import sys
from typing import List, Tuple

# Patterns and exact relative paths (normalized with forward slashes)
DENYLIST_PATTERNS = [
    # EA Game saves and runtime assets
    (r"(^|/)(RosterCustom\d+|roster\.db|param\.sfo)$", "EA save database / param.sfo file"),
    (r"\.(sfo|dds)$", "Game metadata (.sfo) or texture/portrait (.dds) file"),
    (r"(^|/)RosterBackups/", "Roster backup directory"),
    (r"(^|/)user/", "Emulator user/home directory"),
    (r"\.bak.*$", "Backup file (.bak)"),

    # EA-derived dumps and proprietary ratings
    (r"^data/ea\.txt$", "EA raw player attribute dump"),
    (r"^data/ea300\.txt$", "EA top 300 ratings scrape"),
    (r"^data/ea_attr_extra\.txt$", "EA attribute arrays dump"),
    (r"^data/decode_round2\.json$", "Raw save reverse-engineering dump"),

    # Unlicensed third-party scrapes
    (r"^data/ahl_rosters\.txt$", "Scraped AHL roster dataset (statscrew.com)"),
    (r"^data/dfo_lines\.py$", "Scraped Daily Faceoff lines snapshot"),
    (r"^data/nhlratings\.txt$", "Scraped ratings dataset (nhlratings.net)"),
    (r"^data/ovr_manual\.txt$", "Scraped ratings/attributes dataset (nhlratings.net)"),

    # Dynamic API caches and local execution logs (must not be committed)
    (r"^data/api32\.txt(\.prev|\.new)?$", "Dynamic NHL API cache"),
    (r"^data/api32_hands\.json$", "Dynamic NHL API player hands cache"),
    (r"^data/api9\.txt$", "Obsolete API test dump"),
    (r"^data/bio\.txt$", "Cached NHL API player bio data"),
    (r"^data/draft_picks\.txt$", "Cached NHL API draft picks"),
    (r"^data/mtl\.txt$", "Obsolete NHL API test dump"),
    (r"^data/prospects\.txt$", "Cached NHL API prospects pool"),
    (r"^data/prospects_report\.txt$", "Script execution log"),
    (r"^data/dfo_cache\.json$", "Cached Daily Faceoff scrape"),
    (r"^data/teamsel_log\.txt$", "Diagnostic emulator log"),
]


def normalize_path(path: str) -> str:
    """Normalize file path to unix-style relative path without leading slash/dot."""
    p = path.replace("\\", "/").strip()
    if p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def find_violations(paths: List[str]) -> List[Tuple[str, str]]:
    """Inspect a list of relative paths and return [(path, reason), ...] for any violations."""
    violations = []
    for path in paths:
        norm = normalize_path(path)
        for pattern, reason in DENYLIST_PATTERNS:
            if re.search(pattern, norm, re.IGNORECASE):
                violations.append((norm, reason))
                break
    return violations


def get_git_tracked_files(repo_root: str = ".") -> List[str]:
    """Retrieve list of files tracked by git."""
    try:
        res = subprocess.run(
            ["git", "ls-files"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        return [f.strip() for f in res.stdout.splitlines() if f.strip()]
    except Exception as e:
        print(f"Error executing git ls-files: {e}", file=sys.stderr)
        return []


def main() -> int:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = get_git_tracked_files(repo_root)

    if not files:
        print("Warning: no files found via git ls-files (not a git repo or empty).", file=sys.stderr)
        return 1

    violations = find_violations(files)

    if violations:
        print("=" * 70, file=sys.stderr)
        print("DATA HYGIENE VIOLATION: Denylisted files tracked in git!", file=sys.stderr)
        print("See DATA_POLICY.md and data/README.md for guidelines.", file=sys.stderr)
        print("=" * 70, file=sys.stderr)
        for path, reason in violations:
            print(f"  - {path}: {reason}", file=sys.stderr)
        print("=" * 70, file=sys.stderr)
        print(f"Total violations: {len(violations)}", file=sys.stderr)
        return 1

    print("Data hygiene check passed: no denylisted files tracked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
