"""Player names are written as UTF-8, the way the game stores them.

EA's own accented names are UTF-8 in the save ("Noren" with an e-acute is b'Nor\xc3\xa9n'). set_pstr used to
encode latin1, so a created "Lafreniere" with an accent was stored as b'Lafreni\xe8re', which is not valid UTF-8
and would show wrong in the game. All data here is synthetic.
"""
import sync
from rostermod import DB
from synthetic_db import make_synthetic_db

FIRST, LAST, N = 51, 76, 25


def _db():
    return DB(make_synthetic_db())


def _raw(d, i, byte, n):
    off = d.P.rec0 + i * d.P.rs
    return bytes(d.db[off + byte:off + byte + n])


def test_accented_names_are_written_as_utf8_and_read_back():
    d = _db()
    name = 'Lafreni\u00e8re'
    d.set_pstr(0, FIRST, N, 'Tommy'); d.set_pstr(0, LAST, N, name)
    assert _raw(d, 0, LAST, N).split(b'\0')[0] == name.encode('utf-8')
    assert sync.fixm(d.last(0)) == name                    # how the editor reads names
    assert sync.fixm(d.first(0)) == 'Tommy'


def test_a_long_name_is_cut_on_a_whole_letter():
    d = _db()
    name = 'a' * (N - 2) + '\u00e9'                         # the e-acute would need bytes N-2 and N-1
    d.set_pstr(0, LAST, N, name)
    raw = _raw(d, 0, LAST, N)
    assert raw[N - 1] == 0                                  # still terminated
    assert raw.split(b'\0')[0] == b'a' * (N - 2)            # the letter is dropped, not split
    assert sync.fixm(d.last(0)) == 'a' * (N - 2)


def test_plain_names_are_unchanged():
    d = _db()
    d.set_pstr(0, LAST, N, 'Nesbitt')
    assert _raw(d, 0, LAST, N).split(b'\0')[0] == b'Nesbitt'
