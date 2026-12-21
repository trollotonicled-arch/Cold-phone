"""scene_uv.blend + freshly built dynamic meshes -> build/house.glb, plus lightmap/yard/texture encoding is in encode.py"""
import bpy, os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
B = os.environ['CP_BUILD']; import scene as S, people
bpy.ops.wm.open_mainfile(filepath=B + '/scene_uv_baked.blend')
for o in list(bpy.data.objects):
    if o.get('group') in ('dyn', 'fig'): bpy.data.objects.remove(o)
for m in bpy.data.materials: S.MATS[m.name] = m
S.mat('skin_hand', tex='skin_hand', rough=.5, spec=.35); S.mat('hair', (44, 31, 24)); people.hand(S); people.figure(S)
if len(sys.argv) > 1:   # look-dev: one frame per hand pose
    import preview; from mathutils import Vector; preview.light('day'); preview.cycles(12); sc = bpy.context.scene; sc.view_settings.exposure = -2.4; c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; sc.render.resolution_x = sc.render.resolution_y = 300; c.clip_start = .01
    for x in bpy.data.objects: x.hide_render = x.type == 'MESH' and x.name != 'hand'
    ks = bpy.data.objects['hand'].data.shape_keys.key_blocks
    for k in ('Basis', 'open', 'grip', 'point', 'hook'):
        for q in ks[1:]: q.value = float(q.name == k)
        for v, p in (('top', (-.02, -.12, .48)), ('side', (-.45, .02, .06))): o.location = p; o.rotation_euler = (Vector((-.01, .04, 0)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(); c.angle = .55; sc.render.filepath = f'{B}/h_{k}_{v}.png'; bpy.ops.render.render(write_still=True)
    for x in bpy.data.objects: x.hide_render = x.type == 'MESH' and x.get('group') != 'fig'
    o.location = (.25, -1.4, 1.62); o.rotation_euler = (Vector((0, 0, 1.5)) - o.location).to_track_quat('-Z', 'Y').to_euler(); c.angle = .7; sys.exit()
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.objects:
    if 'group' not in o: continue
    o.select_set(True); l = o.data.uv_layers
    if o['group'] in ('dyn', 'fig', 'glass') or 'UV1' not in l: pass
for m in bpy.data.materials:   # materials travel by name only; the engine owns the textures
    if m.use_nodes:
        nt = m.node_tree; b = nt.nodes.get('Principled BSDF'); [nt.links.remove(x) for x in list(nt.links) if x.to_node == b]
bpy.ops.export_scene.gltf(filepath=B + '/house_raw.glb', use_selection=True, export_format='GLB', export_extras=True, export_materials='EXPORT', export_image_format='NONE', export_yup=True, export_apply=False, export_morph=True, export_morph_normal=True, export_animations=False, export_attributes=False)
print('GLB', os.path.getsize(B + '/house_raw.glb') // 1024, 'KB')
import json; json.dump({m.name: {k: (list(v) if hasattr(v, '__len__') and not isinstance(v, str) else v) for k, v in dict(m['cp']).items()} for m in bpy.data.materials if 'cp' in m}, open(B + '/materials.json', 'w'))
