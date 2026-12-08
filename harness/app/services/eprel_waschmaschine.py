"""Eine Waschmaschine aus EPREL, übersetzt in unsere Begriffe.

EPREL liefert pro Maschine rund 80 Felder mit englischen Namen. Diese Klasse
nimmt nur die, die wir in der Tabelle produkt brauchen, und gibt ihnen
unsere deutschen Spaltennamen.
"""

from dataclasses import asdict, dataclass

# Welches EPREL-Feld landet in welcher Spalte von produkt?
#   unsere Spalte          EPREL-Feld
FELDER = {
    "kapazitaet_kg":       "ratedCapacity",
    "energieklasse":       "energyClass",
    "energie_kwh_100":     "energyConsPer100Cycle",
    "wasser_liter_zyklus": "waterCons",
    "schleuder_upm":       "spinSpeedRated",
    "schleuderklasse":     "spinClass",
    "geraeuschklasse":     "noiseClass",
    "geraeusch_db":        "noise",
    "eco_dauer_min":       "programmeDurationRated",
    "breite_cm":           "dimensionWidth",
    "hoehe_cm":            "dimensionHeight",
    "tiefe_cm":            "dimensionDepth",
}


@dataclass
class EprelWaschmaschine:
    """Die Werte einer Waschmaschine, die wir aus EPREL übernehmen."""

    eprel_nummer: str
    hersteller: str
    modell: str
    kapazitaet_kg: float | None = None
    energieklasse: str | None = None
    energie_kwh_100: float | None = None
    wasser_liter_zyklus: float | None = None
    schleuder_upm: int | None = None
    schleuderklasse: str | None = None
    geraeuschklasse: str | None = None
    geraeusch_db: int | None = None
    eco_dauer_min: int | None = None
    breite_cm: float | None = None
    hoehe_cm: float | None = None
    tiefe_cm: float | None = None

    @classmethod
    def aus_eprel(cls, daten: dict) -> "EprelWaschmaschine":
        """Baut eine Waschmaschine aus der Rohantwort von EPREL."""
        werte = {spalte: daten.get(eprel_feld) for spalte, eprel_feld in FELDER.items()}
        return cls(
            eprel_nummer=str(daten["eprelRegistrationNumber"]),
            hersteller=daten["supplierOrTrademark"].strip(),
            modell=daten["modelIdentifier"].strip(),
            **werte,
        )

    def als_produkt_zeile(self) -> dict:
        """Die Werte als Zeile für die Tabelle produkt.

        Leere Werte lassen wir weg, damit beim Aktualisieren nichts
        Vorhandenes mit "leer" überschrieben wird (z.B. ein Preis).
        """
        return {spalte: wert for spalte, wert in asdict(self).items() if wert is not None}
