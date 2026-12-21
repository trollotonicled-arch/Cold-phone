"""quick Cycles look-dev frames: python preview.py OUT cam[,cam] [samples] [res]"""
import bpy, sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as S; from mathutils import Vector
CAMS = dict(bed=((1.45, .42, 1.02), (1.35, 3.3, .85), 68), corner=((1.5, 1.6, 1.35), (.3, .1, .75), 68), door=((2.6, 2.2, 1.45), (2.75, 4, 1.05), 68), hall=((2.75, 3.7, 1.5), (2.75, 8, 1.1), 68), side=((1.9, 1.2, 1.3), (3.1, .2, .7), 68), closet=((1.15, 2.5, 1.45), (1.1, 3.8, 1.0), 68), win=((1.2, 1.9, 1.4), (0, 2.2, 1.3), 75), fig=((.3, -1.5, 1.6), (0, 0, 1.45), 44), hand=((0, -.05, .55), (0, .08, 0), 40), ball=((1.3, 1.9, 1.2), (.3, 3, .5), 68), cover=((2.5, 2.9, 1.5), (1.4, .9, .6), 60), legs=((1.45, .75, 1.05), (1.45, 1.7, .55), 60))
def light(state='day'):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']; tc = nt.nodes.new('ShaderNodeTexCoord'); sx = nt.nodes.new('ShaderNodeSeparateXYZ'); cr = nt.nodes.new('ShaderNodeValToRGB'); mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs[1].default_value = -1
    nt.links.new(tc.outputs['Generated'], sx.inputs[0]); nt.links.new(sx.outputs[2], mr.inputs[0]); nt.links.new(mr.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0]); e = cr.color_ramp.elements
    pal = dict(day=[(0, (.30, .33, .24)), (.47, (.40, .43, .32)), (.51, (.84, .92, 1)), (1, (.46, .66, 1))], dusk=[(0, (.05, .05, .06)), (.47, (.06, .06, .08)), (.51, (.62, .36, .30)), (.62, (.28, .26, .46)), (1, (.10, .14, .34))], night=[(0, (.006, .008, .012)), (.5, (.010, .013, .022)), (.56, (.030, .040, .070)), (1, (.012, .018, .040))])[state]
    e[0].position, e[0].color = pal[0][0], (*pal[0][1], 1); e[1].position, e[1].color = pal[-1][0], (*pal[-1][1], 1)
    for p, c in pal[1:-1]: x = e.new(p); x.color = (*c, 1)
    bg.inputs[1].default_value = dict(day=9.0, dusk=2.2, night=1.0)[state]
    def area(loc, rot, sx, sy, portal=False, col=(1, 1, 1), p=10): l = bpy.data.lights.new('a', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.energy = p; l.color = col; l.cycles.is_portal = portal; o = bpy.data.objects.new('a', l); o.location = loc; o.rotation_euler = rot; bpy.context.collection.objects.link(o); return o
    y0, y1, z0, z1 = S.WIN; area((-.13, (y0 + y1) / 2, (z0 + z1) / 2), (0, -math.pi / 2, 0), z1 - z0, y1 - y0, True)
    k = dict(day=1, dusk=.55, night=.035)[state]; warm = (1, .92, .66) if state == 'day' else (1, .74, .36)
    area((3.4, 10.4, 2.3), (0, 0, 0), 3.0, .5, col=warm, p=70 * k); area((1.2, 5.15, 2.35), (0, 0, 0), 1.0, 1.0, col=warm, p=34 * k); area((5.4, 9.2, 1.5), (0, math.pi / 2, 0), 1.2, 1.6, col=(.9, .95, 1) if state == 'day' else (.4, .5, 1), p=40 * k)
def cycles(n):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'; c.samples = n; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 10; c.diffuse_bounces = 8; c.glossy_bounces = 3; c.transmission_bounces = 6; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 6; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; s.render.use_persistent_data = True; s.view_settings.view_transform = 'AgX'
if __name__ == '__main__':
    import time; t = time.time(); out, cams = sys.argv[1], sys.argv[2].split(','); n = int(sys.argv[3]) if len(sys.argv) > 3 else 48; res = int(sys.argv[4]) if len(sys.argv) > 4 else 640; st = sys.argv[5] if len(sys.argv) > 5 else 'day'
    if os.path.exists(S.BUILD + '/scene.blend') and not os.environ.get('REBUILD'):
        bpy.ops.wm.open_mainfile(filepath=S.BUILD + '/scene.blend'); S.OBJ.update({o.name: o for o in bpy.data.objects if 'group' in o})
    else: S.build(); bpy.ops.wm.save_as_mainfile(filepath=S.BUILD + '/scene.blend')
    if out == 'build':
        for n_, o in S.OBJ.items(): print(n_, o['group'], sum(len(p.vertices) - 2 for p in o.data.polygons), [round(x, 2) for x in o.bound_box[0]], [round(x, 2) for x in o.bound_box[6]])
        sys.exit()
    light(st); cycles(n); sc = bpy.context.scene; print('built %.1fs' % (time.time() - t), sum(len(o.data.loop_triangles) or len(o.data.polygons) * 2 for o in S.OBJ.values()), 'tris'); sc.view_settings.exposure = dict(day=1.6, dusk=2.8, night=6)[st]
    cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co; sc.render.resolution_x = int(res * 9 / 16); sc.render.resolution_y = res; cam.sensor_fit = 'VERTICAL'; cam.clip_start = .01
    for c in cams:
        sc.view_settings.exposure = -2.4 if c in ('fig', 'hand') else dict(day=1.6, dusk=2.8, night=6)[st]
        p, q, f = CAMS[c]; co.location = p; co.rotation_euler = (Vector(q) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); cam.angle = math.radians(f)
        for n_, o in S.OBJ.items():
            g = o['group']; o.hide_render = (g in ('body', 'dyn', 'fig')) if c == 'cover' else g == 'cover' or (g in ('dyn', 'fig')) if c not in ('fig', 'hand') else (g != 'fig' if c == 'fig' else n_ != 'hand')
        if c in ('closet',): S.OBJ['closetL'].rotation_euler.z = -1.6; S.OBJ['closetR'].rotation_euler.z = 1.6; S.OBJ['closetL_lever'].hide_render = S.OBJ['closetR_lever'].hide_render = True
        if c == 'hall': S.OBJ['beddoor'].rotation_euler.z = 1.5; S.OBJ['beddoor_lever'].hide_render = True
        sc.render.filepath = f'{out}/pv_{c}_{st}.png'; bpy.ops.render.render(write_still=True); print(c, '%.1fs' % (time.time() - t))
