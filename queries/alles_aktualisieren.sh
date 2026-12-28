#!/bin/bash
# Fragt alles neu ab und baut den Planer. Zusätze gehen an umgebung.py, z. B.: ./alles_aktualisieren.sh --max-alter 1
set -euo pipefail
cd "$(dirname "$0")"
python3 standorte.py
python3 umgebung.py "$@"
python3 preise.py || echo 'Preise nicht geladen, es bleiben die bisherigen.'
python3 ketten.py
python3 planer_bauen.py
