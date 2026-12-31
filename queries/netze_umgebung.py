"""Ladenetze 3: Restaurants, Cafés, WC, Läden, Hotels usw. im Umkreis von 500 m an alle Stationen schreiben, wie bei Tesla
Quelle:  OpenStreetMap über QLever, je Kategorie eine Abfrage für ganz Europa
Aufruf:  python3 netze_umgebung.py                     lädt fehlende und über 30 Tage alte Kategorien, dann Zuordnung für alle Länder
         python3 netze_umgebung.py --max-alter 0       lädt alles neu
         python3 netze_umgebung.py --land DE,AT        ordnet nur diesen Ländern zu
Ergebnis: Felder a und p in daten/ladenetze/<Land>/stationen.json; die Orte liegen in daten/ladenetze/orte/"""
import argparse, gzip, math, multiprocessing, os, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import qlever
from gemeinsam import alter_tage, lies, pfad, schreib
from ketten import GRP, classify, hav
from netze_vereinheitlichen import GRENZEN
from umgebung import UMKREIS

# dieselben Arten wie in umgebung.py
ARTEN = [('amenity', x) for x in ('fast_food', 'restaurant', 'cafe', 'toilets', 'lounge', 'ice_cream', 'fuel')] + \
        [('shop', x) for x in ('supermarket', 'bakery', 'pastry', 'convenience', 'mall', 'department_store')] + [('tourism', 'hotel'), ('tourism', 'motel'), ('leisure', 'playground')]
MERKMALE = ['amenity', 'shop', 'tourism', 'leisure', 'name', 'brand', 'cuisine']
RAND = (.0046, .0145)  # gut 500 m, in der Länge auch für Nordfinnland
ZELLE = (.005, .015)
RASTER = {}  # Zelle -> Orte


def datei(k, w): return f'ladenetze/orte/{k}_{w}.tsv.gz'
def zelle(la, lo): return math.floor(la / ZELLE[0]), math.floor(lo / ZELLE[1])


def laden(art):
    k, w = art
    if (k, w) == ('amenity', 'lounge'): mind = 1
    else: mind = 1000
    andere = [m for m in MERKMALE if m != k]
    q = f'SELECT ?o (geof:centroid(?g) AS ?c) {" ".join("?" + m for m in andere)} WHERE {{ ?o osmkey:{k} "{w}" . ?o geo:hasGeometry/geo:asWKT ?g . ' \
        'BIND(geof:centroid(?g) AS ?m) FILTER(geof:latitude(?m) > 27 && geof:latitude(?m) < 71 && geof:longitude(?m) > -32 && geof:longitude(?m) < 35) ' + \
        ' '.join(f'OPTIONAL {{ ?o osmkey:{m} ?{m} }}' for m in andere) + ' }'
    orte = {}
    for z in qlever.frage(q):
        la, lo = qlever.ort(z[1])
        if la is None: continue
        t = dict(zip(andere, z[2:])); t[k] = w
        orte.setdefault(z[0], [*qlever.kennung(z[0]), f'{la:.6f}', f'{lo:.6f}', *(' '.join(t[m].split()) for m in MERKMALE)])
    if len(orte) < mind: raise ValueError(f'nur {len(orte)} Orte')
    os.makedirs(pfad('ladenetze/orte'), exist_ok=True); ziel = pfad(datei(k, w))
    with gzip.open(ziel + '.tmp', 'wt', 6, encoding='utf-8') as f: f.writelines('\t'.join(x) + '\n' for x in orte.values())
    os.replace(ziel + '.tmp', ziel)
    return f'{k}={w}: {len(orte)} Orte in Europa'


def raster(stationen):
    """Nur Orte behalten, die neben einer Station liegen können"""
    nah = {(z[0] + i, z[1] + j) for z in {zelle(*s) for s in stationen} for i in (-1, 0, 1) for j in (-1, 0, 1)}
    r, da = defaultdict(list), set()
    for art in ARTEN:
        with gzip.open(pfad(datei(*art)), 'rt', encoding='utf-8') as f:
            for z in f:
                x = z.rstrip('\n').split('\t'); la, lo = float(x[2]), float(x[3]); k = zelle(la, lo)
                if k in nah and (x[0], x[1]) not in da: da.add((x[0], x[1])); r[k].append((la, lo, {a: b for a, b in zip(MERKMALE, x[4:]) if b}))
    return r


def zuordnen(land):
    """Gleiche Regeln wie in ketten.py; eigene Einträge bekommen dieselben Ketten wie in charger.json, damit die Schlüssel zum Planer passen"""
    d = lies(f'ladenetze/{land}/stationen.json'); keep = {k[0] for k in lies('charger.json')['ketten']}
    for s in d['stationen']:
        i, j = zelle(s['la'], s['lo']); near = []
        for la, lo, t in (o for a in (-1, 0, 1) for b in (-1, 0, 1) for o in RASTER.get((i + a, j + b), ())):
            if abs(la - s['la']) > RAND[0] or abs(lo - s['lo']) > RAND[1]: continue
            m = round(hav(s['la'], s['lo'], la, lo))
            if m > UMKREIS: continue
            ch, cat = classify(t, land)
            if ch or cat: near.append((m, ch, cat, t.get('name') or t.get('brand') or ''))
        near.sort(key=lambda x: (x[0], x[3]))
        a, pl, seen = {}, [], set()
        for m, ch, cat, nm in near:  # wie in ketten.py
            ch = ch if ch in keep else None
            ks = [ch] if ch else []
            if cat and not (ch and cat == 'ff'): ks.append(cat)
            if ch in ('valk', 'camp'): ks.append('rest')
            for q in ks: a.setdefault(q, m)
            if (ks[0], nm) not in seen: seen.add((ks[0], nm)); pl.append([ks[0], nm, m])
        s['a'] = a; s['p'] = sorted([x for x in pl if GRP[x[0]] != 'sonst'][:14] + [x for x in pl if GRP[x[0]] == 'sonst'][:8], key=lambda x: x[2])
    d['umgebung'] = {'quelle': '© OpenStreetMap-Mitwirkende', 'lizenz': 'ODbL 1.0', 'umkreis_m': UMKREIS, 'stand': time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(pfad(datei('amenity', 'restaurant')))))}
    schreib(f'ladenetze/{land}/stationen.json', d)
    n = len(d['stationen'])
    return f'{land}: {n} Standorte, {sum(any(GRP[k] != "sonst" for k in s["a"]) for s in d["stationen"]) / n:.0%} mit Essen oder Café, {sum("wc" in s["a"] for s in d["stationen"]) / n:.0%} mit WC'


def main():
    global RASTER
    ap = argparse.ArgumentParser(description='Umgebung aller Ladestationen ergänzen')
    ap.add_argument('--max-alter', type=float, default=30, metavar='TAGE'); ap.add_argument('--land'); a = ap.parse_args()
    with ThreadPoolExecutor(2) as x:
        for r in x.map(laden, [k for k in ARTEN if alter_tage(datei(*k)) > a.max_alter]): print(r, flush=True)
    da = sorted(l for l in GRENZEN if os.path.exists(pfad(f'ladenetze/{l}/stationen.json')))
    if a.land: da = [l for l in a.land.upper().split(',') if l in da]
    RASTER = raster([(s['la'], s['lo']) for l in da for s in lies(f'ladenetze/{l}/stationen.json')['stationen']])
    print(sum(map(len, RASTER.values())), 'Orte in der Nähe von Stationen', flush=True)
    with multiprocessing.get_context('fork').Pool(3) as x:  # fork: Die Teilprozesse sehen RASTER ohne Kopie
        for r in x.imap(zuordnen, da, chunksize=1): print(r, flush=True)


if __name__ == '__main__':
    main()
