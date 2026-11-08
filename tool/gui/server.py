"""Local roster-editor server. Run:  python tool/gui/server.py   (opens http://127.0.0.1:8765). Standard library only."""
import collections, json, os, sys, threading, time, webbrowser, traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))   # the tool/ directory: xfdata (issue #15)
import model, ops, leagueteams, compare
import diagnostics, version
import xfdata  # X-Factor descriptions (issue #14) served to the GUI as meta['xf_info'] (issue #15)

PORT = 8765
LOCK = threading.Lock()
STATE = {'m': None}
LOG = collections.deque(maxlen=200)     # recent request lines, served inside the diagnostics bundle (#31)

STATIC_DIR = os.path.join(HERE, 'static')

def static_path(rel):
    """Map a /static/<path> request to a file inside tool/gui/static (issue #4).
    Returns None for anything that could escape that directory: '..' (plain or
    %-encoded), NUL, backslashes, absolute or drive-letter paths. The URL path
    is decoded first, then the result is re-checked against its real path."""
    rel = unquote(rel)
    if not rel or '..' in rel or '\x00' in rel or '\\' in rel or rel.startswith('/'):
        return None
    p = os.path.realpath(os.path.join(STATIC_DIR, rel))
    base = os.path.realpath(STATIC_DIR)
    try:
        if os.path.commonpath([p, base]) != base:
            return None
    except ValueError:
        return None          # different drive letter (Windows)
    return p if os.path.isfile(p) else None

def need():
    if STATE['m'] is None: raise ValueError('no roster loaded yet')
    return STATE['m']

def meta():
    return {'slots': model.list_slots(), 'writable': model.WRITABLE, 'xf': model.xf_catalog(),
            'xf_info': xfdata.meta_payload(),
            'teams': sorted(model.sync.TRI_TEAM0), 'skater_attrs': model.SKATER_ATTRS, 'goalie_attrs': model.GOALIE_ATTRS,
            'leagues': leagueteams.league_list(),
            'loaded': STATE['m'].slot if STATE['m'] else None, 'paths': model.PATH_INFO,
            'version': version.__version__,
            'main_slot': model.main_slot(), 'backup_keep': model.BACKUP_KEEP}

def status():
    m = STATE['m']
    return {'loaded': m.slot if m else None, 'label': model.slot_label(m.slot) if m else None,
            'edited': len(m.edited) if m else 0, 'log': [{'id': i, 'who': w, 'what': c} for i, w, c in m.log][-50:] if m else []}

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        # keep the last 200 request lines in memory; the diagnostics bundle
        # (GET /api/diagnostics, issue #31) ships them for support
        LOG.append(time.strftime('%Y-%m-%d %H:%M:%S') + ' ' + self.address_string() + ' ' + fmt % a)
    def send(self, code, obj, ctype='application/json'):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(b)
    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(n) or b'{}')
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            with LOCK:
                if u.path in ('/', '/index.html'):
                    return self.send(200, open(os.path.join(HERE, 'index.html'), 'rb').read(), 'text/html; charset=utf-8')
                if u.path == '/portrait.js': return self.send(200, open(os.path.join(HERE, 'portrait.js'), 'rb').read(), 'application/javascript')
                if u.path.startswith('/static/'):
                    fp = static_path(u.path[8:])
                    if fp is None: return self.send(404, {'error': 'not found'})
                    ct = ('text/css; charset=utf-8' if fp.endswith('.css')
                          else 'application/javascript; charset=utf-8' if fp.endswith('.js')
                          else 'application/octet-stream')
                    return self.send(200, open(fp, 'rb').read(), ct)
                if u.path.startswith('/api/portrait/'):
                    tail = u.path.rsplit('/', 1)[1]
                    if tail.endswith('.png'): return self.send(200, ops.portrait_png(need(), int(tail[:-4])), 'image/png')
                    return self.send(200, ops.portrait_info(need(), int(tail)))
                if u.path == '/api/meta': return self.send(200, meta())
                if u.path == '/api/status': return self.send(200, status())
                if u.path == '/api/paths': return self.send(200, model.PATH_INFO)
                if u.path == '/api/backups': return self.send(200, {'backups': model.list_backups()})
                if u.path == '/api/players':
                    # The extra filters (issue #34) are validated before the
                    # search: `league` against the registry keys, mirroring
                    # /api/teams?league= (a bare ?league= is caught by the
                    # keep_blank_values re-parse); the values are only ever
                    # used as comparison constants, never to build a path.
                    league = q.get('league')
                    if league is None:
                        league = next((v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items() if k == 'league'), None)
                    if league is not None and league not in leagueteams.KNOWN_KEYS:
                        return self.send(400, {'error': f"unknown league {league!r}; known keys: {', '.join(leagueteams.KNOWN_KEYS)}"})
                    def _range(k):
                        raw = q.get(k)
                        if raw is None or raw == '': return None   # empty input = 'any' (no constraint), per the UI labels
                        try: return int(raw)
                        except ValueError:
                            raise ValueError(f'{k} must be a whole number, got {raw!r}')
                    hand = q.get('hand', '')
                    if hand not in ('', 'R', 'L'):
                        return self.send(400, {'error': f"hand must be 'R' or 'L', got {hand!r}"})
                    xf = 0
                    if q.get('xf') not in (None, ''):
                        try: xf = int(q['xf'])
                        except ValueError:
                            return self.send(400, {'error': f"xf must be a whole number, got {q['xf']!r}"})
                        if xf < 0:
                            return self.send(400, {'error': f'xf must be >= 0, got {xf}'})
                    L, n = need().search(q.get('q', ''), q.get('team', ''), q.get('pos', ''), q.get('nhl', '1') == '1', int(q.get('limit', 1000)), q.get('sort', 'ovr'), q.get('dir', 'desc') == 'desc', q.get('lvl') or None,
                                         league=league, agemin=_range('agemin'), agemax=_range('agemax'),
                                         ovmin=_range('ovmin'), ovmax=_range('ovmax'), hand=hand, xf=xf, fa=q.get('fa', '') == '1')
                    return self.send(200, {'players': L, 'total': n})
                if u.path == '/api/export.csv':
                    m = need(); b_ = ops.export_csv(m).encode('utf-8-sig')
                    self.send_response(200); self.send_header('Content-Type', 'text/csv; charset=utf-8'); self.send_header('Content-Length', str(len(b_)))
                    self.send_header('Content-Disposition', 'attachment; filename="%s_players.csv"' % m.slot); self.end_headers(); self.wfile.write(b_); return
                if u.path == '/api/exportpkg':
                    fn, b_ = ops.export_package(need(), q.get('title', ''))
                    self.send_response(200); self.send_header('Content-Type', 'application/zip'); self.send_header('Content-Length', str(len(b_)))
                    self.send_header('Content-Disposition', 'attachment; filename="%s"' % fn); self.end_headers(); self.wfile.write(b_); return
                if u.path == '/api/diagnostics':
                    # issue #31: the support bundle. Works with no roster loaded,
                    # and must never contain save data (see diagnostics.py).
                    fn, b_ = diagnostics.build_zip(diagnostics.collect(STATE['m'], list(LOG)))
                    self.send_response(200); self.send_header('Content-Type', 'application/zip'); self.send_header('Content-Length', str(len(b_)))
                    self.send_header('Content-Disposition', 'attachment; filename="%s"' % fn); self.end_headers(); self.wfile.write(b_); return
                if u.path == '/api/realcheck': return self.send(200, ops.realcheck(need(), q.get('refresh', '1') != '0'))
                if u.path == '/api/dfo': return self.send(200, ops.dfo_preview(need(), q.get('refresh', '1') != '0'))
                if u.path.startswith('/api/lines/'): return self.send(200, ops.lines_state(need(), u.path.rsplit('/', 1)[1]))
                if u.path == '/api/leagues': return self.send(200, {'leagues': leagueteams.league_list()})
                if u.path == '/api/teams':
                    # ?league= is validated against the registry keys (minus the "unknown"
                    # bucket); anything else (empty, a number, odd characters) -> 400
                    # (issue #8). The parse_qs above drops blank values, so re-parse the
                    # query here to catch a bare ?league= too. The value is only ever used
                    # as a registry key, never to build a path or query.
                    key = q.get('league')
                    if key is None:
                        key = next((v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items() if k == 'league'), None)
                    if key is None: key = 'nhl'   # no parameter: exactly today's behaviour
                    if key != 'nhl' and key not in leagueteams.KNOWN_KEYS:
                        return self.send(400, {'error': f"unknown league {key!r}; known keys: {', '.join(leagueteams.KNOWN_KEYS)}"})
                    m = need()
                    return self.send(200, {'teams': m.teams() if key == 'nhl' else m.teams(league=key)})
                if u.path.startswith('/api/team/'): return self.send(200, need().team(u.path.rsplit('/', 1)[1]))
                if u.path == '/api/team':
                    # ?n=<team number> (issue #9, plan item 09): n is a dXSB
                    # number (team0 + 1). parse_qs above drops blank values, so
                    # re-parse the query to catch a bare ?n= too. The value is
                    # only ever passed to model.team_by_number, never used to
                    # build a path or query; a number in no league 400s there
                    # with a clear message. /api/team/<tri> above stays the NHL
                    # route, exactly as before.
                    raw = next((v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items() if k == 'n'), None)
                    if raw is None:
                        return self.send(400, {'error': 'missing team number: use /api/team?n=<team number>'})
                    try:
                        n = int(raw)
                    except ValueError:
                        return self.send(400, {'error': f'team number must be an integer, got {raw!r}'})
                    return self.send(200, need().team_by_number(n))
                if u.path.startswith('/api/player/'):
                    return self.send(200, need().detail(int(u.path.rsplit('/', 1)[1])))
            self.send(404, {'error': 'not found'})
        except Exception as e:
            traceback.print_exc(); self.send(400, {'error': str(e)})
    def do_POST(self):
        u = urlparse(self.path)
        try:
            b = self.body()
            if u.path == '/api/browse': return self.send(200, {'path': model.browse_folder()})      # waits for the person; do not hold the lock
            with LOCK:
                if u.path == '/api/setpaths':
                    if STATE['m'] and STATE['m'].edited: return self.send(409, {'error': 'There are unsaved edits. Save or discard them first.'})
                    info = model.set_saves_folder(b.get('path', '')); STATE['m'] = None
                    return self.send(200, {**info, 'slots_list': model.list_slots(), 'meta': meta()})
                if u.path == '/api/load':
                    if STATE['m'] and STATE['m'].edited and not b.get('force'):
                        return self.send(409, {'error': 'There are unsaved edits. Save or discard them first.'})
                    STATE['m'] = model.Model(b['slot']); return self.send(200, status())
                if u.path == '/api/copy':
                    m = STATE['m']
                    if m and b['target'] == m.slot and m.edited: return self.send(409, {'error': 'The target is the roster you have open with unsaved edits. Save or discard them first.'})
                    ms = model.main_slot()
                    if b['target'] == ms and not b.get('confirm_main'):
                        return self.send(409, {'error': 'That is your main roster. It will be overwritten - confirm again to continue.'})
                    res = model.copy_roster(b['source'], b['target'])
                    if m and b['target'] == m.slot: STATE['m'] = model.Model(m.slot)
                    return self.send(200, {**res, **status()})
                if u.path == '/api/realcreate': return self.send(200, {**ops.create_missing(need(), b.get('api_ids', [])), **status()})
                if u.path == '/api/dfoapply': return self.send(200, {**ops.dfo_apply(need(), b.get('teams', [])), **status()})
                if u.path == '/api/realmoves': return self.send(200, {**ops.apply_moves(need(), b.get('ids', [])), **status()})
                if u.path == '/api/trade': return self.send(200, {'message': ops.trade(need(), int(b['a']), int(b['b'])), **status()})
                if u.path == '/api/replace': return self.send(200, {'message': ops.replace(need(), int(b['out']), int(b['in'])), **status()})
                if u.path == '/api/create':
                    pid, msg = ops.create(need(), b); return self.send(200, {'message': msg, 'id': pid, **status()})
                if u.path.startswith('/api/lines/'): return self.send(200, {'message': ops.set_lines(need(), u.path.rsplit('/', 1)[1], b['F'], b['D'], b['G'], b.get('special')), **status()})
                if u.path.startswith('/api/portrait/'):
                    pid = int(u.path.rsplit('/', 1)[1]); m = need()
                    msg = ops.portrait_remove(m, pid) if b.get('remove') else ops.portrait_set(m, pid, b['dds'], b.get('png'))
                    return self.send(200, {'message': msg, **ops.portrait_info(m, pid)})
                if u.path == '/api/release': return self.send(200, {'message': ops.release(need(), int(b['id'])), **status()})
                if u.path == '/api/autofix':
                    r = ops.autofix(need(), b.get('team') or None); return self.send(200, {**r, **status()})
                if u.path == '/api/park': return self.send(200, {**ops.park(need(), bool(b.get('apply'))), **status()})
                if u.path == '/api/import': return self.send(200, {**ops.import_csv(need(), b['csv'], bool(b.get('apply'))), **status()})
                if u.path == '/api/discard':
                    m = need(); STATE['m'] = model.Model(m.slot); return self.send(200, status())
                if u.path == '/api/save':
                    ms = model.main_slot()
                    if b['target'] == ms and not b.get('confirm_main'):
                        return self.send(409, {'error': 'That is your main roster. It will be overwritten - confirm again to continue.'})
                    res = need().save(b['target']); return self.send(200, {**res, **status()})
                if u.path == '/api/backup-keep':
                    n = model.set_backup_keep(b['n']); return self.send(200, {'backup_keep': n})
                if u.path == '/api/backups/trash':
                    paths = model.trash_backups(b.get('names') or [])
                    return self.send(200, {'trashed': [os.path.basename(p) for p in paths]})
                if u.path.startswith('/api/ovrpreview/'):
                    return self.send(200, need().preview_ovr(int(u.path.rsplit('/', 1)[1]), b.get('attrs') or {}, b.get('ovr')))
                # Side-by-side comparison (issue #25). ValueErrors from the
                # validators are mapped to human-readable 400s by the handler.
                if u.path == '/api/compare/players':
                    return self.send(200, compare.compare_players(need(), b.get('ids')))
                if u.path == '/api/compare/teams':
                    return self.send(200, compare.compare_teams(need(), b.get('league'), b.get('teams')))
                if u.path.startswith('/api/player/'):
                    pid = int(u.path.rsplit('/', 1)[1]); m = need()
                    if b.get('revert'): m.revert(pid); ch = []
                    else: ch = m.edit(pid, b)
                    det = m.detail(pid)      # det['ovr_check'].warning = non-blocking "overall far from attributes" notice (tool/ovr_calc.py)
                    return self.send(200, {'changes': ch, 'player': det, 'warning': det['ovr_check']['warning'], **status()})
            self.send(404, {'error': 'not found'})
        except Exception as e:
            traceback.print_exc(); self.send(400, {'error': str(e)})

class Srv(ThreadingHTTPServer):
    allow_reuse_address = False     # on Windows SO_REUSEADDR lets a 2nd copy bind the same port, so an OLD server keeps answering

def main():
    try: srv = Srv(('127.0.0.1', PORT), H)
    except OSError:
        print('\nPort %d is already in use: an OLD copy of the editor is still running. Close its window (or run  taskkill /F /IM python.exe ) and start again.' % PORT); return
    url = f'http://127.0.0.1:{PORT}/'
    print('NHL 24 Roster Editor running at', url, '- press Ctrl+C to stop')
    if '--no-browser' not in sys.argv: threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass

if __name__ == '__main__': main()
