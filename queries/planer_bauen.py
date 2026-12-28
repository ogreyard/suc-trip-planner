"""Letzter Schritt: baut ../index.html aus template.html (Oberfläche) und daten/charger.json (Daten)
Aufruf:  python3 planer_bauen.py"""
import json, os

from gemeinsam import HIER, lies

ZIEL = os.path.join(os.path.dirname(HIER), 'index.html')


def main():
    d = lies('charger.json')
    stand = lies('stand.json')
    js = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    with open(os.path.join(HIER, 'template.html'), encoding='utf-8') as f:
        h = f.read()
    for platz, wert in (('/*__DATA__*/[]', js(d['charger'])), ('/*__AM__*/[]', js(d['ketten'])), ('__STAMP__', stand)):
        if h.count(platz) != 1:
            raise SystemExit(f'template.html: Platzhalter {platz} fehlt oder kommt mehrfach vor.')
        h = h.replace(platz, wert)
    with open(ZIEL + '.tmp', 'w', encoding='utf-8') as f:
        f.write(h)
    os.replace(ZIEL + '.tmp', ZIEL)
    if '[Vorname Nachname]' in h or '[E-Mail-Adresse]' in h:
        print('ACHTUNG: Im Impressum fehlen noch Name, Anschrift und E-Mail (template.html, Suche nach „[Vorname“). So nicht veröffentlichen.')
    print(f'{len(d["charger"])} Charger, Datenstand {stand}: {ZIEL}')


if __name__ == '__main__':
    main()
