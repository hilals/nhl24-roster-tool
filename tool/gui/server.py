"""Local roster-editor server. Run:  python tool/gui/server.py   (opens http://127.0.0.1:8765). Standard library only."""
import json, os, sys, threading, webbrowser, traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model, ops, leagueteams

PORT = 8765
LOCK = threading.Lock()
STATE = {'m': None}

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
            'teams': sorted(model.sync.TRI_TEAM0), 'skater_attrs': model.SKATER_ATTRS, 'goalie_attrs': model.GOALIE_ATTRS,
            'loaded': STATE['m'].slot if STATE['m'] else None, 'paths': model.PATH_INFO}

def status():
    m = STATE['m']
    return {'loaded': m.slot if m else None, 'label': model.slot_label(m.slot) if m else None,
            'edited': len(m.edited) if m else 0, 'log': [{'id': i, 'who': w, 'what': c} for i, w, c in m.log][-50:] if m else []}

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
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
                if u.path == '/api/portraits': return self.send(200, ops.portrait_library(need()))
                if u.path.startswith('/api/portraits/') and u.path.endswith('.png'):
                    # preview of a file by raw game id (orphan files have no player row index)
                    wid = u.path.rsplit('/', 1)[1][:-4]
                    if not wid.isdigit(): return self.send(404, {'error': 'not found'})
                    f = os.path.join(model.PORT_DIR, 'src', wid + '.png')
                    if not os.path.isfile(f): return self.send(404, {'error': 'no preview stored'})
                    return self.send(200, open(f, 'rb').read(), 'image/png')
                if u.path == '/api/meta': return self.send(200, meta())
                if u.path == '/api/status': return self.send(200, status())
                if u.path == '/api/paths': return self.send(200, model.PATH_INFO)
                if u.path == '/api/backups': return self.send(200, {'backups': model.list_backups()})
                if u.path == '/api/players':
                    L, n = need().search(q.get('q', ''), q.get('team', ''), q.get('pos', ''), q.get('nhl', '1') == '1', int(q.get('limit', 1000)), q.get('sort', 'ovr'), q.get('dir', 'desc') == 'desc', q.get('lvl') or None)
                    return self.send(200, {'players': L, 'total': n})
                if u.path == '/api/export.csv':
                    m = need(); b_ = ops.export_csv(m).encode('utf-8-sig')
                    self.send_response(200); self.send_header('Content-Type', 'text/csv; charset=utf-8'); self.send_header('Content-Length', str(len(b_)))
                    self.send_header('Content-Disposition', 'attachment; filename="%s_players.csv"' % m.slot); self.end_headers(); self.wfile.write(b_); return
                if u.path == '/api/exportpkg':
                    fn, b_ = ops.export_package(need(), q.get('title', ''))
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
                if u.path == '/api/portraits':
                    # portrait library (issue #27): id is a player's row index, or a raw
                    # game id when orphan is true; match takes no id
                    m = need(); op = b.get('op'); orphan = bool(b.get('orphan'))
                    if op == 'match':
                        names = b.get('names')
                        if not isinstance(names, list): return self.send(400, {'error': 'missing names list'})
                        return self.send(200, {'matches': ops.portrait_match(m, names)})
                    who = b.get('id')
                    if who is None: return self.send(400, {'error': 'missing player id'})
                    if op == 'set':
                        if 'dds' not in b: return self.send(400, {'error': 'missing dds payload'})
                        i, w = ops._lib_resolve(m, who, orphan)
                        msg = ops.portrait_set(m, i, b['dds'], b.get('png')) if not orphan else ops.portrait_set_file(m, w, b['dds'], b.get('png'))
                    elif op == 'remove':
                        msg = ops.portrait_lib_remove(m, who, orphan)
                    elif op == 'relink':
                        if b.get('to') is None: return self.send(400, {'error': 'missing target player'})
                        msg = ops.portrait_relink(m, who, b['to'], orphan)
                    elif op == 'placeholder':
                        i, w = ops._lib_resolve(m, who, orphan)
                        msg = ops.portrait_placeholder(m, i)
                    else:
                        return self.send(400, {'error': f"unknown operation {op!r}; use set, remove, relink, placeholder or match"})
                    return self.send(200, {'message': msg, **ops.portrait_library(m)})
                if u.path == '/api/release': return self.send(200, {'message': ops.release(need(), int(b['id'])), **status()})
                if u.path == '/api/autofix':
                    r = ops.autofix(need(), b.get('team') or None); return self.send(200, {**r, **status()})
                if u.path == '/api/park': return self.send(200, {**ops.park(need(), bool(b.get('apply'))), **status()})
                if u.path == '/api/import': return self.send(200, {**ops.import_csv(need(), b['csv'], bool(b.get('apply'))), **status()})
                if u.path == '/api/discard':
                    m = need(); STATE['m'] = model.Model(m.slot); return self.send(200, status())
                if u.path == '/api/save':
                    res = need().save(b['target']); return self.send(200, {**res, **status()})
                if u.path.startswith('/api/ovrpreview/'):
                    return self.send(200, need().preview_ovr(int(u.path.rsplit('/', 1)[1]), b.get('attrs') or {}, b.get('ovr')))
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
