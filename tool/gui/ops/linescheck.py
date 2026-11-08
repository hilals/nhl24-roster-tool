"""League-wide lines check and per-team repair (issue #11, plan item 11).

lines_check(league_key) scans every team of a league in one pass and lists,
per team, the line problems the tool can see from the roster rows: a
missing goalie on the lines, too few / too many dressed players against
the league's roster rules (issue #12), players on lines who are no longer
on the team or dress undressed, the same player in two or more line slots
(the same rule the #10 lines editor checks before it saves), empty roster
rows, slot columns not in a readable state, and team players without a
roster row. Rule-less leagues (classic, national, chel, circuit,
circuit_9, unknown) run only the info checks: no dressed-count problems
are reported and no team offers an auto-repair.

lines_repair_preview / lines_repair fix one team with the #10 ovr/position
auto-fill (12 forwards / 6 defencemen / 2 goalies, best overall first):
the preview shows the current lines, the lines the repair would set and
the problems they fix; the apply writes them through the same set_lines
path the lines editor uses, so its pre-save checks (counts, duplicates,
position groups, the post-write slot-column check) run as well. In the
server context the write is one journal entry (issue #23); a caller
without a journal gets an in-memory backup of the save bytes in the
result instead.
"""
import lineup
import leagues
import slotmap
from .lines import lines_state, set_lines, resolve_team

#: issue kinds a lines re-deal can fix (the rest are info only)
REPAIRABLE = ('missing_goalie', 'dressed_skaters', 'dressed_goalies',
              'left_team', 'undressed', 'duplicate')

def _issue(kind, message):
    return {'kind': kind, 'message': message}

def _name(m, i):
    s = m.summary(i)
    return s['first'] + ' ' + s['last']

def _scan(d, band0):
    """One pass over the save: (players_by_team, rows_by_team) for the team
    blocks in `band0` (team0 values). Each row entry is
    (row index, occupant player id or None, dressed bit, {slot tag: 0|1}) -
    the whole eGlu record is read once as one integer and every column is
    shifted out of it, which keeps a full-league scan well under the 10 s
    budget (issue #11). ZBac maps a roster-row key (vfEq) to a player
    (ykFq); the first ZBac row for a key wins, like the maps the line
    code builds."""
    E = d.E; ef = d.ef
    L = d.L
    k2w = {}
    for z in range(L.n):
        k2w.setdefault(d.get(L, d.lf, z, 'vfEq'), d.get(L, d.lf, z, 'ykFq'))
    w2p = {d.player_get(i, 'wBIz'): i for i in range(d.P.n)}
    players_by = {}
    for i in range(d.P.n):
        t = d.player_get(i, 'dXSB')
        if t - 1 in band0:
            players_by.setdefault(t - 1, []).append(i)
    on = [f[0] for f in E.fields if f[3] == 1][66]
    spec = {t: (ef[t][2], ef[t][3]) for t in lineup.ALL_TAGS}
    spec[on] = (ef[on][2], 1)
    dxb, towx, xswt = ef['dXSB'][2], ef['toWX'][2], ef['XSWT'][2]
    dxw, towxw, xswtw = ef['dXSB'][3], ef['toWX'][3], ef['XSWT'][3]
    rows_by = {}
    db, recs = d.db, E.rs
    for r in range(E.n):
        base = E.rec0 + r * recs
        rec = int.from_bytes(db[base:base + recs], 'little')
        t = (rec >> dxb) & ((1 << dxw) - 1)
        if t not in band0:
            continue
        if not ((rec >> towx) & ((1 << towxw) - 1)):
            continue
        k = (rec >> xswt) & ((1 << xswtw) - 1)
        occ = w2p.get(k2w.get(k)) if k else None
        flags = {tg: (rec >> fo) & ((1 << w) - 1) for tg, (fo, w) in spec.items()}
        rows_by.setdefault(t, []).append((r, occ, flags[on], flags))
    return players_by, rows_by

def _check_team(m, t0, rules, players, rows):
    """One team's line problems: (issues, repair_offered). `rules` = the
    league's RosterRules, or None for a rule-less league (the rule checks
    are skipped and no auto-repair is ever offered). When the slot columns
    are not in a readable state the slot-based checks are skipped: their
    answers would be noise on a broken layout."""
    d = m.d
    hidden = set(slotmap.OTHER_TAGS)
    held = {}
    for r, occ, dressed, flags in rows:
        for tg, v in flags.items():
            if v:
                held[tg] = held.get(tg, 0) + 1
    # same rule as lineup.bad_columns: a visible column must be held by exactly
    # one row (zero holders counts as unreadable); the hidden OTHER_TAGS may be
    # held by nobody but not by several rows.
    bad = {b: held.get(b, 0) for b in lineup.ALL_TAGS
           if held.get(b, 0) != 1 and not (b in hidden and b not in held)}
    issues = []
    if bad:
        names = ', '.join('%s (held by nobody)' % b if n == 0 else '%s (held by %d players)' % (b, n)
                          for b, n in sorted(bad.items()))
        issues.append(_issue('unreadable', 'these slot columns are not held by exactly one roster row: ' + names))
    else:
        # readable layout: every even-strength slot column is held by exactly one row
        left, undr, slots_of = {}, {}, {}
        dressed_g = False
        for r, occ, dressed, flags in rows:
            for tg in lineup.F_TAGS + lineup.D_TAGS + list(lineup.G_TAGS):
                if not flags[tg]:
                    continue
                if occ is None:
                    continue
                if d.player_get(occ, 'dXSB') != t0 + 1:
                    left.setdefault(occ, _name(m, occ))
                elif not dressed:
                    undr.setdefault(occ, _name(m, occ))
                else:
                    slots_of[occ] = slots_of.get(occ, 0) + 1
                    if tg in lineup.G_TAGS:
                        dressed_g = True
        if left:
            issues.append(_issue('left_team', 'on the lines but no longer on the team: ' + ', '.join(left.values())))
        if undr:
            issues.append(_issue('undressed', 'on a line but does not dress: ' + ', '.join(undr.values())))
        dups = sorted(i for i, c in slots_of.items() if c > 1)
        if dups:
            issues.append(_issue('duplicate', 'the same player is in two or more line slots: ' +
                                 ', '.join(_name(m, i) for i in dups)))
        rowed = {occ for r, occ, dressed, flags in rows if occ is not None and d.player_get(occ, 'dXSB') == t0 + 1}
        goalies = [i for i in players if i in rowed and m.summary(i)['pos'] == 'G']
        if goalies and not dressed_g:
            g = ', '.join(_name(m, i) for i in goalies)
            issues.append(_issue('missing_goalie', 'no goalie on the lines (goalies on the roster: ' + g + ')'))
    if rules is not None:
        # the one-bit index 66 stays meaningful even on an unreadable layout
        dsk = dg = 0
        seen = set()
        for r, occ, dressed, flags in rows:
            if not dressed or occ is None or occ in seen:
                continue
            if d.player_get(occ, 'dXSB') != t0 + 1:
                continue
            seen.add(occ)
            if m.summary(occ)['pos'] == 'G':
                dg += 1
            else:
                dsk += 1
        if rules.dressed_skaters is not None and dsk != rules.dressed_skaters:
            issues.append(_issue('dressed_skaters', _rule_msg(rules, dsk, rules.dressed_skaters, 'skaters')))
        if rules.dressed_goalies is not None and dg != rules.dressed_goalies:
            issues.append(_issue('dressed_goalies', _rule_msg(rules, dg, rules.dressed_goalies, 'goalies')))
        rowed = {occ for r, occ, dressed, flags in rows if occ is not None and d.player_get(occ, 'dXSB') == t0 + 1}
        norow = [i for i in players if i not in rowed]
        if norow:
            what = 'an NHL roster row' if rules is leagues.NHL_ROSTER_RULES else 'a roster row'
            issues.append(_issue('norow', 'on the team but without %s (not dressable): ' % what +
                                 ', '.join(_name(m, i) for i in norow)))
        empty = sum(1 for r, occ, dressed, flags in rows if occ is None)
        if empty:
            issues.append(_issue('empty_rows', '%d empty roster row(s)' % empty))
    else:
        empty = sum(1 for r, occ, dressed, flags in rows if occ is None)
        if empty:
            issues.append(_issue('empty_rows', '%d empty roster row(s)' % empty))
    offered = rules is not None and not bad and any(i['kind'] in REPAIRABLE for i in issues)
    return issues, offered

def _rule_msg(rules, actual, wanted, word):
    if rules is leagues.NHL_ROSTER_RULES:
        return '%d %s dressed (should be %d)' % (actual, word, wanted)
    return '%d %s dressed (%s rule: should be %d)' % (actual, word, rules.name, wanted)

def lines_check(m, league_key):
    """Every team of `league_key` with line rows or players, and the
    problems found on it (issue #11). Rule-less leagues (classic, national,
    chel, circuit, circuit_9, unknown) get the info-only checks: no
    dressed-count problems are reported and no team offers a repair. A
    team number in the band with neither players nor rows cannot have
    lines, so it does not appear in the report."""
    if league_key not in leagues.LEAGUES:
        raise ValueError('unknown league key %r; known keys: %s' % (league_key, ', '.join(leagues.LEAGUES)))
    lg = leagues.LEAGUES[league_key]
    rules = lg.roster_rules
    band0 = set()
    for lo, hi in lg.team_numbers:
        band0.update(range(lo - 1, hi))
    players_by, rows_by = _scan(m.d, band0)
    out = []
    for t0 in sorted(set(players_by) | set(rows_by)):
        issues, offered = _check_team(m, t0, rules, players_by.get(t0, ()), rows_by.get(t0, ()))
        out.append({'team': str(t0 + 1), 'number': t0 + 1, 'name': m.club_name(t0 + 1),
                    'issues': issues, 'repair_offered': offered, 'ok': not issues})
    return {'league': league_key, 'league_name': lg.name, 'line_editable': rules is not None,
            'teams': out, 'teams_checked': len(out),
            'with_issues': sum(1 for t in out if t['issues'])}

def lines_repair_preview(m, team_id):
    """What lines_repair would do for one team, without writing anything:
    the current problems, the lines as they are now and as the auto-fill
    would set them (the same ovr/position guess the lines editor's
    Auto-fill button uses, issue #10). can_apply is false when the team
    cannot be re-dealt (too few players with rows) or has nothing the
    re-deal fixes."""
    t0, lg = resolve_team(team_id)     # read-only leagues are rejected up front
    chk = lines_check(m, lg.key)
    mine = next((t for t in chk['teams'] if t['number'] == t0 + 1), None)
    st = lines_state(m, team_id)       # players + default (the real lines) + auto guess
    auto = st['auto']
    after_ok = all(x is not None for x in auto['F'] + auto['D'] + auto['G'])
    issues = mine['issues'] if mine else []
    fixes = [i for i in issues if i['kind'] in REPAIRABLE]
    names, pos = {}, {}
    for p in st['players']:
        names[p['id']] = p['name']; pos[p['id']] = p['pos']
    return {'team': t0 + 1, 'name': st.get('name', m.club_name(t0 + 1)), 'league': lg.key,
            'before': st['default'], 'after': auto, 'names': names, 'positions': pos,
            'issues': issues, 'fixes': [i['message'] for i in fixes],
            'can_apply': after_ok and bool(fixes)}

def lines_repair(m, team_id):
    """Apply the auto-fill re-deal to one team (issue #11): the same
    ovr/position pick as the preview, written through the #10 set_lines
    path, so its pre-save checks (counts, duplicates, position groups, the
    post-write slot-column check) run before the change is kept. Without a
    journal (standalone callers) an in-memory backup of the save bytes is
    taken first and returned under 'backup'; server Models always carry
    one, and the server wraps the call in a journal entry (issue #23)."""
    t0, lg = resolve_team(team_id)
    st = lines_state(m, team_id)
    auto = st['auto']
    backup = None
    if m.d.journal is None:
        backup = bytes(m.d.db)
    msg = set_lines(m, team_id, auto['F'], auto['D'], auto['G'])
    return {'message': msg, 'backup': backup,
            'lines': {'F': [int(x) for x in auto['F']], 'D': [int(x) for x in auto['D']],
                      'G': [int(x) for x in auto['G']]}}
