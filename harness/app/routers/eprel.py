"""Eine Maschine aus EPREL bei uns speichern.

Die Suche selbst läuft über den Produktfinder (services/produktsuche.py).
Hier geht es nur um den Klick auf "Speichern" bei einem EPREL-Treffer.
"""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.schemas import EprelSpeichernAnfrage, EprelSpeichernAntwort
from app.services.anleitung_speichern import speichere_anleitung_im_hintergrund
from app.services.eprel_client import EprelFehler, eprel
from app.services.eprel_speichern import speichere_waschmaschine
from app.services.eprel_waschmaschine import EprelWaschmaschine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/eprel", tags=["EPREL"])


@router.post("/speichern", response_model=EprelSpeichernAntwort)
def speichern(anfrage: EprelSpeichernAnfrage, background_tasks: BackgroundTasks) -> EprelSpeichernAntwort:
    """Übernimmt eine Maschine aus EPREL in unsere Tabelle produkt."""
    # 1. Aktuelle Daten genau dieses Modells holen (ohne Schlüssel, siehe eprel_client.py)
    try:
        maschine = EprelWaschmaschine.aus_eprel(eprel.hole_modell(anfrage.eprel_nummer))
    except EprelFehler as fehler:
        raise HTTPException(status_code=404, detail=str(fehler))

    # 2. Speichern (neu anlegen, ergänzen oder schon vorhanden)
    try:
        produkt_id, status = speichere_waschmaschine(maschine)
    except Exception:
        logger.exception("Speichern des EPREL-Produkts fehlgeschlagen")
        raise HTTPException(status_code=503, detail="Die Maschine konnte nicht gespeichert werden.")

    # 3. EPREL hat keine Anleitungen, deshalb suchen wir sie danach im Hintergrund
    background_tasks.add_task(speichere_anleitung_im_hintergrund, produkt_id)

    return EprelSpeichernAntwort(
        produkt_id=produkt_id,
        hersteller=maschine.hersteller,
        modell=maschine.modell,
        status=status,
    )
