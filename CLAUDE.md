# NHL 24 Roster Tool: instructions for Claude Code

Read AGENTS.md first (hard rules), then ROADMAP.md, then the issue I assign.
AGENTS.md is the contract; follow it exactly.

## Project
Local Python web GUI (run_gui.bat) that edits the NHL 24 save through tool/nhlsave.py.
Repo: C:\Dev\nhl24-roster-tool  (GitHub: hilals/nhl24-roster-tool, private)
Game folder: D:\Games\NHL 24  (saves in user\home\1000\savedata\CUSA37933\RosterCustomN)
Emulator source (do not touch): C:\nhl24build\src
Slots: RC5 = Main (never use for tests, since 2026-11-09), RC6 = Test. RC4 held the old main roster — leave it alone too.

## Rules that matter most
- Never write to the Main slot (RC5) in tests or experiments.
- Never commit EA data: saves, .dds portraits, rating tables, scraped datasets.
  Run `python scripts/check_data_hygiene.py` before every commit.
- Back up before any save write; use the existing backup helper in tool/gui/model.py.
- Do not change the path/writable logic in tool/gui/model.py unless the issue says so.
- No new heavy dependencies; the frontend stays plain HTML/CSS/JS.
- Do not guess bit offsets, field tags or table layouts. If unknown, stop and ask me.
- One issue = one branch (issue-<id>-<slug>) = one PR. Show me a short plan first.
- Do not push; I review the branch first.
- Commit messages: no Claude/session attribution lines, no Co-Authored-By.
- Do not delete or overwrite the git-ignored files in data/ (ea300.txt, nhlratings.txt,
  ahl_rosters.txt, dfo_lines.py, ...). They exist only on this PC.

## Commands
- Start GUI:   run_gui.bat   (http://127.0.0.1:8765/)
- Hygiene:     python scripts/check_data_hygiene.py
- Tests:       python -m unittest discover tests   (pytest once issue 01 lands)
- Lint:        ruff check --select F821,E9 tool scripts tests

## Testing habits
- After any change that touches the GUI or the save, run the GUI and click the feature on a
  test slot (RC6). A missing import once only showed up when a button was clicked.
- Backups of the old repo and the data files: C:\Dev\nhl24-roster-tool-FULLBACKUP and
  C:\Dev\nhl24-data-backup. Do not delete them.

## Status
Done: issue 05 (data hygiene), git history scrubbed of EA data, 34 issues published on GitHub.
Next: issue 01 (tests), then 06 (leagues spike), 03/04 (file splits).
