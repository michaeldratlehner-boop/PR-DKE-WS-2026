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
from app.services.eprel_client import eprel
from app.services.eprel_waschmaschine import EprelWaschmaschine


def _bereits_vorhanden(maschine: EprelWaschmaschine) -> int | None:
    """produkt_id, falls die Maschine (EPREL-Nummer oder Name) schon in produkt steht."""
    vorhanden = hole_eprel_nummern_in_db([maschine.eprel_nummer])
    return vorhanden.get(maschine.eprel_nummer) or finde_produkt_per_name(
        maschine.hersteller, maschine.modell
    )


def speichere_waschmaschine(maschine: EprelWaschmaschine) -> tuple[int, str]:
    """Speichert die Maschine und gibt (produkt_id, status) zurück.

    status: "neu", "aktualisiert" oder "schon_vorhanden"
    """
    # Herstellername so schreiben wie in unserer Tabelle hersteller
    maschine.hersteller = passender_herstellername(maschine.hersteller)
    zeile = maschine.als_produkt_zeile()

    produkt_id = _bereits_vorhanden(maschine)

    # Ganz neu
    if produkt_id is None:
        try:
            return lege_produkt_an(zeile), "neu"
        except APIError as fehler:
            # Eine zweite Auswahl desselben Treffers kann beim INSERT schneller gewesen sein.
            if fehler.code == "23505":
                produkt_id = _bereits_vorhanden(maschine)
                if produkt_id is not None:
                    return produkt_id, "schon_vorhanden"
            raise

    # Vorhanden: nur leere Spalten ergänzen. Hersteller und Modell bleiben, wie sie
    # sind, damit sich der Name eines Produkts nicht plötzlich ändert.
    neu = fuelle_leere_spalten(hole_produkt(produkt_id), zeile)
    if not neu:
        return produkt_id, "schon_vorhanden"
    aktualisiere_produkt(produkt_id, neu)
    return produkt_id, "aktualisiert"


def speichere_eprel_nummer(eprel_nummer: str) -> tuple[int, str, str, str]:
    """Holt eine Maschine über ihre EPREL-Nummer und speichert sie.

    Gibt (produkt_id, hersteller, modell, status) zurück. Wirft EprelFehler,
    wenn EPREL nicht antwortet. Das einzelne Modell braucht keinen Schlüssel.
    """
    maschine = EprelWaschmaschine.aus_eprel(eprel.hole_modell(eprel_nummer))
    produkt_id, status = speichere_waschmaschine(maschine)
    return produkt_id, maschine.hersteller, maschine.modell, status
