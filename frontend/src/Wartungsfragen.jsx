
import {useState, useRef} from 'react';
import { frageWartung, uploadAnleitung } from './api.js';
import { useEffect, useRef, useState } from 'react';
import { frageWartung, speichereAusEprel, sucheAnleitung, sucheProdukteMitText, uploadAnleitung } from './api.js';
import './Wartungsfragen.css';

export default function Wartungsfragen({ setSeite, benutzer, aktuelleMaschineId, maschinen, ladeMaschinen }) {
function MaschinenSuche({ auswaehlen }) {
    const [suchtext, setSuchtext] = useState("");
    const [treffer, setTreffer] = useState([]);
    const [meldung, setMeldung] = useState("");
    const [laden, setLaden] = useState(false);

    async function suchen(event) {
        event.preventDefault();
        setLaden(true);
        setMeldung("Waschmaschine wird gesucht …");
        setTreffer([]);
        try {
            const daten = await sucheProdukteMitText(suchtext.trim());
            setTreffer(daten.treffer);
            setMeldung(daten.meldung || (daten.treffer.length
                ? "Wähle dein Modell aus."
                : "Keine Waschmaschine gefunden. Prüfe die Modellnummer auf dem Typenschild."));
        } catch (error) {
            setMeldung(error.message);
        } finally {
            setLaden(false);
        }
    }

    async function uebernehmen(maschine) {
        setLaden(true);
        try {
            if (!maschine.produkt_id) {
                setMeldung("Maschine wird aus EPREL übernommen …");
                maschine = await speichereAusEprel(maschine.eprel_nummer);
            }
            auswaehlen(maschine.produkt_id);
        } catch (error) {
            setMeldung(error.message);
        } finally {
            setLaden(false);
        }
    }

    return (
        <div className="wf-links">
            <h3>Waschmaschine auswählen</h3>
            <form className="wf-links" onSubmit={suchen}>
                <label htmlFor="wf-suchtext">Hersteller oder Modellnummer</label>
                <input id="wf-suchtext" placeholder="z. B. Bosch WGG244ZR10"
                    value={suchtext} disabled={laden} onChange={(e) => {
                        setSuchtext(e.target.value);
                        setTreffer([]);
                        setMeldung("");
                    }} />
                <button className="wf-upload-button" disabled={laden || suchtext.trim().length < 2}>
                    Maschine suchen
                </button>
            </form>
            <p className="wf-dateiname" role="status">{meldung}</p>
            {treffer.map((maschine) => (
                <button type="button" className="wf-datei-auswahl" disabled={laden}
                    key={maschine.produkt_id ?? maschine.eprel_nummer}
                    onClick={() => uebernehmen(maschine)}>
                    {maschine.hersteller} {maschine.modell}
                </button>
            ))}
        </div>
    );
}

function Wartungsdialog({ produktId, wechseln, benutzer }) {
    const [anleitung, setAnleitung] = useState(null);
    const [suchlauf, setSuchlauf] = useState(0);
    const [status, setStatus] = useState("Anleitung wird geprüft und bei Bedarf im Web gesucht …");
    const [sucht, setSucht] = useState(true);
    const [frage, setFrage] = useState("");
    const [verlauf, setVerlauf] = useState([]);
    const [fehler, setFehler] = useState("");
    const [laden, setLaden] = useState(false);
    const [upload, setUpload] = useState(false);

    // Referenz auf das Datei-Eingabefeld
    const dateiInput = useRef(null);

    //Informationen zur Waschmaschine, die neu hochgeladen werden
    const [hersteller, setHersteller] = useState("");
    const [modell, setModell] = useState("");

    // Status für den PDF-Upload
    const [uploadLaden, setUploadLaden] = useState(false);
    const [uploadStatus, setUploadStatus] = useState("");

    // Eine gerade hochgeladene Maschine, falls sie noch nicht in der Liste steht
    // (ohne Anmeldung gibt es keine Liste)
    const [neueMaschine, setNeueMaschine] = useState(null);

    // Die gewählte Maschine aus der Liste, um auf eine fehlende Anleitung hinzuweisen
    const gewaehlt = maschinen.find((m) => String(m.produkt_id) === produktId);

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
    const laufendeSuche = useRef(null);
    useEffect(() => {
        let aktiv = true;
        // React kann denselben Effekt erneut starten, während die PDF noch geladen wird.
        if (laufendeSuche.current?.suchlauf !== suchlauf || laufendeSuche.current.produktId !== produktId) {
            laufendeSuche.current = { produktId, suchlauf, antwort: sucheAnleitung(produktId) };
        }
        laufendeSuche.current.antwort.then((daten) => {
            if (aktiv) {
                setAnleitung(daten);
                setStatus(daten.meldung);
            }
        }).catch((error) => {
            if (aktiv) setStatus(error.message);
        }).finally(() => {
            if (aktiv) setSucht(false);
        });
        return () => { aktiv = false; };
    }, [produktId, suchlauf]);

    function erneutSuchen() {
        setSucht(true);
        setStatus("Anleitung wird gesucht …");
        setSuchlauf(suchlauf + 1);
    }

    async function pdfHochladen(event) {
        const datei = event.target.files[0];
        event.target.value = "";
        if (!datei) return;
        setUpload(true);
        setStatus("PDF wird eingelesen …");
        try {
            await uploadAnleitung(datei, anleitung.hersteller, anleitung.modell, benutzer?.token, produktId);
            erneutSuchen();
        } catch (error) {
            setStatus(error.message);
        } finally {
            setUpload(false);
        }
    }

    async function fragen(event) {
        event.preventDefault();
        const text = frage.trim();
        if (!anleitung?.bereit || text.length < 3 || laden) return;
        setLaden(true);
        setFehler("");
        try {
            const daten = await frageWartung(text, produktId);
            setVerlauf((alt) => [...alt, { frage: text, antwort: daten.antwort }]);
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

            // Angemeldet: Das Backend hat die Maschine dem Konto hinzugefügt, Liste neu laden
            if (benutzer?.token) await ladeMaschinen();
            else setNeueMaschine({ id: String(daten.produkt_id), name: `${daten.hersteller} ${daten.modell}` });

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
        <>
            <div className="wf-links">
                <h3>{anleitung ? `${anleitung.hersteller} ${anleitung.modell}` : "Ausgewählte Waschmaschine"}</h3>
                <button type="button" className="wf-datei-auswahl" onClick={wechseln}>Maschine wechseln</button>
                <p className="wf-dateiname" role="status">{status}</p>
                {anleitung?.url && <a href={anleitung.url} target="_blank" rel="noreferrer">Anleitung öffnen</a>}
                {!sucht && !anleitung?.bereit && (
                    <>
                        {anleitung?.hersteller_seite && (
                            <a href={anleitung.hersteller_seite} target="_blank" rel="noreferrer">
                                Anleitung bei {anleitung.hersteller} suchen
                            </a>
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

                            {/* Gerade hochgeladene Maschine ohne Konto */}
                            {neueMaschine && !maschinen.some((m) => String(m.produkt_id) === neueMaschine.id) && (
                                <option value={neueMaschine.id}>{neueMaschine.name}</option>
                            )}

                            {/* Für jede eigene Waschmaschine einen Eintrag anzeigen. */}
                            {maschinen.map((maschine) => (
                                <option
                                    key={maschine.produkt_id ?? maschine.id}
                                    value={maschine.produkt_id ?? maschine.id}
                                >
                                    {maschine.hersteller} {maschine.modell}
                                </option>
                            ))}
                        </select>

                        {gewaehlt && gewaehlt.hat_anleitung === false && (
                            <p className="wf-dateiname">
                                Für diese Maschine ist noch keine Anleitung hinterlegt.
                                Lade sie hier hoch, damit ich Fragen beantworten kann.
                            </p>
                        )}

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
                        <button type="button" className="wf-upload-button" disabled={upload}
                            onClick={erneutSuchen}>Erneut suchen</button>
                        {anleitung && <label>Eigene Anleitung hochladen
                            <input type="file" accept=".pdf,application/pdf" disabled={upload}
                                onChange={pdfHochladen} />
                        </label>}
                    </>
                )}
            </div>
            <div className="wf-rechts">
                <h1 className="wf-haupttitel">Welche Frage hast du zu deiner Maschine?</h1>
                {verlauf.map((eintrag, index) => (
                    <div className="wf-antwort" key={index}>
                        <p><strong>Frage:</strong> {eintrag.frage}</p>
                        <p><strong>Antwort:</strong> {eintrag.antwort}</p>
                    </div>
                ))}
                <form className="wf-formular" onSubmit={fragen}>
                    <div className="wf-fragenkasten">
                        <textarea className="wf-eingabe" aria-label="Wartungsfrage"
                            placeholder="Stelle deine Frage …" value={frage} maxLength={1500}
                            disabled={!anleitung?.bereit || laden} onChange={(e) => setFrage(e.target.value)} />
                        <div className="wf-aktionen">
                            <button className="wf-senden" disabled={!anleitung?.bereit || laden || frage.trim().length < 3}>
                                {laden ? "Antwort wird erstellt …" : "Antworten finden"}
                            </button>
                        </div>
                    </div>
                </form>
                {fehler && <p className="wf-fehler" role="alert">{fehler}</p>}
            </div>
        </>
    );
}

export default function Wartungsfragen({ setSeite, benutzer, aktuelleMaschineId, setAktuelleMaschineId }) {
    return (
        <section className="wf-seite">
            <div className="wf-layout">
                <div className="wf-navigation">
                    <button className="wf-zurueck" onClick={() => setSeite("start")}>zurück</button>
                    <div className="wf-titel">Wartungsfragen</div>
                </div>
                <div className="wf-spalten">
                    {aktuelleMaschineId
                        ? <Wartungsdialog key={aktuelleMaschineId} produktId={aktuelleMaschineId}
                            benutzer={benutzer} wechseln={() => setAktuelleMaschineId(null)} />
                        : <>
                            <MaschinenSuche auswaehlen={setAktuelleMaschineId} />
                            <p>Wähle zuerst deine Waschmaschine aus. Antworten beziehen sich auf die Anleitung dieses Modells.</p>
                        </>}
                </div>
            </div>
            <p className="wf-ki-hinweis">Sie sprechen mit einer KI (EU AI Act, Art. 50)</p>
        </section>
    );
}
