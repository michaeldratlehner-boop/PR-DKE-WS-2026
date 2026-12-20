import { useState } from 'react';
import { speichereAusEprel } from './api.js';

// Zeigt einen Wert an oder einen Strich, wenn er fehlt
function zeige(wert, einheit = "") {
    return wert === null || wert === undefined ? "-" : `${wert}${einheit}`;
}

// Text nach dem Speichern, je nachdem was das Backend gemacht hat
const MELDUNGEN = {
    neu: "Gespeichert",
    aktualisiert: "Vorhandenes Produkt ergänzt",
    schon_vorhanden: "War schon gespeichert",
};

{/*Eine Waschmaschine als Karte. Kommt sie aus EPREL und ist noch nicht bei uns,
   gibt es einen Knopf zum Speichern in unserer Datenbank.*/}
export default function ProduktKarte({ produkt }) {

    // produkt_id ist gesetzt, sobald die Maschine in unserer Datenbank steht
    const [produktId, setProduktId] = useState(produkt.produkt_id);
    const [meldung, setMeldung] = useState("");
    const [laden, setLaden] = useState(false);
    const [fehler, setFehler] = useState("");

    // Speichern geht nur bei EPREL-Treffern, die wir noch nicht haben
    const kannSpeichern = !produktId && produkt.eprel_nummer;

    async function handleSpeichern() {
        setLaden(true);
        setFehler("");
        try {
            const daten = await speichereAusEprel(produkt.eprel_nummer);
            setProduktId(daten.produkt_id);
            setMeldung(MELDUNGEN[daten.status]);
        } catch (e) {
            setFehler(e.message);
        } finally {
            setLaden(false);
        }
    }

    return (
        <div className="pf-karte">
            <h3 className="pf-karte-titel">
                {produkt.hersteller} {produkt.modell}
            </h3>

            <dl className="pf-karte-daten">
                <dt>Bauart</dt>
                <dd>{zeige(produkt.bauart)}</dd>
                <dt>Kapazität</dt>
                <dd>{zeige(produkt.kapazitaet_kg, " kg")}</dd>
                <dt>Energieklasse</dt>
                <dd>{zeige(produkt.energieklasse)}</dd>
                <dt>Höhe</dt>
                <dd>{zeige(produkt.hoehe_cm, " cm")}</dd>
                <dt>Preis</dt>
                <dd>{zeige(produkt.preis_eur, " €")}</dd>
            </dl>

            {produkt.vollstaendig === false && (
                <p className="pf-hinweis">Angaben unvollständig</p>
            )}

            {kannSpeichern && (
                <button
                    className="pf-speichern"
                    onClick={handleSpeichern}
                    disabled={laden}
                >
                    {laden ? "Speichert …" : "Speichern"}
                </button>
            )}

            {/*Nur direkt nach dem Speichern anzeigen*/}
            {meldung && (
                <p className="pf-gespeichert">{meldung} (Produkt-ID {produktId})</p>
            )}

            {fehler && <p className="pf-fehler">{fehler}</p>}
        </div>
    );
}
