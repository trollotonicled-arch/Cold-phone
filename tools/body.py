"""MakeHuman (CC0) body: load, morph, pose with linear blend skinning. No Blender needed for the maths."""
import gzip, json, numpy as np, os
MPFB = os.environ.get('MPFB', '')
def load():
    V, F, sect, g = [], [], {}, None
    for l in open(f'{MPFB}/3dobjs/base.obj'):
        if l.startswith('v '): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('g '): g = l.split()[1]
        elif l.startswith('f '):
            f = [int(t.split('/')[0]) - 1 for t in l.split()[1:]]
            sect.setdefault(g, []).append(f)
    return np.array(V), sect
def target(V, name, w):
    p = f'{MPFB}/targets/{name}.target.gz'
    if not os.path.exists(p): raise SystemExit('missing target ' + name)
    for l in gzip.open(p, 'rt'):
        t = l.split()
        if len(t) == 4 and t[0][0] != '#': V[int(t[0])] += w * np.array([float(x) for x in t[1:]])
def rx(a): a = np.radians(a); c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def ry(a): a = np.radians(a); c, s = np.cos(a), np.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rz(a): a = np.radians(a); c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def rax(ax, a):
    ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax); a = np.radians(a); K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K

class Body:
    """Z up, facing -Y, metres, feet near z=0 (MakeHuman decimetres / 10, y-up converted)"""
    def __init__(s, tall=.35, muscle='averagemuscle', weight='averageweight'):
        V, sect = load()
        target(V, 'macrodetails/caucasian-male-young', 1); target(V, f'macrodetails/universal-male-young-{muscle}-{weight}', 1)
        target(V, f'macrodetails/height/male-young-{muscle}-{weight}-maxheight', tall)
        V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1) / 10; s.V = V; s.F = sect['body']; s.sect = sect
        s.rig = json.load(open(f'{MPFB}/rigs/standard/rig.default.json')); W = json.load(open(f'{MPFB}/rigs/standard/weights.default.json'))['weights']
        s.names = []; todo = [b for b in s.rig]
        while todo:   # parents first
            for b in list(todo):
                p = s.rig[b].get('parent')
                if not p or p in s.names: s.names.append(b); todo.remove(b)
        s.idx = {b: i for i, b in enumerate(s.names)}
        s.head = np.array([s.pt(s.rig[b]['head']) for b in s.names]); s.tail = np.array([s.pt(s.rig[b]['tail']) for b in s.names])
        s.W = np.zeros((len(V), len(s.names)))
        for b, l in W.items():
            for i, w in l: s.W[i, s.idx[b]] = w
        t = s.W.sum(1); s.W[t > 0] /= t[t > 0, None]; s.W[t == 0, s.idx['root']] = 1
    def pt(s, d):
        if d['strategy'] == 'CUBE': return s.V[sorted({v for f in s.sect[d['cube_name']] for v in f})].mean(0)
        if d['strategy'] == 'VERTEX': return s.V[d['vertex_index']]
        if d['strategy'] == 'MEAN': return s.V[d['vertex_indices']].mean(0)
        return np.array(d['default_position'])
    def pose(s, rot, V=None):
        """rot: {bone: 3x3 world-axis rotation about the bone head, applied before the parents'}"""
        n = len(s.names); R = np.zeros((n, 3, 3)); T = np.zeros((n, 3))
        for i, b in enumerate(s.names):
            r = rot.get(b, np.eye(3)); h = s.head[i]; l = h - r @ h; p = s.rig[b].get('parent')
            if p: j = s.idx[p]; R[i] = R[j] @ r; T[i] = R[j] @ l + T[j]
            else: R[i] = r; T[i] = l
        s.R, s.T = R, T; V = s.V if V is None else V
        s.pose_last = np.einsum('vb,bij,vj->vi', s.W, R, V) + s.W @ T; return s.pose_last
    def bone(s, b, which='head'):
        i = s.idx[b]; return s.R[i] @ getattr(s, which)[i] + s.T[i]
    def faces_where(s, mask): return [f for f in s.F if all(mask[v] for v in f)]
