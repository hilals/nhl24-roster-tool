"""Two players with the same name on one team: Vancouver has a centre and a defenceman the game both calls Elias
Pettersson, and Daily Faceoff lists the defenceman as Elias Nils Pettersson. The lines sync matched neither.
Made-up players in the same situation; no save, no network."""
import json
import os
import sys
import types

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(_HERE), "tool"))
sys.path.insert(0, os.path.join(os.path.dirname(_HERE), "tool", "gui"))
sys.path.insert(0, _HERE)

import lineup
import ops.sync_ops as so
from sources import dailyfaceoff as dfo
from sources import links
from test_move_to import fresh

C, D, OTHER = 0, 1, 2
NAMES = [('Sam', 'Twin'), ('Sam', 'Twin'), ('Max', 'Other')]
POS = ['C', 'LD', 'RD']
NUM = [40, 25, 7]


@pytest.fixture(autouse=True)
def linkfile(tmp_path, monkeypatch):
    monkeypatch.setattr(links, '_LINKS', str(tmp_path / 'links.json'))
    monkeypatch.setattr(links, '_OLD_LINKS', str(tmp_path / 'old_links.json'))
    return tmp_path


def planner(ids=(C, D, OTHER)):
    m = types.SimpleNamespace(names=NAMES, d=types.SimpleNamespace(P=types.SimpleNamespace(n=len(NAMES))))
    pool = {i: {'id': i, 'first': NAMES[i][0], 'last': NAMES[i][1], 'pos': POS[i], 'ovr': 70, 'grp': lineup.group(POS[i]),
                'full': dfo.norm(''.join(NAMES[i])), 'ln': dfo.norm(NAMES[i][1]), 'num': NUM[i]} for i in ids}
    return dfo.Planner(m), pool


def e(name, group, inj='', num=None):
    return {'name': name, 'pos': 'x', 'group': group, 'inj': inj, 'num': num}


def test_the_line_position_tells_namesakes_apart():
    pl, pool = planner()
    assert pl.match('Sam Nils Twin', pool, 'D') == D
    assert pl.match('Sam Twin', pool, 'F') == C
    assert pl.match('Sam Twin', pool) is None              # nothing to tell them apart: no guess


def test_the_injured_one_is_not_the_one_on_a_pair():
    pl, pool = planner()
    assert pl.resolve([e('Sam Twin', 'ir', 'out'), e('Sam Nils Twin', 'd1')], pool) == [C, D]
    assert pl.resolve([e('Sam Twin', 'ir', 'out'), e('Sam Twin', 'd1')], pool) == [C, D]


def test_special_teams_use_the_position_from_the_lines():
    pl, pool = planner()
    page = [e('Sam Twin', 'f1'), e('Sam Nils Twin', 'd1'), e('Sam Nils Twin', 'pk1'), e('Sam Twin', 'pp1')]
    assert pl.resolve(page, pool) == [C, D, D, C]


def test_an_injured_namesake_who_is_not_on_the_team_does_not_scratch_the_other():
    pl, pool = planner(ids=(D, OTHER))
    assert pl.resolve([e('Sam Nils Twin', 'd1'), e('Sam Twin', 'ir', 'out')], pool) == [D, None]


def test_a_player_listed_both_on_a_line_and_injured_is_still_found():
    pl, pool = planner()
    assert pl.resolve([e('Max Other', 'd1'), e('Max Other', 'ir', 'ir')], pool) == [OTHER, OTHER]


def test_both_namesakes_injured():
    pl, pool = planner()
    assert set(pl.resolve([e('Sam Twin', 'ir', 'out'), e('Sam Nils Twin', 'ir', 'ir')], pool)) == {C, D}
    assert pl.resolve([e('Sam Twin', 'ir', 'out'), e('Sam Nils Twin', 'ir', 'dtd')], pool) == [None, None]    # no numbers (an old saved copy): unknown which


def test_the_number_tells_namesakes_apart_when_nothing_else_does():
    pl, pool = planner()
    assert pl.resolve([e('Sam Twin', 'ir', 'out', 40), e('Sam Nils Twin', 'ir', 'dtd', 25)], pool) == [C, D]
    assert pl.resolve([e('Sam Twin', 'ir', 'out', 99), e('Sam Nils Twin', 'ir', 'dtd', 98)], pool) == [None, None]
    pool[D].update(pos='LW', grp='F')                              # both forwards
    assert pl.resolve([e('Sam Nils Twin', 'f2', '', 25), e('Sam Twin', 'f1', '', 40)], pool) == [D, C]


def test_the_position_wins_over_the_number():
    pl, pool = planner()
    assert pl.resolve([e('Sam Nils Twin', 'd1', '', 40)], pool) == [D]      # the game still has old numbers


def test_the_download_keeps_the_jersey_number():
    t = dfo._team({'combinations': {'players': [{'name': 'Sam Twin', 'jerseyNumber': 40}]}})
    assert t['players'][0]['num'] == 40


@pytest.mark.parametrize('page, hurt', [
    ([('Sam Twin', 'ir', 'out'), ('Sam Nils Twin', 'd1', '')], {0}),
    ([('Sam Twin', 'f1', ''), ('Sam Nils Twin', 'ir', 'ir')], {1}),
    ([('Sam Twin', 'ir', 'out'), ('Sam Nils Twin', 'ir', 'ir')], {0, 1}),
    ([('Sam Twin', 'ir', 'out', 40), ('Sam Nils Twin', 'ir', 'dtd', 25)], {0}),
    ([('Sam Twin', 'ir', 'dtd', 40), ('Sam Nils Twin', 'ir', 'out', 25)], {1}),
    ([('Sam Twin', 'f1', ''), ('Sam Nils Twin', 'd1', '')], set())])
def test_the_real_roster_check_marks_only_the_injured_namesake(monkeypatch, page, hurt):
    m = fresh()
    tri = next(t for t, n in so.sync.TRI_TEAM0.items() if n == 0)                # the fixture's first team
    team = [i for i in range(m.d.P.n) if m.d.player_get(i, 'dXSB') == 1]
    centre = next(i for i in team if m.summary(i)['pos'] == 'C')
    dman = next(i for i in team if m.summary(i)['pos'] == 'LD')
    m.names[centre] = m.names[dman] = ('Sam', 'Twin')
    api = {tri: [['1', 'Sam', 'Twin', 40, 'C', ''], ['2', 'Sam', 'Twin', 25, 'D', '']]}
    monkeypatch.setattr(so, 'real_rosters', lambda refresh=True: (api, {'source': 'saved'}))
    monkeypatch.setattr(dfo, 'fetch_all', lambda refresh=True: ({tri: {'players': [e(*p) for p in page]}}, {}))
    so.realcheck(m, refresh=False)
    assert m._injured == {(centre, dman)[k] for k in hurt}


def test_a_link_with_the_player_number_picks_that_namesake():
    pl, pool = planner()
    links.link_player('dailyfaceoff', 'Sammy X', 'Sam Twin #1')
    assert pl.match('Sammy X', pool) == D
    links.link_player('dailyfaceoff', 'Sammy X', 'Sam Twin')     # a link by name alone, from an older version
    assert pl.match('Sammy X', pool, 'D') == D and pl.match('Sammy X', pool, 'F') == C
    links.link_player('dailyfaceoff', 'Sammy X', 'Sam Twin #2')  # another save: number 2 is somebody else there
    assert pl.match('Sammy X', pool) is None


def test_the_link_search_adds_the_number_only_for_namesakes():
    m = fresh()
    m.names[4] = m.names[6] = ('Sam', 'Twin'); m.names[5] = ('Solo', 'Twin')
    assert {r['id']: r['link'] for r in so.sync_link_search(m, 'dailyfaceoff', 'twin')} == {
        4: 'Sam Twin #4', 5: 'Solo Twin', 6: 'Sam Twin #6'}


def test_links_saved_in_the_old_folder_are_kept(linkfile):
    (linkfile / 'old_links.json').write_text(json.dumps({'ahl': {'A': 'B'}}), encoding='utf8')
    assert links.links_for('ahl') == {'A': 'B'}
    links.link_player('ahl', 'C', 'D')
    assert json.loads((linkfile / 'links.json').read_text(encoding='utf8')) == {'ahl': {'A': 'B', 'C': 'D'}}


def test_the_links_file_is_in_the_data_folder():
    import importlib.util
    spec = importlib.util.find_spec('sources.links')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)      # the unpatched path
    assert os.path.normpath(mod._LINKS) == os.path.join(os.path.dirname(_HERE), 'data', 'links.json')
