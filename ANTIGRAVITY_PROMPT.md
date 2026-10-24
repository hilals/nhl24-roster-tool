# Task: find out why NHL 24 (shadPS4 fork) ignores roster edits when the ratings table is modified

You are investigating a reverse-engineering problem. Work autonomously, report findings with evidence, and do not guess when you can measure.

## Setting

- Game: NHL 24, PS4 title CUSA37933, running on a shadPS4 fork ("NHL24 PC"). Game folder `D:\Games\NHL 24`. Emulator source tree: `C:\nhl24build\src`.
- Custom roster saves live in `D:\Games\NHL 24\user\home\1000\savedata\CUSA37933\RosterCustom0 ... RosterCustom9`. Each slot folder has `DATA`, `INDEX`, `NAME` and `sce_sys\param.sfo`. In-game, folder `RosterCustomN` shows as "Custom Roster N+1".
- My Python tooling (a roster sync tool) is in `D:\Games\NHL 24\RosterTool\tool` (start with `nhlsave.py`, `rostermod.py`, `edb.py`, `tests_build.py`, `sync.py`). Backups of the original slots are in `D:\Games\NHL 24\RosterBackups`. Back up a slot before overwriting it, and never touch `RosterCustom3` (base) or `RosterCustom8` (original).

## File format (already worked out, verified)

- `DATA` is a chain of chunks `[u64 length][8 byte id][payload]`. Chunk 0 is JSON `{"IsBackup":false}`. Chunk 1 is the database: `0x01` + an LZ4 frame (64 KB independent blocks, xxh32 content checksum, then a u32 uncompressed size). Chunk 2 is 72 bytes, chunk 3 is JSON metadata with `FileCreateDate`, `FileDisplayName` and `CRCValue`. `INDEX` has 0x50-byte entries holding start/end/size for each chunk and must be rewritten when sizes change. The slot name must appear correctly in `INDEX`, `NAME` and `param.sfo` (`SAVEDATA_DIRECTORY`).
- The decompressed DB is 9,272,746 bytes: a 0x1b8-byte header with 52 table entries (4-char tag + offset), then 52 tables. Each table has a 40-byte header (schema hash, version, record size, count, field count at +28) and 16-byte field descriptors (type, bit offset, 4-char tag, bit width), then packed bit-field records. Table order differs between a freshly generated roster and a game-saved one; match tables by tag.
- Key tables: `ubPc` (players, 13,300 rows, 180 bytes each; names at byte 51 and 76; team field `dXSB`, 1-based team), `dSvy` (skater ratings, 11,518 rows, 88 bytes each, 7-bit attributes, linked to ubPc through field `wBIz`), `eGlu` (team roster rows with line/special-team slot flags, team field `dXSB` 0-based), `ZBac` (maps roster key to player), `xmja` (appearance), `kOtt` (teams).
- `CRCValue` is 9 base-62 segments of 6 characters (alphabet `0-9A-Za-z`), each decoding to a 32-bit value. I could not reproduce any of them with CRC32, CRC32C, Adler, xxh32/64/3 or FNV over any table, any contiguous range, or any 1 MiB window of the DB.

## The problem (this is what I need explained and fixed)

Everything below is built from base slot `RosterCustom3` (a roster the game itself saved), with my tool applying real-world NHL trades (edits to `ubPc` and `eGlu`) and re-dealing line slots (`eGlu`). After each build I restart the game and look at the roster.

Observed results:

| Content of the file | Result in game |
|---|---|
| `ubPc` + `eGlu` edits only (trades, jerseys, lines) | Loads, all trades visible |
| `ubPc` renamed players only (plus trades and lines) | Loads, trades visible, renamed players NOT visible |
| Trades + lines + ONE `dSvy` row edited (McDavid all attributes +20) | McDavid's new ratings ARE visible, but ALL trades and line changes are gone (default roster) |
| Trades + lines + a tiny `dSvy` edit (one attribute of one player, -3) | Looks like the default roster (trades gone) |
| Trades + lines + ratings refresh for 16 players | Default roster (trades gone) |
| Trades + lines + new players (ubPc record and dSvy row copied from a template) | Default roster |
| Same as the McDavid case but with `CRCValue` segment 6 set to the original roster's value, to a made-up value, or the whole `CRCValue` replaced with the original's | Identical to the McDavid case: ratings applied, trades missing |
| Same as the McDavid case recompressed with LZ4 fast mode, HC level 3, HC level 9, or all blocks stored uncompressed | Identical: ratings applied, trades missing |

So: any modification of the `dSvy` table makes the game take the `dSvy` change but drop the `ubPc`/`eGlu` changes, whereas `ubPc`/`eGlu` changes alone load fine. The checksum string and the compression settings do not change this. A separate oddity: edits to name fields in `ubPc` did not show up in game either.

When the game itself loads one of my working slots and the user saves it back (for example `RosterCustom7` after the trades-and-lines build), it writes a file in a slightly different layout: the DB chunk header length is smaller than the real stream, the INDEX is larger (352-384 bytes), and my decoder stops after 141 good LZ4 blocks. That file is a useful ground truth of what the game holds after loading.

## What I want you to do

1. Read the emulator source (savedata handling: `sceSaveData*`, file reads, mounting of `user\home\1000\savedata`) and look for anything that could cause a file to be read partially, cached, or replaced. In particular check whether the emulator layer treats the slot files differently depending on size, mtime or content.
2. Work out how the game decides which tables of a custom roster to apply. Hypotheses to test, in order: (a) the game applies the file as a diff against the default roster and has a limit or ordering rule for changed tables; (b) the game validates `dSvy` against something and on failure falls back to default for the other tables; (c) the 9 `CRCValue` segments are per-table-group hashes that the game computes with a custom function, and a mismatch in one group changes how the rest are loaded; (d) names and some fields live in a second structure (string tables or a cache) that my edits do not update.
3. If you can run the game under a debugger or trace the emulator, log which database tables the game reads from the save and what it does after reading the ratings table. Then explain why a modified `dSvy` suppresses the `ubPc` and `eGlu` changes.
4. Produce a minimal, reproducible fix: a Python function (or a patch to the build in `tests_build.py`) that writes a roster where ratings changes, trades, line changes and renamed or newly created players all show up together. Test it by building rosters into `RosterCustom4`, `RosterCustom5` or `RosterCustom6` only, and describe exactly what to look at in game to confirm.
5. Also determine, if possible: where X-Factors / abilities and "potential" are stored in this database, and the real algorithm for `CRCValue`.

## Constraints and reporting

- Do not modify `RosterCustom3`, `RosterCustom8` or anything in `RosterBackups`. Back up any slot before overwriting it.
- Only one change per test build, so each result is attributable. Say clearly when something is a hypothesis rather than a measurement.
- Finish with: the root cause (with evidence), the fix, the list of tests you ran and their outcomes, and anything still unknown.
