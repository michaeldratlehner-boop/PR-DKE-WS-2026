"""Holt die Anleitung zu einem Produkt aus dem Internet und speichert sie.

Drei mögliche Fälle:
1. Das Produkt hat schon eine Anleitung  -> nichts tun ("schon_vorhanden")
2. Wir finden eine passende PDF          -> speichern ("neu")
3. Wir finden nichts                     -> der Nutzer muss sie hochladen ("nicht_gefunden")
"""

import logging
import re
from threading import Lock

from app.db import hole_lesbare_anleitung, hole_waschmaschine
from app.einlesen import anleitung_einlesen, embeddings_fuer_produkt
from app.services.anleitungssuche import finde_anleitung

logger = logging.getLogger(__name__)

# Es läuft immer nur eine Suche gleichzeitig. Sonst könnten zwei Anfragen zum
# selben Produkt dieselbe Anleitung doppelt speichern.
_sperre = Lock()


def speichere_anleitung(produkt_id: int) -> str:
    """Sucht und speichert die Anleitung. Gibt den Status zurück (siehe oben)."""
    with _sperre:
        # Fall 1: Anleitung ist schon da
        if hole_lesbare_anleitung(produkt_id):
            return "schon_vorhanden"

        maschine = hole_waschmaschine(produkt_id)
        treffer = finde_anleitung(maschine["hersteller"], maschine["modell"])

        # Fall 3: nichts gefunden
        if treffer is None:
            return "nicht_gefunden"

        # Fall 2: PDF in den Storage, Eintrag in dokument, Textstücke in chunk
        url, pdf = treffer
        modell = re.sub(r"[^A-Za-z0-9]+", "_", maschine["modell"])
        anleitung_einlesen(
            f"Bedienungsanleitung_{modell}.pdf",
            pdf,
            maschine["hersteller"],
            maschine["modell"],
            produkt_id=produkt_id,
            url=url,
        )
        return "neu"


def speichere_anleitung_im_hintergrund(produkt_id: int) -> None:
    """Läuft nach dem Speichern einer EPREL-Maschine, der Nutzer muss nicht warten."""
    try:
        status = speichere_anleitung(produkt_id)
        logger.info("Anleitung für Produkt %s: %s", produkt_id, status)
        if status == "neu":
            embeddings_fuer_produkt(produkt_id)
    except Exception:
        logger.exception("Anleitung für Produkt %s konnte nicht geholt werden.", produkt_id)
