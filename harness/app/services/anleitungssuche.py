"""Sucht die Bedienungsanleitung (PDF) zu einer Waschmaschine im Internet.

EPREL liefert nur die Werte vom Energielabel, aber keine Anleitungen.
Deshalb suchen wir die PDF selbst, in drei Schritten:

1. Links sammeln:  bei Bosch, Siemens, Neff und Constructa von der Produktseite,
                   bei allen anderen über eine Websuche
2. Herunterladen:  nur von Seiten, die in ERLAUBTE_SEITEN stehen
3. Prüfen:         Ist es eine deutsche Anleitung und steht unser Modell drin?

Die erste PDF, die alle Prüfungen besteht, nehmen wir.
"""

import io
import logging
import re
import time
from fnmatch import fnmatch
from html import unescape

import httpx
from ddgs import DDGS
from ddgs.exceptions import DDGSException
from pypdf import PdfReader

from app.schemas import MAX_PDF_BYTES

logger = logging.getLogger(__name__)

# Hier steht die Modellnummer direkt in der Adresse der Produktseite
PRODUKTSEITEN = {
    "bosch": "https://www.bosch-home.com/de/de/product/",
    "siemens": "https://www.siemens-home.bsh-group.com/de/de/product/",
    "neff": "https://www.neff-home.com/de/de/product/",
    "constructa": "https://www.constructa.com/de/de/product/",
}

# Hier findet der Nutzer die Anleitung selbst, wenn unsere Suche nichts findet
ANLEITUNGSSEITEN = {
    "aeg": "https://www.aeg.de/support/user-manuals/",
    "bauknecht": "https://www.bauknecht.de/kundencenter/bedienungsanleitungen",
    "beko": "https://www.beko.com/de-de/service/produktunterlagen",
    "bosch": "https://www.bosch-home.com/de/de/find-manuals",
    "constructa": "https://www.constructa.com/de/de/find-manuals",
    "electrolux": "https://www.electrolux.de/support/user-manuals/",
    "gorenje": "https://de.gorenje.com/hilfe-und-support/bedienungsanleitungen",
    "haier": "https://www.haier-europe.com/de_DE/kundendienst/bedienungsanleitungen/",
    "lg": "https://www.lg.com/de/support/produkt-hilfe/handbuecher/",
    "miele": "https://www.miele.de/e/manual-finder",
    "neff": "https://www.neff-home.com/de/de/find-manuals",
    "privileg": "https://www.privileg.de/service/bedienungsanleitungen",
    "samsung": "https://www.samsung.com/de/support/user-manuals-and-guide/",
    "siemens": "https://www.siemens-home.bsh-group.com/de/de/find-manuals",
    "whirlpool": "https://www.whirlpool.de/Service/Download-von-Bedienungsanleitungen",
}

# Nur von diesen Seiten laden wir PDFs herunter: Seiten der Hersteller und
# gzhls.at, das PDF-Archiv von Geizhals mit den Original-Anleitungen
ERLAUBTE_SEITEN = [
    "gzhls.at",
    "bosch-home.com", "bsh-group.com", "neff-international.com",
    "miele.de", "miele.at", "miele.com",
    "aeg.de", "aeg.at", "electrolux.de", "electrolux.at",
    "electrolux-ui.com", "electrolux-media.com", "electrolux-medialibrary.com",
    "beko.com", "bekoplc.com", "lg.com", "lge.com", "samsung.com",
    "haier-europe.com", "gorenje.com", "gorenje.de",
    "bauknecht.de", "whirlpool.de", "whirlpool.eu", "whirlpoolcorp.com",
]

# So nennen die Hersteller ihre Anleitungen, z.B. Miele "Gebrauchsanweisung",
# Samsung "Benutzerhandbuch" und AEG "Benutzerinformation"
ANLEITUNG_WOERTER = ["gebrauchsanleitung", "gebrauchsanweisung", "bedienungsanleitung",
                     "betriebsanleitung", "montageanleitung", "benutzerhandbuch", "benutzerinformation"]


def finde_anleitung(hersteller: str, modell: str) -> tuple[str, bytes] | None:
    """Gibt (Adresse, PDF-Inhalt) der passenden Anleitung zurück oder None."""
    name = kurzer_modellname(modell)

    # Zuerst beim Hersteller nachsehen, die Websuche brauchen wir nur, wenn dort nichts ist
    treffer = erste_passende(links_von_produktseite(hersteller, name), name)
    if treffer is None:
        treffer = erste_passende(links_aus_websuche(hersteller, name), name)
    return treffer


def anleitungsseite(hersteller: str) -> str | None:
    """Der Link zur Anleitungsseite. Das erste Wort reicht: "LG Electronics" -> "lg"."""
    return ANLEITUNGSSEITEN.get(hersteller.split()[0].lower())


def erste_passende(links: list[str], modell: str) -> tuple[str, bytes] | None:
    """Geht die Links der Reihe nach durch und nimmt die erste passende Anleitung."""
    for link in links:
        pdf = lade_pdf(link)
        if pdf and ist_passende_anleitung(pdf, modell):
            return link, pdf
    return None


# --- Schritt 1: Links sammeln ---------------------------------------------

def kurzer_modellname(modell: str) -> str:
    """Schneidet die Artikelnummer ab, die manche Hersteller in EPREL hinten anhängen.

    "LR956P16C 914501223" -> "LR956P16C", aber "WK 770 Q WPS" bleibt gleich.
    """
    return re.sub(r"\s+\d{8,}$", "", modell)   # Leerzeichen und mindestens 8 Ziffern am Ende


def links_von_produktseite(hersteller: str, modell: str) -> list[str]:
    """Alle PDF-Links von der Produktseite (nur Hersteller aus PRODUKTSEITEN)."""
    produktseite = PRODUKTSEITEN.get(hersteller.lower())
    if not produktseite:
        return []
    return pdf_links_auf_seite(produktseite + modell)


def pdf_links_auf_seite(adresse: str) -> list[str]:
    """Öffnet eine Webseite und sammelt alle Links, die auf .pdf enden."""
    try:
        antwort = httpx.get(adresse, timeout=10, follow_redirects=True)
    except httpx.HTTPError:
        logger.warning("Seite ist nicht erreichbar: %s", adresse)
        return []
    links = re.findall(r'https://[^"\\\s]+?\.pdf', unescape(antwort.text))
    return list(dict.fromkeys(links))   # doppelte Links entfernen, Reihenfolge behalten


def links_aus_websuche(hersteller: str, modell: str) -> list[str]:
    """PDF-Links aus der Websuche. Fremde Seiten lassen wir gleich weg."""
    links = []
    for link in websuche(f"{hersteller} {modell} Bedienungsanleitung PDF"):
        if not ist_erlaubte_seite(link):
            continue
        if ".pdf" in link.lower():
            links.append(link)
        # Seite des Herstellers zu genau diesem Modell (z.B. Samsung): dort nach PDFs schauen
        elif modell.lower() in link.lower():
            links.extend(pdf_links_auf_seite(link))
    return links


def websuche(suchtext: str) -> list[str]:
    """Fragt Yahoo und Startpage, dafür ist kein Schlüssel nötig."""
    # Die Suchmaschinen liefern manchmal nichts, wenn man zu schnell fragt.
    # Dann warten wir kurz und versuchen es ein zweites Mal.
    for versuch in range(2):
        try:
            treffer = DDGS(timeout=10).text(suchtext, region="de-de", max_results=10,
                                            backend="yahoo,startpage")
            return [t["href"] for t in treffer]
        except DDGSException:
            time.sleep(2)
    logger.warning("Websuche ohne Ergebnis: %s", suchtext)
    return []


# --- Schritt 2: Herunterladen ---------------------------------------------

def ist_erlaubte_seite(link: str) -> bool:
    """True für "https://media.miele.com/...", False für fremde Seiten."""
    adresse = httpx.URL(link)
    if adresse.scheme != "https":
        return False
    return any(adresse.host == seite or adresse.host.endswith("." + seite)
               for seite in ERLAUBTE_SEITEN)


def lade_pdf(link: str) -> bytes | None:
    """Lädt die Datei herunter. None, wenn es keine (erlaubte) PDF ist."""
    if not ist_erlaubte_seite(link):
        return None
    try:
        antwort = httpx.get(link, timeout=20)
        # Samsung leitet einmal weiter. Wir folgen nur, wenn auch das Ziel erlaubt ist.
        if antwort.is_redirect:
            ziel = antwort.headers.get("location", "")
            if not ist_erlaubte_seite(ziel):
                return None
            antwort = httpx.get(ziel, timeout=20)
    except httpx.HTTPError:
        return None
    # Jede PDF-Datei beginnt mit den Zeichen %PDF
    if antwort.status_code != 200 or not antwort.content.startswith(b"%PDF"):
        return None
    if len(antwort.content) > MAX_PDF_BYTES:
        return None
    return antwort.content


# --- Schritt 3: Prüfen ----------------------------------------------------

def ist_passende_anleitung(pdf: bytes, modell: str) -> bool:
    """Für die automatische Suche: eine Anleitung UND genau unser Modell?"""
    seiten = lies_seiten(pdf)
    return ist_anleitung(seiten[:1]) and modell_kommt_vor(modell, " ".join(seiten))


def lies_seiten(pdf: bytes) -> list[str]:
    """Der Text jeder Seite. Leere Liste bei einer kaputten oder geschützten PDF."""
    try:
        return [seite.extract_text() or "" for seite in PdfReader(io.BytesIO(pdf)).pages]
    except Exception:
        return []


def ist_anleitung(seiten: list[str]) -> bool:
    """Steht auf diesen Seiten "Bedienungsanleitung" oder ein ähnliches Wort?"""
    # Ohne Leerzeichen und Trennstriche vergleichen: "Gebrauchs- und Montageanleitung"
    texte = [re.sub(r"[\s\-\u00ad]", "", seite).lower() for seite in seiten]
    if not texte:
        return False
    # Reparaturanleitungen für Techniker wollen wir nicht (siehe README)
    if "reparatur" in texte[0]:
        return False
    return any(wort in text for text in texte for wort in ANLEITUNG_WOERTER)


def modell_kommt_vor(modell: str, text: str) -> bool:
    """Sucht das Modell als ganzes Wort, Leerzeichen und Groß/klein sind egal.

    \\s* erlaubt Leerzeichen zwischen den Zeichen: "WWE380" findet "WWE 380".
    \\b ist eine Wortgrenze: "WAN2812" findet nicht "WAN28127".
    """
    zeichen = [re.escape(z) for z in modell.replace(" ", "")]
    muster = r"\b" + r"\s*".join(zeichen) + r"\b"
    if re.search(muster, text, re.IGNORECASE):
        return True

    # Samsung schreibt Platzhalter: "WW9*T******" steht auch für "WW90T534AAW"
    platzhalter = re.findall(r"\b[A-Z]{2}\w*\*[\w*]*", text)
    return any(fnmatch(modell, p) for p in platzhalter)
