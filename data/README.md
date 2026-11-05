# Data Directory: Provenance & Audit

This directory contains cached API responses, data mappings, and local working files used by the NHL 24 roster tools.

In accordance with [DATA_POLICY.md](../DATA_POLICY.md) and project principles in `ROADMAP.md` and `AGENTS.md`, **no EA proprietary data, player ratings, save files, or unlicensed scraped datasets may be committed or redistributed**.

---

## File Audit & Status Matrix

| File | Provenance & Source | Generation Method | Redistribution Status | Notes / Project Role |
|---|---|---|---|---|
| `ahl_rosters.txt` | statscrew.com (scraped 2026-10-20) | Scraped web data | **Prohibited** | Used by `tool/ahl_apply.py` and `tool/ahl_match.py`. To be replaced by pluggable source provider (issue #17/#18). |
| `api32.txt` | NHL Public Web API (`api-web.nhle.com`) | `nhlapi.fetch_all()` / `ops.refresh_real_rosters()` | **Generated Cache** | Dynamically fetched by the GUI Tools tab. Ignored by git; recreated on first run or on demand. |
| `api32.txt.prev` | NHL Public Web API snapshot | Created during live refresh | **Local Cache** | Backup copy created by `ops.refresh_real_rosters()`. Ignored in `.gitignore`. |
| `api32_hands.json` | NHL Public Web API player bio | Cached during `ops.refresh_real_rosters()` | **Generated Cache** | Cached player shooting hand (L/R) for lines editor. Ignored by git. |
| `api9.txt` | NHL Public Web API (9 teams) | Early test fetch | **Obsolete** | Early development test snapshot. Not redistributed. |
| `bio.txt` | NHL Public Web API player bio endpoints | Batch fetch of player bio fields | **Generated Cache** | Used by `tool/newplayers.py` (height, weight, shoots, country, dob, draft info). Fetchable from public API. |
| `decode_round2.json` | Save format reverse engineering | Research diff script | **Research Artifact** | Reverse engineering mapping of player field tags. Internal research only. |
| `dfo_cache.json` | Daily Faceoff line combinations | `tool/dfosync.py` | **Local Cache** | Cached JSON scrape from Daily Faceoff. Already in `.gitignore`. |
| `dfo_lines.py` | Daily Faceoff (scraped 2026-10-20) | Scraped static dictionary | **Prohibited** | Static snapshot of lines used by `tool/dfo_apply.py`. Dynamic sync replaces this in the GUI. |
| `draft_picks.txt` | NHL Draft API (`api-web.nhle.com/v1/draft/picks`) | Script fetch (2024–2026 drafts) | **Generated Cache** | Used by `tool/prospects_apply.py`. Fetchable from public API. |
| `ea.txt` | EA Sports NHL 24 / NHL 27 | Extracted game data & attributes | **Prohibited** | Proprietary EA player attributes, ratings, and X-Factors. Must never be tracked or redistributed. |
| `ea300.txt` | EA Sports NHL 27 Ratings Site | Scraped top 300 ratings | **Prohibited** | Proprietary EA ratings list. Must never be tracked or redistributed. |
| `ea_attr_extra.txt` | EA Sports game attribute dumps | Extracted save attributes | **Prohibited** | Proprietary EA attribute arrays. Must never be tracked or redistributed. |
| `mtl.txt` | NHL Public Web API | Early test fetch (Montreal) | **Obsolete** | Early development test snapshot. Not redistributed. |
| `nhlratings.txt` | nhlratings.net | Scraped site ratings | **Prohibited** | Unlicensed third-party ratings scrape. Must not be redistributed. |
| `ovr_manual.txt` | nhlratings.net | Manually extracted ratings/attributes | **Prohibited** | Unlicensed third-party ratings. Must not be redistributed. |
| `prospect_countries.txt` | Public draft country registries | Hand-curated mapping | **Permissible** | Reference table of player countries for junior/European placement heuristics. |
| `prospects.txt` | NHL Prospects API (`api-web.nhle.com/v1/prospects`) | Batch fetch of team pools | **Generated Cache** | Used by `tool/prospects_apply.py`. Fetchable from public API. |
| `prospects_report.txt` | `tool/prospects_apply.py` | Output execution log | **Generated Log** | Local execution report. Not tracked. |
| `teamsel_log.txt` | shadPS4 texture cache emulator logs | Diagnostic emulator run | **Local Log** | Diagnostic log. Already in `.gitignore`. |

---

## Generator Scripts & Dynamic Data

Rather than committing static data outputs, data should be generated or fetched on demand:
- **NHL Rosters & Hands**: Run through the GUI (**Tools > Real Rosters**) or `tool/nhlapi.py`.
- **Daily Faceoff Lines**: Synced live via **Tools > Daily Faceoff Sync** (`tool/dfosync.py`).
- **Ratings Policy**: Custom attributes and ratings adhere to community guidelines (see issue #21), never raw EA dumps.
- **Missing Data Handling**: If local cache files are absent, the application and CLI scripts degrade gracefully and explain what to fetch or configure.
