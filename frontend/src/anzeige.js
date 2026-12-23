// Zeigt einen Wert an oder einen Strich, wenn er fehlt
export function zeige(wert, einheit = "") {
    return wert === null || wert === undefined ? "-" : `${wert}${einheit}`;
}

// Eindeutiger Name einer Maschine. Treffer aus EPREL haben noch keine produkt_id.
export function schluessel(produkt) {
    return produkt.eprel_nummer ? `eprel-${produkt.eprel_nummer}` : `id-${produkt.produkt_id}`;
}
