"""Goalies use all five silver X-Factor slots, like skaters (issue #16).

In-game goalie cards show five silver abilities; the fifth is the `tPzs` column. The tool used to
stop at four (a comment cited a "Dobes test" with no record). These tests run on fake rating
tables (same stand-in pattern as test_model_ovr_edit.py), so no game or save is needed.
"""
import pytest

import eaattr
import model
import ops
import searchindex


class FakeD:
    def __init__(self, vals, pos=6): self.vals = vals; self.pos = pos; self.db = bytearray(64)
    def get(self, T, f, r, col): return self.vals.get(col, 0)
    def put(self, T, f, r, col, v): self.vals[col] = v
    def player_get(self, i, tag): return self.pos if tag == 'gkKW' else 0
    def player_put(self, i, tag, v): pass


class FakeT:
    rec0 = 0; rs = 8


GK = {code: name for code, name in eaattr.GK_CODES.items()}
G5 = [201, 218, 206, 207, 209]           # five distinct goalie codes known to the catalog
SK5 = [1, 2, 3, 5, 6]                    # five distinct skater codes


def make(kind='G', **vals):
    cols = eaattr.GOALIE if kind == 'G' else eaattr.SKATER
    v = {c: 70 for c in cols.values()}; v['hFLF'] = 80; v.update(vals)
    m = model.Model.__new__(model.Model)
    m.d = FakeD(v, 6 if kind == 'G' else 1); m.snap = {}; m.edited = set(); m.log = []; m.names = {0: ('Test', 'Goalie')}
    m.sidx = None; m.sidx_touched = set(); m.sidx_stale = False
    m.rows = lambda i: (kind, 0)
    m.table = lambda k: (FakeT(), {})
    return m, v


def silver(v): return [v.get(c, 0) for c in eaattr.XF_SILVER]


def test_goalie_and_skater_share_the_same_five_silver_columns():
    assert model.GOALIE_SILVER == model.SKATER_SILVER == eaattr.XF_SILVER
    assert len(model.GOALIE_SILVER) == 5 and model.GOALIE_SILVER[-1] == 'tPzs'


def test_goalie_edit_writes_all_five_silver_slots():
    m, v = make('G')
    m.edit(0, {'xf': {'gold': 213, 'silver': G5}})
    assert v['JGFa'] == 213 and silver(v) == G5 and v['tPzs'] == G5[4]


def test_goalie_edit_with_fewer_silvers_clears_the_rest_including_tPzs():
    m, v = make('G', tPzs=209, RRDb=201, ndGk=218)
    m.edit(0, {'xf': {'gold': 0, 'silver': [206, 207]}})
    assert silver(v) == [206, 207, 0, 0, 0]


def test_goalie_edit_rejects_six_silvers_and_changes_nothing():
    m, v = make('G')
    with pytest.raises(ValueError, match='at most 5 silver'):
        m.edit(0, {'xf': {'gold': 0, 'silver': G5 + [211]}})
    assert silver(v) == [0] * 5


def test_goalie_edit_rejects_a_duplicate_in_the_fifth_slot():
    m, v = make('G')
    with pytest.raises(ValueError, match='twice'):
        m.edit(0, {'xf': {'gold': 0, 'silver': [201, 218, 206, 207, 201]}})


def test_skater_edit_is_unchanged_five_slots_and_skater_codes_only():
    m, v = make('S')
    m.edit(0, {'xf': {'gold': 6, 'silver': [1, 2, 3, 5, 8]}})
    assert silver(v) == [1, 2, 3, 5, 8]
    with pytest.raises(ValueError, match='not a known skater ability'):
        m.edit(0, {'xf': {'gold': 0, 'silver': [201]}})


def test_summary_and_detail_show_the_fifth_goalie_silver():
    m, v = make('G', JGFa=212, RRDb=218, ndGk=207, uSTl=0, sWCm=206, tPzs=201)
    s = m.summary(0)
    assert s['xf'] == {'gold': 212, 'silver': [218, 207, 0, 206, 201]}      # summary keeps slot positions
    row = searchindex.PlayerIndex.__new__(searchindex.PlayerIndex); row.m = m
    d = row._dyn(0, {'pos': 'G'})
    assert d['xf_gold'] == 212 and d['xf_silver'] == [218, 207, 206, 201]   # search row: filled slots only, tPzs included


def test_bulk_gold_set_keeps_the_goalies_fifth_silver():
    m, v = make('G', RRDb=218, tPzs=201)
    r = ops.bulk_edit(m, 'xf_set', [0], {'xf': 213})
    assert r['applied'] == 1 and not r['failed']
    assert v['JGFa'] == 213
    assert sorted(c for c in silver(v) if c) == [201, 218]                  # the fifth-slot ability survives (edit() packs silvers to the first slots)


def test_bulk_gold_set_rejects_gold_equal_to_the_fifth_silver():
    m, v = make('G', tPzs=201)
    r = ops.bulk_edit(m, 'xf_set', [0], {'xf': 201})                        # before the fix tPzs was invisible and this slipped through as a duplicate
    assert r['applied'] == 0 and 'twice' in r['failed'][0]


class GkDB:
    """Just enough of rostermod.DB for eaattr.apply_gk_xf: one goalie row."""
    def __init__(self, **vals): self.vals = vals
    def get(self, T, f, r, col): return self.vals.get(col, 0)
    def put(self, T, f, r, col, v): self.vals[col] = v


def gk_apply(abilities, **vals):
    d = GkDB(**vals)
    eaattr.apply_gk_xf(d, None, None, 0, {'abilities': abilities})
    return d.vals


def test_apply_gk_xf_fills_the_fifth_slot_when_four_are_taken():
    v = gk_apply(['Sponge'], RRDb=201, ndGk=218, uSTl=206, sWCm=207)
    assert v['tPzs'] == 217 and v['sWCm'] == 207


def test_apply_gk_xf_does_not_duplicate_an_ability_held_in_the_fifth_slot():
    v = gk_apply(['Dialed In'], RRDb=218, tPzs=201)
    assert v['RRDb'] == 218 and v['tPzs'] == 201 and v.get('ndGk', 0) == 0 and v.get('uSTl', 0) == 0


def test_apply_gk_xf_replaces_the_last_silver_slot_when_all_five_are_full():
    v = gk_apply(['Sponge'], RRDb=201, ndGk=218, uSTl=206, sWCm=207, tPzs=209)
    assert silver(v) == [201, 218, 206, 207, 217]
