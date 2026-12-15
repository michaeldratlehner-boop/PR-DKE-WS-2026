import logging

from fastapi import APIRouter, HTTPException

from app.db import finde_produkte, hole_hersteller
from app.schemas import Produkt, ProduktfinderAnfrage, ProduktfinderAntwort, HerstellerAntwort
from app.services.produktsuche import suche_mit_filtern, suche_mit_text

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Produktfinder"])


@router.post("/produktfinder", response_model=ProduktfinderAntwort)
def produktfinder(anfrage: ProduktfinderAnfrage) -> ProduktfinderAntwort:
    """Suche über die fünf Auswahlfelder (alle optional). Erst unsere Datenbank, dann EPREL."""
    try:
        return suche_mit_filtern(anfrage)
    except Exception:
        logger.exception("Produktsuche fehlgeschlagen")
        raise HTTPException(
            status_code=503,
            detail="Die Produktdatenbank ist gerade nicht erreichbar.",
        )


@router.get("/produktfinder/suche", response_model=ProduktfinderAntwort)
def produktfinder_text(text: str) -> ProduktfinderAntwort:
    """Freie Suche, z.B. text=Miele WK 770. Erst unsere Datenbank, dann EPREL."""
    text = text.strip()
    if len(text) < 2:
        raise HTTPException(status_code=400, detail="Bitte mindestens 2 Zeichen eingeben.")
    try:
        return suche_mit_text(text)
    except Exception:
        logger.exception("Freie Produktsuche fehlgeschlagen")
        raise HTTPException(
            status_code=503,
            detail="Die Produktdatenbank ist gerade nicht erreichbar.",
        )
        for z in zeilen
    ]
    return ProduktfinderAntwort(treffer=treffer)


@router.get("/hersteller", response_model=HerstellerAntwort)
def hersteller() -> HerstellerAntwort:
    """Liefert die Hersteller für das Kombofeld."""
    try:
        return HerstellerAntwort(hersteller=hole_hersteller())
    except Exception:
        logger.exception("Herstellerliste fehlgeschlagen")
        raise HTTPException(
            status_code=503,
            detail="Die Herstellerliste ist gerade nicht erreichbar.",
        )
