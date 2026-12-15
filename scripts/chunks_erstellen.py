"""
Zerlegt die PDFs aus dem Storage in Absaetze und schreibt sie in die Tabelle chunk.

embedding bleibt leer (dafuer braucht es den Gemini-Key).
fts fuellt Postgres selbst, die Volltextsuche geht also sofort.

    python3 scripts/chunks_erstellen.py              # nur anzeigen
    python3 scripts/chunks_erstellen.py --schreiben  # speichern
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client

# harness/ in den Python-Suchpfad aufnehmen, damit harness/app/einlesen.py gefunden wird
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))

# >>> IMPORT AUS harness/app/einlesen.py (zentrale Chunking-Logik)
from app.einlesen import alte_chunks_loeschen, dokument_zerlegen


def client_aufbauen():
    """Verbindung zu Supabase."""
    load_dotenv(ROOT / ".env")

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        print("FEHLER: SUPABASE_URL oder SUPABASE_KEY fehlt in der .env")
        sys.exit(1)

    print(f"  Verbinde mit {url}")
    return create_client(url, key), os.getenv("SUPABASE_BUCKET", "anleitungen")


def main():
    parser = argparse.ArgumentParser(description="Fuellt die Tabelle chunk aus den PDFs.")
    parser.add_argument(
        "--schreiben",
        action="store_true",
        help="wirklich speichern (sonst nur anzeigen)",
    )
    args = parser.parse_args()

    print("\n[1/3] Verbindung aufbauen")
    client, bucket = client_aufbauen()

    print("\n[2/3] Dokumente holen")
    dokumente = (
        client.table("dokument")
        .select("id, typ, titel, datei_pfad, produkt(hersteller, modell)")
        .order("id")
        .execute()
    ).data
    print(f"  {len(dokumente)} Dokumente gefunden")

    print("\n[3/3] PDFs zerlegen")
    gesamt = 0

    for dokument in dokumente:
        produkt = dokument.get("produkt") or {}
        print(
            f"\n  --- dokument {dokument['id']}: {produkt.get('hersteller')} "
            f"{produkt.get('modell')} ({dokument['typ']}) ---"
        )

        if not dokument.get("datei_pfad"):
            print("  Keine Datei - uebersprungen.")
            continue

        print(f"  Lade {dokument['datei_pfad']} ...")
        # >>> AUFRUF IN harness/app/einlesen.py: dokument_zerlegen()
        zeilen = dokument_zerlegen(client, bucket, dokument)
        gesamt += len(zeilen)

        laengen = [len(z["inhalt"]) for z in zeilen]
        schnitt = sum(laengen) / len(laengen) if laengen else 0
        print(f"  {len(zeilen)} Absaetze, im Schnitt {schnitt:.0f} Zeichen")

        for b in zeilen[:2]:
            print(f"    S.{b['seite']} [{b['abschnitt'][:28]}] {b['inhalt'][:70]}...")

        if args.schreiben:
            # >>> AUFRUF IN harness/app/einlesen.py: alte_chunks_loeschen()
            geloescht = alte_chunks_loeschen(client, dokument["id"])
            if geloescht:
                print(f"  {geloescht} alte Absaetze geloescht")

            for start in range(0, len(zeilen), 100):
                client.table("chunk").insert(zeilen[start : start + 100]).execute()

            print(f"  -> {len(zeilen)} Absaetze gespeichert")

    print(f"\nInsgesamt {gesamt} Absaetze.")
    print("Gespeichert.\n" if args.schreiben else "Nur Vorschau. Mit --schreiben speichern.\n")


if __name__ == "__main__":
    main()