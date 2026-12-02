"""Issue #97: Anaheim's first roster row has toWX 0.

A team's roster slots are numbered toWX = team0 * 40 + slot. Anaheim is team0 0,
so its slot 0 is the very first row of the table with toWX 0, the same value
that marks an unused row. The old `toWX > 0` test hid that row: the player on it
showed as "on the team but without an NHL roster row (not dressable)" and
Anaheim always carried a warning. rostermod.is_roster_row accepts row 0 (when it
belongs to team0 0) and nothing else with toWX 0.

No game or save needed: small fakes stand in for the DB tables (the approach of
tests/test_team_by_number.py, whose fixtures are reused).
"""
from rostermod import is_roster_row
from test_team_by_number import make_model, stub_summary


def _anaheim_model(row0_player=True, row0_dressed=True):
    """ANA (team0 0): rows 0-3, row 0 has toWX 0. i0 sits on row 0, i1-i3 on rows 1-3.
    Row 4 is an unused toWX 0 row of the same pool, far from row 0 in the table."""
    players = [(1, [0] if row0_player else []), (1, [1]), (1, [2]), (1, [3])]
    rows = [{'dXSB': 0, 'toWX': 0, 'ob66': 1 if row0_dressed else 0},   # 0 Anaheim slot 0
            {'dXSB': 0, 'toWX': 1, 'ob66': 1},                          # 1
            {'dXSB': 0, 'toWX': 2, 'ob66': 1},                          # 2
            {'dXSB': 0, 'toWX': 3, 'ob66': 1},                          # 3
            {'dXSB': 0, 'toWX': 0, 'ob66': 0}]                          # 4 unused, not a roster row
    m = make_model(players, rows)
    stub_summary(m, {0: ('LD', 82), 1: ('C', 80), 2: ('LW', 75), 3: ('G', 70)})
    return m


def test_row_zero_of_team_zero_is_a_roster_row():
    d = _anaheim_model().d
    assert is_roster_row(d, 0) is True       # the issue: toWX 0 but Anaheim's slot 0
    assert is_roster_row(d, 1) is True       # normal rows are unchanged
    assert is_roster_row(d, 3) is True


def test_other_toWX_zero_rows_stay_unused():
    d = _anaheim_model().d
    assert is_roster_row(d, 4) is False      # dXSB 0 pool row further down the table
    d2 = make_model([], [{'dXSB': 1, 'toWX': 0}, {'dXSB': 1, 'toWX': 0}]).d
    assert is_roster_row(d2, 0) is False     # row 0 of another team would not count
    assert is_roster_row(d2, 1) is False


def test_player_on_row_zero_is_on_the_team_not_in_not_dressable():
    m = _anaheim_model()
    got = m.team('ANA')
    assert got['not_dressable'] == []
    assert sorted(p['id'] for p in got['players']) == [0, 1, 2, 3]
    row0 = next(p for p in got['players'] if p['id'] == 0)
    assert row0['row'] == 0 and row0['dressed'] is True
    assert got['dressed_skaters'] == 3 and got['dressed_goalies'] == 1
    assert not any('without an NHL roster row' in i for i in got['issues'])


def test_team_list_counts_row_zero():
    m = _anaheim_model()
    ana = m.teams('nhl')[0]
    assert ana['roster'] == 4 and ana['dressed_skaters'] == 3
    assert not any('without an NHL roster row' in i for i in ana['issues'])


def test_empty_row_zero_is_reported_as_an_empty_row():
    """A vacated row 0 is a real, empty roster row now (it used to be invisible)."""
    m = _anaheim_model(row0_player=False)
    ana = m.teams('nhl')[0]
    assert '1 empty roster row(s)' in ana['issues']
    assert ana['roster'] == 3


# ---- the raw-bit paths on the synthetic DB (lines check, lines editor, trades)

def _zero_row0(m):
    """Give Anaheim's first row the toWX Anaheim's slot 0 really has (0)."""
    d = m.d
    assert d.get(d.E, d.ef, 0, 'dXSB') == 0 and d.get(d.E, d.ef, 0, 'toWX') > 0
    d.put(d.E, d.ef, 0, 'toWX', 0)


def test_lines_check_and_editor_see_row_zero():
    from test_lines_any_league import fresh
    import ops
    m = fresh()
    base_chk = ops.lines_check(m, 'nhl')
    base_state = ops.lines_state(m, 'ANA')
    _zero_row0(m)
    assert ops.lines_check(m, 'nhl') == base_chk     # linescheck's raw-bit loop keeps the row
    assert ops.lines_state(m, 'ANA') == base_state   # as do the editor and its not-in-rows list


def test_trade_and_roster_helpers_see_row_zero():
    from test_lines_any_league import fresh
    import lineup
    m = fresh()
    d = m.d
    base_rows = lineup.Team(m, 0).rows()
    _zero_row0(m)
    assert lineup.Team(m, 0).rows() == base_rows
    # the player bound to row 0 still has a row on his own team
    p = next(i for i in range(d.P.n) if d.player_get(i, 'dXSB') == 1 and 0 in d.roster_row(i))
    assert lineup.Team(m, 0).row_of(p) == 0
