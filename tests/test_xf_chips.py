"""X-Factor chips: only a real gold ability gets the gold style (found on a goalie with silver abilities only).

codes() drops empty slots, so the chip list used to colour its first chip gold whenever the player had
no gold ability, which marked a silver ability as gold. The chip code is plain JavaScript, so this test
runs the XF object under node (skipped when node is not installed). All data here is synthetic.
"""
import json
import os
import re
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
XFINFO = os.path.join(os.path.dirname(HERE), "tool", "gui", "static", "js", "xfinfo.js")


def _run(players):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found in PATH")
    src = open(XFINFO, encoding="utf8").read()
    m = re.search(r"const XF=\{.*?\n\};", src, re.S)
    assert m, "XF object not found in xfinfo.js"
    prog = (
        "const META={xf_info:{}};"
        "const esc=s=>String(s);"
        + m.group(0)
        + ";const out=%s.map(p=>XF.chips(p));console.log(JSON.stringify(out));" % json.dumps(players)
    )
    res = subprocess.run([node, "-e", prog], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def _tiers(html):
    return re.findall(r'class="xfchip (\w+)"', html)


def test_goalie_without_gold_has_only_silver_chips():
    [html] = _run([{"kind": "G", "xf": {"gold": 0, "silver": [218, 207, 206, 201]}}])
    assert _tiers(html) == ["silver"] * 4


def test_first_chip_is_gold_when_the_player_has_a_gold_ability():
    [html] = _run([{"kind": "S", "xf": {"gold": 6, "silver": [2, 3]}}])
    assert _tiers(html) == ["gold", "silver", "silver"]


def test_search_row_shape_follows_the_same_rule():
    with_gold, without = _run([
        {"kind": "G", "xf_gold": 212, "xf_silver": [219, 218]},
        {"kind": "G", "xf_gold": 0, "xf_silver": [219, 218]},
    ])
    assert _tiers(with_gold) == ["gold", "silver", "silver"]
    assert _tiers(without) == ["silver", "silver"]


def test_player_with_no_abilities_has_no_chips():
    [html] = _run([{"kind": "S", "xf": {"gold": 0, "silver": []}}])
    assert html == ""
