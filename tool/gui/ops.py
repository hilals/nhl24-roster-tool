"""Structural + bulk operations for the roster GUI (Stage 2.2 trade / 2.3 replace + create / 2.4 lines / 3.2 CSV / real-roster check).
All of them work on the open Model in memory (like edits); nothing is written until Save. Discard reloads the slot from disk."""
import os, sys, io, csv, json, time, collections
TOOL = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, TOOL); sys.path.insert(0, os.path.join(TOOL, '..', 'data'))
import sync, lineup, eaattr, model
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

_ctx = {}
def _ahl(m):
    k = id(m)
    if k not in _ctx:
        import ahl_apply
        A = ahl_apply.Ahl(m); ahl_apply.Ahl.realset = {i for pl in A.plan().values() for i, _ in pl if i is not None}
        _ctx.clear(); _ctx[k] = A
    return _ctx[k]

def create(m, spec):
    """New player takes over the roster row of `replace_id` (who becomes a free agent).
    spec: first,last,pos(C/LW/RW/LD/RD/G),dob(YYYY-MM-DD),number,ovr,role,pot, optional draft_year/draft_pick/draft_round/draft_team(tri), replace_id"""
    import newplayers, goalie_create
    from ahl_apply import DEFQ
    first, last = spec['first'].strip(), spec['last'].strip(); pos = spec['pos']; dob = spec['dob']
    if not first or not last: raise ValueError('first and last name are required')
    if any(m.names[i] == (first, last) for i in range(m.d.P.n)): raise ValueError('a player with that exact name already exists')
    if spec.get('replace_id') in (None, '', 'null'): return create_free_agent(m, spec)
    out = int(spec['replace_id']); tm, t = _team_of(m, out); d = m.d
    g = 'G' if pos == 'G' else ('D' if pos in ('LD', 'RD') else 'F')
    if G_(m.summary(out)['pos']) != g: raise ValueError('the player being replaced must be the same position group (forward / defence / goalie)')
    ovr = int(spec['ovr']); role = int(spec['role']); pot = spec['pot']
    A = _ahl(m); A.tm.t = tm.t; vr = tm.row_of(out, tm.t)
    used = {d.player_get(p, 'sVRt') for p in range(d.P.n) if d.player_get(p, 'dXSB') == t and m.names[p][1]}
    num = int(spec.get('number') or 0)
    if not num or num in used: num = next(x for x in list(range(40, 99)) + list(range(10, 40)) if x not in used)
    par = d.player_get(out, 'dbBW') if t > 32 else t
    dy = int(spec.get('draft_year') or 0)
    drt = (dy, int(spec.get('draft_pick') or 0), int(spec.get('draft_round') or 0), sync.TRI_TEAM0[spec['draft_team']] + 1) if dy and spec.get('draft_team') else None
    if not hasattr(d, '_next_oaz'): d._next_oaz = max(d.player_get(p, 'oazN') for p in range(d.P.n)) + 1
    if g == 'G':
        gmk = goalie_create.GoalieMaker(m, exclude=A.nhl)
        newp, num = gmk.create(tm, A.zrow, A.free_ids, out, vr, t, first, last, dob, par, ovr, role, pot, used, drt)
    else:
        tmpl = A.pick_template(pos, ovr); d._next_w = next(A.free_ids)
        newp = newplayers.add_skater(d, m.sk, tmpl, (0, first[:24], last[:24], num, 'D' if g == 'D' else 'F', dob), 0, num, log=lambda s: None)
        d.player_put(newp, 'dXSB', t); y = int(dob[:4]); d.player_put(newp, 'qFnd', y - 1900); d.player_put(newp, 'oENT', y - 1881)
        if drt: d.player_put(newp, 'YKzW', drt[0] - 1900); d.player_put(newp, 'tTfW', drt[1]); d.player_put(newp, 'ccjU', drt[2]); d.player_put(newp, 'vgWu', drt[3])
        else: d.player_put(newp, 'YKzW', 255); d.player_put(newp, 'tTfW', 0); d.player_put(newp, 'ccjU', 0); d.player_put(newp, 'vgWu', 0)
        d.player_put(newp, 'dbBW', par)
        w = d.player_get(newp, 'wBIz'); k = tm.g(vr, 'XSWT'); d.put(d.L, d.lf, A.zrow[k], 'ykFq', w)
        d.player_put(out, 'dXSB', 0); d.player_put(out, 'dbBW', 0); tm.p(vr, 'sVRt', num)
        m.names[newp] = (first, last); d._maps = None
        det = m.detail(newp); dl = ovr - m.summary(newp)['ovr']
        m.edit(newp, {'ovr': ovr, 'attrs': {kk: max(1, min(99, vv + dl)) for kk, vv in det['attrs'].items()}, 'role': role, 'pot': pot})
    m.names[newp] = (first, last)
    _mark(m, [newp, out], 'Create', f'{first} {last} created, {_label(m, out)} released')
    m.sidx_structural()   # issue #34: a new player record exists and out changed team
    return newp, f'{first} {last} created (#{num}); {_label(m, out)} is now a free agent.'

def create_free_agent(m, spec):
    """New player without a team (free agent, no roster row). Put him on a team later with Replace / Trade.
    spec: same as create() but without replace_id."""
    import newplayers, goalie_create
    first, last = spec['first'].strip(), spec['last'].strip(); pos = spec['pos']; dob = spec['dob']; d = m.d
    if len(dob) != 10: raise ValueError('birth date is required')
    g = 'G' if pos == 'G' else ('D' if pos in ('LD', 'RD') else 'F')
    ovr = int(spec['ovr']); role = int(spec['role']); pot = spec['pot']; A = _ahl(m)
    num = int(spec.get('number') or 0) or 88
    dy = int(spec.get('draft_year') or 0)
    drt = (dy, int(spec.get('draft_pick') or 0), int(spec.get('draft_round') or 0), sync.TRI_TEAM0[spec['draft_team']] + 1) if dy and spec.get('draft_team') else None
    if not hasattr(d, '_next_oaz'): d._next_oaz = max(d.player_get(p, 'oazN') for p in range(d.P.n)) + 1
    if g == 'G':
        gmk = goalie_create.GoalieMaker(m, exclude=A.nhl); tmpl = gmk.template(ovr); d._next_w = next(A.free_ids)
        newp = newplayers.add_goalie(d, m, tmpl, (0, first[:24], last[:24], num, 'G', dob), num)
    else:
        tmpl = A.pick_template(pos, ovr); d._next_w = next(A.free_ids)
        newp = newplayers.add_skater(d, m.sk, tmpl, (0, first[:24], last[:24], num, 'D' if g == 'D' else 'F', dob), 0, num, log=lambda s: None)
    d.player_put(newp, 'dXSB', 0); d.player_put(newp, 'dbBW', 0)
    y = int(dob[:4]); d.player_put(newp, 'qFnd', y - 1900); d.player_put(newp, 'oENT', y - 1881)
    if drt: d.player_put(newp, 'YKzW', drt[0] - 1900); d.player_put(newp, 'tTfW', drt[1]); d.player_put(newp, 'ccjU', drt[2]); d.player_put(newp, 'vgWu', drt[3])
    else: d.player_put(newp, 'YKzW', 255); d.player_put(newp, 'tTfW', 0); d.player_put(newp, 'ccjU', 0); d.player_put(newp, 'vgWu', 0)
    m.names[newp] = (first, last); d._maps = None
    det = m.detail(newp); dl = ovr - m.summary(newp)['ovr']
    ch = {'ovr': ovr, 'attrs': {kk: max(1, min(99, vv + dl)) for kk, vv in det['attrs'].items()}, 'role': role}
    if pot: ch['pot'] = pot
    m.edit(newp, ch); m.names[newp] = (first, last)
    _mark(m, [newp], 'Create', f'{first} {last} created as a free agent')
    m.sidx_structural()   # issue #34: a new player record exists
    return newp, f'{first} {last} created as a free agent (#{num}). Put him on a team with Trade / Replace on his player page.'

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

# ---------------- CSV
def _xf_names():
    sk = {_nk(v): int(k) for k, v in eaattr.XF_CODES.items()}; gk = {_nk(v): int(k) for k, v in eaattr.GK_CODES.items()}
    for k, v in model.GK_UNNAMED.items(): gk[_nk(v)] = int(k)
    return sk, gk
def _nk(s): return eaattr._nk(s)

def export_csv(m):
    cat = model.xf_catalog(); out = io.StringIO(); w = csv.writer(out)
    hdr = ['id', 'first', 'last', 'team', 'parent', 'club', 'level', 'pos', 'age', 'ovr', 'role', 'role_name', 'pot', 'gold'] + ['silver%d' % k for k in range(1, 6)]
    hdr += ['attr:' + a for a in model.SKATER_ATTRS] + ['gattr:' + a for a in model.GOALIE_ATTRS]
    w.writerow(hdr)
    for i in range(m.d.P.n):
        f, l = m.names[i]
        if not l: continue
        try: s = m.detail(i)
        except ValueError: continue
        kind = 'goalie' if s['pos'] == 'G' else 'skater'
        row = [i, f, l, s['team'], s.get('parent', ''), s.get('club', ''), m.level(i), s['pos'], s['age'], s['ovr'], s['role'], s['role_name'], s['pot'], cat[kind].get(s['xf']['gold'], '') if s['xf']['gold'] else '']
        sil = [cat[kind].get(c, str(c)) for c in s['xf']['silver']]; row += sil + [''] * (5 - len(sil))
        a = s['attrs']; row += [a.get(k, '') if s['pos'] != 'G' else '' for k in model.SKATER_ATTRS] + [a.get(k, '') if s['pos'] == 'G' else '' for k in model.GOALIE_ATTRS]
        w.writerow(row)
    return out.getvalue()

def import_csv(m, text, apply=False):
    """Preview (apply=False) or apply the edits in a CSV made by export_csv. Editable columns: ovr, role, pot, gold, silver1-5, attr:*/gattr:*.
    id + first + last must match the open roster."""
    rd = csv.DictReader(io.StringIO(text)); skn, gkn = _xf_names(); changes = []; errors = []; n = 0
    for ln, row in enumerate(rd, 2):
        try:
            i = int(row['id']); f, l = m.names[i]
            if (f, l) != (row['first'], row['last']): errors.append(f'line {ln}: id {i} is {f} {l}, not {row["first"]} {row["last"]} (skipped)'); continue
            s = m.detail(i); kind = 'goalie' if s['pos'] == 'G' else 'skater'; names = gkn if kind == 'goalie' else skn; ch = {}
            if row.get('ovr', '').strip() and int(row['ovr']) != s['ovr']: ch['ovr'] = int(row['ovr'])
            if row.get('role', '').strip() and int(row['role']) != s['role']: ch['role'] = int(row['role'])
            if row.get('pot', '').strip() and row['pot'].strip().upper() != s['pot']: ch['pot'] = row['pot'].strip().upper()
            pre = 'gattr:' if kind == 'goalie' else 'attr:'; at = {}
            for k, v in row.items():
                if k and k.startswith(pre) and (v or '').strip() and int(v) != s['attrs'].get(k[len(pre):]): at[k[len(pre):]] = int(v)
            if at: ch['attrs'] = at
            catk = model.xf_catalog()[kind]
            if 'gold' in row and not any(c and c not in catk for c in [s['xf']['gold']] + s['xf']['silver']):   # players holding abilities the game tool does not know are left alone
                def code(x):
                    x = (x or '').strip()
                    if not x: return 0
                    if x.isdigit(): return int(x)
                    if _nk(x) not in names: raise ValueError('unknown ability "%s"' % x)
                    return names[_nk(x)]
                g = code(row['gold']); sil = [code(row.get('silver%d' % k)) for k in range(1, 6)]; sil = [c for c in sil if c]
                if (g, sil) != (s['xf']['gold'], s['xf']['silver']): ch['xf'] = {'gold': g, 'silver': sil}
            if not ch: continue
            if apply: m.edit(i, ch)
            changes.append({'id': i, 'name': f'{f} {l}', 'changes': {k: v for k, v in ch.items()}}); n += 1
        except Exception as e: errors.append(f'line {ln}: {e}')
    return {'players': n, 'changes': changes[:200], 'errors': errors[:50], 'applied': apply}

API_TXT = os.path.join(TOOL, '..', 'data', 'api32.txt')
HANDS_JSON = os.path.join(TOOL, '..', 'data', 'api32_hands.json')

def refresh_real_rosters(timeout=15):
    """Download the current rosters of the 32 NHL teams (api-web.nhle.com), rewrite data/api32.txt and return (rosters, changes since the saved snapshot).
    Raises (and leaves the saved snapshot untouched) if anything is missing."""
    import nhlapi, concurrent.futures as cf
    old = nhlapi.load_cache(API_TXT) if os.path.isfile(API_TXT) else {}
    hands = {}
    with cf.ThreadPoolExecutor(8) as ex: res = dict(ex.map(lambda t: (t, nhlapi.fetch(t, timeout, hands)), nhlapi.TEAMS))
    bad = [t for t, pl in res.items() if len(pl) < 18]
    if bad: raise ValueError('incomplete data for ' + ', '.join(bad))
    clean = lambda x: str(x).replace(',', ' ').replace(';', ' ').replace('|', ' ')
    lines = ['%s|%s' % (t, ';'.join(','.join([str(r[0]), clean(r[1]), clean(r[2]), str(r[3]), r[4], r[5]]) for r in pl)) for t, pl in res.items()]
    where_old = {r[0]: (t, r) for t, pl in old.items() for r in pl}; where_new = {r[0]: (t, r) for t, pl in res.items() for r in pl}
    changes = []
    for pid, (t, r) in where_new.items():
        o = where_old.get(pid)
        if old and (o is None or o[0] != t): changes.append({'name': r[1] + ' ' + r[2], 'from': o[0] if o else '(not on a roster)', 'to': t})
    for pid, (t, r) in where_old.items():
        if pid not in where_new: changes.append({'name': r[1] + ' ' + r[2], 'from': t, 'to': '(not on a roster)'})
    if os.path.isfile(API_TXT): shutil.copyfile(API_TXT, API_TXT + '.prev')
    tmp = API_TXT + '.new'
    with open(tmp, 'w', encoding='utf8') as f: f.write('\n'.join(lines) + '\n')
    os.replace(tmp, API_TXT)
    try:
        import json
        if hands:
            with open(HANDS_JSON, 'w', encoding='utf8') as f: json.dump({str(k): v for k, v in hands.items()}, f)
    except Exception: pass
    return res, changes

def real_rosters(refresh=True):
    """(rosters, info). Tries the live NHL rosters first; falls back to the saved snapshot with a warning."""
    import nhlapi
    info = {'source': 'saved', 'warning': '', 'changes': []}
    if refresh:
        try:
            res, ch = refresh_real_rosters(); info.update(source='live', changes=ch, as_of=time.strftime('%Y-%m-%d %H:%M')); return res, info
        except Exception as e:
            info['warning'] = 'Could not download the current NHL rosters (%s). Using the saved snapshot instead, which may be out of date.' % (str(e) or type(e).__name__)
    if os.path.isfile(API_TXT):
        info['as_of'] = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(API_TXT)))
        return nhlapi.load_cache(API_TXT), info
    info['as_of'] = 'never'
    if not info.get('warning'):
        info['warning'] = 'No saved NHL roster snapshot found. Run the check with an internet connection to download current rosters.'
    return {}, info

def realcheck(m, refresh=True):
    """Real NHL rosters (downloaded fresh each time, saved snapshot as fallback) vs the open roster: who is not on his real NHL team."""
    from dfo_match import Matcher
    api, info = real_rosters(refresh); mt = Matcher(m); d = m.d; out = []; n = 0; m._real = {}
    for tri, pl in api.items():
        for rec in pl:
            n += 1; pos = rec[4]; name = rec[1] + ' ' + rec[2]
            i = mt.find(name, 'G' if pos == 'G' else ('D' if pos == 'D' else 'F'), tri)
            if i is None: out.append({'team': tri, 'name': name, 'pos': pos, 'api_id': rec[0], 'where': 'not in the game', 'status': 'missing', 'kind': 'missing'}); continue
            m._real[i] = tri
            T1 = sync.TRI_TEAM0[tri] + 1; cur_t = d.player_get(i, 'dXSB')
            if cur_t != T1:
                s = m.summary(i); cur = (s['team'] or s.get('club') or 'free agent') + ((' (%s farm team)' if 37 <= cur_t <= 68 else ' (property of %s)') % s['parent'] if s.get('parent') else '')
                parked = cur_t > 32 and d.player_get(i, 'dbBW') == T1      # on the affiliate of his real team: the game's NHL team has no free roster row for him
                out.append({'team': tri, 'id': i, 'name': name, 'pos': pos, 'api_id': rec[0], 'where': cur, 'status': 'parked' if parked else 'wrong team', 'kind': 'parked' if parked else 'move'})
    return {'checked': n, 'not_on_team': out, **info}


def _has_row(m, i):
    t = m.d.player_get(i, 'dXSB')
    return t >= 1 and lineup.Team(m, t - 1).row_of(i, t - 1) is not None

def _same_kind(a, b):
    w = ('LW', 'RW'); return a == b or (a in w and b in w)

def _bump_in(m, x, tri, g, real):
    """`tri` has no spare player of that position: the weakest dressed player of the group goes down to the team's AHL affiliate (parent = the NHL club),
    a spare AHL player of that affiliate goes to x's old team and x takes the bumped player's roster row and line spot.
    If x came from an NHL team, that team's best real player of the group who is parked in the AHL moves up into the row x left.
    Any failure restores the roster exactly as it was."""
    from ahl_apply import Ahl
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

def apply_moves(m, ids):
    """Move the selected players (from the real-roster check) to their real NHL team. Each one swaps places with a player of the same position group
    on that team who does not belong there (preferably the one whose real team is the mover's current team, so both end up right). Nothing is saved."""
    if getattr(m, '_real', None) is None: realcheck(m, refresh=False)
    real = m._real; d = m.d; sel = [int(x) for x in ids]; log = []; failed = []; done = 0
    for x in sel:
        lab = _label(m, x); tri = real.get(x)
        if not tri: failed.append(lab + ': not matched to a real NHL team'); continue
        T = sync.TRI_TEAM0[tri] + 1; C = d.player_get(x, 'dXSB')
        if C == T: log.append(lab + ': already on ' + tri); continue
        g = G_(m.summary(x)['pos']); cur_tri = sync.TEAM_NAME.get(C - 1) if 1 <= C <= 32 else None; near = m.summary(x).get('ovr', 60)
        cands = []
        for p in range(d.P.n):
            if p == x or not m.names[p][1] or d.player_get(p, 'dXSB') != T or real.get(p) == tri: continue
            if G_(m.summary(p)['pos']) != g or not _has_row(m, p): continue
            r = real.get(p); rank = 0 if (r and r == cur_tri) else (1 if r is None else 2)
            if rank == 2: continue          # belongs on another NHL team: do not push him to a wrong team
            cands.append((rank, abs(m.summary(p).get('ovr', 0) - near), p))
        if not cands:
            try: note = _bump_in(m, x, tri, g, real)
            except Exception as e: failed.append('%s -> %s: %s' % (lab, tri, e)); continue
            done += 1; log.append('%s -> %s. %s.' % (lab, tri, note)); continue
        y = min(cands)[2]
        try:
            msg = trade(m, x, y) if _has_row(m, x) else replace(m, y, x)
        except ValueError as e:
            failed.append('%s: %s' % (lab, e)); continue
        done += 1; log.append('%s -> %s (swapped with %s). %s' % (lab, tri, _label(m, y), msg))
    d._maps = None
    return {'moved': done, 'lines': log, 'failed': failed}


def _ea_table():
    """normalised name -> (overall, position) from EA's top 300 (data/ea300.txt) and nhlratings.net (data/nhlratings.txt)."""
    tab = {}; base = os.path.join(TOOL, '..', 'data')
    try:
        for line in open(os.path.join(base, 'nhlratings.txt'), encoding='utf8'):
            if line.startswith('#') or '|' not in line: continue
            n, o = line.rsplit('|', 1)
            try: tab[eaattr._nk(n.strip())] = (int(o), None)
            except ValueError: pass
    except OSError: pass
    try:
        for line in open(os.path.join(base, 'ea300.txt'), encoding='utf8'):
            f = line.rstrip('\n').split('|')
            if len(f) > 4:
                try: tab[eaattr._nk(f[1] + ' ' + f[2])] = (int(f[3]), {'CEN': 'C'}.get(f[4], f[4]))
                except ValueError: pass
    except OSError: pass
    return tab

def _guess_role(g, pos, ovr):
    if g == 'G': return 2 if ovr >= 88 else 3 if ovr >= 80 else 4 if ovr >= 72 else 5
    if g == 'D': return 3 if ovr >= 78 else 4 if ovr >= 70 else 5
    return 2 if ovr >= 90 else 3 if ovr >= 80 else 4 if ovr >= 72 else 5

def create_missing(m, api_ids):
    """Create real NHL players who are not in the game. Each takes the roster row of a spare player (one who is not on any real NHL roster) on his real NHL team;
    if that team has no spare of the position, a spare on its AHL affiliate (he is then parked there, like Park does). Overall comes from EA's top 300 /
    nhlratings.net, otherwise a depth default; role and potential are guessed from overall and age. Nothing is saved."""
    import nhlapi, json
    from ahl_apply import Ahl
    api = nhlapi.load_cache(API_TXT); recs = {r[0]: (t, r) for t, pl in api.items() for r in pl}
    if not recs: return {'done': 0, 'failed': ['No saved NHL roster snapshot available. Run the check with an internet connection first.'], 'log': []}
    if getattr(m, '_real', None) is None: realcheck(m, refresh=False)
    real = m._real; d = m.d; ea = _ea_table(); log = []; failed = []; done = 0
    try: hands = {int(k): v for k, v in json.load(open(HANDS_JSON, encoding='utf8')).items()}
    except Exception: hands = {}
    A = _ahl(m); aff = {}
    for t0, p in A.parent.items(): aff.setdefault(p, t0)
    protected = set(A.nhl) | set(Ahl.realset)
    for aid in [int(x) for x in api_ids]:
        if aid not in recs: failed.append('#%s: not in the saved NHL roster copy - run the check again' % aid); continue
        tri, r = recs[aid]; name = r[1] + ' ' + r[2]; pc = r[4]; g = 'G' if pc == 'G' else ('D' if pc == 'D' else 'F')
        if any(m.names[i] == (r[1], r[2]) for i in range(d.P.n)): failed.append(name + ': a player with exactly that name is already in the game (spelling differs from the NHL list?)'); continue
        eo = ea.get(eaattr._nk(name)); ovr = eo[0] if eo else {'F': 68, 'D': 66, 'G': 66}[g]
        pos = {'C': 'C', 'L': 'LW', 'R': 'RW', 'G': 'G'}.get(pc) or (eo[1] if eo and eo[1] in ('LD', 'RD') else ('RD' if hands.get(aid) == 'R' else 'LD'))
        dob = r[5]
        if not dob: failed.append(name + ': the NHL list has no birth date'); continue
        age = 2026 - int(dob[:4]); pot = 'HIGH' if age <= 22 else ('MED' if age <= 26 else 'LOW')
        T1 = sync.TRI_TEAM0[tri] + 1
        cands = [p for p in range(d.P.n) if m.names[p][1] and d.player_get(p, 'dXSB') == T1 and p not in real and G_(m.summary(p)['pos']) == g and _has_row(m, p)]
        where = tri
        if not cands:
            t0 = aff.get(T1); occ = A.occupants(t0) if t0 is not None else {}
            cands = [v for v in occ if v not in protected and v not in real and G_(m.summary(v)['pos']) == g]
            where = (A.sy.tname.get(t0) if t0 is not None else '?') + ' (%s farm team)' % tri
        if not cands: failed.append('%s: no spare %s on %s or its farm team to take the place of' % (name, {'F': 'forward', 'D': 'defenceman', 'G': 'goalie'}[g], tri)); continue
        out = min(cands, key=lambda v: (d.player_get(v, 'dbBW') != 0, m.summary(v).get('ovr', 0)))
        spec = {'first': r[1], 'last': r[2], 'pos': pos, 'dob': dob, 'number': r[3], 'ovr': ovr, 'role': _guess_role(g, pos, ovr), 'pot': pot, 'replace_id': out}
        try: newp, msg = create(m, spec)
        except Exception as e: failed.append('%s: %s' % (name, e)); continue
        real[newp] = tri; protected.add(newp); done += 1
        log.append('%s created on %s (%s, overall %d%s). %s' % (name, where, pos, ovr, '' if eo else ', estimated', msg))
    d._maps = None
    return {'created': done, 'lines': log, 'failed': failed}


# ---------------- release / auto-fix / park
def release(m, i):
    """Player becomes a free agent. A spare free agent of the same position group (nearest overall) takes his roster row so no row is left empty."""
    d = m.d; t = d.player_get(i, 'dXSB'); tm, t = _team_of(m, i); g = G_(m.summary(i)['pos']); L = d.L
    keyed = {d.get(L, d.lf, zi, 'ykFq') for zi in range(L.rec_cnt)}
    near = m.summary(i).get('ovr', 60)
    pool = [p for p in range(d.P.n) if m.names[p][1] and d.player_get(p, 'dXSB') == 0 and m.rows(p)[0] == 'S' and d.player_get(p, 'wBIz') not in keyed
            and G_(m.summary(p)['pos']) == g and d.player_get(p, 'qFnd') + 1900 >= 1996]
    if not pool: raise ValueError('no spare free agent of that position is available to take his roster row')
    x = min(pool, key=lambda p: abs(m.summary(p).get('ovr', 0) - near))
    par = d.player_get(i, 'dbBW') if t > 32 else None
    lineup.remap_in(tm, x, i, parent=par)
    _mark(m, [x, i], 'Release', f'{_label(m, i)} released, {_label(m, x)} takes the row')
    m.sidx_structural()   # issue #34: i becomes a free agent, x changes team
    return f'{_label(m, i)} is now a free agent. {_label(m, x)} (a spare free agent, {m.summary(x).get("pos")} {m.summary(x).get("ovr")}) took the roster row.'

def autofix(m, tri=None):
    """Re-deal the default lines (dressed 18 skaters + 2 goalies) on one team, or on every team the Teams view flags."""
    if tri: tris = [tri]
    else: tris = [t['team'] for t in m.teams() if not t['ok']]
    done, failed = [], []
    for t in tris:
        try:
            ls = lines_state(m, t)['default']; set_lines(m, t, ls['F'], ls['D'], ls['G']); done.append(t)
        except Exception as e: failed.append(f'{t}: {e}')
    return {'fixed': done, 'failed': failed, 'message': (f'Lines re-dealt on {", ".join(done)}.' if done else 'Nothing to fix.') + (' Could not fix: ' + '; '.join(failed) if failed else '')}

def _park_text(l):
    """plain-English version of one line printed by roster_review.run"""
    import re
    g = re.match(r'MOVE (.+?) \((\w+), (\w+) (\d+)\) from (.+?) -> (.+?); displaces (.+)$', l)
    if g:
        n, tri, pos, ovr, src, farm, vic = g.groups()
        return '%s (%s, %s %s): %s -> %s farm team (%s), taking the roster spot of %s.' % (n, tri, pos, ovr, src if src != 'FA' else 'free agent', tri, farm, vic)
    g = re.match(r'parent (.+?): \d+ -> (\w+)$', l)
    if g: return '%s is on a farm team but a different NHL club is listed as his owner: corrected to %s.' % g.groups()
    g = re.match(r'NO ROOM for (.+?) on (.+)$', l)
    if g: return "%s can't be placed: %s (his farm team) has no spare player at his position to make room." % g.groups()
    g = re.match(r'MISSING from game: (\w+) (.+) (\w)$', l)
    if g: return '%s (%s, %s) is on the real NHL roster but not in the game: use Create missing in the check above.' % (g.group(2), g.group(1), g.group(3))
    return l

def park(m, apply=False):
    """Real NHL players who are not on their NHL team or its farm team go to the farm team (AHL) with the NHL club as owner (same logic as tool/roster_review.py)."""
    import roster_review
    log = []
    _, info = real_rosters(True)
    log.append('NHL rosters: ' + ('downloaded just now' if info['source'] == 'live' else 'WARNING - ' + info['warning']))
    moved, pf = roster_review.run(m, not apply, lambda *a: log.append(' '.join(str(x) for x in a)))
    if apply: m.sidx_structural()   # issue #34: only a non-dry run moves players between teams
    keep = [_park_text(l) for l in log if not l.startswith('affiliates') and not l.startswith('moved ')]
    return {'moved': moved, 'parent_fixes': pf, 'lines': keep, 'applied': bool(apply)}
# ---- bulk edit (issue #24): one change applied to many selected players
# Each op is one journal entry (the server wraps this in jop). A problem with
# one player never aborts the rest: failures are collected and reported.
BULK_OPS = ('attr_set', 'attr_add', 'xf_set', 'hand', 'move_team', 'portrait_reset')
BULK_ATTRS = set(model.SKATER_ATTRS) | set(model.GOALIE_ATTRS)

def _rows_any(m, i):
    """All active roster rows (any team) of player i, via the same wBIz -> ZBac -> eGlu
    chain d.roster_row uses (rostermod.py), which only looks at the player's current team."""
    d = m.d; w2k, k2rows = d.maps()
    out = []
    for k in w2k.get(d.player_get(i, 'wBIz'), []):
        out += [r for r in k2rows.get(k, []) if d.get(d.E, d.ef, r, 'toWX') > 0]
    return out

def _tname(d, t):
    return sync.TEAM_NAME.get(t - 1, 'team %d' % t) if t else 'no team'

def _bulk_move(m, ids, t):
    """Move each player to NHL team number t (1-32). A player who already has a row on t
    just gets his player record pointed there; a player with a row on his own team swaps
    rows with the best same-position candidate on t (exact position first, then nearest
    overall - the candidate rule of apply_moves); a free agent takes a candidate's row
    (lineup.remap_in), who is released. A player whose rows and player record disagree is
    skipped with a hint to run "Fix roster problems" first."""
    d = m.d; tm = lineup.Team(m, t - 1)
    summ = [m.summary(p) for p in range(d.P.n)]
    cands = {}                                     # position group -> [(pos, ovr, player)]
    for p in range(d.P.n):
        if not m.names[p][1] or d.player_get(p, 'dXSB') != t or tm.row_of(p, t - 1) is None: continue
        cands.setdefault(G_(summ[p]['pos']), []).append((summ[p]['pos'], summ[p].get('ovr', 0), p))
    moved, failed = [], []
    for i in ids:
        i = int(i); lab = _label(m, i); s = summ[i]
        cur = d.player_get(i, 'dXSB')
        if cur == t: moved.append(lab + ': already on ' + sync.TEAM_NAME[t - 1]); continue
        if s['pos'] == '?': failed.append(lab + ': unknown position; fix his player type first'); continue
        pool = cands.get(G_(s['pos']), [])
        ranked = sorted((0 if cp == s['pos'] else 1, abs(co - s.get('ovr', 0)), p) for cp, co, p in pool)
        if not ranked:
            failed.append('%s: no same-position player with a roster spot on %s to take one from' % (lab, sync.TEAM_NAME[t - 1]))
            continue
        rs = _rows_any(m, i)
        tms = {d.get(d.E, d.ef, r, 'dXSB') + 1 for r in rs}
        try:
            if t in tms:
                d.player_put(i, 'dXSB', t); d.player_put(i, 'dbBW', t)
                how = 'his roster row was already there; only the player record was out of line'
            elif not rs:
                lineup.remap_in(tm, i, ranked[0][2])
                how = _label(m, ranked[0][2]) + ' was released to make room'
            elif cur in tms:
                lineup.swap_rows(tm, ranked[0][2], i)
                how = 'roster row swapped with ' + _label(m, ranked[0][2])
            else:
                raise ValueError('his roster rows are on %s but his player record says %s; run "Fix roster problems" first'
                                 % (', '.join(sorted(_tname(d, x) for x in tms)), _tname(d, cur)))
        except Exception as e:
            failed.append('%s: %s' % (lab, e)); continue
        d._maps = None
        moved.append('%s -> %s. %s' % (lab, sync.TEAM_NAME[t - 1], how))
    return moved, failed

def bulk_edit(m, op, ids, params=None):
    """Apply one change to many players at once (issue #24). Nothing is saved until the
    user saves; the server records the whole call as one journal entry, so one Undo
    undoes the whole batch. Returns counts/lists plus a human 'message' (the journal label)."""
    params = params or {}
    if op not in BULK_OPS: raise ValueError('unknown bulk op: ' + op)
    ids = [int(x) for x in dict.fromkeys(ids)]      # dedupe, keep order
    if not ids: raise ValueError('select at least one player first')
    d = m.d
    applied, failed, skipped, lines = [], [], [], []
    clamped = 0
    if op in ('attr_set', 'attr_add'):
        attr = params['attr']; val = int(params['value'])
        for i in ids:
            lab = _label(m, i)
            try:
                if op == 'attr_set':
                    m.edit(i, {'attrs': {attr: val}})
                else:
                    kind, r = m.rows(i)
                    if not kind: raise ValueError('player has no rating row')
                    T, f = m.table(kind)
                    cols = model.eaattr.GOALIE if kind == 'G' else model.eaattr.SKATER
                    if attr not in cols:
                        raise ValueError('unknown attribute ' + attr)
                    want = m.g(kind, r, cols[attr]) + val   # table field maps are keyed by tag, not name
                    cv = min(99, max(1, want))
                    if cv != want: clamped += 1
                    m.edit(i, {'attrs': {attr: cv}})
                applied.append(lab); lines.append(lab)
            except ValueError as e:
                failed.append('%s: %s' % (lab, e))
        if op == 'attr_set':
            what = 'set %s to %d' % (attr, val)
        else:
            what = ('%s %s' % (('+%d' % val) if val >= 0 else str(val), attr))
    elif op == 'xf_set':
        xf = int(params['xf'])
        for i in ids:
            lab = _label(m, i)
            try:
                kind, r = m.rows(i)
                if not kind: raise ValueError('player has no rating row')
                T, f = m.table(kind)
                sil = [d.get(T, f, r, c) for c in (model.GOALIE_SILVER if kind == 'G' else model.SKATER_SILVER)]
                m.edit(i, {'xf': {'gold': xf, 'silver': sil}})   # silver is passed back unchanged
                applied.append(lab); lines.append(lab)
            except ValueError as e:
                failed.append('%s: %s' % (lab, e))
        what = 'set X-Factor %s' % (xf if xf else 'none')
    elif op == 'hand':
        v = 1 if params['hand'] == 'R' else 0
        for i in ids:
            d.player_put(i, 'GRkp', v)      # 1 = right-handed (same field the #34 search index reads)
            m.edited.add(i); m.sidx_touch(i)
            applied.append(_label(m, i)); lines.append(_label(m, i))
        what = 'set %s-handed' % ('Right' if v == 1 else 'Left')
    elif op == 'move_team':
        t = int(params['team'])
        moved, failed = _bulk_move(m, ids, t)
        lines = moved; applied = [l.split(' -> ')[0] for l in moved]
        if moved: m.sidx_structural()
        what = 'move to ' + sync.TEAM_NAME.get(t - 1, 'team %d' % t)
    else:  # portrait_reset
        for i in ids:
            lab = _label(m, i)
            try:
                portrait_remove(m, i)       # backs the file up, then empties it (game shows the grey placeholder)
                applied.append(lab); lines.append(lab)
            except ValueError as e:
                skipped.append('%s (%s)' % (lab, e))
        what = 'reset portraits'
    msg = '%s for %d player(s)' % (what, len(applied))
    if clamped: msg += ' (%d clamped to the 1-99 range)' % clamped
    if skipped: msg += '; %d skipped' % len(skipped)
    if failed: msg += '; %d could not be done' % len(failed)
    return {'applied': len(applied), 'clamped': clamped, 'lines': lines, 'skipped': skipped, 'failed': failed, 'message': msg}

# ---------------- player portraits (user/portrait_override/<wBIz>.dds, read by the patched emulator)
import base64, shutil, time

def _pid(m, i): return int(m.d.player_get(int(i), 'wBIz'))

def portrait_info(m, i):
    w = _pid(m, i); f = os.path.join(model.PORT_DIR, f'{w}.dds'); src = os.path.join(model.PORT_DIR, 'src', f'{w}.png')
    return {'pid': w, 'has': os.path.isfile(f) and os.path.getsize(f) > 128, 'preview': os.path.isfile(src), 'dir_ok': os.path.isdir(model.PORT_DIR), 'dir': model.PORT_DIR}

def portrait_png(m, i):
    p = os.path.join(model.PORT_DIR, 'src', f'{_pid(m, i)}.png')
    if not os.path.isfile(p): raise ValueError('no preview stored')
    return open(p, 'rb').read()

def _backup_portrait(w):
    f = os.path.join(model.PORT_DIR, f'{w}.dds')
    if os.path.isfile(f) and os.path.getsize(f) > 128:          # an empty placeholder is just overwritten
        os.makedirs(os.path.join(model.PORT_DIR, 'backup'), exist_ok=True)
        shutil.move(f, os.path.join(model.PORT_DIR, 'backup', f'{w}_{time.strftime("%Y%m%d_%H%M%S")}.dds'))

def _validate_portrait_dds(data):
    import struct
    if len(data) != 233392 or data[:4] != b'DDS ' or data[84:88] != b'DXT5' or struct.unpack('<II', data[12:20]) != (340, 512) or struct.unpack('<I', data[28:32])[0] != 10:
        raise ValueError('not a 512x340 DXT5 .dds with 10 mip levels')

def portrait_set(m, i, dds_b64, png_b64=None):
    data = base64.b64decode(dds_b64); w = _pid(m, i)
    _validate_portrait_dds(data)
    os.makedirs(model.PORT_DIR, exist_ok=True); _backup_portrait(w)
    open(os.path.join(model.PORT_DIR, f'{w}.dds'), 'wb').write(data)
    if png_b64:
        os.makedirs(os.path.join(model.PORT_DIR, 'src'), exist_ok=True); open(os.path.join(model.PORT_DIR, 'src', f'{w}.png'), 'wb').write(base64.b64decode(png_b64))
    # Ensure database flags allow the silhouette portrait hook to trigger
    p = int(i); d = m.d; changed = False
    if d.player_get(p, 'fwFd') == 0:
        clean_tags = [('ywRO', 1), ('dCnv', 1), ('WlYF', 0), ('mHoV', 0), ('TBmW', 1), ('pPaD', 60019), ('CbNl', 60019)]
        clean_tags += [(t, 0) for t in ('kKhd', 'zutv', 'CCKM', 'ROYS', 'ytAj', 'zQrx', 'SvcL', 'VpIM', 'FwSS', 'BXgY', 'DECd', 'IhDG', 'AQdN', 'tmHg', 'oUIh', 'qgwv', 'NDxv', 'Upwy')]
        for tag, val in clean_tags:
            if d.player_get(p, tag) != val:
                d.player_put(p, tag, val)
                changed = True
        X = d.tabs['xmja']; xf = {f[0]: f for f in X.fields}
        for xi in range(X.rec_cnt):
            if d.get(X, xf, xi, 'wBIz') == w:
                d.put(X, xf, xi, 'vwKT', 0); d.put(X, xf, xi, 'DUUx', 0)
    if changed:
        m.edited.add(p)
        m.sidx_touch(p)      # issue #34: the player's edited flag changed (only that field)
        return f'Portrait saved for {_label(m, p)} (id {w}). Note: player flags updated; save the roster and restart the game.'
    return f'Portrait saved for {_label(m, int(i))} (id {w}). Restart the game to see it.'

def portrait_remove(m, i):
    w = _pid(m, i)
    f = os.path.join(model.PORT_DIR, f'{w}.dds')
    if not os.path.isfile(f) or os.path.getsize(f) <= 128: raise ValueError('he has no custom portrait')
    _backup_portrait(w)
    open(f, 'wb').close()          # keep an empty placeholder so the emulator still tracks him (otherwise he would show another player's picture)
    return f'Portrait removed for {_label(m, int(i))}. Restart the game.'


# ---------------- portrait library (Tools tab, issue #27)

def _lib_team(m, i):
    """Short club label for the library: NHL tri, else the farm / Euro club name, else Free agent."""
    t = m.team_tri(i)
    if t: return t
    d = m.d; t_ = d.player_get(i, 'dXSB')
    if t_:
        c = m.club_name(t_) or (m.club_name(d.player_get(i, 'dbBW')) if d.player_get(i, 'dbBW') else '')
        if c: return c
    return 'Free agent'

def portrait_library(m):
    """Read-only inventory of user/portrait_override for the library manager (issue #27).

    Files are keyed by game id (wBIz); `player.id` is the row index in the open save
    (the same index /api/portrait/<id> uses). `missing` lists created players
    (wBIz >= 56000, the same rule as model.ensure_portrait_placeholders) without a file;
    the game shows those as grey silhouettes.
    """
    d = m.d
    have = {}
    if model.PORT_DIR and os.path.isdir(model.PORT_DIR):
        for n in os.listdir(model.PORT_DIR):
            if n.endswith('.dds'):
                w = n[:-4]
                if w.isdigit():
                    size = os.path.getsize(os.path.join(model.PORT_DIR, n))
                    have[int(w)] = {'id': int(w), 'size': size, 'real': size > 128,
                                    'preview': os.path.isfile(os.path.join(model.PORT_DIR, 'src', n[:-4] + '.png'))}
    by_w = {}
    for i in range(d.P.n):
        by_w.setdefault(int(d.player_get(i, 'wBIz')), i)
    files = []
    for w in sorted(have):
        e = dict(have[w])
        i = by_w.get(w)
        e['player'] = {'id': i, 'name': _label(m, i), 'team': _lib_team(m, i)} if i is not None else None
        files.append(e)
    missing = []
    for i in range(d.P.n):
        w = int(d.player_get(i, 'wBIz'))
        if w >= 56000 and w not in have:
            missing.append({'id': i, 'name': _label(m, i), 'pos': model.POS.get(d.player_get(i, 'gkKW'), '?'), 'team': _lib_team(m, i)})
    return {'dir_ok': bool(model.PORT_DIR and os.path.isdir(model.PORT_DIR)), 'dir': model.PORT_DIR, 'files': files, 'missing': missing}

def _lib_resolve(m, who, orphan=False):
    """`who` -> (row index, game id). A player's row index by default; a raw game id when orphan=True."""
    if orphan:
        return None, int(who)
    i = int(who)
    if not (0 <= i < m.d.P.n): raise ValueError('no such player (id %d) in the open roster' % i)
    return i, _pid(m, i)

def portrait_set_file(m, id_, dds_b64, png_b64=None):
    """Write a portrait file for a raw game id (an orphan file, issue #27). Same DXT5 check as portrait_set."""
    data = base64.b64decode(dds_b64)
    _validate_portrait_dds(data)
    os.makedirs(model.PORT_DIR, exist_ok=True); _backup_portrait(id_)
    open(os.path.join(model.PORT_DIR, f'{id_}.dds'), 'wb').write(data)
    if png_b64:
        os.makedirs(os.path.join(model.PORT_DIR, 'src'), exist_ok=True)
        open(os.path.join(model.PORT_DIR, 'src', f'{id_}.png'), 'wb').write(base64.b64decode(png_b64))
    return f'Portrait file saved for id {id_}. Restart the game to see it.'

def portrait_file_remove(m, id_):
    """Delete the portrait file of a raw game id (real files go to backup/ first, issue #27)."""
    f = os.path.join(model.PORT_DIR, f'{id_}.dds')
    if not os.path.isfile(f): raise ValueError('no portrait file for id %d' % id_)
    _backup_portrait(id_)
    if os.path.isfile(f): os.remove(f)   # a real file was just moved to backup/; an empty placeholder is deleted
    s = os.path.join(model.PORT_DIR, 'src', f'{id_}.png')
    if os.path.isfile(s):
        os.makedirs(os.path.join(model.PORT_DIR, 'backup'), exist_ok=True)
        shutil.move(s, os.path.join(model.PORT_DIR, 'backup', f'{id_}_{time.strftime("%Y%m%d_%H%M%S")}.png'))
    return f'Portrait file for id {id_} removed. Restart the game.'

def portrait_lib_remove(m, i, orphan=False):
    """Remove of the library (issue #27): a player keeps an empty placeholder (like the
    editor's Remove, so the emulator still tracks him); an orphan id's file is deleted."""
    if not orphan:
        return portrait_remove(m, i)
    return portrait_file_remove(m, int(i))

def portrait_relink(m, who, to, orphan=False):
    """Move the portrait file of a player (row index) or an orphan game id onto player `to`
    (row index). Any portrait `to` already has goes to backup/ first; a known-player source
    keeps an empty placeholder behind it so the emulator still tracks him (issue #27)."""
    si, w = _lib_resolve(m, who, orphan)
    ti, nw = _lib_resolve(m, to, False)
    if nw == w: raise ValueError('choose a different player')
    src = os.path.join(model.PORT_DIR, f'{w}.dds')
    if not os.path.isfile(src): raise ValueError('no portrait file to move for this player')
    if os.path.getsize(src) <= 128: raise ValueError('this player has no portrait to move (only a placeholder)')
    data = open(src, 'rb').read()
    p = os.path.join(model.PORT_DIR, 'src', f'{w}.png')
    pdata = open(p, 'rb').read() if os.path.isfile(p) else None
    _backup_portrait(w); _backup_portrait(nw)
    if os.path.isfile(src): os.remove(src)      # a real file is gone once backed up
    tp = os.path.join(model.PORT_DIR, 'src', f'{nw}.png')
    if os.path.isfile(tp):
        os.makedirs(os.path.join(model.PORT_DIR, 'backup'), exist_ok=True)
        shutil.move(tp, os.path.join(model.PORT_DIR, 'backup', f'{nw}_{time.strftime("%Y%m%d_%H%M%S")}.png'))
    os.makedirs(model.PORT_DIR, exist_ok=True)
    open(os.path.join(model.PORT_DIR, f'{nw}.dds'), 'wb').write(data)
    if pdata is not None:
        os.makedirs(os.path.join(model.PORT_DIR, 'src'), exist_ok=True)
        open(os.path.join(model.PORT_DIR, 'src', f'{nw}.png'), 'wb').write(pdata)
        if os.path.isfile(p): os.remove(p)
    if not orphan:
        open(src, 'wb').close()      # empty placeholder so the original player is still tracked
    return f'Portrait of id {w} moved to {_label(m, ti)} (id {nw}). Restart the game.'

def portrait_placeholder(m, i):
    """Create the empty placeholder file of a player created in the editor (issue #27): the
    game then tracks him (grey silhouette) instead of showing another player's picture."""
    w = _pid(m, i)
    os.makedirs(model.PORT_DIR, exist_ok=True)
    f = os.path.join(model.PORT_DIR, f'{w}.dds')
    if os.path.isfile(f):
        return f'{_label(m, int(i))} already has a file (id {w}).'
    open(f, 'wb').close()
    return f'Created the placeholder file for {_label(m, int(i))} (id {w}); the game will show the silhouette until a picture is saved. Restart the game.'

def portrait_match(m, names):
    """Match file names (or "Last, First" / "First Last" strings) against players of the open
    save for bulk import (issue #27): case / punctuation / number insensitive. Returns
    {name: player or None}."""
    import re
    def norm(s):
        s = re.sub(r'\d+', '', s.lower())
        s = re.sub(r'[^a-z]+', ' ', s)
        return re.sub(r'\s+', ' ', s).strip()
    cands = {}
    for i in range(m.d.P.n):
        first, last = m.names[i]
        for key in (norm(last + ' ' + first), norm(first + ' ' + last)):
            cands.setdefault(key, i)
    out = {}
    for name in names:
        stem = os.path.splitext(os.path.basename(str(name)))[0]
        i = cands.get(norm(stem))
        out[name] = {'id': i, 'name': _label(m, i), 'team': _lib_team(m, i)} if i is not None else None
    return out


# ---------------- Daily Faceoff sync
def dfo_preview(m, refresh=True):
    """Download the Daily Faceoff lines (or use the saved copy) and work out what each team would look like. Changes nothing."""
    from sources import dailyfaceoff as dfosync
    data, info = dfosync.fetch_all(refresh); plans = dfosync.plan_all(m, data); m._dfo_plans = plans
    teams = []
    for tri in sorted(plans):
        p = plans[tri]
        teams.append({k: p.get(k) for k in ('tri', 'name', 'status', 'reason', 'updated', 'changed', 'notes', 'lines')})
    return {'teams': teams, 'info': info}

def dfo_apply(m, tris):
    """Apply the planned Daily Faceoff lines for the chosen teams to the open roster (not saved until you save)."""
    plans = getattr(m, '_dfo_plans', None)
    if not plans: raise ValueError('Fetch the Daily Faceoff lines first.')
    done = []; failed = []
    for tri in tris:
        p = plans.get(tri)
        if not p or p['status'] != 'ok': failed.append(f"{tri}: {p['reason'] if p else 'no plan'}"); continue
        try: set_lines(m, tri, p['F'], p['D'], p['G'], p['special']); done.append(tri)
        except Exception as e: failed.append(f'{tri}: {e}')
    return {'applied': len(done), 'teams': done, 'failed': failed}


_INSTALL_PS1 = r'''param([string]$Game)
$enc = [Text.Encoding]::GetEncoding(28591)
Write-Host "NHL 24 PC - Roster install (__TITLE__)"
Write-Host "Close the game first."
if (-not $Game) { $Game = Read-Host 'Game folder (the one that contains "user"), e.g. D:\Games\NHL 24' }
$Game = $Game.Trim('"')
$sd = Join-Path $Game 'user\home\1000\savedata\CUSA37933'
if (-not (Test-Path $sd)) { Write-Host "Could not find $sd"; exit 1 }
Write-Host ""
for ($i = 0; $i -le 9; $i++) {
  $p = Join-Path $sd "RosterCustom$i"
  $state = if (Test-Path $p) { 'IN USE (will be backed up and replaced)' } else { 'empty' }
  Write-Host ("  Custom Roster {0} (slot {1}): {2}" -f ($i + 1), $i, $state)
}
$n = Read-Host "`nInstall into which Custom Roster number (1-10)?"
if ($n -notmatch '^(10|[1-9])$') { Write-Host 'Enter a number from 1 to 10.'; exit 1 }
$slot = [int]$n - 1
$dst = Join-Path $sd "RosterCustom$slot"
if (Test-Path $dst) {
  $bk = Join-Path $sd ("RosterBackups\before_roster_slot$slot" + '_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
  New-Item -ItemType Directory $bk -Force | Out-Null
  Copy-Item "$dst\*" $bk -Recurse
  Write-Host "Existing roster backed up to $bk"
  Remove-Item $dst -Recurse -Force
}
Copy-Item (Join-Path $PSScriptRoot 'slot') $dst -Recurse
foreach ($f in 'INDEX', 'NAME') {
  $fp = Join-Path $dst $f
  $s = $enc.GetString([IO.File]::ReadAllBytes($fp)).Replace('__SRC__', "RosterCustom$slot")
  [IO.File]::WriteAllBytes($fp, $enc.GetBytes($s))
}
Write-Host "Installed as Custom Roster $n. Start the game and load it from Custom Rosters."
'''
_INSTALL_TXT = r'''NHL 24 PC - __TITLE__
================================
A full custom roster. Close the game first.

Quick way: double-click install-roster.bat, enter your game folder, pick which Custom Roster slot (1-10) to install into.
An existing roster in that slot is backed up first (savedata\RosterBackups).

By hand: copy the 'slot' folder to  <game>\user\home\1000\savedata\CUSA37933\RosterCustomN  (N = 0-9, slot number = roster number - 1)
and change the text __SRC__ to RosterCustomN inside the INDEX and NAME files (a text editor that keeps the file bytes, not Notepad).
'''

def export_package(m, title=''):
    """The saved slot of the open roster as an easy-to-share zip: the slot files + an installer that asks for the game folder and a free
    Custom Roster slot. Only what is on disk is packed, so unsaved edits must be saved first. -> (filename, zip bytes)"""
    import zipfile, datetime, re
    if m.edited: raise ValueError('There are unsaved edits. Save first, then export: the package contains what is saved.')
    src = os.path.join(model.SAVES, m.slot)
    if not os.path.isfile(os.path.join(src, 'DATA')): raise ValueError('slot not found on disk: ' + m.slot)
    today = datetime.date.today().isoformat()
    t = re.sub(r'[^A-Za-z0-9 _.-]+', '', title or '').strip().replace(' ', '-'); t = re.sub('-+', '-', t)
    name = 'NHL24-Roster-' + today + ('-' + t if t else '')
    label = (title.strip() + ' ' if title.strip() else 'Roster ') + today
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(src):
            for f in files:
                if f.startswith('.') or '.bak' in f or f.endswith('.dds') or f.endswith('.tmp') or f == 'config.json':
                    continue
                full = os.path.join(root, f); rel = os.path.relpath(full, src).replace(os.sep, '/')
                z.write(full, name + '/slot/' + rel)
        z.writestr(name + '/install-roster.ps1', '\ufeff' + _INSTALL_PS1.replace('__SRC__', m.slot).replace('__TITLE__', label).replace('\n', '\r\n'))
        z.writestr(name + '/install-roster.bat', '@echo off\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-roster.ps1"\r\npause\r\n')
        z.writestr(name + '/INSTALL.txt', _INSTALL_TXT.replace('__SRC__', m.slot).replace('__TITLE__', label).replace('\n', '\r\n'))
    return name + '.zip', buf.getvalue()


# ---------------------------------------------------------------------------
# Roster patch export / import (issue #26, plan item 26)
#
# A .nhlpatch.json carries the changes the user made since load (or the last
# save) - card edits, new players, releases - identified by a stable key
# (name + birth year, team as a soft hint) and containing NO database rows,
# offsets, portraits or ratings copied from EA: only the fields the user
# actually changed (read from the #23 journal) plus the players they created.
# A patch made on one save applies to another save with the same players and
# reports a conflict otherwise.
#
# Deliberately NOT in a patch: line sets (entangled with the still-blocked
# line-slot work, #10/#11/#13) and team moves (a roster-row bookkeeping
# operation). Both stay in the tool itself; export reports them as skipped.

PATCH_FORMAT = 'nhlpatch/1'


def _key(m, i):
    first, last = m.names[i]
    return (first.lower(), last.lower(), m.detail(i)['bio']['birth_year'])


def _ch_from_fields(m, entry, player_i):
    """Group a journal entry's rating-table notes into the ch dict model.edit()
    understands ({ovr, role, pot, attrs, xf}). P-row (moves) and roster (lines)
    notes are ignored - a patch record is a card edit, a create or a release.
    Only the card fields the user changed are returned; hidden ratings (which
    follow the card delta) are left for the target's edit() to re-derive."""
    rating = {m.sk.T.tag: 'S', m.G.tag: 'G'}
    kind = next((rating[f['table']] for f in entry['fields'] if f['table'] in rating), None)
    if kind is None:
        return {}
    cols = eaattr.GOALIE if kind == 'G' else eaattr.SKATER
    tag2name = {c: k for k, c in cols.items()}
    hidden = set(eaattr.GOALIE_HIDDEN if kind == 'G' else eaattr.SKATER_HIDDEN)
    ch = {'attrs': {}, 'xf': None}
    for f in entry['fields']:
        if rating.get(f['table']) != kind:
            continue
        t = f['field']
        if t in hidden:
            continue
        if t == 'hFLF':
            ch['ovr'] = int(f['new'])
        elif t == 'QoMA':
            ch['role'] = int(f['new'])
        elif t == 'mBef':
            ch['pot'] = model.pot_tag(f['new'])
        elif t == 'JGFa':
            # any X-Factor touch means the user re-set the abilities: carry the
            # player's full current set (gold + silver), not just the changed slots
            ch['xf'] = m.detail(player_i)['xf']
        elif t in tag2name:
            ch['attrs'][tag2name[t]] = int(f['new'])
    for k in ('attrs', 'xf'):
        if not ch[k]:
            del ch[k]
    return ch


def _create_spec(m, i):
    """Rebuild the create() / create_free_agent() spec from a created player's
    card, so the same player can be re-created on another save."""
    d = m.d
    first, last = m.names[i]
    s = m.summary(i); det = m.detail(i); bio = det['bio']
    spec = {'first': first, 'last': last, 'pos': model.POS.get(d.player_get(i, 'gkKW'), 'C'),
            'dob': '%d-01-01' % bio['birth_year'], 'number': bio['number'],
            'ovr': s['ovr'], 'role': s['role'], 'pot': s['pot']}
    yw = d.player_get(i, 'YKzW')
    if yw != 255:
        spec.update({'draft_year': yw + 1900, 'draft_pick': bio['draft_pick'], 'draft_round': bio['draft_round']})
        dt = d.player_get(i, 'vgWu')
        if 1 <= dt <= 32:
            spec['draft_team'] = sync.TEAM_NAME.get(dt - 1)
    return spec


def _released_player(m, entry):
    """The player a release entry took off the roster: the P-row note whose dXSB
    went to 0. The player who took the row keeps a non-zero dXSB, so only the
    released one matches."""
    d = m.d
    for f in entry['fields']:
        if f['table'] == 'ubPc' and f['field'] == 'dXSB' and int(f['new']) == 0:
            return f['row']
    return None


def export_patch(m):
    """The .nhlpatch.json for the open roster: card edits, new players and
    releases from the journal. Line sets and team moves are reported as skipped,
    not exported."""
    if m is None:
        raise ValueError('load a roster first')
    bykey = {}; order = []; skipped_lines = []; skipped_moves = []
    for e in m.journal.entries:
        kind = (e.get('kind') or '').lower()
        if kind == 'lines' or kind.startswith('lines '):
            if e.get('label'):
                skipped_lines.append(e['label'])
            continue
        if kind == 'release':
            rel = _released_player(m, e)
            if rel is None:
                continue
            k = _key(m, rel)
            if k in bykey:
                continue
            bykey[k] = {'op': 'release', 'name': {'first': m.names[rel][0], 'last': m.names[rel][1]},
                        'birth_year': k[2], 'team': m.team_tri(rel) or None}
            order.append(k)
            continue
        players = e.get('players', [])
        if not players:
            continue
        head = players[0]
        if kind == 'create':
            k = _key(m, head)
            if k in bykey:
                continue
            bykey[k] = {'op': 'create', 'name': {'first': m.names[head][0], 'last': m.names[head][1]},
                        'birth_year': k[2], 'team': m.team_tri(head) or None, 'spec': _create_spec(m, head)}
            order.append(k)
            continue
        # an edit (or any other kind that touched card fields)
        ch = _ch_from_fields(m, e, head)
        if not ch:
            if e.get('label'):
                skipped_moves.append(e['label'])
            continue
        k = _key(m, head)
        rec = bykey.get(k)
        if rec is None:
            rec = {'op': 'edit', 'name': {'first': m.names[head][0], 'last': m.names[head][1]},
                   'birth_year': k[2], 'team': m.team_tri(head) or None, 'changes': {}}
            bykey[k] = rec; order.append(k)
        for field in ('ovr', 'role', 'pot'):
            if field in ch:
                rec['changes'][field] = ch[field]
        for a, v in ch.get('attrs', {}).items():
            rec['changes'].setdefault('attrs', {})[a] = v
        if 'xf' in ch:
            rec['changes']['xf'] = ch['xf']
        if not rec['changes'].get('attrs'):
            rec['changes'].pop('attrs', None)
    skipped = {}
    if skipped_lines:
        skipped['lines'] = skipped_lines
    if skipped_moves:
        skipped['moves'] = skipped_moves
    return {'format': PATCH_FORMAT, 'created': time.strftime('%Y-%m-%d %H:%M:%S'),
            'source': {'save': m.slot, 'label': model.slot_label(m.slot)},
            'players': [bykey[k] for k in order], 'lines': None, **({'skipped': skipped} if skipped else {})}


def _validate_patch(patch):
    """Normalise a .nhlpatch.json (a dict with a 'players' list, or a bare list
    of records) into a list of record dicts. Raises ValueError on a bad format."""
    if isinstance(patch, str):
        patch = json.loads(patch)
    if isinstance(patch, dict):
        if patch.get('format') not in (None, PATCH_FORMAT):
            raise ValueError('unknown patch format %r (this tool writes %s)' % (patch.get('format'), PATCH_FORMAT))
        recs = patch.get('players')
    else:
        recs = patch
    if not isinstance(recs, list):
        raise ValueError('a patch is a list of player records (or an object with a "players" list)')
    out = []
    for i, r in enumerate(recs):
        if not isinstance(r, dict) or r.get('op') not in ('edit', 'create', 'release') or not r.get('name'):
            raise ValueError('record %d is not a valid edit / create / release record' % i)
        nm = r['name']
        if not nm.get('first') or not nm.get('last'):
            raise ValueError('record %d is missing a first or last name' % i)
        out.append(r)
    return out


def _find(m, first, last, birth_year):
    """Players on this save whose name matches and (if a birth year is given)
    whose year matches too."""
    first = first.lower(); last = last.lower()
    out = []
    for i in range(m.d.P.n):
        f, l = m.names[i]
        if not l and not f:
            continue
        if f.lower() != first or l.lower() != last:
            continue
        if birth_year and m.d.player_get(i, 'qFnd') + 1900 != birth_year:
            continue
        out.append(i)
    return out


def _summ(m, i):
    s = m.summary(i)
    return {'name': _label(m, i), 'team': s['team'] or 'FA', 'pos': s['pos'], 'ovr': s.get('ovr')}


def _on_nhl_roster(m, i):
    """True when the player holds a roster row on an NHL team (the precondition
    release() needs to hand the row to a spare free agent)."""
    d = m.d
    if not 1 <= d.player_get(i, 'dXSB') <= 32:
        return False
    return any(d.get(d.E, d.ef, r, 'toWX') > 0 for r in d.roster_row(i))


def _resolve(m, patch):
    """Match each patch record against this save. Returns one entry per record:
    the record plus status (ok | conflict), reason, warnings and the matched
    player (target for apply). Nothing is written."""
    out = []
    for r in _validate_patch(patch):
        nm = (r['name']['first'], r['name']['last'])
        cands = _find(m, nm[0], nm[1], r.get('birth_year'))
        base = {'record': r, 'name': _label_by_name(nm)}
        if r['op'] == 'create':
            if cands:
                base.update(status='conflict', reason='a player named %s already exists on this save' % nm[1],
                            matches=[_summ(m, i) for i in cands])
            else:
                base.update(status='ok', reason='will be created as a free agent')
        elif not cands:
            base.update(status='conflict', reason='player not found on this save')
        elif len(cands) > 1:
            base.update(status='conflict', reason='%d players match that name' % len(cands),
                        matches=[_summ(m, i) for i in cands])
        else:
            i = cands[0]
            if r['op'] == 'release' and not _on_nhl_roster(m, i):
                base.update(status='conflict', reason='not on an NHL roster here (nothing to release)', match=_summ(m, i))
            else:
                warn = []
                if r.get('team') and m.team_tri(i) and r['team'] != m.team_tri(i):
                    warn.append('on %s here (the patch said %s)' % (m.team_tri(i), r['team']))
                base.update(status='ok', match=_summ(m, i), target=i, warnings=warn)
        out.append(base)
    return out


def _label_by_name(nm):
    return (nm[0] + ' ' + nm[1]).strip()


def _jop(m, kind, fn, players=None, label=None):
    """Run one patch apply as a single journal entry, like the server's jop. The
    entry is committed even if the operation fails partway (the DB may already
    have changed then); the exception is re-raised for the caller to record."""
    m.d.journal.begin(kind, label)
    try:
        out = fn()
    except Exception as e:
        m.d.journal.commit(label=(label or kind) + ' - failed: ' + str(e), players=players)
        raise
    lab = label
    if isinstance(out, tuple) and out and isinstance(out[-1], str):
        lab = out[-1]
    m.d.journal.commit(label=lab, players=players)
    return out


def preview_patch(m, patch):
    """What applying `patch` to this save would do, per record - no writes."""
    res = _resolve(m, patch)
    return {'format': PATCH_FORMAT,
            'ok': sum(1 for r in res if r['status'] == 'ok'),
            'conflicts': sum(1 for r in res if r['status'] == 'conflict'),
            'records': [{k: v for k, v in r.items() if k != 'target'} for r in res]}


def apply_patch(m, patch):
    """Apply the records that preview/resolve marked ok to the open roster: edit via
    m.edit, release via release(), create via create_free_agent() - each as its own
    journal entry, so the whole import is one reviewable set of pending changes.
    Like every other op here, nothing is written to disk until the user Saves
    (which makes the backup). Conflicting records are reported, not applied.
    Returns {applied, skipped, message}."""
    res = _resolve(m, patch)
    applied = []; skipped = []
    for r in res:
        rec = r['record']
        if r['status'] != 'ok':
            skipped.append({'name': r['name'], 'reason': r.get('reason', 'conflict')})
            continue
        try:
            if rec['op'] == 'edit':
                ch = dict(rec.get('changes') or {})
                if not ch:
                    skipped.append({'name': r['name'], 'reason': 'no changes to apply'})
                    continue
                _jop(m, 'edit', lambda: m.edit(r['target'], ch), players=[r['target']], label='patch: ' + r['name'])
                applied.append({'name': r['name'], 'op': 'edit'})
            elif rec['op'] == 'release':
                _jop(m, 'release', lambda: release(m, r['target']), players=[r['target']], label='patch: %s released' % r['name'])
                applied.append({'name': r['name'], 'op': 'release'})
            else:  # create
                spec = dict(rec.get('spec') or {})
                spec.pop('replace_id', None)
                _jop(m, 'create', lambda: create_free_agent(m, spec), label='patch: %s created' % r['name'])
                applied.append({'name': r['name'], 'op': 'create'})
        except Exception as e:
            skipped.append({'name': r['name'], 'reason': str(e)})
    if applied:
        message = '%d change(s) applied to the open roster, %d skipped. Nothing is written until you Save (a backup is made first).' % (len(applied), len(skipped))
    elif skipped:
        message = 'Nothing applied: ' + '; '.join(s['reason'] for s in skipped[:3])
    else:
        message = 'The patch had no records.'
    return {'applied': applied, 'skipped': skipped, 'message': message}
