"""prospects_apply places prospects with pools that come from the leagues.py registry, not fixed team numbers (issue 98).

The old fixed ranges and numbers followed the kOtt record order and named the wrong clubs from team 97 up (OHL
97-116 started on an empty shell, 'quebec': 127 is Halifax, 'frolunda': 176 is Nybro, US_CHL 138/144/.. are Calgary,
Medicine Hat, ...). These tests pin that every pool lands inside its league band, that the club lists are resolved by
name through the buDa-based map (Sync.tname), and that junk() follows the registry. No save is opened: the Placer
runs on a fake Sync whose names are what the save really stores (accented clubs are whole UTF-8 names:
'Québec', 'Frölunda', 'Växjö', ...).
"""
import types

import leagues
import prospects_apply as pa

# team number -> the name kOtt stores, measured on a read-only copy of a test slot (issue 98)
NAMES = {118: 'Windsor', 129: 'Québec', 127: 'Halifax', 136: 'Victoriaville', 157: 'Victoria', 158: 'Wenatchee',
         140: 'Everett', 146: 'Portland', 152: 'Seattle', 153: 'Spokane', 155: 'Tri-City',
         100: 'Erie', 101: 'Flint', 114: 'Saginaw', 138: 'Calgary', 150: 'Regina',
         165: 'Bjorkloven', 169: 'Brynäs', 166: 'Djurgården', 171: 'Södertälje', 175: 'Vasterviks',
         176: 'Nybro', 179: 'Färjestads', 180: 'Frölunda', 182: 'Linköpings', 183: 'Luleå',
         189: 'Timrå', 190: 'Växjö', 191: 'Ässät', 208: 'Düsseldorf', 213: 'Kölner',
         216: 'München', 211: 'Ingolstadt'}
US_CHL_NUMS = {100, 101, 114, 140, 146, 152, 153, 155, 158}


def _placer(names=NAMES, valid=None):
    """Placer on a fake Sync: tname is keyed by team0 (team number - 1), the way Sync builds it from team_names()."""
    tname = {n - 1: nm for n, nm in names.items()}
    return pa.Placer(types.SimpleNamespace(tname=tname), set(range(69, 269)) if valid is None else valid)


def _band(key):
    return leagues.LEAGUES[key].team_numbers[0]


def test_chl_pools_match_the_registry_bands():
    assert pa.CHL == {'OHL': (99, 118), 'QMJHL': (119, 136), 'WHL': (137, 158)}
    for key in ('ohl', 'qmjhl', 'whl'):
        assert pa.CHL[key.upper()] == _band(key)


def test_junior_euro_range_spans_ohl_to_mixed_europe():
    assert pa.JUNIOR_EURO == (_band('ohl')[0], _band('mixed_europe')[1]) == (99, 268)
    # club-name search for a non-CHL league starts at the top-prospects band, never in the CHL
    assert pa.CLUB_SEARCH == (_band('top_prospects')[0], 268)


def test_league_pool_bands_match_the_registry():
    expected = {'SWEDEN': 'shl', 'FINLAND': 'liiga', 'CZECHIA': 'czech', 'SWISS': 'swiss_nl', 'GERMANY': 'del'}
    assert set(pa.LEAGUE_POOL) == set(expected)
    for country, key in expected.items():
        lo, hi = _band(key)
        assert pa.LEAGUE_POOL[country] == list(range(lo, hi + 1)), country
    assert pa.LEAGUE_POOL['SWEDEN'][0] == 177 and pa.LEAGUE_POOL['GERMANY'][0] == 207


def test_standin_pools_land_on_the_right_leagues():
    p = _placer(valid=set(range(69, 269)) | {0})
    for lg, key in (('ECHL', 'echl'), ('OHL', 'ohl'), ('HIGH-ON', 'ohl'), ('QMJHL', 'qmjhl'), ('WHL', 'whl'),
                    ('SWEDEN', 'shl'), ('FINLAND', 'liiga'), ('CZECHIA', 'czech'), ('SWISS', 'swiss_nl'),
                    ('GERMANY', 'del'), ('SLOVAKIA', 'qmjhl'), ('RUSSIA', 'qmjhl'), ('DENMARK', 'qmjhl')):
        lo, hi = _band(key)
        t = p.standin(lg)
        assert lo <= t <= hi, f'standin({lg!r}) -> {t}, outside {key} {lo}-{hi}'


def test_standin_spreads_over_the_whole_pool():
    p = _placer()
    seen = []
    for _ in range(14):
        t = p.standin('SWEDEN'); p.load[t] += 1; seen.append(t)
    assert sorted(seen) == list(range(177, 191))


def test_us_chl_clubs_are_chosen_by_name():
    p = _placer()
    assert set(p._us_chl()) == US_CHL_NUMS
    for _ in range(20):                      # balance() cycles through the pool
        t = p.standin('USHL'); p.load[t] += 1
        assert t in US_CHL_NUMS
    # of the old fixed numbers only 153 (Spokane) is a US club
    assert {138, 144, 150, 151, 153, 156, 98, 99, 112} & set(p._us_chl()) == {153}


def test_us_chl_stays_inside_the_ohl_and_whl_bands():
    names = dict(NAMES); names[200] = 'Seattle'      # a same-named club outside the CHL must not be picked
    assert 200 not in _placer(names)._us_chl()


def test_by_club_finds_chl_clubs_inside_their_league_band():
    p = _placer()
    assert p.by_club('Everett', 'WHL') == 140
    assert p.by_club('TRI-CITY', 'WHL') == 155
    assert p.by_club('Saginaw', 'OHL') == 114
    assert p.by_club('Windsor', 'OHL') == 118        # the old OHL range stopped at 116
    assert p.by_club('Victoria', 'WHL') == 157
    assert p.by_club('Victoriaville', 'QMJHL') == 136


def test_non_chl_league_never_matches_a_chl_club():
    # a USHL 'Tri-City' is not the WHL Tri-City Americans: it goes to the stand-in
    assert _placer().by_club('Tri-City', 'USHL') is None


def test_alias_clubs_resolve_by_their_kott_name():
    p = _placer()
    for club, league, number in (('Quebec', 'QMJHL', 129), ('Frolunda Jr.', 'SWEDEN-JR.', 180),
                                 ('Farjestad', 'SHL', 179), ('Vaxjo', 'SWEDEN', 190), ('Assat Jr.', 'FINLAND-JR.', 191),
                                 ('Munchen', 'GERMANY', 216), ('Dusseldorf', 'GERMANY', 208), ('Koln', 'GERMANY', 213),
                                 ('Sodertalje', 'SWEDEN-JR.', 171), ('Brynas Jr.', 'SWEDEN-JR.', 169),
                                 ('Linkoping', 'SWEDEN', 182), ('Lulea', 'SWEDEN', 183), ('Timra', 'SWEDEN', 189),
                                 ('Djurgarden Jr.', 'SWEDEN-JR.', 166)):
        assert p.by_club(club, league) == number, club


def test_alias_numbers_are_not_the_old_fixed_ones():
    p = _placer()
    assert p.by_club('Quebec', 'QMJHL') != 127            # 127 is Halifax
    assert p.by_club('Frolunda', 'SHL') != 176            # 176 is Nybro
    assert p.by_club('Brynas', 'SHL') != 165              # 165 is Bjorkloven


def test_alias_club_missing_from_the_save_falls_through():
    names = {t: n for t, n in NAMES.items() if n != 'Frölunda'}
    p = _placer(names)
    assert p.by_club('Frolunda', 'SHL') is None


def test_alias_clubs_are_in_the_normalised_form():
    # every alias is what norm() leaves of a club name, so it can match the Placer's normalised name table
    for club in pa.ALIAS:
        assert club and pa.norm(club) == club


def test_junk_follows_the_registry():
    assert pa.junk(0)                                      # free agent
    assert pa.junk(33) and pa.junk(97) and pa.junk(161)    # division template / shells
    assert pa.junk(160) and pa.junk(159)                   # Top Prospects hold other clubs' players
    assert pa.junk(320) and pa.junk(290)                   # national / classic rows
    assert pa.junk(398) and pa.junk(650)                   # CHEL / circuits are not playable
    assert not pa.junk(69) and not pa.junk(96)             # ECHL
    assert not pa.junk(157) and not pa.junk(158)           # real WHL clubs, not top-prospect junk
    assert not pa.junk(257) and not pa.junk(268)           # Mixed European clubs, not t >= 257 junk
    assert not pa.junk(99) and not pa.junk(190)
