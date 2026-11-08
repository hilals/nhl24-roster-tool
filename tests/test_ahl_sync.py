"""AHL roster sync change-set tests (issue #19).

The pure core (sources/ahl_sync.plan / changeset) runs on the synthetic
fixture's MoveModel stand-in (tests/test_move_to.py: fresh(), teams 1 / 2 /
37), so nothing needs a save file, data/ahl_rosters.txt or the network.
Source team names match the stand-in's club names ('Club001' / 'Club002' /
'Club037'); every source player has a 1996 birth date, the year the fixture
players carry (qFnd = 96).
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_REPO, "tool"))
sys.path.insert(0, os.path.join(_REPO, "tool", "gui"))
sys.path.insert(0, _HERE)

import lineup
from sources import ahl_sync
from sources import base
from test_move_to import fresh


def _sp(name, pos, dob='1996-01-01'):
    return base.SrcPlayer(name=name, pos=pos, dob=dob)


def _players(m, start, end):
    """SrcTeams-ready players of the save block [start, end) (22 per team)."""
    out = []
    for i in range(start, end):
        loc = i % 22
        pos = 'G' if loc in (18, 19) else ('LD' if 12 <= loc <= 17 else 'RW')
        out.append(_sp(m.names[i][0] + ' ' + m.names[i][1], pos))
    return out


def _teams(m, club001, club002, club037):
    """One SrcTeam per given player list (None = no section for that club)."""
    out = []
    if club001 is not None:
        out.append(base.SrcTeam(name='Club001', slug='Club001', roster=club001))
    if club002 is not None:
        out.append(base.SrcTeam(name='Club002', slug='Club002', roster=club002))
    if club037 is not None:
        out.append(base.SrcTeam(name='Club037', slug='Club037', roster=club037))
    return out


def _by_kind(cs, kind):
    return [c for c in cs.changes if c.kind == kind]


# ---------------------------------------------------------------- scenarios

def test_changeset_is_empty_when_the_save_matches_the_file():
    m = fresh()
    cs = ahl_sync.changeset(m, _teams(m, _players(m, 0, 22), _players(m, 22, 44), _players(m, 44, 66)))
    assert (cs.source, cs.league) == ('ahl', 'ahl')
    assert cs.changes == [] and cs.unmatched == []


def test_cross_club_swap_plans_a_move_each_way():
    m = fresh()
    # 44 (Club037) is now with Club001 per the file; 1 (Club001) is with Club037
    t1 = _players(m, 0, 22)
    t1.remove(t1[1]); t1.append(_sp('Test45 Skater45', 'RW'))
    t37 = _players(m, 44, 66)
    t37.remove(t37[0]); t37.append(_sp('Test02 Skater02', 'RW'))
    cs = ahl_sync.changeset(m, _teams(m, t1, _players(m, 22, 44), t37))
    moves = _by_kind(cs, 'move')
    assert len(moves) == 2 and not _by_kind(cs, 'add') and cs.unmatched == []
    got = {c.player_id: (c.detail, c.team) for c in moves}
    assert set(got) == {44, 1}
    assert got[44][0] == 'Club037 -> Club001' and got[44][1] == 'Club001'
    # team 1 is NHL-band: the from-name is the game's NHL tri, not the stand-in's club name
    assert got[1][0].endswith('-> Club037') and got[1][1] == 'Club037'


def test_unlisted_players_on_a_listed_team_become_free_agents():
    m = fresh()
    # Club037's file section lists only its two forwards 44 / 45
    cs = ahl_sync.changeset(m, _teams(m, _players(m, 0, 22), _players(m, 22, 44), [_sp('Test45 Skater45', 'RW'), _sp('Test46 Skater46', 'RW')]))
    moves = _by_kind(cs, 'move')
    assert {c.player_id for c in moves} == set(range(44, 66)) - {44, 45}
    assert all(c.team == 'the free agents' and 'free agent' in c.detail for c in moves)
    assert not _by_kind(cs, 'add') and cs.unmatched == []


def test_a_free_agent_is_brought_in_when_the_file_lists_him_on_a_club():
    m = fresh()
    d = m.d
    lineup.remap_in(lineup.Team(m, 36), 45, 44)          # 44 (Club037) becomes a free agent
    assert d.player_get(44, 'dXSB') == 0
    t37 = _players(m, 44, 66)
    cs = ahl_sync.changeset(m, _teams(m, _players(m, 0, 22), _players(m, 22, 44), t37))
    moves = _by_kind(cs, 'move')
    assert [(c.player_id, c.team) for c in moves] == [(44, 'Club037')]
    assert moves[0].detail == 'free agent -> Club037'


def test_a_missing_player_becomes_an_add_with_policy_ratings():
    m = fresh()
    t2 = _players(m, 22, 44) + [_sp('Zoe Newforward', 'RW', '2007-01-01')]
    cs = ahl_sync.changeset(m, _teams(m, _players(m, 0, 22), t2, _players(m, 44, 66)))
    adds = _by_kind(cs, 'add')
    assert len(adds) == 1
    c = adds[0]
    assert (c.player, c.team, c.player_id) == ('Zoe Newforward', 'Club002', None)
    # 2007-born forward: 62 base - 3 (age 19) = 59, bottom role, HIGH potential
    assert 'overall 59, role 5, potential HIGH, formula' in c.detail
    assert any(u['name'] == 'Zoe Newforward' and u['team'] == 'Club002' for u in cs.unmatched)


def test_an_unmapped_team_is_noted_and_its_players_are_never_created():
    m = fresh()
    stray = base.SrcTeam(name='NoSuchClub', slug='NoSuchClub',
                         roster=[_sp('One Player', 'RW'), _sp('Two Player', 'LD')])
    cs = ahl_sync.changeset(m, _teams(m, _players(m, 0, 22), _players(m, 22, 44), _players(m, 44, 66)) + [stray])
    notes = _by_kind(cs, 'note')
    assert len(notes) == 1 and 'NoSuchClub' in notes[0].detail
    assert not _by_kind(cs, 'add')
    assert {u['name'] for u in cs.unmatched} == {'One Player', 'Two Player'}
    assert all(u['team'] == 'NoSuchClub' for u in cs.unmatched)


def test_the_game_name_bridge_maps_the_source_club_to_the_in_game_club():
    m = fresh()
    m.club_name = lambda t: 'Hamilton' if t == 37 else 'Club%03d' % t
    teams = [base.SrcTeam(name='Bridgeport', slug='Bridgeport', roster=_players(m, 44, 66))]
    cs = ahl_sync.changeset(m, teams)                     # file says Bridgeport, the game says Hamilton
    assert cs.changes == [] and cs.unmatched == []


def test_a_player_listed_on_two_teams_keeps_the_first_listing():
    m = fresh()
    # 44 (Club037) appears in Club037's section and again in Club001's (mid-season trade in the file)
    t1 = _players(m, 0, 22) + [_sp('Test45 Skater45', 'RW')]
    teams = [base.SrcTeam(name='Club037', slug='Club037', roster=_players(m, 44, 66)),
             base.SrcTeam(name='Club001', slug='Club001', roster=t1),
             base.SrcTeam(name='Club002', slug='Club002', roster=_players(m, 22, 44))]
    cs = ahl_sync.changeset(m, teams)
    notes = _by_kind(cs, 'note')
    assert len(notes) == 1 and notes[0].player == 'Test45 Skater45'
    assert 'both Club037 and Club001' in notes[0].detail and 'kept on Club037' in notes[0].detail
    assert not _by_kind(cs, 'move') and cs.unmatched == []


# ---------------------------------------------------------------- the matcher

def _matcher(m):
    from ahl_match import AhlMatcher
    return AhlMatcher(m)


def test_the_matcher_is_accent_insensitive():
    m = fresh()
    m.names[6] = ('Rémy', 'Skater07')
    am = _matcher(m)
    assert am.find('Rémy Skater07', 'RW') == 6
    assert am.find('Remy Skater07', 'RW') == 6           # normalisation strips the accent on both sides


def test_the_matcher_resolves_first_name_nicks_and_initials():
    m = fresh()
    m.names[7] = ('Johnjason', 'Skater08')
    am = _matcher(m)
    assert am.find('Jj Skater08', 'RW') == 7             # FIRST_ALIASES: jj -> johnjason
    assert am.find('Johnjason Skater08', 'RW') == 7


def test_the_matcher_requires_the_position_group_to_agree():
    m = fresh()
    am = _matcher(m)
    assert am.find('Test06 Skater06', 'RW') == 5
    assert am.find('Test06 Skater06', 'G') is None       # he is a forward
    assert am.find('Test06 Skater06', 'RW', '2000-01-01') is None   # the birth-year guard still applies


def test_the_matcher_takes_the_stronger_of_two_same_named_players():
    m = fresh()
    m.names[8] = ('Twin', 'Skater09')                    # team 1, overall 78
    m.names[29] = ('Twin', 'Skater09')                   # team 2, overall 70
    assert _matcher(m).find('Twin Skater09', 'RW') == 8  # same year and group: overall breaks the tie


def test_the_source_changeset_delegates_to_the_pure_core():
    from sources import ahl
    m = fresh()
    src = ahl.AhlSource()
    teams = _teams(m, _players(m, 0, 22), _players(m, 22, 44), _players(m, 44, 66))
    cs = src.changeset(m, teams=teams)                    # explicit teams: no data file involved
    assert (cs.source, cs.league, cs.changes, cs.unmatched) == ('ahl', 'ahl', [], [])
