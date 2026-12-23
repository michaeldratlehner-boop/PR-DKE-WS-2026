"""Prüft, dass die Produktsuche alle Fakten für den Vergleich mitliefert (ohne Datenbank)."""

import importlib
import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
from app.services.eprel_waschmaschine import EprelWaschmaschine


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


def test_fakten_aus_der_datenbank(produktsuche):
    zeile = {"id": 1, "hersteller": "Miele", "modell": "WK 770", "ean": None,
             "wasser_liter_zyklus": 48, "geraeusch_db": 72, "tiefe_cm": 64.3}
    p = produktsuche.antwort_aus_datenbank([zeile]).treffer[0]
    assert (p.produkt_id, p.wasser_liter_zyklus, p.geraeusch_db, p.tiefe_cm) == (1, 48, 72, 64.3)
    assert p.preis_eur is None


def test_fakten_aus_eprel(produktsuche):
    neu = EprelWaschmaschine("222", "Bosch", "WGB", energie_kwh_100=49)
    bekannt = EprelWaschmaschine("111", "Bosch", "WGG", schleuder_upm=1400)
    a, b = produktsuche.antwort_aus_eprel([neu, bekannt]).treffer
    assert (a.produkt_id, a.eprel_nummer, a.energie_kwh_100) == (None, "222", 49)
    assert (b.produkt_id, b.schleuder_upm) == (7, 1400)
