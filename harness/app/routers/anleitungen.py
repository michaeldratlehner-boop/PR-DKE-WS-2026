"""Anleitung für eine Maschine suchen (wird beim Öffnen der Wartungsfragen aufgerufen)."""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.db import hole_lesbare_anleitung, hole_waschmaschine
from app.einlesen import embeddings_fuer_produkt
from app.schemas import AnleitungSucheAnfrage, AnleitungSucheAntwort
from app.services.anleitung_speichern import speichere_anleitung
from app.services.anleitungssuche import anleitungsseite

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Wartung"])

# Text für den Nutzer, je nachdem was beim Speichern herausgekommen ist
MELDUNGEN = {
    "schon_vorhanden": "Anleitung vorhanden.",
    "neu": "Anleitung gefunden und gespeichert.",
    "nicht_gefunden": "Keine passende Anleitung gefunden. Bitte lade die PDF selbst hoch.",
}


@router.post("/anleitung/suchen", response_model=AnleitungSucheAntwort)
def anleitung_suchen(anfrage: AnleitungSucheAnfrage, background_tasks: BackgroundTasks) -> AnleitungSucheAntwort:
    """Prüft, ob es eine Anleitung gibt, und sucht sie sonst im Internet."""
    try:
        maschine = hole_waschmaschine(anfrage.produkt_id)
        if maschine is None:
            raise HTTPException(status_code=404, detail="Diese Waschmaschine ist nicht im Produktkatalog.")
        status = speichere_anleitung(anfrage.produkt_id)
        anleitung = hole_lesbare_anleitung(anfrage.produkt_id)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Anleitungssuche fehlgeschlagen")
        raise HTTPException(status_code=503, detail="Die Anleitung konnte gerade nicht geholt werden.")

    # Embeddings dauern ein paar Minuten, deshalb erst nach der Antwort berechnen
    if status == "neu":
        background_tasks.add_task(embeddings_fuer_produkt, anfrage.produkt_id)

    return AnleitungSucheAntwort(
        produkt_id=anfrage.produkt_id,
        hersteller=maschine["hersteller"],
        modell=maschine["modell"],
        bereit=anleitung is not None,
        meldung=MELDUNGEN[status],
        url=anleitung["url"] if anleitung else None,
        hersteller_seite=anleitungsseite(maschine["hersteller"]),
    )
