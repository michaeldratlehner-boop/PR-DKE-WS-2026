"""Die Suche im Produktfinder: erst unsere Datenbank, dann EPREL.

Zwei Suchwege, beide mit derselben Regel:
1. Suche über die Auswahlfelder (Hersteller, Energieklasse, Kapazität, ...)
2. Freie Suche über ein Textfeld, z.B. "Miele WK 770"

Findet unsere Datenbank etwas, zeigen wir das. Nur wenn sie nichts findet,
fragen wir die EU-Datenbank EPREL. Treffer aus EPREL kann der Nutzer dann
mit einem Klick bei uns speichern (siehe eprel_speichern.py).
"""

import logging

from app.db import finde_hersteller, finde_produkte, finde_produkte_per_text, hole_eprel_nummern_in_db
from app.schemas import Produkt, ProduktfinderAnfrage, ProduktfinderAntwort
from app.services.eprel_client import EprelFehler, eprel
from app.services.eprel_waschmaschine import EprelWaschmaschine

logger = logging.getLogger(__name__)

# so viele Karten zeigen wir höchstens an
ANZAHL_TREFFER = 6
# so viele Maschinen holen wir aus EPREL, um sie danach selbst zu filtern (mehr geht nicht)
EPREL_MAXIMUM = 100
ENERGIEKLASSEN = "ABCDEFG"


# --- die zwei Suchwege ----------------------------------------------------

def suche_mit_filtern(filter: ProduktfinderAnfrage) -> ProduktfinderAntwort:
    """Suche über die Auswahlfelder."""
    zeilen = finde_produkte(**filter.model_dump(), limit=ANZAHL_TREFFER)
    if zeilen:
        return antwort_aus_datenbank(zeilen)

    # Nichts gefunden -> EPREL. EPREL kann nur nach Hersteller filtern,
    # den Rest (Energieklasse, Kapazität, Höhe) filtern wir selbst.
    try:
        rohdaten = eprel.suche(hersteller=filter.hersteller or "", anzahl=EPREL_MAXIMUM)
    except EprelFehler as fehler:
        return antwort_ohne_eprel(fehler)

    maschinen = [EprelWaschmaschine.aus_eprel(daten) for daten in rohdaten]
    passende = [m for m in maschinen if passt_zu_filtern(m, filter)]
    passende.sort(key=sortierung)

    meldung = None
    if filter.bauart:
        meldung = "Die EU-Datenbank kennt keine Bauart, dieser Filter wurde nicht berücksichtigt."
    return antwort_aus_eprel(passende[:ANZAHL_TREFFER], meldung)


def suche_mit_text(suchtext: str) -> ProduktfinderAntwort:
    """Freie Suche, z.B. "Miele WK 770" oder nur "WAN28127"."""
    zeilen = finde_produkte_per_text(suchtext, limit=ANZAHL_TREFFER)
    if zeilen:
        return antwort_aus_datenbank(zeilen)

    # Nichts gefunden -> EPREL
    hersteller, modell = teile_suchtext(suchtext)
    try:
        rohdaten = eprel.suche(hersteller=hersteller, modell=modell, anzahl=ANZAHL_TREFFER)
    except EprelFehler as fehler:
        return antwort_ohne_eprel(fehler)

    maschinen = [EprelWaschmaschine.aus_eprel(daten) for daten in rohdaten]
    return antwort_aus_eprel(maschinen)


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


def antwort_aus_datenbank(zeilen: list[dict]) -> ProduktfinderAntwort:
    """Macht aus Zeilen der Tabelle produkt die Karten fürs Frontend."""
    treffer = [
        Produkt(
            produkt_id=z["id"],
            eprel_nummer=z.get("eprel_nummer"),
            hersteller=z["hersteller"],
            modell=z["modell"],
            bauart=z.get("bauart"),
            kapazitaet_kg=z.get("kapazitaet_kg"),
            energieklasse=z.get("energieklasse"),
            hoehe_cm=z.get("hoehe_cm"),
            preis_eur=z.get("preis_eur"),
        )
        for z in zeilen
    ]
    return ProduktfinderAntwort(treffer=treffer, quelle="datenbank")


def antwort_aus_eprel(maschinen: list[EprelWaschmaschine], meldung: str | None = None) -> ProduktfinderAntwort:
    """Macht aus EPREL-Maschinen die Karten fürs Frontend.

    Maschinen, die schon bei uns gespeichert sind, bekommen ihre produkt_id,
    damit im Frontend kein Speichern-Knopf mehr erscheint.
    """
    schon_da = hole_eprel_nummern_in_db([m.eprel_nummer for m in maschinen])
    treffer = [
        Produkt(
            produkt_id=schon_da.get(m.eprel_nummer),
            eprel_nummer=m.eprel_nummer,
            hersteller=m.hersteller,
            modell=m.modell,
            kapazitaet_kg=m.kapazitaet_kg,
            energieklasse=m.energieklasse,
            hoehe_cm=m.hoehe_cm,
        )
        for m in maschinen
    ]
    return ProduktfinderAntwort(treffer=treffer, quelle="eprel", meldung=meldung)


def antwort_ohne_eprel(fehler: EprelFehler) -> ProduktfinderAntwort:
    """Datenbank leer und EPREL nicht erreichbar: leere Liste mit Hinweis."""
    logger.warning("EPREL-Suche fehlgeschlagen: %s", fehler)
    return ProduktfinderAntwort(
        treffer=[],
        quelle="datenbank",
        meldung="Die EU-Datenbank ist gerade nicht erreichbar, es wurde nur bei uns gesucht.",
    )
