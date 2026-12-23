"""Prüft die Anleitungssuche ohne Internet und ohne Datenbank."""

import importlib
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

import httpx
import pytest

# Das Backend wird normalerweise mit --app-dir harness gestartet.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
from app.services import anleitungssuche as suche


def passt(modell, *seiten):
    """Tut so, als hätte die PDF genau diese Seitentexte."""
    pdf = SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda text=text: text) for text in seiten])
    with patch.object(suche, "PdfReader", return_value=pdf):
        return suche.ist_passende_anleitung(b"%PDF", modell)


def test_passende_anleitungen():
    assert passt("WGG244ZR10", "Waschmaschine WGG244ZR10 [de] Gebrauchs- und Montageanleitung")
    assert passt("WK 770 Q WPS", "Bedienungsanleitung WK770Q WPS")
    # Miele: anderes Wort, und das Modell steht erst auf der letzten Seite
    assert passt("WWE380", "Gebrauchsanweisung Waschmaschine", "Inhalt", "WWE 380 WPS")


def test_falsche_dokumente():
    assert not passt("WGG244ZR10", "Gebrauchsanleitung WGG244ZR10A")        # anderes Modell
    assert not passt("WGG244ZR10", "WGG244ZR10 Instruction manual")         # nicht deutsch
    assert not passt("WGG244ZR10", "Produktdatenblatt WGG244ZR10")          # Datenblatt
    assert not passt("WW90T534AAW", "Bedienungsanleitung REPARATUR WW90T534AAW")   # für Techniker


@pytest.mark.parametrize(("modell", "kurz"), [
    ("LR956P16C 914501223", "LR956P16C"),
    ("WK 770 Q WPS", "WK 770 Q WPS"),
    ("H3W 414BL9H-S", "H3W 414BL9H-S"),
])
def test_kurzer_modellname(modell, kurz):
    assert suche.kurzer_modellname(modell) == kurz


@pytest.mark.parametrize(("link", "erlaubt"), [
    ("https://media.miele.com/a.pdf", True),
    ("http://media.miele.com/a.pdf", False),
    ("https://fremd.de/miele.com.pdf", False),
    ("https://boesemiele.com/a.pdf", False),
])
def test_nur_herstellerseiten(link, erlaubt):
    assert suche.ist_erlaubte_seite(link) is erlaubt


def test_websuche_nur_wenn_hersteller_nichts_hat():
    with (patch.object(suche, "links_von_produktseite", return_value=["blatt", "anleitung"]),
          patch.object(suche, "links_aus_websuche") as websuche,
          patch.object(suche, "lade_pdf", side_effect=[b"Blatt", b"PDF"]),
          patch.object(suche, "ist_passende_anleitung", side_effect=[False, True])):
        assert suche.finde_anleitung("Bosch", "WGG244ZR10") == ("anleitung", b"PDF")
    websuche.assert_not_called()


def test_samsung_platzhalter():
    assert suche.modell_kommt_vor("WW90T534AAW", "Benutzerhandbuch WW9*T******(*)/WW8*T******(*)")
    assert not suche.modell_kommt_vor("WW90T534AAW", "Benutzerhandbuch WW9*D*******")


@pytest.mark.parametrize(("ziel", "ergebnis"), [
    ("https://downloadcenter.samsung.com/a.pdf", b"%PDF"),
    ("https://fremd.de/a.pdf", None),
])
def test_weiterleitung_nur_auf_erlaubte_seiten(ziel, ergebnis):
    antworten = [httpx.Response(302, headers={"location": ziel}), httpx.Response(200, content=b"%PDF")]
    with patch.object(suche.httpx, "get", side_effect=antworten):
        assert suche.lade_pdf("https://org.downloadcenter.samsung.com/a.pdf") == ergebnis


def test_websuche_oeffnet_nur_die_seite_zum_modell():
    treffer = ["https://fremd.de/ww90.pdf", "https://www.samsung.com/de/support/",
               "https://www.samsung.com/de/support/model/WW90T534AAW/S2/"]
    with (patch.object(suche, "websuche", return_value=treffer),
          patch.object(suche, "pdf_links_auf_seite", return_value=["https://samsung.com/a.pdf"]) as seite):
        assert suche.links_aus_websuche("Samsung", "WW90T534AAW") == ["https://samsung.com/a.pdf"]
    seite.assert_called_once_with(treffer[2])


def test_link_zur_herstellerseite():
    assert "lg.com" in suche.anleitungsseite("LG Electronics")
    assert suche.anleitungsseite("Unbekannt") is None


def test_websuche_versucht_es_zweimal():
    with patch.object(suche, "DDGS") as web, patch.object(suche.time, "sleep"):
        web.return_value.text.side_effect = [suche.DDGSException("leer"), [{"href": "https://miele.de/a.pdf"}]]
        assert suche.websuche("Miele WWE380") == ["https://miele.de/a.pdf"]


@pytest.fixture
def dienst():
    """anleitung_speichern.py mit Attrappen statt echter Datenbank."""
    db, einlesen = ModuleType("app.db"), ModuleType("app.einlesen")
    db.hole_lesbare_anleitung = Mock(return_value=None)
    db.hole_waschmaschine = Mock(return_value={"id": 7, "hersteller": "Miele", "modell": "WK 770"})
    einlesen.anleitung_einlesen = Mock()
    einlesen.embeddings_fuer_produkt = Mock()
    name = "app.services.anleitung_speichern"
    with patch.dict("sys.modules", {"app.db": db, "app.einlesen": einlesen}):
        sys.modules.pop(name, None)
        yield importlib.import_module(name)
        sys.modules.pop(name, None)


def test_neue_anleitung_wird_mit_embeddings_gespeichert(dienst):
    with patch.object(dienst, "finde_anleitung", return_value=("https://miele.de/a.pdf", b"PDF")):
        dienst.speichere_anleitung_im_hintergrund(7)
    dienst.anleitung_einlesen.assert_called_once_with(
        "Bedienungsanleitung_WK_770.pdf", b"PDF", "Miele", "WK 770",
        produkt_id=7, url="https://miele.de/a.pdf")
    dienst.embeddings_fuer_produkt.assert_called_once_with(7)


def test_vorhandene_anleitung_wird_nicht_neu_gesucht(dienst):
    dienst.hole_lesbare_anleitung.return_value = {"id": 1}
    with patch.object(dienst, "finde_anleitung") as finden:
        assert dienst.speichere_anleitung(7) == "schon_vorhanden"
    finden.assert_not_called()


def test_nichts_gefunden(dienst):
    with patch.object(dienst, "finde_anleitung", return_value=None):
        assert dienst.speichere_anleitung(7) == "nicht_gefunden"
    dienst.anleitung_einlesen.assert_not_called()
