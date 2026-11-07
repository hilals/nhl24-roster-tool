"""Structural + bulk operations for the roster GUI, split into focused modules (issue #3).
All of them work on the open Model in memory (like edits); nothing is written until Save. Discard reloads the slot from disk.

The package re-exports every public name of the old single ops.py, so `import ops` and
`ops.<name>` keep working unchanged (server.py needed no modification). Submodules:
common (bootstrap + shared helpers), players, portraits, transfers, lines, sync_ops, package.
"""
from . import common, players, portraits, transfers, lines, sync_ops, package
from .lines import lines_state, set_lines, SLOT_LABELS
from .players import create, create_free_agent, release, autofix, park, export_csv, import_csv
from .portraits import portrait_info, portrait_png, portrait_set, portrait_remove
from .transfers import trade, replace
from .sync_ops import refresh_real_rosters, real_rosters, realcheck, create_missing, apply_moves, dfo_preview, dfo_apply, API_TXT, HANDS_JSON
from .package import export_package

__all__ = [
    'create', 'create_free_agent', 'release', 'autofix', 'park', 'export_csv', 'import_csv',
    'portrait_info', 'portrait_png', 'portrait_set', 'portrait_remove',
    'trade', 'replace',
    'lines_state', 'set_lines', 'SLOT_LABELS',
    'refresh_real_rosters', 'real_rosters', 'realcheck', 'create_missing', 'apply_moves',
    'dfo_preview', 'dfo_apply', 'API_TXT', 'HANDS_JSON',
    'export_package',
]
