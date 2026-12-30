import { useEffect, useState } from 'react';
import Startseite from './Startseite';
import Produktfinder from './Produktfinder';
import Wartungsfragen from './Wartungsfragen.jsx';
import Anmeldung from './Anmeldung.jsx';
import Registrierung from './Registrierung.jsx';
import Benutzerseite from "./Benutzerseite.jsx";
import { AnmeldungAbgelaufen, fuegeMaschineHinzu, holeMeineMaschinen } from './api.js';

const SPEICHER_KEY = "benutzer";

// Gespeicherten Benutzer (email + token) lesen, falls vorhanden
function ladeBenutzer() {
    try {
        const text = sessionStorage.getItem(SPEICHER_KEY);
        return text ? JSON.parse(text) : null;
    } catch {
        return null;
    }
}

{/*App verwalten den Start der App und "merkt sich auf welcher Seite wir sind"*/}
export default function App() {

    const [seite, setSeite] = useState("start");

    //angemeldeter Benutzer (email und token), null = niemand angemeldet
    const [benutzer, setBenutzer] = useState(ladeBenutzer);

    // Merkt sich die ausgewählte Waschmaschine
    const [aktuelleMaschineId, setAktuelleMaschineId] = useState(null);

    // Die Maschinen des angemeldeten Benutzers (Liste vom Backend)
    const [meineMaschinen, setMeineMaschinen] = useState([]);

    // Maschine, die jemand ohne Anmeldung hinzufügen wollte. Sie wird nach der
    // Anmeldung bzw. Registrierung automatisch hinzugefügt.
    const [gemerkteMaschine, setGemerkteMaschine] = useState(null);

    // Rückmeldung für den Produktfinder, z.B. nach dem Anmelden
    const [kontoMeldung, setKontoMeldung] = useState("");

    // Der Produktfinder bleibt nach dem ersten Besuch im Hintergrund erhalten,
    // damit die Suchergebnisse die Anmeldung überstehen.
    const [finderBesucht, setFinderBesucht] = useState(false);

    // Maschinenliste laden, sobald ein Benutzer angemeldet ist.
    // Läuft das Token ab, wird der Benutzer abgemeldet.
    useEffect(() => {
        if (!benutzer?.token) return;
        let aktiv = true;
        holeMeineMaschinen(benutzer.token)
            .then((liste) => { if (aktiv) setMeineMaschinen(liste); })
            .catch((fehler) => {
                if (aktiv && fehler instanceof AnmeldungAbgelaufen) {
                    setBenutzer(null);
                    setMeineMaschinen([]);
                    setAktuelleMaschineId(null);
                }
            });
        return () => { aktiv = false; };
    }, [benutzer?.token]);

    useEffect(() => {
    try {
        if (benutzer) sessionStorage.setItem(SPEICHER_KEY, JSON.stringify(benutzer));
        else sessionStorage.removeItem(SPEICHER_KEY);
    } catch {
        /* Speicher nicht verfügbar: Anmeldung gilt dann nur bis zum Neuladen */
    }
}, [benutzer]);

    // Seitenwechsel. Wird an alle Seiten als "setSeite" weitergegeben.
    function gehZu(ziel) {
        if (ziel === "produktfinder") setFinderBesucht(true);
        // Wer abbricht (zurück zur Startseite), will die Maschine nicht mehr hinzufügen
        if (ziel === "start") setGemerkteMaschine(null);
        setKontoMeldung("");
        setSeite(ziel);
    }

    // Lädt die Maschinenliste neu (z.B. nach einem Upload)
    async function ladeMaschinen() {
        if (!benutzer?.token) return;
        setMeineMaschinen(await holeMeineMaschinen(benutzer.token));
    }

    // Abgelaufene Anmeldung: abmelden und zur Anmeldung, die Maschine bleibt gemerkt
    function anmeldungAbgelaufen(produkt) {
        setBenutzer(null);
        setMeineMaschinen([]);
        setAktuelleMaschineId(null);
        setGemerkteMaschine(produkt);
        setSeite("anmeldung");
    }

    // Knopf auf einer Karte, Benutzer angemeldet
    async function hinzufuegen(produkt) {
        try {
            const antwort = await fuegeMaschineHinzu(produkt, benutzer.token);
            await ladeMaschinen();
            return antwort;
        } catch (fehler) {
            if (fehler instanceof AnmeldungAbgelaufen) {
                anmeldungAbgelaufen(produkt);
                return null;
            }
            throw fehler;
        }
    }

    // Knopf auf einer Karte, Benutzer nicht angemeldet
    function anmeldenFuerMaschine(produkt) {
        setGemerkteMaschine(produkt);
        setSeite("anmeldung");
    }

    // Anmeldung und Registrierung rufen das nach Erfolg auf
    async function anmeldungErfolgreich(daten) {
        setBenutzer(daten);

        if (!gemerkteMaschine) {
            setSeite("benutzer");
            return;
        }

        const produkt = gemerkteMaschine;
        setGemerkteMaschine(null);
        let meldung;
        try {
            const antwort = await fuegeMaschineHinzu(produkt, daten.token);
            setMeineMaschinen(await holeMeineMaschinen(daten.token));
            meldung = `${antwort.hersteller} ${antwort.modell} ist jetzt in deinen Maschinen.`;
        } catch (fehler) {
            meldung = `Die Maschine konnte nicht hinzugefügt werden: ${fehler.message}`;
        }
        setKontoMeldung(meldung);
        setFinderBesucht(true);
        setSeite("produktfinder");
    }

    function abmelden() {
        setBenutzer(null);
        setMeineMaschinen([]);
        setAktuelleMaschineId(null);
        setGemerkteMaschine(null);
        setSeite("start");
    }

    return (
        <main>
            {seite === "start" &&
                <Startseite setSeite={gehZu} benutzer={benutzer} />}

            {finderBesucht &&
                <div style={{ display: seite === "produktfinder" ? "block" : "none" }}>
                    <Produktfinder
                        setSeite={gehZu}
                        benutzer={benutzer}
                        meineMaschinen={meineMaschinen}
                        kontoMeldung={kontoMeldung}
                        onHinzufuegen={hinzufuegen}
                        onAnmelden={anmeldenFuerMaschine}
                    />
                </div>}

            {seite === "wartung" &&
                <Wartungsfragen
                    setSeite={gehZu}
                    benutzer={benutzer}
                    aktuelleMaschineId={aktuelleMaschineId}
                    setAktuelleMaschineId={setAktuelleMaschineId}
                    maschinen={meineMaschinen}
                    ladeMaschinen={ladeMaschinen}
                />}

            {seite === "anmeldung" &&
                <Anmeldung
                    setSeite={gehZu}
                    onErfolg={anmeldungErfolgreich}
                    maschineGemerkt={gemerkteMaschine !== null}
                />}

            {seite === "registrierung" &&
                <Registrierung
                    setSeite={gehZu}
                    onErfolg={anmeldungErfolgreich}
                    maschineGemerkt={gemerkteMaschine !== null}
                />}


            {seite === "benutzer" &&
                <Benutzerseite
                    setSeite={gehZu}
                    benutzer={benutzer}
                    onAbmelden={abmelden}
                    setAktuelleMaschineId={setAktuelleMaschineId}
                    maschinen={meineMaschinen}
                    ladeMaschinen={ladeMaschinen}
                />}

        </main>
    );
}