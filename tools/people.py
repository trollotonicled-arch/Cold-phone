"""Legs on the bed, the reaching hand (shape keys = grips), and the figure. Skin is painted in UV space from 3D position."""
import bpy, numpy as np, os, cv2, math
from scipy.ndimage import map_coordinates
import body as B
from body import rx, ry, rz, rax
def n3(p, f, seed, oct=4):
    g = np.random.default_rng(seed).random((32, 32, 32)).astype(np.float32); o = np.zeros(p.shape[:-1], np.float32); a = 1; t = 0
    for _ in range(oct): o += a * map_coordinates(g, np.moveaxis(p * f, -1, 0) % 32, order=1, mode='grid-wrap'); t += a; a *= .5; f *= 2.03
    return o / t
def smart_uv(o, margin=.004):
    bpy.context.view_layer.objects.active = o; [x.select_set(x == o) for x in bpy.context.scene.objects]; l = o.data.uv_layers.get('UV0') or o.data.uv_layers.new(name='UV0'); o.data.uv_layers.active = l
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=margin); bpy.ops.object.mode_set(mode='OBJECT')
def raster(o, N):
    """position + normal maps over UV0"""
    me = o.data; me.calc_loop_triangles(); T = me.loop_triangles; nt = len(T); vi = np.zeros(nt * 3, int); li = np.zeros(nt * 3, int); T.foreach_get('vertices', vi); T.foreach_get('loops', li)
    co = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); no = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get('normal', no); no = no.reshape(-1, 3); uv = np.zeros(len(me.loops) * 2); me.uv_layers['UV0'].data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    P = np.zeros((N, N, 6), np.float32); mk = np.zeros((N, N), bool); tri = np.stack([uv[li][:, 0] * N - .5, (1 - uv[li][:, 1]) * N - .5], 1).reshape(-1, 3, 2); D = np.hstack([co, no])[vi].reshape(-1, 3, 6)
    for t, d in zip(tri, D):
        lo = np.floor(t.min(0) - 1).astype(int).clip(0, N - 1); hi = np.ceil(t.max(0) + 1).astype(int).clip(0, N - 1); ys, xs = np.mgrid[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]; a, b, c = t; det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(det) < 1e-9: continue
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / det; w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / det; w2 = 1 - w0 - w1; e = -.12; m = (w0 >= e) & (w1 >= e) & (w2 >= e)
        P[ys[m], xs[m]] = w0[m, None] * d[0] + w1[m, None] * d[1] + w2[m, None] * d[2]; mk[ys[m], xs[m]] = True
    return P, mk
C = lambda *c: np.array(c, np.float32) / 255
def mix(a, b, t): return a + (b - a) * t[..., None]
def paint(o, name, N, red, nails, base=(182, 138, 113), seed=0, veins=.5, hairshadow=None):
    if os.path.exists(f"{os.environ['CP_BUILD']}/tex/{name}.png") and not os.environ.get('REPAINT'): return
    P, mk = raster(o, N); p, n = P[..., :3], P[..., 3:]; n = n / (np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9); c = np.ones((N, N, 3), np.float32) * C(*base)
    a = n3(p, 26, seed + 1); b = n3(p, 85, seed + 2); f = n3(p, 420, seed + 3, 3); c = c * (1 + .20 * (a - .5) + .13 * (b - .5) + .14 * (f - .5))[..., None]
    c = mix(c, C(196, 120, 100), np.clip((n3(p, 48, seed + 4) - .5) * 1.5, 0, .35)); c = mix(c, C(150, 118, 84), np.clip((n3(p, 34, seed + 5) - .52) * 1.6, 0, .30))
    v = np.abs(n3(p, 22, seed + 6, 2) - .5); c = mix(c, C(118, 116, 120), veins * .34 * np.clip(1 - v / .018, 0, 1) * np.clip((n3(p, 12, seed + 7, 2) - .42) * 5, 0, 1))
    for q, r, k in red: c = mix(c, C(198, 112, 96), k * np.exp(-((p - np.array(q)) ** 2).sum(-1) / (r * r)))
    fr = n3(p, 160, seed + 8, 2); c = mix(c, C(120, 78, 56), np.clip((fr - .74) * 7, 0, .45))   # freckles
    if hairshadow is not None: c = mix(c, C(92, 70, 58), hairshadow(p, n) * (.25 + .5 * n3(p, 300, seed + 9, 2)))
    rough = .52 + .16 * (f - .5) + .1 * (b - .5)
    for ctr, d, up, la, lb in nails:
        s = np.cross(d, up); q = p - ctr; u = (q @ s) / la; w = (q @ d) / lb; r = np.abs(u) ** 2.6 + np.abs(w) ** 2.6; face = np.clip((n @ up - .15) * 5, 0, 1); near = np.clip(((q @ up) + .008) * 400, 0, 1); m = np.clip((1 - r) * 7, 0, 1) * face * near
        rim = np.clip(1 - np.abs(r - 1.05) / .32, 0, 1) * face * near; c = mix(c, C(134, 82, 68), rim * .55); nl = mix(np.ones_like(c) * C(214, 164, 148), C(236, 218, 204), np.clip((w - .62) * 6, 0, 1)); nl = mix(nl, C(230, 196, 184), np.clip((-w - .55) * 4, 0, .7)); c = mix(c, nl, m); rough = rough + (.28 - rough) * m
    c = np.clip(c, 0, 1); k = (~mk).astype(np.uint8); im = (c[..., ::-1] * 255).astype(np.uint8); im = cv2.inpaint(im, cv2.dilate(k, None) & (cv2.distanceTransform(k, cv2.DIST_L2, 3) < 6).astype(np.uint8), 3, cv2.INPAINT_TELEA); cv2.imwrite(f"{os.environ['CP_BUILD']}/tex/{name}.png", im)
def strands(name, pts, nrm, flow, L, w, mat, S, group, seed):
    rng = np.random.default_rng(seed); V = []; F = []
    for p, n, d in zip(pts, nrm, flow):
        l = L * rng.uniform(.45, 1.25); d = d + rng.normal(0, .35, 3); d -= n * (d @ n); d /= np.linalg.norm(d) + 1e-9; s = np.cross(d, n); w_ = w * rng.uniform(.7, 1.2); b = len(V)
        for t, k in ((0, 1), (.5, .8), (1, .15)): q = p + d * l * t + n * l * (.42 * t - .10 * t * t); V += [q - s * w_ * k / 2, q + s * w_ * k / 2]
        F += [(b, b + 1, b + 3, b + 2), (b + 2, b + 3, b + 5, b + 4)]
    return S.npmesh(name, V, F, mat, group, box=1, smooth=False)
def scatter(V, F, w, n, seed):
    rng = np.random.default_rng(seed); F = np.array(F); a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; N = np.cross(b - a, c - a); A = np.linalg.norm(N, axis=1); pr = A * w[F].mean(1); i = rng.choice(len(F), n, p=pr / pr.sum()); u = rng.random((n, 2)); u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
    return a[i] + (b - a)[i] * u[:, :1] + (c - a)[i] * u[:, 1:], N[i] / A[i, None]

def legs(S):
    import sims; b, P, u, V, F = sims.legmesh(); vis = V[:, 1] > sims.hemline(b, P) - .09; F = [f for f in F if all(vis[i] for i in f)]; o = S.npmesh('legs', V, F, 'dark', 'body', sub=1); o.data.materials.clear(); smart_uv(o)
    raw = b.pose_last; raw = np.stack([-raw[:, 0], -raw[:, 2], -raw[:, 1]], 1); off = (P - raw)[0]; J = lambda n, w='head': np.array([1, -1, -1]) * np.array(b.bone(n, w))[[0, 2, 1]] * np.array([-1, 1, 1]) + off; red = []; nails = []
    for s in 'LR':
        red += [(J('foot.' + s) + [0, .03, -.03], .05, .55), (J('lowerleg01.' + s) + [0, 0, .05], .06, .35)]
        for t in range(1, 6):
            last = f'toe{t}-{2 if t == 1 else 3}.{s}'; h, e = J(last), J(last, 'tail'); d = (e - h) / np.linalg.norm(e - h); red.append((e, .016, .6)); up = np.array([0, -1.0, .35]); up -= d * (up @ d); up /= np.linalg.norm(up); nails.append((e - d * .004 + up * .006, d, up, .0085 if t == 1 else .0048, .0085 if t == 1 else .0048))
    paint(o, 'skin_legs', 2048, red, nails, seed=3, veins=.8, hairshadow=lambda p, n: np.clip((p[..., 1] - 1.12) * 8, 0, 1) * np.clip((1.62 - p[..., 1]) * 14, 0, 1) * np.clip(n[..., 2] + .5, 0, 1) * .55)
    S.mat('skin_legs', tex='skin_legs', rough=.52, spec=.35); o.data.materials.append(S.MATS['skin_legs'])
    ui = np.array(u); w = b.W[ui]; shin = sum(w[:, b.idx[f'{k}.{s}']] for k in ('lowerleg01', 'lowerleg02') for s in 'LR') + .25 * sum(w[:, b.idx[f'upperleg02.{s}']] for s in 'LR'); toes = sum(w[:, b.idx[f'toe{t}-1.{s}']] for t in (1, 2, 3) for s in 'LR')
    m = o.data; vn = np.zeros((len(V), 3)); up = np.clip(V[:, 2] - .5, 0, .2) / .2; ww = np.clip(shin, 0, 1) * (.15 + up) + .35 * toes; ww[V[:, 1] < 1.0] = 0; p, n = scatter(V, F, ww, 3600, 5); p = p - n * .0008
    S.mat('hair', (44, 31, 24), rough=.55, double=True, spec=.3); strands('leghair', p, n, np.tile([0., .95, -.25], (len(p), 1)), .0125, .00016, 'hair', S, 'body', 6)
    d = np.load(S.CACHE + '/shorts.npz', allow_pickle=True); so = S.npmesh('shorts', d['v'], [list(x) for x in d['f']], 'denim', 'body', uv=(d['rest'][:, :2] / .30)); shirt(S)
def shirt(S):
    """the hem of the T-shirt you are lying in: a draped half tube from the ribs to just over the waistband"""
    nu, nv = 96, 90; t = np.linspace(0, 1, nu); y = np.linspace(.02, .845, nv); T, Y = np.meshgrid(t, y); rng = np.random.default_rng(12); a = np.pi * T; hw = np.interp(Y, [.02, .30, .55, .70, .85], [.215, .20, .182, .180, .192]); top = np.interp(Y, [.02, .25, .45, .62, .75, .85], [.785, .792, .785, .782, .781, .779]); base = .523
    c, s = np.cos(a), np.sin(a); X = 1.44 - hw * np.sign(c) * np.abs(c) ** .86; Z = base + (top - base) * np.abs(s) ** .74; f = np.zeros_like(X)
    for _ in range(38):  # soft tension folds, mostly along the body, gathering toward the hem
        u0, v0, L, w, k, sl = rng.random(), rng.uniform(.0, .9), rng.uniform(.10, .30), rng.uniform(.010, .026), rng.uniform(-.007, .015), rng.uniform(-.55, .55); d = (T - u0) * .62 - sl * (Y - v0); f += k * np.exp(-(d / w) ** 2 - ((Y - v0) / L) ** 2)
    f += .0045 * np.sin(T * 41 + 2.2 * np.sin(Y * 7)) * np.clip((Y - .60) / .24, 0, 1) ** 2 + .003 * np.sin(Y * 26 + 5 * T) * np.sin(T * 9 + 1); e = np.clip(np.minimum(T, 1 - T) / .07, 0, 1); f *= e; Y = Y + .012 * np.sin(T * 7 + 1) * (Y / .845) ** 6
    P0 = np.stack([X - c * (f + .003), Y, Z + s * (f + .003)], -1); hem = P0[-1].copy(); r1 = hem + [0, .0035, -.0035]; r2 = hem + [0, -.004, -.009]; r3 = hem + [0, -.05, -.010]; V = np.concatenate([P0, r1[None], r2[None], r3[None]]).reshape(-1, 3); q = nv + 3; F = [(j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i, j * nu + i) for j in range(q - 1) for i in range(nu - 1)]
    vv = np.concatenate([Y[:, 0], [.856, .862, .91]]); uv = np.stack([np.tile(t * .62, q), np.repeat(vv, nu)], 1) / .30; return S.npmesh('shirt', V, F, 'greycloth', 'body', uv=uv)

def hand(S):
    b = B.Body(tall=-.05); s = 'R'; H = lambda n, w='head': getattr(b, w)[b.idx[n + '.R']]; O = H('wrist'); Y = H('finger3-1') - O; Y /= np.linalg.norm(Y); Z = np.cross(H('finger2-1') - O, H('finger5-1') - O); Z -= Y * (Z @ Y); Z /= np.linalg.norm(Z); X = np.cross(Y, Z)
    if (H('finger1-2') - O) @ X > 0: Z, X = -Z, -X
    Cn = np.stack([X, Y, Z]); can = lambda q: (q - O) @ Cn.T; names = b.names; sel = ['lowerarm01', 'lowerarm02', 'wrist'] + [f'metacarpal{i}' for i in range(1, 5)] + [f'finger{i}-{j}' for i in range(1, 6) for j in range(1, 4)]; m = sum(b.W[:, b.idx[n + '.R']] for n in sel) > .5; m[13380:] = False; F = b.faces_where(m); u = sorted({v for f in F for v in f}); mp = {v: i for i, v in enumerate(u)}; F2 = [[mp[v] for v in f] for f in F]
    def pose(flex, spread=(0, 0, 0, 0), thumb=(0, 0, 0, 0, 0), wrist=(0, 0, 0)):
        """flex per finger [(mcp, pip, dip)] index..little; thumb = (oppose about Y, in about Z, flex1, flex2, flex3)"""
        r = {}; W = lambda c: Cn.T @ c @ Cn
        for i, (f, sp) in enumerate(zip(flex, spread)):
            for j, a in enumerate(f):
                n = f'finger{i + 2}-{j + 1}'; d = can(H(n, 'tail')) - can(H(n)); d /= np.linalg.norm(d); ax = np.cross(d, [0, 0, 1.0]); ax /= np.linalg.norm(ax); q = rax(ax, -a); r[n + '.R'] = W(rz(sp) @ q if j == 0 else q)
        o_, in_, f1, f2, f3 = thumb; td = can(H('finger1-2', 'tail')) - can(H('finger1-2')); td /= np.linalg.norm(td); tax = np.cross(td, [.55, 0, .83]); tax /= np.linalg.norm(tax); r['finger1-1.R'] = W(ry(o_) @ rz(in_) @ rax(tax, f1)); r['finger1-2.R'] = W(rax(tax, f2)); r['finger1-3.R'] = W(rax(tax, f3))
        r['wrist.R'] = W(rx(wrist[0]) @ ry(wrist[1]) @ rz(wrist[2])); return can(b.pose(r)[u])
    K = dict(relaxed=pose([(16, 22, 12), (20, 26, 14), (24, 28, 14), (28, 28, 14)], (2, 0, -1, -3), (14, -30, 6, 10, 10)), open=pose([(4, 10, 6), (3, 9, 6), (5, 10, 6), (8, 12, 8)], (6, 1, -4, -9), (6, -14, 0, 4, 4), (-8, 0, 0)),
             grip=pose([(58, 62, 34), (62, 64, 36), (64, 64, 36), (66, 62, 34)], (0, 0, 0, 0), (30, -34, 8, 22, 26), (-14, 0, 0)), point=pose([(6, 8, 5), (62, 76, 40), (68, 78, 40), (70, 74, 40)], (0, 0, 0, 0), (34, -40, 10, 30, 30), (-6, 0, 0)),
             hook=pose([(30, 58, 34), (34, 60, 36), (38, 60, 36), (42, 58, 34)], (3, 0, -2, -4), (20, -34, 6, 14, 14), (-10, 0, 0)))
    o = S.npmesh('hand', K['relaxed'], F2, 'dark', 'dyn'); o.data.materials.clear(); me = o.data; smart_uv(o)
    red = []; nails = []; b.pose({}); rest = o.copy(); rest.data = o.data.copy(); bpy.context.collection.objects.link(rest); rest.data.vertices.foreach_set('co', can(b.V[u]).ravel()); rest.data.update()
    for i in range(1, 6):
        h, e = can(H(f'finger{i}-3')), can(H(f'finger{i}-3', 'tail')); d = (e - h) / np.linalg.norm(e - h); up = np.array([0, 0, 1.0]) if i > 1 else np.array([-.62, 0, .78]); up -= d * (up @ d); up /= np.linalg.norm(up); w = [0, .0078, .0060, .0064, .0060, .0050][i]; nails.append((e - d * .0055 + up * .0055, d, up, w, w * 1.18)); red += [(e, .012, .55)] + [(can(H(f'finger{i}-{j}')) + up * .006, .010, .5) for j in (1, 2, 3)]
    paint(rest, 'skin_hand', 1024, red, nails, seed=9, veins=1.0); bpy.data.objects.remove(rest)
    S.mat('skin_hand', tex='skin_hand', rough=.5, spec=.35); me.materials.append(S.MATS['skin_hand']); o.shape_key_add(name='Basis')
    for k in ('open', 'grip', 'point', 'hook'): sk = o.shape_key_add(name=k); sk.data.foreach_set('co', K[k].ravel())
    # one static hand per grip: fingers curled round a door edge
    e = S.npmesh('fingers', K['hook'], F2, 'skin_hand', 'dyn', uv=None); l = e.data.uv_layers.new(name='UV0'); a = np.zeros(len(me.loops) * 2); me.uv_layers['UV0'].data.foreach_get('uv', a); l.data.foreach_set('uv', a)

def align(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = a @ b; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K + K @ K / (1 + c)
def figure(S):
    b = B.Body(tall=.22, weight='minweight'); r = {}; hd = lambda n: b.head[b.idx[n]]
    def aim(chain, d1, Rp, tw=np.eye(3)): d0 = hd(chain[1]) - hd(chain[0]); q = align(d0, Rp.T @ np.array(d1, float)) @ tw; r[chain[0]] = q; return Rp @ q
    R = aim(('upperarm01.R', 'lowerarm01.R'), (-.30, -.42, -.80), np.eye(3)); aim(('lowerarm01.R', 'wrist.R'), (.62, -.40, 1.0), R); L = aim(('upperarm01.L', 'lowerarm01.L'), (.13, .02, -1), np.eye(3)); aim(('lowerarm01.L', 'wrist.L'), (.03, -.10, -1), L)
    for i in range(2, 6):
        for j, a in enumerate((38, 52, 30)): n = f'finger{i}-{j + 1}'; [r.__setitem__(f'{n}.{s}', rax(np.cross(b.tail[b.idx[f"{n}.{s}"]] - hd(f'{n}.{s}'), hd(f'finger5-1.{s}') - hd(f'finger2-1.{s}')) @ np.eye(3) * 0 + (hd(f'finger5-1.{s}') - hd(f'finger2-1.{s}')), (-1 if s == 'R' else 1) * a * (.35 if s == 'L' else 1))) for s in 'LR']
    r['head'] = rz(4) @ rx(9); r['neck01'] = rx(4); r['upperleg01.L'] = ry(3); r['upperleg01.R'] = ry(-3); P = b.pose(r); z0 = P[:13380, 2].min(); P[:, 2] -= z0
    W = lambda *k: sum(b.W[:, i] for n, i in b.idx.items() if any(n.startswith(q) for q in k)); bodym = np.arange(len(P)) < 13380
    m = S.npmesh('fig_body', P[:13380], b.F, 'dark', 'fig', box=.25, sub=0); m.data.materials.clear(); m.data.materials.append(S.mat('skin_fig', (168, 134, 116), rough=.55, spec=.3))
    nn = np.zeros(13380 * 3); m.data.vertices.foreach_get('normal', nn); nn = nn.reshape(-1, 3)
    from mathutils import Vector, noise
    def drape(V, F, groups, z1, flare):
        """cloth hangs straight down from the widest place above it instead of hugging the body; hems become even loops"""
        from collections import Counter; E = Counter(tuple(sorted((f[i], f[(i + 1) % len(f)]))) for f in F for i in range(len(f))); nb = [set() for _ in V]; rim = {}
        for (i, j), c in E.items():
            nb[i].add(j); nb[j].add(i)
            if c == 1: rim.setdefault(i, []).append(j); rim.setdefault(j, []).append(i)
        ri = np.array([i for i in rim if len(rim[i]) == 2]); ra = np.array([rim[i] for i in ri])
        for _ in range(60): V[ri] = V[ri] * .5 + V[ra].mean(1) * .5
        import scipy.sparse as sp; i = np.repeat(np.arange(len(V)), [len(n) for n in nb]); j = np.array([q for n in nb for q in n]); A = sp.coo_matrix((np.ones(len(i)), (i, j)), shape=(len(V),) * 2).tocsr(); d = np.asarray(A.sum(1)); fr = np.ones(len(V), bool); fr[ri] = False
        def relax(n):
            for _ in range(n): V[fr] = (V * .5 + (A @ V) / d * .5)[fr]
        relax(6)
        for g in groups:
            g = np.where(g & (V[:, 2] < z1 + .10))[0]; c = V[g][:, :2]; cx = np.array([c[np.abs(V[g, 2] - z) < .04].min(0) + c[np.abs(V[g, 2] - z) < .04].max(0) for z in V[g, 2]]) / 2; q = c - cx; r = np.hypot(*q.T); th = np.arctan2(q[:, 1], q[:, 0]); o = np.argsort(-V[g, 2]); H = np.zeros(48); zl = np.zeros(48)
            for i in o:
                b0 = int((th[i] + np.pi) / (2 * np.pi) * 48) % 48; z = V[g[i], 2]; t = max(H[(b0 + e) % 48] * (1 - .01 * abs(e)) + flare * max(0, zl[(b0 + e) % 48] - z) for e in (-1, 0, 1)); w = np.clip((z1 + .04 - z) / .12, 0, 1); n = r[i] + (max(r[i], t) - r[i]) * w; H[b0] = max(n, H[b0] + flare * max(0, zl[b0] - z)); zl[b0] = z; fold = 1 + .035 * w * np.sin(th[i] * 7 + 3 * np.sin(z * 9)) * np.clip((z1 - z) / .3, 0, 1); V[g[i], :2] = cx[i] + q[i] / max(r[i], 1e-5) * n * fold
        relax(4); return V
    MK = {}
    def cloth(name, mask, off, mat, k, hang=None):
        MK[name] = mask
        u = np.where(mask[:13380])[0]; F = b.faces_where(np.isin(np.arange(len(P)), u)); us = sorted({v for f in F for v in f}); mp = {v: i for i, v in enumerate(us)}; V = P[us] + nn[us] * off; V = V + np.array([n * (k * noise.noise(Vector((p[0] * 9, p[1] * 9, p[2] * 14)))) for p, n in zip(V, nn[us])]); V = hang(V, [[mp[v] for v in f] for f in F], us) if hang else V; S.npmesh(name, V, [[mp[v] for v in f] for f in F], mat, 'fig', box=.3, sub=1)
    zz = P[:, 2]; hipz = b.bone('upperleg01.L')[2] - z0; knee = b.bone('lowerleg01.L')[2] - z0; neck = b.bone('neck01')[2] - z0; arm = W('lowerarm', 'wrist', 'finger', 'metacarpal'); ua = W('upperarm02')
    cloth('fig_shirt', bodym & (zz > hipz - .09) & (zz < neck + .035) & (arm < .3) & (W('head', 'neck02', 'neck03', 'jaw', 'oris', 'special', 'tongue') < .3) & ~((P[:, 1] < b.bone('head')[1] - .02) & (zz > neck - .012)), .016, 'greycloth', .008, lambda V, F, us: drape(V, F, [sum(b.W[us, i] for n, i in b.idx.items() if n.startswith(('upperarm', 'lowerarm'))) < .35], b.bone('spine02')[2] - z0 + .06, .06)); cloth('fig_shorts', bodym & (zz < hipz + .10) & (zz > knee - .02) & (arm + ua < .3) & (W('wrist', 'finger') < .1), .022, 'denim', .010, lambda V, F, us: drape(V, F, [(V[:, 0] > V[:, 0].mean()) & (V[:, 2] < hipz - .03), (V[:, 0] <= V[:, 0].mean()) & (V[:, 2] < hipz - .03)], hipz - .10, .045))
    hc = b.bone('head') - [0, 0, z0]; V13 = P[:13380]; eye = P[sorted({v for q in b.sect['helper-l-eye'] for v in q})].mean(0); hw = b.W[:13380, b.idx['head']]
    lim = eye[2] + .045 - np.clip(V13[:, 1] - eye[1] - .05, 0, .2) * .85; scalp = (V13[:, 2] > lim) & (hw > .5); cap = np.zeros(len(P), bool); cap[:13380] = scalp; cloth('fig_hair', cap, .006, 'hair', .006)
    fs = [f for f in b.F if all(scalp[v] for v in f)]; pp, nv = scatter(V13, fs, np.ones(13380), 4200, 4); fl = np.stack([nv[:, 0] * .5, nv[:, 1] * .4 - .25, -np.ones(len(pp))], 1); strands('fig_strands', pp + nv * .004, nv, fl, .055, .0016, 'hair', S, 'fig', 8)
    for e in ('helper-l-eye', 'helper-r-eye'): f = b.sect[e]; us = sorted({v for q in f for v in q}); mp = {v: i for i, v in enumerate(us)}; S.npmesh('fig_' + e[7:8] + 'eye', P[us], [[mp[v] for v in q] for q in f], 'dark', 'fig', box=1)
    # skin well inside the clothes is removed so it can never poke through
    def inner(mask, n):
        k = mask[:13380].copy(); FF = [np.array(f) for f in b.F]
        for _ in range(n):
            out = [f for f in FF if not k[f].all()]; k[np.concatenate(out)] = False
        return k
    hid = inner(MK['fig_shirt'], 2) | inner(MK['fig_shorts'], 2); import bmesh; bm = bmesh.new(); bm.from_mesh(m.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(hid[v.index] for v in f.verts)], context='FACES'); bm.to_mesh(m.data); bm.free()
    # its phone, held between the lens and its face
    w = b.bone('finger3-1.R') - [0, 0, z0]; hdp = b.bone('head') - [0, 0, z0]; c = np.array([w[0] * .55 + hdp[0] * .45, w[1] - .035, w[2] + .055]); q = S.Mesh(); q.box(c - [.037, .004, .076], c + [.037, .004, .076], 0, .0035, 3); q.box(c + [-.033, -.0065, .034], c + [.004, -.004, .072], 0, .002, 2)
    for dx, dz in ((-.024, .062), (-.024, .044), (-.007, .053)): q.lathe([(0, .0072), (1, .0068)], c + [dx, -.0062, dz], c + [dx, -.0084, dz], 1, 16)
    q.lathe([(0, .003), (1, .003)], c + [-.007, -.0062, .066], c + [-.007, -.0075, .066], 2, 10); q.out('fig_phone', ['plastic_b', 'glass_b', 'torchled'], 'fig', .2)

def build(S):
    S.mat('glass_b', (6, 6, 9), rough=.08); S.mat('torchled', (255, 250, 240), emit=((255, 246, 228), 40)); legs(S); hand(S); figure(S)
