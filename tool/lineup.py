"""Team moves + game lineups on top of gui/model.Model (Stage 2.2 / 2.4 building blocks).

Roster-row facts (eGlu): a team's NHL block = rows with dXSB == team0 and toWX > 0. Each row holds a ZBac key (XSWT) that belongs
to one player, a jersey number (sVRt), a row class QgFs (F 5-10, D/G 1-4), a 'dressed' bit and ~94 one-bit slot columns (line, power play,
penalty kill, ...). In every well-formed team each slot column is held by exactly ONE row; a lineup is therefore a re-dealing of the team's
slot bundles over its dressed rows (the way `lines.autolines` does it).
"""
import collections
import sync

def group(pos): return 'G' if pos == 'G' else ('D' if pos in ('LD', 'RD') else 'F')

class Team:
    def __init__(self, m, tri):
        self.m = m; self.d = m.d; self.E = m.d.E; self.t = tri if isinstance(tri, int) else sync.TRI_TEAM0[tri]; self.tri = tri     # tri may also be a team0 index (AHL teams)
        self.bits = [f[0] for f in self.E.fields if f[3] == 1]; self.on = self.bits[66]; self.slots = [b for b in self.bits if b != self.on]
    def g(self, r, tag): return self.d.get(self.E, self.d.ef, r, tag)
    def p(self, r, tag, v): self.d.put(self.E, self.d.ef, r, tag, v)
    def rows(self, t=None):
        t = self.t if t is None else t
        return [r for r in range(self.E.n) if self.g(r, 'dXSB') == t and self.g(r, 'toWX') > 0]
    def row_of(self, i, t=None):
        t = self.t if t is None else t
        rs = [r for r in self.d.roster_row(i, t) if self.g(r, 'toWX') > 0 and self.g(r, 'dXSB') == t]
        return rs[0] if len(rs) == 1 else None
    def flags(self, r): return [b for b in self.slots if self.g(r, b)]
    def set_flags(self, r, fl):
        s = set(fl)
        for b in self.slots: self.p(r, b, 1 if b in s else 0)
    def pos(self, i): return self.m.summary(i)['pos']
    def name(self, i): f, l = self.m.names[i]; return f'{f} {l}'

def swap_rows(tm, a, b):
    """Player a (on `tm`'s NHL block) and player b (on another team's roster row) trade roster rows (and teams)."""
    d = tm.d; E = d.E
    ra = tm.row_of(a); tb = d.player_get(b, 'dXSB') - 1; rb = tm.row_of(b, tb)
    assert ra is not None and rb is not None, (tm.name(a), tm.name(b), ra, rb)
    ka, kb = tm.g(ra, 'XSWT'), tm.g(rb, 'XSWT'); ta = (d.player_get(a, 'dXSB'), d.player_get(a, 'dbBW')); tbb = (d.player_get(b, 'dXSB'), d.player_get(b, 'dbBW'))
    tm.p(ra, 'XSWT', kb); tm.p(rb, 'XSWT', ka)
    tm.p(ra, 'sVRt', d.player_get(b, 'sVRt')); tm.p(rb, 'sVRt', d.player_get(a, 'sVRt'))
    d.player_put(b, 'dXSB', ta[0]); d.player_put(b, 'dbBW', ta[1])
    d.player_put(a, 'dXSB', tbb[0]); d.player_put(a, 'dbBW', tbb[1])
    d._maps = None
    return ra

def remap_in(tm, incoming, victim, parent=None):
    """Free agent `incoming` (no roster record of his own) takes over `victim`'s ZBac key and row; victim is released (free agent)."""
    d = tm.d; L = d.L
    r = tm.row_of(victim); assert r is not None
    k = tm.g(r, 'XSWT')
    zrow = {}
    for zi in range(L.rec_cnt): zrow.setdefault(d.get(L, d.lf, zi, 'vfEq'), zi)
    d.put(L, d.lf, zrow[k], 'ykFq', d.player_get(incoming, 'wBIz'))
    d.player_put(incoming, 'dXSB', tm.t + 1); d.player_put(incoming, 'dbBW', tm.t + 1 if parent is None else parent)
    d.player_put(victim, 'dXSB', 0); d.player_put(victim, 'dbBW', 0)
    tm.p(r, 'sVRt', d.player_get(incoming, 'sVRt'))
    d._maps = None
    return r

def column_stats(m, skip_team0):
    """Per slot column: mean overall and position counts of its holders in all other teams' dressed rows."""
    tm0 = Team(m, 'ANA'); d = m.d; E = d.E
    ovr = collections.defaultdict(list); pc = collections.defaultdict(collections.Counter); holders = collections.Counter()
    w2k, _ = d.maps()
    occ = {}
    for i in range(d.P.n):
        t = d.player_get(i, 'dXSB')
        if 1 <= t <= 32 and t - 1 != skip_team0:
            r = tm0.row_of(i, t - 1)
            if r is not None: occ[r] = i
    for r, i in occ.items():
        s = m.summary(i)
        for b in tm0.flags(r):
            ovr[b].append(s.get('ovr', 0)); pc[b][s['pos']] += 1
    return ovr, pc

def set_lineup(m, tri, F, D, G, log=print):
    """F = 12 players [LW1,C1,RW1,LW2,...], D = 6 [L1,R1,L2,R2,L3,R3], G = [starter, backup] (player ids, all must already be on the team's rows).
    Everyone else on the team becomes a spare (not dressed, no slot columns)."""
    tm = Team(m, tri); d = m.d
    assert len(F) == 12 and len(D) == 6 and len(G) == 2 and len(set(F + D + G)) == 20
    rowp = {}
    for i in F + D + G:
        r = tm.row_of(i); assert r is not None, f'{tm.name(i)} has no roster row on {tri}'; rowp[i] = r
    ovr, pc = column_stats(m, tm.t)
    # bundles currently in use on this team, by class of their holder
    pool = {'F': [], 'D': [], 'G': []}
    held = set(); NEED = {'F': 12, 'D': 6, 'G': 2}
    for r in tm.rows(): held.update(tm.flags(r))
    # missing columns (held by nobody here, by exactly one row in almost every other team)
    missing = []
    for b in tm.slots:
        if b in held: continue
        n = sum(1 for t in range(32) if t != tm.t and sum(tm.g(r, b) for r in tm.rows(t)) == 1)
        if n >= 30: missing.append(b)
    def cls_of_cols(cols):
        c = collections.Counter()
        for b in cols:
            for pos, n in pc[b].items(): c[group(pos)] += n
        return c.most_common(1)[0][0] if c else 'F'
    def stat(cols):
        mean = sum(sum(ovr[b]) / max(1, len(ovr[b])) for b in cols) / max(1, len(cols))
        tot = collections.Counter()
        for b in cols:
            for pos, n in pc[b].items(): tot[pos] += n
        c = tot['C'] / max(1, sum(tot[p] for p in ('C', 'LW', 'RW')))
        lw = tot['LW'] / max(1, tot['LW'] + tot['RW']); ld = tot['LD'] / max(1, tot['LD'] + tot['RD'])
        return mean, c, lw, ld
    for r in tm.rows():
        fl = tm.flags(r)
        if fl: pool[cls_of_cols(fl)].append(list(fl))
    for c in pool:                                     # more bundles than lineup places (e.g. an injured player still holding slots): merge the least important ones
        while len(pool[c]) > NEED[c]:
            pool[c].sort(key=lambda fl: stat(fl)[0]); a = pool[c].pop(0); pool[c][0].extend(a)
    # unheld columns: by class; a class that is short of a bundle gets a new one, otherwise they join its least important bundle
    bycls = collections.defaultdict(list)
    for b in missing: bycls[cls_of_cols([b])].append(b)
    for c, cols in bycls.items():
        if len(pool[c]) < NEED[c]: pool[c].append(cols); log(f'  new slot bundle for {c}: {len(cols)} columns nobody held')
        else:
            lo = min(pool[c], key=lambda fl: stat(fl)[0]); lo.extend(cols); log(f'  {len(cols)} unheld {c} slot columns added to the least important {c} bundle')
    log(f'  bundles: F {len(pool["F"])} D {len(pool["D"])} G {len(pool["G"])}')
    if tuple(len(pool[k]) for k in 'FDG') != (12, 6, 2): raise ValueError('unexpected bundle counts %s' % [len(pool[k]) for k in 'FDG'])
    assign = {}
    st = [(stat(b), b) for b in pool['F']]
    st.sort(key=lambda x: -x[0][1]); cs = sorted(st[:4], key=lambda x: -x[0][0]); ws = sorted(st[4:], key=lambda x: -x[0][0])
    for k in range(4):
        pair = sorted(ws[2 * k:2 * k + 2], key=lambda x: -x[0][2])      # higher left-wing share = LW
        assign[F[3 * k]] = pair[0][1]; assign[F[3 * k + 1]] = cs[k][1]; assign[F[3 * k + 2]] = pair[1][1]
    ds = sorted([(stat(b), b) for b in pool['D']], key=lambda x: -x[0][0])
    for k in range(3):
        pair = sorted(ds[2 * k:2 * k + 2], key=lambda x: -x[0][3])      # higher left-D share = left D
        assign[D[2 * k]] = pair[0][1]; assign[D[2 * k + 1]] = pair[1][1]
    gs = sorted([(stat(b), b) for b in pool['G']], key=lambda x: -x[0][0])
    assign[G[0]] = gs[0][1]; assign[G[1]] = gs[1][1]
    # write: spares first (clear), then lineup
    for r in tm.rows():
        tm.set_flags(r, []); tm.p(r, tm.on, 0)
    for i, fl in assign.items():
        r = rowp[i]; tm.set_flags(r, fl); tm.p(r, tm.on, 1)
    return assign

def check_team(m, tri):
    """Problems for one team: slot columns not held exactly once, dressed counts."""
    tm = Team(m, tri); d = m.d; bad = []
    rows = tm.rows()
    for b in tm.slots:
        n = sum(tm.g(r, b) for r in rows)
        if n != 1: bad.append(f'column {b} held {n}x')
    dressed = [r for r in rows if tm.g(r, tm.on)]
    if len(dressed) != 20: bad.append(f'{len(dressed)} dressed rows')
    return bad


def claim_empty_row(tm, incoming, row):
    """A roster row nobody occupies: give its ZBac key to `incoming`."""
    d = tm.d; L = d.L; k = tm.g(row, 'XSWT')
    zrow = {}
    for zi in range(L.rec_cnt): zrow.setdefault(d.get(L, d.lf, zi, 'vfEq'), zi)
    d.put(L, d.lf, zrow[k], 'ykFq', d.player_get(incoming, 'wBIz'))
    d.player_put(incoming, 'dXSB', tm.t + 1); d.player_put(incoming, 'dbBW', tm.t + 1)
    tm.p(row, 'sVRt', d.player_get(incoming, 'sVRt')); d._maps = None
    return row

def consistency(m):
    """[(team0, row, problem)] for NHL blocks: each row must have exactly one occupant whose team is that team."""
    blocks, occ, norow, on, slots = m._roster_index(); out = []
    for t in range(32):
        for r in blocks[t]:
            ps = occ.get(r) or []
            if len(ps) != 1: out.append((t, r, f'{len(ps)} occupants'))
            elif m.d.player_get(ps[0], 'dXSB') != t + 1: out.append((t, r, 'occupant team %d' % m.d.player_get(ps[0], 'dXSB')))
    return out
