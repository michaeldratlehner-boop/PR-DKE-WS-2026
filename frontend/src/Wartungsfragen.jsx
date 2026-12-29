import { useEffect, useRef, useState } from 'react';
import { frageWartung, speichereAusEprel, sucheAnleitung, sucheProdukteMitText, uploadAnleitung } from './api.js';
import './Wartungsfragen.css';

// Maschine über Hersteller/Modell suchen (Datenbank und EPREL) und auswählen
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
            // Treffer aus unserer Datenbank zuerst, dann die aus EPREL
            const alle = [...daten.treffer, ...(daten.treffer_eprel || [])];
            setTreffer(alle);
            setMeldung(daten.meldung || (alle.length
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
            <h3>Waschmaschine suchen</h3>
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

// Fragen zur ausgewählten Maschine. Zuerst wird ihre Anleitung geprüft und bei Bedarf gesucht.
function Wartungsdialog({ produktId, wechseln, benutzer, ladeMaschinen }) {
    const [anleitung, setAnleitung] = useState(null);
    const [suchlauf, setSuchlauf] = useState(0);
    const [status, setStatus] = useState("Anleitung wird geprüft und bei Bedarf im Web gesucht …");
    const [sucht, setSucht] = useState(true);
    const [frage, setFrage] = useState("");
    const [verlauf, setVerlauf] = useState([]);
    const [fehler, setFehler] = useState("");
    const [laden, setLaden] = useState(false);
    const [upload, setUpload] = useState(false);

    // React kann denselben Effekt erneut starten, während die PDF noch geladen wird.
    // Die laufende Suche wird deshalb gemerkt und nicht doppelt gestartet.
    const laufendeSuche = useRef(null);
    useEffect(() => {
        let aktiv = true;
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
        setSuchlauf((alt) => alt + 1);
    }

    // Eigenes PDF hochladen, wenn die automatische Suche nichts gefunden hat
    async function pdfHochladen(event) {
        const datei = event.target.files[0];
        event.target.value = "";
        if (!datei) return;
        setUpload(true);
        setStatus("PDF wird eingelesen …");
        try {
            await uploadAnleitung(datei, anleitung.hersteller, anleitung.modell, benutzer?.token, produktId);
            // Angemeldet: Das Backend hat die Maschine dem Konto hinzugefügt, Liste neu laden
            if (benutzer?.token && ladeMaschinen) await ladeMaschinen();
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

export default function Wartungsfragen({
    setSeite, benutzer, aktuelleMaschineId, setAktuelleMaschineId, maschinen = [], ladeMaschinen,
}) {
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
                            benutzer={benutzer} ladeMaschinen={ladeMaschinen}
                            wechseln={() => setAktuelleMaschineId(null)} />
                        : <>
                            <div>
                                {/* Die eigenen Maschinen (nur mit Anmeldung) */}
                                {maschinen.length > 0 && (
                                    <div className="wf-links">
                                        <h3>Meine Waschmaschinen</h3>
                                        {maschinen.map((maschine) => (
                                            <button type="button" className="wf-datei-auswahl"
                                                key={maschine.produkt_id}
                                                onClick={() => setAktuelleMaschineId(maschine.produkt_id)}>
                                                {maschine.hersteller} {maschine.modell}
                                                {maschine.hat_anleitung === false && " (Anleitung fehlt noch)"}
                                            </button>
                                        ))}
                                    </div>
                                )}
                                <MaschinenSuche auswaehlen={setAktuelleMaschineId} />
                            </div>
                            <p>Wähle zuerst deine Waschmaschine aus. Antworten beziehen sich auf die Anleitung dieses Modells.</p>
                        </>}
                </div>
            </div>
            <p className="wf-ki-hinweis">Sie sprechen mit einer KI (EU AI Act, Art. 50)</p>
        </section>
    );
}
