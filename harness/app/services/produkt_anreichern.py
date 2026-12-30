"""Ergänzt unvollständige Produkte mit Werten aus EPREL.

Ein Produkt ist vollständig, wenn Kapazität, Energieklasse und Höhe bekannt sind.
Ohne diese Werte findet der Produktfinder die Maschine nicht über die Filter.
Vorhandene Werte werden nie überschrieben, nur leere Spalten werden gefüllt.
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


def _gleicher_hersteller(a: str, b: str) -> bool:
    a, b = vereinfache(a), vereinfache(b)
    return a.startswith(b) or b.startswith(a)


def _finde_in_eprel(produkt: dict) -> list[EprelWaschmaschine]:
    """Alle EPREL-Maschinen, die zu Hersteller und Modell des Produkts passen."""
    nummer = produkt.get("eprel_nummer")
    if nummer:
        return [EprelWaschmaschine.aus_eprel(eprel.hole_modell(nummer))]

    gesucht = vereinfache(produkt["modell"])
    # EPREL schreibt Modelle oft anders ("WK770Q WPS"), deshalb auch ohne Leerzeichen probieren
    for suchtext in dict.fromkeys([produkt["modell"], gesucht]):
        rohdaten = eprel.suche(hersteller=produkt["hersteller"], modell=suchtext, anzahl=20)
        maschinen = [EprelWaschmaschine.aus_eprel(daten) for daten in rohdaten]
        treffer = [
            m for m in maschinen
            if vereinfache(m.modell) == gesucht and _gleicher_hersteller(m.hersteller, produkt["hersteller"])
        ]
        if treffer:
            return treffer
    return []


def anreichere_produkt(produkt: dict, schreiben: bool = True) -> dict:
    """Füllt leere Spalten aus EPREL. Gibt die neuen Werte zurück ({} = nichts getan).

    Ist die Zuordnung nicht eindeutig (mehrere oder keine Treffer), passiert nichts.
    """
    treffer = _finde_in_eprel(produkt)
    if len(treffer) != 1:
        return {}

    zeile = treffer[0].als_produkt_zeile()

    # Die EPREL-Nummer ist eindeutig: gehört sie schon einem anderen Produkt, lassen wir sie weg.
    nummer = zeile.get("eprel_nummer")
    if nummer and produkt.get("eprel_nummer") is None:
        besitzer = hole_eprel_nummern_in_db([nummer]).get(nummer)
        if besitzer not in (None, produkt["id"]):
            zeile.pop("eprel_nummer")

    neu = fuelle_leere_spalten(produkt, zeile)
    if neu and schreiben:
        aktualisiere_produkt(produkt["id"], neu)
    return neu


def anreichere_nach_upload(produkt_id: int) -> None:
    """Läuft im Hintergrund nach einem PDF-Upload. Fehler werden nur protokolliert."""
    try:
        produkt = hole_produkt(produkt_id)
        if produkt is None or (ist_vollstaendig(produkt) and produkt.get("eprel_nummer")):
            return
        neu = anreichere_produkt(produkt)
        logger.info("Produkt %s aus EPREL ergänzt: %s", produkt_id, sorted(neu))
    except EprelFehler as fehler:
        logger.warning("Produkt %s konnte nicht aus EPREL ergänzt werden: %s", produkt_id, fehler)
    except Exception:
        logger.exception("Anreichern von Produkt %s fehlgeschlagen.", produkt_id)
