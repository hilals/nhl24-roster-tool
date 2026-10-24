# Help me debug a Python roster editor for a hockey video game save file

I'm building a small hobby tool in Python that edits my own save files for the game NHL 24 (running on the shadPS4 emulator on my PC). It reads a custom-roster save, updates a few things such as team assignments, line assignments and player ratings, and writes the save back. Most of it works. One behaviour is confusing and I'd like a second pair of eyes.

All files are mine. The project is in `D:\Games\NHL 24\RosterTool\tool` (start with `nhlsave.py`, `rostermod.py`, `edb.py`, `tests_build.py`). Test saves are in `D:\Games\NHL 24\user\home\1000\savedata\CUSA37933\RosterCustom4`, `RosterCustom5` and `RosterCustom6` (these three are free to overwrite). Please do not change `RosterCustom3` or `RosterCustom8`.

## How the save is organised

- `DATA` is a list of chunks. Chunk 1 holds the roster database, compressed with the standard LZ4 frame format (64 KB blocks). `INDEX` stores the start, end and size of each chunk, so it must be updated when sizes change.
- The decompressed database contains 52 tables. Each table has a small header, field descriptors (tag, bit offset, bit width) and fixed-size records. The ones I edit are: `ubPc` (players, including team and jersey number), `eGlu` (team roster rows, including line slots) and `dSvy` (skater ratings, linked to players by the `wBIz` field).
- The metadata chunk contains a string called `CRCValue` made of nine 6-character groups. I have not worked out how it is computed. Changing it does not seem to affect loading.

## The behaviour I can't explain

I build each test save from the same base and restart the game before looking at the result.

1. Edits to `ubPc` and `eGlu` only (team changes, jersey numbers, line slots): the game shows all of them.
2. The same edits plus a change to one row of `dSvy` (for example raise one player's attributes by 20): the game shows the new ratings for that player, but all the `ubPc` and `eGlu` edits are missing, as if the game had used its default data for those tables.
3. Even a tiny `dSvy` change (one attribute of one player, minus 3) gives the same result: the other edits disappear.
4. It makes no difference if I change the `CRCValue` string, or if I compress the data with different LZ4 settings, or even store all blocks uncompressed.
5. Separately, changing player names in `ubPc` does not show up in the game either, although the team edits in the same table do.

## What I'd like

1. Read my code and tell me if something in how I rewrite the database, the table offsets, the chunk lengths or the `INDEX` entries could explain why a change to the `dSvy` table affects how the other tables are used. Table order and offsets differ between a save I generate and a save the game wrote itself, so please compare the two layouts carefully.
2. Suggest small experiments I can run (one change per test save) to narrow it down, and write the Python to produce those test saves in slots 4, 5 and 6.
3. If you find the cause, give me a corrected save-writing function and say what to look at in the game to confirm it.

Please be explicit about which statements are measured and which are guesses.
