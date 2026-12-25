"""Meine Waschmaschinen: Maschinen zum Konto hinzufügen und auflisten.

Beides geht nur mit gültigem Token (siehe auth.py). Eine Maschine aus EPREL
wird dabei erst in unseren Katalog (produkt) übernommen und dann dem Konto
zugeordnet.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.auth import aktueller_benutzer
from app.db import hole_maschinen, hole_produkt, verknuepfe_maschine
from app.schemas import MaschineHinzufuegenAnfrage, MaschineHinzufuegenAntwort, MeineMaschine
from app.services.eprel_client import EprelFehler, eprel
from app.services.eprel_speichern import speichere_waschmaschine
from app.services.eprel_waschmaschine import EprelWaschmaschine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/meine-maschinen", tags=["Meine Maschinen"])


@router.get("", response_model=list[MeineMaschine])
def meine_maschinen(user_id: int = Depends(aktueller_benutzer)) -> list[MeineMaschine]:
    """Die gespeicherten Waschmaschinen des angemeldeten Benutzers."""
    try:
        return [MeineMaschine(**zeile) for zeile in hole_maschinen(user_id)]
    except Exception:
        logger.exception("Maschinenliste fehlgeschlagen")
        raise HTTPException(status_code=503, detail="Die Maschinen konnten nicht geladen werden.") from None


@router.post("", response_model=MaschineHinzufuegenAntwort)
def maschine_hinzufuegen(
    anfrage: MaschineHinzufuegenAnfrage,
    user_id: int = Depends(aktueller_benutzer),
) -> MaschineHinzufuegenAntwort:
    """Fügt eine Maschine zum Konto hinzu (Datenbank-Treffer oder EPREL-Nummer)."""
    try:
        produkt_id = anfrage.produkt_id
        if produkt_id is None:
            # EPREL-Treffer: erst in den Katalog übernehmen bzw. ergänzen
            try:
                maschine = EprelWaschmaschine.aus_eprel(eprel.hole_modell(anfrage.eprel_nummer))
            except EprelFehler as fehler:
                raise HTTPException(status_code=404, detail=str(fehler)) from None
            produkt_id, _katalog_status = speichere_waschmaschine(maschine)

        produkt = hole_produkt(produkt_id)
        if produkt is None:
            raise HTTPException(status_code=404, detail="Diese Maschine gibt es nicht.")

        neu = verknuepfe_maschine(user_id, produkt_id)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Maschine konnte nicht hinzugefügt werden")
        raise HTTPException(
            status_code=503,
            detail="Die Maschine konnte nicht hinzugefügt werden.",
        ) from None

    return MaschineHinzufuegenAntwort(
        produkt_id=produkt_id,
        hersteller=produkt["hersteller"],
        modell=produkt["modell"],
        status="hinzugefuegt" if neu else "schon_im_konto",
    )
