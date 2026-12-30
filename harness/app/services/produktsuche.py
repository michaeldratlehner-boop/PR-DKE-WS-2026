"""Die Suche im Produktfinder: immer unsere Datenbank UND EPREL.

Die Treffer aus EPREL stehen in einer eigenen Liste. Maschinen, die schon oben
aus der Datenbank gezeigt werden, kommen dort nicht noch einmal vor.
"""

import logging
from dataclasses import asdict

from app.db import (
    finde_hersteller, finde_produkte, finde_produkte_per_text,
    hole_alle_produkte, hole_eprel_nummern_in_db, ist_vollstaendig, vereinfache,
)
from app.schemas import Produkt, ProduktfinderAnfrage, ProduktfinderAntwort
from app.services.eprel_client import EprelFehler, eprel
from app.services.eprel_waschmaschine import EprelWaschmaschine

logger = logging.getLogger(__name__)

# so viele Karten zeigen wir höchstens an
ANZAHL_TREFFER = 6
# so viele Maschinen holen wir aus EPREL, um sie danach selbst zu filtern (mehr geht nicht)
EPREL_MAXIMUM = 100
# bei Filtersuchen höchstens so viele Seiten nachladen
EPREL_SEITEN = 5
ENERGIEKLASSEN = "ABCDEFG"


# --- die zwei Suchwege ----------------------------------------------------
def suche_mit_filtern(filter: ProduktfinderAnfrage) -> ProduktfinderAntwort:
    """Suche über die Auswahlfelder."""
    zeilen = finde_produkte(**filter.model_dump(), limit=ANZAHL_TREFFER)

    # EPREL kann nur nach Hersteller filtern, den Rest filtern wir selbst.
    # Seiten nachladen, bis genug passt (auch nach Abzug der Duplikate).
    passende = []
    for seite in range(1, EPREL_SEITEN + 1):
        try:
            rohdaten = eprel.suche(hersteller=filter.hersteller or "", anzahl=EPREL_MAXIMUM, seite=seite)
        except EprelFehler as fehler:
            if seite == 1:
                return baue_antwort(zeilen, fehler=fehler)
            logger.warning("EPREL-Seite %s fehlgeschlagen: %s", seite, fehler)
            break

        maschinen = [EprelWaschmaschine.aus_eprel(daten) for daten in rohdaten]
        passende += [m for m in maschinen if passt_zu_filtern(m, filter)]
        neue = [m for m in passende if not any(ist_gleiche_maschine(z, m) for z in zeilen)]
        if len(neue) >= ANZAHL_TREFFER or len(rohdaten) < EPREL_MAXIMUM:
            break

    passende.sort(key=sortierung)

    meldung = None
    if filter.bauart:
        meldung = "Die EU-Datenbank kennt keine Bauart, dort wurde dieser Filter nicht berücksichtigt."
    return baue_antwort(zeilen, passende, meldung)


def suche_mit_text(suchtext: str) -> ProduktfinderAntwort:
    """Freie Suche, z.B. "Miele WK 770" oder nur "WAN28127"."""
    zeilen = finde_produkte_per_text(suchtext, limit=ANZAHL_TREFFER)
    hersteller, modell = teile_suchtext(suchtext)
    try:
        # doppelt so viele holen, weil Duplikate noch wegfallen
        rohdaten = eprel.suche(hersteller=hersteller, modell=modell, anzahl=2 * ANZAHL_TREFFER)
    except EprelFehler as fehler:
        return baue_antwort(zeilen, fehler=fehler)

    return baue_antwort(zeilen, [EprelWaschmaschine.aus_eprel(daten) for daten in rohdaten])


# --- kleine Hilfsfunktionen -----------------------------------------------
def passt_zu_filtern(maschine: EprelWaschmaschine, filter: ProduktfinderAnfrage) -> bool:
    """Gleiche Regeln wie in unserer Datenbank (siehe finde_produkte in db.py)."""
    # Energieklasse: "mindestens C" heißt A, B oder C
    if filter.energieklasse:
        if maschine.energieklasse not in ENERGIEKLASSEN[: ENERGIEKLASSEN.index(filter.energieklasse) + 1]:
            return False
    # Kapazität: mindestens so viel
    if filter.kapazitaet_kg_min is not None:
        if maschine.kapazitaet_kg is None or maschine.kapazitaet_kg < filter.kapazitaet_kg_min:
            return False
    # Höhe: höchstens so hoch
    if filter.hoehe_cm_max is not None:
        if maschine.hoehe_cm is None or maschine.hoehe_cm > filter.hoehe_cm_max:
            return False
    return True


def sortierung(maschine: EprelWaschmaschine) -> tuple:
    """Beste zuerst: Energieklasse A vor B, dann weniger Stromverbrauch."""
    klasse = maschine.energieklasse or "Z"   # ohne Klasse ganz nach hinten
    verbrauch = maschine.energie_kwh_100 or 9999
    return klasse, verbrauch


def teile_suchtext(suchtext: str) -> tuple[str, str]:
    """Trennt "Miele WK 770" in Hersteller "Miele" und Modell "WK 770".

    Ist das erste Wort kein bekannter Hersteller, gilt alles als Modell.
    """
    woerter = suchtext.split()
    hersteller = finde_hersteller(woerter[0])
    if hersteller:
        return hersteller, " ".join(woerter[1:])
    return "", suchtext


def ist_gleiche_maschine(zeile: dict, maschine: EprelWaschmaschine) -> bool:
    """Gleiche EPREL-Nummer oder gleicher Name ("LG" passt auch zu "LG Electronics")."""
    if zeile.get("eprel_nummer") == maschine.eprel_nummer:
        return True
    a, b = vereinfache(zeile["hersteller"]), vereinfache(maschine.hersteller)
    return (a.startswith(b) or b.startswith(a)) and vereinfache(zeile["modell"]) == vereinfache(maschine.modell)


# --- Antworten bauen ------------------------------------------------------

def karte_aus_zeile(zeile: dict) -> Produkt:
    """Eine Zeile aus der Tabelle produkt als Karte fürs Frontend.

    **zeile übergibt alle Spalten auf einmal. Produkt nimmt davon nur die Felder,
    die in schemas.py stehen, der Rest (z.B. "id", "ean") wird ignoriert.
    """
    return Produkt(produkt_id=zeile["id"], vollstaendig=ist_vollstaendig(zeile), **zeile)


def antwort_aus_datenbank(zeilen: list[dict]) -> ProduktfinderAntwort:
    """Macht aus Zeilen der Tabelle produkt die Karten fürs Frontend."""
    return ProduktfinderAntwort(treffer=[karte_aus_zeile(z) for z in zeilen], quelle="datenbank")


def antwort_aus_eprel(maschinen: list[EprelWaschmaschine], meldung: str | None = None) -> ProduktfinderAntwort:
    """Karten für EPREL-Maschinen. Ist eine schon gespeichert, bekommt sie ihre produkt_id."""
    schon_da = hole_eprel_nummern_in_db([m.eprel_nummer for m in maschinen])
    treffer = [Produkt(**{**asdict(m), "produkt_id": schon_da.get(m.eprel_nummer)}) for m in maschinen]
    return ProduktfinderAntwort(treffer=treffer, quelle="eprel", meldung=meldung)


def karten_aus_eprel(maschinen: list[EprelWaschmaschine], gezeigt: list[dict]) -> list[Produkt]:
    """Karten für alle EPREL-Maschinen, die nicht schon oben stehen.

    Ein unvollständiges Produkt aus der Datenbank bekommt keine produkt_id,
    damit sein Eintrag beim Hinzufügen aus EPREL ergänzt wird.
    """
    neue = [m for m in maschinen if not any(ist_gleiche_maschine(z, m) for z in gezeigt)]
    if not neue:
        return []
    alle = hole_alle_produkte()
    karten = []
    for m in neue[:ANZAHL_TREFFER]:
        zeile = next((z for z in alle if ist_gleiche_maschine(z, m)), None)
        produkt_id = zeile["id"] if zeile and ist_vollstaendig(zeile) else None
        karten.append(Produkt(**{**asdict(m), "produkt_id": produkt_id}))
    return karten


def baue_antwort(zeilen, maschinen=(), meldung=None, fehler=None) -> ProduktfinderAntwort:
    """Fasst Datenbank- und EPREL-Treffer zur Antwort für das Frontend zusammen."""
    quelle = "datenbank" if zeilen or fehler else "eprel"
    if fehler:
        logger.warning("EPREL-Suche fehlgeschlagen: %s", fehler)
        meldung = "Die EU-Datenbank ist gerade nicht erreichbar, es wurde nur bei uns gesucht."
    return ProduktfinderAntwort(
        treffer=[karte_aus_zeile(z) for z in zeilen],
        treffer_eprel=karten_aus_eprel(list(maschinen), zeilen),
        quelle=quelle,
        meldung=meldung,
    )