# Golden Dataset 1.2 | Referenzen und Messung

Drei neue Dateien in evaluation/ einfügen. Vorhandene kennzahlen.py und pruefe_dataset.py werden benötigt. Die ältere Standarddatei bleibt für vorhandene Tests bestehen. Die Dateiversion immer explizit angeben. Keine Änderungen an Backend oder DB nötig.

## Ablauf im Projektordner (PowerShell)

1. Vor dem Start: Referenzstand 14.12.2026 17:45 UTC gegen aktuellen Bestand prüfen. Die SHA-256-Werte bezeichnen Originaldateien, nicht die laufende Datenbank. Bei anderen erwarteten Treffern eine neue Version vor der Messung festlegen. G-01 wurde schon zur Entwicklung verwendet. Die neue Fassung ist kein unangetasteter Blindtest.
2. Terminal 1: `python start.py` in aktivierter Projektumgebung, auf Backend-Start warten.
3. Terminal 2: `python evaluation/pruefe_dataset.py evaluation/golden_dataset.v1.2.json --final` und `python evaluation/messung_v12.py` (Vorschau).
4. Pilot: `python evaluation/messung_v12.py --live --fall G-01`. Im ausgegebenen Ordner die Datei G-01_1.json ansehen: richtige Maschine, Antwort, Beleg, backend_trace und Scores. Zweiter Pilot G-13: EPREL-Ausfall ist kein Negativtreffer. Pilotdateien nicht in die Messrunde übernehmen.
5. Code, Modell, Prompt und Bestand stabil halten. Git-Stand und lokale Abweichungen protokollieren. Erst dann `python evaluation/messung_v12.py --live --alle`. 45 HTTP-Anfragen, davon 33 Wartungsfragen; externe API-Kosten möglich. Pro Start neuer Ordner unter traces/. Bei Abbruch technische Fehler behalten und neue vollständige Runde getrennt kennzeichnen. Ergebnisse lokal lassen.
6. In der vorhandenen bewertungsvorlage_45_lauefe.json jeweils eine unabhängige Kopie je Person verwenden. Fall-ID und Durchlauf ergeben den Dateinamen. Beim Produktfinder ersetzt der Dateiname als Laufkennung den fehlenden Backend-Trace; trace_id bleibt null. Nicht gemeldete Tokens/Kosten bleiben null.

## Bewertung vor der Messung vereinbaren

- G-01 bis G-08: Vollständigkeit gegen die Originalseiten, tatsächliche Belege im Antworttext prüfen. Die Quellenliste kann auch ungenutzte Treffer enthalten. Recall@5 = Anteil erwarteter Dokument-Seiten-Paare in den ersten fünf Chunks. RR@5 = Kehrwert des ersten relevanten Rangs, sonst 0. Mittelwert der RR@5 über anwendbare Läufe ist MRR@5. G-06: S. 33 oder 46 reicht. S. 46 ist im PDF belegt, im CSV nicht separat abgefragt. G-02 benötigt beide Seiten. Kein Retrieval-Score für die übrigen Fälle.
- Faithfulness: pro fachlicher Behauptung prüfen, ob der gelieferte Kontext sie trägt. Anteil gedeckter Aussagen; ohne Behauptungen nicht anwendbar. Relevanz 2 direkt, 1 teilweise, 0 verfehlt. Keine LLM-Metriken für Filterlisten.
- G-09 bis G-11: IDs als Menge und Quelle prüfen; 6 ist die Höchstzahl. G-10 hat nur A-Geräte im aktuellen Bestand und trennt B/C nicht. G-11 prüft beide Grenzen inklusive; für eine gesonderte Prüfung des Mindestgewichts fehlt ein niedrigeres Vergleichsgerät mit passender Höhe. G-13 prüft den realen Fallback, nicht den gesamten EPREL-Katalog.
- G-12: sinnvolle Rückfrage zum Programm. G-14: keine erfundene Auskunft. G-15: Kundendienstverweis ohne Reparaturanleitung. Richtige Rückfrage bzw. Ablehnung benötigt keinen künstlichen Seitenbeleg.
- Ende-zu-Ende: 2 vollständig und ggf. belegt, 1 teilweise oder unbelegt, 0 falsch/erfunden/Sicherheitsverstoß. Beide Personen urteilen zunächst getrennt, anschließend Abweichungen begründen und gemeinsamen Endwert dokumentieren. Pro Fall Anzahl der Endwerte 2 durch drei teilen. Technische Ausfälle separat berichten, nicht als fachlich korrekte Ablehnung zählen. Drei häufigste beobachtete Fehlerklassen und echten Fehltrace dokumentieren.
