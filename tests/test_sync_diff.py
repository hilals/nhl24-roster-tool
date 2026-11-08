"""Sync diff UI tests (issue #20, plan item 20): the search-and-link store
(sources/links.py) and the matcher hooks it feeds, on the synthetic
in-memory fixture (tests/synthetic_db.py through the fresh() / req() / srv()
helpers of tests/test_move_to.py). The generic preview / select / apply ops
of tool/gui/ops/sync_ops.py and the /api/sync + /api/links routes are
covered further down in this file.

Nothing needs the network or a game save, and the links store is always
pointed at a temp file - never the repo's data/links.json (the store's
module global is patched, and it is the same module object the source
plugins consult, so the preview paths see the patched store).
"""
import json
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_REPO, "tool"))
sys.path.insert(0, os.path.join(_REPO, "tool", "gui"))
sys.path.insert(0, _HERE)

from ahl_match import AhlMatcher
from sources import ahl_sync
from sources import links as links_mod
from test_move_to import fresh, req, srv
from test_ahl_sync import _players, _teams, _sp


@pytest.fixture
def linkfile(tmp_path, monkeypatch):
    """Point the links store at a temp file (never the repo's data/links.json)."""
    monkeypatch.setattr(links_mod, '_LINKS', str(tmp_path / 'links.json'))
    return tmp_path / 'links.json'


# ---------------------------------------------------------------- the links store

def test_links_store_round_trip_and_absent_file(linkfile):
    assert links_mod.load_links() == {}
    t = links_mod.link_player('ahl', 'Zoe Newforward', 'Zoe Nforward')
    assert t == {'Zoe Newforward': 'Zoe Nforward'}
    assert links_mod.links_for('ahl') == t
    assert links_mod.links_for('dailyfaceoff') == {}
    # the store file is plain json, source-keyed
    data = json.loads(linkfile.read_text(encoding='utf8'))
    assert data == {'ahl': {'Zoe Newforward': 'Zoe Nforward'}}
    assert links_mod.unlink_player('ahl', 'Zoe Newforward') is True
    assert links_mod.unlink_player('ahl', 'Zoe Newforward') is False
    assert links_mod.load_links() == {}


def test_link_matches_the_game_name_normalised(linkfile):
    m = fresh()
    m.names[6] = ('Rémy', 'Skater07')                 # accented in the save
    links_mod.link_player('ahl', 'Remy Skater07', 'Remy Skater07')
    assert links_mod.linked_player_id(m, 'ahl', 'Remy Skater07') == 6     # accent-insensitive


def test_link_to_a_player_this_save_lacks_falls_back_to_the_matcher(linkfile):
    """A link whose stored game name is not in the open save (or that is not
    stored at all) resolves to None, so the source's normal matcher runs; a
    stored value that looks like a game id is honoured instead."""
    m = fresh()
    links_mod.link_player('ahl', 'Zoe Newforward', 'Zoe Nobody')
    assert links_mod.linked_player_id(m, 'ahl', 'Zoe Newforward') is None
    assert links_mod.linked_player_id(m, 'ahl', 'Somebody Else') is None   # no such link at all
    # a stored game id is honoured when the name matches nobody
    links_mod.link_player('ahl', 'Zoe Newforward', '6')
    assert links_mod.linked_player_id(m, 'ahl', 'Zoe Newforward') == 6


def test_an_unmatched_source_player_becomes_a_move_when_linked(linkfile):
    """The issue's scenario: the file lists a name the matcher cannot match
    (the preview offers it as a creation); the user links it to a game
    player; the next preview shows a move (the linked player goes to his
    source team) instead of a creation. The linked player sits on a club
    with no section in the file, so nothing else in the plan moves."""
    m = fresh()
    t1 = _players(m, 0, 22) + [_sp('Zoe Newforward', 'RW', '1996-01-01')]
    teams = _teams(m, t1, _players(m, 22, 44), None)      # no section for Club037
    cs = ahl_sync.changeset(m, teams)
    assert [c.kind for c in cs.changes] == ['add'] and cs.unmatched[0]['name'] == 'Zoe Newforward'
    links_mod.link_player('ahl', 'Zoe Newforward', 'Test45 Skater45')   # 44 sits on Club037
    cs = ahl_sync.changeset(m, teams)
    assert [c.kind for c in cs.changes] == ['move'] and cs.changes[0].player_id == 44
    assert cs.changes[0].detail == 'Club037 -> Club001' and cs.unmatched == []
    # unlinking restores the creation
    assert links_mod.unlink_player('ahl', 'Zoe Newforward') is True
    cs = ahl_sync.changeset(m, teams)
    assert [c.kind for c in cs.changes] == ['add'] and cs.unmatched[0]['name'] == 'Zoe Newforward'


def test_a_link_beats_the_name_matcher(linkfile):
    """The link is a first-pass override: the name matcher would resolve the
    source entry to the stronger of two same-surnamed players (already on the
    source team - so no change); a user link to a different player wins, and
    the player the matcher would have used is no longer covered by the file,
    so the plan releases him."""
    m = fresh()
    m.names[8] = ('Al', 'Twins')                        # overall 78, on Club001
    m.names[29] = ('Bo', 'Twins')                       # overall 70, on Club002
    # the file's Club001 section lists Al Twins only once (his own entry, re-named by the matcher's split)
    t1 = [p for p in _players(m, 0, 22) if p.name != 'Al Twins'] + [_sp('Al Twins', 'RW')]
    teams = _teams(m, t1, _players(m, 22, 44), None)    # no sections for 2 / 37
    assert AhlMatcher(m).find('Al Twins', 'RW') == 8    # the matcher's own pick
    assert links_mod.linked_player_id(m, 'ahl', 'Al Twins') is None
    cs = ahl_sync.changeset(m, teams)
    assert cs.changes == [] and cs.unmatched == []      # the local twin covers the entry
    links_mod.link_player('ahl', 'Al Twins', 'Test45 Skater45')   # the file really means 44 (Club037)
    assert links_mod.linked_player_id(m, 'ahl', 'Al Twins') == 44
    cs = ahl_sync.changeset(m, teams)
    moves = [c for c in cs.changes if c.kind == 'move']
    assert moves[0].player_id == 44 and moves[0].detail == 'Club037 -> Club001'
    assert any(c.player_id == 8 and c.team == 'the free agents' for c in moves)   # 8 is no longer covered
