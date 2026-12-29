"""Meine Waschmaschinen: Maschinen zum Konto hinzufügen und auflisten.

Das Frontend schickt das Token der Anmeldung im Header "Authorization: Bearer ...".
"""

import logging

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException

from app.db import benutzer_aus_token, hole_maschinen, hole_waschmaschine, verknuepfe_maschine
from app.schemas import MaschineHinzufuegenAnfrage, MaschineHinzufuegenAntwort, MeineMaschine
from app.services.anleitung_speichern import speichere_anleitung_im_hintergrund
from app.services.eprel_client import EprelFehler
from app.services.eprel_speichern import speichere_eprel_nummer

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Meine Maschinen"])


def benutzer_id(authorization: str | None) -> int:
    """Die id aus unserer Tabelle "user". 401, wenn das Token fehlt oder ungültig ist."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Bitte melde dich an.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return benutzer_aus_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="Die Anmeldung ist abgelaufen.") from None


@router.post("/meine-maschinen", response_model=MaschineHinzufuegenAntwort)
def maschine_hinzufuegen(
    anfrage: MaschineHinzufuegenAnfrage,
    background_tasks: BackgroundTasks,
    authorization: str | None = Header(default=None),
) -> MaschineHinzufuegenAntwort:
    """Fügt eine Maschine aus unserem Katalog oder aus EPREL zum Konto hinzu."""
    user_id = benutzer_id(authorization)
    try:
        if anfrage.produkt_id is not None:
            maschine = hole_waschmaschine(anfrage.produkt_id)
            if maschine is None:
                raise HTTPException(status_code=404, detail="Diese Waschmaschine ist nicht im Produktkatalog.")
            produkt_id, hersteller, modell = maschine["id"], maschine["hersteller"], maschine["modell"]
        else:
            # Treffer aus EPREL kommen zuerst in unseren Katalog
            produkt_id, hersteller, modell, _ = speichere_eprel_nummer(anfrage.eprel_nummer)
        neu = verknuepfe_maschine(user_id, produkt_id)
    except HTTPException:
        raise
    except EprelFehler as fehler:
        raise HTTPException(status_code=502, detail=str(fehler)) from None
    except Exception:
        logger.exception("Maschine konnte nicht hinzugefügt werden")
        raise HTTPException(status_code=503, detail="Die Maschine konnte gerade nicht hinzugefügt werden.") from None

    # Die Anleitung wird im Hintergrund gesucht (tut nichts, wenn schon eine da ist)
    background_tasks.add_task(speichere_anleitung_im_hintergrund, produkt_id)
    return MaschineHinzufuegenAntwort(
        produkt_id=produkt_id,
        hersteller=hersteller,
        modell=modell,
        status="hinzugefuegt" if neu else "schon_im_konto",
    )


@router.get("/meine-maschinen", response_model=list[MeineMaschine])
def meine_maschinen(authorization: str | None = Header(default=None)) -> list[MeineMaschine]:
    """Die Maschinen des angemeldeten Benutzers."""
    user_id = benutzer_id(authorization)
    try:
        return [MeineMaschine(**zeile) for zeile in hole_maschinen(user_id)]
    except Exception:
        logger.exception("Maschinenliste fehlgeschlagen")
        raise HTTPException(status_code=503, detail="Die Maschinen konnten gerade nicht geladen werden.") from None
