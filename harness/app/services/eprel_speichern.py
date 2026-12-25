"""Speichert eine Waschmaschine aus EPREL in unserer Tabelle produkt.

Ist die Maschine schon vorhanden (gleiche EPREL-Nummer oder gleicher Name),
werden nur leere Spalten ergänzt. Sonst wird eine neue Zeile angelegt.
"""

from postgrest.exceptions import APIError

from app.db import (
    aktualisiere_produkt,
    finde_produkt_per_name,
    fuelle_leere_spalten,
    hole_eprel_nummern_in_db,
    hole_produkt,
    lege_produkt_an,
    passender_herstellername,
)
from app.services.eprel_waschmaschine import EprelWaschmaschine


def speichere_waschmaschine(maschine: EprelWaschmaschine) -> tuple[int, str]:
    """Speichert die Maschine und gibt (produkt_id, status) zurück."""
    # Herstellername so schreiben wie in unserer Tabelle hersteller
    maschine.hersteller = passender_herstellername(maschine.hersteller)
    zeile = maschine.als_produkt_zeile()

    vorhanden = hole_eprel_nummern_in_db([maschine.eprel_nummer])
    produkt_id = vorhanden.get(maschine.eprel_nummer) or finde_produkt_per_name(
        maschine.hersteller, maschine.modell
    )
    if produkt_id is None:
        return lege_produkt_an(zeile), "neu"
    //TODO FIX THiS PART
    # Fall 2: gleiches Modell ohne EPREL-Nummer vorhanden -> Werte ergänzen.
    # Hersteller und Modell lassen wir dabei, wie sie sind, damit sich der
    # Name eines Produkts nicht plötzlich ändert.
    produkt_id = finde_produkt_per_name(maschine.hersteller, maschine.modell)
    if produkt_id is not None:
        zeile.pop("hersteller")
        zeile.pop("modell")
        aktualisiere_produkt(produkt_id, zeile)
        return produkt_id, "aktualisiert"

    # Fall 3: ganz neu
    try:
        return lege_produkt_an(zeile), "neu"
    except APIError as fehler:
        # Eine zweite Auswahl desselben EPREL-Treffers kann beim INSERT schneller sein.
        if fehler.code == "23505":
            vorhanden = hole_eprel_nummern_in_db([maschine.eprel_nummer])
            if maschine.eprel_nummer in vorhanden:
                return vorhanden[maschine.eprel_nummer], "schon_vorhanden"
        raise

    neu = fuelle_leere_spalten(hole_produkt(produkt_id), zeile)
    if not neu:
        return produkt_id, "schon_vorhanden"
    aktualisiere_produkt(produkt_id, neu)
    return produkt_id, "aktualisiert"
