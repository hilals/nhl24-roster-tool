# NHL 24 Roster Editor

A local editor for the roster saves of **NHL 24** (PC build, including the shadPS4
setup): search and edit players, overall / role / potential / X-Factors /
attributes and portraits, edit lines and special teams, sync rosters from
external sources (Daily Faceoff, AHL), trade, create and park players — with
undo, per-operation review, and a backup of every slot before each write.
Everything runs on your own machine; the tool never uploads anything.

## Install (one-click Windows package)

1. Download the latest **`nhl24-roster-editor-v…zip`** from the [Releases page](https://github.com/hilals/nhl24-roster-tool/releases).
2. Extract the zip anywhere (next to your NHL 24 game folder is convenient).
3. Double-click **`run_gui.bat`** — no Python or anything else to install.
4. If the editor does not find your game automatically, type or browse the game
   folder on the setup screen (the folder that contains `user\home`).
5. Open **http://127.0.0.1:8765** in your browser and start editing.

Use the free test slots (`RosterCustom5` / `RosterCustom6`) until you are
comfortable with it; your Main roster (`RosterCustom4`) is only written after a
double confirmation and is always backed up first. The full manual is
[GUI_README.md](GUI_README.md); the in-game verification checklist is
[docs/verification.md](docs/verification.md).

If the window closes immediately after starting, Windows is probably missing
the [Visual C++ Redistributable 2015–2022 (x64)](https://aka.ms/vs/17/release/vc_redist.x64.exe)
— install it and try again.

## Run from source (development)

Requires Python 3.10+:

1. `run_gui.bat` (installs `lz4` + `xxhash` on first run)
2. development dependencies: `pip install -r requirements-dev.txt`
3. tests: `python -m pytest` (the real-save tests additionally need
   `NHL24_TEST_SAVE` pointed at a **test** slot — `RosterCustom5` or
   `RosterCustom6`, never the Main slot)

## Releasing

Tag `vYYYY.MM` (matching `tool/gui/version.py`). GitHub Actions then builds the
package on a clean Windows runner, smoke-tests it on the bundled interpreter,
and attaches the zip to the release.

## Data policy

No game data, player ratings or portraits are ever stored in this repository
(see `DATA_POLICY.md` in the source tree). Files you create locally — the
source data files, name links, draft picks — stay local and are gitignored.
