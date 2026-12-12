"""Team names come from kOtt.buDa, never from the record position (issue 98).

The save stores each team's number in the buDa field (team number = buDa + 1), and the record order disagrees
with it from team 97 up: position named team 320 "Russia" while buDa says Canada, the national team whose roster
rows hold Crosby, McDavid and Marchand. The synthetic tests need no save. The real-save tests (skipped without
NHL24_TEST_SAVE) read a test slot and pin the names and the league bands against it; they assert counts and
names, nothing is written.
"""
import struct

import model
import rostermod
from rostermod import team_names


class FakeK:
    rs = 16
    rec0 = 0
    fields = [('buDa', 0, 0, 10)]

    def __init__(self, n):
        self.n = n


class FakeDB:
    get = rostermod.DB.get

    def __init__(self, records):
        """records: [(buDa, name bytes)] in record order."""
        self.K = FakeK(len(records))
        self.db = bytearray()
        for bu, nm in records:
            rec = struct.pack('<I', bu) + nm
            self.db += rec.ljust(FakeK.rs, b'\0')
        self.tabs = {'kOtt': self.K}


RECORDS = [(0, b'Anaheim'), (1, b'Winnipeg'),        # NHL: buDa = index
           (0, b'Barrie'), (0, b'Erie'),             # buDa 0 shells (no number): skipped
           (5, b'Boston'),                           # record 4 carries team number 6
           (9, b'\xc3\xa9'),                         # nothing printable: absent
           (7, b'Ab'),                               # too short: absent
           (319, b'Canada'), (332, b'Russia'),       # the order disagrees with the number
           (8, b'Qu\xc3\xa9bec')]                    # an accented name is read whole, as UTF-8


def test_names_are_keyed_by_the_buda_number_plus_one():
    names = team_names(FakeDB(RECORDS))
    assert names[1] == 'Anaheim' and names[2] == 'Winnipeg'      # buDa 0 = Anaheim stays record 0 only
    assert names[6] == 'Boston'                                   # record 4, not record 5
    assert names[320] == 'Canada' and names[333] == 'Russia'
    assert names[9] == 'Québec'                              # accented names are read as UTF-8, not fragments
    assert 'Barrie' not in names.values() and 'Erie' not in names.values()   # buDa 0 shells are skipped
    assert 10 not in names and 8 not in names                     # nothing printable / too short


def test_accented_names_decode_in_full():
    names = team_names(FakeDB([(128, b'Qu\xc3\xa9bec'), (179, b'F\xc3\xa4rjestads'), (212, b'M\xc3\xbcnchen')]))
    assert names == {129: 'Québec', 180: 'Färjestads', 213: 'München'}


def test_a_short_junk_run_before_the_name_is_skipped():
    # every real record starts with a 2-byte value (for example b'0u') that is not the name
    names = team_names(FakeDB([(4, b'0u\x00\x00Boston')]))
    assert names == {5: 'Boston'}


def test_the_first_record_wins_a_repeated_number():
    names = team_names(FakeDB([(4, b'First'), (4, b'Second')]))
    assert names == {5: 'First'}


def test_club_name_uses_the_map_and_shows_team_n_for_a_missing_number():
    m = model.Model.__new__(model.Model)
    m.d = FakeDB(RECORDS)
    assert m.club_name(320) == 'Canada' and m.club_name(6) == 'Boston'
    assert m.club_name(307) == 'Team 307'          # no record carries buDa 306
    assert m.club_name(0) == ''                     # free agent


# ---- real save (skipped without NHL24_TEST_SAVE)

def _model(real_save):
    import os
    model.SAVES = os.path.dirname(real_save)
    return model.Model(os.path.basename(real_save))


def test_real_save_names_follow_the_team_numbers(real_save):
    m = _model(real_save)
    assert [m.club_name(n) for n in (1, 2, 32)] == ['Anaheim', 'Winnipeg', 'Seattle']
    assert m.club_name(37) and not m.club_name(37).startswith('Team ')           # AHL, unchanged
    assert [m.club_name(n) for n in (99, 119, 137, 177, 221, 279, 280)] == \
        ['Barrie', 'Acadie-Bathurst', 'Brandon', 'MODO', 'Brno', 'Anaheim', 'Arizona']
    assert m.club_name(320) == 'Canada' and m.club_name(338) == 'USA'
    assert m.club_name(97) == 'Team 97' and m.club_name(316) == 'Team 316'      # shells have no record


def test_real_save_every_club_league_band_holds_clubs_with_players(real_save):
    import leagueteams
    from leagues import LEAGUES
    m = _model(real_save)
    for key in ('ohl', 'qmjhl', 'whl', 'swedish_2nd', 'shl', 'liiga', 'czech', 'swiss_nl', 'del'):
        teams = leagueteams.league_teams(m, key)
        assert teams and all(t['players'] > 0 and t['roster_rows'] > 0 for t in teams), key
        assert len(teams) == sum(hi - lo + 1 for lo, hi in LEAGUES[key].team_numbers)
    mixed = leagueteams.league_teams(m, 'mixed_europe')
    assert sum(1 for t in mixed if t['players']) == 18                              # 263 is a shell inside the band
    # just outside the bands are shells: no player has them as his team and no roster row belongs to them
    d = m.d
    shells = (97, 98, 161, 162, 206, 249, 316, 317, 380, 381)
    assert not [i for i in range(d.P.n) if d.player_get(i, 'dXSB') in shells]
    assert not [r for r in range(d.E.n) if d.get(d.E, d.ef, r, 'toWX') > 0 and d.get(d.E, d.ef, r, 'dXSB') + 1 in shells]


def test_real_save_canada_is_320_and_holds_the_stars(real_save):
    import leagueteams
    m = _model(real_save)
    page = leagueteams.roster_for(m, 320)
    names = {(m.names[s['id']][1]) for s in page['players']}
    assert {'Crosby', 'McDavid', 'MacKinnon', 'Marchand'} <= names
    assert page['from_rows'] and page['line_editable']
    usa = {m.names[s['id']][1] for s in leagueteams.roster_for(m, 338)['players']}
    assert 'Matthews' in usa


def test_real_save_accented_clubs_are_whole_names(real_save):
    m = _model(real_save)
    assert [m.club_name(n) for n in (129, 166, 180, 190, 213, 216, 267)] ==         ['Québec', 'Djurgården', 'Frölunda', 'Växjö', 'Kölner', 'München', 'HC Košice']
    assert not any('�' in m.club_name(n) for n in range(1, 400))
