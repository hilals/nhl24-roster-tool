"""Shared pytest setup: put the tool's modules on sys.path and provide the optional real-save fixture.

Real-save tests only run when NHL24_TEST_SAVE points at a *test* slot folder
(RosterCustom5 / RosterCustom6 - never the Main slot RosterCustom4). When the
variable is unset (as on CI) those tests are skipped. The fixture hands out a
copy under tmp_path so tests can never touch the original save.
"""
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO_ROOT, "tool"))
sys.path.insert(0, os.path.join(REPO_ROOT, "tool", "gui"))

REQUIRED_SLOT_FILES = ("DATA", "INDEX", "NAME")


@pytest.fixture
def real_save(tmp_path):
    """Path to a copy of the save slot given in NHL24_TEST_SAVE (skipped when unset)."""
    raw = os.environ.get("NHL24_TEST_SAVE")
    if not raw:
        pytest.skip("NHL24_TEST_SAVE is not set (point it at a test slot, e.g. <savedata>\\CUSA37933\\RosterCustom5)")
    slot = os.path.realpath(os.path.expanduser(raw.strip().strip('"').strip("'")))
    if "rostercustom4" in slot.lower():
        pytest.fail(
            f"refusing to run save tests on the Main slot: {slot} "
            "(use a test slot such as RosterCustom5 or RosterCustom6)"
        )
    missing = [f for f in REQUIRED_SLOT_FILES if not os.path.isfile(os.path.join(slot, f))]
    if missing:
        pytest.fail(
            f"NHL24_TEST_SAVE must point at a RosterCustomN slot folder; missing: {', '.join(missing)} (got {slot})"
        )
    dest = tmp_path / "slot"
    shutil.copytree(slot, dest)
    return str(dest)
