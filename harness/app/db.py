from supabase import Client, create_client

from app.config import settings

# Ein Client für die ganze Anwendung (Secret key, nur serverseitig)
_client: Client = create_client(settings.supabase_url, settings.supabase_key)


def registriere_benutzer(email: str, passwort: str):
    """Legt einen neuen Benutzer in Supabase an."""
    # eigener Client mit dem anon key, damit _client nicht verändert wird
    auth_client = create_client(settings.supabase_url, settings.supabase_anon_key)
    antwort = auth_client.auth.sign_up({"email": email, "password": passwort})

    # Ist die E-Mail schon vergeben, meldet Supabase keinen Fehler, sondern
    # gibt einen Schein-User ohne identities zurück. Dann nichts eintragen.
    if not antwort.user or not antwort.user.identities:
        raise ValueError("E-Mail ist bereits registriert.")

    # zusätzlich eine Zeile in unserer eigenen Tabelle "user" anlegen
    _client.table("user").insert({
        "email": email,
        "auth_id": antwort.user.id,
    }).execute()

    return antwort


def hole_user_id(email: str) -> int:
    """Sucht die id aus unserer Tabelle "user", z.B. für user_produkt."""
    antwort = _client.table("user").select("id").eq("email", email).single().execute()
    return antwort.data["id"]


def melde_benutzer_an(email: str, passwort: str):
    """Prüft E-Mail und Passwort. Bei falschen Daten gibt es einen Fehler."""
    auth_client = create_client(settings.supabase_url, settings.supabase_anon_key)
    antwort = auth_client.auth.sign_in_with_password({"email": email, "password": passwort})
    return antwort


def hole_produkte(limit: int = 3) -> list[dict]:
    """Liest die ersten Produkte aus der Tabelle 'produkt'."""
    antwort = _client.table("produkt").select("*").limit(limit).execute()
    return antwort.data

def hole_hersteller() -> list[str]:
    """Liest die verfügbaren Hersteller alphabetisch."""
    antwort = _client.table("hersteller").select("name").order("name").execute()
    return [z["name"] for z in antwort.data]

def finde_produkte(
    hersteller: str | None = None,
    bauart: str | None = None,
    energieklasse: str | None = None,
    kapazitaet_kg_min: float | None = None,
    hoehe_cm_max: float | None = None,
    limit: int = 3,
) -> list[dict]:
    """Filtert den Produktkatalog. Leere Filter werden ignoriert."""
    abfrage = _client.table("produkt").select("*")

    if hersteller:
        abfrage = abfrage.ilike("hersteller", f"%{hersteller}%")
    if bauart:
        abfrage = abfrage.ilike("bauart", f"%{bauart}%")
    if energieklasse:
        klassen = "ABCDEFG"
        # "mindestens C" = A, B oder C
        abfrage = abfrage.in_("energieklasse", list(klassen[: klassen.index(energieklasse) + 1]))
    if kapazitaet_kg_min is not None:
        abfrage = abfrage.gte("kapazitaet_kg", kapazitaet_kg_min)
    if hoehe_cm_max is not None:
        abfrage = abfrage.lte("hoehe_cm", hoehe_cm_max)

    antwort = abfrage.order("energieklasse").order("preis_eur").limit(limit).execute()
    return antwort.data

def suche_wartungs_chunks(
        frage: str,
        produkt_id: int,
        embedding: list[float] | None = None,
        limit: int = 5
) -> list[dict]:
    """Sucht passende Absätze in der Datenbank."""
    # query_embedding wird jetzt mit übergeben
    antwort = _client.rpc(
        "suche_chunks_hybrid",
        {
            "query_text": frage,
            "produkt_id": produkt_id,
            "query_embedding": embedding,
            "treffer_limit": limit
        }
    ).execute()
    return antwort.data or []


# ---------------------------------------------------------------------------
# Produkte aus EPREL speichern (siehe services/eprel_speichern.py)
# ---------------------------------------------------------------------------

def vereinfache(text: str) -> str:
    """Macht Namen vergleichbar: ohne Leerzeichen, Großbuchstaben. "WK 770 Q" -> "WK770Q"."""
    return text.replace(" ", "").upper()


def finde_produkte_per_text(suchtext: str, limit: int = 6) -> list[dict]:
    """Freie Suche, z.B. "Miele WK 770": jedes Wort muss in Hersteller + Modell vorkommen.

    Leerzeichen und Groß/klein sind egal, "WK770" findet also auch "WK 770 Q WPS".
    """
    woerter = [vereinfache(wort) for wort in suchtext.split()]
    alle = _client.table("produkt").select("*").execute().data

    treffer = []
    for zeile in alle:
        name = vereinfache(f"{zeile['hersteller']} {zeile['modell']}")
        if all(wort in name for wort in woerter):
            treffer.append(zeile)
    return treffer[:limit]


def hole_eprel_nummern_in_db(eprel_nummern: list[str]) -> dict[str, int]:
    """Welche dieser EPREL-Nummern stehen schon in produkt? Gibt {nummer: produkt_id}."""
    if not eprel_nummern:
        return {}
    antwort = (
        _client.table("produkt")
        .select("id, eprel_nummer")
        .in_("eprel_nummer", eprel_nummern)
        .execute()
    )
    return {zeile["eprel_nummer"]: zeile["id"] for zeile in antwort.data}


def finde_produkt_per_name(hersteller: str, modell: str) -> int | None:
    """Sucht ein Produkt über Hersteller und Modell, Leerzeichen und Groß/klein egal."""
    antwort = (
        _client.table("produkt")
        .select("id, modell")
        .ilike("hersteller", hersteller)
        .execute()
    )
    for zeile in antwort.data:
        if vereinfache(zeile["modell"]) == vereinfache(modell):
            return zeile["id"]
    return None


def finde_hersteller(name: str) -> str | None:
    """Sucht den Namen in der Tabelle hersteller, Groß/klein egal.

    Gibt die Schreibweise aus der Tabelle zurück ("BOSCH" -> "Bosch") oder None.
    """
    antwort = _client.table("hersteller").select("name").execute()
    for zeile in antwort.data:
        if zeile["name"].casefold() == name.casefold():
            return zeile["name"]
    return None


def passender_herstellername(name: str) -> str:
    """Schreibweise aus der Tabelle hersteller; unbekannte Namen bleiben, wie sie sind.

    Probiert erst den ganzen Namen, dann nur das erste Wort:
    EPREL schreibt "LG Electronics", bei uns heißt der Hersteller "LG".
    """
    erstes_wort = name.split()[0]
    return finde_hersteller(name) or finde_hersteller(erstes_wort) or name


def lege_produkt_an(zeile: dict) -> int:
    """Fügt ein neues Produkt ein und gibt seine id zurück."""
    antwort = _client.table("produkt").insert(zeile).execute()
    return antwort.data[0]["id"]


def aktualisiere_produkt(produkt_id: int, zeile: dict) -> None:
    """Überschreibt die übergebenen Spalten eines vorhandenen Produkts."""
    _client.table("produkt").update(zeile).eq("id", produkt_id).execute()


def hole_waschmaschine(produkt_id: int) -> dict | None:
    antwort = (_client.table("produkt").select("id, hersteller, modell")
               .eq("id", produkt_id).limit(1).execute())
    return next(iter(antwort.data), None)


def hole_lesbare_anleitung(produkt_id: int) -> dict | None:
    """Ein Datenblatt oder ein Dokument ohne Text reicht für Wartungsfragen nicht aus."""
    antwort = (_client.table("dokument").select("id, url, chunk!inner(id)")
               .eq("produkt_id", produkt_id).eq("typ", "bedienungsanleitung")
               .limit(1, foreign_table="chunk").limit(1).execute())
    return next(iter(antwort.data), None)


# Unvollständige Produkte (siehe services/produkt_anreichern.py)
# Ohne diese Werte findet der Produktfinder eine Maschine nicht über die Filter
KERNFELDER = ("kapazitaet_kg", "energieklasse", "hoehe_cm")

def ist_vollstaendig(zeile: dict) -> bool:
    return all(zeile.get(feld) is not None for feld in KERNFELDER)

def hole_alle_produkte() -> list[dict]:
    return _client.table("produkt").select("*").order("id").execute().data

def hole_produkt(produkt_id: int) -> dict | None:
    daten = _client.table("produkt").select("*").eq("id", produkt_id).execute().data
    return daten[0] if daten else None

def fuelle_leere_spalten(produkt: dict, zeile: dict) -> dict:
    """Welche Werte aus zeile fehlen beim Produkt noch? Name bleibt immer unverändert."""
    return {
        spalte: wert for spalte, wert in zeile.items()
        if spalte not in ("hersteller", "modell") and produkt.get(spalte) is None
    }


# ---------------------------------------------------------------------------
# Meine Waschmaschinen (Tabelle user_produkt, siehe db/08_user_produkt.sql)
# ---------------------------------------------------------------------------

def benutzer_aus_token(token: str) -> int:
    """Prüft das Token bei Supabase Auth und gibt die id aus unserer Tabelle "user" zurück.

    Wirft einen Fehler, wenn das Token ungültig oder abgelaufen ist oder es
    keine passende Zeile in "user" gibt.
    """
    antwort = _client.auth.get_user(token)
    if antwort is None or antwort.user is None:
        raise ValueError("Ungültiges Token.")
    zeilen = (
        _client.table("user")
        .select("id")
        .eq("auth_id", str(antwort.user.id))
        .limit(1)
        .execute()
        .data
    )
    if not zeilen:
        raise ValueError("Zu diesem Konto gibt es keinen Benutzer.")
    return zeilen[0]["id"]


def verknuepfe_maschine(user_id: int, produkt_id: int) -> bool:
    """Fügt die Maschine zum Konto hinzu. True = neu, False = war schon verknüpft."""
    vorhanden = (
        _client.table("user_produkt")
        .select("produkt_id")
        .eq("user_id", user_id)
        .eq("produkt_id", produkt_id)
        .execute()
        .data
    )
    if vorhanden:
        return False
    # upsert statt insert: zwei gleichzeitige Klicks erzeugen keinen Fehler
    _client.table("user_produkt").upsert(
        {"user_id": user_id, "produkt_id": produkt_id},
        on_conflict="user_id,produkt_id",
        ignore_duplicates=True,
    ).execute()
    return True


def hole_maschinen(user_id: int) -> list[dict]:
    """Die Maschinen eines Nutzers, jeweils mit der Angabe, ob eine Anleitung vorliegt."""
    zeilen = (
        _client.table("user_produkt")
        .select("produkt_id, erstellt_am, produkt(hersteller, modell, dokument(typ))")
        .eq("user_id", user_id)
        .order("erstellt_am")
        .execute()
        .data
    )
    maschinen = []
    for zeile in zeilen:
        produkt = zeile.get("produkt") or {}
        dokumente = produkt.get("dokument") or []
        maschinen.append({
            "produkt_id": zeile["produkt_id"],
            "hersteller": produkt.get("hersteller", ""),
            "modell": produkt.get("modell", ""),
            "hat_anleitung": any(d.get("typ") == "bedienungsanleitung" for d in dokumente),
        })
    return maschinen
