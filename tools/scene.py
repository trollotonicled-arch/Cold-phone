"""Builds the whole house in Blender (metres, Z up). Room measured by eye from the reference clips.
   X: window wall 0 -> right wall 3.3   Y: bed head 0 -> wardrobe 3.3 / bedroom door 3.95   hall continues +Y"""
import bpy, bmesh, sys, os, math, numpy as np
from mathutils import Vector, Matrix, noise
sys.path.insert(0, os.path.dirname(__file__)); import body as B
BUILD = os.environ['CP_BUILD']; TEX = BUILD + '/tex'; CACHE = BUILD + '/cache'
W, D, DD, H = 3.3, 3.3, 3.95, 2.45
srgb = lambda r, g, b: tuple(((c / 255 + .055) / 1.055) ** 2.4 if c / 255 > .04045 else c / 255 / 12.92 for c in (r, g, b))
MATS = {}
def mat(name, col=None, tex=None, nrm=None, ntile=1, rough=.6, rtex=None, metal=0, nk=1.0, emit=None, trans=0, spec=.5, double=False):
    """tiles are baked into UV0, so one image texture = one glTF texture"""
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; MATS[name] = m
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal; b.inputs['Specular IOR Level'].default_value = spec
    if col: b.inputs['Base Color'].default_value = (*srgb(*col), 1); m.diffuse_color = (*srgb(*col), 1)
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UV0'
    def img(f, cs):
        n = nt.nodes.new('ShaderNodeTexImage'); p = f'{TEX}/{f}.png'; n.image = bpy.data.images.load(p, check_existing=True); n.image.colorspace_settings.name = cs; nt.links.new(uvn.outputs[0], n.inputs[0]); return n
    if tex: nt.links.new(img(tex, 'sRGB').outputs[0], b.inputs['Base Color'])
    if nrm: k = nt.nodes.new('ShaderNodeNormalMap'); k.uv_map = 'UV0'; k.inputs[0].default_value = nk; nt.links.new(img(nrm, 'Non-Color').outputs[0], k.inputs[1]); nt.links.new(k.outputs[0], b.inputs['Normal'])
    if emit: b.inputs['Emission Color'].default_value = (*srgb(*emit[0]), 1); b.inputs['Emission Strength'].default_value = emit[1]
    if trans: b.inputs['Transmission Weight'].default_value = trans; b.inputs['IOR'].default_value = 1.45
    m.use_backface_culling = not double
    m['cp'] = dict(tex=tex or '', nrm=nrm or '', rough=rough, metal=metal, nk=nk, trans=trans, col=list(col or (255, 255, 255)), emit=(list(emit[0]) + [emit[1]]) if emit else [0, 0, 0, 0], double=int(double))
    return m
def M():
    mat('wall', tex='wall', nrm='wall_n', rough=.72, nk=.5); mat('ceil', (238, 238, 236), rough=.9); mat('trim', (240, 240, 238), rough=.42); mat('doorpaint', tex='wall', nrm='wall_n', rough=.5, nk=.25)
    mat('floor', tex='floor', nrm='floor_n', rough=.45, nk=.6); mat('steel', tex='steel', rough=.33, metal=1); mat('yellow', (232, 199, 92), rough=.36); mat('mahogany', tex='mahogany', rough=.34)
    mat('sheet', tex='sheet', nrm='weave_n', rough=.92, nk=.35, double=True, spec=.2); mat('teal', tex='teal', nrm='weave_n', rough=.92, nk=.35, spec=.2); mat('towel', tex='towel', nrm='terry_n', rough=.98, nk=.9, spec=.1, double=True)
    mat('plaid', tex='plaid', nrm='weave_n', rough=.95, nk=.4, double=True, spec=.1); mat('cream', tex='cream', nrm='weave_n', rough=.95, nk=.4, double=True, spec=.1); mat('greycloth', tex='greycloth', nrm='weave_n', rough=.95, nk=.4, double=True, spec=.1)
    mat('ball', (52, 92, 150), rough=.38); mat('nylon', tex='nylon', nrm='weave_n', rough=.7, nk=.6); mat('strap', (18, 18, 20), rough=.75); mat('tagy', (244, 214, 20), rough=.5, double=True); mat('tag', tex='tag', rough=.5, double=True)
    mat('galaxy', tex='galaxy', rough=.3); mat('plastic_w', (232, 232, 230), rough=.38); mat('plastic_b', (20, 20, 22), rough=.4); mat('pink', (226, 176, 170), rough=.55); mat('lemon', (246, 214, 40), rough=.35); mat('lime', (190, 220, 50), rough=.9); mat('glass', (235, 240, 240), rough=.05, trans=1)
    mat('blind', (238, 240, 244), rough=.45, double=True); mat('alu', (190, 196, 204), rough=.4, metal=1); mat('cord', (235, 235, 232), rough=.8); mat('carton', tex='carton', rough=.8); mat('cardboard', tex='cardboard', rough=.9); mat('red', (150, 22, 34), rough=.8, nrm='weave_n', nk=.5); mat('orange', (210, 78, 26), rough=.75, nrm='weave_n', nk=.4)
    mat('bench', (236, 236, 232), rough=.2); mat('darkcab', (34, 34, 38), rough=.35); mat('kwall', (226, 222, 150), rough=.8); mat('curtain', tex='curtain', rough=.95, double=True); mat('seat', (196, 160, 112), rough=.5); mat('fruit', (226, 122, 30), rough=.45); mat('leaf', (70, 110, 40), rough=.6); mat('bulb', (255, 230, 180), emit=((255, 214, 150), 6)); mat('dark', (4, 4, 5), rough=1); mat('bedbase', (92, 72, 56), rough=.6); mat('closetin', (214, 214, 212), rough=.7); mat('denim', tex='denim', nrm='denim_n', rough=.95, nk=.6, double=True, spec=.1)

OBJ = {}
def link(name, me, mats, group, uvscale=None, smooth=False):
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(MATS[m])
    if uvscale: boxuv(me, uvscale)
    if smooth: me.shade_smooth()
    o['group'] = group; OBJ[name] = o; return o
def boxuv(me, s):
    l = me.uv_layers.get('UV0') or me.uv_layers.new(name='UV0')
    for p in me.polygons:
        n = p.normal; a = max(range(3), key=lambda i: abs(n[i]))
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co; u = ((c.y, c.z), (c.x, c.z), (c.x, c.y))[a]; l.data[li].uv = (u[0] / s, u[1] / s)
class Mesh:
    """tiny builder: boxes, lathes, tubes into one bmesh with per-face material"""
    def __init__(s): s.bm = bmesh.new()
    def add(s, geomverts, mi):
        for v in geomverts:
            for f in v.link_faces: f.material_index = mi
    def box(s, a, b, mi=0, bev=0, seg=2, rot=None, piv=None):
        r = bmesh.ops.create_cube(s.bm, size=1); v = r['verts']; a, b = Vector(a), Vector(b); bmesh.ops.scale(s.bm, vec=b - a, verts=v); bmesh.ops.translate(s.bm, vec=(a + b) / 2, verts=v)
        if bev: e = list({e for x in v for e in x.link_edges}); q = bmesh.ops.bevel(s.bm, geom=e, offset=bev, segments=seg, profile=.5, affect='EDGES'); v = list({x for f in q['faces'] for x in f.verts} | {x for x in v if x.is_valid})
        if rot: bmesh.ops.rotate(s.bm, cent=piv or (a + b) / 2, matrix=rot, verts=v)
        s.add(v, mi); return v
    def lathe(s, prof, p0, p1, mi=0, n=20):
        """prof: (t along axis 0..1, radius)"""
        p0, p1 = Vector(p0), Vector(p1); q = (p1 - p0).to_track_quat('Z', 'Y'); L = (p1 - p0).length; rings = []
        for t, r in prof: rings.append([s.bm.verts.new(p0 + q @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), t * L))) for i in range(n)])
        for a, b in zip(rings, rings[1:]):
            for i in range(n): f = s.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])); f.material_index = mi; f.smooth = True
        for r, fl in ((rings[0], 1), (rings[-1], 0)): f = s.bm.faces.new(r[::-1] if fl else r); f.material_index = mi
        return [v for r in rings for v in r]
    def tube(s, pts, r, mi=0, n=10):
        pts = [Vector(p) for p in pts]; rings = []; up = Vector((.13, .3, 1)).normalized()
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); x = d.cross(up).normalized(); y = d.cross(x); rad = r[i] if isinstance(r, (list, tuple)) else r
            rings.append([s.bm.verts.new(p + rad * (x * math.cos(2 * math.pi * k / n) + y * math.sin(2 * math.pi * k / n))) for k in range(n)])
        for a, b in zip(rings, rings[1:]):
            for i in range(n): f = s.bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n])); f.material_index = mi; f.smooth = True
        for q in (rings[0], rings[-1][::-1]): f = s.bm.faces.new(q); f.material_index = mi
    def sphere(s, c, r, mi=0, u=24, v=14, sc=(1, 1, 1)):
        q = bmesh.ops.create_uvsphere(s.bm, u_segments=u, v_segments=v, radius=r)['verts']; bmesh.ops.scale(s.bm, vec=sc, verts=q); bmesh.ops.translate(s.bm, vec=c, verts=q); s.add(q, mi)
        for x in q:
            for f in x.link_faces: f.smooth = True
    def quad(s, pts, mi=0): f = s.bm.faces.new([s.bm.verts.new(p) for p in pts]); f.material_index = mi; return f
    def prism(s, prof, axis, a, b, mi=0, smooth=False):
        """extrude closed 2D profile along axis between a and b; prof points are the two remaining coords in order"""
        def P(u, v, w): c = [u, v]; c.insert(axis, w); return c
        A = [s.bm.verts.new(P(u, v, a)) for u, v in prof]; Bv = [s.bm.verts.new(P(u, v, b)) for u, v in prof]; n = len(prof); fs = [s.bm.faces.new((A[i], A[(i + 1) % n], Bv[(i + 1) % n], Bv[i])) for i in range(n)] + [s.bm.faces.new(A[::-1]), s.bm.faces.new(Bv)]
        for f in fs: f.material_index = mi; f.smooth = smooth
        bmesh.ops.recalc_face_normals(s.bm, faces=fs)
    def out(s, name, mats, group, uv=1.0, recalc=True):
        if recalc: bmesh.ops.recalc_face_normals(s.bm, faces=s.bm.faces[:])
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free(); return link(name, me, mats, group, uv)
def npmesh(name, v, f, mats, group, uv=None, smooth=True, box=None, sub=0, mi=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v], [], [[int(i) for i in q if i is not None and i >= 0] for q in f]); me.update()
    if uv is not None:
        l = me.uv_layers.new(name='UV0'); idx = np.zeros(len(me.loops), int); me.loops.foreach_get('vertex_index', idx); l.data.foreach_set('uv', np.asarray(uv, np.float32)[idx].ravel())
    o = link(name, me, mats, group, box, smooth)
    if sub: m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = sub; apply(o)
    return o
def liftoff(o, under, gap=.009, it=8):
    """push cloth `o` out of the surface it lies on, smoothing whatever had to move"""
    from mathutils.bvhtree import BVHTree; from mathutils import Vector; B_ = BVHTree.FromObject(under, bpy.context.evaluated_depsgraph_get()); M = np.array(o.matrix_world); U = under.matrix_world.inverted(); UW = under.matrix_world; me = o.data; n = len(me.vertices); v = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', v); v = (np.c_[v.reshape(-1, 3), np.ones(n)] @ M.T)[:, :3]; e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2); moved = np.zeros(n)
    for k in range(it):
        for i in range(n):
            c, nn, _, d = B_.find_nearest(U @ Vector(v[i]), .25)
            if c is None: continue
            c = np.array(UW @ c); nn = np.array((UW.to_3x3() @ nn).normalized()); nn = nn if nn[2] > -.2 else -nn; s_ = float((v[i] - c) @ nn)
            if s_ < gap: v[i] = c + nn * gap; moved[i] = 1
        if k == it - 1: break
        a = np.zeros((n, 3)); w = np.zeros(n); np.add.at(a, e[:, 0], v[e[:, 1]]); np.add.at(a, e[:, 1], v[e[:, 0]]); np.add.at(w, e[:, 0], 1); np.add.at(w, e[:, 1], 1); m = moved.copy()
        for _ in range(2): q = np.zeros(n); np.maximum.at(q, e[:, 0], m[e[:, 1]]); np.maximum.at(q, e[:, 1], m[e[:, 0]]); m = np.maximum(m, q * .6)
        v = v + (a / np.maximum(w, 1)[:, None] - v) * (m * .5)[:, None]
    me.vertices.foreach_set('co', ((np.c_[v, np.ones(n)] @ np.linalg.inv(M).T)[:, :3]).astype(np.float32).ravel()); me.update(); print('liftoff moved %d of %d' % (moved.sum(), n), flush=True)
def apply(o):
    d = bpy.context.evaluated_depsgraph_get(); d.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(d)); old = o.data; o.modifiers.clear(); o.data = me; bpy.data.meshes.remove(old)
def wallholes(m, axis, at, u0, u1, z0, z1, holes, flip, mi=0):
    """planar wall split into quads around rectangular holes, normal = +axis unless flip"""
    us = sorted({u0, u1, *[h[0] for h in holes], *[h[1] for h in holes]}); zs = sorted({z0, z1, *[h[2] for h in holes], *[h[3] for h in holes]})
    for a, b in zip(us, us[1:]):
        for c, d in zip(zs, zs[1:]):
            if any(h[0] <= a and b <= h[1] and h[2] <= c and d <= h[3] for h in holes): continue
            p = [(a, c), (b, c), (b, d), (a, d)]; q = [((at, u, z) if axis == 0 else (u, at, z)) for u, z in p]
            if (axis == 0) == flip: q = q[::-1]
            m.quad(q, mi)

WIN = (.95, 2.86, 1.06, 2.14); DOOR = (2.36, 3.18, 0, 2.06); CL = (.32, 2.06, .06, 2.12); HX = (2.2, 3.32); HY = (4.05, 7.3); SIDE = (4.75, 5.55, 0, 2.06); KD = (2.34, 3.18, 0, 2.06)
def shell():
    m = Mesh()
    wallholes(m, 0, 0, 0, D, 0, H, [WIN], False); wallholes(m, 0, W, 0, DD, 0, H, [], True); wallholes(m, 1, 0, 0, W, 0, H, [], False)
    wallholes(m, 1, D, 0, 2.2, 0, H, [CL], True); wallholes(m, 0, 2.2, D, DD, 0, H, [], False); wallholes(m, 1, DD, 2.2, W, 0, H, [DOOR], True)
    y0, y1, z0, z1 = WIN   # window reveal
    for q in ([(0, y0, z0), (0, y1, z0), (-.11, y1, z0), (-.11, y0, z0)], [(0, y0, z1), (-.11, y0, z1), (-.11, y1, z1), (0, y1, z1)], [(0, y0, z0), (-.11, y0, z0), (-.11, y0, z1), (0, y0, z1)], [(0, y1, z0), (0, y1, z1), (-.11, y1, z1), (-.11, y1, z0)]): m.quad(q)
    m.out('walls', 'wall', 'shell', 1.0, recalc=False)
    m = Mesh(); m.quad([(0, 0, H), (0, D, H), (W, D, H), (W, 0, H)]); m.quad([(2.2, D, H), (2.2, DD, H), (W, DD, H), (W, D, H)]); m.out('ceiling', 'ceil', 'shell', 1.0, recalc=False)
    m = Mesh(); m.quad([(0, 0, 0), (W, 0, 0), (W, D, 0), (0, D, 0)]); m.quad([(2.2, D, 0), (W, D, 0), (W, DD, 0), (2.2, DD, 0)]); o = m.out('floor', 'floor', 'shell', 1.0, recalc=False); flooruv(o)
    # cornice: cove profile, mitred by simple overlap
    m = Mesh(); n = 7; cove = [(.0, H)] + [(.0, H - .095), (.008, H - .095)] + [(.008 + .075 * (1 - math.cos(a)), H - .087 + .075 * math.sin(a)) for a in np.linspace(0, math.pi / 2, n)] + [(.095, H - .008), (.095, H)]
    cx = lambda f, w: [((w + f * d), z) for d, z in cove]
    m.prism(cx(1, 0), 1, 0, D, smooth=False); m.prism(cx(-1, W), 1, 0, DD); m.prism(cx(1, 0), 0, 0, W); m.prism(cx(-1, D), 0, 0, 2.2); m.prism(cx(1, 2.2), 1, D - .095, DD); m.prism(cx(-1, DD), 0, 2.2, W); m.out('cornice', 'ceil', 'shell', 1.0)
    m = Mesh(); sk = lambda f, w: [(w, 0), (w + f * .013, 0), (w + f * .013, .055), (w + f * .009, .064), (w, .067)]
    m.prism(sk(1, 0), 1, 0, D); m.prism(sk(-1, W), 1, 0, DD); m.prism(sk(1, 0), 0, 0, W); m.prism(sk(1, 2.2), 1, D, DD); m.prism(sk(-1, D), 0, 0, CL[0] - .055); m.prism(sk(-1, D), 0, CL[1] + .055, 2.2); m.prism(sk(-1, DD), 0, 2.2, DOOR[0] - .06); m.prism(sk(-1, DD), 0, DOOR[1] + .06, W)
    # architraves
    def arch(x0, x1, zt, y, f, w=.058, zb=0):
        m.box((x0 - w, y, zb), (x0, y + f * .016, zt + w), 0, .004); m.box((x1, y, zb), (x1 + w, y + f * .016, zt + w), 0, .004); m.box((x0, y, zt), (x1, y + f * .016, zt + w), 0, .004)
        if zb: m.box((x0 - w, y, zb - .045), (x1 + w, y + f * .016, zb), 0, .004)
    arch(CL[0], CL[1], CL[3], D, -1, .05, CL[2]); arch(DOOR[0], DOOR[1], DOOR[3], DD, -1);
    m.box((DOOR[0] - .0, DD, 0), (DOOR[0] + .012, DD + .1, DOOR[3]), 0); m.box((DOOR[1] - .012, DD, 0), (DOOR[1], DD + .1, DOOR[3]), 0); m.box((DOOR[0], DD, DOOR[3] - .012), (DOOR[1], DD + .1, DOOR[3]), 0)
    m.out('trim', 'trim', 'shell', 1.0)
    # window frame + glass bars
    m = Mesh(); y0, y1, z0, z1 = WIN; x = -.085
    for a, b in (((x, y0, z0), (x + .04, y0 + .035, z1)), ((x, y1 - .035, z0), (x + .04, y1, z1)), ((x, y0, z0), (x + .04, y1, z0 + .035)), ((x, y0, z1 - .035), (x + .04, y1, z1)), ((x + .005, (y0 + y1) / 2 - .025, z0), (x + .045, (y0 + y1) / 2 + .025, z1))): m.box(a, b, 0, .003)
    m.out('winframe', 'alu', 'shell', .5)
def flooruv(o):
    l = o.data.uv_layers['UV0']
    for li in o.data.loops: c = o.data.vertices[li.vertex_index].co; l.data[li.index].uv = (c.x / 1.32 + .13, c.y / 2.4 + .07)
def lever(m, x, y, z, face, dirx, mi=0):
    """round rose + flat lever like the clips. face: -1 looks toward -Y"""
    m.lathe([(0, .0255), (.55, .0265), (.9, .0262), (1, .0235)], (x, y, z), (x, y + face * .010, z), mi, 32); m.lathe([(0, .0105), (1, .0095)], (x, y + face * .008, z), (x, y + face * .046, z), mi, 18)
    v = m.box((x - .0125, y + face * .040 - .005, z - .0105), (x + .108, y + face * .040 + .005, z + .0105), mi, .0042, 3)
    if dirx < 0: bmesh.ops.rotate(m.bm, cent=(x, y + face * .04, z), matrix=Matrix.Rotation(math.pi, 3, 'Y'), verts=v)
def flushdoor(name, x0, x1, z0, z1, y, th, group, hinge_right, hy=1.02, latch=.062, back=False, hz=(.2, 1.02, 1.84)):
    """origin on the hinge so the engine can swing it; closed face at y"""
    m = Mesh(); m.box((x0, y, z0), (x1, y + th, z1), 0, .0015, 1); hx = x0 + latch if hinge_right else x1 - latch
    ex = x1 if hinge_right else x0
    for z in hz: m.lathe([(0, .0055), (1, .0055)], (ex, y - .004, z0 + z - .045), (ex, y - .004, z0 + z + .045), 1, 10)
    o = m.out(name, ['doorpaint', 'steel'], group, 1.0); h = Mesh(); lever(h, hx, y, hy, -1, 1 if hinge_right else -1)
    if back: lever(h, hx, y + th, hy, 1, 1 if hinge_right else -1)
    hh = h.out(name + '_lever', 'steel', group, .2)
    for ob, og in ((o, (ex, y, 0)), (hh, (hx, y, hy))): ob.data.transform(Matrix.Translation(-Vector(og))); ob.location = og
    return o
def doors():
    c = (CL[0] + CL[1]) / 2; g = .0018
    flushdoor('closetL', CL[0] + .002, c - g, CL[2] + .003, CL[3] - .003, D - .004, .019, 'shell', False, 1.04, .05, hz=(.18, 1.0, 1.86)); flushdoor('closetR', c + g, CL[1] - .002, CL[2] + .003, CL[3] - .003, D - .004, .019, 'shell', True, 1.04, .05, hz=(.18, 1.0, 1.86))
    flushdoor('beddoor', DOOR[0] + .014, DOOR[1] - .014, .006, DOOR[3] - .014, DD + .004, .036, 'shell', True, 1.02, .062, True)
def plates():
    m = Mesh(); z = 1.12; x = 2.265    # tall one-gang switch beside the door
    m.box((x - .037, DD - .007, z - .058), (x + .037, DD + .002, z + .058), 0, .003, 2); m.lathe([(0, .0085), (.8, .0085), (1, .007)], (x, DD - .005, z), (x, DD - .011, z), 0, 24); m.out('switch', 'plastic_w', 'shell', .3)
    m = Mesh(); y, z = .62, .30       # double power point low on the window wall
    m.box((-.002, y - .058, z - .037), (.008, y + .058, z + .037), 0, .003, 2)
    for k in (-1, 1):
        m.box((.007, y + k * .044 - .006, z + .010), (.011, y + k * .044 + .006, z + .027), 0, .0015)
        for a, dy, dz in ((25, -.007, .003), (-25, .007, .003), (0, 0, -.012)): m.box((.0072, y + k * .022 + dy - .001, z + dz - .004), (.0086, y + k * .022 + dy + .001, z + dz + .004), 1, rot=Matrix.Rotation(math.radians(a), 3, 'X'))
    m.out('outlet', ['plastic_w', 'plastic_b'], 'shell', .3)
    m = Mesh(); m.lathe([(0, .014), (.6, .013), (.62, .015), (1, .013)], (W - .013, 2.35, .04), (W - .075, 2.35, .04), 0, 16); m.out('doorstop', 'plastic_w', 'shell', .2)

def oyster():
    m = Mesh(); m.lathe([(0, .165), (.25, .172), (.6, .150), (.85, .10), (1, .001)], (1.62, 1.75, H + .001), (1.62, 1.75, H - .075), 0, 40); m.out('oyster', 'plastic_w', 'shell', .5)
def blinds():
    y0, y1, zt, zb = .90, 2.92, 2.215, 1.005; x = .045; n = 27; pitch = (zt - .06 - zb) / n; m = Mesh(); rng = np.random.default_rng(5)
    for i in range(n):
        z = zb + .02 + pitch * (i + .5); a = math.radians(57 + rng.normal(0, 1.1)); w = .025; seg = 5; pr = []
        for k in range(seg + 1): u = (k / seg * 2 - 1); pr.append((x + u * w * math.cos(a) + .0022 * (1 - u * u) * math.sin(a), z + u * w * math.sin(a) - .0022 * (1 - u * u) * math.cos(a)))
        rows = [[m.bm.verts.new((px, yy, pz + .0012 * math.sin(yy * 2.1 + i) )) for px, pz in pr] for yy in np.linspace(y0, y1, 9)]
        for r0, r1 in zip(rows, rows[1:]):
            for k in range(seg): f = m.bm.faces.new((r0[k], r1[k], r1[k + 1], r0[k + 1])); f.smooth = True
    o = m.out('slats', 'blind', 'blind', 1.0, recalc=False); slat_uv(o, n, y0, y1)
    m = Mesh(); m.box((.008, y0 - .01, zt - .045), (.066, y1 + .01, zt), 0, .003); m.box((x - .013, y0, zb - .004), (x + .013, y1, zb + .010), 0, .003); m.out('blindrails', 'blind', 'blind', 1.0)
    m = Mesh()
    for y in (1.16, 1.70, 2.24, 2.72):
        for dx in (-.016, .016): m.tube([(x + dx, y, zb), (x + dx, y, zt - .04)], .0009, 0, 5)
    m.tube([(.072, 1.02, zt - .03), (.073, 1.02, 1.32)], .0035, 0, 8); m.out('cords', 'cord', 'blind', .3)
def slat_uv(o, n, y0, y1): pass

SP = [(0, .011), (.03, .013), (.10, .0135), (.16, .0175), (.24, .019), (.31, .0155), (.34, .0125), (.355, .017), (.375, .017), (.39, .012), (.41, .0155), (.43, .012), (.60, .0125), (.86, .0105), (1, .0095)]
def chair(name='chair', group='props', loc=(.50, .50), rot=-45):
    m = Mesh(); s = .425; seat = []       # built facing +Y, back at -Y
    for t in np.linspace(0, 2 * math.pi, 48, endpoint=False):
        c, si = math.cos(t), math.sin(t); r = (abs(c) ** 5 + abs(si) ** 5) ** (-1 / 5); px, py = .205 * r * c, .20 * r * si
        if py > 0: py += .012 * math.cos(px / .205 * math.pi * 1.0) - .006 ; px *= 1 + .06 * py / .2
        else: px *= .92
        seat.append((px, py))
    rows = [[m.bm.verts.new((px * k, py * k, z)) for px, py in seat] for k, z in ((.0, s - .030), (.94, s - .030), (.985, s - .024), (1, s - .012), (.985, s - .001), (.93, s + .003), (.72, s - .004), (.4, s - .010), (.0, s - .010))[1:-1]];
    for a, b in zip(rows, rows[1:]):
        for i in range(48): f = m.bm.faces.new((a[i], a[(i + 1) % 48], b[(i + 1) % 48], b[i])); f.smooth = True
    m.bm.faces.new(rows[0][::-1]); m.bm.faces.new(rows[-1])
    leg = [(0, .0125), (.08, .015), (.2, .0185), (.33, .0195), (.36, .015), (.375, .019), (.40, .019), (.415, .014), (.5, .017), (.72, .021), (.9, .017), (1, .014)]
    F = {}
    for sx in (-1, 1):
        for sy in (-1, 1): a = (sx * .21, sy * .205 - (.03 if sy < 0 else 0), 0); b = (sx * .145, sy * .135, s - .028); m.lathe(leg, a, b, 0, 20); F[sx, sy] = lambda t, a=a, b=b: tuple(np.array(a) + (np.array(b) - np.array(a)) * t)
    rung = [(0, .008), (.3, .0105), (.5, .013), (.7, .0105), (1, .008)]
    for sx in (-1, 1): m.lathe(rung, F[sx, -1](.42), F[sx, 1](.42), 0, 14); m.lathe(rung, F[sx, -1](.62), F[sx, 1](.62), 0, 14)
    m.lathe(rung, F[-1, 1](.52), F[1, 1](.52), 0, 14); m.lathe(rung, F[-1, -1](.52), F[1, -1](.52), 0, 14)
    for i, u in enumerate(np.linspace(-1, 1, 5)):
        big = 1.32 if i in (0, 4) else .82; m.lathe([(t, r * big) for t, r in SP], (u * .150, -.150, s), (u * .172, -.238, s + .40), 0, 20)
    # crest rail: ears + raised centre, bent backwards
    N = 40; prof = []
    for t in np.linspace(-1, 1, N): x = t * .225; up = .118 if abs(t) < .62 else .118 - .052 * (1 - math.cos((abs(t) - .62) / .38 * math.pi)) / 2 * 1.35; up = max(up, .034); lo = .006 * (1 - t * t) - (.010 * max(0, abs(t) - .8) / .2); prof.append((x, lo, up))
    G = []
    for x, lo, up in prof:
        yb = -.232 - .020 * (1 - (x / .225) ** 2); th = .0115; ring = []
        for (yy, zz) in ((-th, lo + .006), (-th * .6, lo), (th * .6, lo), (th, lo + .006), (th, up - .008), (th * .5, up), (-th * .5, up), (-th, up - .008)): ring.append(m.bm.verts.new((x, yb + yy - .21 * zz * .9, s + .392 + zz)))
        G.append(ring)
    for a, b in zip(G, G[1:]):
        for k in range(8): f = m.bm.faces.new((a[k], b[k], b[(k + 1) % 8], a[(k + 1) % 8])); f.smooth = True
    m.bm.faces.new(G[0]); m.bm.faces.new(G[-1][::-1])
    o = m.out(name, 'yellow', group, .5); o.data.transform(Matrix.Rotation(math.radians(rot), 4, 'Z')); o.location = (*loc, 0); return o
def towel(name='towel', group='props', loc=(.52, .52), rot=-38):
    """a bath towel folded in half three times: layered sheets joined by rounded folds"""
    w, d, th, L = .40, .33, .0085, 5; path = []; r = th * .62; nseg = 22
    for l in range(L):
        z = l * th * 1.28; xs = np.linspace(-d / 2, d / 2, nseg) if l % 2 == 0 else np.linspace(d / 2, -d / 2, nseg); path += [(x * (1 - .012 * l), z) for x in xs]
        if l < L - 1: e = path[-1][0]; sg = 1 if l % 2 == 0 else -1; path += [(e + sg * r * 1.5 * math.sin(a), z + r * (1 - math.cos(a))) for a in np.linspace(0, math.pi, 7)[1:-1]]
    P = np.array(path); nx = 34; V = []; UV = []; ln = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for i, u in enumerate(np.linspace(-w / 2, w / 2, nx)):
        for k, (y, z) in enumerate(P):
            q = Vector((u * 6, y * 6, z * 30)); dr = .006 * noise.noise(q) + .003 * noise.noise(q * 3.1); hang = -max(0, y - .13) ** 2 * 1.6 - max(0, abs(u) - .165) * .25; V.append((u + .006 * noise.noise(q * 1.7 + Vector((9, 0, 0))), y + .004 * noise.noise(q + Vector((0, 5, 0))), z + dr + hang)); UV.append((u / .5, ln[k] / .5))
    n = len(P); F = [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(nx - 1) for k in range(n - 1)]
    o = npmesh(name, V, F, 'towel', group, UV); s = o.modifiers.new('t', 'SOLIDIFY'); s.thickness = th; s.offset = 0; apply(o); o.data.shade_smooth(); o.data.transform(Matrix.Rotation(math.radians(rot), 4, 'Z')); o.location = (*loc, .437); return o
def bed():
    m = Mesh(); m.box((.745, .045, .27), (2.135, 1.955, .515), 0, .05, 5); m.out('mattress', 'teal', 'props', .5); m = Mesh(); m.box((.77, .07, .10), (2.11, 1.93, .27), 0, .01)
    for x in (.83, 2.05):
        for y in (.13, 1.87): m.box((x - .03, y - .03, 0), (x + .03, y + .03, .11), 0, .003)
    m.out('bedbase', 'bedbase', 'props', .6)
    d = np.load(CACHE + '/sheet.npz'); npmesh('sheet', d['v'], d['f'], 'sheet', 'sheet', d['uv'])
    d = np.load(CACHE + '/cover.npz'); npmesh('cover', d['v'], d['f'], 'sheet', 'cover', d['uv'])
def laundry():
    m = Mesh(); m.sphere((.37, 2.92, .325), .325, 0, 48, 28); m.out('ball', 'ball', 'props', .5); d = np.load(CACHE + '/laundry.npz')
    for n, mt in (('plaid', 'plaid'), ('cream', 'cream'), ('greycloth', 'greycloth'), ('plaid2', 'plaid')): npmesh('laundry_' + n, d[n + '_v'], d[n + '_f'], mt, 'props', d[n + '_uv'] / .45, sub=1)
def bedside():
    x0, x1, y0, y1, h = 2.72, 3.26, .10, .56, .64; m = Mesh(); m.box((x0, y0, .05), (x1, y1, h - .022), 0, .004); m.box((x0 - .015, y0 - .0, h - .022), (x1 + .012, y1 + .018, h), 0, .006, 3); m.box((x0 + .01, y0 + .01, 0), (x1 - .01, y1 - .01, .05), 0)
    for k in range(3): z = .075 + k * .182; m.box((x0 + .022, y1 - .004, z), (x1 - .022, y1 + .014, z + .168), 0, .005); [m.lathe([(0, .008), (.45, .007), (.6, .013), (.85, .014), (1, .008)], (x, y1 + .012, z + .084), (x, y1 + .040, z + .084), 0, 18) for x in (x0 + .14, x1 - .14)]
    m.out('bedside', 'mahogany', 'props', .6); z = h
    m = Mesh(); m.box((2.86, .34, z), (2.955, .385, z + .125), 0, .008, 3); m.tube([(2.905, .372, z + .03), (2.905, .43, z + .015), (2.90, .52, z - .004), (2.90, .592, z - .03), (2.905, .60, .42), (2.93, .62, .2), (2.96, .66, .02), (3.1, .74, .008)], .0032, 1, 8); m.out('pinkclock', ['pink', 'plastic_w'], 'props', .3)
    m = Mesh(); m.sphere((3.02, .26, z + .062), .06, 0, 28, 16, (1.25, 1, .95)); m.out('lemon', 'lemon', 'props', .3); m = Mesh(); m.sphere((3.17, .43, z + .033), .033, 0, 24, 14); m.out('tennis', 'lime', 'props', .1)
    m = Mesh(); n0 = len(m.bm.faces); m.sphere((2.80, .46, z + .026), .026, 0, 20, 12); soccer(m); m.out('soccer', ['plastic_w', 'plastic_b'], 'props', .1); m = Mesh(); m.lathe([(0, .021), (.7, .021), (1, .017)], (2.99, .50, z), (2.99, .50, z + .030), 0, 24); m.out('puck', 'plastic_b', 'props', .1)
    for i, (x, y, r, hh) in enumerate(((2.79, .24, .033, .135), (3.13, .33, .032, .125))):
        m = Mesh(); t = .0022; prof = [(0, .0005), (0, r * .82), (.02, r * .86), (1, r), (1, r - t), (.07, r * .86 - t), (.06, .0005)]; ring = lathe_open(m, prof, (x, y, z), hh); m.out(f'glass{i}', 'glass', 'glass', .1)
    m = Mesh(); m.sphere((3.0, .20, z + .175), .058, 0, 28, 18); m.out('globe', 'glass', 'glass', .1)
def soccer(m):
    from itertools import product
    p = (1 + 5 ** .5) / 2; ic = [Vector(v).normalized() for a, b in product((-1, 1), repeat=2) for v in ((0, a, b * p), (a, b * p, 0), (b * p, 0, a))]
    for f in m.bm.faces:
        d = (f.calc_center_median() - Vector((2.80, .46, .666))).normalized()
        if max(d.dot(i) for i in ic) > .945: f.material_index = 1
def lathe_open(m, prof, base, h, n=28):
    rings = [[m.bm.verts.new((base[0] + r * math.cos(2 * math.pi * i / n), base[1] + r * math.sin(2 * math.pi * i / n), base[2] + t * h)) for i in range(n)] for t, r in prof]
    for a, b in zip(rings, rings[1:]):
        for i in range(n): f = m.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])); f.smooth = True
def luggage():
    d = np.load(CACHE + '/bag.npz'); npmesh('bag', d['v'], d['f'], 'nylon', 'props', box=.4, sub=1); c = d['v'].mean(0); top = d['v'][:, 2].max(); a = .18; R = Matrix.Rotation(a, 3, 'Z'); at = lambda x, y, z: Vector((c[0], c[1], 0)) + R @ Vector((x, y, z)); m = Mesh()
    for s in (-1, 1): m.tube([at(s * .07 + s * .03 * math.sin(t * math.pi), -.12 + .24 * t, top - .025 + .11 * math.sin(t * math.pi) ** .6) for t in np.linspace(0, 1, 20)], .009, 0, 8)
    def strip(pts, w, mi):
        prev = None
        for p in pts:
            q = [m.bm.verts.new(p + R @ Vector((0, k * w, 0))) for k in (-.5, .5)]
            if prev: f = m.bm.faces.new((prev[0], q[0], q[1], prev[1])); f.material_index = mi; f.smooth = True
            prev = q
    strip([at(-.09 - .10 * t, .03, top + .055 - .16 * t ** 1.6) for t in np.linspace(0, 1, 9)], .055, 2); strip([at(-.10 - .07 * t, -.05 - .02 * t, top + .06 - .06 * t - .05 * t * t) for t in np.linspace(0, 1, 9)], .075, 1); o = m.out('bagstraps', ['strap', 'tagy', 'tag'], 'props', .3)
    l = o.data.uv_layers['UV0']; cnt = 0
    for p in o.data.polygons:
        if p.material_index == 2: t0 = cnt / 8; cnt += 1; [setattr(l.data[li], 'uv', (u, 1 - (t0 + v / 8))) for li, (u, v) in zip(p.loop_indices, ((0, 0), (0, 1), (1, 1), (1, 0)))]
    m = Mesh(); m.box((2.235, .06, .035), (2.60, .30, .60), 0, .045, 5)      # galaxy hard-shell case beside the bed head
    m.out('suitcase', 'galaxy', 'props', .5); m = Mesh()
    for x in (2.27, 2.565):
        for y in (.09, .27): m.sphere((x, y, .024), .024, 0, 14, 8)
    m.tube([(2.33, .18, .59), (2.33, .18, .632), (2.36, .18, .642), (2.475, .18, .642), (2.505, .18, .632), (2.505, .18, .59)], .008, 0, 10); m.out('suitbits', 'plastic_b', 'props', .2)
def closet():
    x0, x1, y0, y1, z0, z1 = .06, 2.14, D + .02, D + .60, .06, 2.16; m = Mesh()
    for q in ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], [(x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)]): m.quad(q)
    for a, b, zz in ((x0, CL[0], 0), (CL[1], x1, 0)): m.quad([(a, y0, z0), (a, y0, z1), (b, y0, z1), (b, y0, z0)])
    m.out('closetbox', 'closetin', 'closet', 1.0, recalc=False); m = Mesh()
    for z in (.56, 1.0, 1.72): m.box((x0, y0 + .03, z), (x1, y1, z + .018), 0, .002, 1)
    m.box((1.18, y0 + .035, .06), (1.198, y1, 1.72), 0, .002, 1); m.out('shelves', 'closetin', 'closet', 1.0)
    d = np.load(CACHE + '/pack.npz'); v = d['v'] + np.array([-.42, .05, 0]); npmesh('pack', v, d['f'], 'nylon', 'closet', box=.4, sub=1); m = Mesh(); yb = v[:, 1].min()
    for x in (.50, .76): m.tube([(x, yb + .06 - .05 * math.sin(t * math.pi), 1.05 + .30 * t) for t in np.linspace(0, 1, 12)], .012, 0, 8)
    m.box((.55, yb - .006, 1.10), (.71, yb + .04, 1.24), 0, .01); m.out('packbits', 'red', 'closet', .3); m = Mesh(); f = m.box((.40, y0 + .10, .58), (1.02, y0 + .44, .84), 0, .002, 1); o = m.out('carton', ['carton'], 'closet', .5)
    l = o.data.uv_layers['UV0']
    for p in o.data.polygons:
        if p.normal.y < -.5: [setattr(l.data[li], 'uv', ((o.data.vertices[o.data.loops[li].vertex_index].co.x - .40) / .62, (o.data.vertices[o.data.loops[li].vertex_index].co.z - .58) / .26)) for li in p.loop_indices]
    m = Mesh(); m.sphere((.62, y0 + .30, .19), .15, 0, 26, 14, (1.5, 1, .85)); o = m.out('orangebag', 'orange', 'closet', .3); [setattr(v, 'co', v.co + .03 * noise.noise_vector(v.co * 9)) for v in o.data.vertices]
    m = Mesh(); m.lathe([(0, .012), (1, .012)], (1.198, y0 + .30, 1.62), (x1, y0 + .30, 1.62), 0, 14); m.out('rail', 'steel', 'closet', .2); rng = np.random.default_rng(3)
    for k, mt in enumerate(('greycloth', 'nylon', 'plaid', 'cream', 'nylon')):
        x = 1.32 + k * .15; m = Mesh(); N = 18; R = 26; rows = []
        for j in range(N):
            t = j / (N - 1); wd = .05 + .165 * min(1, t * 5) ** .6; th = .022 + .02 * t; rows.append([m.bm.verts.new((x + (th * math.sin(a) + .010 * noise.noise(Vector((math.cos(a) * 2 + k * 7, t * 3, math.sin(a) * 2))) * (1 + 2 * t)), y0 + .30 + wd * math.cos(a), 1.57 - .82 * t - (.05 if 0 < t < .06 else 0) * abs(math.cos(a)))) for a in np.linspace(0, 2 * math.pi, R, endpoint=False)])
        for a, b in zip(rows, rows[1:]):
            for i in range(R): f = m.bm.faces.new((a[i], a[(i + 1) % R], b[(i + 1) % R], b[i])); f.smooth = True
        m.tube([(x, y0 + .30, 1.56), (x, y0 + .30, 1.60), (x, y0 + .315, 1.632), (x, y0 + .30, 1.64)], .0018, 1, 6); m.out(f'shirt{k}', [mt, 'steel'], 'closet', .45)
def hall():
    x0, x1, y0, y1 = *HX, *HY; m = Mesh()
    wallholes(m, 0, x0, y0, y1, 0, H, [SIDE], False); wallholes(m, 0, x1, y0, y1, 0, H, [], True); wallholes(m, 1, y0, x0, x1, 0, H, [DOOR], False); wallholes(m, 1, y1, x0, x1, 0, H, [KD], True)
    for a, b, c in ((SIDE[0], SIDE[1], x0),): m.quad([(c, a, 0), (c, a, 2.06), (c - .1, a, 2.06), (c - .1, a, 0)]); m.quad([(c, b, 0), (c - .1, b, 0), (c - .1, b, 2.06), (c, b, 2.06)]); m.quad([(c, a, 2.06), (c, b, 2.06), (c - .1, b, 2.06), (c - .1, a, 2.06)])
    m.quad([(KD[0], y1, 0), (KD[0], y1, 2.06), (KD[0], y1 + .1, 2.06), (KD[0], y1 + .1, 0)]); m.quad([(KD[1], y1, 0), (KD[1], y1 + .1, 0), (KD[1], y1 + .1, 2.06), (KD[1], y1, 2.06)]); m.quad([(KD[0], y1, 2.06), (KD[1], y1, 2.06), (KD[1], y1 + .1, 2.06), (KD[0], y1 + .1, 2.06)]); m.out('hallwalls', 'wall', 'hall', 1.0, recalc=False)
    m = Mesh(); m.quad([(x0, y0, H), (x0, y1, H), (x1, y1, H), (x1, y0, H)]); m.out('hallceil', 'ceil', 'hall', 1.0, recalc=False)
    m = Mesh(); m.quad([(x0, DD, 0), (x1, DD, 0), (x1, y1 + .1, 0), (x0, y1 + .1, 0)]); m.quad([(.4, y1 + .1, 0), (5.6, y1 + .1, 0), (5.6, 11.2, 0), (.4, 11.2, 0)]); m.quad([(x0 - 2, SIDE[0] - .8, 0), (x0, SIDE[0] - .8, 0), (x0, SIDE[1] + .8, 0), (x0 - 2, SIDE[1] + .8, 0)]); flooruv(m.out('hallfloor', 'floor', 'hall', 1.0, recalc=False))
    m = Mesh(); sk = lambda f, w: [(w, 0), (w + f * .013, 0), (w + f * .013, .055), (w + f * .009, .064), (w, .067)]; m.prism(sk(1, x0), 1, y0, SIDE[0] - .058); m.prism(sk(1, x0), 1, SIDE[1] + .058, y1); m.prism(sk(-1, x1), 1, y0, y1)
    def ax(y, f, a, b): m.box((a - .058, y, 0), (a, y + f * .016, 2.118), 0, .004); m.box((b, y, 0), (b + .058, y + f * .016, 2.118), 0, .004); m.box((a, y, 2.06), (b, y + f * .016, 2.118), 0, .004)
    ax(y0, 1, DOOR[0], DOOR[1]); ax(y1, -1, KD[0], KD[1]); m.box((x0, SIDE[0] - .058, 0), (x0 + .016, SIDE[0], 2.118), 0, .004); m.box((x0, SIDE[1], 0), (x0 + .016, SIDE[1] + .058, 2.118), 0, .004); m.box((x0, SIDE[0], 2.06), (x0 + .016, SIDE[1], 2.118), 0, .004)
    for a, b in (((2.44, 5.72, H - .014), (2.49, 6.42, H)), ((3.03, 5.72, H - .014), (3.08, 6.42, H)), ((2.49, 5.72, H - .014), (3.03, 5.77, H)), ((2.49, 6.37, H - .014), (3.03, 6.42, H))): m.box(a, b, 0, .003)   # ceiling hatch
    m.out('halltrim', 'trim', 'hall', 1.0)
    # side room: yellow light behind a half open door
    m = Mesh(); a, b = SIDE[0] - .8, SIDE[1] + .8; X = x0 - .1
    for q in ([(X - 1.9, a, 0), (X - 1.9, b, 0), (X - 1.9, b, H), (X - 1.9, a, H)], [(X - 1.9, a, 0), (X - 1.9, a, H), (X, a, H), (X, a, 0)], [(X - 1.9, b, 0), (X, b, 0), (X, b, H), (X - 1.9, b, H)], [(X - 1.9, a, H), (X - 1.9, b, H), (X, b, H), (X, a, H)]): m.quad(q)
    wallholes(m, 0, X, a, b, 0, H, [SIDE], True); m.out('sideroom', 'kwall', 'hall', 1.0)
    m = Mesh(); m.box((X - .80, SIDE[1] - .036, .006), (X, SIDE[1], 2.05), 0, .0015, 1); lever(m, X - .74, SIDE[1] - .036, 1.02, -1, 1, 1); o = m.out('sidedoor', ['doorpaint', 'steel'], 'hall', 1.0); o.data.transform(Matrix.Translation((-X, -SIDE[1], 0))); o.location = (X, SIDE[1], 0); o.rotation_euler = (0, 0, math.radians(-28))
    # kitchen
    m = Mesh(); a, b, c, d = .4, 5.6, y1 + .1, 11.2
    for q in ([(a, d, 0), (b, d, 0), (b, d, H), (a, d, H)][::-1], [(a, c, 0), (a, d, 0), (a, d, H), (a, c, H)], [(b, c, 0), (b, c, H), (b, d, H), (b, d, 0)], [(a, c, H), (a, d, H), (b, d, H), (b, c, H)]): m.quad(q)
    wallholes(m, 1, c, a, b, 0, H, [KD], False); m.out('kitchen', 'kwall', 'hall', 1.0)
    m = Mesh(); m.box((1.7, 8.75, .06), (2.95, 9.35, .88), 1, .003); m.box((1.65, 8.45, .88), (3.0, 9.40, .92), 0, .004); m.box((.42, 10.55, 0), (5.58, 11.19, .90), 1, .004); m.box((.42, 10.53, .90), (5.58, 11.19, .93), 0, .003); m.box((.42, 10.85, 1.5), (2.2, 11.19, 2.3), 1, .004); m.out('bench', ['bench', 'darkcab'], 'hall', 1.0)
    m = Mesh()
    for sx in (2.02, 2.46, 2.88):
        y = 8.42; m.box((sx - .19, y - .16, .66), (sx + .19, y + .16, .685), 1, .01, 3)
        for k in (-1, 1): m.tube([(sx + k * .15, y - .13, .66), (sx + k * .20, y - .19, .012), (sx + k * .20, y + .19, .012), (sx + k * .15, y + .13, .66)], .0065, 0, 8)
        for yy, s in ((-.17, -1), (.17, 1)): m.tube([(sx - .185, y + yy, .24), (sx + .185, y + yy, .24)], .0055, 0, 8)
    m.out('stools', ['plastic_b', 'seat'], 'hall', .4); m = Mesh()
    for px in (2.10, 2.72): m.tube([(px, 8.95, H), (px, 8.95, 1.93)], .004, 0, 6); m.lathe([(0, .02), (.1, .055), (.9, .062), (1, .062)], (px, 8.95, 1.95), (px, 8.95, 1.70), 0, 22); m.sphere((px, 8.95, 1.69), .035, 1, 14, 10)
    m.out('pendants', ['plastic_b', 'bulb'], 'hall', .3); m = Mesh(); m.lathe([(0, .07), (.3, .12), (1, .17), (.92, .15)], (2.35, 9.0, .92), (2.35, 9.0, 1.01), 0, 26)
    for i, (x, y) in enumerate(((2.30, 8.97), (2.40, 9.03), (2.36, 8.93), (2.33, 9.06), (2.42, 8.94))): m.sphere((x, y, 1.03 + .01 * (i % 2)), .042, 1 + i % 2, 16, 10)
    m.out('fruit', ['darkcab', 'fruit', 'leaf'], 'hall', .3)
    nx, nz = 60, 26; V = []; UV = []   # patterned cloth tied up in the top right corner of the kitchen doorway
    for j in range(nz):
        for i in range(nx): u, v = i / (nx - 1), j / (nz - 1); x = 2.62 + .60 * u + .10 * v * (1 - u); V.append((x + .0, y1 + .13 + .028 * math.sin(u * 34 + v * 3) * (.4 + v) + .02 * noise.noise(Vector((u * 5, v * 4, 1))), 2.13 - v * (.20 + .72 * u ** 1.5) )); UV.append((u * .9, v * .6))
    npmesh('curtain', V, [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(nz - 1) for i in range(nx - 1)], 'curtain', 'hall', UV)

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True); M(); shell(); doors(); plates(); oyster(); blinds(); chair(); towel(); bed(); laundry(); bedside(); luggage(); closet(); hall()
    import people; people.build(sys.modules[__name__]); bpy.context.view_layer.update(); return OBJ
