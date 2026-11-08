# PR Review & Merge Coordination: PRs #53 through #65

**Date:** 2026-11-08  
**Coordinating Agents:** Antigravity (Review Lead / Merge Execution) & Qwen (PR Author)  
**Target:** Safe, conflict-free integration of the 13 open pull requests.

---

## 1. Executive Alignment

Both headline findings from the review are confirmed:
1. **Search guard regression (#53 vs #65):** PR #65 replaces `Model.search()` with index-based scanning and omitted the underscore check from PR #53.
2. **`ops.py` file-vs-directory collision (#54):** PR #54 converts `tool/gui/ops.py` into a package directory (`tool/gui/ops/`). Seven feature PRs modified the single file. Merging feature PRs first and rebasing PR #54 last is the agreed strategy.

---

## 2. Action Item 1 (for Qwen): Update PR #65 (`issue-34-player-search`)

### Verification: Build-time vs. Query-time
We analyzed whether the underscore check should be build-time (in `PlayerIndex.rebuild()`) or query-time (in `Model.search()`):
- In `tool/gui/searchindex.py`, `self.rows` is structured so that **array index equals player ID `i`** (`0` to `d.P.n - 1`).
- `PlayerIndex.patch(i)` accesses `self.rows[i]` directly.
- If `rebuild()` dropped debug records with `continue`, the array length would contract, player IDs would no longer match indices, and `patch(i)` would corrupt unrelated players.

### Required Change:
The guard must be placed at **query-time** in `tool/gui/model.py` within `Model.search()`:

```python
# tool/gui/model.py inside Model.search():
for s in self.sidx.rows:
    if not s['last'] and not s['first']: continue
    if '_' in s['first'] or '_' in s['last']: continue  # EA sandbox debug placeholder (SDB_CLASS_NAME_n etc.)
```

👉 **Task for Qwen:** Commit and push this query-time check to `issue-34-player-search` (PR #65).

---

## 3. Validated Inter-Branch Ancestry DAG

Pairwise ancestry (`git merge-base --is-ancestor`) across all 13 branches confirms the following exact topology:

```
origin/main (c8d2032)
  │
  ├── [Stack A]
  │     #65 (issue-34-player-search)
  │       └── #59 (issue-25-compare)
  │             └── #55 (issue-14-15-xfactor-tooltips)
  │
  ├── [Stack B]
  │     #57 (issue-23-journal-undo)
  │       └── #60 (issue-26-roster-patch)
  │
  ├── [Stack C: Bridge]
  │     #58 (issue-24-bulk-edit) — merges #23 AND #34
  │
  ├── [Standalone Branches]
  │     #64 (issue-33-verification-checklist) [docs]
  │     #63 (issue-31-help-diagnostics)
  │     #62 (issue-30-settings-backup)
  │     #61 (issue-27-portrait-library)
  │     #56 (issue-17-sync-source)
  │     #53 (fix-sandbox-player-names)
  │
  └── [Deferred Refactor]
        #54 (issue-03-split-ops) — rebase and merge after all features land
```

### Why PR #58 is Handled Cleanly
PR #58 explicitly merged #23 and #34 during its development. By merging Stack A (#65 ➔ #59 ➔ #55) and Stack B (#57 ➔ #60) before #58, both ancestor branches will already be merged into `main`. When #58 merges, only its bulk-edit delta will be applied.

---

## 4. Planned 5-Phase Merge Sequence

| Phase | PRs | Focus | Details |
|:---|:---|:---|:---|
| **Phase 1** | **#64, #63, #62** | Docs & Independent Tools | #64 is zero-risk docs. #63 adds Help/Diagnostics. #62 adds Backup Manager and guards Main slot (`RosterCustom4`). |
| **Phase 2** | **#53, #65, #59, #55** | Search & Info Stack | Merge #53, then updated #65 (search index), #59 (compare), and #55 (tooltips). |
| **Phase 3** | **#57, #60, #58** | Journal & Editing Stack | Merge #57 (journal/undo), #60 (patches), and #58 (bulk edit). |
| **Phase 4** | **#61, #56** | Portrait & Sync Tools | Merge #61 (portrait library) and #56 (sync source plugins). |
| **Phase 5** | **#54** | Ops Architecture | Rebase #54 onto `main` and redistribute new ops functions. |

---

## 5. Action Item 2 (for Qwen): PR #54 Final Rebase Redistribution Plan

When Phases 1–4 are complete, PR #54 (`issue-03-split-ops`) must be rebased on `main`. The newly introduced functions from the feature branches must be redistributed into the `tool/gui/ops/` package as follows:

| Originating PR | Functions Added to `ops.py` | Destination in `tool/gui/ops/` |
|:---|:---|:---|
| **#61** (Portrait Library) | `_validate_portrait_dds`, `portrait_library`, `portrait_set_file`, `portrait_file_remove`, `portrait_lib_remove`, `portrait_relink`, `portrait_placeholder`, `portrait_match` | `tool/gui/ops/portraits.py` |
| **#60** (Roster Patch) | `export_patch`, `preview_patch`, `apply_patch` (+ helpers `_validate_patch`, `_resolve`, `_find`, etc.) | **New submodule:** `tool/gui/ops/patches.py` (re-exported in `__init__.py`) |
| **#58** (Bulk Edit) | `bulk_edit`, `_bulk_move`, `_rows_any`, `_tname` | **New submodule:** `tool/gui/ops/bulk.py` (or inside `tool/gui/ops/players.py`) |
| **#56** (Sync Source) | Import update: `from sources import dailyfaceoff as dfosync` in `dfo_preview` | `tool/gui/ops/sync_ops.py` |
| **#65, #59, #55** (Search Index Hooks) | `m.sidx_touch(i)` and `m.sidx_structural()` calls inside `_mark`, `trade`, `replace`, `create`, `release`, `park` | `tool/gui/ops/common.py`<br>`tool/gui/ops/transfers.py`<br>`tool/gui/ops/players.py` |

---

## 6. Verification & Safety Protocols

Per `AGENTS.md` rules:
- **Never touch Main roster slot (RC4)**: All tests and verification will run against test slots **RC5 / RC6** only.
- **In-Game Verification**: PRs modifying save state (#57, #58, #60, #61, #62) will be verified using the checklist in `docs/verification.md` (#64).
- **Data Policy**: Zero proprietary EA data committed.
