# Lines readability outside the NHL — spike (issue #51, plan item 51)

Measured **2026-11-06** on slots **RosterCustom5 (RC5)** and **RosterCustom6 (RC6)**, both
treated as read-only: the script copies each slot to a temp folder, never writes back,
and never calls `Roster.save()`. **RC4 (Main) was not touched.**

Question answered for issue #10 (which *writes* lines to saves): *how many of the
game's ~577 teams does the existing line reader accept as valid lines, what breaks in
the rest, and is it safe to write lines per league?* All numbers below were measured,
not assumed.

## Method

- `python scripts/dump_lines_readability.py <slot folder> [--teams] [--json out.json]`
  (see script for the JSON schema). It refuses any path containing `RosterCustom4`,
  copies the slot to a temp folder, and deletes the copy on exit.
- A team **reads as lines** when the unmodified `tool/lineup.py` reader (`read_lines`)
  returns an assignment: every EVF/EVD/G slot column (12 EVF + 6 EVD + 2 G = 20 slots)
  must be held by one of the team's own players. Any slot held by another team's player
  — or by nobody — makes the team unreadable.
- **Round-trip dry run** (in memory only, on a second fresh copy of the temp slot): for
  every team that reads as real lines, `lineup.set_all` is called with exactly the lines
  `read_lines` returned, against a stub model whose `summary()` raises
  (`AssertionError`) — the same stub as the synthetic-fixture tests. The `eGlu` bytes
  before/after are compared: `identical` (set_all rewrote the same bytes), `changed`,
  `raised` (the write path needed a real `summary()` — special-role re-dealing), or
  `skipped` (team has no lines). **No save is ever written.**
- **`wBIz=0` shim (in-script only, `lineup.py` untouched):** 3,420 players share the
  empty game id `wBIz=0`, and ~3,233 `ZBac` records have no player on either end
  (`ykFq=0`; 4,069 rows sit on player-less keys across 1,024 team blocks). Without the
  shim, `DB.roster_row()` for a `w==0` key walks the full cross product of empty
  records — ~3.9 s per such player, ≈220 min (≈3.5 h) for a full scan over the
  3,420 such players. The script
  precomputes the zero-key row lists once (O(total rows)) and monkeypatches
  `roster_row` on the *temp copy's* DB only. See also the recommendation for #11.
- `POS = {1:'C', 2:'LW', 3:'RW', 4:'LD', 5:'RD', 6:'G'}` is copied **verbatim from
  `tool/gui/model.py:133`** (comment in the script names file + line). A drift test
  (`tests/test_dump_lines_readability.py::TestPosConstant`) re-reads that source line
  and asserts the copy still matches, so a future model.py change fails CI. The test
  file never imports `model.py` (keeps the suite game-free, like the CI).
- `posx%` = share of the 20 slot holders whose `gkKW` position code exactly matches
  the slot's expected position (LW slot → LW); `posg%` = share matching the group
  (forward/defence/goalie). `ownheld%` = share of the team's `toWX>0` rows whose
  occupant(s) are the team's own players (`wBIz` → `dXSB`), with player-less (`no
  occupant`) and shared (`2+ occupants`) rows counted separately.

Both slots carry 13,300 `ubPc` players, 19,030 `eGlu` rows, 577 `kOtt` team names;
10,183 rows counted (toWX>0, team 1..577), 7,626 of them dressed.

## Headline

- **271 of 577 teams read as valid lines**; 306 do not.
- All 255 readable teams of the NHL / minors / European leagues read, plus exactly
  **one classic team (n=279 Edmonton)**, **14 national teams** (n=329, 341, 356,
  368–378) and **n=379 Mascots East** (the only readable team in the registry's
  "unknown" bucket).
- CHEL (382–385), Circuit (386–425) and Circuit 9 (501–502) have **zero** readable
  teams.
- The failure is almost never a decode problem: nearly every unreadable team fails
  because one or more of its 20 line slots are **held by another team's players**
  (or, for Circuit 396–400, the rows carry **no slot bits at all**).
- Round-trip dry run: **0 identical, 0 changed, 271 raised** — under the stub, every
  readable team's `set_all` hits the `summary()` fallback (special-role re-dealing),
  so a real model (which the GUI already has) is required for any write; the dry run
  cannot additionally prove byte-identity on real data.
- The two slots are structurally identical (see RC5-vs-RC6); differences are
  player-attribute driven.

## Per-league table (RC5; RC6 identical except NHL posx 58.6 → 71.6)

`readok` = teams `read_lines` accepts. `d=20` = teams with exactly 20 dressed rows.
`ownheld%` over all counted rows of the league; `posx/posg` over the slot holders of
the readable teams. `rt` = round-trip outcome of the readable teams
(identical/changed/raised).

| league          | teams | with rows | readok | d=20 | ownheld% | posx% | posg% | typical failure | rt |
|-----------------|------:|----------:|-------:|-----:|---------:|------:|------:|-----------------|---:|
| nhl             | 32 | 32 | 32 | 32 | 100.0 | 58.6 | 100.0 | — | 32 |
| ahl             | 32 | 32 | 32 | 32 | 99.4 | 62.8 | 99.7 | — | 32 |
| echl            | 28 | 28 | 28 | 28 | 99.8 | 64.8 | 96.8 | — | 28 |
| ohl             | 20 | 18 | 18 | 18 | 100.0 | 55.3 | 96.7 | 97/98 have no rows | 18 |
| qmjhl           | 18 | 18 | 18 | 18 | 100.0 | 58.1 | 99.2 | — | 18 |
| whl             | 22 | 22 | 22 | 22 | 100.0 | 51.1 | 95.7 | — | 22 |
| top_prospects   | 2  | 2  | 2  | 2  | 100.0 | 65.0 | 100.0 | — | 2 |
| swedish_2nd     | 14 | 12 | 10 | 12 | 85.8 | 57.5 | 99.5 | 159/160: rows held by other teams' players, 0 own players; 161/162 no rows | 10 |
| shl             | 14 | 14 | 14 | 14 | 100.0 | 60.7 | 98.6 | — | 14 |
| liiga           | 15 | 15 | 15 | 15 | 99.8 | 68.3 | 99.3 | — | 15 |
| del             | 14 | 13 | 13 | 13 | 99.5 | 65.8 | 100.0 | 206 has no rows | 13 |
| czech           | 14 | 14 | 14 | 14 | 99.8 | 62.9 | 99.6 | — | 14 |
| swiss_nl        | 14 | 14 | 14 | 14 | 99.8 | 63.2 | 98.2 | — | 14 |
| mixed_europe    | 25 | 23 | 23 | 23 | 99.8 | 60.2 | 99.3 | 249/263 have no rows | 23 |
| classic         | 34 | 32 | 1  | 32 | 52.7 | 85.0 | 100.0 | rows cross-held by other classic teams (1–20 slots each); 277/278 no rows | 1 |
| national        | 74 | 72 | 14 | 72 | 36.3 | 82.1 | 100.0 | rows cross-held (only 36.3% own); 316/317 no rows | 14 |
| chel            | 4  | 4  | 0  | 4  | 1.1 | — | — | every row held by national-team players | 0 |
| circuit         | 40 | 15 | 0  | 8  | 14.6 | — | — | 386–395 rows cross-held (mostly national); 396–400 rows have no slot bits at all; 394–395 mostly own-held | 0 |
| circuit_9       | 2  | 0  | 0  | 0  | — | — | — | no rows at all (22 players each, all row-less) | 0 |
| unknown         | 159 | 5 | 1 | 5 | 22.3 | 75.0 | 95.0 | 33–36 division rows held by NHL players; rest have no rows (shells) | 1 |

Readable teams per league: nhl 32/32, ahl 32/32, echl 28/28, ohl 18/20 (not 97, 98),
qmjhl 18/18, whl 22/22, top_prospects 2/2 (157/158), swedish_2nd 10/14 (163–172),
shl 14/14, liiga 15/15, del 13/14 (not 206), czech 14/14, swiss_nl 14/14,
mixed_europe 23/25 (not 249, 263), classic **1/34 = n=279 Edmonton** (35 rows / 35
players, all own-held), national **14/72** = n=329, 341, 356, 368, 369, 370, 371,
372, 373, 374, 375, 376, 377, 378 (all own-held), chel 0/4, circuit 0/40,
circuit_9 0/2, unknown **1/159 = n=379 Mascots East**.

The `<1` ownheld% leaks in otherwise-clean leagues (AHL 99.4, ECHL 99.8, Liiga 99.8,
…) are the scattered `2+ occupants` rows (shared `wBIz` ids, below) — a handful of
rows per league, not a league-wide pattern.

## Special blocks

### Classic 271–304 (34 teams: NHL-club names + All-Time East/West/All-Star/Grit)

32 of 34 have rows (all 20 dressed); only **n=279 Edmonton** is own-held and reads.
The other 31 fail with **1–20 of their 20 EVF/EVD/G slots held by players who belong
to other classic teams** (e.g. n=271 Buffalo: 30 rows, 1 own player, 28 held by
swiss_nl players; n=293 Tampa Bay: 15 cross slots; n=304 All-Time Grit: 15). A few
rows are also held by players from nhl/other European leagues. The rows are
structurally normal (dressed, slot columns set); only *who holds them* is foreign.
**UNCONFIRMED:** whether the game displays these lines under the classic team or
under the player's home team, and whether it re-deals/normalizes cross-held rows on
load.

### National 305–378 (74 teams, 72 with rows)

14 read (the n=329–378 tail minus a few: 329 Norway, 341 Czechia, 356 Czechia,
368 Czechia, 369 France, 370 Finland, 371 Germany, 372 Hungary, 373 Japan,
374 Sweden, 375 Switzerland, 376 USA, 377 China, 378 Denmark). **Only 36.3% of the
1,824 block rows are held by the national team's own players.** Of the 1,824:
662 own-held, 0 unheld, 1 held by 2+ players (shared `wBIz` id, on the n=313
Great Britain block), and the remaining 1,161 held by players of *other* teams,
per bucket (the `national` bucket = rows held by *other* national teams):

| bucket | rows | bucket | rows | bucket | rows |
|--------|-----:|--------|-----:|--------|-----:|
| nhl | 263 | swiss_nl | 93 | whl | 11 |
| classic | 250 | ahl | 75 | qmjhl | 10 |
| mixed_europe | 128 | del | 64 | echl | 9 |
| national (other natl teams) | 75 | czech | 52 | top_prospects | 3 |
| liiga | 35 | shl | 34 | free agent | 29 |
| swedish_2nd | 17 | ohl | 12 | unknown | 1 |

Typical unreadable team (n=320 Russia: 29 rows, 28 held by nhl players; n=335
Slovakia: 30 rows all nhl). For the readable tail teams the own rows cover all 20
line slots, while their cross-held rows happen to sit outside the line slots.
**UNCONFIRMED:** the meaning of this block — who is supposed to hold national-team
rows and whether the game shows cross-held national lines at all.

### CHEL 382–385 (4 teams)

0/4 readable. All 93 block rows are held by **national-team players** (23 per team);
CHEL1 has 1 own player, the others none. **UNCONFIRMED:** what CHEL is in-game
and whether these teams are playable in this title (registry marks it non-playable).

### Circuit 386–425 (40 teams)

0/40 readable. Two patterns:
- **386–395** — 21–25 rows, mostly 20 dressed, rows held by national-team players
  (394/395 mostly own-held: 14/16 of 16/18 rows; the rest national/nhl/ahl).
- **396–400** — 7 rows each, all dressed, but **zero slot columns set**: 55 (396) or
  65 (397–400) visible `eGlu` bit columns are all 0 on every row. 397–400's rows are
  held by circuit players; 396's 7 rows are own-held. This is a *data property* (the
  columns exist in the table and are populated on every other league's rows), not a
  decode gap. **UNCONFIRMED:** how the game treats rows with no slot bits, and
  whether Circuit teams are playable here.
- 401–425: no rows at all (empty shells).

### Circuit 9 501–502

**22 players each, zero roster rows** — the players exist but nothing links them to
the team. No lines exist to read or write. **UNCONFIRMED** whether these teams are
playable in-game.

### Division rows 33–36 (unknown bucket)

Atlantic / Central / Metropolitan / Pacific: 20 rows each, all dressed, **0 players**,
every row held by NHL players. Presumably display rows for the team-select/division
screen. **UNCONFIRMED** — never verified in game. The rest of the unknown bucket
(269–270, 379–381, 426–500, 503–577) is empty shells, except n=379 **Mascots East**
(23 rows, all own-held — the one readable unknown-bucket team; presumably cosmetic)
and n=512 `$BURNABY` (232 players, no rows; it holds all 227 of the rostered
`wBIz=0` players).

## Anomalies (aggregate only — no player names in this repo)

- `ZBac` key held by 2+ rows: **0 keys** (invariant holds in both slots).
- `wBIz` used by 2+ players: **2 ids, 5 players** (buckets: ahl 1, swedish_2nd 1,
  unknown 3) — these surface as the scattered `2+ occupants` rows on ~14 teams.
- Player holding 2+ real rows on one team: **0** (invariant holds).
- Players with empty game id `wBIz=0`: **3,420** (227 of them rostered, all on
  team 512); 4,069 rows sit on player-less `ZBac` keys (ykFq=0) across 1,024 team
  blocks. This is the pathology behind the shim in the Method section.

## Teams-tab cross-check (one sample team per league)

`ours` = raw counts from this spike; `list` = `leagueteams.league_teams` output (what
the Teams tab shows): players (dXSB), roster_rows (eGlu block, toWX>0), dressed
(one-bit index 66) — same predicates, so **players/rows/dressed agree exactly in all
19 samples**. `list-roster` = own players who hold a row (what the roster page,
issue #9, renders); `cross-held` = rows in the block held by players of other teams.

| league | team (n) | players o/l | rows o/l | list-roster | cross-held | unheld |
|--------|----------|------------:|---------:|------------:|-----------:|-------:|
| nhl | Toronto (28) | 29/29 | 29/29 | 29 | 0 | 0 |
| ahl | Utica (66) | 31/31 | 31/31 | 31 | 0 | 0 |
| echl | Florida (73) | 27/27 | 27/27 | 27 | 0 | 0 |
| ohl | Flint (99) | 27/27 | 27/27 | 27 | 0 | 0 |
| qmjhl | Moncton (126) | 27/27 | 27/27 | 27 | 0 | 0 |
| whl | Kamloops (139) | 32/32 | 32/32 | 32 | 0 | 0 |
| top_prospects | Top Prospects White (158) | 28/28 | 28/28 | 28 | 0 | 0 |
| swedish_2nd | Mora (166) | 30/30 | 30/30 | 30 | 0 | 0 |
| shl | Lule (179) | 31/31 | 31/31 | 31 | 0 | 0 |
| liiga | JYP (192) | 34/34 | 34/34 | 34 | 0 | 0 |
| del | Fischtown (205) | 35/35 | 35/35 | 35 | 0 | 0 |
| czech | Litvinov (221) | 33/33 | 33/33 | 33 | 0 | 0 |
| swiss_nl | Geneve-Servette (237) | 36/36 | 36/36 | 36 | 0 | 0 |
| mixed_europe | Bolzano (244) | 33/33 | 33/33 | 33 | 0 | 0 |
| classic | Hartford (298) | 26/26 | 40/40 | 26 | 14 | 0 |
| national | Austria (305) | 20/20 | 39/39 | 20 | 19 | 0 |
| chel | CHEL1 (382) | 1/1 | 24/24 | 1 | 23 | 0 |
| circuit | Circuit 1 Team 6 (391) | 0/0 | 25/25 | 0 | 25 | 0 |
| circuit_9 | Circuit 9 Team 11 (501) | 22/22 | 0/0 | 0 | 0 | 0 |

Where and why the views differ: the Teams-tab **row count is a block count** (rows
with `dXSB == number-1, toWX>0`, whoever holds them), while the player-based views
(roster page, `list-roster`) only see **own players** holding such a row. The gap is
exactly the cross-held rows above: Hartford's block has 40 rows but only 26 own
players hold them; Austria's 39 rows show 20 players; CHEL1's 24 rows show 1;
Circuit 1 Team 6's 25 rows show none. Clean leagues have zero gap (e.g. Toronto
29/29). So for classic/national/CHEL/circuit the Teams tab overstates what the
roster page can act on — relevant to #10/#12: any per-league UI logic that assumes
"rows == players with rows" is only true for own-held leagues.

## RC5 vs RC6 (same measurement, both slots)

Structurally **identical**: same row/holder/readability numbers, same anomalies, same
national-block holder mix, same cross-check, same round-trip split (271 raised /
306 skipped), same timings shape. Only player-attribute-driven differences:

- **NHL `pos.exact`** on 28 of 32 teams (league average 58.6% → 71.6%): the slots'
  position codes (`gkKW`) differ between the slots' player sets, so the "slot holds
  the right position" rate moves; slot *structure* is unchanged.
- **Round-trip exception type** on 9 NHL teams (4, 11, 15, 21, 22, 24, 26, 30, 31)
  flips ValueError → TypeError: a player-attribute difference changes which
  special-role re-dealing fallback in `set_all` fires first. No effect on
  recommendation: both mean "a real model is required to write".

Timings: RC5 total 19.34 s (pre-scan 0.1 s / readability 10.0 s / round-trip 8.7 s);
RC6 17.93 s (0.1 / 9.5 / 7.9).

## Timing vs issue #11 (<10 s full-league check)

A full 577-team scan takes **19.3 s (RC5) / 17.9 s (RC6)** — over the #11 target.
The dominant avoidable cost is the `wBIz=0` pathology: *without* the shim the same
scan takes ≈220 min (≈3.5 h: 3,420 empty-id players × ~3.9 s each). If #11 makes
`DB.roster_row` (or the `lineup.py` row lookup it uses) handle `w==0` keys in O(1)
— as the in-script shim does — the scan should land near the remaining cost of two
full 19,030-row `eGlu` passes plus per-team holder classification, which is a
fraction of a second to a few seconds. **Do not ship #10's check without that fix**
or any full-league scan will hang.

## Recommendation for issue #10 (writing lines)

1. **Allow line writing for own-held leagues only:** nhl, ahl, echl, ohl, qmjhl,
   whl, top_prospects, swedish_2nd, shl, liiga, del, czech, swiss_nl,
   mixed_europe. All their readable teams are fully or near-fully own-held,
   `read_lines` works, and the write path (`set_all`) is the same one already used
   for NHL lines. Note the measured caveat: the stub dry run raises on *every*
   readable team because special roles are re-dealt via `summary()` — with the real
   GUI model this is exactly the (working) NHL write path, so this is expected, not
   a blocker.
2. **Do not allow line writing for:** classic (271–304), national (305–378), chel
   (382–385), circuit (386–425), circuit_9 (501–502, no rows exist), and the rest
   of the unknown bucket. Their rows are cross-held by other teams' players
   (national: only 36.3% own; CHEL/Circuit: ~0% own) or absent entirely; `set_all`
   re-deals the whole team block and would move other teams' players or corrupt
   their lines. Enabling any of them first needs (a) a decode/rules decision for the
   block and (b) the in-game checks below.
3. **n=279 Edmonton and the 14 readable national teams** read as all-own lines;
   they *could* be written without touching other teams' players, but the game's
   behaviour for these blocks is UNCONFIRMED — keep them read-only until the
   in-game checklist passes.
4. Fix `roster_row` `w==0` handling (per #11) before any full-league line check.

### In-game verification checklist (Hilal, on a test slot — never RC4)

1. On a test slot (RC5 or RC6, backup first via the normal write path), write new
   lines for **n=279 Edmonton** (classic) and **n=329 Norway** (national) using the
   readable lines the reader returns (or any valid re-deal of them).
2. Load the slot in game and check:
   - Edmonton's and Norway's lines display as written (lineups / team-select);
   - other classic teams (e.g. 293 Tampa Bay, 298 Hartford) and other national teams
     (e.g. 305 Austria, 335 Slovakia) still show their *original* lines — the
     cross-held rows must be untouched;
   - division rows 33–36 and CHEL 382–385 are unchanged in whatever screen shows
     them; no crash on team select; the slot loads without a corrupt warning.
3. Save in game (or at least load fully), then dump the slot again with this script
   and diff: the only changed rows must be Edmonton's/ Norway's own rows.

## Reproducing

```
python scripts/dump_lines_readability.py "<...\savedata\CUSA37933>\RosterCustom5" --teams --json out.json
python scripts/dump_lines_readability.py "<...\savedata\CUSA37933>\RosterCustom6" --teams --json out.json
```

(Any slot folder works; `RosterCustom4` is refused. This doc contains aggregate
counts and team names only — no player names or ratings, per DATA_POLICY.md.)
