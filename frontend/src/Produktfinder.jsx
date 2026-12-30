import { useState, useEffect } from 'react';
import { sucheProdukte, sucheProdukteMitText, holeHersteller } from './api.js';
import { schluessel } from './anzeige.js';
import ProduktKarte from './ProduktKarte.jsx';
import Vergleich from './Vergleich.jsx';
import './Produktfinder.css';

// Produktfinder: Suche über die Auswahlfelder ODER über ein Textfeld.
// Das Backend sucht immer erst in unserer Datenbank und nur, wenn dort nichts
// ist, in der EU-Datenbank EPREL.
export default function Produktfinder({ setSeite, benutzer, meineMaschinen = [], kontoMeldung, onHinzufuegen, onAnmelden }) {

    // IDs der Maschinen im Konto, damit die Karten "In deinen Maschinen" zeigen können
    const meineProduktIds = new Set(meineMaschinen.map((m) => m.produkt_id));

    // Gemeinsame Angaben für jede Karte
    const kartenFunktionen = { benutzer, meineProduktIds, onHinzufuegen, onAnmelden };

    // Speichert die ausgewählten Filter
    const [filter, setFilter] = useState({
        hersteller: "",
        bauart: "",
        energieklasse: "",
        kapazitaet: "",
        hoehe: ""
    });

    // Text der freien Suche, z.B. "Miele WK 770"
    const [suchtext, setSuchtext] = useState("");

    // null = noch nicht gesucht, sonst die Liste der Treffer vom Backend
    const [treffer, setTreffer] = useState(null);
    // weitere Treffer aus EPREL
    const [trefferEprel, setTrefferEprel] = useState([]);
    // zusätzlicher Hinweis vom Backend, z.B. "EU-Datenbank nicht erreichbar"
    const [meldung, setMeldung] = useState("");
    const [hinweis, setHinweis] = useState("");
    const [fehler, setFehler] = useState("");

    const [laden, setLaden] = useState(false);

    const [herstellerListe, setHerstellerListe] = useState([]);

    // Die Maschinen für den Vergleich (höchstens zwei). Bleibt bei einer neuen Suche erhalten.
    const [auswahl, setAuswahl] = useState([]);

    function istAusgewaehlt(produkt) {
        return auswahl.some((p) => schluessel(p) === schluessel(produkt));
    }

    // Klick auf "vergleichen": hinzufügen oder, wenn schon ausgewählt, wieder entfernen
    function umschalten(produkt) {
        if (istAusgewaehlt(produkt)) {
            setAuswahl(auswahl.filter((p) => schluessel(p) !== schluessel(produkt)));
        } else if (auswahl.length < 2) {
            setAuswahl([...auswahl, produkt]);
        }
    }

    // Angaben für den Vergleichsknopf einer Karte
    function vergleichsFunktionen(produkt) {
        return {
            ausgewaehlt: istAusgewaehlt(produkt),
            auswahlVoll: auswahl.length === 2,
            umschalten,
        };
    }

    useEffect(() => {
        holeHersteller()
            .then(setHerstellerListe)
            .catch((e) => setFehler(e.message));
    }, []);

    // Änderungen der Dropdowns speichern
    function handleChange(event) {
        const { name, value } = event.target;

        setFilter({
            ...filter,
            [name]: value
        });
    }

    // Führt eine Suche aus und zeigt das Ergebnis an. Beide Suchwege nutzen das.
    // "suche" ist die Funktion, die das Backend fragt.
    async function sucheUndZeige(suche) {
        setFehler("");
        setLaden(true);
        try {
            const antwort = await suche();
            setTreffer(antwort.treffer);
            setTrefferEprel(antwort.treffer_eprel || []);
            setMeldung(antwort.meldung || "");
            setHinweis(antwort.hinweis);
        } catch (e) {
            // alte Ergebnisse entfernen, damit keine veralteten Karten stehen bleiben
            setTreffer(null);
            setTrefferEprel([]);
            setMeldung("");
            setHinweis("");
            setFehler(e.message);
        } finally {
            setLaden(false);
        }
    }

    // Suche über die Auswahlfelder
    function handleSearch(event) {
        event.preventDefault();
        sucheUndZeige(() => sucheProdukte(filter));
    }

    // Freie Suche über das Textfeld
    function handleTextSuche(event) {
        event.preventDefault();
        if (suchtext.trim().length < 2) {
            setFehler("Bitte mindestens 2 Zeichen eingeben, z.B. Miele WK 770.");
            return;
        }
        sucheUndZeige(() => sucheProdukteMitText(suchtext.trim()));
    }

    return (
        <div className="pf-seite">
            <div className="pf-rahmen">

                {/* Navigation und Überschrift - erste Spalte*/}
                <div className="pf-navigation">

                    <button
                        className="pf-zurueck"
                        onClick={() => setSeite("start")}
                    >
                        zurück
                    </button>

                    <div className="pf-titel">
                        Produktfinder
                    </div>
                </div>

                <div className="pf-inhalt">

                    {/* Weiße Box mit beiden Suchwegen */}
                    <div className="pf-formular">
                        <p>
                            Welche Anforderungen hast du
                            an deine neue Maschine?
                        </p>

                        {/* Suchweg 1: Auswahlfelder */}
                        <form className="pf-filter" onSubmit={handleSearch}>

                            <select
                                name="hersteller"
                                value={filter.hersteller}
                                onChange={handleChange}
                            >
                                <option value="">Hersteller</option>
                                {herstellerListe.map((name) => (
                                    <option key={name} value={name}>{name}</option>
                                ))}
                            </select>

                            <select
                                name="bauart"
                                value={filter.bauart}
                                onChange={handleChange}
                            >
                                <option value="">Bauart</option>
                                <option>Frontlader</option>
                                <option>Toplader</option>
                            </select>

                            <select
                                name="energieklasse"
                                value={filter.energieklasse}
                                onChange={handleChange}
                            >
                                <option value="">Energieklasse</option>
                                <option>A</option>
                                <option>B</option>
                                <option>C</option>
                                <option>D</option>
                                <option>E</option>
                            </select>

                            <select
                                name="kapazitaet"
                                value={filter.kapazitaet}
                                onChange={handleChange}
                            >
                                <option value="">Kapazität</option>
                                <option>6 kg</option>
                                <option>7 kg</option>
                                <option>8 kg</option>
                                <option>9 kg</option>
                                <option>10 kg</option>
                            </select>

                            <select
                                name="hoehe"
                                value={filter.hoehe}
                                onChange={handleChange}
                            >
                                <option value="">Max. Höhe</option>
                                <option>80 cm</option>
                                <option>85 cm</option>
                                <option>90 cm</option>
                            </select>

                            <button
                                type="submit"
                                className="pf-suchen"
                                disabled={laden}
                            >
                                suchen
                            </button>
                        </form>

                        {/* Suchweg 2: freie Suche nach Hersteller und Modell */}
                        <form className="pf-textsuche" onSubmit={handleTextSuche}>
                            <input
                                aria-label="Hersteller und Modell"
                                placeholder="oder direkt suchen, z.B. Miele WK 770"
                                value={suchtext}
                                onChange={(event) => setSuchtext(event.target.value)}
                            />
                            <button
                                type="submit"
                                className="pf-suchen"
                                disabled={laden}
                            >
                                suchen
                            </button>
                        </form>
                    </div>

                    {/* Rückmeldung nach Anmeldung bzw. Registrierung */}
                    {kontoMeldung && <p className="pf-gespeichert">{kontoMeldung}</p>}

                    {/* Ergebnisbereich 3 Spalten */}
                    <h2 className="pf-ergebnisse-titel">
                        Beste Ergebnisse
                    </h2>

                    {laden && <p className="pf-hinweis">Suche läuft …</p>}

                    {treffer !== null && treffer.length > 0 && (
                        <p className="pf-quelle">Aus unserer Datenbank</p>
                    )}

                    <div className="pf-ergebnisse">
                        {treffer === null ? (
                            <>
                                {/* Platzhalter vor der ersten Suche */}
                                <div className="pf-karte"></div>
                                <div className="pf-karte"></div>
                                <div className="pf-karte"></div>
                            </>
                        ) : (
                            treffer.map((p) => (
                                // Treffer aus EPREL haben noch keine produkt_id, schluessel() kennt beide Fälle
                                <ProduktKarte
                                    key={schluessel(p)}
                                    produkt={p}
                                    {...kartenFunktionen}
                                    {...vergleichsFunktionen(p)}
                                />
                            ))
                        )}
                    </div>

                    {trefferEprel.length > 0 && (
                        <>
                            <h2 className="pf-ergebnisse-titel">Weitere aus EPREL</h2>
                            <p className="pf-quelle">
                                Auswahl aus der EU-Datenbank, lässt sich zu deinen Maschinen hinzufügen.
                            </p>
                            <div className="pf-ergebnisse">
                                {trefferEprel.map((p) => (
                                    <ProduktKarte
                                        key={schluessel(p)}
                                        produkt={p}
                                        {...kartenFunktionen}
                                        {...vergleichsFunktionen(p)}
                                    />
                                ))}
                            </div>
                        </>
                    )}

                    {fehler && <p className="pf-fehler">{fehler}</p>}

                    {meldung && <p className="pf-hinweis">{meldung}</p>}

                    {treffer !== null && treffer.length === 0 && trefferEprel.length === 0 && (
                        <p className="pf-hinweis">
                            Keine passende Waschmaschine gefunden!
                            Versuche es mit weniger Filtern.
                        </p>
                    )}

                    <Vergleich auswahl={auswahl} umschalten={umschalten} />

                    {hinweis && <p className="pf-hinweis">{hinweis}</p>}

                </div>
            </div>

            {/*KI-Hinweis*/}
            <p className="wf-ki-hinweis">
                Sie sprechen mit einer KI (EU AI Act, Art. 50)
            </p>
        </div>
    );
}