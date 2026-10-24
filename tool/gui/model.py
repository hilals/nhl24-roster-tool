"""Editing model for the roster GUI: loads a save slot, exposes players as plain dicts, stages edits in memory, saves safely."""
import os, sys, shutil, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, TOOL)
import nhlsave, sync, eaattr, newplayers
from rostermod import DB
import verify_crc

ROOT = os.path.abspath(os.path.join(TOOL, '..'))          # ...\NHL 24\RosterTool
GAME = os.path.abspath(os.path.join(ROOT, '..'))          # ...\NHL 24
SAVES = os.path.join(GAME, 'user', 'home', '1000', 'savedata', 'CUSA37933')
BACKUPS = os.path.join(GAME, 'RosterBackups')
WRITABLE = ['RosterCustom4', 'RosterCustom5', 'RosterCustom6']      # slots the GUI may write to (game: Custom Roster 5/6/7)
PROTECTED = {'RosterCustom3': 'base roster saved by the game', 'RosterCustom7': 'your trades + lines roster',
             'RosterCustom8': 'original roster', 'RosterCustom9': 'old test'}

POS = {1: 'C', 2: 'LW', 3: 'RW', 4: 'LD', 5: 'RD', 6: 'G'}
SKATER_ATTRS = list(eaattr.SKATER)                 # 25 card attributes (names as in eaattr)
GOALIE_ATTRS = list(eaattr.GOALIE)                 # 19 goalie attributes
SKATER_SILVER = list(eaattr.XF_SILVER)             # 5 silver slots
GOALIE_SILVER = list(eaattr.XF_SILVER[:4])         # 4 silver slots (tPzs is not shown on goalie cards)
# Role words (under POTENTIAL on the card), read from in-game cards. Forwards and defencemen use different words.
ROLE_F = {0: 'Unknown', 1: 'Franchise', 2: 'Elite', 3: 'Top 6 F', 4: 'Top 9 F', 5: 'Bottom 6 F', 6: 'AHL Top 6 F', 7: 'AHL Bottom 6 F'}
ROLE_D = {0: 'Unknown', 1: 'Franchise', 2: 'Elite', 3: 'Top 4 D', 4: 'Top 6 D', 5: '7th D', 6: 'AHL Top 2 D'}   # D 2 'Elite' not yet seen in game
ROLE_G = {1: 'Franchise', 2: 'Elite', 3: 'Starter', 4: 'Fringe Starter', 5: 'Backup'}
def role_labels(kind, pos):
    return ROLE_G if kind == 'G' else (ROLE_D if pos in ('LD', 'RD') else ROLE_F)
GK_UNNAMED = {207: 'Goalie ability 207 (one of Butterfly Effect / No-Timer / Extra Padding / Adventurer)',
              208: 'Goalie ability 208 (one of Butterfly Effect / No-Timer / Extra Padding / Adventurer)',
              212: 'Goalie ability 212 (one of Butterfly Effect / No-Timer / Extra Padding / Adventurer)',
              213: 'Goalie ability 213 (one of Butterfly Effect / No-Timer / Extra Padding / Adventurer)'}

def xf_catalog():
    sk = {int(k): v for k, v in eaattr.XF_CODES.items()}
    gk = {int(k): v for k, v in eaattr.GK_CODES.items()}; gk.update(GK_UNNAMED)
    return {'skater': sk, 'goalie': gk}

def pot_tag(v): return 'HIGH' if v == 1 else ('MED' if 2 <= v <= 4 else 'LOW')
TAG_VALUE = {'HIGH': 1, 'MED': 3, 'LOW': 5}

def _nicknames():
    try:
        import json
        return json.load(open(os.path.join(ROOT, 'slot_names.json'), encoding='utf8'))
    except Exception: return {}

def slot_label(slot):
    try: base = 'Custom Roster %d' % (int(slot.replace('RosterCustom', '')) + 1)
    except Exception: return slot
    nick = _nicknames().get(slot)
    return f'{nick} ({base})' if nick else base

def list_slots():
    out = []
    if not os.path.isdir(SAVES): return out
    for n in sorted(os.listdir(SAVES)):
        if n.startswith('RosterCustom') and os.path.isfile(os.path.join(SAVES, n, 'DATA')):
            out.append({'slot': n, 'label': slot_label(n), 'writable': n in WRITABLE, 'note': PROTECTED.get(n, '')})
    return out

class Model:
    def __init__(self, slot):
        path = os.path.join(SAVES, slot)
        if not os.path.isfile(os.path.join(path, 'DATA')): raise ValueError('no such slot: ' + slot)
        self.slot = slot; self.r = nhlsave.Roster(path); self.d = DB(self.r.db)
        d = self.d
        self.sk = newplayers.Skaters(type('S', (), {'d': d})())
        self.G = d.tabs['mHuy']; self.gf = {x[0]: x for x in self.G.fields}
        self.gby = {}
        for i in range(self.G.rec_cnt): self.gby.setdefault(d.get(self.G, self.gf, i, 'wBIz'), i)
        self.snap = {}; self.edited = set(); self.log = []
        self.names = [(sync.fixm(d.first(i)), sync.fixm(d.last(i))) for i in range(d.P.n)]

    # ---- lookup
    def rows(self, i):
        w = self.d.player_get(i, 'wBIz')
        if w in self.gby: return 'G', self.gby[w]
        r = self.sk.byw.get(w)
        return ('S', r) if r is not None else (None, None)
    def table(self, kind):
        return (self.G, self.gf) if kind == 'G' else (self.sk.T, self.sk.f)
    def g(self, kind, r, col):
        T, f = self.table(kind); return self.d.get(T, f, r, col)
    def team_tri(self, i):
        t = self.d.player_get(i, 'dXSB')
        return sync.TEAM_NAME.get(t - 1, '') if 1 <= t <= 32 else ''
    def age(self, i): return 2026 - (self.d.player_get(i, 'qFnd') + 1900)
    def club_name(self, t):
        """name of any team (AHL / junior / Euro) by 1-based dXSB"""
        if not hasattr(self, '_tn'):
            import re
            self._tn = {}; db = self.d; K = db.tabs['kOtt']
            for k in range(K.n):
                m_ = re.findall(rb'[ -~]{3,}', bytes(db.db[K.rec0 + k * K.rs:K.rec0 + (k + 1) * K.rs]))
                self._tn[k] = m_[0].decode('latin1') if m_ else str(k)
        return self._tn.get(t - 1, '')
    def parent_tri(self, i):
        p = self.d.player_get(i, 'dbBW')
        return sync.TEAM_NAME.get(p - 1, '') if 1 <= p <= 32 else ''

    def summary(self, i):
        kind, r = self.rows(i)
        first, last = self.names[i]
        s = {'id': i, 'first': first, 'last': last, 'team': self.team_tri(i), 'age': self.age(i),
             'pos': POS.get(self.d.player_get(i, 'gkKW'), '?'), 'kind': kind, 'edited': i in self.edited}
        if not s['team']:
            s['parent'] = self.parent_tri(i); s['lvl'] = self.level(i); t_ = self.d.player_get(i, 'dXSB'); s['club'] = self.club_name(t_) if t_ else 'Free agent'
        if kind:
            s['ovr'] = self.g(kind, r, 'hFLF'); s['role'] = self.g(kind, r, 'QoMA'); s['pot'] = pot_tag(self.g(kind, r, 'mBef'))
            s['role_name'] = role_labels(kind, s['pos']).get(s['role'], 'Role %d' % s['role'])
        return s

    def level(self, i):
        t = self.d.player_get(i, 'dXSB')
        if 1 <= t <= 32: return 'nhl'
        if 37 <= t <= 68: return 'ahl'
        if t >= 69 and self.d.player_get(i, 'dbBW') and self.age(i) <= 29: return 'pros'
        return 'other'
    def search(self, q='', team='', pos='', nhl_only=True, limit=200, sort='ovr', desc=True, lvl=None):
        if lvl is None: lvl = 'nhl' if nhl_only else 'all'
        q = q.strip().lower(); out = []
        for i in range(self.d.P.n):
            first, last = self.names[i]
            if not last and not first: continue
            tri = self.team_tri(i); L_ = self.level(i)
            if lvl != 'all' and L_ != lvl: continue
            if team and tri != team and (L_ == 'nhl' or self.parent_tri(i) != team): continue
            if q and q not in (first + ' ' + last).lower(): continue
            s = self.summary(i)
            if not s['kind']: continue
            if pos and (s['pos'] != pos and not (pos == 'F' and s['pos'] in ('C', 'LW', 'RW')) and not (pos == 'D' and s['pos'] in ('LD', 'RD'))): continue
            out.append(s)
        POSO = {'C': 0, 'LW': 1, 'RW': 2, 'LD': 3, 'RD': 4, 'G': 5}; POTO = {'LOW': 0, 'MED': 1, 'HIGH': 2}   # ascending = low to high
        key = {'name': lambda s: (s['last'].lower(), s['first'].lower()), 'team': lambda s: (s['team'], s['last'].lower()),
               'pos': lambda s: (POSO.get(s['pos'], 9), -s.get('ovr', 0)), 'age': lambda s: (s['age'], -s.get('ovr', 0)),
               'role': lambda s: ((8 - s['role'] if s.get('role') else -1), s.get('ovr', 0)), 'pot': lambda s: (POTO.get(s.get('pot'), -1), s.get('ovr', 0)),
               'ovr': lambda s: (s.get('ovr', 0), s['last'].lower())}.get(sort) or (lambda s: (s.get('ovr', 0), s['last'].lower()))
        out.sort(key=key, reverse=bool(desc))
        return out[:limit], len(out)

    # ---- team view (read-only)
    def _roster_index(self):
        """-> (blocks {team0: [eGlu rows]}, occ {row: [player]}, norow {team0: [players on the team without an NHL roster row]}, on-flag column, slot columns)"""
        d = self.d; E = d.E
        bits = [f[0] for f in E.fields if f[3] == 1]; on = bits[66]
        blocks = {t: [] for t in range(32)}
        for r in range(E.n):
            t = d.get(E, d.ef, r, 'dXSB')
            if t < 32 and d.get(E, d.ef, r, 'toWX') > 0: blocks[t].append(r)
        occ = {}; norow = {t: [] for t in range(32)}
        for i in range(d.P.n):
            t = d.player_get(i, 'dXSB')
            if not 1 <= t <= 32: continue
            rs = [r for r in d.roster_row(i) if d.get(E, d.ef, r, 'toWX') > 0]
            if not rs: norow[t - 1].append(i)
            for r in rs: occ.setdefault(r, []).append(i)
        return blocks, occ, norow, on, [b for b in bits if b != on]

    def _team_state(self, t, idx):
        blocks, occ, norow, on, slots = idx; d = self.d; E = d.E
        players = []; empty = 0
        for r in blocks[t]:
            ps = occ.get(r) or []
            if not ps: empty += 1; continue
            for p in ps:
                s = self.summary(p)
                s['row'] = r; s['dressed'] = bool(d.get(E, d.ef, r, on))
                s['slots'] = sum(d.get(E, d.ef, r, b) for b in slots)
                s['group'] = 'G' if s['pos'] == 'G' else ('D' if s['pos'] in ('LD', 'RD') else 'F')
                players.append(s)
        dsk = sum(1 for s in players if s['dressed'] and s['group'] != 'G'); dg = sum(1 for s in players if s['dressed'] and s['group'] == 'G')
        issues = []
        if dsk != 18: issues.append(f'{dsk} skaters dressed (should be 18)')
        if dg != 2: issues.append(f'{dg} goalies dressed (should be 2)')
        if empty: issues.append(f'{empty} empty roster row(s)')
        nr = [self.summary(i) for i in norow[t]]
        if nr: issues.append('on the team but without an NHL roster row (not dressable): ' + ', '.join(x['first'] + ' ' + x['last'] for x in nr))
        return players, dsk, dg, issues, nr

    def teams(self):
        idx = self._roster_index(); out = []
        for t in range(32):
            players, dsk, dg, issues, nr = self._team_state(t, idx)
            out.append({'team': sync.TEAM_NAME[t], 'index': t, 'roster': len(players), 'dressed_skaters': dsk, 'dressed_goalies': dg,
                        'ok': not issues, 'issues': issues})
        return out

    def team(self, tri):
        t = sync.TRI_TEAM0[tri]; idx = self._roster_index()
        players, dsk, dg, issues, nr = self._team_state(t, idx)
        order = {'F': 0, 'D': 1, 'G': 2}
        players.sort(key=lambda s: (order[s['group']], not s['dressed'], -s.get('ovr', 0)))
        return {'team': tri, 'players': players, 'not_dressable': nr, 'dressed_skaters': dsk, 'dressed_goalies': dg, 'issues': issues}

    def detail(self, i):
        kind, r = self.rows(i)
        if not kind: raise ValueError('player has no rating row')
        d = self.d; s = self.summary(i)
        cols = eaattr.GOALIE if kind == 'G' else eaattr.SKATER
        s['attrs'] = {k: self.g(kind, r, c) for k, c in cols.items()}
        gold = self.g(kind, r, 'JGFa')
        sil = [self.g(kind, r, c) for c in (GOALIE_SILVER if kind == 'G' else SKATER_SILVER)]
        s['xf'] = {'gold': gold, 'silver': [c for c in sil if c]}
        s['xf_slots'] = {'silver': len(GOALIE_SILVER if kind == 'G' else SKATER_SILVER)}
        s['pot_raw'] = self.g(kind, r, 'mBef')
        s['role_labels'] = role_labels(kind, s['pos'])
        s['bio'] = {'number': d.player_get(i, 'sVRt'), 'birth_year': d.player_get(i, 'qFnd') + 1900,
                    'draft_year': d.player_get(i, 'YKzW') + 1900, 'draft_round': d.player_get(i, 'ccjU'), 'draft_pick': d.player_get(i, 'tTfW')}
        return s

    # ---- edits
    def _snapshot(self, kind, r):
        T, _ = self.table(kind); key = (kind, r)
        if key not in self.snap:
            off = T.rec0 + r * T.rs; self.snap[key] = bytes(self.d.db[off:off + T.rs])
    def revert(self, i):
        kind, r = self.rows(i)
        T, _ = self.table(kind); key = (kind, r)
        if key in self.snap:
            off = T.rec0 + r * T.rs; self.d.db[off:off + T.rs] = self.snap.pop(key)
        self.edited.discard(i); self.log = [l for l in self.log if l[0] != i]

    def edit(self, i, ch):
        kind, r = self.rows(i)
        if not kind: raise ValueError('player has no rating row')
        T, f = self.table(kind); d = self.d
        first, last = self.names[i]; who = f'{first} {last}'
        cat = xf_catalog()['goalie' if kind == 'G' else 'skater']
        cols = eaattr.GOALIE if kind == 'G' else eaattr.SKATER
        hidden = eaattr.GOALIE_HIDDEN if kind == 'G' else eaattr.SKATER_HIDDEN
        silver_cols = GOALIE_SILVER if kind == 'G' else SKATER_SILVER
        # validate everything first, then write
        if 'ovr' in ch:
            v = int(ch['ovr'])
            if not 40 <= v <= 99: raise ValueError('overall must be 40-99')
        if 'attrs' in ch:
            for k, v in ch['attrs'].items():
                if k not in cols: raise ValueError('unknown attribute ' + k)
                if not 1 <= int(v) <= 99: raise ValueError(f'{k} must be 1-99')
        if 'role' in ch and int(ch['role']) not in role_labels(kind, POS.get(d.player_get(i, 'gkKW'), '?')): raise ValueError('that role is not valid for this player type')
        if 'pot' in ch and ch['pot'] not in TAG_VALUE: raise ValueError('potential must be HIGH, MED or LOW')
        if 'xf' in ch:
            xf = ch['xf']; gold = int(xf.get('gold') or 0); sil = [int(c) for c in xf.get('silver', []) if int(c)]
            for c in ([gold] if gold else []) + sil:
                if c not in cat: raise ValueError(f'ability code {c} is not allowed (not a known {"goalie" if kind == "G" else "skater"} ability)')
            allc = ([gold] if gold else []) + sil
            if len(set(allc)) != len(allc): raise ValueError('an ability appears twice')
            if len(sil) > len(silver_cols): raise ValueError(f'at most {len(silver_cols)} silver abilities for this player type')
        self._snapshot(kind, r)
        changes = []
        if 'attrs' in ch:
            deltas = []
            for k, v in ch['attrs'].items():
                c = cols[k]; old = d.get(T, f, r, c); v = int(v)
                if old != v:
                    deltas.append(v - old); d.put(T, f, r, c, v); changes.append(f'{k} {old}->{v}')
            if deltas:                                         # hidden (not on card) ratings follow the average change
                dm = sum(deltas) / len(deltas)
                for c in hidden:
                    if c in f: d.put(T, f, r, c, eaattr._clamp(d.get(T, f, r, c) + dm))
        if 'ovr' in ch:
            old = d.get(T, f, r, 'hFLF')
            if old != int(ch['ovr']): d.put(T, f, r, 'hFLF', int(ch['ovr'])); changes.append(f'overall {old}->{int(ch["ovr"])}')
        if 'role' in ch:
            old = d.get(T, f, r, 'QoMA')
            if old != int(ch['role']): d.put(T, f, r, 'QoMA', int(ch['role'])); changes.append(f'role {old}->{int(ch["role"])}')
        if 'pot' in ch:
            old = d.get(T, f, r, 'mBef')
            if pot_tag(old) != ch['pot']: d.put(T, f, r, 'mBef', TAG_VALUE[ch['pot']]); changes.append(f'potential {pot_tag(old)}->{ch["pot"]}')
        if 'xf' in ch:
            oldg = d.get(T, f, r, 'JGFa'); olds = [d.get(T, f, r, c) for c in silver_cols]
            d.put(T, f, r, 'JGFa', gold)
            for c, v in zip(silver_cols, sil + [0] * len(silver_cols)): d.put(T, f, r, c, v)
            if kind == 'S' and 'tPzs' in f and 'tPzs' not in silver_cols: d.put(T, f, r, 'tPzs', 0)
            if (oldg, [x for x in olds if x]) != (gold, sil): changes.append('X-Factors changed')
        if changes:
            self.edited.add(i); self.log.append((i, who, '; '.join(changes)))
        return changes

    # ---- save
    def save(self, target):
        if target not in WRITABLE: raise ValueError(f'{target} is protected; the GUI can only write to {", ".join(WRITABLE)}')
        dest = os.path.join(SAVES, target); backup = None
        if os.path.isdir(dest):
            os.makedirs(BACKUPS, exist_ok=True)
            backup = os.path.join(BACKUPS, 'before_gui_%s_%s' % (target, time.strftime('%Y%m%d_%H%M%S')))
            shutil.copytree(dest, backup)
        self.r.save(dest, slot=target, title=None, update_table_crcs=True, update_crc_value=True)
        bad = verify_crc.check(bytes(nhlsave.Roster(dest).db))
        if not verify_crc.check_index(dest): bad = bad + ['INDEX']
        n = len(self.edited); self.snap = {}; self.edited = set()
        return {'target': target, 'saved_label': slot_label(target), 'backup': os.path.basename(backup) if backup else None, 'crc_bad': bad, 'players_edited': n}


# ---- copy a roster / restore from a backup
def list_backups():
    out = []
    if not os.path.isdir(BACKUPS): return out
    for n in os.listdir(BACKUPS):
        d = os.path.join(BACKUPS, n)
        if all(os.path.isfile(os.path.join(d, f)) for f in ('DATA', 'INDEX', 'NAME')):
            try: slot = open(os.path.join(d, 'NAME'), 'rb').read().decode()
            except Exception: slot = ''
            out.append({'name': n, 'from': slot_label(slot) if slot.startswith('RosterCustom') else '', 'mtime': os.path.getmtime(d)})
    out.sort(key=lambda b: -b['mtime'])
    for b in out: b['when'] = time.strftime('%Y-%m-%d %H:%M', time.localtime(b['mtime']))
    return out

def copy_roster(source, target):
    """source: a slot name (RosterCustomN) or 'backup:<folder name>'. Copies it into a writable slot, backing the target up first."""
    if target not in WRITABLE: raise ValueError(f'{target} is protected; the GUI can only write to {", ".join(WRITABLE)}')
    if source.startswith('backup:'):
        src = os.path.join(BACKUPS, os.path.basename(source[7:]))
    else:
        src = os.path.join(SAVES, os.path.basename(source))
    if not os.path.isfile(os.path.join(src, 'DATA')): raise ValueError('source roster not found')
    if os.path.abspath(src) == os.path.abspath(os.path.join(SAVES, target)): raise ValueError('source and target are the same roster')
    r = nhlsave.Roster(src)
    dest = os.path.join(SAVES, target); backup = None
    if os.path.isdir(dest):
        os.makedirs(BACKUPS, exist_ok=True)
        backup = os.path.join(BACKUPS, 'before_copy_%s_%s' % (target, time.strftime('%Y%m%d_%H%M%S')))
        shutil.copytree(dest, backup)
    r.save(dest, slot=target, title=None, update_table_crcs=True, update_crc_value=True)
    bad = verify_crc.check(bytes(nhlsave.Roster(dest).db))
    if not verify_crc.check_index(dest): bad = bad + ['INDEX']
    return {'target': target, 'saved_label': slot_label(target), 'backup': os.path.basename(backup) if backup else None, 'crc_bad': bad}
