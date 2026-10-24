# NHL 24 Roster Editor
Run `run_gui.bat` (needs Python 3 on Windows; it installs `lz4` and `xxhash` the first time) or `python tool\gui\server.py`.
It opens http://127.0.0.1:8765 in your browser. If you change the tool files, close the old black window first (an old copy keeps running otherwise; the new one now refuses to start on the same port and says so).
Writable slots: RosterCustom4/5/6 (Custom Roster 5/6/7 in game). Everything else is read-only. Every save first backs up the target slot to `RosterBackups\before_gui_<slot>_<time>`; "Save" asks for a second click.
Nothing is written until Save; "Discard all" reloads the slot from disk.

## Players tab
View dropdown: NHL roster / Prospects / AHL / Other-free agents / Everyone. Pick a team + Prospects or AHL = that club's farm players. Drag the thin strip on the right edge of the list to resize it (double-click resets).
Select a player: overall, role, potential, X-Factors (1 gold + silver), attributes -> "Apply to this player".
* **Trade…** swaps the player with another player of the same position group (teams, parent clubs, jersey numbers and line spots swap).
* **Swap in another player…** a free agent (or anyone without a row on that team) takes this player's roster row; this player goes to the other player's old team or becomes a free agent (= sign / release).

## Teams tab
32 teams with dressed counts, rosters grouped F/D/G. **Edit lines…** picks the 12 F / 6 D / 2 G who dress; the game's line / power-play slots are re-dealt over them.

## Tools tab
* **Export / import CSV** (ratings, role, potential, X-Factors, attributes). Import shows a preview first; id + name must match the open roster. Players that hold abilities this tool does not know are left alone.
* **Check against real NHL rosters** (data/api32.txt, refresh it with the scripts when rosters change).
* **Create a player**: takes the roster row of the player you replace (who becomes a free agent). Same position group only.

## Limits
NHL teams have a fixed number of roster rows (20-29): extra real players are parked on the AHL affiliate with the NHL club as parent. Line / PP / PK slot meaning is not decoded, so "Edit lines" re-deals the existing slot bundles rather than editing individual slots. Nothing has been verified in game by the tool author; test in a spare slot first.
See GUI_PLAN.md for the plan and status log.

## Added later
- **Release…** (player detail): the player becomes a free agent; a spare free agent of the same position takes his roster row. This is how you undo a player created by mistake after saving (there is no true delete in the game).
- **Auto-fix lines** (Teams tab, on a team with warnings) and **Auto-fix flagged teams** (Tools tab): re-deals the default 18 skaters + 2 goalies. It cannot fix a team that has too few roster rows, or players without a roster row.
- **Preview parking / Apply** (Tools tab): moves real NHL players who are not on their NHL team to the club's AHL affiliate (same logic as `tool/roster_review.py`, which is now also importable as `roster_review.run`).
- Still not editable: power-play / penalty-kill units (slot columns undecoded).
- **Portrait…** (player detail): choose a photo, drag/zoom it into the 512x340 frame (optionally remove a plain background), Save. The tool converts it to the DXT5 .dds with mip chain that the patched emulator reads and writes `user/portrait_override/<player id>.dds` (id = wBIz; the old file goes to `portrait_override/backup`, a PNG preview to `portrait_override/src`). It is written immediately and is not part of Save; restart the game to load new files. Works for any roster slot, since it is keyed by player id.
- Portraits of players the tool CREATED (Demidov, Hage, Yurov, Murashov, ...) need the emulator build with the "foreign picture" fix (C:\nhl24build\rebuild-portrait-fix.ps1): the game has no photo entry for them, so it draws something other than the grey silhouette, which the earlier build left alone.
