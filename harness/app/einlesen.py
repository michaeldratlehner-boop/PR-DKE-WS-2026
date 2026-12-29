"""
Zentrale Einlese-Logik für Bedienungsanleitungen (PDF).

Wird sowohl vom FastAPI-Backend (POST /anleitung) als auch von den
CLI-Skripten (scripts/pdf_hochladen.py, scripts/chunks_erstellen.py) genutzt,
damit keine Logik doppelt gepflegt werden muss.
"""

import io
import logging
import os
import sys
import warnings
from pathlib import Path

from pypdf import PdfReader

from app.db import _client as client
from app.db import finde_produkt_per_name

logger = logging.getLogger(__name__)

# pypdf gibt bei speziellen Herstellerschriften viele harmlose Warnungen aus -> unterdrücken
logging.getLogger("pypdf").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

BUCKET = os.getenv("SUPABASE_BUCKET", "anleitungen")

# Parameter für das Zerlegen des PDF-Texts in durchsuchbare Absätze (Chunks)
ZIEL_LAENGE = 800      # ungefähre Ziellänge pro Chunk in Zeichen
MINDEST_LAENGE = 80    # kürzere Stücke sind meist nur Kopfzeilen/Seitenzahlen und werden ignoriert


def produkt_sicherstellen(db_client, hersteller: str, modell: str) -> int:
    """Sucht das Produkt anhand von Hersteller und Modell; legt es an, falls es noch fehlt."""
    treffer = (
        db_client.table("produkt")
        .select("id")
        .eq("hersteller", hersteller)
        .eq("modell", modell)
        .limit(1)
        .execute()
    )
    if treffer.data:
        return treffer.data[0]["id"]

    # "WK770Q WPS" und "WK 770 Q WPS" sind dieselbe Maschine (z.B. aus EPREL übernommen)
    vorhanden = finde_produkt_per_name(hersteller, modell)
    if vorhanden is not None:
        return vorhanden

    # Noch kein passender Eintrag vorhanden -> neues Produkt anlegen
    neu = (
        db_client.table("produkt")
        .insert({"hersteller": hersteller, "modell": modell})
        .execute()
    )
    return neu.data[0]["id"]


def pdf_hochladen(
    db_client,
    bucket: str,
    produkt_id: int,
    dateiname: str,
    pdf_bytes: bytes,
) -> str:
    """Lädt das PDF in den Supabase Storage-Bucket und gibt den Storage-Pfad zurück."""
    # produkt_id als Unterordner, damit identische Dateinamen verschiedener Geräte sich nicht überschreiben
    storage_pfad = f"{produkt_id}/{dateiname}"
    db_client.storage.from_(bucket).upload(
        path=storage_pfad,
        file=pdf_bytes,
        file_options={
            "content-type": "application/pdf",
            "upsert": "true",  # bei erneutem Upload derselben Datei überschreiben
        },
    )
    return storage_pfad


def dokument_anlegen(
    db_client,
    produkt_id: int,
    titel: str,
    storage_pfad: str,
    typ: str = "bedienungsanleitung",
    url: str | None = None,
) -> int:
    """Legt die dokument-Zeile an oder aktualisiert sie, falls der Pfad schon existiert."""
    zeile = {
        "produkt_id": produkt_id,
        "typ": typ,
        "quelle": "upload",
        "titel": titel,
        "datei_pfad": storage_pfad,
        "sprache": "de",
    }

    # Mit Web-Adresse haben wir die PDF selbst gefunden, ohne hat sie jemand hochgeladen
    if url:
        zeile["quelle"] = "web"
        zeile["url"] = url

    vorhanden = (
        db_client.table("dokument")
        .select("id")
        .eq("datei_pfad", storage_pfad)
        .limit(1)
        .execute()
    )
    if vorhanden.data:
        # Dokument existiert bereits -> Metadaten aktualisieren statt Duplikat anzulegen
        dokument_id = vorhanden.data[0]["id"]
        db_client.table("dokument").update(zeile).eq("id", dokument_id).execute()
        return dokument_id

    antwort = db_client.table("dokument").insert(zeile).execute()
    return antwort.data[0]["id"]


def seiten_lesen(pdf_bytes: bytes) -> list[tuple[int, str]]:
    """Extrahiert den Text jeder Seite aus den PDF-Bytes: [(seitenzahl, text), ...]."""
    leser = PdfReader(io.BytesIO(pdf_bytes))
    return [
        (nummer, seite.extract_text() or "")
        for nummer, seite in enumerate(leser.pages, start=1)
    ]


def abschnitt_der_seite(text: str) -> str:
    """Nimmt die erste kurze Zeile der Seite als ungefähren Kapitel-/Abschnittsnamen."""
    for zeile in text.split("\n"):
        zeile = zeile.strip()
        if zeile and len(zeile) < 60:
            return zeile
    return ""


def seite_in_absaetze(text: str) -> list[str]:
    """Schneidet den Seitentext in Textstücke von etwa ZIEL_LAENGE Zeichen."""
    stuecke = []
    aktuell = ""

    for zeile in text.split("\n"):
        zeile = zeile.strip()
        if not zeile:
            continue

        # Zeile anhängen, solange die Ziellänge nicht überschritten wird
        if len(aktuell) + len(zeile) + 1 <= ZIEL_LAENGE:
            aktuell = (aktuell + " " + zeile).strip()
        else:
            # Aktuelles Stück abschließen, sofern es lang genug ist
            if len(aktuell) >= MINDEST_LAENGE:
                stuecke.append(aktuell)
            aktuell = zeile

    # Letztes Stück am Seitenende nicht vergessen
    if len(aktuell) >= MINDEST_LAENGE:
        stuecke.append(aktuell)

    return stuecke


def dokument_zerlegen(
    db_client,
    bucket: str,
    dokument: dict,
    pdf_bytes: bytes | None = None,
) -> list[dict]:
    """
    Zerlegt ein PDF in fertige chunk-Zeilen für die Datenbank.
    Falls pdf_bytes nicht direkt übergeben werden (z.B. im CLI-Skript),
    wird die Datei aus dem Supabase Storage heruntergeladen.
    """
    if pdf_bytes is None:
        pdf_bytes = db_client.storage.from_(bucket).download(dokument["datei_pfad"])

    zeilen = []
    for seitenzahl, text in seiten_lesen(pdf_bytes):
        abschnitt = abschnitt_der_seite(text)
        for stueck in seite_in_absaetze(text):
            zeilen.append({
                "dokument_id": dokument["id"],
                "seite": seitenzahl,
                "abschnitt": abschnitt,
                "inhalt": stueck,
            })
    return zeilen


def alte_chunks_loeschen(db_client, dokument_id: int) -> int:
    """Löscht bestehende Chunks eines Dokuments, damit bei einem Re-Upload nichts doppelt vorliegt."""
    vorhanden = (
        db_client.table("chunk")
        .select("id")
        .eq("dokument_id", dokument_id)
        .execute()
    )
    if vorhanden.data:
        db_client.table("chunk").delete().eq("dokument_id", dokument_id).execute()
    return len(vorhanden.data)


def chunks_speichern(db_client, dokument_id: int, zeilen: list[dict]) -> int:
    """Ersetzt alle Chunks eines Dokuments in 100er-Paketen (schont die API-Anfragegröße)."""
    alte_chunks_loeschen(db_client, dokument_id)
    for start in range(0, len(zeilen), 100):
        db_client.table("chunk").insert(zeilen[start : start + 100]).execute()
    return len(zeilen)


def anleitung_einlesen(
    dateiname: str,
    pdf_bytes: bytes,
    hersteller: str,
    modell: str,
    produkt_id: int | None = None,
    url: str | None = None,
) -> tuple[int, int]:
    """
    Synchroner Gesamtablauf für POST /anleitung und für Anleitungen aus dem Web
    (dort sind produkt_id und url schon bekannt):
    1. Produkt in DB sicherstellen
    2. PDF in Storage hochladen
    3. Dokument-Eintrag anlegen/aktualisieren
    4. PDF sofort in Chunks zerlegen und speichern (Volltextsuche funktioniert direkt danach)
    """
    if produkt_id is None:
        produkt_id = produkt_sicherstellen(client, hersteller, modell)
    storage_pfad = pdf_hochladen(client, BUCKET, produkt_id, dateiname, pdf_bytes)
    titel = Path(dateiname).stem
    dokument_id = dokument_anlegen(client, produkt_id, titel, storage_pfad, url=url)

    # pdf_bytes direkt weitergeben, um einen unnötigen Re-Download aus dem Storage zu sparen
    zeilen = dokument_zerlegen(
        client,
        BUCKET,
        {"id": dokument_id, "datei_pfad": storage_pfad},
        pdf_bytes=pdf_bytes,
    )
    chunks_speichern(client, dokument_id, zeilen)
    return produkt_id, dokument_id


def embeddings_fuer_produkt(produkt_id: int) -> None:
    """Ergänzt fehlende Embeddings nach dem Upload im Hintergrund."""
    # "scripts" liegt im Projektordner, nicht in harness/: sicher auffindbar machen
    projektordner = str(Path(__file__).resolve().parents[2])
    if projektordner not in sys.path:
        sys.path.insert(0, projektordner)
    from app.llm import generiere_embedding
    from scripts.embeddings_ergaenzen import ergaenze_embeddings

    try:
        gefunden, gespeichert = ergaenze_embeddings(
            client,
            generiere_embedding,
            schreiben=True,
            produkt_id=produkt_id,
        )
    except Exception:
        logger.exception(
            "Embedding-Verarbeitung für Produkt %s fehlgeschlagen.",
            produkt_id,
        )
        raise

    logger.info(
        "Produkt %s: %s von %s fehlenden Embeddings gespeichert.",
        produkt_id, gespeichert, gefunden,
    )
