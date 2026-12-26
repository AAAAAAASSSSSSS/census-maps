#!/usr/bin/env python3
"""Greece 2021 census -> data/gr/2021/*.json (numpy + openpyxl only).

Inputs (put them in raw/ or give the paths):
  A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx   ELSTAT table "Γ01 - permanent population by sex and age group", from the whole country down to settlements
  greece_qpkg.gpkg                          OpenStreetMap municipalities (QuickOSM: boundary=administrative, admin_level=7, Greece): the 332 municipalities of the 2019 reform
  geoBoundaries-GRC-ADM3.geojson            only used for the Mount Athos polygon (it is not a level-7 municipality in OSM)
  tools/gr_names.json                       census code -> English name of the municipality

Usage:  python3 tools/build-gr-2021.py [xlsx] [osm.gpkg] [geoBoundaries.geojson]
Greece has no ethnicity or religion question, so every area has population only (e = r = null).
"""
import sys, os, re, json, struct, sqlite3, unicodedata, difflib, collections
import numpy as np, openpyxl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elot import elot
from topo_lite import union, topology, shoelace

HERE = os.path.dirname(os.path.abspath(__file__))
xlsx = sys.argv[1] if len(sys.argv) > 1 else 'raw/A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx'
osm = sys.argv[2] if len(sys.argv) > 2 else 'raw/greece_qpkg.gpkg'
gjs = sys.argv[3] if len(sys.argv) > 3 else 'raw/geoBoundaries-GRC-ADM3.geojson'
OUT = os.path.join(HERE, '..', 'data', 'gr', '2021'); os.makedirs(OUT, exist_ok=True)
TOL, TOL_UP = 3, 6                                                        # simplification tolerance in grid units (1 unit = 1e-4 degrees, about 10 m): municipalities, merged levels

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


# ---------------------------------------------------------------- municipality polygons (OpenStreetMap) <-> census municipalities
def hdr(b): return 8 + [0, 32, 48, 48, 64][(b[3] >> 1) & 7]
def rd(b, o):
    e = '<' if b[o] == 1 else '>'; t = struct.unpack_from(e + 'I', b, o + 1)[0]; o += 5
    if t in (6, 7, 12):
        n = struct.unpack_from(e + 'I', b, o)[0]; o += 4; res = []
        for _ in range(n): r, o = rd(b, o); res += r
        return res, o
    if t == 3:
        nr = struct.unpack_from(e + 'I', b, o)[0]; o += 4; rings = []
        for _ in range(nr):
            n = struct.unpack_from(e + 'I', b, o)[0]; o += 4
            rings.append(np.frombuffer(b, dtype=e + 'f8', count=n * 2, offset=o).reshape(n, 2).astype(float)); o += n * 16
        return [rings], o
    raise SystemExit(f'geometry type {t} not supported')
con = sqlite3.connect(osm); con.row_factory = sqlite3.Row
tbl = con.execute("select table_name from gpkg_contents where data_type='features'").fetchone()[0]
O = []
for r in con.execute(f'select * from "{tbl}"'):
    d = dict(r); g = d['geom']; O.append(dict(name=d['name'], pop=d.get('population'), polys=rd(g, hdr(g))[0]))
muni = [(c, n.replace('ΔΗΜΟΣ ', '').replace('(ΑΥΤΟΔΙΟΙΚΗΤΟ)', '').strip(), p) for c, n, p in lvl[5]]
def nz(s):                                                                # tolerant spelling: accents, final sigma, eta/iota/upsilon, omega/omicron, ai/e
    s = unicodedata.normalize('NFD', s.lower()); s = ''.join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r'[^α-ως]', '', s.replace('δημος', '').replace('(αυτοδιοικητο)', '').replace('ς', 'σ'))
    for a_, b_ in [('ει', 'ι'), ('οι', 'ι'), ('υι', 'ι'), ('η', 'ι'), ('υ', 'ι'), ('ω', 'ο'), ('αι', 'ε')]: s = s.replace(a_, b_)
    return s
MANUAL = {'3514604': 'Δήμος Ηρακλείου Αττικής'}                          # two municipalities are called Irakleiou: this one is in Attica
assign, used = {}, set()
for c, nm in MANUAL.items(): i = [k for k, o in enumerate(O) if o['name'] == nm][0]; assign[c] = i; used.add(i)
cand = sorted(((difflib.SequenceMatcher(None, nz(n), nz(o['name'])).ratio(), c, i) for c, n, p in muni if c not in assign for i, o in enumerate(O) if i not in used), reverse=True)
for sc, c, i in cand:
    if sc >= 0.75 and c not in assign and i not in used: assign[c] = i; used.add(i)
ATHOS = '1129901'
missing = [c for c, n, p in muni if c not in assign]
assert missing == [ATHOS], missing                                       # only Mount Athos has no OSM level-7 polygon
assert len(used) == len(O) == 332
for c, n, p in muni:                                                      # sanity: OSM's own population tag should be in the same range as the census
    if c in assign and O[assign[c]]['pop']:
        try: q = int(O[assign[c]]['pop'])
        except ValueError: continue
        if not .5 < q / p < 2: print('check population of', c, n, p, q)
NAMES = json.load(open(os.path.join(HERE, 'gr_names.json'), encoding='utf-8'))
cname = {c: NAMES[c] for c, n, p in muni}; assert len(set(cname.values())) == len(cname)

# settlements (level 8) -> by municipality (first 7 digits of the code)
ART = re.compile(r',\s*(ο|η|το|οι|τα|αι)(?=\s|\)|$)')                   # "Κομοτηνή,η" = the article of the name, also inside "Α,η - Β,ο" and "Α,το (Β,η)"
def sname(s): return elot(re.sub(r'\s+', ' ', ART.sub('', s)).strip())
setl = collections.defaultdict(list)
for c, n, p in lvl[8]: setl[c[:7]].append({'n': sname(n), 'p': p, 'e': None, 'r': None})
srt = lambda L: sorted(L, key=lambda x: x['n'])
pop_c = {c: p for c, n, p in muni}

# ---------------------------------------------------------------- geometry
ga = json.load(open(gjs, encoding='utf-8'))
athos = [f for f in ga['features'] if f['properties']['shapeName'] == 'Mount Anthos'][0]['geometry']
polys = {c: [[np.array(r, float) for r in p] for p in o['polys']] if False else o['polys'] for c, i in assign.items() for o in [O[i]]}
P = [athos['coordinates']] if athos['type'] == 'Polygon' else athos['coordinates']
polys[ATHOS] = [[np.array(r, float) for r in p] for p in P]
codes = sorted(polys)
allp = np.vstack([r for c in codes for p in polys[c] for r in p])
uniq, inv = np.unique(np.round(allp, 7), axis=0, return_inverse=True); inv = inv.reshape(-1)
pos = 0; P2 = {}
for c in codes:
    out = []
    for p in polys[c]:
        rings = []
        for k, r in enumerate(p):
            ids = inv[pos:pos + len(r)]; pos += len(r)
            if ids[0] != ids[-1]: ids = np.append(ids, ids[0])
            a_ = shoelace(uniq[ids])
            if (k == 0 and a_ < 0) or (k > 0 and a_ > 0): ids = ids[::-1]
            rings.append(ids)
        out.append(dict(rings=rings))
    P2[c] = out
FILL = 5e-4                                                               # deg2 (about 4 km2): smaller holes in the merged levels are gaps between neighbouring polygons, not lakes
bbox = [round(float(uniq[:, 0].min()) - .01, 3), round(float(uniq[:, 1].min()) - .01, 3), round(float(uniq[:, 0].max()) + .01, 3), round(float(uniq[:, 1].max()) + .01, 3)]
LL = np.round(uniq, 7)

# ---------------------------------------------------------------- features
def drop_islets(parts, min_deg2=1e-5):                                    # merged levels: skip rocks smaller than about 0.1 km2 (the municipality level keeps everything)
    keep = [q for q in parts if abs(shoelace(uniq[q[0]])) >= min_deg2]
    return keep or [max(parts, key=lambda q: abs(shoelace(uniq[q[0]])))]
ru_of = lambda c: c[:5]; pe_of = lambda c: c[:3]
mprops, mgeo = [], []
byru = collections.defaultdict(list); byper = collections.defaultdict(list)
for c in codes:
    mprops.append({'n': cname[c], 'j': RU[ru_of(c)], 'p': pop_c[c], 'e': None, 'r': None, 'b': srt(setl[c])})
    mgeo.append([q['rings'] for q in P2[c]])
    byru[ru_of(c)] += P2[c]; byper[pe_of(c)] += P2[c]
rprops = []; rgeo = []
for c, n, p in lvl[4]:
    members = [(cc, nn, pp) for cc, nn, pp in muni if ru_of(cc) == c]
    rprops.append({'n': RU[c], 'j': PERI[c[:3]], 'p': p, 'e': None, 'r': None, 'b': srt([{'n': cname[cc], 'p': pp, 'e': None, 'r': None} for cc, nn, pp in members])})
    rgeo.append(drop_islets(union(byru[c], uniq, FILL)))
pprops = []; pgeo = []
for c, n, p in lvl[3]:
    pprops.append({'n': PERI[c], 'p': p, 'e': None, 'r': None, 'b': srt([{'n': RU[cc], 'p': pp, 'e': None, 'r': None} for cc, nn, pp in lvl[4] if cc[:3] == c])})
    pgeo.append(drop_islets(union(byper[c], uniq, FILL)))
allm = [q for Pq in byper.values() for q in Pq]
cprops = [{'n': 'Greece', 'p': country_p, 'e': None, 'r': None, 'b': srt([{'n': PERI[c], 'p': p, 'e': None, 'r': None} for c, n, p in lvl[3]])}]
cgeo = [drop_islets(union(allm, uniq, FILL))]

for nm, geo in (('regional units', rgeo), ('peripheries', pgeo), ('country', cgeo)):
    print(nm, 'parts:', collections.Counter(len(x) for x in geo).most_common(6), 'holes:', sum(len(p) - 1 for x in geo for p in x))
W = lambda f, t: json.dump(t, open(os.path.join(OUT, f), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
W('municipalities.json', topology(mgeo, mprops, bbox, LL, tol=TOL))
W('regional-units.json', topology(rgeo, rprops, bbox, LL, tol=TOL_UP))
W('peripheries.json', topology(pgeo, pprops, bbox, LL, tol=TOL_UP))
W('country.json', topology(cgeo, cprops, bbox, LL, tol=TOL_UP))
import runpy; runpy.run_path(os.path.join(HERE, 'fix_athos.py'))     # detailed Mount Athos, Aristotelis cut to it
print(len(mprops), 'municipality shapes;', sum(x['p'] for x in mprops), 'people in municipalities;', country_p, 'in the country')
