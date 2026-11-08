"""Shared bootstrap + helpers for the ops package (issue #3).

The old single ops.py put tool/ and data/ on sys.path at the top so its code could
import the tool's modules (sync, lineup, ...) no matter where the server started from;
this module keeps that bootstrap so the ops submodules can do the same plain imports.
"""
import os, sys
TOOL = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, TOOL); sys.path.insert(0, os.path.join(TOOL, '..', 'data'))
import eaattr, lineup
G_ = lineup.group

def _label(m, i): return '%s %s' % m.names[i]
def _mark(m, ids, who, what):
    m.edited.update(ids); m.log.append((ids[0], who, what)); m.d._maps = None
    for i in ids: m.sidx_touch(i)   # issue #34: the edited flag of every marked player changed

def _team_of(m, i):
    t = m.d.player_get(i, 'dXSB')
    if not (1 <= t <= 32 or 37 <= t <= 68 or t >= 69): raise ValueError(_label(m, i) + ' is not on a team with a roster row')
    tm = lineup.Team(m, t - 1)
    if tm.row_of(i, t - 1) is None: raise ValueError(_label(m, i) + ' has no roster row on his team')
    return tm, t


def _nk(s): return eaattr._nk(s)

def _has_row(m, i):
    t = m.d.player_get(i, 'dXSB')
    return t >= 1 and lineup.Team(m, t - 1).row_of(i, t - 1) is not None

def _same_kind(a, b):
    w = ('LW', 'RW'); return a == b or (a in w and b in w)
