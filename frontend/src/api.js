// Adresse des Harness. Fällt auf lokal zurück, wenn keine Variable gesetzt ist.
const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

// Wird geworfen, wenn das Backend das Token ablehnt (abgelaufen oder ungültig).
// Die App meldet den Benutzer dann ab und schickt ihn zur Anmeldung.
export class AnmeldungAbgelaufen extends Error {}

// Holt bei einem Fehler den lesbaren Text aus "detail", sonst einen Standardtext
async function fehlerAusAntwort(antwort) {
    try {
        const daten = await antwort.json();
        if (typeof daten.detail === "string") return new Error(daten.detail);
    } catch {
        /* keine JSON-Antwort */
    }
    return new Error(`Backend-Fehler ${antwort.status}`);
}

// Schickt eine Anfrage; fetch wirft nur, wenn gar keine Verbindung zustande kam
async function anfrage(adresse, optionen) {
    try {
        return await fetch(`${API_URL}${adresse}`, optionen);
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }
}

// Macht aus "6 kg" oder "80 cm" die Zahl 6 bzw. 80. Leer -> null.
function zahlAusText(text) {
    if (!text) return null;
    const zahl = parseFloat(text);
    return Number.isNaN(zahl) ? null : zahl;
}

// Schickt die Filter des Produktfinders an das Backend.
export async function sucheProdukte(filter) {
    // Frontend-Namen -> Namen, die das Backend (schemas.py) erwartet
    const body = {
        hersteller: filter.hersteller || null,
        bauart: filter.bauart || null,
        energieklasse: filter.energieklasse || null,
        kapazitaet_kg_min: zahlAusText(filter.kapazitaet),
        hoehe_cm_max: zahlAusText(filter.hoehe),
    };

    const antwort = await anfrage("/produktfinder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
    });
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}

// Holt die verfügbaren Hersteller für das Kombofeld.
export async function holeHersteller() {
    const antwort = await anfrage("/hersteller");
    if (!antwort.ok) {
        throw new Error("Herstellerliste konnte nicht geladen werden.");
    }
    const daten = await antwort.json();
    return daten.hersteller;
}

// Wartungsfrage an das FastAPI-Backend senden
// export -> damit andere die Funktion importieren können,
// async -> Funktion wartet auf Serverantwort, ohne die Oberfläche zu blockieren
export async function frageWartung(frage, produktId) {
    const antwort = await anfrage("/wartung", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        // stringify wandelt das Objekt in JSON-Text um
        body: JSON.stringify({ frage: frage, produkt_id: produktId }),
    });
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return await antwort.json();
}

// PDF-Anleitung an das FastAPI-Backend hochladen
export async function uploadAnleitung(datei, hersteller, modell, token, produktId) {
    const formData = new FormData();
    // Die Feldnamen müssen exakt zu den Parametern in wartung.py passen
    formData.append("datei", datei);
    formData.append("hersteller", hersteller);
    formData.append("modell", modell);
    if (produktId) formData.append("produkt_id", produktId);

    const antwort = await anfrage("/anleitung", {
        method: "POST",
        // Content-Type setzt der Browser bei FormData selbst (mit boundary)
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
    });
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return await antwort.json();
}

// Neues Konto anlegen
// schickt E-Mail und Passwort an das Backend und gibt email + token zurück
export async function registrieren(email, passwort) {
    const antwort = await anfrage("/registrierung", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, passwort: passwort }),
    });
    if (!antwort.ok) {
        throw new Error("Registrierung fehlgeschlagen. Gibt es die E-Mail schon?");
    }
    return await antwort.json();
}

// Mit E-Mail und Passwort anmelden
// bei falschen Daten wird ein Fehler geworfen, den die Anmeldeseite anzeigt
export async function anmelden(email, passwort) {
    const antwort = await anfrage("/anmeldung", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, passwort: passwort }),
    });
    if (!antwort.ok) {
        throw new Error("E-Mail oder Passwort ist falsch.");
    }
    return await antwort.json();
}


// --- Waschmaschinen aus der EU-Datenbank EPREL ---

// Freie Suche im Produktfinder, z.B. "Miele WK 770".
// Das Backend sucht erst in unserer Datenbank, dann in EPREL.
export async function sucheProdukteMitText(text) {
    // URLSearchParams baut "?text=Miele%20WK%20770" sauber zusammen
    const parameter = new URLSearchParams({ text: text });
    const antwort = await anfrage(`/produktfinder/suche?${parameter}`);
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}

// Übernimmt eine Maschine aus EPREL in unseren Katalog (ohne sie einem Konto zuzuordnen).
// Gibt produkt_id, hersteller, modell und status zurück.
export async function speichereAusEprel(eprelNummer) {
    const antwort = await anfrage("/eprel/speichern", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ eprel_nummer: eprelNummer }),
    });
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}

// Fügt eine Maschine aus dem Produktfinder zum Konto des Benutzers hinzu.
// Treffer aus unserer Datenbank haben eine produkt_id, Treffer aus EPREL nur eine
// eprel_nummer (das Backend übernimmt sie dann zuerst in den Katalog).
export async function fuegeMaschineHinzu(produkt, token) {
    const body = produkt.produkt_id
        ? { produkt_id: produkt.produkt_id }
        : { eprel_nummer: produkt.eprel_nummer };

    const antwort = await anfrage("/meine-maschinen", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(body),
    });
    if (antwort.status === 401) throw new AnmeldungAbgelaufen("Bitte melde dich erneut an.");
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}

// Gespeicherte Waschmaschinen des angemeldeten Benutzers laden
export async function holeMeineMaschinen(token) {
    const antwort = await anfrage("/meine-maschinen", {
        method: "GET",
        // Das Token verbindet die Anfrage mit dem angemeldeten Benutzer
        headers: { Authorization: `Bearer ${token}` },
    });
    if (antwort.status === 401) throw new AnmeldungAbgelaufen("Bitte melde dich erneut an.");
    if (!antwort.ok) {
        throw new Error("Meine Waschmaschinen konnten nicht geladen werden.");
    }
    return await antwort.json();
}

// Prüft die Anleitung der ausgewählten Maschine und importiert sie bei Bedarf.
export async function sucheAnleitung(produktId) {
    const antwort = await anfrage("/anleitung/suchen", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ produkt_id: produktId }),
    });
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}