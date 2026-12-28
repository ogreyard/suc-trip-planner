"""Abfrage 1: Supercharger-Standorte (Lage, Adresse, Stalls, Leistung, Öffnungsdatum …)
Quelle:  supercharge.info (Community-Datenbank)
Aufruf:  python3 standorte.py
Ergebnis: daten/standorte.json, nur offene Charger in den Ländern aus gemeinsam.py"""
import time
from collections import Counter

from gemeinsam import LAND, alter_tage, hole, lies, schreib

URL = 'https://supercharge.info/service/supercharge/allSites'


def main():
    try:
        alle = hole(URL)
    except (OSError, ValueError) as e:
        raise SystemExit(f'supercharge.info antwortet nicht ({e}). Es bleibt bei den alten Daten.')
    neu = [{**s, 'land': LAND[s['address']['country']]} for s in alle
           if s['address'].get('country') in LAND and s['status'] in ('OPEN', 'EXPANDING')]
    if len(neu) < 100:
        raise SystemExit(f'Nur {len(neu)} Charger erhalten, das kann nicht stimmen. Es bleibt bei den alten Daten.')
    neu.sort(key=lambda s: s['id'])
    alt = {s['id']: s for s in lies('standorte.json')} if alter_tage('standorte.json') < float('inf') else None
    schreib('standorte.json', neu)
    schreib('stand.json', time.strftime('%d.%m.%Y'))  # Datenstand für die Anzeige
    print(len(neu), 'Charger', dict(Counter(s['land'] for s in neu)))
    if alt is not None:
        ids = {s['id'] for s in neu}
        print('neu dabei:', [s['name'] for s in neu if s['id'] not in alt] or 'keine')
        print('weggefallen:', [s['name'] for i, s in alt.items() if i not in ids] or 'keine')


if __name__ == '__main__':
    main()
