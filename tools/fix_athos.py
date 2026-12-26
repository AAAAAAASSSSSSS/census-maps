#!/usr/bin/env python3
"""Put the detailed Mount Athos polygon (tools/athos.geojson) into the Greece data files and cut Aristotelis to it (numpy only).

The western side of Athos is taken from the detailed line ("west" in the file): the stretch of the Aristotelis border that runs along
it is replaced by exactly the same vertices, so the two areas neither overlap nor leave a gap. In the merged levels (regional units,
regions, country) only the stretches at Athos are replaced. build-gr-2021.py runs this at its end; it is safe to run again.
"""
import os, json
import numpy as np
from topo_lite import topology, shoelace
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, '..', 'data', 'gr', '2021')
NEAR = 40                                                                 # metres: how close the old borders run to the detailed line
load = lambda f: json.load(open(os.path.join(DATA, f), encoding='utf-8'))
def decode(t):
    """-> per feature: list of polygons, each a list of rings in longitude / latitude"""
    s, tr = np.array(t['transform']['scale']), np.array(t['transform']['translate'])
    arcs = [np.cumsum(np.array(a), axis=0) * s + tr for a in t['arcs']]
    def ring(refs):
        out = []
        for i in refs:
            a = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += list(a if not out else a[1:])
        return np.array(out)
    return [[[ring(r) for r in p] for p in (g['arcs'] if g['type'] == 'MultiPolygon' else [g['arcs']])] for g in t['objects']['u']['geometries']]

M = load('municipalities.json'); geo = decode(M); props = [g['properties'] for g in M['objects']['u']['geometries']]
names = [p['n'] for p in props]; ia, ib = names.index('Mount Athos'), names.index('Aristotelis')
A = json.load(open(os.path.join(HERE, 'athos.geojson')))['features'][0]
athos = np.array(A['geometry']['coordinates'][0]); west = np.array(A['properties']['west'])
K = np.array([111320 * np.cos(np.radians(40.35)), 110950])                # degrees -> metres
def dist(p, ring):                                                        # distance from a point to a closed line, metres
    a, b = ring[:-1] * K, ring[1:] * K; q = p * K; d = b - a
    u = np.clip(((q - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    return np.hypot(*(a + u[:, None] * d - q).T).min()

# ---- the common border (west[0..j], south to north) and the rest of the Athos outline (its coast)
def main_part(g): return max(range(len(g)), key=lambda i: abs(shoelace(g[i][0])))
j = 0
while dist(west[j + 1], geo[ib][main_part(geo[ib])][0]) < NEAR: j += 1
line = west[:j + 1]
a = athos[:-1]; near = lambda q: int(np.argmin(np.hypot(*((a - q) * K).T)))
s0, n0, mid = near(line[0]), near(line[-1]), near(line[len(line) // 2])
path = [(s0 + k) % len(a) for k in range((n0 - s0) % len(a) + 1)]
if mid in path: path = [(s0 - k) % len(a) for k in range((s0 - n0) % len(a) + 1)]
coast = np.vstack([line[:1], a[path[1:-1]], line[-1:]])                   # same end points as the common border

def inside(pt, r):
    x, y = pt; xs, ys = r[:, 0], r[:, 1]
    c = ((ys[:-1] > y) != (ys[1:] > y)) & (x < (xs[1:] - xs[:-1]) * (y - ys[:-1]) / (ys[1:] - ys[:-1] + 1e-30) + xs[:-1])
    return c.sum() % 2 == 1
def splice(g, new_line):                                                  # replace the stretch of the main ring between the two ends of new_line
    i = main_part(g); ring = g[i][0][:-1]; m = len(ring)
    s = int(np.argmin(np.hypot(*((ring - new_line[0]) * K).T))); n = int(np.argmin(np.hypot(*((ring - new_line[-1]) * K).T)))
    if (s - n) % m <= m // 2:                                             # the ring runs from the north end to the south end
        out = np.vstack([new_line[::-1], ring[[(s + k) % m for k in range(1, (n - s) % m)]]])
    else:
        out = np.vstack([new_line, ring[[(n + k) % m for k in range(1, (s - n) % m)]]])
    g[i][0] = np.vstack([out, out[:1]])

def write(f, geo, props, bbox):                                           # vertex ids, exterior rings counter-clockwise, holes clockwise
    flat = np.vstack([r for F in geo for p in F for r in p])
    uniq, inv = np.unique(np.round(flat, 7), axis=0, return_inverse=True); inv = inv.reshape(-1)
    pos = 0; ids = []
    for F in geo:
        G = []
        for p in F:
            P = []
            for k, r in enumerate(p):
                v = inv[pos:pos + len(r)]; pos += len(r)
                if v[0] != v[-1]: v = np.append(v, v[0])
                if (shoelace(uniq[v]) < 0) == (k == 0): v = v[::-1]
                P.append(v)
            G.append(P)
        ids.append(G)
    with open(os.path.join(DATA, f), 'w', encoding='utf-8') as out:
        json.dump(topology(ids, props, bbox, uniq, tol=0), out, ensure_ascii=False, separators=(',', ':'))

# ---- every level: Athos itself, the area west of it (common border) and the areas that contain it (its coast)
for f, exact, west_of, around in (('municipalities.json', 'Mount Athos', 'Aristotelis', None), ('regional-units.json', 'Mount Athos', 'Chalkidiki', None),
                                  ('peripheries.json', None, None, 'Central Macedonia'), ('country.json', None, None, 'Greece')):
    T = M if f == 'municipalities.json' else load(f); G = geo if f == 'municipalities.json' else decode(T)
    P = [g['properties'] for g in T['objects']['u']['geometries']]; N = [p['n'] for p in P]
    if exact: G[N.index(exact)] = [[athos]]; splice(G[N.index(west_of)], line)
    else:
        g = G[N.index(around)]; i = main_part(g)                           # the old, rough Athos was stored as a separate piece: remove it
        g[:] = [p for k, p in enumerate(g) if k == i or not inside(p[0].mean(0), athos)]
        splice(g, coast)
    write(f, G, P, T['bbox'])
print('Mount Athos:', len(athos), 'points; common border with Aristotelis:', j + 1, 'points')
