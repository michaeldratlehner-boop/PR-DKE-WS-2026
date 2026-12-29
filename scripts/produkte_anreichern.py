"""Ergänzt unvollständige Produkte (Kapazität, Energieklasse, Höhe) aus EPREL.

    python scripts/produkte_anreichern.py              # nur anzeigen
    python scripts/produkte_anreichern.py --schreiben  # speichern

Vorhandene Werte werden nie überschrieben.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))

from app.db import hole_alle_produkte, ist_vollstaendig
from app.services.eprel_client import EprelFehler
from app.services.produkt_anreichern import anreichere_produkt


def main():
    schreiben = "--schreiben" in sys.argv
    for produkt in hole_alle_produkte():
        if ist_vollstaendig(produkt):
            continue
        name = f"{produkt['id']}: {produkt['hersteller']} {produkt['modell']}"
        try:
            neu = anreichere_produkt(produkt, schreiben=schreiben)
        except EprelFehler as fehler:
            print(f"{name} -> EPREL-Fehler: {fehler}")
            continue
        print(f"{name} -> {sorted(neu) if neu else 'nichts zu ergänzen / nicht eindeutig'}")
    if not schreiben:
        print("Nur Vorschau. Mit --schreiben speichern.")


if __name__ == "__main__":
    main()
