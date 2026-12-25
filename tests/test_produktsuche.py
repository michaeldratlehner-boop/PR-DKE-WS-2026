"""Offline: Datenbank und EPREL werden simuliert."""

import os
"""Prüft, dass die Produktsuche alle Fakten für den Vergleich mitliefert (ohne Datenbank)."""

import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
for name in ("SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_ANON_KEY", "GEMINI_API_KEY", "GEMINI_MODEL"):
    os.environ.setdefault(name, "test")
supabase = ModuleType("supabase")
supabase.Client = object
supabase.create_client = Mock()
with patch.dict(sys.modules, {"supabase": supabase}):
    from app.services import eprel_client, produkt_anreichern, produktsuche
    from app.schemas import ProduktfinderAnfrage


def roh(nummer, modell):
    return {"eprelRegistrationNumber": nummer, "supplierOrTrademark": "Miele",
            "modelIdentifier": modell, "ratedCapacity": 8, "energyClass": "A",
            "dimensionHeight": 85}

from app.services.eprel_waschmaschine import EprelWaschmaschine

LEER = {"id": 1, "hersteller": "Miele", "modell": "WK 770", "preis_eur": 999}

@pytest.fixture
def produktsuche():
    """produktsuche.py mit Attrappen statt echter Datenbank und EPREL."""
    db, client = ModuleType("app.db"), ModuleType("app.services.eprel_client")
    for name in ["finde_hersteller", "finde_produkte", "finde_produkte_per_text"]:
        setattr(db, name, Mock())
    db.hole_eprel_nummern_in_db = Mock(return_value={"111": 7})
    client.EprelFehler, client.eprel = Exception, Mock()
    name = "app.services.produktsuche"
    with patch.dict("sys.modules", {"app.db": db, "app.services.eprel_client": client}):
        sys.modules.pop(name, None)
        yield importlib.import_module(name)
        sys.modules.pop(name, None)

class Tests(unittest.TestCase):
    def test_beide_quellen_ohne_duplikate(self):
        with patch.object(produktsuche, "finde_produkte_per_text", return_value=[LEER]), \
             patch.object(produktsuche, "finde_hersteller", return_value="Miele"), \
             patch.object(produktsuche, "hole_alle_produkte", return_value=[LEER]), \
             patch.object(produktsuche.eprel, "suche", return_value=[roh(1, "WK770"), roh(2, "WWB")]):
            a = produktsuche.suche_mit_text("Miele W")
        self.assertEqual([p.modell for p in a.treffer], ["WK 770"])
        self.assertEqual([p.modell for p in a.treffer_eprel], ["WWB"])
        self.assertFalse(a.treffer[0].vollstaendig)

    def test_eprel_ausfall_behaelt_datenbanktreffer(self):
        with patch.object(produktsuche, "finde_produkte_per_text", return_value=[LEER]), \
             patch.object(produktsuche, "finde_hersteller", return_value="Miele"), \
             patch.object(produktsuche.eprel, "suche", side_effect=produktsuche.EprelFehler("x")):
            a = produktsuche.suche_mit_text("Miele W")
        self.assertEqual(len(a.treffer), 1)
        self.assertIsNotNone(a.meldung)
def test_fakten_aus_der_datenbank(produktsuche):
    zeile = {"id": 1, "hersteller": "Miele", "modell": "WK 770", "ean": None,
             "wasser_liter_zyklus": 48, "geraeusch_db": 72, "tiefe_cm": 64.3}
    p = produktsuche.antwort_aus_datenbank([zeile]).treffer[0]
    assert (p.produkt_id, p.wasser_liter_zyklus, p.geraeusch_db, p.tiefe_cm) == (1, 48, 72, 64.3)
    assert p.preis_eur is None

    def test_anreichern_fuellt_nur_leeres(self):
        produkt = dict(LEER, hoehe_cm=84)
        with patch.object(produkt_anreichern.eprel, "suche", return_value=[roh(7, "WK770")]), \
             patch.object(produkt_anreichern, "hole_eprel_nummern_in_db", return_value={}), \
             patch.object(produkt_anreichern, "aktualisiere_produkt") as schreiben:
            neu = produkt_anreichern.anreichere_produkt(produkt)
        self.assertEqual(neu, {"eprel_nummer": "7", "kapazitaet_kg": 8, "energieklasse": "A"})
        schreiben.assert_called_once_with(1, neu)

    def test_mehrdeutig_wird_nicht_uebernommen(self):
        with patch.object(produkt_anreichern.eprel, "suche", return_value=[roh(1, "WK770"), roh(2, "WK770")]):
            self.assertEqual(produkt_anreichern.anreichere_produkt(LEER), {})

    def test_filtersuche_laedt_weitere_seiten(self):
        unpassend = [dict(roh(i, f"X{i}"), energyClass="G") for i in range(100)]
        suche = Mock(side_effect=[unpassend, [roh(500, "PASST")]])
        with patch.object(produktsuche, "finde_produkte", return_value=[]), \
             patch.object(produktsuche, "hole_alle_produkte", return_value=[]), \
             patch.object(produktsuche.eprel, "suche", suche):
            a = produktsuche.suche_mit_filtern(ProduktfinderAnfrage(energieklasse="A"))
        self.assertEqual([p.modell for p in a.treffer_eprel], ["PASST"])
        self.assertEqual(suche.call_count, 2)

    def test_cache_laeuft_ab(self):
        client = eprel_client.EprelClient("test")
        antwort = Mock(status_code=200)
        antwort.json.return_value = {"hits": []}
        with patch.object(eprel_client.httpx, "get", return_value=antwort) as get:
            client.suche()
            client.suche()
            self.assertEqual(get.call_count, 1)
            with patch.object(eprel_client, "CACHE_DAUER_S", 0):
                client.suche()
            self.assertEqual(get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
def test_fakten_aus_eprel(produktsuche):
    neu = EprelWaschmaschine("222", "Bosch", "WGB", energie_kwh_100=49)
    bekannt = EprelWaschmaschine("111", "Bosch", "WGG", schleuder_upm=1400)
    a, b = produktsuche.antwort_aus_eprel([neu, bekannt]).treffer
    assert (a.produkt_id, a.eprel_nummer, a.energie_kwh_100) == (None, "222", 49)
    assert (b.produkt_id, b.schleuder_upm) == (7, 1400)
