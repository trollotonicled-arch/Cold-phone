"""Which UV island each lightmap texel belongs to. The denoiser mistakes noise on narrow strips (skirting, door
trim, chair spindles) for texture, so those islands get a second blur that never crosses an island border.
python islands.py  -> build/ids_ATLAS.npy (0 = empty)"""
import os, sys, numpy as np, cv2
B = os.environ['CP_BUILD']; SH = 4
MESH = []; SEAM = []
def make():
    import bpy; from uv import ATLAS; from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    bpy.ops.wm.open_mainfile(filepath=B + '/scene_uv.blend')
    for g, N in ATLAS.items():
        im = np.zeros((N, N), np.int32); base = 0
        for o in [o for o in bpy.data.objects if o.get('group') == g and o.name != 'leghair']:
            me = o.data; n = len(me.loops); uv = np.empty(n * 2, np.float32); me.uv_layers['UV1'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2); vi = np.empty(n, np.int32); me.loops.foreach_get('vertex_index', vi); st = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_start', st); ct = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('loop_total', ct)
            key = np.stack([vi, np.round(uv[:, 0] * N * 8).astype(np.int64), np.round(uv[:, 1] * N * 8).astype(np.int64)], 1); _, ku = np.unique(key, axis=0, return_inverse=True); ku = ku.ravel(); K = ku.max() + 1; f = np.repeat(np.arange(len(st)), ct); c, lab = connected_components(coo_matrix((np.ones(n), (f, len(st) + ku)), shape=(len(st) + K,) * 2), directed=False)
            px = np.stack([uv[:, 0] * N - .5, (1 - uv[:, 1]) * N - .5], 1); q = np.round(px * (1 << SH)).astype(np.int32)
            for k in range(len(st)): cv2.fillPoly(im, [q[st[k]:st[k] + ct[k]]], int(base + lab[k] + 1), cv2.LINE_8, SH)
            if g == 'shell':   # edges where two flat pieces of the same wall meet
                co = np.array([v.co[:] for v in me.vertices]); pn = np.array([q.normal[:] for q in me.polygons]); E = {}
                for k in range(len(st)):
                    for j in range(ct[k]):
                        x, y = st[k] + j, st[k] + (j + 1) % ct[k]; A, C = co[vi[x]], co[vi[y]]; L = np.linalg.norm(A - C)
                        if L < .25: continue
                        ka, kc = tuple(np.round(A, 3)), tuple(np.round(C, 3)); fl = ka > kc; u, w = (y, x) if fl else (x, y); E.setdefault((min(ka, kc), max(ka, kc)), []).append((k, px[u], px[w], int(base + lab[k] + 1)))
                for v in E.values():
                    for i in range(len(v)):
                        for j in range(i): 
                            if v[i][3] != v[j][3] and pn[v[i][0]] @ pn[v[j][0]] > .999: SEAM.append((v[i][3], v[j][3], v[i][1], v[i][2], v[j][1], v[j][2]))
            base += c
            if g == 'body': MESH.append((np.array([v.co[:] for v in me.vertices], np.float32), vi, st, ct, px.astype(np.float32)))
        np.save(f'{B}/ids_{g}.npy', im); print(g, N, base, 'islands, cover %.2f' % (im > 0).mean(), flush=True)
    import pickle; pickle.dump(MESH, open(B + '/mesh_body.pkl', 'wb')); pickle.dump(SEAM, open(B + '/seams.pkl', 'wb')); print('seams', len(SEAM))
def smooth(a, ids):
    """a: HxWx3 linear light"""
    from scipy.ndimage import find_objects, distance_transform_edt
    if ids.shape != a.shape[:2]: ids = cv2.resize(ids.astype(np.float32), a.shape[1::-1], interpolation=cv2.INTER_NEAREST).astype(np.int32)
    out = a.copy()
    for i, sl in enumerate(find_objects(ids)):
        if sl is None: continue
        m = (ids[sl] == i + 1); mp = np.pad(m, 1); r = distance_transform_edt(mp).max(); s = 6. if r < 5 else 4.5 if r < 12 else 3. if r < 24 else 1.6 if r < 40 else 0
        if not s:
            # wide surface: the denoiser did well inside, only the rim still carries noise
            d = distance_transform_edt(mp)[1:-1, 1:-1]; x = a[sl]
            # leftover fireflies: small spots much brighter than anything around them (borders filled from inside first)
            f = distance_transform_edt(d < 3, return_distances=False, return_indices=True); L = x[tuple(f)].mean(2).astype(np.float32); op = cv2.GaussianBlur(cv2.morphologyEx(L, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)), borderType=cv2.BORDER_REPLICATE), (0, 0), 3, borderType=cv2.BORDER_REPLICATE); x = x * np.clip(op * 1.06 / np.maximum(x.mean(2), 1e-7), .1, 1)[..., None]; out[sl] = np.where(m[..., None], x, out[sl]); G = lambda v, q: cv2.GaussianBlur(v, (0, 0), q, borderType=cv2.BORDER_CONSTANT); x = out[sl]
            for lo, hi, q, fade, dn, up in ((3, 60, 9., (26, 12), .80, 1.2), (4, 14, 4., (7, 4), .75, 1.25)):   # blotches in a wide rim first, then the last few texels
                inner = (m & (d >= lo) & (d < hi)).astype(np.float32); W = G(inner, q); y = G(x * inner[..., None], q) / np.maximum(W, 1e-4)[..., None]; k = (np.clip((fade[0] - d) / fade[1], 0, 1) * (W > .01) * m)[..., None]; x = x * (1 - k) + (.35 * np.clip(x, y * dn, y * up) + .65 * y) * k
            out[sl] = np.where(m[..., None], x, out[sl]); continue
        x = a[sl]; w = m.astype(np.float32); bl = lambda v, s: cv2.GaussianBlur(v, (0, 0), s, borderType=cv2.BORDER_CONSTANT); W = np.maximum(bl(w, s), 1e-4); x = x * w[..., None]; mu = bl(x, s) / W[..., None]; x = np.minimum(x, mu * 2.2 + 1e-4); y = bl(x, s) / W[..., None]; out[sl][m] = y[m]
    j = distance_transform_edt(ids == 0, return_distances=False, return_indices=True); return out[tuple(j)]
def seams(a, ids, R=70):
    """pieces of one flat wall are separate islands; make their light agree where they touch, fading the correction inward"""
    import pickle; f = a.shape[0] / ids.shape[0]; ids = ids if f == 1 else cv2.resize(ids.astype(np.float32), a.shape[1::-1], interpolation=cv2.INTER_NEAREST).astype(np.int32); H, W = ids.shape; R *= f; a = a.copy()
    for _ in range(2):
        for ia, ib, a0, a1, b0, b1 in pickle.load(open(B + '/seams.pkl', 'rb')):
            n = 64; t = np.linspace(.02, .98, n)[:, None]; side = []
            for i, p, q in ((ia, a0, a1), (ib, b0, b1)):
                p, q = np.array(p, float) * f, np.array(q, float) * f; d = (q - p) / max(np.linalg.norm(q - p), 1e-6); nn = np.array([-d[1], d[0]]); m = (p + q) / 2 + nn * 4 * f; ok = 0 <= int(m[1]) < H and 0 <= int(m[0]) < W and ids[int(round(m[1])), int(round(m[0]))] == i; nn = nn if ok else -nn; L = np.mean([bil(a, p + (q - p) * t + nn * k * f) for k in (3, 5, 7)], 0); L = cv2.GaussianBlur(L.astype(np.float32), (1, 0) if False else (1, 13), 3, borderType=cv2.BORDER_REPLICATE); side.append((i, p, q, d, nn, np.maximum(L, 1e-6)))
            T = np.sqrt(side[0][5] * side[1][5])
            for i, p, q, d, nn, L in side:
                c = np.clip(T / L, .5, 2.); ln = np.linalg.norm(q - p); x0, y0 = np.floor(np.minimum(np.minimum(p, q), np.minimum(p, q) + nn * R)).astype(int).clip(0) ; x1, y1 = np.ceil(np.maximum(np.maximum(p, q), np.maximum(p, q) + nn * R)).astype(int) + 2; x1, y1 = min(x1, W), min(y1, H)
                Y, X = np.mgrid[y0:y1, x0:x1]; r = np.stack([X - p[0], Y - p[1]], -1); s_ = r @ d / ln; h = r @ nn; k = np.clip(1 - np.maximum(h, 0) / R, 0, 1) ** 2 * (h > -3) * (ids[y0:y1, x0:x1] == i); idx = np.clip(s_ * (n - 1), 0, n - 1).astype(int); a[y0:y1, x0:x1] *= 1 + (c[idx] - 1) * k[..., None]
    return a
def bil(a, p):
    x, y = np.clip(p[:, 0], 0, a.shape[1] - 1.001), np.clip(p[:, 1], 0, a.shape[0] - 1.001); i, j = x.astype(int), y.astype(int); u, v = (x - i)[:, None], (y - j)[:, None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v
def vsmooth(a, it=2):
    """skin and clothes: move the light onto the vertices, drop outliers against the neighbours in 3D, paint it back.
    Removes seams and the dark slivers left where cloth passes under itself."""
    import pickle; from scipy.sparse import coo_matrix; from scipy.ndimage import distance_transform_edt; H, W = a.shape[:2]; out = np.zeros_like(a); cov = np.zeros((H, W), bool)
    for co, vi, st, ct, px in pickle.load(open(B + '/mesh_body.pkl', 'rb')):
        nv = len(co); f = np.repeat(np.arange(len(st)), ct); cen = np.stack([np.bincount(f, px[:, k]) / ct for k in (0, 1)], 1); acc = 0; pts = [(cen[f] * (1 - t) + px * t) for t in (.15, .5, .8)]
        for p in pts: acc = acc + bil(a, p)
        fc = np.stack([np.bincount(f, acc[:, k]) / ct / 3 for k in range(3)], 1); inc = coo_matrix((np.ones(len(vi)), (vi, f)), shape=(nv, len(st))).tocsr(); adj = (inc @ inc.T).tocsr(); adj.data[:] = 1; ring = (adj @ adj).tocsr(); v = inc @ fc / np.maximum(inc.sum(1).A1 if hasattr(inc.sum(1), 'A1') else np.asarray(inc.sum(1)).ravel(), 1)[:, None]; L = v.mean(1); med = np.array([np.median(L[ring.indices[ring.indptr[i]:ring.indptr[i + 1]]]) if ring.indptr[i + 1] > ring.indptr[i] else L[i] for i in range(nv)]); k = np.clip(L, med * .72, med * 1.3) / np.maximum(L, 1e-7); v = v * np.clip(k, .2, 50)[:, None]; v[L < med * .3] = np.nan
        for _ in range(4):
            bad = np.isnan(v[:, 0]);
            if not bad.any(): break
            z = np.where(bad[:, None], 0, v); w = np.asarray(ring @ (~bad).astype(float)).ravel(); n = (ring @ z) / np.maximum(w, 1e-6)[:, None]; v = np.where(bad[:, None], np.where(w[:, None] > 0, n, np.nan), v)
        v = np.nan_to_num(v); d = np.maximum(np.asarray(adj.sum(1)).ravel(), 1)[:, None]
        for _ in range(it): v = .4 * v + .6 * (adj @ v) / d
        for i in range(len(st)):
            q, c = px[st[i]:st[i] + ct[i]], v[vi[st[i]:st[i] + ct[i]]]
            for j in range(1, ct[i] - 1):
                A, Bb, C = q[0], q[j], q[j + 1]; x0, y0 = np.floor(np.minimum(np.minimum(A, Bb), C)).astype(int) - 1; x1, y1 = np.ceil(np.maximum(np.maximum(A, Bb), C)).astype(int) + 2; x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H); D = (Bb[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (Bb[1] - A[1])
                if abs(D) < 1e-6 or x1 <= x0 or y1 <= y0: continue
                X, Y = np.meshgrid(np.arange(x0, x1) - A[0], np.arange(y0, y1) - A[1]); b1 = (X * (C[1] - A[1]) - (C[0] - A[0]) * Y) / D; b2 = ((Bb[0] - A[0]) * Y - X * (Bb[1] - A[1])) / D; m = (b1 > -.05) & (b2 > -.05) & (b1 + b2 < 1.05); b1, b2 = b1[m][:, None], b2[m][:, None]; out[y0:y1, x0:x1][m] = np.maximum(c[0] * (1 - b1 - b2) + c[j] * b1 + c[j + 1] * b2, 0); cov[y0:y1, x0:x1] |= m
    j = distance_transform_edt(~cov, return_distances=False, return_indices=True); return out[tuple(j)]
if __name__ == '__main__': make()
