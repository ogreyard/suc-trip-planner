"""Ladenetze 2: Rohdaten aller Länder in ein gemeinsames Format überführen
Quelle:  keine Abfrage im Netz, nur daten/ladenetze/<Land>/roh.gz und quelle.json
Aufruf:  python3 netze_vereinheitlichen.py [--land DE,AT]
Ergebnis: daten/ladenetze/<Land>/stationen.json, Aufbau siehe LIESMICH.md, Abschnitt „Andere Ladenetze“

Zusammengefasst wird zu einem Standort, was demselben Betreiber gehört und höchstens 150 m auseinander liegt."""
import argparse, csv, gzip, hashlib, io, json, math, os, re, sys, time, zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from gemeinsam import lies, pfad, schreib

NAH = 150  # Meter
# Schlüssel, Anzeigename, Muster für Betreiber, Marke oder Netz (klein geschrieben); das erste passende gilt
NETZE = [
 ('tesla', 'Tesla', r'\btesla\b'), ('ionity', 'IONITY', r'\bionity\b'), ('fastned', 'Fastned', r'\bfastned\b'), ('ewego', 'EWE Go', r'\bewe[ -]?go\b'),
 ('enbw', 'EnBW', r'\benbw\b|smatrics enbw'), ('smatrics', 'SMATRICS', r'smatrics'), ('bp', 'Aral pulse / bp pulse', r'\bbp\b|aral\b'),
 ('shell', 'Shell Recharge', r'\bshell\b|newmotion'), ('allego', 'Allego', r'\ballego\b'), ('total', 'TotalEnergies', r'total ?energies'), ('electra', 'Electra', r'^electra\b'),
 ('powerdot', 'Powerdot', r'power ?dot'), ('zunder', 'Zunder', r'\bzunder\b'), ('atlante', 'Atlante', r'\batlante\b'), ('enelx', 'Enel X Way', r'\benel\b|ewiva'),
 ('becharge', 'Plenitude (Be Charge)', r'be charge|becharge|plenitude'), ('freeto', 'Free To X', r'free ?to ?x'), ('a2a', 'A2A', r'\ba2a\b'), ('eon', 'E.ON Drive', r'\be\.? ?on\b'),
 ('vattenfall', 'Vattenfall InCharge', r'vattenfall'), ('mer', 'Mer', r'^mer\b'), ('circlek', 'Circle K', r'circle ?k'), ('recharge', 'Recharge', r'^recharge\b'),
 ('clever', 'Clever', r'^clever\b'), ('okq8', 'OKQ8', r'okq8'), ('q8', 'Q8 electric', r'\bq8\b|tango electric'), ('ok', 'OK', r'^ok( a\.?m\.?b\.?a\.?)?$'),
 ('greenway', 'GreenWay', r'green ?way'), ('orlen', 'ORLEN Charge', r'\borlen\b'), ('ekoen', 'Ekoen', r'\bekoen\b'), ('cez', 'ČEZ', r'\b[cč]ez\b'), ('pre', 'PRE', r'^pre\b|pražská energetika'),
 ('mol', 'MOL Plugee', r'plugee|\bmol\b'), ('petrol', 'Petrol', r'^petrol\b'), ('hep', 'HEP (ELEN)', r'\bhep\b|\belen\b'), ('ignitis', 'Ignitis ON', r'ignitis'), ('eleport', 'Eleport', r'eleport'),
 ('enefit', 'Enefit Volt', r'enefit'), ('virta', 'Virta', r'\bvirta\b'), ('kpower', 'K-Lataus', r'k-?lataus|\bkesko\b'), ('abc', 'ABC-lataus', r'^abc\b'), ('iberdrola', 'Iberdrola bp pulse', r'iberdrola'),
 ('repsol', 'Repsol', r'repsol'), ('endesa', 'Endesa X Way', r'endesa'), ('wenea', 'Wenea', r'wenea'), ('acciona', 'ACCIONA (Cargacoches)', r'acciona|cargacoches'), ('edp', 'EDP', r'\bedp\b'),
 ('galp', 'Galp', r'\bgalp\b'), ('izivia', 'IZIVIA', r'izivia'), ('engie', 'ENGIE Vianeo', r'engie|vianeo'), ('driveco', 'DRIVECO', r'driveco'), ('carrefour', 'Carrefour Energies', r'carrefour'), ('lidl', 'Lidl', r'\blidl\b'),
 ('kaufland', 'Kaufland', r'kaufland'), ('aldi', 'ALDI', r'\baldi\b'), ('esb', 'ESB ecars', r'\besb\b'), ('ezo', 'EZO', r'^ezo\b|easygo'), ('epower', 'ePower', r'^epower\b'), ('dei', 'DEI Blue', r'dei ?blue'),
 ('milence', 'Milence (nur Lkw)', r'milence'), ('pfalz', 'Pfalzwerke', r'pfalzwerke'), ('citywatt', 'Citywatt', r'citywatt'), ('gridco', 'Grid & Co.', r'grid ?& ?co'), ('jolt', 'JOLT', r'\bjolt\b'),
 ('teag', 'TEAG Mobil', r'\bteag\b'), ('norlys', 'Norlys', r'^norlys\b'), ('eldrive', 'Eldrive', r'eldrive'), ('fines', 'Fines Charging', r'\bfines\b|финес'), ('elektrum', 'Elektrum', r'elektrum'),
 ('plugit', 'Plugit', r'\bplugit\b'), ('kauto', 'K Auto', r'^k[- ]auto\b'), ('etotem', 'e-Totem', r'e-?totem'), ('iecharge', 'IECharge', r'iecharge'), ('bump', 'Bump', r'^bump\b'), ('evzen', 'EVzen', r'\bevzen\b'),
 ('r3', 'R3', r'^r3\b'), ('unox', 'Uno-X', r'^uno-?x\b'), ('applegreen', 'Applegreen', r'applegreen'), ('telekom', 'Comfortcharge (Telekom)', r'comfort ?charge'), ('neste', 'Neste', r'\bneste\b'), ('st1', 'St1', r'^st1\b'),
 ('eneco', 'Eneco', r'\beneco\b'), ('ewii', 'EWII', r'^ewii\b'), ('edeka', 'EDEKA', r'edeka'), ('evn', 'EVN', r'^evn\b'), ('jet', 'JET', r'^jet\b'),
 ('instavolt', 'InstaVolt', r'instavolt'), ('chargy', 'Chargy', r'chargy'), ('chargepoint', 'ChargePoint', r'chargepoint')]
NETZE = [(k, n, re.compile(m)) for k, n, m in NETZE]
# Grobe Rechtecke (Süd, West, Nord, Ost): Koordinaten außerhalb sind Tippfehler oder Überseegebiete
GRENZEN = {'AT': [(46.3, 9.4, 49.1, 17.2)], 'BE': [(49.4, 2.5, 51.6, 6.5)], 'BG': [(41.2, 22.3, 44.3, 28.7)], 'CY': [(34.5, 32.2, 35.8, 34.7)], 'CZ': [(48.5, 12, 51.1, 18.9)], 'DE': [(47.2, 5.8, 55.1, 15.1)],
 'DK': [(54.5, 8, 57.8, 15.3)], 'EE': [(57.5, 21.7, 59.8, 28.3)], 'ES': [(35.1, -9.4, 43.9, 4.4), (27.5, -18.3, 29.5, -13.3)], 'FI': [(59.7, 19, 70.2, 31.7)], 'FR': [(41.3, -5.3, 51.2, 9.7)],
 'GR': [(34.7, 19.3, 41.8, 29.8)], 'HR': [(42.3, 13.4, 46.6, 19.5)], 'HU': [(45.7, 16, 48.6, 23)], 'IE': [(51.3, -10.7, 55.5, -5.9)], 'IT': [(35.4, 6.6, 47.1, 18.6)], 'LT': [(53.8, 20.9, 56.5, 26.9)],
 'LU': [(49.4, 5.7, 50.2, 6.6)], 'LV': [(55.6, 20.9, 58.1, 28.3)], 'MT': [(35.7, 14.1, 36.1, 14.7)], 'NL': [(50.7, 3.3, 53.7, 7.3)], 'PL': [(49, 14.1, 54.9, 24.2)],
 'PT': [(36.9, -9.6, 42.2, -6.1), (32.3, -17.4, 33.2, -16.2), (36.8, -31.4, 39.8, -25)], 'RO': [(43.6, 20.2, 48.3, 29.8)], 'SE': [(55.2, 10.9, 69.1, 24.2)], 'SI': [(45.4, 13.3, 46.9, 16.7)], 'SK': [(47.7, 16.8, 49.7, 22.6)]}


def zahl(x):
    try: return float(str(x).replace(',', '.').strip())
    except ValueError: return None
def kilowatt(w):
    """Watt oder Kilowatt -> kW. Unter 1500 ist es schon kW: Kein öffentlicher Ladepunkt hat unter 1,5 kW."""
    w = zahl(w)
    if not w or w <= 0: return None
    w = w / 1000 if w >= 1500 else w
    return round(w, 1) if 1 <= w <= 1500 else None
def text(x): return re.sub(r'\s+', ' ', str(x or '')).strip()
def netz(*namen):
    for n in namen:
        n = text(n).lower()
        for k, _, m in NETZE:
            if n and m.search(n): return k
    return None
def art(s):
    """Steckerbezeichnung einer beliebigen Quelle -> ccs, chademo, typ2, sonst (None = leer)"""
    s = str(s or '').lower()
    if not s: return None
    if 'combo' in s or 'ccs' in s: return 'ccs'
    if 'chademo' in s: return 'chademo'
    if 't2' in s or 'typ 2' in s or 'type2' in s or 'mennekes' in s: return 'typ2'
    return 'sonst'
def punkt(stecker, kw):  # ein Ladepunkt: dort kann immer nur ein Auto laden
    return {'s': sorted({a for a in map(art, stecker) if a}), 'kw': kw}
def tag_iso(s):
    m = re.match(r'(\d{4}-\d\d-\d\d)', str(s or ''))
    if m: return m[1]
    m = re.match(r'(\d\d)\.(\d\d)\.(\d{4})', str(s or ''))
    return f'{m[3]}-{m[2]}-{m[1]}' if m else ''
def eintrag(id, betr, la, lo, punkte, marke='', n='', city='', street='', zip='', h=None, o='', akt='', ein=False):
    """Zwischenform aller Leser. h: '24/7', Text oder None (unbekannt); ein: Zugang eingeschränkt"""
    return dict(id=str(id), betr=text(betr), marke=text(marke), la=zahl(la), lo=zahl(lo), punkte=punkte, n=text(n), city=text(city), street=text(street), zip=text(zip), h=h, o=tag_iso(o), akt=tag_iso(akt), ein=ein)


def bnetza(b):
    z = b.decode('utf-8-sig').splitlines(keepends=True)
    k = next(i for i, l in enumerate(z) if l.startswith('Ladeeinrichtungs-ID'))
    for x in csv.DictReader(io.StringIO(''.join(z[k:])), delimiter=';'):
        p = []
        for i in range(1, 7):
            st = x.get(f'Steckertypen{i}') or ''
            if st: p.append(punkt(st.split(';'), max((w for w in map(kilowatt, (x.get(f'Nennleistung Stecker{i}') or '').split(';')) if w), default=None)))
        for _ in range(int(zahl(x['Anzahl Ladepunkte']) or 0) - len(p)): p.append(punkt([], kilowatt(x['Nennleistung Ladeeinrichtung [kW]'])))
        zeit = '; '.join(f'{a.strip()} {c.strip()}' for a, c in zip(x['Öffnungszeiten: Wochentage'].split(';'), x['Öffnungszeiten: Tageszeiten'].split(';')) if a.strip())
        yield eintrag(x['Ladeeinrichtungs-ID'], x['Betreiber'], x['Breitengrad'], x['Längengrad'], p, x['Anzeigename (Karte)'], '', x['Ort'], f"{x['Straße']} {x['Hausnummer']}", x['Postleitzahl'],
                      '24/7' if x['Öffnungszeiten'] == '247' else (zeit or 'eingeschränkt') if x['Öffnungszeiten'] == 'Eingeschränkt' else None, x['Inbetriebnahmedatum'],
                      ein='Kunden' in x['Informationen zum Parkraum'])


def irve(b):
    st = {}
    for x in csv.DictReader(io.StringIO(b.decode('utf-8'))):
        ja = lambda k: x[k].strip().lower() in ('true', '1')
        s = [a for a, k in (('typ2', 'prise_type_2'), ('ccs', 'prise_type_combo_ccs'), ('chademo', 'prise_type_chademo'), ('sonst', 'prise_type_ef'), ('sonst', 'prise_type_autre')) if ja(k)]
        if x.get('station_deux_roues', '').strip().lower() == 'true': continue
        k = (x['id_station_itinerance'] or x['id_station_local'] or x['nom_station'], x['consolidated_latitude'], x['consolidated_longitude'])
        if k not in st:
            ad = re.match(r'(.*?),?\s*(\d{5})\s+(.*)', x['adresse_station'])
            h = x['horaires'].strip()
            st[k] = eintrag(k[0], x['nom_operateur'] or x['nom_amenageur'], k[1], k[2], [], x['nom_enseigne'], x['nom_station'], ad[3] if ad else '', ad[1] if ad else x['adresse_station'], ad[2] if ad else '',
                            '24/7' if h in ('24/7', 'Mo-Su 00:00-23:57', 'Mo-Su 00:00-23:59') else h or None, x['date_mise_en_service'], x['date_maj'], 'réservé' in x['condition_acces'])
        st[k]['punkte'].append(punkt([], kilowatt(x['puissance_nominale'])) | {'s': sorted(set(s))})
    return st.values()


def ocpi_punkte(l, name=lambda c, a, b: c.get(a)):
    for e in l.get('evses') or []:
        if e.get('status') in ('REMOVED', 'PLANNED'): continue
        w = []
        for c in e.get('connectors') or []:
            v = kilowatt(name(c, 'max_electric_power', 'maxElectricPower'))
            if not v:
                u, i = zahl(name(c, 'max_voltage', 'maxVoltage') or c.get('voltage')), zahl(name(c, 'max_amperage', 'maxAmperage') or c.get('amperage'))
                f = {'AC_3_PHASE': 3 if (u or 0) < 300 else 3 ** .5}.get(name(c, 'power_type', 'powerType'), 1)
                v = kilowatt(u * i * f) if u and i else None
            w.append(v)
        yield punkt([c.get('standard') for c in e.get('connectors') or []], max((x for x in w if x), default=None))
def ocpi_zeit(z, voll):
    if not z: return None
    if z.get(voll): return '24/7'
    r = z.get('regular_hours') or z.get('regularHours') or []
    t = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
    try: return '; '.join(f"{t[int(x['weekday']) - 1]} {x.get('period_begin') or x.get('periodBegin')}-{x.get('period_end') or x.get('periodEnd')}" for x in r) or None
    except (KeyError, IndexError, TypeError, ValueError): return None
def ocpi_liste(orte, betreiber=None):
    for l in orte:
        if l.get('publish') is False: continue
        o = l.get('operator') or {}
        c = l.get('coordinates') or {}
        yield eintrag(l['id'], o.get('name') or betreiber or l.get('party_id'), c.get('latitude'), c.get('longitude'), list(ocpi_punkte(l)), (l.get('suboperator') or {}).get('name') or betreiber or '', l.get('name'),
                      l.get('city'), l.get('address'), l.get('postal_code'), ocpi_zeit(l.get('opening_times'), 'twentyfourseven'), '', l.get('last_updated'))
def ocpi(b):
    j = json.loads(b); return ocpi_liste(j if isinstance(j, list) else j['data'])
def ocpi_ie(b):
    for c in json.loads(b)['cpo']: yield from ocpi_liste(c['locations'], c['trading_name'])
def ocpi_gr(b):
    z = zipfile.ZipFile(io.BytesIO(b)); return ocpi_liste(json.loads(z.read(z.namelist()[0]))['Locations'])
def ocpi_geojson(b):
    for f in json.loads(b)['features']:
        p = f['properties']; a = p.get('address') or {}; c = (f.get('geometry') or {}).get('coordinates') or [None, None]
        yield eintrag(p['id'], (p.get('operator') or {}).get('details', {}).get('name') or (p.get('operator') or {}).get('id'), c[1], c[0], list(ocpi_punkte(p, lambda c, a, b: c.get(b))), '', p.get('name'),
                      a.get('city'), a.get('street'), a.get('postalCode'), ocpi_zeit(p.get('openingTimes'), 'twentyFourSeven'), '', p.get('modifiedAt'))


def datex_xml(b):
    ln = lambda e: e.tag.rsplit('}', 1)[-1]
    kind = lambda e, n: next((x for x in e if ln(x) == n), None)
    tief = lambda e, n: (x for x in e.iter() if ln(x) == n) if e is not None else iter(())
    wert = lambda e: text(next((x.text for x in tief(e, 'value') if x.text), '')) if e is not None else ''
    for _, s in ET.iterparse(io.BytesIO(b)):
        if ln(s) != 'energyInfrastructureSite': continue
        ort = next(tief(s, 'locationReference'), None)
        la, lo = (next((x.text for x in tief(ort, n)), None) for n in ('latitude', 'longitude'))
        ad = [wert(z) for z in tief(ort, 'addressLine')]
        feld = lambda *w: next((z.split(':', 1)[1].strip() for z in ad if ':' in z and z.lower().startswith(w)), '')
        o = kind(s, 'operator'); o = o if o is not None else next(tief(s, 'operator'), None)
        zeit = kind(s, 'operatingHours'); lab = text(next((x.text for x in tief(zeit, 'label')), ''))
        voll = zeit is not None and ('24' in (zeit.get('{http://www.w3.org/2001/XMLSchema-instance}type') or '') or len(re.findall(r'00:00 ?- ?(23:59|00:00|24:00)', lab)) >= 7)
        p = []
        for r in tief(s, 'refillPoint'):
            cs = [x for x in r.iter() if ln(x) == 'connector']
            p.append(punkt([next((x.text for x in tief(c, 'connectorType')), '') for c in cs], max((w for w in (kilowatt(next((x.text for x in tief(c, 'maxPowerAtSocket')), None)) for c in cs) if w), default=None)))
        yield eintrag(s.get('id'), wert(kind(o, 'name')) if o is not None else '', la, lo, p, '', wert(kind(s, 'name')), feld('municipio', 'munic') or wert(next(tief(ort, 'city'), None)),
                      feld('direcci') or (ad[0] if ad and ':' not in ad[0] else ''), next((x.text for x in tief(ort, 'postcode')), ''), '24/7' if voll else lab or None, '', next((x.text for x in tief(s, 'lastUpdated')), ''))
        s.clear()


KW_WERTE = {11, 22, 43, 44, 50, 55, 60, 62, 75, 80, 90, 100, 110, 120, 125, 150, 160, 175, 180, 200, 225, 240, 250, 300, 320, 350, 360, 400}  # stehen oft irrtümlich im Feld für die Platzzahl


def osm(b):
    for e in json.loads(b)['elements']:
        t, c = e.get('tags', {}), e.get('center', e)
        so = {}
        for k, v in t.items():
            m = re.match(r'socket:([a-z0-9_]+)$', k)
            if m and v != 'no': z = int(zahl(v) or 1); so[m[1]] = 1 if z > 100 or z >= 22 and z in KW_WERTE and z > (zahl(t.get('capacity')) or 0) else max(z, 1)
        autos = any(k.startswith(('type2', 'chademo', 'tesla', 'type1', 'ccs')) for k in so)
        if t.get('access') in ('private', 'no') or t.get('motorcar') == 'no' or (t.get('bicycle') in ('yes', 'designated') and not autos and t.get('motorcar') not in ('yes', 'designated')): continue
        w = lambda s: max((kilowatt(zahl(m[0]) * (1000 if 'k' in m[1].lower() or not m[1] and zahl(m[0]) < 1500 else 1)) or 0 for m in re.findall(r'(\d+(?:[.,]\d+)?)\s*(k?[wW]|k?VA)?', str(s or ''))), default=0) or None
        allg = w(t.get('charging_station:output') or t.get('maxpower') or t.get('output'))
        p = []
        for k, n in so.items():
            typ = 'ccs' if k in ('type2_combo', 'tesla_supercharger_ccs', 'type1_combo') else 'typ2' if k in ('type2', 'type2_cable') else 'chademo' if k == 'chademo' else 'ccs' if k == 'tesla_supercharger' else 'sonst'
            p += [punkt([typ], w(t.get(f'socket:{k}:output')) or (allg if typ == 'ccs' or not any('combo' in x for x in so) else None))] * n
        n = int(zahl(t.get('capacity')) or 0)
        if n > 400 or n in KW_WERTE and sum(so.values()) < n / 2: n = 0  # Leistung statt Platzzahl
        if n and len(p) > n: p = sorted(p, key=lambda x: (-(x['kw'] or 0), 'ccs' not in x['s']))[:n]  # mehr Stecker als Plätze
        elif n > len(p): p += [punkt([], allg)] * (n - len(p)) if not p else [p[0]] * (n - len(p)) if len({json.dumps(x) for x in p}) == 1 else [punkt([], None)] * (n - len(p))
        if not p: p = [punkt([], allg)]
        h = t.get('opening_hours')
        yield eintrag(f"{e['type'][0]}{e['id']}", t.get('operator') or t.get('network') or t.get('brand'), c.get('lat'), c.get('lon'), p, f"{t.get('brand', '')} {t.get('network', '')}", t.get('name'), t.get('addr:city'),
                      f"{t.get('addr:street', '')} {t.get('addr:housenumber', '')}", t.get('addr:postcode'), h, t.get('start_date'), t.get('check_date') or '', t.get('access') in ('customers', 'permit'))


def meter(a, b): return math.hypot((a['la'] - b['la']) * 111200, (a['lo'] - b['lo']) * 111320 * math.cos(math.radians(a['la'])))
def einheitlich(land):
    q = lies(f'ladenetze/{land}/quelle.json')
    with gzip.open(pfad(f'ladenetze/{land}/roh.gz')) as f: b = f.read()
    weg, gut, da = Counter(), [], {}
    for e in globals()[q['format']](b):
        if e['la'] is None or e['lo'] is None or not any(s <= e['la'] <= n and w <= e['lo'] <= o for s, w, n, o in GRENZEN[land]): weg['Ort fehlt oder außerhalb'] += 1; continue
        if not e['punkte']: weg['ohne Ladepunkt'] += 1; continue
        ort = (round(e['la'], 5), round(e['lo'], 5))
        if ort in da.setdefault(e['id'], set()): weg['doppelt'] += 1; continue
        if da[e['id']]: e['id'] += f'@{ort[0]},{ort[1]}'  # gleiche Kennung an einem anderen Ort
        da[e['id'].split('@')[0]].add(ort)
        e['netz'] = netz(e['marke'], e['betr'], e['n'] if not e['betr'] else ''); gut.append(e)
    # Zusammenfassen: gleiches Netz oder gleicher Betreiber, Kette von Nachbarn bis NAH, aber höchstens 2 x NAH vom ersten
    gruppen, zelle = [], defaultdict(list)
    for e in sorted(gut, key=lambda e: e['id']):
        wer = e['netz'] or re.sub(r'\W|gmbh|ag$|kg$', '', e['betr'].lower())
        z = (int(e['la'] / .002), int(e['lo'] / .004))
        ziel = None
        if wer:
            nah = [(meter(x, e), g) for i in (-1, 0, 1) for k in (-1, 0, 1) for x, g in zelle[wer, z[0] + i, z[1] + k]]
            nah = [(d, g) for d, g in nah if d <= NAH and meter(gruppen[g][0], e) <= 2 * NAH]
            if nah: ziel = min(nah)[1]
        if ziel is None: ziel = len(gruppen); gruppen.append([])
        gruppen[ziel].append(e); zelle[wer, *z].append((e, ziel))
    st = []
    for g in gruppen:
        p = [x for e in g for x in e['punkte']]
        erst = lambda k: Counter(e[k] for e in g if e[k]).most_common(1)[0][0] if any(e[k] for e in g) else ''
        kw = [x['kw'] for x in p if x['kw']]
        s = Counter(a for x in p for a in x['s'])
        la, lo = sum(e['la'] for e in g) / len(g), sum(e['lo'] for e in g) / len(g)
        st.append({'id': f'{land}-{hashlib.sha1(min(e["id"] for e in g).encode()).hexdigest()[:10]}', 'l': land, 'netz': g[0]['netz'], 'betr': erst('betr'), 'n': erst('n') or text(f"{erst('city')} {erst('street')}"),
            'city': erst('city'), 'street': erst('street'), 'zip': erst('zip'), 'la': round(la, 6), 'lo': round(lo, 6), 'st': len(p), 'kw': max(kw) if kw else None,
            'dc': sum(bool({'ccs', 'chademo'} & set(x['s'])) or (x['kw'] or 0) > 50 for x in p), 'hpc': sum((x['kw'] or 0) >= 150 for x in p), 'stecker': dict(sorted(s.items())),
            'h': erst('h') or None, 'ein': all(e['ein'] for e in g), 'o': min((e['o'] for e in g if e['o']), default=''), 'akt': max((e['akt'] for e in g), default=''), 'ids': sorted(e['id'] for e in g)})
    st.sort(key=lambda s: s['id'])
    if len({s['id'] for s in st}) != len(st): raise SystemExit(f'{land}: doppelte Kennungen')
    schreib(f'ladenetze/{land}/stationen.json', {'schema': 1, 'land': land, 'quelle': q, 'erzeugt': time.strftime('%Y-%m-%d'), 'anzahl': len(st), 'stationen': st})
    return land, len(gut), len(st), sum(s['st'] for s in st), sum(s['hpc'] >= 1 for s in st), sum(s['hpc'] >= 2 for s in st), sum(s['hpc'] >= 4 for s in st), dict(weg), Counter(s['netz'] for s in st if s['hpc'] >= 2).most_common(6)


def main():
    ap = argparse.ArgumentParser(description='Rohdaten der Ladenetze vereinheitlichen'); ap.add_argument('--land'); a = ap.parse_args()
    da = sorted(l for l in GRENZEN if os.path.exists(pfad(f'ladenetze/{l}/roh.gz')))
    if a.land: da = [l for l in a.land.upper().split(',') if l in da]
    print('Land  Einträge Standorte Ladepunkte | Standorte mit mind. 1, 2, 4 Punkten ab 150 kW')
    with ProcessPoolExecutor(3) as x:
        for r in x.map(einheitlich, da): print(f'{r[0]:4}{r[1]:10}{r[2]:10}{r[3]:11} | {r[4]:6}{r[5]:6}{r[6]:6}', r[7] or '', r[8], flush=True)
    fehlt = sorted(set(GRENZEN) - set(da))
    if fehlt and not a.land: print('ohne Rohdaten:', ', '.join(fehlt))


if __name__ == '__main__':
    main()
