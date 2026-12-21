"""second UV set: one packed lightmap atlas per group. Run once; writes scene_uv.blend"""
import bpy, os, sys, time; B = os.environ['CP_BUILD']
ATLAS = dict(shell=2048, props=1536, hall=1024, closet=768, sheet=1024, cover=768, body=1024, blind=1024)
GRID = {'sheet', 'shirt', 'cover', 'towel', 'laundry_plaid', 'laundry_cream', 'laundry_greycloth', 'laundry_plaid2', 'curtain'}
def hair_uv(bpy):
    """leg hair borrows the light of the skin it grows from"""
    import numpy as np; from scipy.spatial import cKDTree
    L, H = bpy.data.objects['legs'], bpy.data.objects['leghair']; g = lambda c, a, n: (lambda x: (c.foreach_get(a, x), x.reshape(-1, n) if n > 1 else x)[1])(np.empty(len(c) * n, np.float32 if a != 'vertex_index' else np.int32))
    lv, luv, hv = g(L.data.vertices, 'co', 3), g(L.data.uv_layers['UV1'].data, 'uv', 2), g(H.data.vertices, 'co', 3); li, hi = g(L.data.loops, 'vertex_index', 1), g(H.data.loops, 'vertex_index', 1); fc = np.array([p.loop_start for p in L.data.polygons]); fn = np.array([p.loop_total for p in L.data.polygons]); cv = np.add.reduceat(lv[li], fc) / fn[:, None]; cu = np.add.reduceat(luv, fc) / fn[:, None]
    u1 = H.data.uv_layers.get('UV1') or H.data.uv_layers.new(name='UV1'); u1.data.foreach_set('uv', cu[cKDTree(cv).query(hv)[1]][hi].astype(np.float32).ravel())
if __name__ == '__main__':
    # `uv.py body` repacks a single atlas in an existing scene_uv.blend and leaves the others alone
    if len(sys.argv) > 1:
        ATLAS = {k: v for k, v in ATLAS.items() if k in sys.argv[1:]}
    bpy.ops.wm.open_mainfile(filepath=B + ('/scene_uv.blend' if len(sys.argv) > 1 else '/scene.blend')); obs = [o for o in bpy.data.objects if 'group' in o]
    for g, N in ATLAS.items():
        t = time.time(); L = [o for o in obs if o['group'] == g and o.name != 'leghair']
        for o in L:
            me = o.data; u0 = me.uv_layers.get('UV0') or me.uv_layers.new(name='UV0'); u1 = me.uv_layers.get('UV1') or me.uv_layers.new(name='UV1', do_init=True); me.uv_layers.active = u1
        bpy.ops.object.select_all(action='DESELECT'); A = [o for o in L if o.name not in GRID]
        if A:
            [o.select_set(True) for o in A]; bpy.context.view_layer.objects.active = A[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.0, area_weight=0); bpy.ops.object.mode_set(mode='OBJECT')
        [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=2.5 / N, shape_method='AABB'); bpy.ops.object.mode_set(mode='OBJECT')
        print('UV1', g, len(L), '%.1fs' % (time.time() - t), flush=True)
    hair_uv(bpy); bpy.ops.wm.save_as_mainfile(filepath=B + '/scene_uv.blend')
