#!/usr/bin/env python3
"""Make the light version of every map (numpy only):  data/<cty>/<census>/<name>.json -> <name>.lite.json

Same areas, names and figures; only the shapes are simpler. Each shared border is simplified once, so neighbours still fit together.
Run it again after ANY change to the shapes:  python3 tools/build-lite.py
"""
import os, json
import numpy as np
from topo_lite import _dp
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
TOL = {'unit': 250, 'region': 350, 'country': 500}                        # metres a simplified border may move away from the real one
OWN = {'gr-communities': 120}                                               # small town communities need finer borders
ISLET = 0.5                                                               # km2: smaller separate pieces are left out (an area always keeps its largest)

def lite(t, tol):
    s, tr = np.array(t['transform']['scale']), np.array(t['transform']['translate'])
    k = np.array([111.32 * np.cos(np.radians(tr[1] + s[1] * 5e4)), 110.95]) * 1000
    grid = [np.cumsum(np.array(a), axis=0) for a in t['arcs']]            # integer grid positions
    M = [a * s * k for a in grid]                                         # the same in metres
    def simple(i):
        a = M[i]
        if len(a) <= 3: return grid[i]
        if (grid[i][0] == grid[i][-1]).all():                             # a closed ring in one piece: split at the farthest point
            f = int(np.argmax(np.hypot(*(a - a[0]).T)))
            idx = np.unique(np.r_[_dp(a[:f + 1], tol), _dp(a[f:], tol) + f])
        else: idx = _dp(a, tol)
        return grid[i][idx]
    new = [simple(i) for i in range(len(grid))]
    def ring(refs, A):
        out = []
        for i in refs:
            a = A[i] if i >= 0 else A[~i][::-1]
            out += list(a if not out else a[1:])
        return np.array(out)
    def km2(r): return abs(np.dot(r[:, 0], np.roll(r[:, 1], -1)) - np.dot(r[:, 1], np.roll(r[:, 0], -1))) / 2e6
    keep = []
    for g in t['objects']['u']['geometries']:
        polys = g['arcs'] if g['type'] == 'MultiPolygon' else [g['arcs']]
        size = [km2(ring(p[0], M)) for p in polys]
        polys = [p for p, z in zip(polys, size) if z >= ISLET or z == max(size)]
        for p in polys:                                                   # a ring squeezed flat gets its full border back
            for r in p:
                q = ring(r, new)
                if len(q) < 4 or km2(q * s * k) == 0:
                    for i in r: j = i if i >= 0 else ~i; new[j] = grid[j]
        keep.append((g, polys))
    used, arcs = {}, []                                                   # store only the borders still in use
    def ref(i):
        j = i if i >= 0 else ~i
        if j not in used: used[j] = len(arcs); arcs.append(np.diff(new[j], axis=0, prepend=[[0, 0]]).tolist())
        return used[j] if i >= 0 else ~used[j]
    geoms = []
    for g, polys in keep:
        pl = [[[ref(i) for i in r] for r in p] for p in polys]
        geoms.append({'type': 'Polygon' if len(pl) == 1 else 'MultiPolygon', 'arcs': pl[0] if len(pl) == 1 else pl, 'properties': g['properties']})
    return {**t, 'objects': {'u': {'type': 'GeometryCollection', 'geometries': geoms}}, 'arcs': arcs}

R = json.load(open(os.path.join(ROOT, 'registry.json'), encoding='utf-8'))
for c in R['countries']:
    for n in c['censuses']:
        for d in n['datasets']:
            f = os.path.join(ROOT, c['id'], n['id'], d['file']); out = f[:-5] + '.lite.json'
            t = json.load(open(f, encoding='utf-8')); u = lite(t, OWN.get(d['id'], TOL[d['role']]))
            json.dump(u, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            pts = lambda x: sum(len(a) for a in x['arcs'])
            print(f"{d['id']:22} points {pts(t):>8} -> {pts(u):>7}   size {os.path.getsize(f) / 1e6:6.2f} -> {os.path.getsize(out) / 1e6:5.2f} MB")
