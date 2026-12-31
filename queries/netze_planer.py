"""Ladenetze 4: Daten für den Planer, eine kleine Datei je Ladenetz
Nur Standorte mit mindestens zwei Ladepunkten ab 150 kW in den Ländern, die der Planer kennt. Tesla bleibt draußen, dafür gibt es charger.json.
Aufruf:  python3 netze_planer.py   danach planer_bauen.py
Ergebnis: ../netze/<Schlüssel>.json (lädt der Planer erst, wenn das Netz eingeschaltet wird), daten/netze.json (Liste für die Auswahl)"""
import glob, gzip, json, math, os, re, time
from collections import defaultdict

from gemeinsam import HIER, lies, pfad, schreib
from ketten import hav
from netze_umgebung import datei, laden
from netze_vereinheitlichen import NETZE

LAENDER = ['DE', 'AT', 'FR', 'IT', 'NL', 'BE', 'LU', 'DK', 'PL', 'CZ']
PUNKTE, KW = 2, 150
MIND = 20  # Netze mit weniger Standorten kommen zu „Übrige Anbieter“
OHNE = {'tesla', 'milence'}  # Milence: nur Lkw
ORTE = [('place', x) for x in ('city', 'town', 'village')]
ZIEL = os.path.join(os.path.dirname(HIER), 'netze')


def ortsnamen(ohne):
    """Nächster Ort zu Stationen ohne Ortsangabe (vor allem OpenStreetMap)"""
    for a in ORTE:
        if not os.path.exists(pfad(datei(*a))): print(laden(a), flush=True)
    z = lambda la, lo: (math.floor(la / .1), math.floor(lo / .15))
    nah = {(a + i, b + j) for a, b in {z(s['la'], s['lo']) for s in ohne} for i in (-1, 0, 1) for j in (-1, 0, 1)}; r = defaultdict(list)
    for a in ORTE:
        with gzip.open(pfad(datei(*a)), 'rt', encoding='utf-8') as f:
            for zeile in f:
                x = zeile.rstrip('\n').split('\t'); la, lo = float(x[2]), float(x[3])
                if x[8] and z(la, lo) in nah: r[z(la, lo)].append((la, lo, x[8]))
    for s in ohne:
        i, j = z(s['la'], s['lo'])
        k = [(hav(s['la'], s['lo'], la, lo), n) for a in (-1, 0, 1) for b in (-1, 0, 1) for la, lo, n in r[i + a, j + b]]
        if k: s['city'] = min(k)[1]


def schoen(t):  # GROSSSCHREIBUNG aus den Registern glätten
    return re.sub(r"[^\W\d_]+", lambda m: m[0].capitalize() if len(m[0]) > 2 else m[0].lower(), t) if t.isupper() and len(t) > 3 else t


def strasse(t):  # im Register steht „0“ für „keine Hausnummer“
    return schoen(re.sub(r'\s+(0+|ohne|o\. ?Nr\.?|k\.? ?A\.?|-)$', '', t.strip(' ,')).strip(' ,'))


def main():
    netz, quelle = defaultdict(list), {}
    for l in LAENDER:
        d = lies(f'ladenetze/{l}/stationen.json'); q = d['quelle']
        quelle[l] = {k: q[k] for k in ('name', 'seite', 'lizenz', 'lizenz_url', 'nennung', 'abgerufen') if q.get(k)}
        for s in d['stationen']:
            if s['hpc'] < PUNKTE or s['netz'] in OHNE: continue
            if 'a' not in s: raise SystemExit(f'{l}: Umgebung fehlt, erst netze_umgebung.py laufen lassen')
            netz[s['netz'] or 'sonst'].append(s)
    for k in [k for k, v in netz.items() if len(v) < MIND and k != 'sonst']: netz['sonst'] += netz.pop(k)
    ortsnamen([s for v in netz.values() for s in v if not s['city']])
    os.makedirs(ZIEL, exist_ok=True); name = {k: n for k, n, _ in NETZE} | {'sonst': 'Übrige Anbieter'}; liste, ids = [], set()
    for k, v in netz.items():
        o = []
        for s in sorted(v, key=lambda s: s['id']):
            i = int(s['id'].split('-')[1], 16) + 10 ** 9  # Zahl wie bei Tesla, dort immer kleiner
            if i in ids: raise SystemExit(f'Kennung doppelt: {s["id"]}')
            ids.add(i)
            h = '' if s['h'] == '24/7' else s['h'] or 'unbekannt'
            o.append([i, s['l'], round(s['la'], 5), round(s['lo'], 5), s['hpc'], round(s['kw']), schoen(s['city']), strasse(s['street']), s['zip'], h[:120], s['o'], int(s['ein']), (s['betr'] or s['n'])[:60], s['a'], s['p']])
        inhalt = {'stand': max(q['abgerufen'] for q in quelle.values())[:10], 'lizenz': 'ODbL 1.0, abgeleitet aus OpenStreetMap und den Quellen unter „quelle“', 'quelle': {l: quelle[l] for l in LAENDER if any(x[1] == l for x in o)},
                  'felder': ['id', 'l', 'la', 'lo', 'st', 'kw', 'city', 'street', 'zip', 'h', 'o', 'ein', 'betr', 'a', 'p'], 'stationen': o}
        z = os.path.join(ZIEL, k + '.json')
        with open(z + '.tmp', 'w', encoding='utf-8') as f: json.dump(inhalt, f, ensure_ascii=False, separators=(',', ':'))
        os.replace(z + '.tmp', z); liste.append([k, name[k], len(o)])
    for f in glob.glob(os.path.join(ZIEL, '*.json')):  # Reste früherer Läufe
        if os.path.basename(f)[:-5] not in netz: os.remove(f)
    liste.sort(key=lambda x: (x[0] == 'sonst', -x[2])); schreib('netze.json', liste)
    print(f'{len(liste)} Netze, {sum(x[2] for x in liste)} Standorte, {sum(os.path.getsize(f) for f in glob.glob(ZIEL + "/*.json")) / 1e6:.1f} MB'); print(liste)


if __name__ == '__main__':
    main()
