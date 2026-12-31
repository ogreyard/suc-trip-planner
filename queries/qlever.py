"""OpenStreetMap-Daten in großer Menge über QLever (Universität Freiburg) abfragen, https://qlever.dev/osm-planet
Für Massenabfragen gedacht und viel schneller als Overpass; der Datenbestand ist meist ein bis zwei Tage alt.
Erlaubt sind 10 Minuten Rechenzeit je Stunde. Ist das verbraucht, nennt der Dienst eine Wartezeit, die hier eingehalten wird."""
import csv, io, re, time, urllib.error, urllib.parse, urllib.request

URL = 'https://qlever.dev/api/osm-planet'
KOPF = '''PREFIX osmkey: <https://www.openstreetmap.org/wiki/Key:>
PREFIX geo: <http://www.opengis.net/ont/geosparql#>
PREFIX geof: <http://www.opengis.net/def/function/geosparql/>
'''


def frage(q, timeout=280):
    """Zeilen als Listen von Texten, ohne Kopfzeile"""
    for k in range(4):
        try:
            r = urllib.request.Request(URL, data=urllib.parse.urlencode({'query': KOPF + q}).encode(),
                                       headers={'User-Agent': 'sc-route-planner/1.0 (personal use)', 'Accept': 'text/csv'})
            with urllib.request.urlopen(r, timeout=timeout) as a: b = a.read().decode('utf-8')
            z = list(csv.reader(io.StringIO(b)))
            if not z: raise ValueError('leere Antwort')
            return z[1:]
        except (OSError, ValueError) as e:
            if isinstance(e, urllib.error.HTTPError) and e.code == 429 and k < 3:
                m = re.search(r'retry in (\d+)', e.read().decode('utf-8', 'replace')); s = min(int(m[1]) + 5 if m else 120, 1800)
                print(f'   QLever: Kontingent verbraucht, weiter in {s} s', flush=True); time.sleep(s); continue
            if k == 3 or isinstance(e, urllib.error.HTTPError) and e.code == 400: raise
            time.sleep(10 * (k + 1))


def ort(wkt):
    m = re.search(r'POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)', wkt, re.I)
    return (float(m[2]), float(m[1])) if m else (None, None)
def kennung(iri): return tuple(iri.strip('<>').rsplit('/', 2)[-2:])  # ('node', '123')
