#!/usr/bin/env python3
"""Greece 2021: municipalities, regional units, regions and country -> data/gr/2021 (numpy + openpyxl only).

Run AFTER build-gr-communities-2021.py. Every level here is made by joining the community shapes of communities.json,
so there is no other source of borders.

Inputs:  A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx (ELSTAT), data/gr/2021/communities.json,
         tools/gr_names.json (census code -> English name of the municipality)
Usage:   python3 tools/build-gr-2021.py [xlsx]   then  python3 tools/build-lite.py
Greece has no ethnicity or religion question, so every area has population only (e = r = null).
"""
import sys, os, re, json, collections
import numpy as np, openpyxl
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from elot import elot
from topo_lite import union, topology, shoelace

xlsx = sys.argv[1] if len(sys.argv) > 1 else 'raw/A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx'
OUT = os.path.join(HERE, '..', 'data', 'gr', '2021')

# ---------------------------------------------------------------- census table
rows = [r for r in list(openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(values_only=True))[6:] if r[0] is not None]
lvl = collections.defaultdict(list)
for r in rows: lvl[r[0]].append((str(r[1]), r[2].strip(), int(r[3])))      # (code, Greek name, both sexes total)
country_p = lvl[0][0][2]
PERI = {'111': 'East Macedonia and Thrace', '112': 'Central Macedonia', '121': 'Western Macedonia', '122': 'Epirus', '231': 'Thessaly', '232': 'Central Greece', '241': 'Ionian Islands',
        '242': 'Western Greece', '243': 'Peloponnese', '351': 'Attica', '461': 'North Aegean', '462': 'South Aegean', '471': 'Crete'}
RU = {'11101': 'Rhodope', '11102': 'Drama', '11103': 'Evros', '11104': 'Thasos', '11105': 'Kavala', '11106': 'Xanthi', '11207': 'Thessaloniki', '11208': 'Imathia', '11209': 'Kilkis', '11210': 'Pella', '11211': 'Pieria',
      '11212': 'Serres', '11213': 'Chalkidiki', '11299': 'Mount Athos', '12114': 'Kozani', '12115': 'Grevena', '12116': 'Kastoria', '12117': 'Florina', '12218': 'Ioannina', '12219': 'Arta', '12220': 'Thesprotia',
      '12221': 'Preveza', '23122': 'Larissa', '23123': 'Karditsa', '23124': 'Magnesia', '23125': 'Sporades', '23126': 'Trikala', '23227': 'Phthiotis', '23228': 'Boeotia', '23229': 'Euboea', '23230': 'Evrytania',
      '23231': 'Phocis', '24132': 'Corfu', '24133': 'Zakynthos', '24134': 'Ithaca', '24135': 'Cephalonia', '24136': 'Lefkada', '24237': 'Achaea', '24238': 'Aetolia-Acarnania', '24239': 'Elis', '24340': 'Arcadia',
      '24341': 'Argolis', '24342': 'Corinthia', '24343': 'Laconia', '24344': 'Messenia', '35145': 'Central Athens', '35146': 'North Athens', '35147': 'West Athens', '35148': 'South Athens', '35149': 'East Attica',
      '35150': 'West Attica', '35151': 'Piraeus', '35152': 'Islands', '46153': 'Lesbos', '46154': 'Ikaria', '46155': 'Lemnos', '46156': 'Samos', '46157': 'Chios', '46258': 'Syros', '46259': 'Andros', '46260': 'Thira',
      '46261': 'Kalymnos', '46262': 'Karpathos-Kasos', '46263': 'Kea-Kythnos', '46264': 'Kos', '46265': 'Milos', '46266': 'Mykonos', '46267': 'Naxos', '46268': 'Paros', '46269': 'Rhodes', '46270': 'Tinos',
      '47171': 'Heraklion', '47172': 'Lasithi', '47173': 'Rethymno', '47174': 'Chania'}
assert {c for c, _, _ in lvl[4]} == set(RU) and {c for c, _, _ in lvl[3]} == set(PERI)
PERI_G = dict(zip(PERI, ['Ανατολική Μακεδονία και Θράκη', 'Κεντρική Μακεδονία', 'Δυτική Μακεδονία', 'Ήπειρος', 'Θεσσαλία', 'Στερεά Ελλάδα', 'Ιόνια Νησιά', 'Δυτική Ελλάδα', 'Πελοπόννησος', 'Αττική', 'Βόρειο Αιγαίο', 'Νότιο Αιγαίο', 'Κρήτη']))
RU_G = dict(zip(RU, """Ροδόπη|Δράμα|Έβρος|Θάσος|Καβάλα|Ξάνθη|Θεσσαλονίκη|Ημαθία|Κιλκίς|Πέλλα|Πιερία|Σέρρες|Χαλκιδική|Άγιον Όρος|Κοζάνη|Γρεβενά|Καστοριά|Φλώρινα|Ιωάννινα|Άρτα|Θεσπρωτία|Πρέβεζα|Λάρισα|Καρδίτσα|Μαγνησία|Σποράδες|Τρίκαλα|Φθιώτιδα|Βοιωτία|Εύβοια|Ευρυτανία|Φωκίδα|Κέρκυρα|Ζάκυνθος|Ιθάκη|Κεφαλληνία|Λευκάδα|Αχαΐα|Αιτωλοακαρνανία|Ηλεία|Αρκαδία|Αργολίδα|Κορινθία|Λακωνία|Μεσσηνία|Κεντρικός Τομέας Αθηνών|Βόρειος Τομέας Αθηνών|Δυτικός Τομέας Αθηνών|Νότιος Τομέας Αθηνών|Ανατολική Αττική|Δυτική Αττική|Πειραιάς|Νήσοι|Λέσβος|Ικαρία|Λήμνος|Σάμος|Χίος|Σύρος|Άνδρος|Θήρα|Κάλυμνος|Κάρπαθος-Κάσος|Κέα-Κύθνος|Κως|Μήλος|Μύκονος|Νάξος|Πάρος|Ρόδος|Τήνος|Ηράκλειο|Λασίθι|Ρέθυμνο|Χανιά""".split('|')))
assert len(RU_G) == len(RU) == 75 and len(PERI_G) == 13
NAMES = json.load(open(os.path.join(HERE, 'gr_names.json'), encoding='utf-8'))
muni = [(c, NAMES[c], p) for c, n, p in lvl[5]]
assert len({n for c, n, p in muni}) == len(muni)

# settlements (level 8) -> by municipality (first 7 digits of the code)
ART = re.compile(r',\s*(ο|η|το|οι|τα|αι)(?=\s|\)|$)')                   # "Κομοτηνή,η" = the article of the name, also inside "Α,η - Β,ο" and "Α,το (Β,η)"
clean = lambda s: re.sub(r'\s+', ' ', ART.sub('', s)).strip()
setl = collections.defaultdict(list)
for c, n, p in lvl[8]: setl[c[:7]].append({'n': elot(clean(n)), 'ng': clean(n), 'p': p, 'e': None, 'r': None})
srt = lambda L: sorted(L, key=lambda x: x['n'])
row = lambda n, ng, p: {'n': n, 'ng': ng, 'p': p, 'e': None, 'r': None}

# ---------------------------------------------------------------- community shapes (integer grid positions, so nothing moves)
T = json.load(open(os.path.join(OUT, 'communities.json'), encoding='utf-8'))
scale, shift = np.array(T['transform']['scale']), np.array(T['transform']['translate'])
arcs = [np.cumsum(np.array(a), axis=0) for a in T['arcs']]
def ring(refs):
    out = []
    for i in refs:
        a = arcs[i] if i >= 0 else arcs[~i][::-1]
        out += a.tolist() if not out else a[1:].tolist()
    return out
G = T['objects']['u']['geometries']
geo = [[[ring(r) for r in p] for p in (g['arcs'] if g['type'] == 'MultiPolygon' else [g['arcs']])] for g in G]
flat = np.array([v for F in geo for p in F for r in p for v in r])
uniq, inv = np.unique(flat, axis=0, return_inverse=True); inv = inv.reshape(-1)
LL = uniq * scale + shift
pos = 0; shapes = collections.defaultdict(list); mun_g = {}               # municipality name -> polygons of its communities
for g, F in zip(G, geo):
    name = g['properties']['j']; mun_g[name] = g['properties']['jg']
    for p in F:
        rings = []
        for r in p: rings.append(inv[pos:pos + len(r)]); pos += len(r)
        shapes[name].append(dict(rings=rings))
assert set(shapes) == {n for c, n, p in muni}, set(shapes) ^ {n for c, n, p in muni}
EDGES = collections.Counter((int(a), int(b)) for L in shapes.values() for q in L for r in q['rings'] for a, b in zip(r[:-1], r[1:]))

# ---------------------------------------------------------------- joining
GAP = 5e-4                                                                # deg2 (about 4 km2)
def join(plist):
    """Union of the community polygons. A small hole is filled only when no community lies on its other side (a gap between
    neighbouring polygons of the source); a hole with a neighbour inside it (an enclave) is always kept."""
    own = collections.Counter((int(a), int(b)) for q in plist for r in q['rings'] for a, b in zip(r[:-1], r[1:]))
    def gap(h):
        outside = sum(EDGES[(int(b), int(a))] - own[(int(b), int(a))] > 0 for a, b in zip(h[:-1], h[1:]))
        return outside == 0 and abs(shoelace(LL[h])) < GAP
    return [[p[0]] + [h for h in p[1:] if not gap(h)] for p in union(plist, LL, 0.0)]
def drop_islets(parts, min_deg2=1e-5):                                    # regional units and above: skip rocks smaller than about 0.1 km2
    keep = [q for q in parts if abs(shoelace(LL[q[0]])) >= min_deg2]
    return keep or [max(parts, key=lambda q: abs(shoelace(LL[q[0]])))]

mprops, mgeo, byru, byper = [], [], collections.defaultdict(list), collections.defaultdict(list)
for c, n, p in muni:
    mprops.append({'n': n, 'ng': mun_g[n], 'j': RU[c[:5]], 'jg': RU_G[c[:5]], 'p': p, 'e': None, 'r': None, 'b': srt(setl[c])})
    mgeo.append(join(shapes[n])); byru[c[:5]] += shapes[n]; byper[c[:3]] += shapes[n]
rprops, rgeo = [], []
for c, _, p in lvl[4]:
    rprops.append({'n': RU[c], 'ng': RU_G[c], 'j': PERI[c[:3]], 'jg': PERI_G[c[:3]], 'p': p, 'e': None, 'r': None,
                   'b': srt([row(n, mun_g[n], pp) for cc, n, pp in muni if cc[:5] == c])})
    rgeo.append(drop_islets(join(byru[c])))
pprops, pgeo = [], []
for c, _, p in lvl[3]:
    pprops.append({'n': PERI[c], 'ng': PERI_G[c], 'p': p, 'e': None, 'r': None, 'b': srt([row(RU[cc], RU_G[cc], pp) for cc, _, pp in lvl[4] if cc[:3] == c])})
    pgeo.append(drop_islets(join(byper[c])))
cprops = [{'n': 'Greece', 'ng': 'Ελλάδα', 'p': country_p, 'e': None, 'r': None, 'b': srt([row(PERI[c], PERI_G[c], p) for c, _, p in lvl[3]])}]
cgeo = [drop_islets(join([q for L in shapes.values() for q in L]))]

for f, g, props in (('municipalities.json', mgeo, mprops), ('regional-units.json', rgeo, rprops), ('peripheries.json', pgeo, pprops), ('country.json', cgeo, cprops)):
    json.dump(topology(g, props, T['bbox'], LL), open(os.path.join(OUT, f), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f, len(props), 'areas;', sum(len(x) for x in g), 'pieces;', sum(len(p) - 1 for x in g for p in x), 'holes')
print(sum(x['p'] for x in mprops), 'people in municipalities;', country_p, 'in the country')
