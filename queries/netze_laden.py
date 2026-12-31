"""Ladenetze 1: Rohdaten der Ladestationen je Land holen (alle Betreiber, nicht nur Tesla)
Quelle:  amtliche offene Daten, wo es sie frei gibt, sonst OpenStreetMap; siehe QUELLEN
Aufruf:  python3 netze_laden.py                 lädt fehlende Länder und solche, die älter als 30 Tage sind
         python3 netze_laden.py --max-alter 0   lädt alles neu
         python3 netze_laden.py --land DE,AT    nur diese Länder
Ergebnis: daten/ladenetze/<Land>/roh.gz (unverändert, nur gepackt) und quelle.json (Herkunft und Nutzungsbedingungen)"""
import argparse, gzip, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

import qlever
from gemeinsam import alter_tage, pfad, schreib

UA = {'User-Agent': 'Mozilla/5.0 (compatible; station-data-collector/1.0)', 'Accept-Encoding': 'gzip'}
CCBY = 'https://creativecommons.org/licenses/by/4.0/deed.de'
BNETZA = 'https://www.bundesnetzagentur.de/DE/Fachthemen/ElektrizitaetundGas/E-Mobilitaet/DownloadundKontakt.html'

# Land -> Format (siehe netze_vereinheitlichen.py), Adresse, Name der Quelle, Infoseite, Lizenz, Link zur Lizenz, Namensnennung, Bedingungen
QUELLEN = {
 'DE': dict(format='bnetza', url=BNETZA, name='Ladesäulenregister der Bundesnetzagentur', seite=BNETZA, lizenz='CC BY 4.0', lizenz_url=CCBY,
    nennung='Bundesnetzagentur.de', bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich, wenn die Quelle genannt wird.'),
 'NL': dict(format='ocpi', url='https://opendata.ndw.nu/charging_point_locations_ocpi.json.gz', name='NDW, Dataportaal (DOT-NL)', seite='https://opendata.ndw.nu/',
    lizenz='CC0', lizenz_url='https://creativecommons.org/publicdomain/zero/1.0/deed.de', nennung='NDW (freiwillig)', bedingungen='Frei nutzbar, auch gewerblich.'),
 'FR': dict(format='irve', url='https://proxy.transport.data.gouv.fr/resource/consolidation-transport-irve-statique', name='Base nationale des IRVE, transport.data.gouv.fr',
    seite='https://www.data.gouv.fr/datasets/beta-bases-nationales-des-points-de-recharge-pour-vehicules-electriques-en-france-irve', lizenz='Licence Ouverte 2.0 (Etalab)',
    lizenz_url='https://www.etalab.gouv.fr/licence-ouverte-open-licence/', nennung='transport.data.gouv.fr, Base nationale des IRVE, mit Datum',
    bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich, wenn Quelle und Datenstand genannt werden.'),
 'ES': dict(format='datex_xml', url='https://nap.dgt.es/datex2/v3/miterd/EnergyInfrastructureTablePublication/electrolineras.xml', name='DGT / MITERD, Punto de Acceso Nacional',
    seite='https://nap.dgt.es/en/dataset/puntos-de-recarga-electrica-para-vehiculos', lizenz='CC BY', lizenz_url=CCBY, nennung='DGT / MITERD',
    bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich, wenn die Quelle genannt wird.'),
 'PT': dict(format='datex_xml', url='https://pgm.mobie.pt/integration/nap/evChargingInfra', name='MOBI.E, NAP Portugal', seite='https://nap-portugal.imt-ip.pt/nap/multimodalsupplydetail/148',
    lizenz='nicht angegeben', lizenz_url=None, nennung='MOBI.E / IMT, NAP Portugal',
    bedingungen='Offen abrufbar (Pflichtdaten nach EU-Verordnung 2023/1804, Art. 20), aber ohne genannte Lizenz. Vor einer Veröffentlichung nachfragen.'),
 'LT': dict(format='ocpi', url='https://ev.vialietuva.lt/ocpi/2.3.0/locations', name='Via Lietuva', seite='https://ev.vialietuva.lt/en/data-provision', lizenz='CC BY 4.0 und ODC-BY',
    lizenz_url=CCBY, nennung='AB Via Lietuva', bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich. Quelle und Lizenz nennen, Änderungen kenntlich machen.'),
 'FI': dict(format='ocpi_geojson', url='https://afir.digitraffic.fi/api/charging-network/v1/locations', name='Fintraffic / digitraffic.fi', seite='https://www.digitraffic.fi/en/road-traffic/afir/',
    lizenz='CC BY 4.0', lizenz_url=CCBY, nennung='Fintraffic / digitraffic.fi, Lizenz CC BY 4.0', bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich, wenn die Quelle genannt wird.'),
 'IE': dict(format='ocpi_ie', url='https://dxp.tii.ie/ocpi/static', name='TII / ZEVI, Data Exchange Platform', seite='https://www.zevi.ie/data-exchange-platform-dxp-api-service', lizenz='CC BY 4.0',
    lizenz_url=CCBY, nennung='Transport Infrastructure Ireland (TII)', bedingungen='Nutzung, Änderung und Weitergabe erlaubt, auch gewerblich, wenn die Quelle genannt wird.'),
 'GR': dict(format='ocpi_gr', url='https://electrokinisi.yme.gov.gr/public/static_files/GR.IDRO.static.data.latest.json.zip', name='MYFAH, griechisches Verkehrsministerium',
    seite='https://electrokinisi.yme.gov.gr/public/HelpMyfah/PublicData/', lizenz='CC BY 4.0 (aus einer Drittquelle, auf data.gov.gr nicht nachgeprüft)', lizenz_url='https://data.gov.gr/dataset/dimosios-prosvasima-simeia-fortisis',
    nennung='Griechisches Ministerium für Infrastruktur und Verkehr, MYFAH', bedingungen='Unter CC BY 4.0 wären Nutzung, Änderung und Weitergabe mit Namensnennung erlaubt. Lizenz vor einer Veröffentlichung prüfen.'),
}
OSM = dict(format='osm', url=qlever.URL, name='OpenStreetMap (abgefragt über QLever, Universität Freiburg)', seite='https://www.openstreetmap.org/copyright', lizenz='ODbL 1.0',
    lizenz_url='https://opendatacommons.org/licenses/odbl/1-0/', nennung='© OpenStreetMap-Mitwirkende',
    bedingungen='Nutzung erlaubt, auch gewerblich, mit Namensnennung. Wer eine daraus abgeleitete Datenbank veröffentlicht, muss sie ebenfalls unter ODbL anbieten.')
# Länder ohne frei nutzbare amtliche Quelle: warum OpenStreetMap
NUR_OSM = {
 'AT': 'E-Control hat ein vollständiges Register, verlangt aber ein Konto und verbietet Änderung und Weitergabe als Datei.',
 'BE': 'Der nationale Datensatz (Eco-Movement, CC BY 4.0) braucht einen kostenlosen Schlüssel.',
 'BG': 'Keine offene amtliche Quelle gefunden.', 'CY': 'Der nationale Zugangspunkt traffic4cyprus.org.cy antwortet nicht.',
 'CZ': 'Die Liste des Ministeriums steht unter CC BY-NC-ND: keine gewerbliche Nutzung, keine Bearbeitung.',
 'DK': 'Der nationale Zugangspunkt braucht ein Konto, offen sind nur Daten einzelner Betreiber.', 'EE': 'Im Datenportal gibt es nur einzelne Betreiber.',
 'HR': 'Das Register ist nur als Webseite einsehbar.', 'HU': 'Keine offene Datei gefunden.', 'IT': 'Die Piattaforma Unica Nazionale bietet keinen offenen Download.',
 'LU': 'Es gibt nur Daten einzelner Betreiber oder ohne Lizenz.', 'LV': 'Der nationale Datensatz braucht einen Schlüssel.', 'MT': 'Der Kartendienst enthält keine offene Ladesäulenebene.',
 'PL': 'Das Register EIPA braucht einen kostenlosen Schlüssel.', 'RO': 'Keine offene amtliche Quelle gefunden.',
 'SE': 'Das Register NOBIL braucht einen kostenlosen Schlüssel.', 'SI': 'Der nationale Datensatz braucht ein Konto.', 'SK': 'Keine offene amtliche Quelle gefunden.'}
EU = sorted([*QUELLEN, *NUR_OSM])


def lade(url, timeout=300):
    r = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(r, timeout=timeout) as a:
        b = a.read()
        return gzip.decompress(b) if a.headers.get('Content-Encoding') == 'gzip' else b


def osm(land):
    """Alle Ladestationen innerhalb der Landesgrenze mit allen Merkmalen, gespeichert im Aufbau von Overpass"""
    da = f"""?r osmkey:ISO3166-1 "{land}" . ?r osmkey:admin_level ?ebene . FILTER(STR(?ebene) = "2") ?r a <https://www.openstreetmap.org/relation> . ?r geo:hasGeometry/geo:asWKT ?a .
      ?o osmkey:amenity "charging_station" . ?o geo:hasGeometry/geo:asWKT ?w . FILTER(geof:sfContains(?a, ?w))"""
    e = {}
    for o, c in qlever.frage(f'SELECT DISTINCT ?o (geof:centroid(?w) AS ?c) WHERE {{ {da} }}'):
        (la, lo), (typ, nr) = qlever.ort(c), qlever.kennung(o)
        if la is not None: e[o] = {'type': typ, 'id': int(nr), 'lat': la, 'lon': lo, 'tags': {}}
    if not e: raise ValueError('leere Antwort')
    key = 'https://www.openstreetmap.org/wiki/Key:'
    for o, k, v in qlever.frage(f'SELECT DISTINCT ?o ?k ?v WHERE {{ {da} ?o ?k ?v . FILTER(STRSTARTS(STR(?k), "{key}")) }}'):
        if o in e: k = urllib.parse.unquote(k.strip('<>')[len(key):]); t = e[o]['tags']; t[k] = f'{t[k]};{v}' if k in t else v  # Mehrfachwerte kommen einzeln
    return json.dumps({'elements': list(e.values())}, ensure_ascii=False).encode()


def finnland(url):
    """Seitenweise Abfrage, zu einer Datei zusammengesetzt"""
    alle, weiter = [], None
    while True:
        j = json.loads(lade(url + (f'?cursor={urllib.parse.quote(weiter)}' if weiter else '')))
        alle += j['features']; neu = (j.get('pagination') or {}).get('nextCursor')
        if not neu or neu == weiter or not j['features']: break
        weiter = neu
    return json.dumps({'type': 'FeatureCollection', 'features': alle}, ensure_ascii=False).encode()


def litauen(url):
    """Seitenweise Abfrage; die Seiten sind kürzer als limit, deshalb zählt x-total-count"""
    alle, ab, gesamt = {}, 0, 1
    while ab < gesamt:
        with urllib.request.urlopen(urllib.request.Request(f'{url}?offset={ab}&limit=1000', headers={'User-Agent': UA['User-Agent']}), timeout=120) as a:
            gesamt = int(a.headers.get('x-total-count') or 0)
            for x in json.load(a)['data']: alle[x['id']] = x
        ab += 1000
    return json.dumps({'data': list(alle.values())}, ensure_ascii=False).encode()


def hol(land):
    q = dict(QUELLEN.get(land) or {**OSM, 'warum_osm': NUR_OSM[land]})
    if q['format'] == 'osm': b = osm(land)
    elif land == 'FI': b = finnland(q['url'])
    elif land == 'LT': b = litauen(q['url'])
    elif land == 'DE':  # der Dateiname enthält das Datum
        m = re.search(r'https://data\.bundesnetzagentur\.de/[^"]+?Ladesaeulenregister[^"]*\.csv', lade(BNETZA).decode('utf-8', 'replace'))
        if not m: raise OSError('Link zur CSV-Datei nicht gefunden')
        q['url'] = m[0]; b = lade(m[0])
    else: b = lade(q['url'])
    if b[:2] == b'\x1f\x8b': b = gzip.decompress(b)
    if len(b) < 2000: raise OSError(f'nur {len(b)} Byte erhalten')
    os.makedirs(pfad(f'ladenetze/{land}'), exist_ok=True)
    ziel = pfad(f'ladenetze/{land}/roh.gz')
    with gzip.open(ziel + '.tmp', 'wb', 6) as f: f.write(b)
    os.replace(ziel + '.tmp', ziel)
    schreib(f'ladenetze/{land}/quelle.json', {'land': land, **q, 'abgerufen': time.strftime('%Y-%m-%d')})
    return f'{land}: {len(b) / 1e6:.1f} MB von {q["name"]}, gepackt {os.path.getsize(ziel) / 1e6:.1f} MB'


def main():
    ap = argparse.ArgumentParser(description='Ladestationen aller Netze je Land laden')
    ap.add_argument('--max-alter', type=float, default=30, metavar='TAGE'); ap.add_argument('--land')
    a = ap.parse_args()
    nur = [x.strip().upper() for x in a.land.split(',')] if a.land else EU
    if set(nur) - set(EU): ap.error('unbekanntes Land: ' + ', '.join(sorted(set(nur) - set(EU))))
    offen = [l for l in nur if alter_tage(f'ladenetze/{l}/roh.gz') > a.max_alter]
    fehler = []
    def eins(l):
        try: print(hol(l), flush=True)
        except (OSError, ValueError) as e: fehler.append(l); print(f'{l}: nicht geladen ({str(e)[:90]})', flush=True)
    # Amtliche Quellen gleichzeitig, OpenStreetMap höchstens drei auf einmal: öffentlicher Dienst
    with ThreadPoolExecutor(5) as x, ThreadPoolExecutor(3) as y:
        for l in offen: (x if l in QUELLEN else y).submit(eins, l)
    if fehler: sys.exit(f'Nicht geladen: {", ".join(sorted(fehler))}. Einfach noch einmal starten, der Rest ist gespeichert.')


if __name__ == '__main__':
    main()
