"""Synthetic-fixture tests for the DB bit-field and line logic (plan item 35, issue #36).

make_synthetic_db() builds a tiny TDB blob in memory - no EA data, no files,
no game (docs/synthetic-fixture-spike.md). These tests therefore run on any
machine; NHL24_TEST_SAVE plays no part in them.

Every test builds a fresh blob and a fresh DB: DB caches the roster-row maps
in _maps (rostermod.py:42-51) and the line tests mutate the blob, so shared
state would leak between tests.
"""
import slotmap

import lineup
from rostermod import DB
from synthetic_db import DRESSED_TAG, PLAYER_ID0, PLAYERS_PER_TEAM, make_synthetic_db


class StubModel:
    """A clean line round-trip only ever uses m.d (spike doc, proof
    section); if a regression makes m.summary needed, fail loudly."""

    def __init__(self, d):
        self.d = d

    def summary(self, i):
        raise AssertionError('m.summary must not be needed for a clean line round-trip')


def fresh():
    """A fresh blob + fresh DB (see the module docstring for why not shared)."""
    blob = make_synthetic_db()
    return blob, DB(blob)


def eglu_bytes(d):
    """The whole eGlu record region - what the line code is allowed to change."""
    return bytes(d.db[d.E.rec0:d.E.end])


def test_builder_is_deterministic():
    assert bytes(make_synthetic_db()) == bytes(make_synthetic_db())


def test_db_get_put_roundtrip():
    blob, d = fresh()
    assert d.player_get(0, 'wBIz') == PLAYER_ID0
    # wBIz is 24 bits starting mid-byte 0 (spike doc, section d): it straddles
    # byte boundaries, so this also covers the multi-byte put/get path
    d.player_put(0, 'wBIz', 0xFFFFFF)      # max value for its 24-bit width
    assert d.player_get(0, 'wBIz') == 0xFFFFFF
    # neighbours in the same record survive the full-record rewrite (rostermod.py:25)
    assert d.player_get(0, 'dXSB') == 1
    assert d.player_get(0, 'dbBW') == 1
    assert d.player_get(0, 'sVRt') == 1
    assert d.first(0) == 'Test01' and d.last(0) == 'Skater01'
    # the next record is untouched
    assert d.player_get(1, 'wBIz') == PLAYER_ID0 + 1
    assert d.first(1) == 'Test02'
    # dXSB is 8 bits straddling record bytes 3/4: max value, on a scratch player
    s = PLAYERS_PER_TEAM - 1
    d.player_put(s, 'dXSB', 255)
    assert d.player_get(s, 'dXSB') == 255
    assert d.player_get(s, 'sVRt') == PLAYERS_PER_TEAM
    # restore and read back
    d.player_put(0, 'wBIz', PLAYER_ID0)
    assert d.player_get(0, 'wBIz') == PLAYER_ID0


def test_slotmap_tags_resolve_in_synthetic_eGlu():
    blob, d = fresh()
    tags = [t for _, _, _, ts in slotmap.MODES for t in ts]
    tags += list(slotmap.G_TAGS) + list(slotmap.OTHER_TAGS)
    missing = [t for t in tags if t not in d.ef]
    assert not missing, f'slotmap tags missing from the synthetic eGlu: {missing}'


def test_line_roundtrip():
    blob, d = fresh()
    m = StubModel(d)
    for t0 in (0, 1):
        base = t0 * PLAYERS_PER_TEAM
        lines = lineup.read_lines(m, t0)
        assert lines is not None
        # read_lines returns ubPc player indices (lineup.py:96-102); in this
        # fixture player i has row i, so the dealing (spike doc, section b):
        # forwards on rows 0-11, defence on 12-17, goalies on 18-19
        assert lines['F'] == [base + k for k in range(12)]
        assert lines['D'] == [base + 12 + k for k in range(6)]
        assert lines['G'] == [base + 18, base + 19]

        before = eglu_bytes(d)
        assert lineup.set_all(m, t0, lines['F'], lines['D'], lines['G']) is not None
        assert eglu_bytes(d) == before, 'rewriting the same lines must not change eGlu'

        # non-vacuous: swap two forwards, eGlu must change ...
        f2 = list(lines['F'])
        f2[0], f2[1] = f2[1], f2[0]
        assert lineup.set_all(m, t0, f2, lines['D'], lines['G']) is not None
        assert eglu_bytes(d) != before
        # ... and writing the original lines back restores the original bytes
        assert lineup.set_all(m, t0, lines['F'], lines['D'], lines['G']) is not None
        assert eglu_bytes(d) == before

        # dressed rows keep the on flag (one-bit index 66), scratch rows do not
        on = [d.get(d.E, d.ef, base + r, DRESSED_TAG) for r in range(PLAYERS_PER_TEAM)]
        assert on[:20] == [1] * 20 and on[20:] == [0, 0]
