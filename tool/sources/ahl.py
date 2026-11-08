"""AHL rosters as a sync source (issue #17).

Wraps the static file data/ahl_rosters.txt (parsed by ahl_match.load_ahl) in
the common Source interface: one section per team, entries are `name|pos|dob`.
The file is local data (not on every machine, and a scrape - see
DATA_POLICY.md), so when it is absent fetch_teams() returns an empty list
rather than an error: the source simply has no data.

Rosters only: the file has no lines, injuries or stats, so this source
declares `rosters` alone. Section names are the source-side club names;
ahl_match.GAME_NAME maps them to the in-game club where the two differ
(Bridgeport -> Hamilton).
"""
from ahl_match import load_ahl

from . import base


class AhlSource(base.Source):
    """AHL rosters from data/ahl_rosters.txt. Static, offline, rosters only."""
    key = 'ahl'
    league = 'ahl'
    needs_network = False
    capabilities = {'rosters': True, 'lines': False, 'injuries': False, 'stats': False}

    def fetch_teams(self):
        """-> [SrcTeam], one per file section (empty when data/ahl_rosters.txt is absent)."""
        out = []
        for name, players in load_ahl().items():
            roster = [base.SrcPlayer(name=n, pos=pos, dob=dob) for n, pos, dob in players]
            out.append(base.SrcTeam(name=name, slug=name, tri='', roster=roster))
        return out

    def fetch_player(self, ref):
        """ref = the full name exactly as written in the file. -> SrcPlayer or None."""
        for t in self.fetch_teams():
            for p in t.roster:
                if p.name == ref:
                    return p
        return None

    def changeset(self, m, teams=None):
        # issue #19 lands the change-set + apply path for AHL rosters; the Sync
        # page (#20) should treat this source as read-only until then.
        raise NotImplementedError('AHL roster changesets land in issue #19')
