"""Player create / release / auto-fix / park and CSV export-import (issue #3: moved from ops.py)."""
import io, csv
import sync, lineup, eaattr, model
from .common import G_, _label, _mark, _team_of, _nk, _spare_fas, _lowest_rating
from .lines import lines_state, set_lines
from .sync_ops import _ahl, real_rosters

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


# ---------------- CSV
def _xf_names():
    sk = {_nk(v): int(k) for k, v in eaattr.XF_CODES.items()}; gk = {_nk(v): int(k) for k, v in eaattr.GK_CODES.items()}
    return sk, gk

def export_csv(m):
    cat = model.xf_catalog(); out = io.StringIO(); w = csv.writer(out)
    hdr = ['id', 'first', 'last', 'team', 'parent', 'club', 'level', 'pos', 'age', 'ovr', 'role', 'role_name', 'pot', 'shotBias', 'gold'] + ['silver%d' % k for k in range(1, 6)]
    hdr += ['attr:' + a for a in model.SKATER_ATTRS] + ['gattr:' + a for a in model.GOALIE_ATTRS]
    w.writerow(hdr)
    for i in range(m.d.P.n):
        f, l = m.names[i]
        if not l: continue
        try: s = m.detail(i)
        except ValueError: continue
        kind = 'goalie' if s['pos'] == 'G' else 'skater'
        row = [i, f, l, s['team'], s.get('parent', ''), s.get('club', ''), m.level(i), s['pos'], s['age'], s['ovr'], s['role'], s['role_name'], s['pot'], s.get('shotBias', ''), cat[kind].get(s['xf']['gold'], '') if s['xf']['gold'] else '']
        sil = [cat[kind].get(c, str(c)) for c in s['xf']['silver']]; row += sil + [''] * (5 - len(sil))
        a = s['attrs']; row += [a.get(k, '') if s['pos'] != 'G' else '' for k in model.SKATER_ATTRS] + [a.get(k, '') if s['pos'] == 'G' else '' for k in model.GOALIE_ATTRS]
        w.writerow(row)
    return out.getvalue()

def import_csv(m, text, apply=False):
    """Preview (apply=False) or apply the edits in a CSV made by export_csv. Editable columns: ovr, role, pot, shotBias (skaters), gold, silver1-5, attr:*/gattr:*.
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
            if (row.get('shotBias') or '').strip() and int(row['shotBias']) != s.get('shotBias'): ch['shotBias'] = int(row['shotBias'])      # absent in older CSVs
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


# ---------------- release / auto-fix / park
def release(m, i):
    """Player becomes a free agent. A spare free agent of the same position group (nearest overall) takes his roster row so no row is left empty."""
    tm, t = _team_of(m, i); d = m.d; g = G_(m.summary(i)['pos'])
    spares = _spare_fas(m, g, m.summary(i).get('ovr', 60))
    if not spares: raise ValueError('no spare free agent of that position is available to take his roster row')
    x = spares[0]
    par = d.player_get(i, 'dbBW') if t > 32 else None
    lineup.remap_in(tm, x, i, parent=par)
    _mark(m, [x, i], 'Release', f'{_label(m, i)} released, {_label(m, x)} takes the row')
    m.sidx_structural()   # issue #34: i becomes a free agent, x changes team
    return f'{_label(m, i)} is now a free agent. {_label(m, x)} (a spare free agent, {m.summary(x).get("pos")} {m.summary(x).get("ovr")}) took the roster row.'

def retire(m, i):
    """Issue #122: retire a player. The game has no retirement, so he becomes a free agent (the move engine's release: a spare
    takes his roster row) and gets the lowest overall so the game does not sign him again. A player who is a free agent
    already only gets the rating. The rating is set only after the release went through: a refused release raises first."""
    from .transfers import move_to    # local: transfers imports this package's players module
    if m.d.player_get(i, 'dXSB') == 0:
        return '%s is a free agent already.%s' % (_label(m, i), _lowest_rating(m, i))
    return move_to(m, i, 0) + _lowest_rating(m, i)

def autofix(m, tri=None):
    """Re-deal the default lines on one team or on every team with line/roster issues."""
    if tri:
        done, failed = [], []
        before = bytes(m.d.db)
        try:
            ls = lines_state(m, tri)['default']
            set_lines(m, tri, ls['F'], ls['D'], ls['G'])
            done.append(tri)
        except Exception as e:
            failed.append(f'{tri}: {e}')
        if done and bytes(m.d.db) == before:
            return {'fixed': [], 'failed': [], 'unchanged': True,
                    'message': f"{tri}'s lines are already in order, so nothing was changed."}
        return {'fixed': done, 'failed': failed,
                'message': (f'Lines re-dealt on {tri}.' if done else
                            f"Couldn't fix the lines of {tri}, so nothing was changed: " + '; '.join(f.split(': ', 1)[1] for f in failed))}
    from .linescheck import lines_repair_all
    r = lines_repair_all(m, 'nhl')
    done = list(r.get('fixed', []))
    failed = list(r.get('failed', []))
    for t in m.teams():
        if not t['ok'] and t['team'] not in done:
            try:
                ls = lines_state(m, t['team'])['default']
                set_lines(m, t['team'], ls['F'], ls['D'], ls['G'])
                done.append(t['team'])
            except Exception as e:
                failed.append(f"{t['team']}: {e}")
    return {'fixed': done, 'failed': failed,
            'message': (f'Lines re-dealt on {", ".join(done)}.' if done else ('No team could be fixed.' if failed else 'Nothing to fix.')) +
                       (" Couldn't fix (left unchanged): " + '; '.join(failed) if failed else '')}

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
