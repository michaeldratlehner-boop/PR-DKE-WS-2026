"""
Laedt eine PDF-Bedienungsanleitung in Supabase.
"""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pypdf import PdfReader
from supabase import create_client

# harness/ in den Python-Suchpfad aufnehmen, damit harness/app/einlesen.py gefunden wird
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "harness"))

# >>> IMPORT AUS harness/app/einlesen.py (zentrale Einlese-Logik)
from app.einlesen import (
    dokument_anlegen as _dokument_anlegen,
    pdf_hochladen as _pdf_hochladen,
    produkt_sicherstellen as _produkt_sicherstellen,
)


def client_aufbauen():
    """Verbindung zu Supabase."""
    load_dotenv(ROOT / ".env")

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        print("FEHLER: SUPABASE_URL oder SUPABASE_KEY fehlt in der .env")
        sys.exit(1)

    bucket = os.getenv("SUPABASE_BUCKET", "anleitungen")

    print(f"  Verbinde mit {url}")
    return create_client(url, key), bucket


def pdf_pruefen(pdf_pfad: Path) -> int:
    """Prueft die Datei und gibt die Seitenzahl zurueck."""
    if not pdf_pfad.is_file():
        print(f"FEHLER: Datei nicht gefunden: {pdf_pfad}")
        sys.exit(1)

    try:
        seitenzahl = len(PdfReader(pdf_pfad).pages)
    except Exception as fehler:
        print(f"FEHLER: PDF nicht lesbar: {fehler}")
        sys.exit(1)

    groesse_mb = pdf_pfad.stat().st_size / 1_000_000
    print(f"  Lesbar: {seitenzahl} Seiten, {groesse_mb:.1f} MB")
    return seitenzahl


def produkt_sicherstellen(client, hersteller: str, modell: str) -> int:
    """Wrapper fuer die CLI-Ausgabe."""
    # >>> AUFRUF IN harness/app/einlesen.py: produkt_sicherstellen()
    produkt_id = _produkt_sicherstellen(client, hersteller, modell)
    print(f"  Produkt sichergestellt: {hersteller} {modell} (id={produkt_id})")
    return produkt_id


def pdf_hochladen(client, bucket: str, produkt_id: int, pdf_pfad: Path) -> str:
    """Wrapper fuer die CLI-Ausgabe und Fehlerbehandlung."""
    try:
        # >>> AUFRUF IN harness/app/einlesen.py: pdf_hochladen()
        storage_pfad = _pdf_hochladen(
            client, bucket, produkt_id, pdf_pfad.name, pdf_pfad.read_bytes()
        )
    except Exception as fehler:
        print(f"FEHLER beim Upload: {fehler}")
        try:
            namen = [b.name for b in client.storage.list_buckets()]
            print(f"       Vorhandene Buckets: {namen}")
            print(f"       Gesucht wurde:      '{bucket}'")
        except Exception:
            pass
        sys.exit(1)

    print(f"  Hochgeladen: {bucket}/{storage_pfad}")
    return storage_pfad


def dokument_anlegen(
    client, produkt_id: int, titel: str, storage_pfad: str, typ: str
) -> int:
    """Wrapper fuer die CLI-Ausgabe."""
    # >>> AUFRUF IN harness/app/einlesen.py: dokument_anlegen()
    dokument_id = _dokument_anlegen(client, produkt_id, titel, storage_pfad, typ)
    print(f"  Dokument-Zeile gespeichert (id={dokument_id})")
    return dokument_id


def gegenpruefen(client, bucket: str, dokument_id: int) -> None:
    """Liest alles frisch aus der DB zurueck, zur Kontrolle."""
    antwort = (
        client.table("dokument")
        .select("id, titel, typ, sprache, datei_pfad, produkt(hersteller, modell)")
        .eq("id", dokument_id)
        .single()
        .execute()
    )
    dokument = antwort.data

    print("\n  Aus der Datenbank zurueckgelesen:")
    for feld in ["id", "titel", "typ", "sprache", "datei_pfad"]:
        print(f"    {feld:11}: {dokument[feld]}")

    produkt = dokument.get("produkt") or {}
    print(f"    {'produkt':11}: {produkt.get('hersteller')} {produkt.get('modell')}")

    link = client.storage.from_(bucket).create_signed_url(dokument["datei_pfad"], 3600)
    print(f"\n  Test-Link (1 Stunde gueltig):\n    {link['signedURL']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Laedt eine PDF-Anleitung in Supabase (Storage + Tabelle dokument)."
    )
    parser.add_argument("pdf", type=Path, help="Pfad zur PDF-Datei")
    parser.add_argument("--hersteller", required=True, help='z.B. "Bosch"')
    parser.add_argument("--modell", required=True, help='z.B. "WAN28150"')
    parser.add_argument("--titel", help="Titel (Standard: Dateiname ohne .pdf)")
    parser.add_argument(
        "--typ",
        choices=["bedienungsanleitung", "datenblatt"],
        default="bedienungsanleitung",
        help="Art des Dokuments (Standard: bedienungsanleitung)",
    )
    args = parser.parse_args()

    titel = args.titel or args.pdf.stem

    print("\n[1/5] Verbindung aufbauen")
    client, bucket = client_aufbauen()

    print("\n[2/5] PDF pruefen")
    pdf_pruefen(args.pdf)

    print(f"\n[3/5] Produkt sicherstellen  (typ={args.typ})")
    produkt_id = produkt_sicherstellen(client, args.hersteller, args.modell)

    print("\n[4/5] PDF in den Storage-Bucket hochladen")
    storage_pfad = pdf_hochladen(client, bucket, produkt_id, args.pdf)

    print("\n[5/5] Dokument-Zeile anlegen und gegenpruefen")
    dokument_id = dokument_anlegen(client, produkt_id, titel, storage_pfad, args.typ)
    gegenpruefen(client, bucket, dokument_id)


if __name__ == "__main__":
    main()