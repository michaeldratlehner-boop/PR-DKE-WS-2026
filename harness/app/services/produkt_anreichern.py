"""Füllt leere Spalten eines Produkts mit den Werten aus EPREL.

Vorhandene Werte (Preis, Angaben aus dem Datenblatt) werden nie überschrieben.
"""

import logging

from app.db import (
    aktualisiere_produkt,
    fuelle_leere_spalten,
    hole_eprel_nummern_in_db,
    hole_produkt,
    ist_vollstaendig,
    vereinfache,
)
from app.services.eprel_client import EprelFehler, eprel
from app.services.eprel_waschmaschine import EprelWaschmaschine

logger = logging.getLogger(__name__)


def finde_in_eprel(produkt: dict) -> EprelWaschmaschine | None:
    """Liefert die Maschine nur, wenn die Zuordnung eindeutig ist."""
    if produkt.get("eprel_nummer"):
        return EprelWaschmaschine.aus_eprel(eprel.hole_modell(produkt["eprel_nummer"]))

    # EPREL sucht nach dem Wortanfang, daher mit und ohne Leerzeichen probieren
    modell = produkt["modell"]
    treffer = {}
    for variante in dict.fromkeys([modell, modell.replace(" ", "")]):
        for daten in eprel.suche(hersteller=produkt["hersteller"], modell=variante, anzahl=20):
            maschine = EprelWaschmaschine.aus_eprel(daten)
            if vereinfache(maschine.modell) == vereinfache(modell):
                treffer[maschine.eprel_nummer] = maschine
    return next(iter(treffer.values())) if len(treffer) == 1 else None


def anreichere_produkt(produkt: dict, schreiben: bool = True) -> dict:
    """Gibt die ergänzten Werte zurück, leer wenn nichts zu tun ist."""
    maschine = finde_in_eprel(produkt)
    if maschine is None:
        return {}

    # Gehört die EPREL-Nummer schon zu einem anderen Produkt, ist es eine Dublette
    anderes = hole_eprel_nummern_in_db([maschine.eprel_nummer]).get(maschine.eprel_nummer)
    if anderes is not None and anderes != produkt["id"]:
        logger.warning("Produkt %s ist vermutlich eine Dublette von %s.", produkt["id"], anderes)
        return {}

    neu = fuelle_leere_spalten(produkt, maschine.als_produkt_zeile())
    if neu and schreiben:
        aktualisiere_produkt(produkt["id"], neu)
    return neu


def anreichere_nach_upload(produkt_id: int) -> None:
    """Hintergrundaufgabe nach POST /anleitung. Darf nie einen Fehler werfen,
    sonst laufen nachfolgende Aufgaben (Embeddings) nicht mehr."""
    try:
        produkt = hole_produkt(produkt_id)
        if produkt and not ist_vollstaendig(produkt):
            anreichere_produkt(produkt)
    except EprelFehler as fehler:
        logger.warning("Anreicherung für Produkt %s nicht möglich: %s", produkt_id, fehler)
    except Exception:
        logger.exception("Anreicherung für Produkt %s fehlgeschlagen", produkt_id)
