# Daten selbst neu abfragen

Du brauchst nur Python 3.9 oder neuer, keine Zusatzpakete und keine Zugangsdaten. Alle Befehle im Terminal in diesem Ordner starten.

## Alles auf einmal

```bash
./alles_aktualisieren.sh
```

Das fragt alle Quellen ab und baut `../index.html` neu. Die Umgebung eines Chargers wird nur geladen, wenn sie fehlt oder älter als 30 Tage ist. Alles frisch laden:

```bash
./alles_aktualisieren.sh --max-alter 1
```

Alles frisch dauert etwa 20 Minuten. Bricht der Lauf ab, starte ihn einfach noch einmal. Er macht dort weiter, wo er war.

## Einzeln, in dieser Reihenfolge

| Skript | Was es holt | Quelle | Ergebnis in `daten/` |
|---|---|---|---|
| `standorte.py` | Lage, Adresse, Stalls, Leistung, Öffnungsdatum | supercharge.info | `standorte.json` |
| `umgebung.py` | Restaurants, Cafés, WC, Läden, Hotels usw. im Umkreis von 500 m | OpenStreetMap (Overpass) | `umgebung/<Charger-ID>.json` |
| `preise.py` | Ad-hoc-Preise nach Uhrzeit, nur DE und NL | Mobilithek, NDW | `preise.json` |
| `ketten.py` | nichts aus dem Netz: erkennt Ketten und führt alles zusammen | die drei Dateien oben | `charger.json` |
| `planer_bauen.py` | nichts aus dem Netz: baut die HTML-Datei | `charger.json`, `template.html` | – |

Nach jeder einzelnen Abfrage `ketten.py` und `planer_bauen.py` starten, sonst ändert sich im Planer nichts. Beispiel, nur die Preise auffrischen:

```bash
python3 preise.py && python3 ketten.py && python3 planer_bauen.py
```

Nur bestimmte Länder neu laden:

```bash
python3 umgebung.py --land DE,AT --max-alter 1
```

## Anpassen

- **Neue Kette:** in `ketten.py` in der Liste `CH` eine Zeile ergänzen, dann `ketten.py` und `planer_bauen.py` starten. Neu laden ist nicht nötig. Ketten mit nur einem Standort (rein französische mit weniger als fünf) bekommen keinen eigenen Eintrag. Sie zählen dann nur als Restaurant, Café usw.
- **Neues Land:** in `gemeinsam.py` bei `LAND` und in `template.html` bei `const LAND` ergänzen, dann alles aktualisieren.
- **Aussehen und Bedienung:** `template.html`. Die fertige HTML-Datei nicht von Hand ändern, sie wird jedes Mal überschrieben.

## Routendienst: OSRM oder TomTom

Ohne Schlüssel nutzt der Planer den öffentlichen OSRM-Server. Der ist für gewerbliche Angebote dieser Art nicht erlaubt und für alle Besucher zusammen auf 10 Anfragen pro Minute begrenzt. Für TomTom:

1. Im [TomTom-Portal](https://developer.tomtom.com/) ein Konto und einen Schlüssel anlegen.
2. Beim Schlüssel die erlaubten Domains eintragen (`stromstop.de, www.stromstop.de`) und nur die Routing API freigeben.
3. Den Schlüssel in `config.js` zwischen die Anführungszeichen setzen. Neu bauen ist nicht nötig. Quellen und Datenschutztext stellen sich selbst um. In den Einstellungen erscheint dann auch die Höchstgeschwindigkeit, die OSRM nicht kennt.

Zum Testen am eigenen Rechner einen zweiten Schlüssel in `config.lokal.js` eintragen (siehe `config.js`). Diese Datei kommt nicht ins Repo.

## Gut zu wissen

- Die Preise gelten für Laden ohne Mitgliedschaft. Preise für Tesla-Fahrer veröffentlicht Tesla nicht als offene Daten.
- Overpass ist ein kostenloser öffentlicher Dienst und bremst bei vielen Anfragen. Meldungen wie `429` oder `504` sind normal, das Skript wartet und versucht es erneut.
- Routen, Ortssuche und Kartenbilder sind nicht dabei. Die holt der Planer beim Benutzen live (OSRM oder TomTom, Photon, OpenFreeMap).
- Wenn du die Daten weitergibst: Orte stammen von © OpenStreetMap-Mitwirkenden (ODbL), Standorte von supercharge.info.
