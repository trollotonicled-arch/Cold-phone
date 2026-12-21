"""An invented backyard rendered from just inside the window to a partial panorama. python yard.py STATE [spp] [width]"""
import bpy, sys, os, math, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as S; from mathutils import Vector, noise
st = sys.argv[1]; spp = int(sys.argv[2]) if len(sys.argv) > 2 else 40; Wd = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
R = np.random.default_rng(12); bpy.ops.wm.read_factory_settings(use_empty=True); S.M(); G = -.55   # lawn sits below the floor
S.mat('grass', tex='grass', rough=.9); S.mat('blade', (158, 192, 78), rough=.7, double=True); S.mat('fence', (58, 92, 66), rough=.5); S.mat('bark', (150, 136, 122), rough=.9); S.mat('gum', (104, 120, 62), rough=.7, double=True); S.mat('wattle', (232, 196, 40), rough=.8, double=True); S.mat('dkleaf', (54, 82, 40), rough=.75, double=True); S.mat('roof', (142, 84, 66), rough=.85); S.mat('render_', (214, 200, 176), rough=.9); S.mat('hill', (86, 106, 88), rough=1); S.mat('deck', (136, 78, 42), rough=.6); S.mat('brickw', tex='brick', nrm='brick_n', rough=.9)
def tris(name, C, N, U, s, mat):
    a = C - U * s[:, None]; b = C + N * s[:, None] * .5; c = C + U * s[:, None]; d = C - N * s[:, None] * .5; V = np.stack([a, b, c, d], 1).reshape(-1, 3); me = bpy.data.meshes.new(name); n = len(C); me.vertices.add(n * 4); me.vertices.foreach_set('co', V.ravel()); me.loops.add(n * 4); me.loops.foreach_set('vertex_index', np.arange(n * 4)); me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(n) * 4); me.update(); S.link(name, me, mat, 'y')
def rnd(n): v = R.normal(size=(n, 3)); return v / np.linalg.norm(v, axis=1, keepdims=True)
def tree(base, h, r, name, leafmat, leaves, size, lean=(0, 0), depth=5, spread=.62, clump=.35):
    m = S.Mesh(); tips = []
    def br(p, d, L, r, k):
        n = 5; pts = [p]; rr = [r]
        for i in range(n): d = (d + Vector(R.normal(0, .13, 3)) + Vector((0, 0, .05))).normalized(); p = p + d * L / n; pts.append(p); rr.append(r * (1 - .38 * (i + 1) / n))
        m.tube(pts, rr, 0, 7 if k > 2 else 4)
        if k <= 2: tips.extend(pts[2:])
        if k == 0: return
        for j in range(3 if k > 1 else 2): q = Vector(R.normal(0, 1, 3)); q = (d + (q - d * q.dot(d)).normalized() * spread * R.uniform(.7, 1.4)).normalized(); br(pts[-1 - (j % 2)], q, L * R.uniform(.62, .82), rr[-1 - (j % 2)] * .72, k - 1)
    br(Vector(base), Vector((*lean, 1)).normalized(), h, r, depth); m.out(name, 'bark', 'y'); T = np.array([t[:] for t in tips]); C = T[R.integers(0, len(T), leaves)] + R.normal(0, clump, (leaves, 3)); tris(name + 'l', C, rnd(leaves), rnd(leaves), R.uniform(.5, 1.2, leaves) * size, leafmat)
m = S.Mesh(); m.quad([(-60, -45, G), (3, -45, G), (3, 45, G), (-60, 45, G)]); m.out('lawn', 'grass', 'y', 3.0, recalc=False)
n = 420000; x = -.4 - 17 * R.random(n) ** 1.4; y = 2 + (R.random(n) - .5) * (12 + 3.4 * -x); C = np.stack([x, y, np.full(n, G + .02)], 1); U = np.stack([R.normal(0, .3, n), R.normal(0, .3, n), np.ones(n)], 1); tris('blades', C, rnd(n), U, R.uniform(.012, .034, n), 'blade')
m = S.Mesh()   # corrugated steel fence
for a, b in (((-15.5, -14), (-15.5, 22)), ((-15.5, -14), (0, -14)), ((-15.5, 22), (0, 22))):
    a, b = np.array(a, float), np.array(b, float); L = np.linalg.norm(b - a); d = (b - a) / L; nn = np.array([-d[1], d[0]]); k = int(L / .09); pr = None
    for i in range(k + 1):
        p = a + d * L * i / k + nn * (.022 if i % 2 else -.022); q = [m.bm.verts.new((p[0], p[1], z)) for z in (G, G + 1.75)]
        if pr: m.bm.faces.new((pr[0], q[0], q[1], pr[1]))
        pr = q
    m.box((min(a[0], b[0]) - .03, min(a[1], b[1]) - .03, G + 1.72), (max(a[0], b[0]) + .03, max(a[1], b[1]) + .03, G + 1.78))
m.out('fence', 'fence', 'y', recalc=False)
def house(x, y, w, d, h, wall, name):
    m = S.Mesh(); m.box((x - d, y, G), (x, y + w, G + h), 0); o = .45; z = G + h; rh = 1.5
    for q in ([(x + o, y - o, z), (x + o, y + w + o, z), (x - d / 2, y + w - .8, z + rh), (x - d / 2, y + .8, z + rh)], [(x - d - o, y + w + o, z), (x - d - o, y - o, z), (x - d / 2, y + .8, z + rh), (x - d / 2, y + w - .8, z + rh)], [(x - d - o, y - o, z), (x + o, y - o, z), (x - d / 2, y + .8, z + rh)], [(x + o, y + w + o, z), (x - d - o, y + w + o, z), (x - d / 2, y + w - .8, z + rh)]): m.quad(q, 1)
    m.box((x + .4, y - o, z - .12), (x + o + .04, y + w + o, z + .02), 3)
    for yy in (y + w * .2, y + w * .62): m.box((x - .02, yy, G + 1.0), (x + .03, yy + 1.5, G + 2.15), 2)
    m.out(name, [wall, 'roof', 'plastic_b', 'plastic_w'], 'y', 1.4)
house(-22, -9, 10, 8, 2.7, 'render_', 'h1'); house(-25, 8, 12, 9, 2.8, 'brickw', 'h2'); house(-34, 26, 13, 9, 2.7, 'render_', 'h3')
tree((-10.5, 4.6, G), 2.6, .17, 'gumtree', 'gum', 26000, .055, (.05, -.12), 6, .60, .30); tree((-9.0, 8.2, G), 1.9, .13, 'wattle_', 'wattle', 42000, .05, (.1, .1), 5, .7, .34); tree((-13.8, -5.6, G), 1.6, .12, 'dark1', 'dkleaf', 38000, .07, (0, 0), 5, .7, .42); tree((-19, 14, G), 3.2, .2, 'far1', 'gum', 30000, .10, (0, 0), 5, .6, .6); tree((-20, -13, G), 3.4, .2, 'far2', 'dkleaf', 34000, .11, (0, 0), 5, .6, .65)
for i in range(16): y = -13 + i * 2.3 + R.normal(0, .5); c = np.array([-16.8 + R.normal(0, .4), y, G + 1.35]); k = 5200; tris(f'bush{i}', c + rnd(k) * R.random((k, 1)) ** .4 * [1.0, 1.4, R.uniform(.7, 1.5)], rnd(k), rnd(k), R.uniform(.05, .10, k), 'dkleaf')
m = S.Mesh(); N = 160; pr = None   # wooded hills
for ring, (dist, hh) in enumerate(((70, 8), (120, 15))):
    pr = None
    for i in range(N + 1): t = math.pi * (.35 + 1.3 * i / N); p = (dist * math.cos(t), dist * math.sin(t)); z = hh * (.60 + .34 * noise.fractal(Vector((t * 2.2, ring * 5, 1)), 1.1, 2, 6)); q = [m.bm.verts.new((p[0], p[1], -6)), m.bm.verts.new((p[0], p[1], z))]; pr and m.bm.faces.new((pr[0], q[0], q[1], pr[1])); pr = q
m.out('hills', 'hill', 'y', recalc=False)
m = S.Mesh()   # deck and rail to the right
m.box((-4.4, 4.4, G + .42), (-.12, 8.5, G + .52), 0)
for x in (-4.35, -2.3, -.25): m.box((x - .045, 4.40, G), (x + .045, 4.49, G + 1.50), 0, .004)
m.box((-4.42, 4.38, G + 1.48), (-.15, 4.51, G + 1.53), 0, .004); m.box((-4.42, 4.38, G + 1.48), (-4.29, 8.5, G + 1.53), 0, .004); m.box((-4.35, 4.43, G + .60), (-.25, 4.47, G + .64), 0)
for i in range(38): x = -4.25 + i * .106; m.box((x - .006, 4.442, G + .62), (x + .006, 4.454, G + 1.48), 1)
m.out('deck', ['deck', 'plastic_b'], 'y', .5)
sc = bpy.context.scene; w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']; tc = nt.nodes.new('ShaderNodeTexCoord')
def add(t, **k): n = nt.nodes.new(t); [setattr(n, a, b) for a, b in k.items()]; return n
sx = add('ShaderNodeSeparateXYZ'); cr = add('ShaderNodeValToRGB'); nz = add('ShaderNodeTexNoise'); mp = add('ShaderNodeMapping'); c2 = add('ShaderNodeValToRGB'); mx = add('ShaderNodeMix', data_type='RGBA'); l = nt.links.new; l(tc.outputs['Generated'], sx.inputs[0]); l(sx.outputs[2], cr.inputs[0]); l(tc.outputs['Generated'], mp.inputs[0]); mp.inputs['Scale'].default_value = (1.5, 1.5, 5.0); l(mp.outputs[0], nz.inputs['Vector']); nz.inputs['Detail'].default_value = 9; nz.inputs['Roughness'].default_value = .58; l(nz.outputs[0], c2.inputs[0]); l(c2.outputs[0], mx.inputs['Factor']); l(cr.outputs[0], mx.inputs['A']); l(mx.outputs['Result'], bg.inputs[0])
pal = dict(day=((.62, .78, 1), (.12, .30, .78), (1, 1, 1), .85), dusk=((.95, .42, .26), (.05, .08, .24), (.42, .22, .28), .5), night=((.020, .026, .046), (.004, .006, .016), (.030, .034, .050), .06))[st]
e = cr.color_ramp.elements; e[0].color = (*pal[0], 1); e[1].position = .55; e[1].color = (*pal[1], 1); mx.inputs['B'].default_value = (*pal[2], 1); e = c2.color_ramp.elements; e[0].position = .52; e[1].position = .68; bg.inputs[1].default_value = dict(day=1.0, dusk=.55, night=1.0)[st]
if st != 'dusk': su = bpy.data.lights.new('s', 'SUN'); su.energy = dict(day=5.5, night=.035)[st]; su.angle = .01; su.color = (1, .94, .84) if st == 'day' else (.6, .75, 1); so = bpy.data.objects.new('s', su); so.rotation_euler = (math.radians(42), math.radians(18), math.radians(200)); sc.collection.objects.link(so)
if st != 'day':   # one neighbour has a light on
    for y, k in ((-6.3, 1.0),): la = bpy.data.lights.new('a', 'POINT'); la.energy = 60; la.color = (1, .7, .35); la.shadow_soft_size = .1; lo = bpy.data.objects.new('a', la); lo.location = (-21.2, y, G + 2.3); sc.collection.objects.link(lo)
import preview; preview.cycles(spp); sc.cycles.max_bounces = 5; sc.view_settings.view_transform = 'Raw'; c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; o.location = (-.1, 1.9, 1.42); o.rotation_euler = (math.pi / 2, 0, math.pi / 2)
c.type = 'PANO'; c.panorama_type = 'EQUIRECTANGULAR'; c.latitude_min, c.latitude_max, c.longitude_min, c.longitude_max = [math.radians(a) for a in (-42, 38, -80, 80)]; sc.render.resolution_x = Wd; sc.render.resolution_y = Wd // 2
sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'; sc.render.filepath = f'{S.BUILD}/yard_{st}.exr'; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(sc.render.filepath); a = np.empty(Wd * (Wd // 2) * 4, np.float32); im.pixels.foreach_get(a); np.save(f'{S.BUILD}/yard_{st}.npy', a.reshape(Wd // 2, Wd, 4)[::-1, :, :3].astype(np.float16)); print('yard', st, a.max())
