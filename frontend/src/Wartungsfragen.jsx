
import {useState, useRef, useEffect} from 'react';
import { frageWartung, uploadAnleitung, holeMeineMaschinen} from './api.js';
import './Wartungsfragen.css';

export default function Wartungsfragen({ setSeite, benutzer, aktuelleMaschineId }) {

    // Speichert die eingegebene Frage
    const [frage, setFrage] = useState("");

    // Speichert den Namen der ausgewählten PDF-Datei
    const [datei, setDatei] = useState(null);

    // Speichert alle bisherigen Fragen und Antworten
    const [verlauf, setVerlauf] = useState([]);

    // Speichert eine mögliche Fehlermeldung
    const [fehler, setFehler] = useState("");

    // Zeigt an, ob die Anfrage gerade verarbeitet wird
    const [laden, setLaden] = useState(false);

    // Übernimmt die Maschine, die unter Mein Konto, Benutzerseite ausgewählt wurde
    const [produktId, setProduktId] = useState(
        String(aktuelleMaschineId ?? "")
    );

    // Referenz auf das Datei-Eingabefeld
    const dateiInput = useRef(null);

    //Informationen zur Waschmaschine, die neu hochgeladen werden
    const [hersteller, setHersteller] = useState("");
    const [modell, setModell] = useState("");

    // Status für den PDF-Upload
    const [uploadLaden, setUploadLaden] = useState(false);
    const [uploadStatus, setUploadStatus] = useState("");

    // Speichert die Waschmaschinen des angemeldeten Benutzers
    const [maschinen, setMaschinen] = useState([]);

    /* Paket A fehlt noch: Maschinenliste später aktualisieren
    // Maschinen laden, wenn der Benutzer angemeldet ist
    useEffect(() => {

        // Ohne Anmeldung keine gespeicherten Maschinen laden
        if (!benutzer?.token) {
            setMaschinen([]);
            return;
        }

        async function ladeMaschinen() {
            try {
                // Token zeigt dem Backend, zu welchem Benutzer die Maschinen gehören
                const daten = await holeMeineMaschinen(benutzer.token);
                setMaschinen(daten);
            } catch (error) {
                setFehler(error.message);
            }
        }

        ladeMaschinen();

    }, [benutzer?.token]);
    */

    // Zurück zur Startseite
    function handleClickBack() {
        setSeite("start");
    }

    // Betriebsanleitung auswählen
    function handleUpload() {
        dateiInput.current.click();
    }

    // Ausgewählte Datei speichern
    function handleFileChange(event) {
        const selectedFile = event.target.files[0];

        if (selectedFile) {
            setDatei(selectedFile);
        }
    }

    //Ausgewählte Datei wieder entfernen
    function handleDeleteFile() {
        setDatei(null);
        dateiInput.current.value = ""
    }

    // Frage absenden
    async function handleSubmit(event) {
        // Verhindert, dass die Webseite beim Absenden neu geladen wird
        event.preventDefault();

        if (!produktId) {
            setFehler("Bitte zuerst eine Waschmaschine auswählen.");
            return;
        }

        //überprüfen, ob etwas eingegeben wurde
        if (frage.trim().length < 3) {
            setFehler("Bitte eine Frage mit mindestens 3 Zeichen eingeben.");
            return;
        }
        setLaden(true);
        setFehler("");

        // Frage zwischenspeichern
        const gestellteFrage = frage.trim();

        try {
            // Anfrage an das Backend senden -> Anwendung der Funktion aus api.js
            //await, da es auf das Ergebnis wartet
            const daten = await frageWartung(
                frage,
                Number(produktId)
            );

            // Frage und Antwort zum bisherigen Verlauf hinzufügen
            setVerlauf((bisher) => [
                ...bisher,
                {
                    frage: gestellteFrage,
                    antwort: daten.antwort
                }
            ]);

            // Eingabefeld nach erfolgreicher Antwort leeren
            setFrage("");

        } catch (error) {
            setFehler(error.message);

        } finally {
            setLaden(false);
        }
    }

    // Betriebsanleitung hochladen
    async function handleFileUpload() {
        //Kein Upload , wenn keine Datei ausgewählt wurde
        if (!datei) return;

        if (!hersteller.trim() || !modell.trim()) {
            setFehler("Bitte Hersteller und Modell eingeben.");
            return;
        }

        setUploadLaden(true);
        setFehler("");
        setUploadStatus("");

        try {
            // PDF, Hersteller, Modell und Token an Backend senden
            const daten = await uploadAnleitung(
                datei,
                hersteller,
                modell,
                benutzer?.token
            );

            /* Paket A fehlt noch: Maschinenliste später aktualisieren
            // Gespeicherte Waschmaschinen erneut aus dem Backend laden
            const meineMaschinen = await holeMeineMaschinen(benutzer.token);
            setMaschinen(meineMaschinen);
    */

            // Neue Maschine automatisch auswählen
            setProduktId(String(daten.produkt_id));

            // Erfolgsmeldung
            setUploadStatus(
                `${daten.hersteller} ${daten.modell} wurde erfolgreich hochgeladen.`
            );

            // Eingabefelder zurücksetzen
            setDatei(null);
            setHersteller("");
            setModell("");
            dateiInput.current.value = "";

        } catch (error) {
            setFehler(error.message);

        } finally {
            setUploadLaden(false);
        }
    }

    return (
        <section className="wf-seite">
            <div className="wf-layout">

                {/* Navigation mit zurückButton und Info gleich wie bei Produktfinder */}
                <div className="wf-navigation">
                    <button
                        className="wf-zurueck"
                        onClick={handleClickBack}
                    >
                        zurück
                    </button>

                    <div className="wf-titel">
                        Wartungsfragen
                    </div>
                </div>

                {/* Inhaltsbereich aufgeteilt in 2 Spalten*/}
                <div className="wf-spalten">

                    {/* Linke Spalte */}
                    <div className="wf-links">

                        <h3>Waschmaschine</h3>

                        <select
                            className="wf-produkt-id"
                            value={produktId}
                            onChange={(event) => setProduktId(event.target.value)}
                        >
                            <option value="">Maschine auswählen</option>

                            {/* Für jede eigene Waschmaschine einen Eintrag anzeigen. */}
                            {maschinen.map((maschine) => (
                                <option
                                    key={maschine.produkt_id ?? maschine.id}
                                    value={maschine.produkt_id ?? maschine.id}
                                >
                                    ID {maschine.produkt_id ?? maschine.id} – {maschine.hersteller} {maschine.modell}
                                </option>
                            ))}
                        </select>

                        <p className="wf-upload-titel">Neue Anleitung hochladen</p>

                        <input
                            type="text"
                            placeholder="Hersteller"
                            value={hersteller}
                            onChange={(event) => setHersteller(event.target.value)}
                        />

                        <input
                            type="text"
                            placeholder="Modell"
                            value={modell}
                            onChange={(event) => setModell(event.target.value)}
                        />

                        <input
                            type="file"
                            accept=".pdf,application/pdf"
                            ref={dateiInput}
                            onChange={handleFileChange}
                            style={{ display: "none" }}
                        />

                        <button
                            type="button"
                            className="wf-datei-auswahl"
                            onClick={handleUpload}
                            disabled={uploadLaden}
                        >
                            PDF auswählen
                        </button>

                        {datei && (
                            <div className="wf-datei">
                                <span>{datei.name}</span>
                                <button
                                    type="button"
                                    onClick={handleDeleteFile}
                                    disabled={uploadLaden}
                                >
                                    Entfernen
                                </button>
                            </div>
                        )}

                        <button
                            type="button"
                            className="wf-upload-button"
                            onClick={handleFileUpload}
                            disabled={uploadLaden || !datei}
                        >
                            {uploadLaden
                                ? "Anleitung wird verarbeitet …"
                                : "Hochladen"}
                        </button>

                        {uploadStatus && (
                            <p className="wf-dateiname">{uploadStatus}</p>
                        )}

                        <p className="wf-login-hinweis">
                            Registriere dich, um deine Waschmaschinen zu speichern
                            und später wieder auszuwählen.
                            Fragen kannst du auch ohne Anmeldung stellen.
                        </p>
                    </div>


                    {/* Rechte Spalte */}
                    <div className="wf-rechts">

                        <h1 className="wf-haupttitel">
                            Wie kann ich dir helfen?
                        </h1>

                        {/* Bisherige Fragen und Antworten */}
                        {verlauf.map((eintrag, index) => (
                            <div className="wf-antwort" key={index}>

                                <p>
                                    <strong>Frage:</strong> {eintrag.frage}
                                </p>

                                <p>
                                    <strong>Antwort:</strong> {eintrag.antwort}
                                </p>

                            </div>
                        ))}
                        {/* Frage eingeben */}
                        <form className="wf-formular" onSubmit={handleSubmit}>
                            <div className="wf-fragenkasten">

                        <textarea
                            className="wf-eingabe"
                            placeholder="Stelle deine Frage..."
                            value={frage}
                            onChange={(event) => setFrage(event.target.value)}
                        />

                                <div className="wf-aktionen">
                                    <button
                                        type="submit"
                                        className="wf-senden"
                                        disabled={laden}
                                    >
                                        {laden ? "Antwort wird erstellt..." : "Antworten finden"}
                                    </button>
                                </div>

                            </div>
                        </form>

                        {/* Fehlermeldung */}
                        {fehler && (
                            <p className="wf-fehler">{fehler}</p>
                        )}

                    </div>
                </div>
            </div>

            {/*KI-HInweis*/}
            <p className="wf-ki-hinweis">
                Sie sprechen mit einer KI (EU AI Act, Art. 50)
            </p>
        </section>
    );

}
