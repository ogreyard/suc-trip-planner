"""Abfrage: Ad-hoc-Preise pro kWh, auch nach Uhrzeit (nur Deutschland und Niederlande, nur dort meldet Tesla sie offen)
Quelle:  DE Mobilithek (CC0), NL NDW Open Data. Das sind Preise ohne Mitgliedschaft, keine Preise für Tesla-Fahrer.
Aufruf:  python3 preise.py          braucht daten/standorte.json
Ergebnis: daten/preise.json"""
import math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from gemeinsam import hole, lies, schreib

URL = {'de': 'https://mobilithek.info/mdp-api/mdp-conn-server/v1/publication/953828817873125376/file/noauth',
       'nl': 'https://opendata.ndw.nu/charging_point_locations_ocpi.json.gz',
       'nlt': 'https://opendata.ndw.nu/charging_point_tariffs_ocpi.json.gz'}
def mins(t): return int(t[:2]) * 60 + int(t[3:5])
def tag(teile, fest):
    """[(von, bis, Preis)] -> lückenloser Tag als [[ab Minute, Preis], …]; None, wenn etwas nicht aufgeht"""
    if not teile: return [[0, fest]] if fest else None
    t = [None] * 1440
    for a, b, p in teile:
        b = b if b > a else b + 1440
        for m in range(a, b):
            if t[m % 1440] not in (None, p): return None  # widersprüchlich
            t[m % 1440] = p
    if None in t:
        if not fest: return None
        t = [fest if x is None else x for x in t]
    return [[m, t[m]] for m in range(1440) if m == 0 or t[m] != t[m - 1]]

try:
    with ThreadPoolExecutor(3) as ex: roh = dict(zip(URL, ex.map(hole, URL.values())))
except (OSError, ValueError) as e:
    raise SystemExit(f'Preisquelle antwortet nicht ({e}). Es bleibt bei den alten Preisen.')
Q = []  # (Land, Name, lat, lon, Tagespreise, Stand)
for t in roh['de']['payload']['aegiEnergyInfrastructureTablePublication']['energyInfrastructureTable'][0]['energyInfrastructureSite']:
    c = t['locationReference']['locPointLocation']['coordinatesForDisplay']; nm = t['name']['values'][0]['value']
    for st in t['energyInfrastructureStation']:
        for r in (r for e in st.get('electricEnergy', []) for r in e.get('energyRate', [])):
            if r['ratePolicy']['value'] != 'adHoc' or r['applicableCurrency'] != ['EUR']: continue
            fest, teile, ok = None, [], True
            for p in r['energyPrice']:
                if p['priceType']['value'] != 'pricePerKWh': continue
                if 'overallPeriod' not in p: fest = p['value']; continue
                for vp in p['overallPeriod'].get('validPeriod', []):
                    ok &= set(vp) == {'recurringTimePeriodOfDay'}  # z. B. nur bestimmte Wochentage: nicht unterstützt
                    teile += [(mins(x['startTimeOfPeriod']), mins(x['endTimeOfPeriod']), p['value']) for x in vp.get('recurringTimePeriodOfDay', [])]
            Q.append(('DE', nm, c['latitude'], c['longitude'], tag(teile, fest) if ok else None, r['lastUpdated'][:10]))
T = {x['id']: x for x in roh['nlt'] if x.get('party_id') == 'TSL'}
for l in (x for x in roh['nl'] if x.get('party_id') == 'TSL'):
    for i in {i for e in l['evses'] for c in e['connectors'] for i in c['tariff_ids'] or []}:
        a = T.get(i)
        if not a or a['currency'] != 'EUR': continue
        fest, teile, ok = None, [], True
        for el in a['elements']:
            for p in el['price_components']:
                if p['type'] != 'ENERGY': continue
                r = {k: v for k, v in (el['restrictions'] or {}).items() if v is not None}
                if not r: fest = p['price']; continue
                ok &= len(r.pop('day_of_week', range(7))) == 7 and set(r) == {'start_time', 'end_time'}
                if ok: teile.append((mins(r['start_time']), mins(r['end_time']), p['price']))
        Q.append(('NL', l['name'], float(l['coordinates']['latitude']), float(l['coordinates']['longitude']), tag(teile, fest) if ok else None, a['last_updated'][:10]))

sites = [s for s in lies('standorte.json') if s['land'] in ('DE', 'NL')]
def dist(s, q):
    la, lo = s['gps']['latitude'], s['gps']['longitude']
    return math.hypot((la - q[2]) * 111200, (lo - q[3]) * 111320 * math.cos(math.radians(la)))
out, frei = {}, set(range(len(Q)))
paare = sorted((dist(s, q), j, s['id'], s['name']) for s in sites for j, q in enumerate(Q) if q[4] and dist(s, q) < 1500)
for d, j, i, n in paare:
    if i in out or j not in frei: continue
    if d > 400 and Q[j][1].split(',')[0].split(' ')[0].lower() not in n.lower(): continue  # weiter weg nur bei gleichem Ort
    out[i] = {'p': Q[j][4], 's': Q[j][5]}; frei.discard(j)
if len(out) < 50: raise SystemExit(f'Nur {len(out)} Preise erkannt, vermutlich hat sich das Datenformat geändert. Es bleibt bei den alten Preisen.')
schreib('preise.json', out)
print(len(out), 'Preise für', len(sites), 'Charger', Counter(s['address']['country'] for s in sites if s['id'] in out), '| unlesbar:', [q[1] for q in Q if not q[4]][:9])
print('ohne Preis:', [s['name'] for s in sites if s['id'] not in out]); print('nicht zugeordnet:', [(Q[j][0], Q[j][1]) for j in frei])
a = [x[1] for v in out.values() for x in v['p']]; print('von', min(a), 'bis', max(a), '| Zeitstufen', Counter(len(v['p']) for v in out.values()), '| Stand', Counter(v['s'][:7] for v in out.values()))
print('weiteste Zuordnungen:', sorted(((round(d), n, Q[j][1]) for d, j, i, n in paare if j not in frei and out.get(i, {}).get('p') is Q[j][4]), reverse=True)[:6])
