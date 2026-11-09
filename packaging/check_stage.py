#!/usr/bin/env python3
"""Run the #05 data-hygiene denylist against an arbitrary directory tree.

The packaging build (packaging/build_windows.ps1) stages the distribution in a
folder that is not a git repo, so the repo check's `git ls-files` cannot be
used there - instead, walk the tree and check every path (plus the 5 MB cap).

Runnable manually against any folder:  python packaging/check_stage.py <dir>
Exit code 1 if any denylisted file or an over-5 MB file is present.
"""
import os
import sys


def check_dir(stage):
    """Hygiene violations (path, reason) for everything under `stage`."""
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(os.path.dirname(here), 'scripts'))
    from check_data_hygiene import find_violations
    paths = []
    for dp, _dn, fn in os.walk(stage):
        for f in fn:
            paths.append(os.path.relpath(os.path.join(dp, f), stage).replace('\\', '/'))
    return find_violations(paths, repo_root=stage)


def main():
    stage = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else '.'
    v = check_dir(stage)
    if v:
        print('DATA HYGIENE VIOLATION - denylisted or oversized files found:', file=sys.stderr)
        for p, r in v:
            print('  - %s: %s' % (p, r), file=sys.stderr)
        return 1
    print('Stage hygiene check passed: no denylisted files, none over 5 MB.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
