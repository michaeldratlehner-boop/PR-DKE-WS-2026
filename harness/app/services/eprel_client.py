"""Verbindung zur EU-Datenbank EPREL (Energielabels).

EPREL kennt fast jede Waschmaschine, die in der EU verkauft wird, mit den
Werten vom Energielabel: Energieklasse, Kapazität, Maße, Verbrauch usw.

Regeln aus unserem EPREL-Schlüssel-PDF:
- Der Schlüssel darf nur bei Abfragen verwendet werden, die MEHRERE Modelle
  liefern (die Suche). Ein einzelnes Modell holen wir ohne Schlüssel.
- Der Schlüssel kommt in den Header "X-API-KEY" und nur vom Server aus.
- Höchstens 5 Anfragen pro Sekunde.
- Ergebnisse zwischenspeichern (Cache), um weniger Anfragen zu brauchen.
"""

import threading
import time

import httpx

from app.config import settings

ADRESSE = "https://eprel.ec.europa.eu/api/products/washingmachines2019"

# 5 Anfragen pro Sekunde erlaubt -> mindestens 0,25 s Abstand, mit etwas Puffer
MINDESTABSTAND_S = 0.25

# so lange gilt eine gespeicherte Antwort
CACHE_DAUER_S = 60 * 60
# jede Produktsuche fragt EPREL, daher nicht lange warten
TIMEOUT_S = 5


class EprelFehler(Exception):
    """EPREL ist nicht erreichbar oder hat mit einem Fehler geantwortet."""


class EprelClient:
    """Sucht und holt Waschmaschinen aus EPREL."""

    def __init__(self, api_schluessel: str | None):
        self.api_schluessel = api_schluessel
        # Cache: gleiche Anfrage -> gespeicherte Antwort, statt EPREL erneut zu fragen
        self._cache: dict[str, tuple[float, object]] = {}
        # FastAPI bearbeitet Anfragen parallel, das Limit gilt für alle zusammen
        self._sperre = threading.Lock()
        self._letzte_anfrage = 0.0

    def suche(self, hersteller: str = "", modell: str = "", anzahl: int = 10, seite: int = 1) -> list[dict]:
        """Sucht Waschmaschinen. Gibt die Rohdaten von EPREL zurück.

        Das Modell wird nach Wortanfang gesucht: "WAN2812" findet auch "WAN28127".
        """
        if not self.api_schluessel:
            raise EprelFehler("Kein EPREL-Schlüssel in der .env (EPREL_API_KEY).")

        parameter = {"_page": seite, "_limit": anzahl}
        if hersteller:
            parameter["supplierOrTrademark"] = hersteller
        if modell:
            parameter["modelIdentifier"] = modell

        antwort = self._anfrage(ADRESSE, parameter, mit_schluessel=True)
        return antwort["hits"]

    def hole_modell(self, eprel_nummer: str) -> dict:
        """Holt ein einzelnes Modell über seine EPREL-Nummer (ohne Schlüssel)."""
        return self._anfrage(f"{ADRESSE}/{eprel_nummer}", {}, mit_schluessel=False)

    def _anfrage(self, adresse: str, parameter: dict, mit_schluessel: bool):
        """Schickt eine Anfrage an EPREL, mit Cache und Mindestabstand."""
        cache_schluessel = f"{adresse}?{sorted(parameter.items())}"
        gespeichert = self._cache.get(cache_schluessel)
        if gespeichert and time.monotonic() - gespeichert[0] < CACHE_DAUER_S:
            return gespeichert[1]

        self._kurz_warten()

        kopfzeilen = {"X-API-KEY": self.api_schluessel} if mit_schluessel else {}
        try:
            antwort = httpx.get(adresse, params=parameter, headers=kopfzeilen, timeout=TIMEOUT_S)
        except httpx.HTTPError as fehler:
            raise EprelFehler("EPREL ist nicht erreichbar.") from fehler

        if antwort.status_code == 404:
            raise EprelFehler("Dieses Modell gibt es in EPREL nicht.")
        if antwort.status_code != 200:
            raise EprelFehler(f"EPREL hat mit Fehler {antwort.status_code} geantwortet.")

        daten = antwort.json()
        self._cache[cache_schluessel] = (time.monotonic(), daten)
        return daten

    def _kurz_warten(self) -> None:
        """Wartet, falls die letzte Anfrage zu kurz her ist (Limit: 5 pro Sekunde)."""
        with self._sperre:
            vergangen = time.monotonic() - self._letzte_anfrage
            if vergangen < MINDESTABSTAND_S:
                time.sleep(MINDESTABSTAND_S - vergangen)
            self._letzte_anfrage = time.monotonic()


# Ein gemeinsamer Client für die ganze Anwendung, damit der Cache erhalten bleibt
eprel = EprelClient(settings.eprel_api_key)
