import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, File, Form, Header, HTTPException, UploadFile
from google.genai import errors

from app import db
from app.config import settings
from app.db import suche_wartungs_chunks
# >>> IMPORT AUS harness/app/einlesen.py (Upload, Chunking & BackgroundTask-Platzhalter)
from app.einlesen import anleitung_einlesen, embeddings_fuer_produkt
from app.llm import generiere_embedding_async, generiere_wartungsantwort
from app.services.produkt_anreichern import anreichere_nach_upload
from app.schemas import AnleitungAntwort, Quelle, WartungAnfrage, WartungAntwort
from app.schemas import MAX_PDF_BYTES, AnleitungAntwort, Quelle, WartungAnfrage, WartungAntwort
from app.services.anleitungssuche import ist_anleitung, lies_seiten
from app.traces import trace_lauf


logger = logging.getLogger(__name__)
router = APIRouter(tags=["Wartung"])


def sammle_quellen(absaetze: list[dict]) -> list[Quelle]:
    """Übernimmt die Quellen der Suchtreffer und entfernt doppelte Einträge."""
    quellen = []
    gesehen = set()

    for absatz in absaetze:
        seite = absatz.get("seite")
        abschnitt = absatz.get("abschnitt")
        schluessel = (seite, abschnitt)

        if schluessel in gesehen:
            continue

        gesehen.add(schluessel)
        quellen.append(Quelle(seite=seite, abschnitt=abschnitt))

    return quellen


@router.post("/wartung", response_model=WartungAntwort)
async def wartung(anfrage: WartungAnfrage) -> WartungAntwort:
    """Erzeugt eine Antwort anhand der Anleitung des ausgewählten Geräts."""
    try:
        if not await asyncio.to_thread(db.hole_waschmaschine, anfrage.produkt_id):
            raise HTTPException(404, "Diese Waschmaschine ist nicht im Produktkatalog.")
        if not await asyncio.to_thread(db.hole_lesbare_anleitung, anfrage.produkt_id):
            raise HTTPException(409, "Bitte zuerst die Anleitung suchen oder als PDF hochladen.")
        with trace_lauf(
            anfrage.frage,
            produkt_id=anfrage.produkt_id,
        ) as lauf:

            # 1. Frage in einen Embedding-Vektor umwandeln.
            lauf["embedding_modell"] = settings.gemini_embedding_model
            lauf["embedding_dimensionen"] = 768

            try:
                embedding = await generiere_embedding_async(
                    anfrage.frage,
                    art="frage",
                )
            except errors.APIError as fehler:
                # 429 = Limit von Gemini erreicht. Ohne Embedding (None) benutzt die
                # Datenbank nur die Volltextsuche. Andere Fehler geben wir weiter.
                if fehler.code != 429:
                    raise
                logger.warning("Gemini-Limit erreicht, es wird nur die Volltextsuche benutzt.")
                embedding = None
                lauf["embedding_modell"] = None
                lauf["embedding_dimensionen"] = None

            # 2. Passende Textstellen zum ausgewählten Gerät suchen.
            # Der synchrone Datenbankzugriff läuft in einem separaten Thread.
            absaetze = await asyncio.to_thread(
                suche_wartungs_chunks,
                frage=anfrage.frage,
                produkt_id=anfrage.produkt_id,
                embedding=embedding,
            )

            # 3. Suchaufruf und Treffer im Trace speichern.
            lauf["retrieval_treffer"] = absaetze
            lauf["tool_aufrufe"].append({
                "name": "suche_chunks_hybrid",
                "parameter": {
                    "query_text": anfrage.frage,
                    "produkt_id": anfrage.produkt_id,
                    "treffer_limit": 5,
                },
                "treffer_anzahl": len(absaetze),
            })

            # 4. Nur bei vorhandenen Treffern das Antwortmodell aufrufen.
            text = "weiß ich nicht"

            if absaetze:
                text = await generiere_wartungsantwort(
                    anfrage.frage,
                    absaetze,
                    lauf=lauf,
                )

            normalisierter_text = text.strip().rstrip(".!?").casefold()
            gefunden = normalisierter_text not in (
                "weiß ich nicht",
                "weiss ich nicht",
            )

            quellen = []
            if gefunden:
                quellen = sammle_quellen(absaetze)

            # 5. API-Antwort erstellen und im Trace speichern.
            antwort = WartungAntwort(
                antwort=text,
                quellen=quellen,
                gefunden=gefunden,
                trace_id=lauf["trace_id"],
            )

            lauf["ausgabe"] = antwort.model_dump(mode="json")
            return antwort

    except HTTPException:
        raise
    except Exception:
        logger.exception("Wartungsanfrage fehlgeschlagen")

        raise HTTPException(
            status_code=503,
            detail="Der Wartungsassistent ist derzeit nicht erreichbar.",
        ) from None


@router.post("/anleitung", response_model=AnleitungAntwort)
async def anleitung_hochladen(
    background_tasks: BackgroundTasks,
    datei: UploadFile = File(...),
    hersteller: str = Form(...),
    modell: str = Form(...),
    produkt_id: int | None = Form(default=None, gt=0),
    authorization: str | None = Header(default=None),
) -> AnleitungAntwort:
    """Lädt eine PDF-Anleitung hoch, zerlegt sie sofort in Chunks und startet Embeddings im Hintergrund."""
    # 1. Eingaben prüfen (Hersteller, Modell, PDF-Endung)
    hersteller = hersteller.strip()
    modell = modell.strip()
    if not hersteller or not modell:
        raise HTTPException(
            status_code=400,
            detail="Hersteller und Modell dürfen nicht leer sein.",
        )

    dateiname = datei.filename or ""
    if not dateiname.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Es sind nur PDF-Dateien erlaubt.",
        )

    # 2. Datei einlesen und Größe prüfen (max. 20 MB)
    pdf_bytes = await datei.read()
    if not pdf_bytes:
        raise HTTPException(status_code=400, detail="Die Datei ist leer.")
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Die PDF-Datei darf maximal 20 MB groß sein.",
        )

    # Nur echte Anleitungen annehmen, keine Datenblätter. Die ersten 5 Seiten reichen dafür.
    seiten = await asyncio.to_thread(lies_seiten, pdf_bytes)
    if not ist_anleitung(seiten[:5]):
        raise HTTPException(
            status_code=400,
            detail="Das ist keine deutsche Bedienungsanleitung (vielleicht nur ein Datenblatt?).",
        )

    if produkt_id is not None:
        maschine = await asyncio.to_thread(db.hole_waschmaschine, produkt_id)
        if not maschine:
            raise HTTPException(404, "Diese Waschmaschine ist nicht im Produktkatalog.")
        hersteller, modell = maschine["hersteller"], maschine["modell"]

    # 3. Synchrones Hochladen + Chunking im Worker-Thread (Volltextsuche funktioniert sofort)
    try:
        # >>> AUFRUF IN harness/app/einlesen.py: anleitung_einlesen()
        produkt_id, _dokument_id = await asyncio.to_thread(
            anleitung_einlesen,
            dateiname,
            pdf_bytes,
            hersteller,
            modell,
            produkt_id,
        )
    except Exception:
        logger.exception("Einlesen der Anleitung fehlgeschlagen")
        raise HTTPException(
            status_code=500,
            detail="Die Anleitung konnte nicht verarbeitet werden.",
        ) from None

    # 4. Optional: Wenn ein gültiges Bearer-Token mitgeschickt wurde, Maschine im Konto speichern (Paket A)
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        # >>> AUFRUF IN harness/app/db.py (Funktionen aus Paket A, falls bereits gemergt)
        benutzer_aus_token = getattr(db, "benutzer_aus_token", None)
        verknuepfe_maschine = getattr(db, "verknuepfe_maschine", None)
        if token and benutzer_aus_token and verknuepfe_maschine:
            try:
                user_id = await asyncio.to_thread(benutzer_aus_token, token)
                await asyncio.to_thread(verknuepfe_maschine, user_id, produkt_id)
            except Exception:
                logger.warning(
                    "Maschine konnte nicht mit Benutzer verknüpft werden.",
                    exc_info=True,
                )

    # 5. Embeddings asynchron im Hintergrund berechnen lassen (Paket C)
    # >>> AUFRUF IN harness/app/einlesen.py: embeddings_fuer_produkt()
    background_tasks.add_task(embeddings_fuer_produkt, produkt_id)
    # Fehlende Katalogdaten aus EPREL ergänzen
    background_tasks.add_task(anreichere_nach_upload, produkt_id)

    return AnleitungAntwort(
        produkt_id=produkt_id,
        hersteller=hersteller,
        modell=modell,
    )