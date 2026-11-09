"""Update-check tests (issue #32, plan item 32): version parsing/comparison are
pure functions; the /api/update-check route is covered against a throwaway
server with update_check.check monkeypatched, so nothing touches the network
(AGENTS.md rule 7).
"""
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
sys.path.insert(0, os.path.join(_REPO, "tool"))
sys.path.insert(0, os.path.join(_REPO, "tool", "gui"))
sys.path.insert(0, _HERE)

import update_check
from test_move_to import req, srv  # noqa: E402

import version  # noqa: E402


# ------------------------------------------------------ the pure version logic

def test_parse_v_handles_plain_prefix_and_padding():
    assert update_check.parse_v('2026.11') == (2026, 11, 0)
    assert update_check.parse_v('v2026.12') == (2026, 12, 0)
    assert update_check.parse_v('v2026.12.1') == (2026, 12, 1)


def test_parse_v_ignores_prerelease_suffix():
    assert update_check.parse_v('v2026.12-rc1') == (2026, 12, 0)


def test_parse_v_rejects_junk():
    for junk in ('', 'v', '2026.x', 'not-a-version'):
        with pytest.raises(ValueError):
            update_check.parse_v(junk)
    # a year-only tag is still a version
    assert update_check.parse_v('v2026') == (2026, 0, 0)


@pytest.mark.parametrize('current,latest,expected', [
    ('2026.11', 'v2026.12', True),          # a newer release
    ('2026.11', 'v2026.11', False),         # same
    ('2026.11', 'v2026.10', False),         # older tag (shouldn't happen, but no crash)
    ('2026.11', 'v2026.12.1', True),
])
def test_needs_update(current, latest, expected):
    assert update_check.needs_update(current, latest) is expected


# ------------------------------------------------------- the /api/update-check route

def test_update_check_route_reports_a_newer_release(srv, monkeypatch):
    monkeypatch.setattr(update_check, 'check', lambda **kw: {
        'latest': 'v2099.01', 'name': 'v2099.01',
        'url': 'https://github.com/hilals/nhl24-roster-tool/releases/tag/v2099.01',
        'assets': [{'name': 'nhl24-roster-editor-v2099.01.zip',
                    'url': 'https://github.com/.../nhl24-roster-editor-v2099.01.zip',
                    'size': 123456}],
        'update': True})
    code, r = req(srv, '/api/update-check')
    assert code == 200 and r['ok'] is True
    assert r['current'] == version.__version__
    assert r['latest'] == 'v2099.01' and r['update'] is True
    assert r['assets'][0]['name'].endswith('.zip')


def test_update_check_route_says_up_to_date(srv, monkeypatch):
    monkeypatch.setattr(update_check, 'check', lambda **kw: {
        'latest': version.__version__, 'name': version.__version__,
        'url': update_check.RELEASES_PAGE, 'assets': [], 'update': False})
    code, r = req(srv, '/api/update-check')
    assert code == 200 and r['ok'] is True and r['update'] is False
    assert r['current'] == r['latest']


def test_update_check_route_offline_is_a_note_not_an_error(srv, monkeypatch):
    def boom(**kw):
        raise OSError('urlopen error: timed out')
    monkeypatch.setattr(update_check, 'check', boom)
    code, r = req(srv, '/api/update-check')
    assert code == 200 and r['ok'] is False
    assert 'releases page' in r['error'] and update_check.RELEASES_PAGE in r['error']
