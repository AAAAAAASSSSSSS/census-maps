#!/usr/bin/env python3
"""Greece 2021: the Communities level and the Greek place names (numpy + openpyxl only). Run AFTER build-gr-2021.py.

Inputs:  A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx (ELSTAT) and Municipal_Communities_Dimotikés_Koinótites_Greece_2021.geojson
         (property KAL2022 = the last 8 digits of the census code of a community).
Usage:   python3 tools/build-gr-communities-2021.py [xlsx] [geojson]   then  python3 tools/build-lite.py
Writes communities.json and adds the Greek names (ng = area, jg = parent) to the other four Greek files; their shapes are not touched.
"""
import sys, os, re, json, ast, unicodedata, difflib, collections
import numpy as np, openpyxl
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from elot import elot
from topo_lite import topology, shoelace
OUT = os.path.join(HERE, '..', 'data', 'gr', '2021')
xlsx = sys.argv[1] if len(sys.argv) > 1 else 'raw/A1602_SAM03_TB_DC_00_2021_C01_F_GR.xlsx'
gjs = sys.argv[2] if len(sys.argv) > 2 else 'raw/Municipal_Communities_Dimotikés_Koinótites_Greece_2021.geojson'
# English names of regions / regional units: the ones build-gr-2021.py uses
src = ast.parse(open(os.path.join(HERE, 'build-gr-2021.py'), encoding='utf-8').read())
EN = {a.targets[0].id: ast.literal_eval(a.value) for a in src.body if isinstance(a, ast.Assign) and getattr(a.targets[0], 'id', '') in ('PERI', 'RU')}
NAMES = json.load(open(os.path.join(HERE, 'gr_names.json'), encoding='utf-8'))
rows = [r for r in list(openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(values_only=True))[6:] if r[0] is not None]
lvl = collections.defaultdict(list)
for r in rows: lvl[r[0]].append((str(r[1]), r[2].strip(), int(r[3])))

# ---- Greek names. Levels 3-5 of the table are in capitals without accents: the accented forms come from the community and settlement names
ART = re.compile(r',\s*(ο|η|το|οι|τα|αι)(?=\s|\)|$)')
clean = lambda s: re.sub(r'\s+', ' ', ART.sub('', s)).strip()
def bare(s): return ''.join(c for c in unicodedata.normalize('NFD', s.upper()) if not unicodedata.combining(c))
ACC = collections.defaultdict(collections.Counter)
for c, n, p in lvl[7] + lvl[8]:
    for w in re.findall(r'[^\W\d_]+', n):
        if w != w.upper() and bare(w) != unicodedata.normalize('NFD', w.upper()): ACC[bare(w)][w[0].upper() + w[1:]] += 1
EXTRA = """Αγαθονησίου Αγκιστρίου Αθηναίων Ακτίου Αλίμου Αλμωπίας Αλοννήσου Αμαρουσίου Αμφίπολης Ανάφης Ανδρίτσαινας Αντιπάρου Αράχοβας Αριστοτέλη Αρτέμιδος Αστερουσίων Αστυπάλαιας
Βισαλτίας Βόρειας Βορείων Βόχας Βοΐου Βριλησσίων Βύρωνος Γαλατσίου Γαύδου Γόρτυνας Δέλτα Διαποντίων Δωρίδος Έδεσσας Ειδυλλίας Ελασσόνας Ελαφονήσου Ελευσίνας Εορδαίας Ερμιονίδας Ερμούπολης Ερυμάνθου
Ευρώτα Ευστρατίου Ζακύνθου Ζίτσας Ηγουμενίτσας Ηλιουπόλεως Ηρωικής Θερμαϊκού Θεσπιέων Θεσσαλονίκης Ιεράς Ιητών Ικαρίας Ιλίου και Καισαριανής Καλαμαριάς Καλυμνίων Καντάνου Καρδίτσας Κάσου Κέας
Κεντρικών Κέρκυρας Κιμώλου Κόνιτσας Κορινθίων Κορσεών Κρωπίας Κυκλάδων Λαρισαίων Λειψών Λέρου Λέσβου Λευκάδας Λήμνου Λοκρών Λυκόβρυσης Μεγαλόπολης Μεγανησίου Μεσογαίας Μεσσαπίων Μετεώρων Μικρών Μινώα
Μυκόνου Νέστορος Νέστου Νήσων Νισύρου Νοτίου Οινουσσών Ορεστιάδας Παγγαίου Παιονίας Παξών Πάτμου Πατρέων Πεδιάδας Πειραιώς Πέλλας Πετρουπόλεως Πηνειού Πλαστήρα Πόλεως Πόλης Πρέβεζας Πρεσπών Προποντίδας
Πωγωνίου Ρήγα Σαμοθράκης Σάμου Σαρωνικού Σερίφου Σιθωνίας Σικίνου Σικυωνίων Σιντικής Σίφνου Σκιάθου Σκουφά Σκύρου Σμύρνης Σπάρτης Σπετσών Τζουμέρκων Τήλου Τοπείρου Τρίπολης Τροιζηνίας Φαιστού Φαλήρου
Φαρκαδόνας Φεραίου Φλώρινας Χαλανδρίου Χαϊδαρίου Ψαρών"""
for w in EXTRA.split(): ACC[bare(w)] = collections.Counter([w])
left = set()
def accent(s):
    def f(m):
        w = m.group(0)
        if bare(w) in ACC: return ACC[bare(w)].most_common(1)[0][0]
        if len(w) > 3: left.add(w)
        return w.capitalize()
    return re.sub(r'[^\W\d_]+', f, s)
mun_g = {c: accent(n.replace('ΔΗΜΟΣ ', '').replace('(ΑΥΤΟΔΙΟΙΚΗΤΟ)', '').strip()) for c, n, p in lvl[5]}
mun_g['1129901'] = 'Άγιον Όρος'
PERI_G = dict(zip(EN['PERI'], ['Ανατολική Μακεδονία και Θράκη', 'Κεντρική Μακεδονία', 'Δυτική Μακεδονία', 'Ήπειρος', 'Θεσσαλία', 'Στερεά Ελλάδα', 'Ιόνια Νησιά', 'Δυτική Ελλάδα', 'Πελοπόννησος', 'Αττική', 'Βόρειο Αιγαίο', 'Νότιο Αιγαίο', 'Κρήτη']))
RU_G = dict(zip(EN['RU'], """Ροδόπη|Δράμα|Έβρος|Θάσος|Καβάλα|Ξάνθη|Θεσσαλονίκη|Ημαθία|Κιλκίς|Πέλλα|Πιερία|Σέρρες|Χαλκιδική|Άγιον Όρος|Κοζάνη|Γρεβενά|Καστοριά|Φλώρινα|Ιωάννινα|Άρτα|Θεσπρωτία|Πρέβεζα|Λάρισα|Καρδίτσα|Μαγνησία|Σποράδες|Τρίκαλα|Φθιώτιδα|Βοιωτία|Εύβοια|Ευρυτανία|Φωκίδα|Κέρκυρα|Ζάκυνθος|Ιθάκη|Κεφαλληνία|Λευκάδα|Αχαΐα|Αιτωλοακαρνανία|Ηλεία|Αρκαδία|Αργολίδα|Κορινθία|Λακωνία|Μεσσηνία|Κεντρικός Τομέας Αθηνών|Βόρειος Τομέας Αθηνών|Δυτικός Τομέας Αθηνών|Νότιος Τομέας Αθηνών|Ανατολική Αττική|Δυτική Αττική|Πειραιάς|Νήσοι|Λέσβος|Ικαρία|Λήμνος|Σάμος|Χίος|Σύρος|Άνδρος|Θήρα|Κάλυμνος|Κάρπαθος-Κάσος|Κέα-Κύθνος|Κως|Μήλος|Μύκονος|Νάξος|Πάρος|Ρόδος|Τήνος|Ηράκλειο|Λασίθι|Ρέθυμνο|Χανιά""".split('|')))
assert len(RU_G) == len(EN['RU']) == 75 and len(PERI_G) == 13

# ---- settlements by community, communities
setl = collections.defaultdict(list)
for c, n, p in lvl[8]: setl[c[:11]].append({'n': elot(clean(n)), 'ng': clean(n), 'p': p, 'e': None, 'r': None})
srt = lambda L: sorted(L, key=lambda x: x['n'])
G = json.load(open(gjs, encoding='utf-8'))['features']
shape = {f['properties']['KAL2022']: f for f in G}
info = {c[3:]: (c, n, p) for c, n, p in lvl[7]}
assert set(info) <= set(shape)
extra = sorted(set(shape) - set(info))                                    # shapes without a row in the census table
muni_of = {k[:6]: c[:7] for k, (c, n, p) in info.items()}
def names(k):
    """-> English, Greek. The nominative of the settlement the community is named after; if none matches, the official (genitive) name"""
    if k in info and info[k][1].startswith('ΨΕΥΔΟ'):                      # a municipality that is not divided into communities
        c = info[k][0][:7]; return NAMES[c], mun_g[c]
    g = (info[k][1] if k in info else shape[k]['properties']['LAU_LABEL3']).replace('Δημοτική Κοινότητα ', '').strip()
    best = max(((difflib.SequenceMatcher(None, bare(g), bare(s['ng'])).ratio(), s['p'], s['ng']) for s in setl.get(info[k][0], [])), default=(0, 0, '')) if k in info else (0, 0, '')
    if best[0] >= .7: g = best[2]
    return elot(g), g
props, geo = [], []
for k in sorted(shape):
    c = muni_of[k[:6]]; en, gr = names(k)
    q = {'n': en, 'ng': gr, 'j': NAMES[c], 'jg': mun_g[c], 'p': info[k][2] if k in info else 0, 'e': None, 'r': None}
    if k in info: q['b'] = srt(setl[info[k][0]])
    else: q['u'] = 'nofig'
    props.append(q); geo.append(shape[k]['geometry']['coordinates'])
allp = np.array([v[:2] for g in geo for p in g for r in p for v in r])
uniq, inv = np.unique(np.round(allp, 7), axis=0, return_inverse=True); inv = inv.reshape(-1)
pos, ids = 0, []
for g in geo:
    F = []
    for p in g:
        P = []
        for i, r in enumerate(p):
            v = inv[pos:pos + len(r)]; pos += len(r)
            if (shoelace(uniq[v]) < 0) == (i == 0): v = v[::-1]
            P.append(v)
        F.append(P)
    ids.append(F)
load = lambda f: json.load(open(os.path.join(OUT, f), encoding='utf-8'))
def W(f, t): json.dump(t, open(os.path.join(OUT, f), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
W('communities.json', topology(ids, props, load('municipalities.json')['bbox'], uniq, tol=3))

# ---- Greek names in the existing files
mun_by = {NAMES[c]: mun_g[c] for c, n, p in lvl[5]}
ru_by = {EN['RU'][c]: RU_G[c] for c in EN['RU']}; pe_by = {EN['PERI'][c]: PERI_G[c] for c in EN['PERI']}
st_by = {(NAMES[c[:7]], s['n'], s['p']): s['ng'] for c, L in setl.items() for s in L}
for f, own, parent, child in (('municipalities.json', mun_by, ru_by, None), ('regional-units.json', ru_by, pe_by, mun_by),
                              ('peripheries.json', pe_by, {}, ru_by), ('country.json', {'Greece': 'Ελλάδα'}, {}, pe_by)):
    T = load(f)
    for x in T['objects']['u']['geometries']:
        p = x['properties']; p['ng'] = own[p['n']]
        if p.get('j'): p['jg'] = parent[p['j']]
        for b in p.get('b', []): b['ng'] = child[b['n']] if child else st_by[(p['n'], b['n'], b['p'])]
    W(f, T)
print(len(props), 'communities;', sum(q['p'] for q in props), 'people; without figures:', [props[i]['n'] for i, q in enumerate(props) if 'u' in props[i]])
print('words left without an accent:', sorted(left))
