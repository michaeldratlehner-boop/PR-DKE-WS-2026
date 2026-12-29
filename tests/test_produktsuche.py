"""Offline: Datenbank und EPREL werden simuliert.

Prüft Produktsuche (Datenbank + EPREL), die Vergleichsfakten, das Anreichern
unvollständiger Produkte und den Cache des EPREL-Clients.
"""

import os
import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
for name in ("SUPABASE_URL", "SUPABASE_KEY", "SUPABASE_ANON_KEY", "GEMINI_API_KEY", "GEMINI_MODEL"):
    os.environ.setdefault(name, "test")

# Kein echter Supabase-Client: der Import soll keine Verbindung aufbauen.
supabase = ModuleType("supabase")
supabase.Client = object
supabase.create_client = Mock()
with patch.dict(sys.modules, {"supabase": supabase}):
    from app.schemas import ProduktfinderAnfrage
    from app.services import eprel_client, produkt_anreichern, produktsuche
    from app.services.eprel_waschmaschine import EprelWaschmaschine


def roh(nummer, modell):
    return {"eprelRegistrationNumber": nummer, "supplierOrTrademark": "Miele",
            "modelIdentifier": modell, "ratedCapacity": 8, "energyClass": "A",
            "dimensionHeight": 85}


LEER = {"id": 1, "hersteller": "Miele", "modell": "WK 770", "preis_eur": 999}


class ProduktsucheTests(unittest.TestCase):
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

    def test_filtersuche_laedt_weitere_seiten(self):
        unpassend = [dict(roh(i, f"X{i}"), energyClass="G") for i in range(100)]
        suche = Mock(side_effect=[unpassend, [roh(500, "PASST")]])
        with patch.object(produktsuche, "finde_produkte", return_value=[]), \
             patch.object(produktsuche, "hole_alle_produkte", return_value=[]), \
             patch.object(produktsuche.eprel, "suche", suche):
            a = produktsuche.suche_mit_filtern(ProduktfinderAnfrage(energieklasse="A"))
        self.assertEqual([p.modell for p in a.treffer_eprel], ["PASST"])
        self.assertEqual(suche.call_count, 2)

    def test_fakten_aus_der_datenbank(self):
        zeile = {"id": 1, "hersteller": "Miele", "modell": "WK 770", "ean": None,
                 "wasser_liter_zyklus": 48, "geraeusch_db": 72, "tiefe_cm": 64.3}
        p = produktsuche.antwort_aus_datenbank([zeile]).treffer[0]
        self.assertEqual((p.produkt_id, p.wasser_liter_zyklus, p.geraeusch_db, p.tiefe_cm), (1, 48, 72, 64.3))
        self.assertIsNone(p.preis_eur)

    def test_fakten_aus_eprel(self):
        neu = EprelWaschmaschine("222", "Bosch", "WGB", energie_kwh_100=49)
        bekannt = EprelWaschmaschine("111", "Bosch", "WGG", schleuder_upm=1400)
        with patch.object(produktsuche, "hole_eprel_nummern_in_db", return_value={"111": 7}):
            a, b = produktsuche.antwort_aus_eprel([neu, bekannt]).treffer
        self.assertEqual((a.produkt_id, a.eprel_nummer, a.energie_kwh_100), (None, "222", 49))
        self.assertEqual((b.produkt_id, b.schleuder_upm), (7, 1400))


class AnreichernTests(unittest.TestCase):
    def test_anreichern_fuellt_nur_leeres(self):
        produkt = dict(LEER, hoehe_cm=84)
        with patch.object(produkt_anreichern.eprel, "suche", return_value=[roh(7, "WK770")]), \
             patch.object(produkt_anreichern, "hole_eprel_nummern_in_db", return_value={}), \
             patch.object(produkt_anreichern, "aktualisiere_produkt") as schreiben:
            neu = produkt_anreichern.anreichere_produkt(produkt)
        self.assertEqual(neu, {"eprel_nummer": "7", "kapazitaet_kg": 8, "energieklasse": "A"})
        schreiben.assert_called_once_with(1, neu)

    def test_vorschau_schreibt_nichts(self):
        with patch.object(produkt_anreichern.eprel, "suche", return_value=[roh(7, "WK770")]), \
             patch.object(produkt_anreichern, "hole_eprel_nummern_in_db", return_value={}), \
             patch.object(produkt_anreichern, "aktualisiere_produkt") as schreiben:
            produkt_anreichern.anreichere_produkt(LEER, schreiben=False)
        schreiben.assert_not_called()

    def test_mehrdeutig_wird_nicht_uebernommen(self):
        with patch.object(produkt_anreichern.eprel, "suche", return_value=[roh(1, "WK770"), roh(2, "WK770")]):
            self.assertEqual(produkt_anreichern.anreichere_produkt(LEER), {})


class EprelClientTests(unittest.TestCase):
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

    def test_seite_wird_weitergegeben(self):
        client = eprel_client.EprelClient("test")
        antwort = Mock(status_code=200)
        antwort.json.return_value = {"hits": []}
        with patch.object(eprel_client.httpx, "get", return_value=antwort) as get:
            client.suche(seite=3)
        self.assertEqual(get.call_args.kwargs["params"]["_page"], 3)


if __name__ == "__main__":
    unittest.main()
