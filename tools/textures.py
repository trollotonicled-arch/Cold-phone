"""Procedural PBR textures for Cold Phone. Usage: python textures.py OUT_DIR
Everything here is generated; no pixels come from the reference clips."""
import sys, os, numpy as np, cv2
from concurrent.futures import ProcessPoolExecutor
OUT = sys.argv[1] if len(sys.argv) > 1 else 'build/tex'
os.makedirs(OUT, exist_ok=True)

def fnoise(h, w, fy, fx, oct=5, seed=0, gain=.5):
    """tileable fractal noise in 0..1 made of wrapped cubic lattices"""
    r = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); a = 1; t = 0
    for _ in range(oct):
        fy_, fx_ = max(1, int(round(fy))), max(1, int(round(fx)))
        if fy_ * 2 > h and fx_ * 2 > w: break
        g = r.random((min(fy_, h), min(fx_, w))).astype(np.float32)
        p = 3; g = np.pad(g, p, mode='wrap')
        sy, sx = h / min(fy_, h), w / min(fx_, w)
        ys = (np.arange(h, dtype=np.float32) / sy + p); xs = (np.arange(w, dtype=np.float32) / sx + p)
        mx, my = np.meshgrid(xs, ys)
        out += a * cv2.remap(g, mx, my, cv2.INTER_CUBIC); t += a
        a *= gain; fy *= 2; fx *= 2
    return np.clip(out / t, 0, 1)

def norm(x): return (x - x.min()) / (np.ptp(x) + 1e-9)
def normal(hm, k):
    dx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) * k; dy = (np.roll(hm, -1, 0) - np.roll(hm, 1, 0)) * k
    n = np.dstack([-dx, dy, np.ones_like(hm)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * .5 + .5
def save(name, a, q=None):
    a = np.clip(a, 0, 1)
    if a.ndim == 3: a = a[..., ::-1]
    cv2.imwrite(f'{OUT}/{name}.png', (a * 255 + .5).astype(np.uint8))
def lerp(a, b, t): return a + (b - a) * (t[..., None] if np.ndim(t) == 2 else t)
C = lambda *c: np.array(c, np.float32) / 255

def grain(h, w, seed):
    """one board, grain running along the rows(y)"""
    r = np.random.default_rng(seed); y, x = np.mgrid[0:h, 0:w].astype(np.float32); x /= w; y /= h
    warp = fnoise(h, w, 3, 2, 3, seed + 1) - .5
    cx = r.uniform(-.3, 1.3); cy = r.uniform(.2, .8)
    d = np.sqrt(((x - cx + warp * .35) * 2.2) ** 2 + ((y - cy) * r.uniform(.25, .7)) ** 2)
    rings = .5 + .5 * np.sin(d * r.uniform(38, 60) + warp * 9)
    fine = fnoise(h, w, 5, 150, 3, seed + 2); pores = fnoise(h, w, 26, 420, 2, seed + 3)
    return rings ** 1.6, fine, (pores > .70).astype(np.float32) * (pores - .70) / .3

def floor():
    N = 2048; img = np.zeros((N, N, 3), np.float32); hm = np.ones((N, N), np.float32); rough = np.zeros((N, N), np.float32)
    pw = N // 8; r = np.random.default_rng(4)
    for i in range(8):
        off = int(r.integers(0, N)); L = N // 2
        for j in range(2):
            s = 100 + i * 7 + j; rings, fine, pores = grain(L, pw, s)
            tone = r.uniform(-.055, .055); warm = r.uniform(-.018, .018)
            base = lerp(C(150, 124, 97), C(108, 86, 66), np.clip(rings * .42 + fine * .62 - .12, 0, 1))
            base = base * (1 + tone * 1.6) + np.array([warm, 0, -warm])
            base = base * (1 - .42 * pores[..., None])
            base = lerp(base, base * .86, fnoise(L, pw, 5, 2, 3, s + 50))
            ed = np.minimum(np.arange(pw), np.arange(pw)[::-1])[None].astype(np.float32); ee = np.minimum(np.arange(L), np.arange(L)[::-1])[:, None].astype(np.float32)
            e = np.minimum(ed, ee); g = np.clip(e / 3.0, 0, 1)
            base = base * (.42 + .58 * g[..., None]); h_ = g * 1.0 - pores * .25 - rings * .05
            rows = (np.arange(L) + off + j * L) % N
            img[rows, i * pw:(i + 1) * pw] = base; hm[rows, i * pw:(i + 1) * pw] = h_
            rough[rows, i * pw:(i + 1) * pw] = .40 + .16 * fine + .3 * pores
    save('floor', img); save('floor_n', normal(hm, .55)); save('floor_r', rough + .10 * (fnoise(N, N, 6, 6, 4, 9) - .5))

def wall():
    N = 1024; a = fnoise(N, N, 130, 130, 3, 1); b = fnoise(N, N, 6, 6, 4, 2)
    save('wall_n', normal(cv2.GaussianBlur(a, (0, 0), 1.2), 2.6))
    c = np.ones((N, N, 3), np.float32) * C(233, 233, 231); c *= (1 - .022 * (b - .5) - .016 * (a - .5))[..., None]
    save('wall', c)

def mahogany():
    N = 1024; rings, fine, pores = grain(N, N, 55); r2, f2, p2 = grain(N, N, 90)
    c = lerp(C(126, 49, 27), C(66, 22, 13), np.clip(rings * .45 + fine * .7 - .15, 0, 1)); c *= (1 - .5 * pores[..., None])
    save('mahogany', c)

def cloths():
    N = 1024; y, x = np.mgrid[0:N, 0:N].astype(np.float32) / N
    n1 = fnoise(N, N, 5, 5, 5, 11); fl = fnoise(N, N, 256, 256, 2, 12)
    th = 128; wv = np.abs(np.sin(np.pi * x * th)) ** .7 * (np.sin(np.pi * y * th) > 0) + np.abs(np.sin(np.pi * y * th)) ** .7 * (np.sin(np.pi * y * th) <= 0)
    save('weave_n', normal(cv2.GaussianBlur(wv.astype(np.float32), (0, 0), .8), .9))
    save('sheet', C(146, 138, 192) * (1 + .05 * (n1 - .5) + .06 * (fl - .5))[..., None] * np.ones((N, N, 3)))
    save('teal', C(112, 190, 178) * (1 + .08 * (n1 - .5) + .06 * (fl - .5))[..., None] * np.ones((N, N, 3)))
    # terry towel
    t = fnoise(N, N, 190, 190, 2, 21); save('terry_n', normal(cv2.GaussianBlur(t, (0, 0), 1.0), 5.5))
    save('towel', C(56, 83, 132) * (.72 + .56 * t + .16 * (n1 - .5))[..., None] * np.ones((N, N, 3)))
    # denim
    tw = .5 + .5 * np.sin(2 * np.pi * (x * 150 + y * 150)); slub = fnoise(N, N, 6, 260, 3, 31)
    d = C(112, 116, 124) * (.72 + .34 * tw * slub + .5 * (fnoise(N, N, 4, 4, 4, 33) - .35) + .3 * (slub - .5))[..., None]
    save('denim', d); save('denim_n', normal(cv2.GaussianBlur(tw.astype(np.float32), (0, 0), .7), .8))
    # brown plaid flannel
    def band(v, c, w): return np.exp(-(((v * 4) % 1 - c) / w) ** 2)
    p = np.ones((N, N, 3), np.float32) * C(112, 72, 58)
    for v in (x, y):
        p = lerp(p, C(58, 38, 34), .62 * band(v, .3, .12)); p = lerp(p, C(188, 160, 138), .55 * band(v, .72, .035)); p = lerp(p, C(80, 50, 60), .4 * band(v, .55, .06))
    save('plaid', p * (.85 + .3 * fl)[..., None])
    save('cream', C(206, 200, 186) * (.95 + .1 * fl)[..., None] * np.ones((N, N, 3)))
    save('greycloth', C(120, 124, 134) * (.9 + .2 * fl)[..., None] * np.ones((N, N, 3)))
    # ballistic nylon
    save('nylon', C(24, 24, 28) * (.8 + .5 * fl)[..., None] * np.ones((N, N, 3)))

def galaxy():
    N = 1024; a = fnoise(N, N, 3, 3, 6, 41); b = fnoise(N, N, 4, 4, 5, 42); c = fnoise(N, N, 5, 5, 5, 43)
    sm = lambda v, lo, hi: np.clip((v - lo) / (hi - lo), 0, 1) ** 2
    g = np.ones((N, N, 3), np.float32) * C(18, 16, 44); g = lerp(g, C(62, 38, 140), sm(a, .42, .62)); g = lerp(g, C(206, 40, 140), sm(b, .55, .68)); g = lerp(g, C(230, 70, 80), sm(c, .60, .72) * .8); g = lerp(g, C(20, 60, 160), sm(1 - a, .52, .68))
    r = np.random.default_rng(3); st = np.zeros((N, N), np.float32); st[r.integers(0, N, 900), r.integers(0, N, 900)] = r.random(900) * 3
    save('galaxy', g + cv2.GaussianBlur(st, (0, 0), 1.0)[..., None])

def curtain():
    N = 1024; r = np.random.default_rng(6); k = 9; pal = [C(150, 118, 122), C(110, 122, 142), C(160, 150, 118), C(98, 120, 112), C(170, 128, 110), C(128, 110, 140)]
    g = np.zeros((N, N, 3), np.float32); s = N / k
    for i in range(k + 1):
        for j in range(k + 1):
            pts = np.array([[j * s, i * s], [(j + 1) * s, i * s + s * .3], [(j + .9) * s, (i + 1) * s], [(j - .1) * s, (i + .9) * s]]) + r.uniform(-s * .2, s * .2, (4, 2))
            cv2.fillPoly(g, [pts.astype(np.int32)], pal[r.integers(6)].tolist())
    g = lerp(g, C(150, 130, 130), (fnoise(N, N, 6, 6, 4, 7)) * .5); save('curtain', g)

def labels():
    # fictional print only
    rng = np.random.default_rng(8); u8 = lambda a: np.ascontiguousarray((np.clip(a, 0, 1) * 255).astype(np.uint8)); F = cv2.FONT_HERSHEY_SIMPLEX
    b = u8(np.ones((512, 1024, 3), np.float32) * C(222, 221, 217) * (.97 + .06 * fnoise(512, 1024, 8, 16, 4, 61))[..., None])
    ink = (60, 60, 66); red = (190, 60, 60)
    for i in range(9): cv2.putText(b, 'STORAGE CARTON  HANDLE WITH CARE  KEEP DRY'[:42 - i * 3], (30, 300 + i * 18), F, .34, ink, 1, cv2.LINE_AA)
    cv2.putText(b, 'ROOM 2  /  E', (640, 330), F, 1.1, ink, 2, cv2.LINE_AA); cv2.putText(b, 'DO NOT OPEN YET', (640, 380), F, .8, ink, 2, cv2.LINE_AA)
    for c in [(820, 90), (890, 130), (830, 170)]: cv2.circle(b, c, 34, red, 3, cv2.LINE_AA)
    cv2.rectangle(b, (420, 60), (560, 108), (12, 12, 14), -1); save('carton', b / 255)
    c = np.ones((512, 512, 3), np.float32) * C(170, 128, 86); c *= (.93 + .1 * fnoise(512, 512, 4, 120, 4, 62) + .05 * (fnoise(512, 512, 5, 5, 4, 63) - .5))[..., None]; save('cardboard', c)
    t = np.full((512, 128, 3), 238, np.uint8)
    for i in range(40):
        if rng.random() < .75: t[60 + i * 5:60 + i * 5 + rng.integers(1, 5), 18:110] = 20
    cv2.putText(t, 'ARN', (20, 330), F, 1.5, (20, 20, 20), 4, cv2.LINE_AA); cv2.putText(t, 'ONE WAY', (22, 370), F, .55, (20, 20, 20), 1, cv2.LINE_AA); save('tag', t / 255)

def steel():
    N = 512; n = fnoise(N, N, 220, 6, 3, 71); save('steel_r', .26 + .22 * n); save('steel', C(178, 180, 182) * (.94 + .1 * n)[..., None] * np.ones((N, N, 3)))
def misc():
    N = 1024; s = fnoise(N, N, 4, 4, 6, 81); save('stain', np.dstack([s] * 3))
    g = fnoise(N, N, 60, 60, 5, 82); g2 = fnoise(N, N, 5, 5, 4, 83)
    save('grass', lerp(C(72, 104, 26), C(146, 170, 60), np.clip(g * .9 + g2 * .5 - .2, 0, 1)))
    y, x = np.mgrid[0:N, 0:N] / N; br = ((y * 16).astype(int)); xx = (x * 8 + (br % 2) * .5) % 1; yy = (y * 16) % 1
    m = np.clip(np.minimum(np.minimum(xx, 1 - xx) * 2.2, np.minimum(yy, 1 - yy)) / .10, 0, 1).astype(np.float32); m = cv2.GaussianBlur(m, (0, 0), 1.5)
    ids = (br * 31 + ((x * 8 + (br % 2) * .5) % 8).astype(int) * 17) % 97 / 97.0
    b = lerp(C(150, 78, 58), C(98, 48, 40), ids.astype(np.float32)); b = b * (.75 + .5 * fnoise(N, N, 60, 60, 4, 84))[..., None]
    save('brick', lerp(C(150, 146, 138) * (.8 + .4 * g)[..., None], b, m)); save('brick_n', normal(m * 1.5 + fnoise(N, N, 80, 80, 3, 85) * .5, 2.0))

if __name__ == '__main__':
    with ProcessPoolExecutor(4) as ex:
        for f in [ex.submit(j) for j in (floor, wall, mahogany, cloths, galaxy, curtain, labels, steel, misc)]: f.result()
    print('textures:', len(os.listdir(OUT)))
