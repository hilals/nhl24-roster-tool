"""Trade and replace: two players swap roster rows between teams (issue #3: moved from ops.py)."""
import sync, lineup
from .common import G_, _label, _mark, _team_of, _has_row, _same_kind
from .lines import lines_state

def trade(m, a, b):
    """a and b trade places (team, parent club, roster row incl. line spot). Same position group only."""
    if a == b: raise ValueError('pick two different players')
    ga, gb = G_(m.summary(a)['pos']), G_(m.summary(b)['pos'])
    if ga != gb: raise ValueError('trade a forward for a forward, a defenceman for a defenceman, a goalie for a goalie (they swap roster rows)')
    tma, ta = _team_of(m, a); tmb, tb = _team_of(m, b)
    if ta == tb: raise ValueError('both players are on the same team')
    lineup.swap_rows(tma, a, b)
    na, nb = m.summary(a), m.summary(b)
    _mark(m, [a, b], 'Trade', f'{_label(m, a)} <-> {_label(m, b)}')
    m.sidx_structural()   # issue #34: both players changed team/league/club
    return f'{_label(m, a)} is now with {na["team"] or na.get("club")}, {_label(m, b)} with {nb["team"] or nb.get("club")}. Each took the other\'s line spot.'

def replace(m, out, inn):
    """`inn` (free agent / any player without a row on that team) takes `out`'s roster row; `out` goes to inn's old team or becomes a free agent."""
    if out == inn: raise ValueError('pick two different players')
    if G_(m.summary(out)['pos']) != G_(m.summary(inn)['pos']): raise ValueError('same position group only (forward / defence / goalie)')
    tm, t = _team_of(m, out); d = m.d
    ti = d.player_get(inn, 'dXSB')
    if ti == t: raise ValueError('he is already on that team')
    par = d.player_get(out, 'dbBW') if t > 32 else None
    if ti >= 1 and lineup.Team(m, ti - 1).row_of(inn, ti - 1) is not None:
        lineup.swap_rows(tm, out, inn); how = f'{_label(m, out)} went to his old team'
    else:
        lineup.remap_in(tm, inn, out, parent=par); how = f'{_label(m, out)} is now a free agent'
    _mark(m, [inn, out], 'Replace', f'{_label(m, inn)} in, {_label(m, out)} out')
    m.sidx_structural()   # issue #34: inn takes out's team, out moves or is released
    return f'{_label(m, inn)} took the roster row; {how}.'


def _bump_in(m, x, tri, g, real):
    """`tri` has no spare player of that position: the weakest dressed player of the group goes down to the team's AHL affiliate (parent = the NHL club),
    a spare AHL player of that affiliate goes to x's old team and x takes the bumped player's roster row and line spot.
    If x came from an NHL team, that team's best real player of the group who is parked in the AHL moves up into the row x left.
    Any failure restores the roster exactly as it was."""
    from ahl_apply import Ahl
    from .sync_ops import _ahl
    d = m.d; A = _ahl(m); T1 = sync.TRI_TEAM0[tri] + 1; C = d.player_get(x, 'dXSB'); xs = m.summary(x); kind = {'F': 'forward', 'D': 'defenceman', 'G': 'goalie'}[g]
    pl = [p for p in lines_state(m, tri)['players'] if p['group'] == g and p['id'] != x]
    if not pl: raise ValueError('%s has no %s on its NHL roster to make room' % (tri, kind))
    pool = [p for p in pl if p['dressed']] or pl
    y = min(pool, key=lambda p: (p.get('ovr') or 0) + (0 if _same_kind(p['pos'], xs['pos']) else 5))['id']
    t0 = next((t for t, p in A.parent.items() if p == T1), None)
    if t0 is None: raise ValueError('%s has no farm team in the game' % tri)
    occ = A.occupants(t0); protected = set(A.nhl) | set(Ahl.realset) | set(real)
    zs = [v for v in occ if v not in protected and G_(m.summary(v)['pos']) == g]
    if not zs: raise ValueError("%s's farm team (%s) has no spare %s to take %s's place - release or move one of its %ss first" % (tri, A.sy.tname.get(t0), kind, _label(m, y), kind))
    z = min(zs, key=lambda v: (d.player_get(v, 'dbBW') != 0, m.summary(v).get('ovr', 0)))
    snap = bytes(d.db); edited = set(m.edited); nlog = len(m.log); up = None
    try:
        if _has_row(m, x):
            trade(m, x, y); trade(m, y, z)
            if 1 <= C <= 32:
                ctri = sync.TEAM_NAME.get(C - 1)
                ws = [p for p in range(d.P.n) if m.names[p][1] and d.player_get(p, 'dXSB') > 32 and d.player_get(p, 'dbBW') == C and real.get(p) == ctri
                      and G_(m.summary(p)['pos']) == g and _has_row(m, p)]
                if ws:
                    up = max(ws, key=lambda p: m.summary(p).get('ovr', 0)); trade(m, z, up)
        else:
            replace(m, y, x); replace(m, z, y)
    except Exception:
        d.db[:] = snap; m.edited.clear(); m.edited.update(edited); del m.log[nlog:]; d._maps = None; d.__dict__.pop('_next_oaz', None); raise
    ahl = A.sy.tname.get(t0)
    return '%s sent down to the farm team (%s) to make room%s' % (_label(m, y), ahl, ('; %s moved up on %s' % (_label(m, up), sync.TEAM_NAME.get(C - 1))) if up is not None else '')
