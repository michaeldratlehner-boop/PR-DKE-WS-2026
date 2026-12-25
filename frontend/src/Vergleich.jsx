import { schluessel, zeige } from './anzeige.js';

// Die Zeilen der Tabelle: Beschriftung, Feld aus dem Backend und Einheit
const ZEILEN = [
    { titel: "Preis", feld: "preis_eur", einheit: " €" },
    { titel: "Bauart", feld: "bauart" },
    { titel: "Kapazität", feld: "kapazitaet_kg", einheit: " kg" },
    { titel: "Energieklasse", feld: "energieklasse" },
    { titel: "Strom für 100 Wäschen", feld: "energie_kwh_100", einheit: " kWh" },
    { titel: "Wasser pro Wäsche", feld: "wasser_liter_zyklus", einheit: " Liter" },
    { titel: "Schleuderdrehzahl", feld: "schleuder_upm", einheit: " U/min" },
    { titel: "Schleuderklasse", feld: "schleuderklasse" },
    { titel: "Lautstärke beim Schleudern", feld: "geraeusch_db", einheit: " dB" },
    { titel: "Geräuschklasse", feld: "geraeuschklasse" },
    { titel: "Dauer Eco 40-60", feld: "eco_dauer_min", einheit: " min" },
    { titel: "Breite", feld: "breite_cm", einheit: " cm" },
    { titel: "Höhe", feld: "hoehe_cm", einheit: " cm" },
    { titel: "Tiefe", feld: "tiefe_cm", einheit: " cm" },
];

// Ist zu dieser Maschine mindestens ein Wert bekannt?
function hatDaten(maschine) {
    return ZEILEN.some((zeile) => zeige(maschine[zeile.feld]) !== "-");
}

{/*Stellt zwei ausgewählte Waschmaschinen nebeneinander dar.
   "auswahl" ist die Liste der gewählten Maschinen (höchstens zwei).*/}
export default function Vergleich({ auswahl, umschalten }) {
    if (auswahl.length === 0) return null;

    // Zeilen weglassen, zu denen wir bei keiner der Maschinen etwas wissen
    const zeilen = ZEILEN.filter((zeile) =>
        auswahl.some((maschine) => zeige(maschine[zeile.feld]) !== "-"));

    return (
        <section className="pf-vergleich">
            <h2 className="pf-ergebnisse-titel">Vergleich</h2>

            {auswahl.length === 1 && (
                <p className="pf-hinweis">
                    Wähle noch eine zweite Maschine aus. Du kannst dafür auch neu suchen.
                </p>
            )}

            <table className="pf-tabelle">
                <thead>
                    <tr>
                        <td></td>
                        {auswahl.map((maschine) => (
                            <th key={schluessel(maschine)} scope="col">
                                {maschine.hersteller} {maschine.modell}
                                <button type="button" onClick={() => umschalten(maschine)}>
                                    entfernen
                                </button>
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {zeilen.map((zeile) => (
                        <tr key={zeile.feld}>
                            <th scope="row">{zeile.titel}</th>
                            {auswahl.map((maschine) => (
                                <td key={schluessel(maschine)}>
                                    {zeige(maschine[zeile.feld], zeile.einheit)}
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>

            {auswahl.filter((maschine) => !hatDaten(maschine)).map((maschine) => (
                <p className="pf-hinweis" key={schluessel(maschine)}>
                    Zu {maschine.hersteller} {maschine.modell} haben wir noch keine technischen Daten.
                </p>
            ))}
        </section>
    );
}
