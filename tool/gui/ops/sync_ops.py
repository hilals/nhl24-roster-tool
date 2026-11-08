"""Real-NHL-roster check, create-missing, DFO sync and the saved API snapshot (issue #3: moved from ops.py)."""
import os, time, shutil
import sync, eaattr
from .common import TOOL, G_, _label, _has_row
from .lines import lines_state, set_lines
from .transfers import trade, replace, _bump_in

_ctx = {}
def _ahl(m):
    k = id(m)
    if k not in _ctx:
        import ahl_apply
        A = ahl_apply.Ahl(m); ahl_apply.Ahl.realset = {i for pl in A.plan().values() for i, _ in pl if i is not None}
        _ctx.clear(); _ctx[k] = A
    return _ctx[k]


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
    from .players import create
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
