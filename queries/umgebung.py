"""Abfrage 2: Was liegt im Umkreis von 500 m um jeden Charger? (Restaurants, Cafés, WC, Läden, Hotels, Tankstellen, Spielplätze)
Quelle:  OpenStreetMap über die Overpass-API
Aufruf:  python3 umgebung.py                      lädt fehlende Charger und solche, die älter als 30 Tage sind
         python3 umgebung.py --max-alter 1        lädt alles neu, was älter als 1 Tag ist (dauert am längsten)
         python3 umgebung.py --land DE,AT         nur diese Länder
Ergebnis: daten/umgebung/<Charger-ID>.json
Abbrechen ist jederzeit möglich: Der nächste Start macht dort weiter."""
import argparse, sys, time, urllib.error

from gemeinsam import LAND, alter_tage, hole, lies, schreib

UMKREIS, PAKET = 500, 15  # Meter; Charger pro Anfrage
SERVER = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
          'https://overpass.private.coffee/api/interpreter']
ARTEN = ('amenity~"^(fast_food|restaurant|cafe|toilets|lounge|ice_cream|fuel)$"',
         'shop~"^(supermarket|bakery|pastry|convenience|mall|department_store)$"',
         'tourism~"^(hotel|motel)$"', 'leisure=playground')


def frage(teil):
    """Holt die Orte zu mehreren Chargern. Antwortet kein Server, wird das Paket halbiert."""
    q = '[out:json][timeout:60];(' + ''.join(
        f'nwr(around:{UMKREIS},{s["gps"]["latitude"]},{s["gps"]["longitude"]})[{a}];' for s in teil for a in ARTEN) + ');out center tags;'
    for k in range(len(SERVER) * (1 if len(teil) > 2 else 2)):
        server = SERVER[k % len(SERVER)]
        try:
            r = hole(server, {'data': q}, 80)
            if r.get('remark'):
                raise RuntimeError(r['remark'][:80])  # Overpass meldet Zeitüberschreitungen in einer sonst gültigen Antwort
            return r['elements']
        except (OSError, ValueError, RuntimeError) as e:
            print(f'   {server.split("/")[2]}: {str(e)[:70]}', flush=True)
            time.sleep(30 if isinstance(e, urllib.error.HTTPError) and e.code == 429 else 5 + 3 * k)
    if len(teil) <= 2:
        return None
    m = len(teil) // 2
    a, b = frage(teil[:m]), frage(teil[m:])
    return None if a is None or b is None else a + b


def nahe(s, orte):
    """Orte in der Nähe eines Chargers (grobes Rechteck; die genaue Entfernung rechnet ketten.py)"""
    la, lo, out = s['gps']['latitude'], s['gps']['longitude'], {}
    for o in orte:
        c = o.get('center', o)
        if c.get('lat') is not None and abs(c['lat'] - la) <= .0055 and abs(c['lon'] - lo) <= .0095:
            out[o['type'], o['id']] = o
    return list(out.values())


def main():
    ap = argparse.ArgumentParser(description='Umgebung der Charger aus OpenStreetMap laden')
    ap.add_argument('--max-alter', type=float, default=30, metavar='TAGE', help='ältere Daten neu laden (Standard: 30)')
    ap.add_argument('--land', help='nur diese Länder, z. B. DE,AT')
    a = ap.parse_args()
    nur = {x.strip().upper() for x in a.land.split(',')} if a.land else set(LAND.values())
    if nur - set(LAND.values()):
        ap.error('unbekanntes Land: ' + ', '.join(sorted(nur - set(LAND.values()))))
    sites = [s for s in lies('standorte.json') if s['land'] in nur]
    offen = [s for s in sites if alter_tage(f'umgebung/{s["id"]}.json') > a.max_alter]
    print(f'{len(sites)} Charger, davon {len(offen)} zu laden', flush=True)
    fehlt = 0
    for i in range(0, len(offen), PAKET):
        teil = offen[i:i + PAKET]
        orte = frage(teil)
        if orte is None:
            fehlt += len(teil)
        else:
            for s in teil:
                schreib(f'umgebung/{s["id"]}.json', nahe(s, orte))
        print(f'{min(i + PAKET, len(offen))}/{len(offen)}  {teil[0]["name"]}' + (' – keine Antwort' if orte is None else f' – {len(orte)} Orte'), flush=True)
        time.sleep(1)  # öffentlicher Dienst: nicht drängeln
    if fehlt:
        sys.exit(f'{fehlt} Charger ohne Antwort. Einfach später noch einmal starten, der Rest ist gespeichert.')


if __name__ == '__main__':
    main()
