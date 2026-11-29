-- Herstellerliste für das Kombofeld im Produktfinder.
-- Kann mehrfach ausgeführt werden.

-- 1. Tabelle
create table if not exists public.hersteller (
  id   bigint generated always as identity primary key,
  name text not null,
  constraint hersteller_name_uniq unique (name),
  constraint hersteller_name_chk  check (length(btrim(name)) > 0)
);

-- 2. Startliste (hier beliebig erweitern, doppelte Namen werden ignoriert)
insert into public.hersteller (name) values
  ('AEG'), ('Beko'), ('Bosch'), ('Miele'), ('Siemens'),
  ('Bauknecht'), ('Electrolux'), ('Gorenje'), ('Hisense'),
  ('LG'), ('Samsung'), ('Whirlpool')
on conflict (name) do nothing;

-- 3. Hersteller, die schon in produkt stehen, übernehmen
insert into public.hersteller (name)
select distinct btrim(hersteller) from public.produkt
where btrim(hersteller) <> ''
on conflict (name) do nothing;

-- 4. Neue Hersteller aus Uploads automatisch nachtragen
-- (pdf_verarbeitung.py legt Produkte mit Hersteller aus dem Dateinamen an)
create or replace function public.hersteller_nachtragen()
returns trigger language plpgsql as $$
begin
  insert into public.hersteller (name) values (new.hersteller)
  on conflict (name) do nothing;
  return new;
end;
$$;

drop trigger if exists produkt_hersteller_trg on public.produkt;
create trigger produkt_hersteller_trg
  before insert or update of hersteller on public.produkt
  for each row execute function public.hersteller_nachtragen();

-- 5. Fremdschlüssel auf den Namen: Tippfehler wie "Mielle" sind nicht mehr möglich.
-- on update cascade: Umbenennen in hersteller zieht produkt mit.
alter table public.produkt drop constraint if exists produkt_hersteller_fkey;
alter table public.produkt add constraint produkt_hersteller_fkey
  foreign key (hersteller) references public.hersteller (name)
  on update cascade;

-- 6. RLS wie bei produkt: lesen darf jeder, schreiben nur das Backend
alter table public.hersteller enable row level security;
drop policy if exists hersteller_lesen_alle on public.hersteller;
create policy hersteller_lesen_alle
  on public.hersteller for select
  to anon, authenticated
  using (true);

-- Kontrolle
select name from public.hersteller order by name;