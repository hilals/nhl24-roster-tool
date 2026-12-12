"""Save-dependent tests (plan item 01).

These only run when NHL24_TEST_SAVE points at a TEST slot (RosterCustom5 /
RosterCustom6 - the real_save fixture refuses the Main slot RosterCustom4).
The fixture copies the slot into tmp_path, and everything here works on that
copy IN MEMORY ONLY: Roster.__init__ reads the files and rostermod.DB edits
the in-memory bytearray, but no Roster.save() is ever called, so nothing is
written back to disk - not even to the tmp copy. When the variable is unset
(as on CI) the tests are skipped.
"""
import nhlsave
import slotmap

import model
from rostermod import DB


def test_db_get_put_roundtrip_in_memory(real_save):
    """DB.put flips a bit field, DB.get reads it back, the original value is restored.

    Uses the same class the GUI model edits through (tool/gui/model.py does
    `from rostermod import DB`), and the same wBIz field lookup the whole
    tool relies on (player_get(i, 'wBIz')).
    """
    assert model.DB is DB
    r = nhlsave.Roster(real_save)
    d = DB(r.db)
    i, tag = 0, "wBIz"
    width = d.pf[tag][3]
    assert width >= 1
    v = d.get(d.P, d.pf, i, tag)
    v2 = (v + 1) % (1 << width)
    assert v2 != v
    d.put(d.P, d.pf, i, tag, v2)
    assert d.get(d.P, d.pf, i, tag) == v2
    d.put(d.P, d.pf, i, tag, v)
    assert d.get(d.P, d.pf, i, tag) == v


def test_slotmap_tags_resolve_in_real_save(real_save):
    """Every slotmap tag must exist in the real save's eGlu field map.

    Line edits read these columns with d.get(E, d.ef, row, tag), which does
    a plain fmap[tag] dict lookup; a tag missing here would raise on first
    click in the GUI.
    """
    d = DB(nhlsave.Roster(real_save).db)
    tags = [t for _, _, _, ts in slotmap.MODES for t in ts] + list(slotmap.G_TAGS) + list(slotmap.OTHER_TAGS)
    missing = [t for t in tags if t not in d.ef]
    assert not missing, f"slotmap tags missing from eGlu in this save: {missing}"


def test_the_unsaved_changes_log_is_emptied_by_a_save(real_save, monkeypatch):
    """The footer's "Unsaved changes" list (Model.log) used to survive a save: edited and the
    undo snapshots were reset but the list kept drawing what was already written. Works on the
    tmp copy only, with the backups folder redirected into tmp too."""
    import os
    import shutil
    # the file format keeps slot names the same length, so the copy gets a real slot name
    slot = "RosterCustom5"
    saves = os.path.join(os.path.dirname(real_save), "saves")
    shutil.copytree(real_save, os.path.join(saves, slot))
    monkeypatch.setattr(model, "SAVES", saves)
    monkeypatch.setattr(model, "BACKUPS", os.path.join(os.path.dirname(real_save), "backups"))
    monkeypatch.setattr(model, "WRITABLE", [slot])
    m = model.Model(slot)

    def edit_someone(start):
        for i in range(start, m.d.P.n):
            if m.names[i][1] and m.rows(i)[0]:
                ovr = m.summary(i)["ovr"]
                assert m.edit(i, {"ovr": ovr + 1 if ovr < 99 else ovr - 1}), "the edit changed nothing"
                return i

    first = edit_someone(0)
    assert m.log and m.edited == {first}
    m.save(slot)
    assert m.log == [] and m.edited == set()           # nothing is unsaved any more
    second = edit_someone(first + 1)
    assert [e[0] for e in m.log] == [second]           # only the edit made after the save is listed
