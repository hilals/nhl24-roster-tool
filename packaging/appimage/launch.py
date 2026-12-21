"""Starts the editor from inside the AppImage.

The AppImage is a read-only image, but the editor writes next to itself (config.json: the folder you picked, and a
few caches). So the first start (and the first start after an update) copies the app into your own data folder,
~/.local/share/nhl24-roster-editor/app, and runs it from there. Your own files in that folder are never overwritten
and nothing in it is ever deleted.
"""
import os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'app')                                   # the read-only copy inside the image
BASE = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'nhl24-roster-editor')
DEST = os.path.join(BASE, 'app')
KEEP = ('config.json', 'slot_names.json')                         # the person's own files (same list as the Windows updater)


def build_id():
    try: return open(os.path.join(SRC, 'BUILD_ID'), encoding='utf8').read().strip()
    except OSError: return 'unknown'


def sync():
    stamp = os.path.join(BASE, 'synced')
    want = build_id()
    try:
        if open(stamp, encoding='utf8').read().strip() == want and os.path.isdir(DEST): return
    except OSError: pass
    for dp, dn, fn in os.walk(SRC):
        dn[:] = [d for d in dn if d != '__pycache__']
        rel = os.path.relpath(dp, SRC)
        td = DEST if rel == '.' else os.path.join(DEST, rel)
        os.makedirs(td, exist_ok=True)
        for f in fn:
            to = os.path.join(td, f)
            if rel == '.' and f in KEEP and os.path.exists(to): continue
            shutil.copyfile(os.path.join(dp, f), to)
    os.makedirs(BASE, exist_ok=True)
    open(stamp, 'w', encoding='utf8').write(want)


def main():
    try: sync()
    except OSError as e:
        sys.exit('Could not set up %s (%s). Check that the folder is writable and there is free space, then start again.' % (DEST, e))
    print('NHL 24 Roster Editor %s - settings live in %s' % (build_id(), DEST))
    os.chdir(DEST)
    os.environ['PYTHONNOUSERSITE'] = '1'
    os.execv(sys.executable, [sys.executable, os.path.join('tool', 'gui', 'server.py')] + sys.argv[1:])


if __name__ == '__main__':
    main()
