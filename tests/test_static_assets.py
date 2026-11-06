"""Tests for the /static/ route and the moved page assets (issue #4 / plan item 04).

No game data needed. The traversal tests exercise the pure path helper, so
they pass even before the static files exist; the asset-consistency tests
(below) cover index.html once its CSS/JS have been moved out of it.
"""
import os

import pytest

import server

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
INDEX = os.path.join(REPO_ROOT, "tool", "gui", "index.html")
STATIC = os.path.join(REPO_ROOT, "tool", "gui", "static")

# Path portions of a /static/<path> request that must never resolve to a file
# outside tool/gui/static (or to anything at all).
TRAVERSAL = [
    "..",
    "../server.py",
    "app.css/../../server.py",
    "js/../../../../server.py",
    "js/..",
    "%2e%2e/server.py",         # encoded ..
    "%2e%2e%2fserver.py",      # encoded ../
    "js%2f..%2fserver.py",     # encoded /../
    "..%5c..%5cserver.py",     # encoded Windows backslashes
    "..\\..\\server.py",       # plain Windows backslashes
    "static\\..\\server.py",
    "/etc/passwd",
    "//server.py",
    "C:/Windows/system32/cmd.exe",  # drive-letter absolute
    "D:/x",
    "app\x00.css",              # NUL byte
    "%00",
    "js/api.js\x00",
]


@pytest.mark.parametrize("rel", TRAVERSAL)
def test_static_traversal_rejected(rel):
    assert server.static_path(rel) is None


def test_static_rejects_empty_and_missing():
    assert server.static_path("") is None
    assert server.static_path("missing-file.css") is None  # safe, but not on disk
