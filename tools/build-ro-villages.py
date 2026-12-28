#!/usr/bin/env python3
"""Romania 2021: village (sat) populations -> the breakdown "b" of every commune, town and municipality.

Input:  Tabel-1_22.xlsx (INS, resident population by county, commune and village, 1 December 2021).
Usage:  python3 tools/build-ro-villages.py [xlsx]      (no shapes change, so build-lite.py is not needed)
Updates communes.json and communes.lite.json, and applies the commune spelling fixes to counties.json too.
"*" (confidential) values are stored as -1. VILLAGES (by SIRUTA code) and COMMUNES are spelling fixes of the table.
"""
import sys, os, re, json
import openpyxl
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'ro', '2021')
xlsx = sys.argv[1] if len(sys.argv) > 1 else 'raw/Tabel-1_22.xlsx'
VILLAGES = {143986: 'NOU ROMÂN', 180073: 'SÂLȚA', 19098: 'ȘTEFĂNEȘTI', 108534: 'POȘTA', 177067: 'ROMÂNEȘTI', 3976: 'CRĂCIUNELU DE SUS', 4945: 'BUCERDEA VINOASĂ', 4990: 'ÎNTREGALDE', 6459: 'VALE ÎN JOS', 6538: 'SĂGAGEA', 6609: 'RIMETEA', 7730: 'ȚOCI', 9477: 'NĂDAB', 13828: 'ALBEȘTII PĂMÂNTENI', 14156: 'SLĂTIOARELE', 15787: 'OEȘTII PĂMÂNTENI', 17646: 'COSTEȘTI-VÂLSAN', 17655: 'MUȘĂTEȘTI', 18019: 'VALEA ÎNDĂRĂT', 23332: 'PRĂJOAIA', 24392: 'HĂINEALA', 30693: 'SĂLIȘTE DE POMEZEU', 30764: 'ȘOIMUȘ', 33373: 'ILVA MICĂ', 33916: 'DUPĂ DEAL', 34609: 'ȘESURI SPERMEZEU-VALE', 35214: 'LUNCA SĂTEASCĂ', 35982: 'LIȘMĂNIȚA', 38688: 'RĂUSENI', 42986: 'CHIOIBĂȘEȘTI', 43288: 'GRĂDIȘTEA', 43705: 'RACOVIȚA', 45236: 'VIFORÂTA', 48575: 'BĂDILA', 59247: 'RÂȘCA', 62976: 'ȚEPEȘ VODĂ', 73451: 'VELEȘTI', 79941: 'CRUȘEȚ', 82546: 'VÂNĂTA', 89598: 'BĂCÂIA', 91508: 'ȘTEIA', 94296: 'MIRCEA CEL BĂTRÂN', 95783: 'ȘOROGARI', 102669: 'CHIROIU-PĂMÂNTENI', 104476: 'MICȘUNEȘTI-MOARĂ', 107476: 'ROMÂNEȘTI', 109103: 'ȘIȘEȘTI', 111088: 'ȚÂNȚARU', 115423: 'FÂNAȚELE MĂDĂRAȘULUI', 119251: 'SĂRMAȘU', 121144: 'VĂRATEC', 121395: 'BÂRA', 132397: 'GRĂDIȘTEA', 140949: 'TĂMAȘA', 152190: 'CĂLUGĂRU', 153785: 'VITĂNEȘTI', 156963: 'GLADNA ROMÂNĂ', 159053: 'CADĂR', 166271: 'FOCȘEASCA', 166379: 'MANȚU', 168256: 'COLȚEȘTI', 171502: 'IZBĂȘEȘTI', 172046: 'PĂUȘEȘTI-OTĂSĂU', 172778: 'PLEȘEȘTI', 173953: 'BĂLȚĂȚENI', 176819: 'DIOCHEȚI-REDIU', 178144: 'GREȘU'}
COMMUNES = {('ALBA', 'RÂMETEA'): 'RIMETEA', ('BISTRIȚA-NĂSĂUD', 'ILVA MICA'): 'ILVA MICĂ', ('BRĂILA', 'GRADIȘTEA'): 'GRĂDIȘTEA', ('BRĂILA', 'RACOVIȚĂ'): 'RACOVIȚA', ('PRAHOVA', 'BOLDEȘTI-GRADIȘTEA'): 'BOLDEȘTI-GRĂDIȘTEA', ('BOTOȘANI', 'RĂUȘENI'): 'RĂUSENI', ('MARAMUREȘ', 'ȘISEȘTI'): 'ȘIȘEȘTI', ('GORJ', 'CRUȘET'): 'CRUȘEȚ', ('HARGHITA', 'MUNICIPIUL TOPLITA'): 'MUNICIPIUL TOPLIȚA', ('CĂLĂRAȘI', 'CUZA VODA'): 'CUZA VODĂ', ('MUREȘ', 'ORAȘ SARMAȘU'): 'ORAȘ SĂRMAȘU', ('CĂLĂRAȘI', 'ORAȘ LEHLIU- GARĂ'): 'ORAȘ LEHLIU-GARĂ', ('OLT', 'SÂRBII - MĂGURA'): 'SÂRBII-MĂGURA', ('NEAMȚ', 'BIRA'): 'BÂRA'}
cl = lambda s: re.sub(r'\s+', ' ', s.replace('\xa0', ' ')).strip()
num = lambda v: v if isinstance(v, int) else -1
table = {}
for r in openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(values_only=True):
    if not (r[0] and str(r[1]).isdigit() and isinstance(r[2], str)): continue            # header, county and footnote rows
    if r[2] == r[2].lstrip():                                             # commune / town / municipality
        cur = table[(cl(r[0]), cl(r[2]))] = {'p': r[3], 'b': []}
    else:
        n = VILLAGES.get(int(r[1]), cl(r[2])).replace('BUCUREȘTI SECTORUL', 'SECTORUL')
        cur['b'].append({'n': n, 'p': num(r[3]), 'e': None, 'r': None})

def rewrite(name, fn):
    f = os.path.join(OUT, name); t = json.load(open(f, encoding='utf-8'))
    for g in t['objects']['u']['geometries']: fn(g['properties'])
    json.dump(t, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

fixed = {(c, new): old for (c, old), new in COMMUNES.items()}
def commune(q):
    old = fixed.get((q['j'], q['n']), q['n'])                              # works on a second run too
    row = table[(q['j'], old)]
    assert row['p'] == q['p'], (q['n'], row['p'], q['p'])
    q['n'] = COMMUNES.get((q['j'], old), old); q['b'] = row['b']
def county(q):
    for u in q.get('b', []): u['n'] = COMMUNES.get((q['n'], u['n']), u['n'])
for f in ('communes.json', 'communes.lite.json'): rewrite(f, commune)
for f in ('counties.json', 'counties.lite.json'): rewrite(f, county)
print(len(table), 'communes, towns and municipalities;', sum(len(x['b']) for x in table.values()), 'villages')
