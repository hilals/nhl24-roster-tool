# NHL 24 Roster Editor

A small editor for NHL 24 custom-roster saves. It runs on your own PC: a Python program starts a local web page (http://127.0.0.1:8765) that you use in your browser. Nothing is sent anywhere except the optional download of the current NHL rosters from the NHL's own website.

## Getting started
1. Install Python 3.10 or newer from python.org (tick "Add python.exe to PATH" in the installer). You only do this once.
2. Double-click `run_gui.bat`. The first time it installs two small helpers (`lz4`, `xxhash`). Your browser opens the editor.
3. **First run: choose your game folder.** If the editor cannot find your saves by itself it asks "Where is your NHL 24 game?". Press **Browse...** (or paste the path) and pick the folder that contains your `user` folder, for example `D:\Games\NHL 24`. It remembers the choice (in `config.json` next to this file). Change it later under Tools -> Game folder.
4. Choose a roster at the top, press **Load**, edit, then **Save**. Saving asks for a second click, and first copies what was in the slot into `RosterBackups\before_gui_<slot>_<time>` inside your game folder.
5. Start the game and load the custom roster you saved to.

If you update the tool files, close the old black window first (or run `taskkill /F /IM python.exe`). An old copy keeps running otherwise; the new one refuses to start on the same port and says so.

## Safety
- Nothing is written until you press Save. "Discard" reloads the roster from disk.
- Every save and every "Copy" makes a backup first. There is no delete button on purpose: use the backups (Copy... -> pick a backup) to go back.
- Which rosters can be saved to: by default the three slots Custom Roster 5/6/7 (`RosterCustom4/5/6`) when the tool sits inside the game folder as in the original setup. If you picked the game folder in the editor, every custom roster found may be saved to. To limit that, add `"writable": ["RosterCustom4"]` to `config.json`.
- Try changes in a spare roster slot first; the tool author has not been able to confirm everything in game.

## Review changes
The header shows **Review changes (N)** next to the "N players edited" counter: a list of everything done to the open roster that is not saved yet. One entry per action - each player edit, line deal, trade, move, creation or portrait change - newest first, showing what changed, when, and the players involved. Nothing is written to the game until you press Save; this is only the in-memory record.
- **Undo** takes back the newest change; **Redo** puts it back. A new change clears the redo list.
- Each entry has a **Revert** button for that one change, even if you made more changes after it. Reverting an older change overwrites a later one that touched the same fields, exactly like the per-player Revert button does.
- **Revert all** undoes every undoable change at once.
- A change that created players (or otherwise added rows to the roster tables) cannot be undone or reverted - the entry says so - because that would have to shrink the save's tables. **Discard** (reload from disk) clears it instead.
- When you Save, the record of the session's changes is written to `RosterBackups\<slot>_<time>.journal.json` in your game folder - the changed values and the players they belong to, nothing else - so you can see later what a given save changed.

## Players tab
View dropdown: NHL roster / Prospects / AHL / Other-free agents / Everyone. Pick a team plus Prospects or AHL to see that club's farm players. Drag the thin strip on the right edge of the list to resize it (double-click resets). Click a column header to sort.

More filters, in the second row: minimum/maximum age, minimum/maximum overall, handedness, X-Factor (any skater or goalie ability) and a *free agents only* switch. An age or overall box left empty means *any* (it only narrows the list when you type a value), so the unfiltered list still shows everyone, including special records whose stored birth year computes to an age over 99. The **League** dropdown narrows the list to one league (NHL, AHL, ECHL, junior, European leagues, ...); picking one switches the view dropdown to *Everyone* so the whole league is visible. When the list shows players outside the NHL a **Club** column appears. The small **R** / **L** mark next to a position is the hand the player shoots with. The default list (NHL, all 32 teams) is unchanged.

Select a player to change overall, role, potential, X-Factors (1 gold + silver slots) and attributes, then **Apply to this player**.
- **Show in team** (on players from the other leagues) jumps to that club in the Teams tab, with the right league selected for you.
- **Overall follows the attributes.** The game never recalculates overall, so the tool does: when you edit an attribute, the Overall box updates live and the stored overall moves by the change that our own formula predicts (existing players keep their overall; only your edit's effect is added, and players you don't edit are never touched). You can still type an overall yourself. If the overall is far from what the attributes suggest (5+ points: a note; 10+ points: a red warning, e.g. all attributes at 1 with overall 90) a warning appears under the box. It never blocks saving. The formula is our own approximation (about 1 point typical error), see `docs/ovr-fit-report.md`.
- **Trade...** swaps the player with another of the same position group (team, owner club, jersey number and line spot swap).
- **Swap in another player...** a free agent (or someone without a row on that team) takes this player's roster row; this player goes to the other player's old team or becomes a free agent (sign / release).
- **Release...** makes him a free agent; a spare free agent of the same position takes his roster row. This is how to undo a player created by mistake after saving.
- **Portrait...** choose a photo, drag and zoom it into the frame (optionally remove a plain background), Save. It is written straight away to `user\portrait_override\<player id>.dds` for the patched emulator (needs a game restart; the old file goes to `portrait_override\backup`). It is not part of Save.

**Bulk edit.** Tick the checkboxes on the rows of the player list (or the header checkbox to select everyone shown) and a bulk bar appears above the list: pick an operation, set its parameter, and Apply. Apply is two clicks, like Save: the first click says what will happen ("Click again to apply to N player(s)"), the second runs it. The result reports how many players were changed, how many values were clamped and who was skipped. The operations:
- **Set attribute** / **adjust attribute** - the value is clamped to 1-99 (the result reports the clamped count); a player who does not have that attribute (for example a goalie and a skater attribute) is reported, not changed.
- **Set gold X-Factor** - sets only the gold (zone) ability; the silver abilities are left alone. "none" removes the gold one.
- **Set handedness** - right or left.
- **Move to a team** - NHL teams only (a farm-team move would also have to set the parent club, which is not done yet). The player swaps roster rows with a same-position player on that team; a free agent takes over the other player's row instead, and the evicted player goes to the moving player's old team or becomes a free agent.
- **Reset portrait** - removes the custom picture you added with Portrait... (the game shows the default picture again); a player without a custom picture is skipped, not failed.

Contract fields are not part of bulk edit: they are not decoded yet (see the plan). As with everything else, nothing is written until you press Save, and the whole operation is one entry in Review changes - one Undo takes it all back.

## Teams tab
32 teams with dressed counts (18 skaters + 2 goalies) and rosters grouped F/D/G, with warnings. **Edit lines...** picks the 12 F / 6 D / 2 G who dress. **Auto-fix lines** re-deals the default lines for a flagged team.

A league selector at the top of the list switches which league's teams are shown (NHL by default; the choice is remembered for the session). The other leagues are info-only for now: each team shows its number, name, player count, roster rows, and dressed count (roster rows with the dressed flag) instead of the OK / issue badges. Clicking a team opens its roster page, laid out like the NHL team pages: Forwards / Defence / Goalies groups with the dressed marker, position, age, role, potential and overall, and the team name, number and league in the header. Clicking a player opens the usual player editor. There is no **Edit lines** / **Fix lines** for these leagues yet - the page says lines can be edited in a later update instead. Teams whose players have no roster row (e.g. Circuit 9) list those players under "On the team but without a roster row"; an empty team shows a short "no players" message. Leagues the game cannot use (e.g. Circuit) show an explanatory note above the list.

## Tools tab
- **Check real rosters.** Downloads the 32 current NHL rosters every time (falls back to the last saved copy, with a warning, if the download fails) and compares them with the open roster. The table shows each real player, his position, the team he should be on and where he is now. Filters: *Needs a move*, *Missing* (not in the game), *On farm team* (normal: the game's NHL teams have fewer roster spots than the real lists, so extras sit on the club's AHL farm team and cannot be moved), *All*. Click headers to sort, tick rows (or Select all shown).
  - **Move selected:** each player swaps places with a same-position player on the right team who does not belong there. If that team has no spare, its weakest dressed player of that position is sent down to the farm team to make room (the incoming player takes his roster row and line spot; if he came from an NHL team, that team's best farm player of the position moves up). Each move is all-or-nothing.
  - **Create missing:** creates real NHL players who are not in the game (overall from the EA top 300 or nhlratings.net, else 68 F / 66 D and G; role and potential guessed; jersey and birth date from the NHL). The new player takes the roster row of a spare player on his NHL team, or on the AHL team if there is none.
- **Fix roster problems.** *Fix lines on flagged teams*, and *Send leftover NHL players to their farm team* (preview first): real NHL players who are neither on their NHL team nor on its farm team, for example free agents, are put on the farm team, because the NHL roster has no free spot.
- **Create a player.** Fill in name, position, birth date, jersey, overall, role, potential, and optionally draft details. Choosing a team spot is optional: the default is a free agent (no team; use Trade / Swap in later). "Replace a player" gives him an existing player's roster spot (same position group; the replaced player becomes a free agent). Skaters and goalies are supported.
- **Export / import.** Export every player (ratings, role, potential, X-Factors, attributes) to CSV, edit in a spreadsheet, import with a preview. Id and name must match the open roster. Abilities this tool does not know are left alone.
- **Game folder.** Shows where saves, backups and portraits are, and lets you change the game folder.

## Running tests (for contributors)
The tool has a test suite. Nothing in the tests touches your game folder: the save-dependent tests work on a temporary copy, in memory only, and are skipped when no test save is given.
1. `pip install -r requirements-dev.txt` (installs `pytest`, only needed for development).
2. `python -m pytest` runs the whole suite (save-folder resolution, line-slot table, team mapping, writable slots, portrait placeholders).
3. Optional: to also run the tests that read a real save, set the environment variable `NHL24_TEST_SAVE` to a **test** slot folder, for example `D:\Games\NHL 24\user\home\1000\savedata\CUSA37933\RosterCustom5`. Never use `RosterCustom4` (the Main slot) - the tests refuse to run on it. With the variable unset those tests are skipped, so the suite also passes on machines without the game.

The suite also includes synthetic-fixture tests (`tests/test_synthetic_db.py`) that need no game and no `NHL24_TEST_SAVE`: they build a small fake database in memory (fake players on two fake teams, no EA data) and verify the database bit-field read/write and the line read/write round-trip on it. They run as part of step 2 on any machine.

The same checks (ruff, the data-hygiene check, and this test suite) run automatically in GitHub Actions on every pull request and on pushes to `main`.

The UI code lives in `tool/gui/`: `index.html` is markup only, and its CSS/JS are served from `tool/gui/static/` (`app.css` + `js/*.js` classic scripts, at URLs like `/static/js/api.js`). The script load order matters (api → ui → players → teams → portraits → lines → tools; the page boots at the end of `tools.js`), which `tests/test_static_assets.py` checks along with the absence of inline `<style>`/`<script>` bodies.

## Troubleshooting
- *"Python was not found"*: install Python (step 1) and run `run_gui.bat` again.
- *"Port 8765 is already in use"*: an old copy is still running; close its window or run `taskkill /F /IM python.exe`.
- *"Where is your NHL 24 game?" keeps appearing or "couldn't find any roster saves"*: pick the folder that has `user\home\<id>\savedata\<title id>\RosterCustom...` inside it (the game folder), or the folder holding the `RosterCustom` folders directly.
- *Could not download the NHL rosters*: you are offline or the NHL site blocked the request; the check uses the last saved copy and says how old it is (or explains to connect and run the check if no prior copy exists).
- Browse... does nothing: the folder window needs Python's tkinter; paste the path instead.

## Known limits
- NHL teams have a fixed number of roster rows (20-29). Real players beyond that sit on the AHL farm team with the NHL club as owner.
- Line slots are decoded (2026-10-30): "Edit lines" reads the real lines from the roster, in the order the game shows, and writes each pick into exactly that slot. It covers even strength (forwards, defence pairs, goalies), power play 1 and 2, 4-man power play 1 and 2, penalty kill 1-3, 3-man penalty kill 1-3, 4 on 4 lines 1-3, 3 on 3 lines 1-3, extra attacker and the shootout order. A player keeps his special-teams roles when he changes line; a player who stops dressing hands his roles to whoever takes his even-strength spot. Seven columns no game screen shows (two goalie-type, five skater-type) are left with their current holder. A few teams in some rosters have slot columns that are not held exactly once; for those the dialog shows a warning, falls back to the old statistical deal and cannot edit special teams. The column map is in tool/slotmap.py (found by moving one team's columns between players and reading the game's own line screens).
- Players the tool creates show the grey silhouette in game (or your own picture if you add one with Portrait...). The tool keeps an empty `<id>.dds` placeholder for each created player in `user\portrait_override` so the emulator does not show another player's picture; restart the game after saving a roster that has new players.
- Rosters saved by the game can contain extra data blocks; the tool keeps them as they are, but saving such a roster has not been verified in game.

See `GUI_PLAN.md` for the plan, decisions and the detailed status log.

- **Sync with Daily Faceoff** (Tools tab). Downloads the current line combinations of all 32 teams from dailyfaceoff.com (only when you click; a copy is kept in `data\dfo_cache.json` and reused for 5 minutes) and shows, per team, what the lines would be in the open roster. Tick the teams and press **Apply**: the open roster changes, nothing is written until you save (a backup is made first). Synced: forward lines, defence pairs, goalies, power play 1-2, penalty kill 1-2. Other lineups keep their players.
  - **Injured players are scratched.** The game has no injuries, so players Daily Faceoff lists on injured reserve are left out and the slot goes to the best healthy player of that position. If the roster has nobody else for a slot the injured player is kept and flagged in red. Day-to-day players stay in.
  - Players the site lists who are not on that team in your roster are skipped and the slot is filled; the preview lists them. Names are matched without accents and with first-name variants (Tommy / Thomas).
  - If dailyfaceoff.com changes its page layout the download fails with a message and the saved copy is used.
  - **Export list (text / CSV)** saves the preview of the ticked teams: who is scratched (injured, or not in the site's lines), who was not found, which slots were filled, and the full lines (forwards, defence, goalies, power play 1-2, penalty kill 1-2). The text file is a readable report per team; the CSV has one row per note or slot with team, section, slot, player, position and overall, and opens in a spreadsheet.
