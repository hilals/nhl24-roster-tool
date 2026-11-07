"""Player portraits: user/portrait_override/<wBIz>.dds, read by the patched emulator (issue #3: moved from ops.py)."""
import os
import model
from .common import _label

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

def portrait_set(m, i, dds_b64, png_b64=None):
    data = base64.b64decode(dds_b64); w = _pid(m, i)
    import struct
    if len(data) != 233392 or data[:4] != b'DDS ' or data[84:88] != b'DXT5' or struct.unpack('<II', data[12:20]) != (340, 512) or struct.unpack('<I', data[28:32])[0] != 10:
        raise ValueError('not a 512x340 DXT5 .dds with 10 mip levels')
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
        return f'Portrait saved for {_label(m, p)} (id {w}). Note: player flags updated; save the roster and restart the game.'
    return f'Portrait saved for {_label(m, int(i))} (id {w}). Restart the game to see it.'

def portrait_remove(m, i):
    w = _pid(m, i)
    f = os.path.join(model.PORT_DIR, f'{w}.dds')
    if not os.path.isfile(f) or os.path.getsize(f) <= 128: raise ValueError('he has no custom portrait')
    _backup_portrait(w)
    open(f, 'wb').close()          # keep an empty placeholder so the emulator still tracks him (otherwise he would show another player's picture)
    return f'Portrait removed for {_label(m, int(i))}. Restart the game.'
