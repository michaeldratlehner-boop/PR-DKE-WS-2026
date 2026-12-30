-- Waschmaschinen eines Nutzers ("Meine Waschmaschinen").
-- Kann mehrfach ausgeführt werden.
--
-- VOR DEM AUSFÜHREN prüfen (SQL Editor), ob es die Tabelle schon gibt und
-- welchen Typ public."user".id hat (hier wird bigint angenommen):
--   select column_name, data_type from information_schema.columns
--   where table_schema = 'public' and table_name in ('user', 'user_produkt')
--   order by table_name, ordinal_position;


-- 1. Verknüpfung Nutzer <-> Produkt. Löscht man einen Nutzer oder ein Produkt, verschwindet auch die Verknüpfung.
create table if not exists public.user_produkt (
  user_id     bigint not null references public."user" (id)  on delete cascade,
  produkt_id  bigint not null references public.produkt (id) on delete cascade,
  erstellt_am timestamptz not null default now(),
  primary key (user_id, produkt_id)
);

-- Fremdschlüssel indexieren (der Primärschlüssel deckt nur user_id zuerst ab)
create index if not exists user_produkt_produkt_idx on public.user_produkt (produkt_id);


-- 2. RLS ohne Policy: gesperrt für die öffentliche API (anon key im Frontend).
--    Der Zugriff läuft ausschließlich über das Backend (service_role).
--    "user" enthält E-Mail-Adressen und muss ebenfalls gesperrt sein.
alter table public."user"        enable row level security;
alter table public.user_produkt  enable row level security;


-- Kontrolle
select tablename, rowsecurity from pg_tables
where schemaname = 'public' and tablename in ('user', 'user_produkt');

select up.user_id, up.produkt_id, p.hersteller, p.modell
from public.user_produkt up
join public.produkt p on p.id = up.produkt_id
order by up.user_id, up.produkt_id;


-- Änderungen/Ergänzungen
alter table public.user_produkt
  add column if not exists erstellt_am timestamptz not null default now();

-- Supabase-API das Schema neu einlesen lassen
notify pgrst, 'reload schema';