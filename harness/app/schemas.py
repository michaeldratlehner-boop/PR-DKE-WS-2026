from pydantic import BaseModel, Field, ConfigDict, model_validator
#IN DIESER DATEI WERDEN ALLE EIN- UND AUSGABEFORMATE DEFINIERT!

MAX_PDF_BYTES = 20 * 1024 * 1024

# Ein gemeinsamer KI-Hinweis (EU AI Act, Art. 50) für alle Antworten
KI_HINWEIS = "Du sprichst mit einer KI-Anwendung."

#pydantic prüft automatisch, ob das Eingabepattern eingehalten wird, und nur valide Werte verwendet werden.
class ProduktfinderAnfrage(BaseModel):
    """Die fünf Eingaben aus dem Produktfinder. Alle optional."""
    hersteller: str | None = None
    bauart: str | None = None
    energieklasse: str | None = Field(default=None, pattern="^[A-G]$")
    kapazitaet_kg_min: float | None = Field(default=None, gt=0)
    hoehe_cm_max: float | None = Field(default=None, gt=0)
#Aktuelle Annahme: Alle Eingabefelder des Produktfinders sind optional und können leer bleiben.
#Die Eingabe der Energieklasse, Kapazität bezieht sich auf die minimal Anforderung, während Höhe ein maximum definiert.

class Produkt(BaseModel):
    """Ein Treffer, so wie ihn eine Karte im Frontend braucht."""
    # gesetzt, wenn die Maschine in unserer Datenbank steht
    produkt_id: int | None = None
    # gesetzt, wenn die Maschine aus EPREL kommt (dann kann man sie speichern)
    eprel_nummer: str | None = None
    hersteller: str
    modell: str
    bauart: str | None = None
    kapazitaet_kg: float | None = None
    energieklasse: str | None = None
    hoehe_cm: float | None = None
    preis_eur: float | None = None
    # False, wenn Kapazität, Energieklasse oder Höhe fehlen
    vollstaendig: bool = True
    # Zusätzliche Fakten für den Vergleich von zwei Maschinen
    breite_cm: float | None = None
    tiefe_cm: float | None = None
    energie_kwh_100: float | None = None
    wasser_liter_zyklus: float | None = None
    schleuder_upm: float | None = None
    schleuderklasse: str | None = None
    geraeusch_db: float | None = None
    geraeuschklasse: str | None = None
    eco_dauer_min: float | None = None


class ProduktfinderAntwort(BaseModel):
    # Treffer aus unserer Datenbank
    treffer: list[Produkt]
    # weitere Treffer aus EPREL, ohne die oben schon gezeigten
    treffer_eprel: list[Produkt] = Field(default_factory=list)
    # "eprel", wenn die Datenbank nichts hatte und EPREL erreichbar war
    quelle: str = "datenbank"
    # zusätzlicher Hinweis, z.B. wenn EPREL nicht erreichbar war
    meldung: str | None = None
    hinweis: str = KI_HINWEIS

class HerstellerAntwort(BaseModel):
    """Die Herstellernamen für das Auswahlfeld im Produktfinder."""
    hersteller: list[str]

class BenutzerAnfrage(BaseModel):
    """E-Mail und Passwort aus der Anmeldung bzw. Registrierung."""
    email: str
    # Supabase verlangt mindestens 6 Zeichen
    passwort: str = Field(min_length=6)

class BenutzerAntwort(BaseModel):
    """Das bekommt das Frontend nach erfolgreicher Anmeldung bzw. Registrierung zurück."""
    email: str
    # Token ist leer, wenn die E-Mail erst noch bestätigt werden muss
    token: str | None = None

class ChatAnfrage(BaseModel):
    nachricht: str

class WartungAnfrage(BaseModel):
    """Eine Wartungsfrage zu einem bestimmten Gerät."""
    # entfernt Leerzeichen am Rand, damit "   " als leer gilt
    model_config = ConfigDict(str_strip_whitespace=True)

    frage: str = Field(min_length=3, max_length=1500)
    produkt_id: int = Field(gt=0)
    # TODO: Produkt_ID nicht aus dem Frontend fix erwarten sondern ermitteln.
    # produkt_id: int | None = Field(default=None, gt=0)
    # verlauf: list[Nachricht] = Field(default_factory=list, max_length=20)

#class Nachricht(BaseModel):
#    """Eine Zeile aus dem bisherigen Chatverlauf."""
#    rolle: Literal["nutzer", "assistent"]
#    text: str = Field(max_length=1000)


#class ProduktKurz(BaseModel):
#    """Das erkannte Gerät, das das Frontend sich merkt."""
#    produkt_id: int
#    hersteller: str
#    modell: str

class Quelle(BaseModel):
    """Eine Fundstelle in der Anleitung, auf die sich die Antwort stützt."""
    seite: int | None = None
    abschnitt: str | None = None

class WartungAntwort(BaseModel):
    trace_id: str | None = None
    # "rueckfrage": Gerät noch unklar, antwort enthält die Frage an den Nutzer
    # art: Literal["antwort", "rueckfrage"] = "antwort"
    antwort: str
    # produkt: ProduktKurz | None = None
    quellen: list[Quelle] = Field(default_factory=list)
    # False, wenn in der Anleitung nichts Passendes steht
    gefunden: bool = True
    hinweis: str = KI_HINWEIS

class AnleitungAntwort(BaseModel):
    """Antwort nach dem erfolgreichen Hochladen einer Bedienungsanleitung."""
    produkt_id: int
    hersteller: str
    modell: str

# --- Waschmaschinen aus der EU-Datenbank EPREL ---

class EprelSpeichernAnfrage(BaseModel):
    """Welche Maschine aus EPREL gespeichert werden soll."""
    # EPREL-Nummern bestehen nur aus Ziffern, z.B. "2789784"
    eprel_nummer: str = Field(pattern=r"^\d{1,12}$")

class EprelSpeichernAntwort(BaseModel):
    produkt_id: int
    hersteller: str
    modell: str
    # "neu", "aktualisiert" oder "schon_vorhanden"
    status: str


class AnleitungSucheAnfrage(BaseModel):
    produkt_id: int = Field(gt=0)


class AnleitungSucheAntwort(AnleitungAntwort):
    bereit: bool
    meldung: str
    # Adresse der gespeicherten Anleitung
    url: str | None = None
    # Seite des Herstellers, auf der man die Anleitung selbst findet
    hersteller_seite: str | None = None

# --- Meine Waschmaschinen ---

class MaschineHinzufuegenAnfrage(BaseModel):
    """Welche Maschine zum Konto hinzugefügt werden soll: aus unserer Datenbank ODER aus EPREL."""
    produkt_id: int | None = Field(default=None, gt=0)
    eprel_nummer: str | None = Field(default=None, pattern=r"^\d{1,12}$")

    @model_validator(mode="after")
    def genau_eine_angabe(self):
        if (self.produkt_id is None) == (self.eprel_nummer is None):
            raise ValueError("Entweder produkt_id oder eprel_nummer angeben.")
        return self

class MaschineHinzufuegenAntwort(BaseModel):
    produkt_id: int
    hersteller: str
    modell: str
    # "hinzugefuegt" oder "schon_im_konto"
    status: str

class MeineMaschine(BaseModel):
    produkt_id: int
    hersteller: str
    modell: str
    # False, wenn nur Katalogdaten vorliegen (z.B. aus EPREL) und noch keine Anleitung
    hat_anleitung: bool = False
