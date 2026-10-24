"""Structural + bulk operations for the roster GUI (Stage 2.2 trade / 2.3 replace + create / 2.4 lines / 3.2 CSV / real-roster check).
All of them work on the open Model in memory (like edits); nothing is written until Save. Discard reloads the slot from disk."""
import os, sys, io, csv, collections
TOOL = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, TOOL); sys.path.insert(0, os.path.join(TOOL, '..', 'data'))
import sync, lineup, eaattr, model
G_ = lineup.group

def _label(m, i): return '%s %s' % m.names[i]
def _mark(m, ids, who, what):
    m.edited.update(ids); m.log.append((ids[0], who, what)); m.d._maps = None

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
    return newp, f'{first} {last} created (#{num}); {_label(m, out)} is now a free agent.'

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
    return {'team': tri, 'players': [{'id': s['id'], 'name': s['first'] + ' ' + s['last'], 'pos': s['pos'], 'ovr': s.get('ovr'), 'group': s['group'], 'dressed': s['dressed']} for s in players],
            'default': {'F': Fo, 'D': Do, 'G': Go}, 'issues': issues}

def set_lines(m, tri, F, D, G):
    if any(x is None for x in list(F) + list(D) + list(G)): raise ValueError('not enough players with an NHL roster row to fill 12 forwards, 6 defencemen and 2 goalies (this team has too few rows)')
    F, D, G = [int(x) for x in F], [int(x) for x in D], [int(x) for x in G]
    if len(F) != 12 or len(D) != 6 or len(G) != 2 or len(set(F + D + G)) != 20: raise ValueError('pick 12 different forwards, 6 defencemen and 2 goalies')
    for ids, grp in ((F, 'F'), (D, 'D'), (G, 'G')):
        for i in ids:
            if G_(m.summary(i)['pos']) != grp: raise ValueError(_label(m, i) + ' is in the wrong group')
    lineup.set_lineup(m, tri, F, D, G, log=lambda s: None)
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

def realcheck(m):
    """Real NHL rosters (data/api32.txt) vs the open roster: who is not on his real NHL team."""
    import nhlapi
    from dfo_match import Matcher
    api = nhlapi.load_cache(os.path.join(TOOL, '..', 'data', 'api32.txt')); mt = Matcher(m); d = m.d; out = []; n = 0
    for tri, pl in api.items():
        for rec in pl:
            n += 1; i = mt.find(rec[1] + ' ' + rec[2], 'G' if rec[4] == 'G' else ('D' if rec[4] == 'D' else 'F'), tri)
            if i is None: out.append({'team': tri, 'name': rec[1] + ' ' + rec[2], 'where': 'not in the game'}); continue
            if d.player_get(i, 'dXSB') != sync.TRI_TEAM0[tri] + 1:
                s = m.summary(i); out.append({'team': tri, 'id': i, 'name': rec[1] + ' ' + rec[2], 'where': (s['team'] or s.get('club') or 'free agent') + (' (parent %s)' % s['parent'] if s.get('parent') else '')})
    return {'checked': n, 'not_on_team': out}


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

def park(m, apply=False):
    """Real NHL players who are not on their NHL team move to the AHL affiliate with the NHL club as parent (same logic as tool/roster_review.py)."""
    import roster_review
    log = []
    moved, pf = roster_review.run(m, not apply, lambda *a: log.append(' '.join(str(x) for x in a)))
    return {'moved': moved, 'parent_fixes': pf, 'log': [l for l in log if not l.startswith('affiliates')], 'applied': bool(apply)}


# ---------------- player portraits (user/portrait_override/<wBIz>.dds, read by the patched emulator)
import base64, shutil, time
GAME = os.path.abspath(os.path.join(TOOL, '..', '..'))
PORT_DIR = os.path.join(GAME, 'user', 'portrait_override')

def _pid(m, i): return int(m.d.player_get(int(i), 'wBIz'))

def portrait_info(m, i):
    w = _pid(m, i); f = os.path.join(PORT_DIR, f'{w}.dds'); src = os.path.join(PORT_DIR, 'src', f'{w}.png')
    return {'pid': w, 'has': os.path.isfile(f), 'preview': os.path.isfile(src), 'dir_ok': os.path.isdir(PORT_DIR), 'dir': PORT_DIR}

def portrait_png(m, i):
    p = os.path.join(PORT_DIR, 'src', f'{_pid(m, i)}.png')
    if not os.path.isfile(p): raise ValueError('no preview stored')
    return open(p, 'rb').read()

def _backup_portrait(w):
    f = os.path.join(PORT_DIR, f'{w}.dds')
    if os.path.isfile(f):
        os.makedirs(os.path.join(PORT_DIR, 'backup'), exist_ok=True)
        shutil.move(f, os.path.join(PORT_DIR, 'backup', f'{w}_{time.strftime("%Y%m%d_%H%M%S")}.dds'))

def portrait_set(m, i, dds_b64, png_b64=None):
    data = base64.b64decode(dds_b64); w = _pid(m, i)
    import struct
    if len(data) != 233392 or data[:4] != b'DDS ' or data[84:88] != b'DXT5' or struct.unpack('<II', data[12:20]) != (340, 512) or struct.unpack('<I', data[28:32])[0] != 10:
        raise ValueError('not a 512x340 DXT5 .dds with 10 mip levels')
    os.makedirs(PORT_DIR, exist_ok=True); _backup_portrait(w)
    open(os.path.join(PORT_DIR, f'{w}.dds'), 'wb').write(data)
    if png_b64:
        os.makedirs(os.path.join(PORT_DIR, 'src'), exist_ok=True); open(os.path.join(PORT_DIR, 'src', f'{w}.png'), 'wb').write(base64.b64decode(png_b64))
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
        return f'Portrait saved for {_label(m, p)} (id {w}). Note: player flags updated; save the roster and restart the game.'
    return f'Portrait saved for {_label(m, int(i))} (id {w}). Restart the game to see it.'

def portrait_remove(m, i):
    w = _pid(m, i)
    if not os.path.isfile(os.path.join(PORT_DIR, f'{w}.dds')): raise ValueError('he has no custom portrait')
    _backup_portrait(w)
    return f'Portrait removed for {_label(m, int(i))}. Restart the game.'
