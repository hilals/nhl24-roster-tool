"""League registry: which team numbers belong to which league (plan item 07, issue #7).

Built from docs/leagues.md (plan item 06, measured from read-only copies of
test slots RC5/RC6). The save contains no league/conference/division table of
any kind (see "Table-list findings" in docs/leagues.md), so membership is
hard-coded here as team-number bands. Re-run scripts/dump_leagues.py on a
test slot to re-verify the bands before trusting them on a new game version.

TEAM NUMBER CONVENTION (easy to get wrong)
    This module works in team numbers = the `dXSB` value = team index + 1.
    `sync.TRI_TEAM0` and `lineup.Team` use the 0-based "team0" index instead:
    ANA is team0 0 = team number 1 here; SEA is team0 31 = team number 32.
    Convert with team0_of() / number_of().

league_of() contract (see also the module-level UNKNOWN note below)
    - a team number inside a league's band -> that league;
    - any other in-save team number (1..577) that belongs to no league,
      i.e. the documented special bands 33-36, 269-270, 379-381, 426-500
      and 503-577 -> LEAGUES["unknown"];
    - 0 (free agent) -> LEAGUES["unknown"];
    - negative numbers -> LEAGUES["unknown"];
    - numbers above 577 -> LEAGUES["unknown"] (kOtt ends at 577 in the saves
      checked by issue 06; the "603+" baseline claim is UNCHECKABLE there).
    With the current table league_of() therefore always returns a League;
    the `None` in the signature is kept for the issue #7 API shape in case a
    future table revision leaves a number unclassified.

No save access and no GUI: this is a pure data module. Later issues pass
kOtt names to teams_in() via its `names` argument.
"""
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sync import TEAM_NAME  # noqa: E402  inverse of sync.TRI_TEAM0 (team0 -> tri)

_TIER_DOC = """Tier is set only where the doc/ROADMAP gives one (NHL=1, AHL=2, ECHL=3); None elsewhere."""


@dataclass(frozen=True)
class League:
    """One league band. `team_numbers` is a tuple of inclusive (lo, hi) team-number pairs."""

    key: str
    name: str
    team_numbers: tuple[tuple[int, int], ...]
    tier: int | None
    playable: bool
    notes: str
    roster_rules: object | None = None  # per-league rules arrive in issue 12; do not invent limits

    def has(self, number: int) -> bool:
        return any(lo <= number <= hi for lo, hi in self.team_numbers)


@dataclass(frozen=True)
class TeamRef:
    """One team: its team number, a display name, and (NHL only) its tri code."""

    number: int
    name: str
    tri: str | None


LEAGUES: dict[str, League] = {
    "nhl": League(
        key="nhl", name="NHL", team_numbers=((1, 32),), tier=1, playable=True,
        notes=("VERIFIED: 32 clubs, all with roster rows (795 rows); all names match NHL clubs. "
               "tri codes come from sync.TRI_TEAM0 (team0 = team number - 1)."),
    ),
    "ahl": League(
        key="ahl", name="AHL", team_numbers=((37, 68),), tier=2, playable=True,
        notes="VERIFIED: 32 teams, all with roster rows (859 rows).",
    ),
    "echl": League(
        key="echl", name="ECHL", team_numbers=((69, 96),), tier=3, playable=True,
        notes="VERIFIED: 28 teams, all with roster rows (660 rows).",
    ),
    "ohl": League(
        key="ohl", name="OHL", team_numbers=((97, 116),), tier=None, playable=True,
        notes=("Corrected range 97-116 (issue 06): the baseline said 99-116, but 97 (Barrie) and "
               "98 (Erie) are OHL clubs sitting below it - both empty shells (0 players, 0 rows). "
               "18 teams have players (450 rows)."),
    ),
    "qmjhl": League(
        key="qmjhl", name="QMJHL", team_numbers=((117, 134),), tier=None, playable=True,
        notes="VERIFIED: 18 teams, all with roster rows (449 rows).",
    ),
    "whl": League(
        key="whl", name="WHL", team_numbers=((135, 156),), tier=None, playable=True,
        notes="VERIFIED: 22 teams, all with roster rows (561 rows).",
    ),
    "top_prospects": League(
        key="top_prospects", name="Top Prospects", team_numbers=((157, 158),), tier=None, playable=True,
        notes="VERIFIED: 2 teams (Red / White), both with players (25-28) and roster rows (53 rows).",
    ),
    "swedish_2nd": League(
        key="swedish_2nd", name="Swedish 2nd tier", team_numbers=((159, 172),), tier=None, playable=True,
        notes=("Corrected range 159-172 (issue 06): the baseline said 163-172, but 159 (AIK) and "
               "160 (Almtuna) have 22/21 rows without players, and 161 (Bjorkloven) / 162 (Djurg) "
               "are shells. 10 teams have players (267 rows)."),
    ),
    "shl": League(
        key="shl", name="SHL", team_numbers=((173, 186),), tier=None, playable=True,
        notes="VERIFIED: 14 teams, all with roster rows (385 rows).",
    ),
    "liiga": League(
        key="liiga", name="Liiga", team_numbers=((187, 201),), tier=None, playable=True,
        notes="VERIFIED: 15 teams, all with roster rows (447 rows).",
    ),
    "del": League(
        key="del", name="DEL", team_numbers=((202, 215),), tier=None, playable=True,
        notes="VERIFIED: 14 teams, 13 of 14 with players (380 rows); 206 (Ingolstadt) is an empty shell.",
    ),
    "czech": League(
        key="czech", name="Czech", team_numbers=((216, 229),), tier=None, playable=True,
        notes="VERIFIED: 14 teams, all with roster rows (401 rows).",
    ),
    "swiss_nl": League(
        key="swiss_nl", name="Swiss NL", team_numbers=((230, 243),), tier=None, playable=True,
        notes="VERIFIED: 14 teams, all with roster rows (423 rows).",
    ),
    "mixed_europe": League(
        key="mixed_europe", name="Mixed European league", team_numbers=((244, 268),), tier=None, playable=True,
        notes=("Label CONTRADICTED by issue 06: not mostly Austrian - Austrian clubs (Black Wings, "
               "Vorarlberg, Graz, KAC, Salzburg, Vienna, VSV) mixed with Italian (Bolzano, Pustertal, "
               "Asiago), Hungarian (Fehervar), Swiss (Davos), French (Rouen), Norwegian (Stavanger), "
               "Slovak (HC Ko), N. Irish (Belfast), Czech (Pardubice), Swedish, Finnish (Kalpa); "
               "plus odd entries 263 (Canada, shell) and 268 (Anaheim, shell with an NHL name). "
               "23 of 25 teams active (655 rows)."),
    ),
    "classic": League(
        key="classic", name="Classic / legends / all-time", team_numbers=((271, 304),), tier=None, playable=True,
        notes=("VERIFIED: 34 teams - 27 current-club names + Hartford + Minnesota (2nd entry) + Quebec + "
               "All-Time East/West/All-Star/Grit; 29 active (1081 rows on 32 of 34); many teams hold rows "
               "with only 0-3 players (partially filled legacy rosters); 277/278 (Dallas, Detroit) are "
               "shells; the five current-club names absent from the band are ANA, BOS, SEA, UTA, VGK "
               "(269-270 are Arizona/Boston shells just below the band)."),
    ),
    "national": League(
        key="national", name="National teams", team_numbers=((305, 378),), tier=None, playable=True,
        notes=("VERIFIED with mislabel: four stacked blocks (305-328, 329-354, 355-364, 365-378 - "
               "same countries repeated, probably different tournaments); 53 of the 75 teams in "
               "305-379 active (1847 rows); 316/317 (Kazakstan, Latvia) are empty shells. "
               "379 is EXCLUDED from this league: it is 'Mascots East', not a national team "
               "(issue 06 correction) - see the unknown entry."),
    ),
    "chel": League(
        key="chel", name="World of CHEL", team_numbers=((382, 385),), tier=None, playable=False,
        notes=("Mode teams: 382 (CHEL1, 1 player, 24 rows), 383-385 (CHEL2-4, mostly empty: 0-25 rows). "
               "playable=False: mostly shells with no usable roster data; a later issue may flip the flag "
               "once lines work is verified here."),
    ),
    "circuit": League(
        key="circuit", name="Circuit 1/2", team_numbers=((386, 425),), tier=None, playable=False,
        notes=("Mode teams: 386-405 = Circuit 1 Team 1-20, 406-425 = Circuit 2 Team 1-20 (the stored "
               "list is scrambled: 'Team 19' appears twice, at 414 and 424). Mostly empty: 394-396 have "
               "7-16 players and 41 rows, 406-425 almost no players. playable=False; a later issue may "
               "flip the flag once lines work is verified here."),
    ),
    "circuit_9": League(
        key="circuit_9", name="Circuit 9 (Teams 11/12)", team_numbers=((501, 502),), tier=None, playable=False,
        notes=("Players exist (22 each) but 0 roster rows - they cannot take rows, so playable=False. "
               "Oddity recorded as seen: the kOtt record holds two different names ("
               "'Circuit 9 Team 11' and 'Circuit 8 - Bruins'); meaning unknown."),
    ),
    "unknown": League(
        key="unknown", name="Unknown / special (non-league)",
        team_numbers=((33, 36), (269, 270), (379, 381), (426, 500), (503, 577)),
        tier=None, playable=False,
        notes=("Team numbers that belong to no league in docs/leagues.md: 33-36 = NHL division names "
               "(Atlantic, Central, Metropolitan, Pacific; 20 rows each, 0 players; purpose UNCONFIRMED - "
               "probably a playoff division-bracket template); 269-270 = Arizona/Boston shells; "
               "379-381 = Mascots East / Mascots West / Fridge Raiders; 426-445 = a second set of "
               "national-team shells; 446-465 = NHL-club-name shells; 466-500 and 503-506 = circuit/"
               "celebrity/CPU mode teams (501-502 is the circuit_9 entry); 507-524 = $-prefixed "
               "user-created private teams (512 is an oversized 232-player team with no rows - user data "
               "on a test slot, not EA data); 525-531 = misc shells; 532-577 = 46 nameless empty records. "
               "league_of() also returns this entry for 0 (free agent), negative numbers and numbers "
               "above 577, which are not team numbers at all in the checked saves."),
    ),
}

#: With the current table, any int not in a league band (including 0, negatives and >577)
#: classifies as the explicit "unknown" entry instead of being left unclassified.
UNKNOWN = LEAGUES["unknown"]


def league_of(team_number: int) -> League | None:
    """Classify a team number (dXSB value, see module docstring) into a league.

    Returns the league whose band contains `team_number`, or LEAGUES["unknown"]
    for everything else (documented in the module docstring: in-save gaps, 0,
    negatives and >577 all land in "unknown"). `None` is not produced by the
    current table; it is kept in the return type for the issue #7 API shape.
    """
    for league in LEAGUES.values():
        if league is UNKNOWN:
            continue
        if league.has(team_number):
            return league
    return UNKNOWN


def teams_in(league_key: str, names: Mapping[int, str] | None = None) -> list[TeamRef]:
    """All teams of a league as TeamRef(number, name, tri), in team-number order.

    This module does not read a save: `names` is an optional {team_number: name}
    mapping supplied by the caller (later issues pass the kOtt names); without
    it each team gets a placeholder name like "Team 97". `tri` is the NHL
    three-letter code from sync.TRI_TEAM0 (shifted by +1 for team numbers) for
    "nhl" teams only, else None. Raises ValueError for an unknown league key.
    """
    try:
        league = LEAGUES[league_key]
    except KeyError:
        raise ValueError(
            f"unknown league key {league_key!r}; known keys: {', '.join(LEAGUES)}"
        ) from None
    out = []
    for lo, hi in league.team_numbers:
        for number in range(lo, hi + 1):
            tri = TEAM_NAME.get(number - 1) if league.key == "nhl" else None
            name = names.get(number) if names is not None else None
            if name is None:
                name = f"Team {number}"
            out.append(TeamRef(number, name, tri))
    return out


def team0_of(number: int) -> int:
    """Team number (dXSB) -> the 0-based team0 index used by sync.TRI_TEAM0 / lineup.Team."""
    return number - 1


def number_of(team0: int) -> int:
    """0-based team0 index -> team number (dXSB)."""
    return team0 + 1
