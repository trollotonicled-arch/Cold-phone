"""Cloth simulations, each cached to build/cache/NAME.npz.  python sims.py JOB"""
import bpy, bmesh, sys, os, numpy as np, math
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.dirname(__file__)); import body as B
CACHE = os.environ['CP_BUILD'] + '/cache'; os.makedirs(CACHE, exist_ok=True)
bpy.context.preferences.edit.use_global_undo = False
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.render.fps = 25
def mesh(name, v, f, uv=None):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(p) for p in v], [], [tuple(q) for q in f]); m.update()
    o = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(o)
    if uv is not None:
        l = m.uv_layers.new(name='UV0'); idx = np.zeros(len(m.loops), int); m.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', np.asarray(uv, np.float32)[idx].ravel())
    return o
def grid(w, h, nx, ny):
    xs, ys = np.meshgrid(np.linspace(-w / 2, w / 2, nx), np.linspace(-h / 2, h / 2, ny)); v = np.stack([xs.ravel(), ys.ravel(), 0 * xs.ravel()], 1)
    f = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    return v, f, np.stack([xs.ravel(), ys.ravel()], 1)
def rbox(c, s, r, seg=4):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=s, verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:] , offset=r, segments=seg, profile=.5, affect='EDGES'); bmesh.ops.translate(bm, vec=c, verts=bm.verts)
    m = bpy.data.meshes.new('b'); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new('b', m); bpy.context.collection.objects.link(o); return o
def collide(o, fr=12, th=.004):
    o.modifiers.new('c', 'COLLISION'); c = o.collision; c.cloth_friction = fr; c.thickness_outer = th; c.thickness_inner = .05; return o
def cloth(o, mass=.15, bend=.4, tens=15, q=6, selfc=False, shrink=0, pressure=None, air=1, selfd=.004, dist=.004, pin=None):
    m = o.modifiers.new('cloth', 'CLOTH'); s = m.settings; s.quality = q; s.mass = mass; s.bending_stiffness = bend; s.tension_stiffness = tens; s.compression_stiffness = tens; s.shear_stiffness = 5; s.air_damping = air; s.shrink_min = shrink
    if pressure is not None: s.use_pressure = True; s.uniform_pressure_force = pressure
    if pin: s.vertex_group_mass = pin
    c = m.collision_settings; c.distance_min = dist; c.use_self_collision = selfc; c.self_distance_min = selfd; c.collision_quality = 3; m.point_cache.frame_end = 400; return m
def run(n):
    sc = bpy.context.scene; sc.frame_end = n + 1
    for i in range(1, n + 1): sc.frame_set(i)
def grab(o):
    d = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(d); m = e.to_mesh(); v = np.zeros(len(m.vertices) * 3); m.vertices.foreach_get('co', v); v = v.reshape(-1, 3); M = np.array(o.matrix_world); return v @ M[:3, :3].T + M[:3, 3]
def save(name, **k): np.savez_compressed(f'{CACHE}/{name}.npz', **k); print('saved', name, {a: np.shape(b) for a, b in k.items()})

BED = dict(x0=.75, x1=2.13, y0=.05, y1=1.95, top=.52)
def lying():
    """pose the body on its back: head toward -Y, feet toward +Y, front +Z"""
    b = B.Body(tall=-.05); r = {}
    for s, sg in (('L', 1), ('R', -1)):
        r['upperleg01.' + s] = B.rz(sg * 20) @ B.ry(-sg * (8 if s == 'L' else 6.5)) @ B.rx(-5)
        r['lowerleg01.' + s] = B.rx(7 if s == 'L' else 10); r['foot.' + s] = B.rz(sg * 5) @ B.rx(17 if s == 'L' else 13)
        for t in range(1, 6): r[f'toe{t}-1.{s}'] = B.rx(-8 + 3 * t)
    P = b.pose(r); P = np.stack([-P[:, 0], -P[:, 2], -P[:, 1]], 1)
    ank = (P[(b.W[:, b.idx['foot.L']] > .5)][:, 1].max()); bodyv = np.arange(len(P)) < 13380
    P[:, 0] += 1.44; P[:, 1] += 1.72 - ank
    legs = bodyv & (P[:, 1] > .95); P[:, 2] += BED['top'] - .012 - P[legs][:, 2].min(); return b, P, r
def legmesh():
    b, P, r = lying(); m = np.zeros(len(P), bool); m[:13380] = True; hip = P[b.F and 0:13380, 1]
    arm = sum(b.W[:, i] for n, i in b.idx.items() if n.startswith(('upperarm', 'lowerarm', 'wrist', 'finger', 'metacarpal'))); keep = m & (P[:, 1] > .62) & (arm < .05); F = b.faces_where(keep); u = sorted({v for f in F for v in f}); mp = {v: i for i, v in enumerate(u)}
    return b, P, u, P[u], [[mp[v] for v in f] for f in F]

def hemline(b, P): return np.mean([P[b.W[:, b.idx['lowerleg01.' + s]] > .5][:, 1].min() for s in 'LR']) - .11
def j_legs():
    b, P, u, V, F = legmesh(); ui = np.array(u); jd = {k: np.stack([b.W[ui, b.idx[f'{k}.{s}']] for s in 'LR'], 1).max(1) for k in ('foot', 'lowerleg01', 'upperleg02')}
    toe = np.max([b.W[ui, i] for n, i in b.idx.items() if n.startswith('toe')], 0)
    save('legs', v=V, f=np.array(F), toe=toe, foot=jd['foot'])
def j_shorts():
    reset(); b, P, u, V, F = legmesh(); leg = mesh('leg', V, F)
    collide(leg, 6, .003)
    bed = collide(rbox((1.44, 1.0, BED['top'] - .13), (1.38, 1.9, .25), .05), 10, .003)
    # shorts: the leg skin from waist to just above the knee, pushed out along normals
    m = leg.data; n = np.zeros(len(V) * 3); m.vertices.foreach_get('normal', n); n = n.reshape(-1, 3)
    hem = hemline(b, P); print('hem', hem)
    O = V + n * (.010 + .016 * np.clip((V[:, 1] - .7) / .4, 0, 1))[:, None]; keep = V[:, 1] < hem; f2 = [f for f in F if all(keep[i] for i in f)]
    o = mesh('shorts', O, f2); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=.6); bm.to_mesh(o.data); bm.free()
    nv = len(o.data.vertices); co = np.zeros(nv * 3); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); vg = o.vertex_groups.new(name='pin'); [vg.add([int(i)], 1, 'ADD') for i in np.where(co[:, 1] < co[:, 1].min() + .03)[0]]
    cloth(o, mass=.35, bend=3, tens=15, q=5, shrink=-.05, pin='pin', dist=.003); run(20)
    save('shorts', v=grab(o), f=np.array([list(p.vertices) for p in o.data.polygons], dtype=object), rest=co)
def folds(S, seed=11):
    """tension folds: tapered ridges with a shallow valley beside them, radiating from hips, knees and heels"""
    r = np.random.default_rng(seed); z = np.zeros(len(S)); top = np.clip((S[:, 2] - BED['top'] + .02) / .02, 0, 1); src = [(1.44, .78, 26, .55), (1.12, 1.18, 9, .30), (1.76, 1.18, 9, .30), (1.10, 1.66, 12, .30), (1.80, 1.66, 12, .30), (2.02, 1.0, 14, .45), (.90, 1.35, 10, .40), (1.44, 1.35, 16, .42)]
    P = S[:, :2] + .012 * np.array([noise.noise_vector(Vector((p[0] * 9, p[1] * 9, 2)))[:2] for p in S])
    for cx, cy, n, L in src:
        for k in range(n):
            a = r.uniform(0, 2 * np.pi); l = L * r.uniform(.35, 1.1); st = r.uniform(.03, .16); bend = r.uniform(-1.3, 1.3); w = r.uniform(.006, .016); h = r.uniform(.004, .016) * (1.25 if n > 20 else 1); d = P - [cx, cy]; ca, sa = np.cos(a), np.sin(a); u = d[:, 0] * ca + d[:, 1] * sa - st; v = -d[:, 0] * sa + d[:, 1] * ca - bend * np.clip(u, 0, l) ** 2
            t = np.clip(u / l, 0, 1); env = np.where((u > 0) & (u < l), np.sin(np.pi * t ** .6) ** .8, 0); w = w * (1 + 1.1 * t); z += h * env * (np.exp(-(v / w) ** 2) - .42 * np.exp(-((v - 1.9 * w) / (1.3 * w)) ** 2))
    soft = .024 * np.tanh(z / .024); fine = np.array([noise.noise(Vector((p[0] * 34, p[1] * 21, 5))) for p in S]) * .0009; return (soft + fine) * top
def j_sheet(bend=15, shrink=-.11, nz=1.5, tag=''):
    reset(); nx, ny = 92, 118; v, f, uv = grid(1.62, 2.10, nx, ny)
    v[:, 0] += 1.36; v[:, 1] += 1.03; rad = np.hypot(v[:, 0] - 1.44, v[:, 1] - .95)
    v[:, 2] = BED['top'] + .035 + nz * np.array([.020 * noise.noise(Vector((p[0] * 6 + 1.5 * noise.noise(Vector((p[0] * 2, p[1] * 2, 4))), p[1] * 2.4, 1.3))) + .010 * noise.noise(Vector((p[0] * 15 + p[1] * 5, p[1] * 6, 7))) for p in v])
    o = mesh('sheet', v, f, uv); collide(rbox((1.44, 1.0, BED['top'] - .13), (1.38, 1.9, .26), .05), 60, .003); collide(rbox((1.4, 1, -.05), (4, 4, .1), .01), 20)
    cloth(o, mass=.10, bend=bend, tens=25, q=5, shrink=shrink, dist=.003, air=3); run(26)
    m = o.modifiers.new('s', 'SUBSURF'); m.levels = 1; d = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(d); me = e.to_mesh(); S = np.array([p.co[:] for p in me.vertices]); f = [list(p.vertices) for p in me.polygons]; u2 = np.zeros((len(S), 2)); l = me.uv_layers['UV0'].data; [u2.__setitem__(me.loops[i].vertex_index, l[i].uv[:]) for i in range(len(me.loops))]; uv = u2
    flat = (S[:, 0] > 1.2) & (S[:, 0] < 1.7) & (S[:, 1] > .3) & (S[:, 1] < .8); print('wrinkle std mm', 1000 * S[flat, 2].std())
    S[:, 2] += folds(S)
    _, _, _, LV, LF = legmesh(); t = BVHTree.FromPolygons([tuple(p) for p in LV], LF); d = np.zeros(len(S)); hit = np.full(len(S), np.nan)
    for i, p in enumerate(S):
        if p[2] > BED['top'] - .1:
            h = t.ray_cast(Vector((p[0], p[1], 0)), Vector((0, 0, 1)))
            if h[0] is not None: hit[i] = h[0].z
    press = np.where(np.isfinite(hit), np.minimum(0, hit - .0025 - S[:, 2]), 0); from scipy.spatial import cKDTree
    T = cKDTree(S[:, :2]); act = press < 0; near = T.query_ball_point(S[:, :2], .035); soft = np.array([np.mean(press[q]) if q else 0 for q in near]); S[:, 2] += np.minimum(soft, press); save('sheet' + tag, v=S, f=np.array(f), uv=uv)
def j_cover():
    """someone lying under a second sheet, seen when you look back at the bed"""
    reset(); b = B.Body(tall=.1); r = {}
    for s_, g in (('L', 1), ('R', -1)): r['upperarm01.' + s_] = B.ry(g * 32); r['lowerarm01.' + s_] = B.ry(g * 14) @ B.rx(8); r['upperleg01.' + s_] = B.ry(g * 2.5); r['foot.' + s_] = B.rx(14)
    P = b.pose(r)[:13380]; P = np.stack([-P[:, 0], -P[:, 2], -P[:, 1]], 1); P[:, 0] += 1.44; P[:, 1] += 1.86 - P[:, 1].max(); P[:, 2] += BED['top'] - .02 - np.percentile(P[:, 2], 3)
    collide(mesh('b', P, b.F), 25, .005); collide(rbox((1.44, 1.0, BED['top'] - .13), (1.38, 1.9, .26), .05), 40, .004); collide(rbox((1.4, 1, -.05), (4, 4, .1), .01), 20)
    v, f, uv = grid(1.85, 2.30, 92, 114); v[:, 0] += 1.44; v[:, 1] += .98; v[:, 2] = P[:, 2].max() + .03; o = mesh('cover', v, f, uv); cloth(o, mass=.16, bend=.6, tens=18, q=5, dist=.004, shrink=-.02, air=2); run(34)
    save('cover', v=grab(o), f=np.array(f), uv=uv)
def j_laundry():
    reset(); bc = (.37, 2.92, .325); r = .325
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=r); m = bpy.data.meshes.new('ball'); bm.to_mesh(m); bm.free(); ball = bpy.data.objects.new('ball', m); ball.location = bc; bpy.context.collection.objects.link(ball); collide(ball, 60, .004)
    collide(rbox((1, 2, -.05), (6, 6, .1), .01), 40)
    specs = [('plaid', .78, .72, (.40, 2.88), 20, .76), ('cream', .52, .78, (.46, 2.86), -35, .86), ('greycloth', .60, .5, (.37, 2.90), 60, .96), ('plaid2', .70, .55, (.42, 2.92), 100, 1.06)]; obs = []
    for k, (nme, w, h, c, a, z) in enumerate(specs):
        n = 32; v, f, uv = grid(w, h, n, int(n * h / w)); ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a)); x, y = v[:, 0], v[:, 1]; s = .66
        # start crumpled (compressed in plane, lifted into folds) so it lands as a pile and not as a tablecloth
        zz = np.array([noise.fractal(Vector((p[0] * 6 + k * 9, p[1] * 6, k)), .6, 2, 3) for p in v])
        V = np.stack([(x * ca - y * sa) * s + c[0], (x * sa + y * ca) * s + c[1], z + .09 * zz], 1)
        o = mesh(nme, V, f, uv); cloth(o, mass=.2, bend=.4, tens=12, q=5, selfc=True, shrink=-.35, selfd=.005, dist=.005, air=3); run(26); G = grab(o); bpy.data.objects.remove(o)
        fr = collide(mesh(nme + '_static', G, f), 40, .003); fr.collision.thickness_inner = .01; fr.collision.use_culling = False; obs.append((nme, G, f, uv))
    def keep(v): v[:, 0] = np.where(v[:, 0] < .06, .012 + .048 * np.exp((v[:, 0] - .06) / .05), v[:, 0]); v[:, 1] = np.where(v[:, 1] > 3.22, 3.278 - .058 * np.exp((3.22 - v[:, 1]) / .05), v[:, 1]); return v
    save('laundry', **{f'{n}_{k}': d for n, o, f, uv in obs for k, d in (('v', keep(o)), ('f', np.array(f)), ('uv', uv))})
def soft_box(name, c, s, sub, pressure, frames, rot=0, bend=2, shrink=-.06):
    reset(); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=s, verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(s) * .22, segments=2, profile=.5, affect='EDGES')
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > min(s) * .3], cuts=sub, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=__import__('mathutils').Matrix.Rotation(rot, 3, 'Z'), verts=bm.verts); bmesh.ops.translate(bm, vec=(c[0], c[1], s[2] / 2 + .02 + c[2]), verts=bm.verts)
    for v in bm.verts: v.co += .006 * noise.noise_vector(v.co * 9)
    m = bpy.data.meshes.new(name); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new(name, m); bpy.context.collection.objects.link(o); rest = np.array([v.co[:] for v in m.vertices]); collide(rbox((c[0], c[1], c[2] - .05), (4, 4, .1), .01), 40)
    cloth(o, mass=.3, bend=bend, tens=40, q=8, shrink=shrink, pressure=pressure); bpy.context.scene.gravity = (0, 0, -3); run(frames)
    save(name, v=grab(o), rest=rest, f=np.array([list(p.vertices) + [-1] * (4 - len(p.vertices)) for p in m.polygons]))
def j_bag(): soft_box('bag', (2.58, 1.42, 0), (.30, .56, .27), 7, 14, 22, rot=.18, bend=5)
def j_pack(): soft_box('pack', (1.05, 3.62, 1.02), (.46, .30, .40), 7, 11, 22, bend=5)
if __name__ == '__main__': globals()['j_' + sys.argv[1]](*[float(a) if a.replace('.', '').replace('-', '').isdigit() else a for a in sys.argv[2:]])
