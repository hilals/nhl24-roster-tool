"""Lines editor state: candidate players, the default line guess and the real line slots (issue #3: moved from ops.py)."""
import sync
import lineup
from .common import G_, _label, _mark

SLOT_LABELS = {
    'PP1': ['Top (C)', 'Left (LD)', 'Centre (LW)', 'Right (RW)', 'Bottom (RD)'], 'PP2': ['Top (C)', 'Left (LD)', 'Centre (LW)', 'Right (RW)', 'Bottom (RD)'],
    'PP4A': ['Top (C)', 'Left (LW)', 'Right (RD)', 'Bottom (LD)'], 'PP4B': ['Top (C)', 'Left (LW)', 'Right (RD)', 'Bottom (LD)'],
    'PK1': ['Top (C)', 'Centre (LW)', 'Bottom left (LD)', 'Bottom right (RD)'], 'PK2': ['Top (C)', 'Centre (LW)', 'Bottom left (LD)', 'Bottom right (RD)'],
    'PK3': ['Top (C)', 'Centre (LW)', 'Bottom left (LD)', 'Bottom right (RD)'],
    'PM1': ['Top (C)', 'Bottom left (LD)', 'Bottom right (RD)'], 'PM2': ['Top (C)', 'Bottom left (LD)', 'Bottom right (RD)'], 'PM3': ['Top (C)', 'Bottom left (LD)', 'Bottom right (RD)'],
    'V41': ['Left (LW)', 'Right (C)', 'Bottom left (LD)', 'Bottom right (RD)'], 'V42': ['Left (LW)', 'Right (C)', 'Bottom left (LD)', 'Bottom right (RD)'],
    'V43': ['Left (LW)', 'Right (C)', 'Bottom left (LD)', 'Bottom right (RD)'],
    'V31': ['Left (LW)', 'Right (C)', 'Bottom (RD)'], 'V32': ['Left (LW)', 'Right (C)', 'Bottom (RD)'], 'V33': ['Left (LW)', 'Right (C)', 'Bottom (RD)'],
    'XA': ['Extra attacker 1', 'Extra attacker 2'], 'SO': ['Shooter 1', 'Shooter 2', 'Shooter 3', 'Shooter 4', 'Shooter 5']}

def lines_state(m, tri):
    """Candidate players for the lines editor and a default 12F/6D/2G guess from the dressed rows."""
    t = sync.TRI_TEAM0[tri]; idx = m._roster_index(); players, dsk, dg, issues, nr = m._team_state(t, idx)
    ov = lambda s: s.get('ovr', 0)
    dr = [s for s in players if s['dressed']]
    def top(pos, n, pool):
        c = sorted([s for s in pool if s['pos'] == pos], key=lambda s: -ov(s)); return c[:n]
    F = [s for s in dr if s['group'] == 'F']; Dd = [s for s in dr if s['group'] == 'D']; Gd = sorted([s for s in dr if s['group'] == 'G'], key=lambda s: -ov(s))
    Cs = top('C', 4, F); LWs = top('LW', 4, F); RWs = top('RW', 4, F)
    rest = [s for s in F if s not in Cs + LWs + RWs]
    def fill(lst, n, pos_pref):
        lst = list(lst)
        while len(lst) < n and rest: lst.append(rest.pop(0))
        return lst
    Cs = fill(Cs, 4, 'C'); LWs = fill(LWs, 4, 'LW'); RWs = fill(RWs, 4, 'RW')
    Fo = []
    for k in range(4):
        for L in (LWs, Cs, RWs): Fo.append(L[k]['id'] if k < len(L) else None)
    LDs = sorted([s for s in Dd if s['pos'] == 'LD'], key=lambda s: -ov(s)); RDs = sorted([s for s in Dd if s['pos'] == 'RD'], key=lambda s: -ov(s))
    Do = []
    for k in range(3): Do += [LDs[k]['id'] if k < len(LDs) else None, RDs[k]['id'] if k < len(RDs) else None]
    def uniq(lst, grp, n):
        seen = set(); out = []
        for x in lst:
            out.append(x if x is not None and x not in seen else None)
            if x is not None: seen.add(x)
        extra = [s['id'] for s in sorted((s for s in players if s['group'] == grp), key=lambda s: (not s['dressed'], -ov(s))) if s['id'] not in seen]
        return [x if x is not None else (extra.pop(0) if extra else None) for x in out][:n] + [None] * max(0, n - len(out))
    Fo = uniq(Fo, 'F', 12); Do = uniq(Do, 'D', 6); Go = uniq([s['id'] for s in Gd[:2]] + [None] * (2 - len(Gd[:2])), 'G', 2)
    # The forwards and goalies are read from the roster's real line slots; only the defence pairs are still a guess.
    real = None; allr = None
    try: real = lineup.read_lines(m, tri); allr = lineup.read_all(m, tri)
    except Exception: real = None
    try: problem = '' if real else lineup.explain_unreadable(m, tri)
    except Exception: problem = ''
    if real: Fo, Do, Go = real['F'], real['D'], real['G']
    modes = [{'key': k, 'label': lineup.MODE[k][0], 'slots': SLOT_LABELS[k], 'values': allr[k]} for k in lineup.MODE_ORDER if k not in ('EVF', 'EVD')] if (real and allr) else None
    return {'team': tri, 'players': [{'id': s['id'], 'name': s['first'] + ' ' + s['last'], 'pos': s['pos'], 'ovr': s.get('ovr'), 'group': s['group'], 'dressed': s['dressed'], 'hand': 'R' if m.d.player_get(s['id'], 'GRkp') == 1 else 'L'} for s in players],
            'default': {'F': Fo, 'D': Do, 'G': Go}, 'issues': issues, 'real_lines': bool(real), 'lines_problem': problem, 'modes': modes}

def set_lines(m, tri, F, D, G, special=None):
    if any(x is None for x in list(F) + list(D) + list(G)): raise ValueError('not enough players with an NHL roster row to fill 12 forwards, 6 defencemen and 2 goalies (this team has too few rows)')
    F, D, G = [int(x) for x in F], [int(x) for x in D], [int(x) for x in G]
    if len(F) != 12 or len(D) != 6 or len(G) != 2 or len(set(F + D + G)) != 20: raise ValueError('pick 12 different forwards, 6 defencemen and 2 goalies')
    for ids, grp in ((F, 'F'), (D, 'D'), (G, 'G')):
        for i in ids:
            if G_(m.summary(i)['pos']) != grp: raise ValueError(_label(m, i) + ' is in the wrong group')
    if special:
        special = {k: [None if x in (None, '') else int(x) for x in v] for k, v in special.items() if k in lineup.MODE and k not in ('EVF', 'EVD')}
    lineup.set_lineup(m, tri, F, D, G, log=lambda s: None, special=special)
    bad = lineup.check_team(m, tri)
    if bad: raise ValueError('lines would be inconsistent: ' + '; '.join(bad[:3]))
    _mark(m, F + D + G, 'Lines ' + tri, 'dressed lineup changed')
    return f'{tri} lines set: {len(F)} F, {len(D)} D, {len(G)} G dressed.'
