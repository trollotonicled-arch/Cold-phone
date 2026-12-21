"""Path traced lightmaps. python bake.py STATE JOB[,JOB..]   JOB = atlas[:variant[:size[:spp]]]
Writes build/lm/STATE_atlas[_variant].npy (linear irradiance / pi, denoised, dilated)."""
import bpy, os, sys, time, math, numpy as np; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preview, scene as S, pyoidn as D
from uv import ATLAS
B = os.environ['CP_BUILD']; os.makedirs(B + '/lm', exist_ok=True)
SPP = dict(shell=36, props=32, hall=36, closet=32, sheet=36, cover=28, body=32, blind=28)
VAR = dict(nochair=['chair', 'towel'], noball=['ball', 'laundry_plaid', 'laundry_cream', 'laundry_greycloth', 'laundry_plaid2'], nobag=['bag', 'bagstraps'], empty=['shelves', 'pack', 'packbits', 'carton', 'orangebag', 'rail', 'shirt0', 'shirt1', 'shirt2', 'shirt3', 'shirt4'])
def denoise(a, cov):
    h, w = a.shape[:2]; from scipy.ndimage import distance_transform_edt
    i = distance_transform_edt(~cov, return_distances=False, return_indices=True); a = np.ascontiguousarray(a[tuple(i)].astype(np.float32)); out = np.zeros_like(a)
    dev = D.Device(); dev.commit(); f = D.Filter(dev, 'RTLightmap'); f.set_image(D.OIDN_IMAGE_COLOR, a, D.OIDN_FORMAT_FLOAT3, w, h); f.set_image(D.OIDN_IMAGE_OUTPUT, out, D.OIDN_FORMAT_FLOAT3, w, h); f.commit(); f.execute(); return out
def main():
    st = sys.argv[1]; bpy.ops.wm.open_mainfile(filepath=B + '/scene_uv.blend'); O = {o.name: o for o in bpy.data.objects if 'group' in o}; preview.light(st); preview.cycles(32); sc = bpy.context.scene; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.render.bake.margin = 0; sc.render.bake.use_clear = True; sc.cycles.sample_clamp_indirect = 8
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        nt = m.node_tree; b = nt.nodes.get('Principled BSDF')
        if not b: continue
        b.inputs['Metallic'].default_value = 0; [nt.links.remove(l) for l in list(b.inputs['Normal'].links)]; n = nt.nodes.new('ShaderNodeTexImage'); n.name = 'BAKE'; uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UV1'; nt.links.new(uv.outputs[0], n.inputs[0]); nt.nodes.active = n
    base = {k: list(o.rotation_euler) for k, o in O.items()}
    for job in sys.argv[2].split(','):
        t = time.time(); p = (job.split(':') + ['', '', ''])[:4]; g, v = p[0], p[1]; N = int(p[2] or ATLAS[g]); spp = int(p[3] or SPP[g]); hide = set(VAR.get(v, []))
        for k, o in O.items():
            o.rotation_euler = base[k]; q = o['group']; o.hide_render = q in ('dyn', 'fig') or k in hide or (q == 'body' and not (g == 'body' or v == 'legs')) or (q == 'cover' and g != 'cover')
            if g == 'closet' and k.startswith('closet') and k != 'closetbox': o.hide_render = True
            if g == 'hall' and k.startswith('beddoor'): o.hide_render = True
        if v == 'movechair': c, w = O['chair'], O['towel']; c.location = (2.02, 2.62, 0); w.location = (2.04, 2.60, .437); c.rotation_euler = w.rotation_euler = (0, 0, math.radians(195))
        im = bpy.data.images.new('b', N, N, alpha=True, float_buffer=True); im.generated_color = (0, 0, 0, 0); im.colorspace_settings.name = 'Non-Color'
        for m in bpy.data.materials:
            if m.use_nodes and 'BAKE' in m.node_tree.nodes: m.node_tree.nodes['BAKE'].image = im; m.node_tree.nodes.active = m.node_tree.nodes['BAKE']
        bpy.ops.object.select_all(action='DESELECT'); L = [o for k, o in O.items() if o['group'] == g and k != 'leghair' and not o.hide_render]
        for o in L: o.select_set(True); o.data.uv_layers.active = o.data.uv_layers['UV1']
        bpy.context.view_layer.objects.active = L[0]; sc.cycles.samples = spp; bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=0, use_clear=True)
        a = np.empty(N * N * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(N, N, 4)[::-1]; cov = a[..., 3] > .5; out = denoise(a[..., :3], cov)
        if 'raw' in sys.argv: np.save(f'{B}/lm/raw.npy', a)
        np.save(f'{B}/lm/{st}_{g}{"_" + v if v else ""}.npy', out.astype(np.float16)); bpy.data.images.remove(im)
        if v == 'movechair': O['chair'].location = (.5, .5, 0); O['towel'].location = (.52, .52, .437)
        print('BAKED', st, job, 'cover %.2f mean %.3f p99 %.3f' % (cov.mean(), out[cov].mean(), np.percentile(out[cov], 99)), '%.0fs' % (time.time() - t), flush=True)
if __name__ == '__main__': main()
