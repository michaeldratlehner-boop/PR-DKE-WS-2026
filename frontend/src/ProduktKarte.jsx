import { useState } from 'react';
import { zeige } from './anzeige.js';

// Eine Waschmaschine als Karte.
// - "vergleichen": für den Vergleich auswählen (höchstens zwei Maschinen)
// - Hinzufügen-Knopf: fügt die Maschine zu den Maschinen des Benutzers hinzu.
//   Ohne Anmeldung führt er zur Anmeldung, die Maschine wird danach automatisch hinzugefügt.
//   Treffer aus EPREL werden vom Backend dabei zuerst in unseren Katalog übernommen.
export default function ProduktKarte({
    produkt,
    benutzer,
    meineProduktIds,
    onHinzufuegen,
    onAnmelden,
    ausgewaehlt = false,
    auswahlVoll = false,
    umschalten,
}) {

    // wird gesetzt, sobald das Hinzufügen geklappt hat (bei EPREL-Treffern gibt es noch keine produkt_id)
    const [hinzugefuegt, setHinzugefuegt] = useState(false);
    const [laden, setLaden] = useState(false);
    const [fehler, setFehler] = useState("");

    const imKonto = hinzugefuegt
        || (produkt.produkt_id != null && meineProduktIds?.has(produkt.produkt_id));

    async function handleHinzufuegen() {
        setLaden(true);
        setFehler("");
        try {
            const antwort = await onHinzufuegen(produkt);
            // null: die Anmeldung war abgelaufen, die App hat zur Anmeldung gewechselt
            if (antwort) setHinzugefuegt(true);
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

            {/*Für den Vergleich auswählen, höchstens zwei Maschinen*/}
            {umschalten && (
                <button
                    type="button"
                    className="pf-vergleichen"
                    aria-pressed={ausgewaehlt}
                    disabled={auswahlVoll && !ausgewaehlt}
                    onClick={() => umschalten(produkt)}
                >
                    {ausgewaehlt ? "✓ ausgewählt" : "vergleichen"}
                </button>
            )}

            {imKonto ? (
                <p className="pf-gespeichert">In deinen Maschinen ✓</p>
            ) : benutzer ? (
                <button
                    type="button"
                    className="pf-speichern"
                    onClick={handleHinzufuegen}
                    disabled={laden}
                >
                    {laden ? "Wird hinzugefügt …" : "Zu meinen Maschinen hinzufügen"}
                </button>
            ) : (
                <button
                    type="button"
                    className="pf-speichern"
                    onClick={() => onAnmelden(produkt)}
                >
                    Anmelden und hinzufügen
                </button>
            )}

            {fehler && <p className="pf-fehler">{fehler}</p>}
        </div>
    );
}
