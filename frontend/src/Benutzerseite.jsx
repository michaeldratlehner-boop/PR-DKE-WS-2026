import './Benutzerseite.css'
import {useState} from 'react';
import {uploadAnleitung} from "./api.js";

{/*Mein Konto: zeigt den angemeldeten Benutzer und seine Waschmaschinen*/}
export default function Benutzerseite({ setSeite, benutzer, onAbmelden, setAktuelleMaschineId, maschinen, ladeMaschinen }) {

    // Speichert den eingegebenen Hersteller und die Modellnummer
    const [herstellerSuche, setHerstellerSuche] = useState("");
    const [modellSuche, setModellSuche] = useState("");

    // Speichert den Link zur Betriebsanleitung
    const [link, setLink] = useState("");

    //Informationen zur Waschmaschine, die neu hochgeladen werden
    const [hersteller, setHersteller] = useState("");
    const [modell, setModell] = useState("");

    // Status für den PDF-Upload
    const [uploadLaden, setUploadLaden] = useState(false);
    const [uploadStatus, setUploadStatus] = useState("");

    // Speichert die ausgewählte PDF-Datei
    const [datei, setDatei] = useState(null);

    // Betriebsanleitung hochladen
    async function handleFileUpload() {

        // Prüfen, ob alle Angaben vorhanden sind
        if (!datei || !hersteller.trim() || !modell.trim()) {
            setUploadStatus("Bitte Hersteller, Modell und PDF angeben.");
            return;
        }

        setUploadLaden(true);
        setUploadStatus("Anleitung wird verarbeitet …");

        try {
            // PDF und Gerätedaten an Martins Backend senden
            await uploadAnleitung(
                datei,
                hersteller,
                modell,
                benutzer?.token
            );
            // Das Backend hat die Maschine dem Konto hinzugefügt: Liste neu laden
            await ladeMaschinen();
            setUploadStatus("Betriebsanleitung erfolgreich hochgeladen.");

            // Eingaben leeren
            setHersteller("");
            setModell("");
            setDatei(null);

        } catch (error) {
            setUploadStatus(error.message);
        } finally {
            setUploadLaden(false);
        }
    }

    return (
        <div className="b-seite">
            <button
                className="b-zurueck"
                onClick={() => setSeite("start")}>
                zurück
            </button>

            <span
                className="haupttitel">
                Mein Konto
            </span>

            {/*zeigt an, wer gerade angemeldet ist*/}
            {benutzer && <p>Angemeldet als {benutzer.email}</p>}

            {/* Benutzer abmelden */}
            <button
                className="b-abmelden"
                onClick={onAbmelden}
            >
                Abmelden
            </button>


            <div className="b-bereich">


                {/* Neue Waschmaschine suchen oder hochladen */}
                <div className="b-feld">
                    <h2>Waschmaschine hinzufügen</h2>

                    <p>
                        Gib den Hersteller und die Modellnummer
                        deiner Waschmaschine ein.
                    </p>

                    {/* Eingabe von Hersteller und Modell */}
                    <div className="b-suche">
                        <input
                            type="text"
                            placeholder="Hersteller (z. B. Bosch)"
                            value={herstellerSuche}
                            onChange={(event) => setHerstellerSuche(event.target.value)}
                        />

                        <input
                            type="text"
                            placeholder="Modellnummer"
                            value={modellSuche}
                            onChange={(event) => setModellSuche(event.target.value)}
                        />
                    </div>

                    {/* Suche wird anschließend mit dem Backend verbunden */}
                    <button className="b-suchen" disabled>
                        Anleitung suchen
                    </button>

                    <p className="b-hinweis">
                        Keine Anleitung gefunden?
                        Du kannst sie auch selbst hochladen.
                    </p>


                    {/* Alternative: Link zur Anleitung einfügen */}
                    <div className="b-link-bereich">
                        <input
                            type="url"
                            placeholder="Link zur Betriebsanleitung einfügen"
                            value={link}
                            onChange={(event) => setLink(event.target.value)}
                        />

                        <button type="button" className="b-link-button" disabled>
                            Link übernehmen
                        </button>
                    </div>

                    <p className="b-oder">oder</p>

                    {/* Eingabe von Hersteller und Modell für PDF hochladen */}
                    <div className="b-suche">
                        <input
                            type="text"
                            placeholder="Hersteller (z. B. Bosch)"
                            value={hersteller}
                            onChange={(event) => setHersteller(event.target.value)}
                        />

                        <input
                            type="text"
                            placeholder="Modellnummer"
                            value={modell}
                            onChange={(event) => setModell(event.target.value)}
                        />
                    </div>


                    {/* Betriebsanleitung als PDF auswählen */}
                    <label className="b-upload">
                        PDF auswählen
                        <input
                            type="file"
                            accept=".pdf,application/pdf"
                            hidden
                            onChange={(event) => {
                                setDatei(event.target.files[0] || null);
                                event.target.value = "";
                            }}
                        />
                    </label>

                    {/* Ausgewählte Datei anzeigen */}
                    {datei && <p>Ausgewählt: {datei.name}</p>}

                    {/* PDF an das Backend senden */}
                    <button
                        type="button"
                        className="b-hochladen"
                        onClick={handleFileUpload}
                        disabled={uploadLaden || !datei}
                    >
                        {uploadLaden ? "Anleitung wird verarbeitet …" : "Hochladen"}
                    </button>

                    {/* Ergebnis anzeigen */}
                    {uploadStatus && <p>{uploadStatus}</p>}


                </div>


                {/* Übersicht der gespeicherten Waschmaschinen */}
                <div className="b-feld">
                    <h2>Meine Waschmaschinen</h2>

                    {/* Für jede gespeicherte Maschine einen Button anzeigen, um anschließend zu den fragen zu kommen */}
                    {maschinen.map((maschine) => (
                        <button
                            type="button"
                            className="b-maschine"
                            key={maschine.produkt_id ?? maschine.id}
                            onClick={() => {
                                // Maschine auswählen und Wartungsfragen öffnen
                                setAktuelleMaschineId(maschine.produkt_id ?? maschine.id);
                                setSeite("wartung");
                            }}
                        >
                            {maschine.hersteller} {maschine.modell}
                            {maschine.hat_anleitung === false && (
                                <small> – noch keine Anleitung</small>
                            )}
                        </button>
                    ))}

                    {maschinen.length === 0 && (
                        <p>Du hast noch keine Waschmaschine gespeichert.</p>
                    )}
                </div>


            </div>

        </div>
    );
}