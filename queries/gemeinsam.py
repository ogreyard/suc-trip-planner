"""Von allen Abfragen genutzt: Länder, Ordner, Laden und Speichern."""
import gzip, json, os, time, urllib.error, urllib.parse, urllib.request

HIER = os.path.dirname(os.path.abspath(__file__))
DATEN = os.path.join(HIER, 'daten')

# Länder im Planer: Name bei supercharge.info -> Kürzel. Ein weiteres Land hier ergänzen,
# außerdem in template.html bei „const LAND“ (Name in der Anzeige).
LAND = {'Germany': 'DE', 'Austria': 'AT', 'Switzerland': 'CH', 'Liechtenstein': 'LI', 'Belgium': 'BE', 'Netherlands': 'NL',
        'Luxembourg': 'LU', 'France': 'FR', 'Italy': 'IT', 'Poland': 'PL', 'Czech Republic': 'CZ', 'Czechia': 'CZ', 'Denmark': 'DK'}


def pfad(name):
    return os.path.join(DATEN, name)


def hole(url, daten=None, timeout=120):
    """Lädt JSON (auch gzip). daten = Formularfelder für eine POST-Anfrage."""
    req = urllib.request.Request(url, data=urllib.parse.urlencode(daten).encode() if daten else None,
                                 headers={'User-Agent': 'sc-route-planner/1.0 (personal use)'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
    return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)


def lies(name):
    try:
        with open(pfad(name), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        raise SystemExit(f'daten/{name} fehlt. Zuerst die Abfrage davor starten (Reihenfolge siehe LIESMICH.md).')


def schreib(name, inhalt):
    """Erst vollständig schreiben, dann ersetzen: Bei einem Abbruch bleibt die alte Datei heil."""
    os.makedirs(os.path.dirname(pfad(name)), exist_ok=True)
    with open(pfad(name) + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(inhalt, f, ensure_ascii=False, separators=(',', ':'))
    os.replace(pfad(name) + '.tmp', pfad(name))


def alter_tage(name):
    """Alter einer Datei in Tagen; unendlich, wenn es sie nicht gibt."""
    try:
        return (time.time() - os.path.getmtime(pfad(name))) / 86400
    except FileNotFoundError:
        return float('inf')
