"""Ergänzt unvollständige Produkte mit Werten aus EPREL.

    python scripts/produkte_anreichern.py              # nur anzeigen
    python scripts/produkte_anreichern.py --schreiben  # speichern
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schreiben", action="store_true")
    parser.add_argument("--produkt-id", type=int)
    args = parser.parse_args()

    from app.db import hole_alle_produkte, ist_vollstaendig
    from app.services.produkt_anreichern import anreichere_produkt

    for produkt in hole_alle_produkte():
        if args.produkt_id and produkt["id"] != args.produkt_id:
            continue
        if ist_vollstaendig(produkt):
            continue
        name = f"{produkt['id']}: {produkt['hersteller']} {produkt['modell']}"
        try:
            neu = anreichere_produkt(produkt, schreiben=args.schreiben)
        except Exception as fehler:
            print(f"{name} -> Fehler: {fehler}")
            continue
        print(f"{name} -> {neu or 'kein eindeutiger Treffer oder nichts zu ergänzen'}")
    if not args.schreiben:
        print("Nur Vorschau. Mit --schreiben wird gespeichert.")


if __name__ == "__main__":
    main()
