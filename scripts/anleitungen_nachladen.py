"""Holt fehlende Anleitungen für Maschinen, die schon in der Tabelle produkt stehen.

    python scripts/anleitungen_nachladen.py              # nur anzeigen, was fehlt
    python scripts/anleitungen_nachladen.py --schreiben  # suchen und speichern

Danach fehlen noch die Embeddings: python scripts/embeddings_ergaenzen.py --schreiben
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))

from app.db import hole_lesbare_anleitung, hole_produkte
from app.services.anleitung_speichern import speichere_anleitung


def main():
    schreiben = "--schreiben" in sys.argv

    for produkt in hole_produkte(limit=1000):
        if hole_lesbare_anleitung(produkt["id"]):
            continue
        status = speichere_anleitung(produkt["id"]) if schreiben else "Anleitung fehlt"
        print(f"{produkt['id']}: {produkt['hersteller']} {produkt['modell']} -> {status}")


if __name__ == "__main__":
    main()
