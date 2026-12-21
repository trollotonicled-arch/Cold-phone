"""Compress everything the engine loads. python encode.py OUT [lm|tex|glb ...]"""
import sys, os, json, glob, subprocess, numpy as np, cv2
from islands import smooth, vsmooth, seams
B = os.environ['CP_BUILD']; OUT = sys.argv[1]; what = sys.argv[2:] or ['lm', 'tex', 'glb', 'yard']; os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(1)
def webp(p, a, q): cv2.imwrite(p, a[..., ::-1] if a.ndim == 3 else a, [cv2.IMWRITE_WEBP_QUALITY, q]); return os.path.getsize(p)
mf = f'{OUT}/lm.json'; man = json.load(open(mf)) if os.path.exists(mf) else {}
def hdr(src, name, q, pct=99.7, cap=None, size=None):
    """stored = sqrt(v / scale), dithered to 8 bits so white walls do not band"""
    a = np.load(src).astype(np.float32); a = np.nan_to_num(np.maximum(a, 0))
    g = name.split('_')[2] if name.startswith('lm_') else ''
    if g == 'body': a = vsmooth(a)
    elif g and os.path.exists(f'{B}/ids_{g}.npy'): ids = np.load(f'{B}/ids_{g}.npy'); a = smooth(a, ids); a = seams(a, ids) if g == 'shell' else a
    if g in ('sheet', 'cover'):   # pinholes where the cloth folds through itself
        a = np.maximum(a, .8 * np.stack([cv2.GaussianBlur(cv2.morphologyEx(a[..., k], cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))), (0, 0), 4) for k in range(3)], -1))
    if size and a.shape[1] > size[0]: a = cv2.resize(a, size, interpolation=cv2.INTER_AREA)
    md = float(np.median(a[a.max(2) > 1e-5])); s = float(np.percentile(a.max(2), pct)); s = min(s, cap, 12 * md) if cap else s; e = np.sqrt(np.clip(a / s, 0, 1)) * 255; e = np.clip(e + rng.random(e.shape) - .5 + .5, 0, 255).astype(np.uint8); man[name] = round(s, 5); man[name + '_m'] = round(float(np.median(a[a.max(2) > 1e-5])), 6); return webp(f'{OUT}/{name}.webp', e, q)
tot = 0
if 'lm' in what:
    only = os.environ.get('ONLY', '')
    for f in sorted(glob.glob(B + '/lm/*.npy')):
        n = os.path.basename(f)[:-4]
        if n != 'raw' and only in n: tot += hdr(f, 'lm_' + n, 95, 99.9 if 'blind' in n else 99.5, 3.0)
if 'yard' in what:
    for f in glob.glob(B + '/yard_*.npy'): tot += hdr(f, os.path.basename(f)[:-4], 84, 99.8)
if 'tex' in what:
    SZ = dict(floor=2048, floor_n=1024, skin_legs=1536, skin_hand=1024, carton=1024, mahogany=1024, wall=512, wall_n=1024, brick=1024)
    for f in glob.glob(B + '/tex/*.png'):
        n = os.path.basename(f)[:-4]
        if n in ('floor_r', 'steel_r', 'grass', 'brick_n', 'cardboard'): continue
        a = cv2.imread(f); w = SZ.get(n, 512); h = int(a.shape[0] * w / a.shape[1]); a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA) if a.shape[1] > w else a; tot += webp(f'{OUT}/t_{n}.webp', a[..., ::-1], 88 if n.endswith('_n') or n.startswith('skin') else 82)
    json.dump(json.load(open(B + '/materials.json')), open(OUT + '/materials.json', 'w'), separators=(',', ':'))
if 'glb' in what: subprocess.check_call(['npx', 'gltfpack', '-i', B + '/house_raw.glb', '-o', OUT + '/house.glb', '-cc', '-kn', '-km', '-ke', '-vp', '16', '-vtf', '-vn', '10', '-kv'], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); tot += os.path.getsize(OUT + '/house.glb')
json.dump(man, open(mf, 'w'), separators=(',', ':')); print('encoded %.2f MB' % (tot / 1e6), len(man), 'lightmaps')
