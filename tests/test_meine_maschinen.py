"""Offline: Router "Meine Maschinen" mit simulierter Datenbank und simuliertem EPREL."""

import importlib.util
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "harness" / "app"


def laden(name, pfad):
    spec = importlib.util.spec_from_file_location(name, APP / pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


class EprelFehler(Exception):
    pass


ROH = {"eprelRegistrationNumber": 2789784, "supplierOrTrademark": "Miele", "modelIdentifier": "WK770Q"}
KOPF = {"Authorization": "Bearer gueltig"}


class MeineMaschinenTests(unittest.TestCase):
    def setUp(self):
        self.db = ModuleType("app.db")
        self.db.benutzer_aus_token = Mock(return_value=5)
        self.db.hole_maschinen = Mock(return_value=[])
        self.db.hole_produkt = Mock(return_value={"id": 12, "hersteller": "Miele", "modell": "WK 770"})
        self.db.verknuepfe_maschine = Mock(return_value=True)
        client = ModuleType("app.services.eprel_client")
        client.EprelFehler = EprelFehler
        client.eprel = Mock()
        client.eprel.hole_modell.return_value = ROH
        speichern = ModuleType("app.services.eprel_speichern")
        speichern.speichere_waschmaschine = Mock(return_value=(12, "neu"))
        self.client_modul, self.speichern = client, speichern
        app = ModuleType("app"); app.__path__ = []
        services = ModuleType("app.services"); services.__path__ = []
        module = {"app": app, "app.db": self.db, "app.services": services,
                  "app.services.eprel_client": client, "app.services.eprel_speichern": speichern}
        with patch.dict("sys.modules", module):
            module["app.schemas"] = laden("app.schemas", "schemas.py")
            module["app.services.eprel_waschmaschine"] = laden(
                "app.services.eprel_waschmaschine", "services/eprel_waschmaschine.py")
            module["app.auth"] = laden("app.auth", "auth.py")
            with patch.dict("sys.modules", module):
                router = laden("app.routers.meine_maschinen", "routers/meine_maschinen.py")
        api = FastAPI()
        api.include_router(router.router)
        self.http = TestClient(api)

    def test_ohne_token_401(self):
        self.assertEqual(self.http.get("/meine-maschinen").status_code, 401)
        self.assertEqual(self.http.post("/meine-maschinen", json={"produkt_id": 12}).status_code, 401)
        self.db.verknuepfe_maschine.assert_not_called()

    def test_ungueltiges_token_401(self):
        self.db.benutzer_aus_token.side_effect = ValueError("abgelaufen")
        r = self.http.post("/meine-maschinen", json={"produkt_id": 12}, headers=KOPF)
        self.assertEqual(r.status_code, 401)
        self.db.verknuepfe_maschine.assert_not_called()

    def test_datenbanktreffer_wird_nur_verknuepft(self):
        r = self.http.post("/meine-maschinen", json={"produkt_id": 12}, headers=KOPF)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "hinzugefuegt")
        self.db.verknuepfe_maschine.assert_called_once_with(5, 12)
        self.speichern.speichere_waschmaschine.assert_not_called()

    def test_doppeltes_hinzufuegen(self):
        self.db.verknuepfe_maschine.return_value = False
        r = self.http.post("/meine-maschinen", json={"produkt_id": 12}, headers=KOPF)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "schon_im_konto")

    def test_eprel_treffer_erst_katalog_dann_konto(self):
        r = self.http.post("/meine-maschinen", json={"eprel_nummer": "2789784"}, headers=KOPF)
        self.assertEqual(r.status_code, 200)
        self.client_modul.eprel.hole_modell.assert_called_once_with("2789784")
        self.speichern.speichere_waschmaschine.assert_called_once()
        self.db.verknuepfe_maschine.assert_called_once_with(5, 12)

    def test_unbekannte_eprel_nummer_404(self):
        self.client_modul.eprel.hole_modell.side_effect = EprelFehler("Dieses Modell gibt es in EPREL nicht.")
        r = self.http.post("/meine-maschinen", json={"eprel_nummer": "1"}, headers=KOPF)
        self.assertEqual(r.status_code, 404)
        self.db.verknuepfe_maschine.assert_not_called()

    def test_unbekannte_produkt_id_404(self):
        self.db.hole_produkt.return_value = None
        r = self.http.post("/meine-maschinen", json={"produkt_id": 999}, headers=KOPF)
        self.assertEqual(r.status_code, 404)
        self.db.verknuepfe_maschine.assert_not_called()

    def test_genau_eine_angabe_erforderlich(self):
        for body in ({}, {"produkt_id": 1, "eprel_nummer": "2"}, {"produkt_id": 0}, {"eprel_nummer": "abc"}):
            with self.subTest(body=body):
                r = self.http.post("/meine-maschinen", json=body, headers=KOPF)
                self.assertEqual(r.status_code, 422)

    def test_datenbankfehler_503_ohne_details(self):
        self.db.verknuepfe_maschine.side_effect = RuntimeError("geheime Details")
        with self.assertLogs("app.routers.meine_maschinen", level="ERROR"):
            r = self.http.post("/meine-maschinen", json={"produkt_id": 12}, headers=KOPF)
        self.assertEqual(r.status_code, 503)
        self.assertNotIn("geheime", r.text)

    def test_liste(self):
        self.db.hole_maschinen.return_value = [
            {"produkt_id": 12, "hersteller": "Miele", "modell": "WK 770", "hat_anleitung": False}]
        r = self.http.get("/meine-maschinen", headers=KOPF)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()[0]["hat_anleitung"], False)
        self.db.hole_maschinen.assert_called_once_with(5)


if __name__ == "__main__":
    unittest.main()
