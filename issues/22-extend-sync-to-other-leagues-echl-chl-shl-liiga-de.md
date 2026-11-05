---
id: 22
title: Extend sync to other leagues (ECHL, CHL, SHL, Liiga, DEL...)
milestone: M3 League sync
labels: area:sync, area:leagues, type:feature
depends: 17, 19, 20
---

## Scope
Repeat the {#18} source review per league (one sub-task each), then add the sources that pass the terms-of-use check. Order of value: ECHL, OHL/WHL/QMJHL (CHL), SHL, Liiga, DEL, NL, Czech.

## Acceptance criteria
- Each league gets its own checkbox in this issue with link to its review in `docs/sync-sources.md`.
- A league without an acceptable source is documented as "manual CSV import" and supported by {#26}.
- Split into one pull request per league.
