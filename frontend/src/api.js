// Adresse des Harness. Fällt auf lokal zurück, wenn keine Variable gesetzt ist.
const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

// Wird geworfen, wenn das Backend das Token ablehnt (abgelaufen oder ungültig).
// Die App meldet den Benutzer dann ab und schickt ihn zur Anmeldung.
export class AnmeldungAbgelaufen extends Error {}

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

    let antwort;
    try {
        antwort = await fetch(`${API_URL}/produktfinder`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
    } catch {
        // fetch wirft nur, wenn gar keine Verbindung zustande kam
        throw new Error("Der Server ist nicht erreichbar.");
    }

    if (!antwort.ok) {
        let text = `Backend-Fehler ${antwort.status}`;
        try {
            // das Backend schickt bei 503 einen lesbaren Text im Feld "detail"
            const daten = await antwort.json();
            if (typeof daten.detail === "string") text = daten.detail;
        } catch {
            /* keine JSON-Antwort, der Standardtext bleibt */
        }
        throw new Error(text);
    }

    return antwort.json();
}

// Holt die verfügbaren Hersteller für das Kombofeld.
export async function holeHersteller() {
    let antwort;
    try {
        antwort = await fetch(`${API_URL}/hersteller`);
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }
    if (!antwort.ok) {
        throw new Error("Herstellerliste konnte nicht geladen werden.");
    }
    const daten = await antwort.json();
    return daten.hersteller;
}

// Wartungsfrage an das FastAPI-Backend senden
//export -> damit andere die Funktion importieren können,
//async -> funktion wartet auf Serverantwort - ohne Benutzeroberfläche zu blockieren
export async function frageWartung(frage, produktId) {

    //sendet an API Wartung POST
    const antwort = await fetch(`${API_URL}/wartung`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        //Datenübertragung, stringify -> wandelt Text um in json
        body: JSON.stringify({
            frage: frage,
            produkt_id: produktId
        })
    });

    if (!antwort.ok) {
        throw new Error("Fehler bei der Wartungsanfrage");
    }

    return await antwort.json();
}

// PDF-Anleitung an das FastAPI-Backend hochladen
// Mit Token wird die Maschine zusätzlich dem Konto des Benutzers hinzugefügt.
export async function uploadAnleitung(datei, hersteller, modell, token) {
    const formData = new FormData();
    // Die Feldnamen müssen exakt zu den Parametern in wartung.py passen
    formData.append("datei", datei);
    formData.append("hersteller", hersteller);
    formData.append("modell", modell);

    let antwort;
    try {
        antwort = await fetch(`${API_URL}/anleitung`, {
            method: "POST",
            // Content-Type setzt der Browser bei FormData selbst (mit boundary)
            headers: token ? { Authorization: `Bearer ${token}` } : {},
            body: formData,
        });
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }

    if (!antwort.ok) {
        let text = `Upload-Fehler ${antwort.status}`;
        try {
            const daten = await antwort.json();
            if (typeof daten.detail === "string") text = daten.detail;
        } catch {
            /* Standardtext bleibt */
        }
        throw new Error(text);
    }

    return await antwort.json();

}

// Neues Konto anlegen
// schickt E-Mail und Passwort an das Backend und gibt email + token zurück
export async function registrieren(email, passwort) {
    const antwort = await fetch(`${API_URL}/registrierung`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, passwort: passwort })
    });

    const daten = await antwort.json();

    if (!antwort.ok) {
        throw new Error("Registrierung fehlgeschlagen. Gibt es die E-Mail schon?");
    }

    return daten;
}


// Mit E-Mail und Passwort anmelden
// bei falschen Daten wird ein Fehler geworfen, den die Anmeldeseite anzeigt
export async function anmelden(email, passwort) {
    const antwort = await fetch(`${API_URL}/anmeldung`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email, passwort: passwort })
    });

    const daten = await antwort.json();

    if (!antwort.ok) {
        throw new Error("E-Mail oder Passwort ist falsch.");
    }

    return daten;
}


// --- Waschmaschinen aus der EU-Datenbank EPREL ---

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

// Freie Suche im Produktfinder, z.B. "Miele WK 770".
// Das Backend sucht erst in unserer Datenbank, dann in EPREL.
export async function sucheProdukteMitText(text) {
    // URLSearchParams baut "?text=Miele%20WK%20770" sauber zusammen
    const parameter = new URLSearchParams({ text: text });

    let antwort;
    try {
        antwort = await fetch(`${API_URL}/produktfinder/suche?${parameter}`);
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }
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

    let antwort;
    try {
        antwort = await fetch(`${API_URL}/meine-maschinen`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                Authorization: `Bearer ${token}`,
            },
            body: JSON.stringify(body),
        });
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }
    if (antwort.status === 401) throw new AnmeldungAbgelaufen("Bitte melde dich erneut an.");
    if (!antwort.ok) throw await fehlerAusAntwort(antwort);
    return antwort.json();
}

// Gespeicherte Waschmaschinen des angemeldeten Benutzers laden
export async function holeMeineMaschinen(token) {
    let antwort;
    try {
        antwort = await fetch(`${API_URL}/meine-maschinen`, {
            method: "GET",
            headers: {
                //Verbindung mit angemeldetem Benutzer
                Authorization: `Bearer ${token}`
            }
        });
    } catch {
        throw new Error("Der Server ist nicht erreichbar.");
    }

    if (antwort.status === 401) throw new AnmeldungAbgelaufen("Bitte melde dich erneut an.");
    if (!antwort.ok) {
        throw new Error("Meine Waschmaschinen konnten nicht geladen werden.");
    }

    return await antwort.json();
}

// Sucht eine Betriebsanleitung nach Hersteller und Modell
export async function sucheAnleitung(hersteller, modell) {

    const antwort = await fetch(`${API_URL}/anleitung/suchen`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            hersteller: hersteller,
            modell: modell
        })
    });

    if (!antwort.ok) {
        throw new Error("Anleitungssuche noch nicht verfügbar.");
    }

    return await antwort.json();
}