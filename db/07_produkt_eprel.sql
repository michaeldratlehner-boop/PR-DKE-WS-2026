-- Produkte aus der EU-Datenbank EPREL speichern.
-- Kann mehrfach ausgeführt werden.
--
-- Jede Waschmaschine hat in EPREL eine eindeutige Registrierungsnummer.
-- Damit erkennen wir, ob ein Modell schon in produkt steht, auch wenn der
-- Modellname anders geschrieben ist ("WK770Q WPS" vs. "WK 770 Q WPS").


-- 1. Neue Spalte. Bei von Hand angelegten Produkten bleibt sie leer.
alter table public.produkt add column if not exists eprel_nummer text;


-- 2. Jede EPREL-Nummer darf nur einmal vorkommen.
--    Leere Werte (null) zählen nicht, die dürfen beliebig oft vorkommen.
alter table public.produkt drop constraint if exists produkt_eprel_nummer_uniq;
alter table public.produkt add  constraint produkt_eprel_nummer_uniq unique (eprel_nummer);


-- Kontrolle
select id, hersteller, modell, eprel_nummer from public.produkt order by id;
