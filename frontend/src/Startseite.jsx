// Bilder vorher importieren
import logo from './assets/Logo.png'
import search from './assets/Lupe.png'
import tool from './assets/Werkzeug.png'
import user from './assets/Benutzerbutton.png'
import './Startseite.css'

// Anzeige des Logos
function Logo() {
    return <img src={logo} width="260" alt="Logo" />;
}

// Bild für den Produktfinder
function Search() {
    return <img src={search} width="100" alt="Produktfinder" />;
}

// Bild für das Werkzeug
function Tool() {
    return <img src={tool} width="100" alt="Wartungsfragen" />;
}

// Bild für den Benutzer
function User() {
    return <img src={user} width="20" alt="Benutzerprofil" />;
}

// setSeite und benutzer kommen von App.jsx
export default function Startseite({ setSeite, benutzer }) {

    // müssen innerhalb von Startseite stehen, da sie setSeite benötigen
    function handleClickSearch() {
        setSeite("produktfinder");
    }

    function handleClickTool() {
        setSeite("wartung");
    }

    // Angemeldet: direkt zum Konto, sonst zur Anmeldung
    function handleClickUser() {
        setSeite(benutzer ? "benutzer" : "anmeldung");
    }

    return (
        // Seite bzw. Klasse angeben wegen Design
        <section className="startseite">

            <div className="header">
                <Logo />
            </div>

            <button className="button-icon-benutzer" onClick={handleClickUser}>
                <User />
                <span className="benutzer-button">
                    Mein Konto
                </span>
            </button>

            <h1 className="haupttitel">
                Wie kann ich dir helfen?
            </h1>

            {/* Wechsel auf die anderen Seiten bei einem Klick */}
            <div className="button-container">

                <button className="auswahl-button produktfinder" onClick={handleClickSearch}>
                    <Search />
                    <span className="button-titel">
                        Produktfinder
                    </span>

                    <span className="button-text">
                        Finde die passende Waschmaschine
                    </span>
                </button>

                <button className="auswahl-button wartung" onClick={handleClickTool}>
                    <Tool />
                    <span className="button-titel">
                        Wartungsfragen
                    </span>

                    <span className="button-text">
                        Finde die Lösung für das Problem
                    </span>
                </button>
            </div>
        </section>
    );
}
